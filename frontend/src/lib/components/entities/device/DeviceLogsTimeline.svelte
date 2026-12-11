<script lang="ts">
  import { Chart, Dodge, Line, Tooltip } from 'layerchart';
  import * as ChartUI from '$lib/components/ui/chart/index.js';
  import * as TooltipUI from '$lib/components/ui/tooltip/index.js';
  import { LogLevel, type Boot, type Crash, type Log } from '$proto';
  import { timestampDate } from '@bufbuild/protobuf/wkt';
  import { cn } from '$lib/utils.js';
  import { logItemId } from './device-view.js';

  interface Props {
    logs?: Log[];
    boots?: Boot[];
    crashes?: Crash[];
    class?: string;
    from?: Date;
    to?: Date;
    activeItemId?: string | null;
    selectedLevels?: number[];
    onSelectLog?: (id: string) => void;
  }

  let {
    logs = [],
    boots = [],
    crashes = [],
    class: className,
    from,
    to,
    activeItemId = $bindable(null),
    selectedLevels = $bindable([]),
    onSelectLog,
  }: Props = $props();

  let timelineWidth = $state(0);
  const chartPadding = { top: 28, bottom: 32, left: 16, right: 16 };
  const timePadding: [number, number] = [84, 84];
  const labelRowRadius = 8;
  const labelPadding = 4;
  const labelOffset = 26;
  const bottomClearance = 24;
  const minChartHeight = 220;

  const axisTimeFormatter = new Intl.DateTimeFormat('ru-RU', {
    hour: '2-digit',
    minute: '2-digit',
    hourCycle: 'h23',
  });

  function formatAxisTime(value: Date | number | string): string {
    const date = value instanceof Date ? value : new Date(value);
    if (Number.isNaN(date.getTime())) return '';
    return axisTimeFormatter.format(date);
  }

  const chartConfig = {
    logs: { label: 'Логи', color: 'var(--muted-foreground)' },
    boots: { label: 'Запуски', color: 'var(--muted-foreground)' },
    crashes: { label: 'Сбои', color: 'var(--foreground)' },
  } satisfies ChartUI.ChartConfig;

  type SeriesKey = keyof typeof chartConfig;

  interface LogStyle {
    level: LogLevel;
    label: string;
    color: string;
  }

  function timelineLogColor(token: string) {
    return `color-mix(in oklab, var(${token}) 85%, var(--muted-foreground))`;
  }

  const traceLogStyle: LogStyle = {
    level: LogLevel.TRACE,
    label: 'TRACE',
    color: timelineLogColor('--color-zinc-400'),
  };
  const logStyles: LogStyle[] = [
    traceLogStyle,
    { level: LogLevel.DEBUG, label: 'DEBUG', color: timelineLogColor('--color-sky-400') },
    { level: LogLevel.INFO, label: 'INFO', color: timelineLogColor('--color-emerald-400') },
    {
      level: LogLevel.WARN,
      label: 'WARN',
      color: timelineLogColor('--color-amber-400'),
    },
    {
      level: LogLevel.ERROR,
      label: 'ERROR',
      color: timelineLogColor('--color-red-400'),
    },
    {
      level: LogLevel.FATAL,
      label: 'FATAL',
      color: timelineLogColor('--color-rose-500'),
    },
  ];

  let hoveredLogLevel = $state<LogLevel | null>(null);

  interface TimelineItem {
    id: string;
    date: Date;
    category: SeriesKey;
    label: string;
    shortLabel: string;
    color: string;
    rawLog?: Log;
    deviceEvent?: { buildId: string; reason: string };
  }

  function truncate(str: string, maxLen: number): string {
    if (str.length <= maxLen) return str;
    return str.slice(0, maxLen).trimEnd() + '…';
  }

  function toDeviceEvent(
    id: string,
    date: Date,
    category: 'boots' | 'crashes',
    version: string,
    reason: string,
  ): TimelineItem {
    const label = `${version} (${reason})`;
    return {
      id,
      date,
      category,
      label,
      shortLabel: truncate(label, 24),
      color: chartConfig[category].color,
      deviceEvent: { buildId: version, reason },
    };
  }

  const data = $derived<TimelineItem[]>(
    [
      ...logs
        .map((l, index) => ({ l, index }))
        .filter(({ l }) => l.timestamp != null)
        .map(({ l, index }) => {
          const cleanMsg = l.message.replace(/\n/g, ' ');
          const style = logStyles.find((entry) => entry.level === l.level) ?? traceLogStyle;
          return {
            id: logItemId(l, index),
            date: timestampDate(l.timestamp!),
            category: 'logs' as const,
            label: cleanMsg,
            shortLabel: '',
            color: style.color,
            rawLog: l,
          };
        }),
      ...boots
        .map((b, index) => ({ b, index }))
        .filter(({ b }) => b.receivedAt != null)
        .map(({ b, index }) =>
          toDeviceEvent(
            b.id || `boot-${index}`,
            timestampDate(b.receivedAt!),
            'boots',
            b.firmwareVersion || b.buildId || '—',
            b.resetReason || '—',
          ),
        ),
      ...crashes
        .map((crash, index) => ({ crash, index }))
        .filter(({ crash }) => crash.receivedAt != null)
        .map(({ crash, index }) =>
          toDeviceEvent(
            `crash-${index}-${crash.receivedAt?.seconds ?? 0n}`,
            timestampDate(crash.receivedAt!),
            'crashes',
            crash.buildId || '—',
            crash.reason || '—',
          ),
        ),
    ].sort((a, b) => a.date.getTime() - b.date.getTime()),
  );

  const filteredData = $derived(
    selectedLevels.length === 0
      ? data
      : data.filter((item) => !item.rawLog || selectedLevels.includes(item.rawLog.level)),
  );

  const previewItems = $derived(
    hoveredLogLevel !== null &&
      selectedLevels.length > 0 &&
      !selectedLevels.includes(hoveredLogLevel)
      ? data.filter((item) => item.rawLog?.level === hoveredLogLevel)
      : [],
  );

  function logMarkerSize(level?: LogLevel) {
    return level === LogLevel.FATAL ? 10 : 8;
  }

  function toggleLevel(level: LogLevel, multi = false) {
    if (multi) {
      selectedLevels = selectedLevels.includes(level)
        ? selectedLevels.filter((selected) => selected !== level)
        : [...selectedLevels, level];
      return;
    }

    selectedLevels = selectedLevels.length === 1 && selectedLevels[0] === level ? [] : [level];
  }

  function labelHalfWidth(item: TimelineItem) {
    return (item.shortLabel.length * 6.5) / 2;
  }

  function maxLabelRows(items: TimelineItem[], overlapTime: number) {
    let first = 0;
    let rows = 0;
    for (const [last, item] of items.entries()) {
      while (item.date.getTime() - items[first].date.getTime() > overlapTime) first += 1;
      rows = Math.max(rows, last - first + 1);
    }
    return rows;
  }

  const chartHeight = $derived.by(() => {
    if (!timelineWidth || !data.length) return minChartHeight;

    const deviceEvents = data.filter((item) => item.category !== 'logs');
    if (deviceEvents.length === 0) return minChartHeight;

    const timeWidth = Math.max(
      1,
      timelineWidth - chartPadding.left - chartPadding.right - timePadding[0] - timePadding[1],
    );
    const start = data[0].date.getTime();
    const duration = data[data.length - 1].date.getTime() - start;
    const maxLabelWidth = deviceEvents.reduce(
      (width, item) => Math.max(width, 2 * labelHalfWidth(item)),
      0,
    );
    const overlapTime = (duration * (maxLabelWidth + labelPadding)) / timeWidth;
    const rows = maxLabelRows(deviceEvents, overlapTime);
    const aboveHeight = labelOffset + 2 * labelRowRadius * rows;
    return Math.max(
      minChartHeight,
      chartPadding.top + chartPadding.bottom + aboveHeight + bottomClearance,
    );
  });

  const categories = ['logs', 'boots', 'crashes'] as const satisfies readonly SeriesKey[];
  const series = categories.map((key) => ({ key, ...chartConfig[key] }));

  const minTime = $derived(from?.getTime() ?? data[0]?.date.getTime() ?? Date.now());
  const maxTime = $derived(to?.getTime() ?? data[data.length - 1]?.date.getTime() ?? Date.now());
  const isMultiDay = $derived(maxTime - minTime > 26 * 60 * 60 * 1000);

  const dayBoundaries = $derived.by(() => {
    if (data.length === 0 || !isMultiDay) return [];
    const boundaries: Date[] = [];
    const cur = new Date(minTime);
    cur.setHours(0, 0, 0, 0);
    if (cur.getTime() <= minTime) {
      cur.setDate(cur.getDate() + 1);
    }
    while (cur.getTime() < maxTime) {
      boundaries.push(new Date(cur));
      cur.setDate(cur.getDate() + 1);
    }
    return boundaries;
  });
</script>

{#snippet eventShape(category: SeriesKey, cx: number, cy: number, size: number)}
  {@const radius = size / 2}
  {#if category === 'logs'}
    {@const thickness = size > 8 ? 3.5 : 2.5}
    <rect
      x={cx - thickness / 2}
      y={cy - radius}
      width={thickness}
      height={size}
      rx={thickness / 2}
      stroke="none"
    />
  {:else if category === 'boots'}
    <rect x={cx - radius} y={cy - radius} width={size} height={size} rx={1} />
  {:else}
    <circle
      {cx}
      {cy}
      r={radius - 1}
      fill="var(--card)"
      stroke="var(--foreground)"
      stroke-width="1.75"
    />
  {/if}
{/snippet}

{#snippet marker(
  item: TimelineItem,
  cx: number,
  cy: number,
  opacity: number,
  isFocused: boolean,
  onpointermove: (e: PointerEvent) => void,
  onpointerleave: (e: PointerEvent) => void,
  onclick?: () => void,
)}
  {@const size =
    item.category === 'boots'
      ? 9
      : item.category === 'crashes'
        ? 11
        : logMarkerSize(item.rawLog?.level)}
  {@const ariaLabel = item.rawLog
    ? `${LogLevel[item.rawLog.level] ?? 'LOG'}: ${item.label}`
    : item.label}
  {#if onclick}
    <g
      role="button"
      tabindex={0}
      aria-label={ariaLabel}
      fill={item.color}
      {opacity}
      class="stroke-background cursor-pointer transition-opacity duration-150 focus-visible:outline-none"
      stroke-width="1"
      {onpointermove}
      {onpointerleave}
      {onclick}
      onkeydown={(e) => {
        if (e.key === 'Enter' || e.key === ' ') {
          e.preventDefault();
          onclick();
        }
      }}
    >
      {#if item.category === 'logs'}
        <rect x={cx - 6} y={cy - 7} width={12} height={14} fill="transparent" stroke="none" />
      {/if}
      {@render eventShape(item.category, cx, cy, isFocused ? size + 2 : size)}
    </g>
  {:else}
    <g
      role="img"
      aria-label={ariaLabel}
      fill={item.color}
      {opacity}
      class="stroke-background cursor-pointer transition-opacity duration-150"
      stroke-width="1"
      {onpointermove}
      {onpointerleave}
    >
      {#if item.category === 'logs'}
        <rect x={cx - 6} y={cy - 7} width={12} height={14} fill="transparent" stroke="none" />
      {/if}
      {@render eventShape(item.category, cx, cy, isFocused ? size + 2 : size)}
    </g>
  {/if}
{/snippet}

<div class={cn('relative w-full', className)} bind:clientWidth={timelineWidth}>
  {#if data.length === 0}
    <div
      class="flex h-56 w-full flex-col items-center justify-center rounded-lg border border-dashed border-border p-6 text-center text-muted-foreground"
    >
      <p class="text-sm font-medium">Нет данных за выбранный интервал времени</p>
      <p class="mt-1 text-xs">Попробуйте расширить диапазон в фильтре дат выше</p>
    </div>
  {:else}
    <ChartUI.Container config={chartConfig} class="w-full aspect-auto overflow-visible">
      <Chart
        {data}
        x="date"
        {series}
        padding={chartPadding}
        xPadding={timePadding}
        height={chartHeight}
        transform={{
          mode: 'domain',
          axis: 'x',
          scaleExtent: [1, 50],
          domainExtent: { x: { min: 'data', max: 'data' } },
        }}
        motion={{ type: 'spring' }}
        clip
        axis="x"
        rule={false}
        grid={false}
        props={{
          xAxis: {
            format: formatAxisTime,
            rule: false,
            tickMarks: false,
          },
        }}
      >
        {#snippet legend({ context })}
          <div
            class="absolute inset-x-0 top-0 z-10 flex justify-center gap-3 text-xs"
            aria-label="Серии таймлайна"
            role="group"
          >
            {#each categories as category (category)}
              <button
                type="button"
                class={cn(
                  'inline-flex h-7 cursor-pointer items-center gap-1.5 rounded-md px-1.5 hover:bg-muted focus-visible:outline-2 focus-visible:outline-ring',
                  !context.series.isVisible(category) && 'opacity-40',
                )}
                aria-pressed={context.series.isVisible(category)}
                onclick={() => context.series.selectedKeys.toggle(category)}
                onpointerenter={() => (context.series.highlightKey = category)}
                onpointerleave={() => (context.series.highlightKey = null)}
              >
                <svg
                  aria-hidden="true"
                  class="size-3.5"
                  viewBox="0 0 14 14"
                  fill={chartConfig[category].color}
                >
                  {@render eventShape(category, 7, 7, category === 'logs' ? 8 : 10)}
                </svg>
                {chartConfig[category].label}
              </button>
            {/each}
          </div>
        {/snippet}

        {#snippet marks({ context })}
          {@const visibleSeries = context.series.visibleSeries}
          {@const visibleKeys = new Set(visibleSeries.map((s) => s.key))}
          {@const visibleItems = filteredData.filter((d) => visibleKeys.has(d.category))}
          {@const baselineY = Math.max(0, context.height - bottomClearance)}
          {@const deviceEvents = visibleItems.filter((d) => d.category !== 'logs')}
          {@const logItems = visibleItems.filter((d) => d.category === 'logs')}
          {@const isHovered = activeItemId != null}

          {#each dayBoundaries as day (day.getTime())}
            {@const x = context.xScale(day)}
            {#if x >= 0 && x <= context.width}
              <line
                x1={x}
                x2={x}
                y1={0}
                y2={context.height}
                stroke="currentColor"
                stroke-dasharray="4 4"
                class="stroke-muted-foreground/30 dark:stroke-muted-foreground/40"
                stroke-width="1.2"
              />
            {/if}
          {/each}

          <Line x1={0} x2={context.width} y1={baselineY} y2={baselineY} class="!stroke-border" />

          <Dodge
            data={deviceEvents}
            axis="y"
            anchor="bottom"
            baseline={baselineY}
            padding={labelPadding}
            rx={labelHalfWidth}
            ry={labelRowRadius}
          >
            {#snippet children({ items: dodged })}
              {#each dodged as { data: item, x, y } (item.id)}
                {@const isSeriesHighlighted = context.series.isHighlighted(item.category, true)}
                {@const isFocused = hoveredLogLevel === null && activeItemId === item.id}
                {@const highlighted =
                  hoveredLogLevel !== null ? false : isHovered ? isFocused : isSeriesHighlighted}
                {@const opacity = highlighted
                  ? 1
                  : hoveredLogLevel !== null || isHovered
                    ? 0.15
                    : 0.2}
                {@const labelY = y - labelOffset}

                <Line
                  x1={x}
                  x2={x}
                  y1={baselineY - 4}
                  y2={labelY + 8}
                  strokeWidth={isFocused ? 1.5 : 1}
                  opacity={isFocused ? 1 : 0.35 * opacity}
                  class={cn(
                    '!stroke-muted-foreground/80 transition-all duration-150',
                    isFocused && '!stroke-foreground/90',
                  )}
                />
                {@render marker(
                  item,
                  x,
                  baselineY,
                  opacity,
                  isFocused,
                  (e) => {
                    activeItemId = item.id;
                    context.tooltip.show(e, item);
                  },
                  () => {
                    activeItemId = null;
                    context.tooltip.hide();
                  },
                )}
                <text
                  role="img"
                  aria-label={item.label}
                  {x}
                  y={labelY}
                  text-anchor="middle"
                  dominant-baseline="central"
                  fill="var(--foreground)"
                  {opacity}
                  class={cn(
                    'text-[11px] font-medium cursor-pointer transition-all duration-150',
                    isFocused && 'font-semibold',
                  )}
                  onpointermove={(e) => {
                    activeItemId = item.id;
                    context.tooltip.show(e, item);
                  }}
                  onpointerleave={() => {
                    activeItemId = null;
                    context.tooltip.hide();
                  }}>{item.shortLabel}</text
                >
              {/each}
            {/snippet}
          </Dodge>

          {#each logItems as item (item.id)}
            {@const isSeriesHighlighted = context.series.isHighlighted(item.category, true)}
            {@const isFocused = hoveredLogLevel === null && activeItemId === item.id}
            {@const highlighted =
              hoveredLogLevel !== null
                ? item.rawLog?.level === hoveredLogLevel
                : isHovered
                  ? isFocused
                  : isSeriesHighlighted}
            {@const opacity = highlighted ? 1 : hoveredLogLevel !== null || isHovered ? 0.15 : 0.2}
            {@render marker(
              item,
              context.xGet(item),
              baselineY,
              opacity,
              isFocused,
              (e) => {
                activeItemId = item.id;
                context.tooltip.show(e, item);
              },
              () => {
                activeItemId = null;
                context.tooltip.hide();
              },
              onSelectLog ? () => onSelectLog(item.id) : undefined,
            )}
          {/each}

          {#if visibleKeys.has('logs') && previewItems.length > 0}
            <g aria-hidden="true" pointer-events="none">
              {#each previewItems as item (item.id)}
                <g fill={item.color}>
                  {@render eventShape(
                    'logs',
                    context.xGet(item),
                    baselineY,
                    logMarkerSize(item.rawLog?.level),
                  )}
                </g>
              {/each}
            </g>
          {/if}
        {/snippet}

        {#snippet tooltip({ context })}
          <Tooltip.Root {context}>
            {#snippet children({ data: item })}
              {#if item}
                {#if item.deviceEvent}
                  <Tooltip.Header>
                    {item.category === 'crashes' ? 'Сбой устройства' : 'Запуск устройства'}
                  </Tooltip.Header>
                  <Tooltip.List>
                    <Tooltip.Item label="Время" value={item.date.toLocaleString()} />
                    <Tooltip.Item label="Версия" value={item.deviceEvent.buildId} />
                    <Tooltip.Item label="Причина" value={item.deviceEvent.reason} />
                  </Tooltip.List>
                {:else if item.rawLog}
                  <Tooltip.Header>{item.label}</Tooltip.Header>
                  <Tooltip.List>
                    <Tooltip.Item label="Время" value={item.date.toLocaleString()} />
                    <Tooltip.Item label="Уровень" value={LogLevel[item.rawLog.level] ?? 'LOG'} />
                    {#if item.rawLog.stack && item.rawLog.stack.length > 0}
                      <Tooltip.Item
                        label="Стек"
                        value={`${item.rawLog.stack[0].file}:${item.rawLog.stack[0].line}`}
                      />
                    {/if}
                    {#if Object.keys(item.rawLog.attributes || {}).length > 0}
                      {#each Object.entries(item.rawLog.attributes) as [k, v]}
                        <Tooltip.Item label={k} value={v} />
                      {/each}
                    {/if}
                  </Tooltip.List>
                {/if}
              {/if}
            {/snippet}
          </Tooltip.Root>
        {/snippet}
      </Chart>
    </ChartUI.Container>

    <div
      class="mt-3 flex flex-wrap items-center justify-between gap-2 border-t border-border/40 pt-2 text-xs text-muted-foreground"
    >
      <div
        class="flex flex-wrap items-center gap-x-2 gap-y-1"
        role="group"
        aria-label="Фильтр по уровням логов"
      >
        <TooltipUI.Provider delayDuration={150}>
          <TooltipUI.Root>
            <TooltipUI.Trigger
              type="button"
              class="mr-1 cursor-help rounded-sm font-medium text-foreground/80 underline decoration-muted-foreground/50 decoration-dotted underline-offset-4 transition-colors hover:text-foreground hover:decoration-foreground/60 focus-visible:outline-2 focus-visible:outline-ring"
              aria-label="Подсказка по фильтру уровней логов"
            >
              Уровни логов
            </TooltipUI.Trigger>
            <TooltipUI.Content
              side="top"
              sideOffset={6}
              class="border border-border bg-popover text-popover-foreground shadow-md"
              arrowClasses="border-r border-b border-border bg-popover fill-popover"
            >
              Удерживайте Ctrl, чтобы выбрать несколько
            </TooltipUI.Content>
          </TooltipUI.Root>
        </TooltipUI.Provider>
        {#each logStyles as style (style.label)}
          {@const isSelected = selectedLevels.includes(style.level)}
          {@const isDimmed = selectedLevels.length > 0 && !isSelected}
          <button
            type="button"
            class={cn(
              'inline-flex h-6 cursor-pointer items-center gap-1.5 rounded-md px-1.5 text-[11px] transition-colors hover:bg-muted focus-visible:outline-2 focus-visible:outline-ring',
              isSelected && 'bg-muted font-medium text-foreground',
              isDimmed && 'opacity-40 hover:opacity-80',
              !isSelected && !isDimmed && 'hover:text-foreground',
            )}
            aria-pressed={isSelected}
            onclick={(event) => toggleLevel(style.level, event.ctrlKey || event.metaKey)}
            onpointerenter={(event) => {
              if (event.pointerType !== 'touch') hoveredLogLevel = style.level;
            }}
            onpointerleave={() => (hoveredLogLevel = null)}
          >
            <svg aria-hidden="true" class="size-3.5" viewBox="0 0 14 14" fill={style.color}>
              {@render eventShape('logs', 7, 7, logMarkerSize(style.level))}
            </svg>
            {style.label}
          </button>
        {/each}
      </div>
      <div>
        Всего событий: {filteredData.length}
      </div>
    </div>
  {/if}
</div>
