<script lang="ts">
  import { Check, ChevronDown, Copy, Search } from '@lucide/svelte';
  import { Button } from '$lib/components/ui/button/index.js';
  import { Content as CodeBlockContent } from '$lib/components/ui/code-block/index.js';
  import { Input } from '$lib/components/ui/input/index.js';
  import FeedbackState from '$lib/components/ui/feedback-state.svelte';
  import { cn } from '$lib/utils.js';
  import { type Log, type LogLevel } from '$proto';
  import TelemetryStack from './TelemetryStack.svelte';
  import { inLogWindow, logLevel, logLevels, receivedTime, type LogWindow } from './device-view.js';

  let {
    logs,
    total,
    window,
    onClearWindow,
  }: { logs: Log[]; total: bigint; window?: LogWindow; onClearWindow: () => void } = $props();
  let search = $state('');
  let severity = $state<LogLevel>();
  let wrap = $state(true);
  let visibleCount = $state(50);
  let copyResult = $state.raw<{ log: Log; copied: boolean }>();
  const query = $derived(search.trim().toLowerCase());
  const filtered = $derived.by(() => {
    const entries: { log: Log; index: number }[] = [];
    for (const [index, log] of logs.entries()) {
      if (severity !== undefined && log.level !== severity) continue;
      if (window && !inLogWindow(log.timestamp, window)) continue;
      if (query && !log.message.toLowerCase().includes(query)) continue;
      entries.push({ log, index });
    }
    return entries;
  });
  const n = new Intl.NumberFormat('ru-RU');
  const time = new Intl.DateTimeFormat('ru-RU', {
    day: 'numeric',
    month: 'short',
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
  });

  async function copy(log: Log) {
    try {
      await navigator.clipboard.writeText(log.message);
      copyResult = { log, copied: true };
    } catch {
      copyResult = { log, copied: false };
    }
  }

  function reset() {
    search = '';
    severity = undefined;
    onClearWindow();
  }

  $effect(() => {
    if (filtered) visibleCount = 50;
  });
</script>

<div class="overflow-hidden rounded-lg border bg-card text-card-foreground">
  <div class="flex flex-wrap items-start justify-between gap-3 border-b px-4 py-3">
    <div>
      <h2 class="text-base font-semibold">Журнал устройства</h2>
      <p class="mt-0.5 text-xs text-muted-foreground">
        Новые сверху · местное время · поиск по загруженным записям
      </p>
    </div>
    <span class="pt-0.5 text-xs tabular-nums text-muted-foreground" aria-live="polite">
      {#if total > logs.length}
        Загружено {n.format(logs.length)} из {n.format(total)}
      {:else}
        Всего записей: {n.format(total)}
      {/if}
    </span>
  </div>
  {#if logs.length || window}
    <div class="flex flex-wrap items-center gap-2 border-b bg-muted/40 px-4 py-2.5">
      <div class="relative w-full sm:max-w-64">
        <Search
          class="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-muted-foreground"
          aria-hidden="true"
        />
        <Input
          type="search"
          class="h-9 rounded-md pl-9"
          bind:value={search}
          placeholder="Поиск по тексту"
          aria-label="Поиск по тексту логов"
        />
      </div>
      <select
        bind:value={severity}
        aria-label="Уровень логов"
        class="h-9 rounded-md border border-input bg-background px-2.5 text-sm focus-visible:outline-2 focus-visible:outline-ring"
      >
        <option value={undefined}>Все уровни</option>
        {#each logLevels as level (level.value)}<option value={level.value}>{level.label}</option
          >{/each}
      </select>
      <Button
        variant="outline"
        size="sm"
        class="h-9 rounded-md"
        aria-pressed={wrap}
        onclick={() => (wrap = !wrap)}>Перенос строк</Button
      >
    </div>
  {/if}
  {#if window}
    <div class="flex flex-wrap items-center justify-between gap-2 border-b px-4 py-2 text-sm">
      <p class="font-medium">
        Интервал: <span class="tabular-nums"
          >{time.format(window.from)} – {time.format(window.to - 1)}</span
        >
      </p>
      <Button size="sm" variant="ghost" class="rounded-md" onclick={onClearWindow}
        >Весь период</Button
      >
    </div>
  {/if}
  {#if filtered.length}
    <div
      class="hidden grid-cols-[10.75rem_5.25rem_1fr] gap-3 border-b px-4 py-2 text-xs font-medium text-muted-foreground sm:grid"
    >
      <span>Время получения</span><span>Уровень</span><span>Сообщение</span>
    </div>
    <div class="divide-y">
      {#key logs}
        {#each filtered.slice(0, visibleCount) as { log, index } (index)}
          {@const time = receivedTime(log.timestamp, true)}
          {@const level = logLevel(log.level)}
          {@const attributes = Object.entries(log.attributes)}
          <details class="group">
            <summary
              class="grid cursor-pointer list-none grid-cols-[1fr_auto_1rem] items-baseline gap-x-3 gap-y-1 rounded-sm px-4 py-2.5 text-xs hover:bg-muted/50 focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-ring sm:grid-cols-[10.75rem_5.25rem_minmax(0,1fr)_1rem] [&::-webkit-details-marker]:hidden"
            >
              {#if time}<time
                  datetime={time.iso}
                  title={time.iso}
                  class="whitespace-nowrap text-muted-foreground tabular-nums">{time.label}</time
                >{:else}<span class="text-muted-foreground">Время не указано</span>{/if}
              <span class={cn('font-mono font-semibold', level.tone)}>{level.label}</span>
              <span
                class={cn(
                  'col-span-3 col-start-1 row-start-2 block min-w-0 font-mono leading-relaxed sm:col-span-1 sm:col-start-3 sm:row-start-1',
                  wrap ? 'break-all whitespace-pre-wrap' : 'truncate',
                )}>{log.message || 'Без сообщения'}</span
              >
              <ChevronDown
                class="col-start-3 row-start-1 size-4 self-center text-muted-foreground group-open:rotate-180 sm:col-start-4"
                aria-hidden="true"
              />
            </summary>
            <div class="space-y-3 border-t bg-muted/30 px-4 py-3">
              <div class="flex items-center justify-between gap-2">
                <h3 class="text-sm font-medium">Детали записи</h3>
                {#if log.message}<Button
                    variant="outline"
                    size="sm"
                    class="rounded-md"
                    onclick={() => copy(log)}
                  >
                    {#if copyResult?.log === log && copyResult.copied}
                      <Check class="size-3.5 text-success" aria-hidden="true" />
                    {:else}
                      <Copy class="size-3.5" aria-hidden="true" />
                    {/if}
                    Копировать сообщение
                  </Button>{/if}
              </div>
              <p class="text-xs text-muted-foreground empty:sr-only" role="status">
                {copyResult?.log === log
                  ? copyResult.copied
                    ? 'Сообщение скопировано.'
                    : 'Не удалось скопировать. Выделите текст вручную.'
                  : ''}
              </p>
              {#if log.message}
                <CodeBlockContent
                  code={log.message}
                  {wrap}
                  role="region"
                  aria-label="Текст сообщения"
                  class="rounded-md border bg-background p-3 text-xs leading-relaxed focus-visible:ring-2 focus-visible:ring-ring data-wrap:wrap-anywhere"
                />
              {/if}
              {#if log.buildId || attributes.length}
                <dl class="grid grid-cols-[minmax(5rem,auto)_1fr] gap-x-3 gap-y-1 text-xs">
                  {#if log.buildId}<dt class="text-muted-foreground">Сборка</dt>
                    <dd class="font-mono break-all">{log.buildId}</dd>{/if}
                  {#each attributes as [key, value] (key)}<dt
                      class="font-mono break-all text-muted-foreground"
                    >
                      {key}
                    </dt>
                    <dd class="font-mono break-all">{value}</dd>{/each}
                </dl>
              {/if}
              <TelemetryStack frames={log.stack} />
            </div>
          </details>
        {/each}
      {/key}
    </div>
    <div
      class="flex flex-wrap items-center justify-between gap-2 border-t px-4 py-2.5 text-xs text-muted-foreground tabular-nums"
    >
      <p>
        Показано {n.format(Math.min(visibleCount, filtered.length))} из {n.format(filtered.length)}
      </p>
      {#if filtered.length > visibleCount}<Button
          variant="outline"
          size="sm"
          class="rounded-md"
          onclick={() => (visibleCount += 50)}>Показать ещё</Button
        >{/if}
    </div>
  {:else if query || severity !== undefined || window}
    <FeedbackState
      title="Логи не найдены"
      description="Измените фильтры. Поиск работает по загруженным записям."
    >
      <Button variant="outline" size="sm" class="rounded-md" onclick={reset}
        >Сбросить фильтры журнала</Button
      >
    </FeedbackState>
  {:else}
    <FeedbackState
      title="За этот период логов нет"
      description="Выберите другой период или проверьте, отправляет ли устройство логи."
    />
  {/if}
</div>
