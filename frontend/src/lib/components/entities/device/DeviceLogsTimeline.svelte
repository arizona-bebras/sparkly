<script lang="ts">
  import { timestampDate } from '@bufbuild/protobuf/wkt';
  import { ChevronDown, Power, TriangleAlert } from '@lucide/svelte';
  import { LogLevel, type AnalyzeDeviceResponse, type Boot, type Crash } from '$proto';
  import { Button } from '$lib/components/ui/button/index.js';
  import { cn } from '$lib/utils.js';
  import TelemetryStack from './TelemetryStack.svelte';
  import { receivedTime, type LogWindow } from './device-view.js';

  let {
    telemetry,
    from,
    to,
    window,
    onWindow,
  }: {
    telemetry: AnalyzeDeviceResponse;
    from: number;
    to: number;
    window?: LogWindow;
    onWindow: (window: LogWindow | undefined, jump?: boolean) => void;
  } = $props();
  let eventLimit = $state(10);
  type Event =
    | { kind: 'boot'; data: Boot; time: number }
    | { kind: 'crash'; data: Crash; time: number };
  const events = $derived.by(() => {
    const result: Event[] = [];
    for (const data of telemetry.boots)
      result.push({
        kind: 'boot',
        data,
        time: data.receivedAt ? timestampDate(data.receivedAt).getTime() : -Infinity,
      });
    for (const data of telemetry.crashes)
      result.push({
        kind: 'crash',
        data,
        time: data.receivedAt ? timestampDate(data.receivedAt).getTime() : -Infinity,
      });
    return result.sort((a, b) => b.time - a.time);
  });
  const bucketCount = 12;
  const bucketWidth = $derived(Math.ceil((to - from) / bucketCount));
  const buckets = $derived.by(() => {
    const data = Array.from({ length: Math.ceil((to - from) / bucketWidth) }, (_, index) => ({
      from: from + index * bucketWidth,
      to: Math.min(to, from + (index + 1) * bucketWidth),
      count: 0,
      errors: 0,
    }));
    for (const log of telemetry.logs) {
      if (!log.timestamp) continue;
      const index = Math.floor((timestampDate(log.timestamp).getTime() - from) / bucketWidth);
      if (index < 0 || index >= data.length) continue;
      data[index].count++;
      if (log.level === LogLevel.ERROR || log.level === LogLevel.FATAL) data[index].errors++;
    }
    return data;
  });
  const maxCount = $derived(Math.max(1, ...buckets.map((bucket) => bucket.count)));
  const hasActivity = $derived(buckets.some((bucket) => bucket.count));
  const date = new Intl.DateTimeFormat('ru-RU', {
    day: 'numeric',
    month: 'short',
    hour: '2-digit',
    minute: '2-digit',
  });
</script>

<section class="rounded-lg border bg-card text-card-foreground" aria-labelledby="activity-heading">
  <div class="flex flex-wrap items-start justify-between gap-2 border-b px-4 py-3">
    <div>
      <h2 id="activity-heading" class="text-base font-semibold">Хронология устройства</h2>
      <p class="mt-0.5 text-xs text-muted-foreground">
        Логи по интервалам, запуски и сбои · местное время
      </p>
    </div>
    {#if hasActivity}
      <div class="flex flex-wrap gap-3 text-xs text-muted-foreground">
        <span class="flex items-center gap-1.5"
          ><span class="size-2 rounded-sm bg-signal" aria-hidden="true"></span>Логи</span
        >
        <span class="flex items-center gap-1.5"
          ><span class="size-2 rounded-sm bg-destructive" aria-hidden="true"></span>ERROR / FATAL</span
        >
      </div>
    {/if}
  </div>
  {#if hasActivity}
    <div class="px-4 pt-3 pb-3.5">
      <p class="mb-2 text-xs text-muted-foreground">
        Выберите интервал, чтобы отфильтровать загруженные логи.
      </p>
      <div
        class="grid h-21 grid-flow-col auto-cols-fr gap-1 border-b sm:gap-1.5"
        role="group"
        aria-label="Интервалы логов"
      >
        {#each buckets as bucket (bucket.from)}
          {@const active = window?.from === bucket.from && window.to === bucket.to}
          {@const label = `${date.format(bucket.from)} – ${date.format(bucket.to - 1)}: логов ${bucket.count}, ошибок ${bucket.errors}`}
          <button
            type="button"
            title={label}
            aria-label={label}
            aria-pressed={active}
            disabled={!bucket.count}
            class={cn(
              'flex min-w-0 items-end rounded-t-sm px-0.5 focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-ring enabled:cursor-pointer enabled:hover:bg-muted sm:px-1',
              active && 'bg-muted ring-1 ring-inset ring-signal',
            )}
            onclick={() => onWindow(active ? undefined : bucket)}
          >
            <span
              class="flex w-full flex-col overflow-hidden rounded-t-[2px] bg-signal/70"
              style:height={`${bucket.count ? Math.max(3, (bucket.count / maxCount) * 100) : 0}%`}
              aria-hidden="true"
            >
              {#if bucket.errors}<span
                  class="w-full bg-destructive"
                  style:height={`${(bucket.errors / bucket.count) * 100}%`}
                ></span>{/if}
            </span>
          </button>
        {/each}
      </div>
      <div class="mt-1.5 flex justify-between gap-3 text-xs tabular-nums text-muted-foreground">
        <span>{date.format(from)}</span><span>{date.format(to - 1)}</span>
      </div>
    </div>
  {/if}
  <div
    class={cn(
      'flex flex-wrap items-baseline justify-between gap-1.5 px-4 py-2.5',
      hasActivity && 'border-t',
    )}
  >
    <h3 class="text-sm font-medium">Запуски и сбои</h3>
    {#if events.length}<p class="text-xs text-muted-foreground">Новые сверху</p>{/if}
  </div>
  {#if events.length}
    <div class="divide-y border-t">
      {#each events.slice(0, eventLimit) as event, index (index)}
        {@const time = receivedTime(event.data.receivedAt)}
        {@const eventLabel = event.kind === 'boot' ? 'Запуск' : 'Сбой'}
        {@const reason = event.kind === 'boot' ? event.data.resetReason : event.data.reason}
        <details class="group">
          <summary
            class="grid cursor-pointer list-none grid-cols-[1rem_auto_minmax(0,1fr)_1rem] items-center gap-x-3 gap-y-1 px-4 py-2.5 hover:bg-muted/50 focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-ring sm:grid-cols-[1rem_3.5rem_minmax(0,1fr)_auto_1rem] [&::-webkit-details-marker]:hidden"
          >
            {#if event.kind === 'boot'}<Power
                class="size-4 shrink-0 text-muted-foreground"
                aria-hidden="true"
              />{:else}<TriangleAlert
                class="size-4 shrink-0 text-destructive"
                aria-hidden="true"
              />{/if}
            <span class="col-start-2 text-sm font-medium">{eventLabel}</span>
            <span
              class="col-span-3 col-start-2 row-start-2 min-w-0 text-sm wrap-anywhere text-muted-foreground sm:col-span-1 sm:col-start-3 sm:row-start-1"
              >{reason || 'Причина не указана'}</span
            >
            {#if time}<time
                datetime={time.iso}
                title={time.iso}
                class="col-start-3 row-start-1 justify-self-end text-xs tabular-nums text-muted-foreground sm:col-start-4"
                >{time.label}</time
              >{/if}
            <ChevronDown
              class="col-start-4 row-start-1 size-4 text-muted-foreground group-open:rotate-180 sm:col-start-5"
              aria-hidden="true"
            />
          </summary>
          <div class="space-y-3 border-t bg-muted/30 px-4 py-3">
            <dl class="grid grid-cols-[auto_1fr] gap-x-3 gap-y-1 text-xs">
              {#if event.data.buildId}<dt class="text-muted-foreground">Сборка</dt>
                <dd class="font-mono break-all">{event.data.buildId}</dd>{/if}
              {#if event.kind === 'boot'}
                {#if event.data.firmwareVersion}<dt class="text-muted-foreground">Прошивка</dt>
                  <dd class="font-mono break-all">{event.data.firmwareVersion}</dd>{/if}
                {#if event.data.agentVersion}<dt class="text-muted-foreground">Агент</dt>
                  <dd class="font-mono break-all">{event.data.agentVersion}</dd>{/if}
              {:else}
                {#if event.data.bootId}<dt class="text-muted-foreground">ID запуска</dt>
                  <dd class="font-mono break-all">{event.data.bootId}</dd>{/if}
                {#each Object.entries(event.data.registers) as [key, value] (key)}<dt
                    class="font-mono text-muted-foreground"
                  >
                    {key}
                  </dt>
                  <dd class="font-mono break-all">{value}</dd>{/each}
              {/if}
              {#if event.data.diagnostics.length}<dt class="text-muted-foreground">Диагностика</dt>
                <dd class="font-mono break-all">{event.data.diagnostics.join(', ')}</dd>{/if}
            </dl>
            {#if event.kind === 'crash'}<TelemetryStack frames={event.data.stack} />{/if}
            {#if time}<Button
                variant="outline"
                size="sm"
                class="rounded-md"
                onclick={() =>
                  onWindow(
                    {
                      from: Math.max(from, event.time - 5 * 60_000),
                      to: Math.min(to, event.time + 5 * 60_000 + 1),
                    },
                    true,
                  )}>Логи за ±5 мин</Button
              >{/if}
          </div>
        </details>
      {/each}
    </div>
    {#if events.length > eventLimit || telemetry.boots.length >= 500 || telemetry.crashes.length >= 500}
      <div
        class="flex flex-wrap items-center justify-between gap-2 border-t px-4 py-2.5 text-xs text-muted-foreground"
      >
        <p>Показано {Math.min(eventLimit, events.length)} из {events.length} загруженных событий</p>
        {#if events.length > eventLimit}<Button
            variant="outline"
            size="sm"
            class="rounded-md"
            onclick={() => (eventLimit += 10)}>Показать ещё события</Button
          >{/if}
      </div>
    {/if}
  {:else}
    <p class="px-4 pb-4 text-sm text-muted-foreground">
      За этот период запуски и сбои не поступали.
    </p>
  {/if}
</section>
