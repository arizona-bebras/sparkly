<script lang="ts">
  import { Code, ConnectError } from '@connectrpc/connect';
  import { timestampFromDate } from '@bufbuild/protobuf/wkt';
  import { createQuery } from '@tanstack/svelte-query';
  import { Check, Copy, RefreshCw } from '@lucide/svelte';
  import { client } from '$proto';
  import { Button } from '$lib/components/ui/button/index.js';
  import { Skeleton } from '$lib/components/ui/skeleton/index.js';
  import { TimeRangePicker, type TimeRange } from '$lib/components/ui/time-range-picker/index.js';
  import FeedbackState from '$lib/components/ui/feedback-state.svelte';
  import PageHeader from '$lib/components/ui/page-header.svelte';
  import DeviceGroupsCell from './cells/DeviceGroupsCell.svelte';
  import DeviceLogsConsole from './DeviceLogsConsole.svelte';
  import DeviceLogsTimeline from './DeviceLogsTimeline.svelte';
  import { uuidPattern } from './device-view.js';

  let { parkId, deviceId }: { parkId: string; deviceId: string } = $props();
  let range = $state<TimeRange>();
  let activeLogId = $state<string | null>(null);
  let selectedLogLevels = $state<number[]>([]);
  let logsConsole = $state<DeviceLogsConsole>();
  let copied = $state<boolean>();
  const validId = $derived(uuidPattern.test(deviceId));
  const deviceQuery = createQuery(() => ({
    queryKey: ['device', deviceId],
    queryFn: async ({ signal }) =>
      (await client.device.getDevice({ id: deviceId }, { signal })).device ?? null,
    enabled: validId,
    retry: false,
  }));
  const device = $derived(deviceQuery.data?.parkId === parkId ? deviceQuery.data : null);
  const groupsQuery = createQuery(() => ({
    queryKey: ['groups', parkId],
    queryFn: ({ signal }) => client.park.getGroups({ parkId }, { signal }),
    enabled: !!device?.groupIds.length,
  }));
  const groupNames = $derived(
    new Map(groupsQuery.data?.groups.map((group) => [group.id, group.name])),
  );
  const analysisQuery = createQuery(() => {
    const period = range;
    return {
      queryKey: [
        'device-analysis',
        parkId,
        deviceId,
        period?.from.toISOString(),
        period?.to.toISOString(),
      ],
      queryFn: ({ signal }) =>
        client.analytics.analyzeDevice(
          {
            deviceId,
            timerange: period && {
              fromTime: timestampFromDate(period.from),
              toTime: timestampFromDate(period.to),
            },
          },
          { signal },
        ),
      enabled: !!device && !!period,
      retry: false,
      refetchOnWindowFocus: false,
    };
  });
  const telemetry = $derived(analysisQuery.data);
  const unavailable = $derived(
    !validId ||
      (!deviceQuery.isPending &&
        !device &&
        (!deviceQuery.isError || ConnectError.from(deviceQuery.error).code === Code.NotFound)),
  );

  function changeRange(value: TimeRange | undefined) {
    range = value;
    activeLogId = null;
  }

  async function copyDeviceId() {
    try {
      await navigator.clipboard.writeText(deviceId);
      copied = true;
    } catch {
      copied = false;
    }
  }
</script>

<svelte:head><title>{device?.name || 'Устройство'} | Sparkly</title></svelte:head>

<div class="flex min-w-0 flex-col gap-5">
  {#if unavailable}
    <PageHeader title="Устройство не найдено" />
    <div class="rounded-lg border">
      <FeedbackState
        title="Нет доступного устройства по этой ссылке"
        description="Проверьте ID и выбранный парк или вернитесь к списку устройств."
      />
    </div>
  {:else if deviceQuery.isError && !device}
    <PageHeader title="Устройство" />
    <div class="rounded-lg border">
      <FeedbackState
        title="Не удалось загрузить устройство"
        description="Повторите запрос или вернитесь к списку устройств."
        error
      >
        <Button variant="outline" class="rounded-md" onclick={() => deviceQuery.refetch()}
          >Повторить</Button
        >
      </FeedbackState>
    </div>
  {:else if !device}
    <div class="space-y-4" aria-busy="true" aria-label="Загрузка устройства">
      <Skeleton class="h-8 w-56" /><Skeleton class="h-5 w-64" /><Skeleton class="h-40 w-full" />
    </div>
  {:else}
    <PageHeader
      title={device.name || 'Устройство'}
      description="Диагностика по времени получения телеметрии."
    >
      <div class="flex flex-wrap items-center gap-x-3 gap-y-2 pt-1">
        <code class="text-xs break-all text-muted-foreground select-all">{deviceId}</code>
        {#if device.groupIds.length}
          <DeviceGroupsCell groupIds={device.groupIds} {parkId} names={groupNames} />
        {/if}
        <Button
          variant="ghost"
          size="icon-sm"
          class="rounded-md"
          aria-label="Скопировать ID устройства"
          title="Скопировать ID устройства"
          onclick={copyDeviceId}
        >
          {#if copied}
            <Check class="size-3.5 text-success" aria-hidden="true" />
          {:else}
            <Copy class="size-3.5" aria-hidden="true" />
          {/if}
        </Button>
      </div>
      <p class="text-xs text-muted-foreground empty:sr-only" role="status">
        {copied === true
          ? 'ID скопирован.'
          : copied === false
            ? 'Не удалось скопировать ID. Выделите текст вручную.'
            : ''}
      </p>
      {#snippet actions()}
        <TimeRangePicker bind:value={() => range, changeRange} />
        <Button
          variant="outline"
          class="rounded-md"
          disabled={analysisQuery.isFetching || !range}
          onclick={() => analysisQuery.refetch()}
        >
          <RefreshCw class="size-4" aria-hidden="true" /> Обновить
        </Button>
      {/snippet}
    </PageHeader>

    {#if analysisQuery.isPending}
      <div class="space-y-4" aria-busy="true" aria-label="Загрузка телеметрии">
        <Skeleton class="h-16 w-full" /><Skeleton class="h-48 w-full" /><Skeleton
          class="h-36 w-full"
        />
      </div>
    {:else if analysisQuery.isError && !telemetry}
      <div class="rounded-lg border">
        <FeedbackState
          title="Не удалось загрузить телеметрию"
          description="Проверьте соединение и повторите запрос. Выбранный период сохранится."
          error
        >
          <Button variant="outline" class="rounded-md" onclick={() => analysisQuery.refetch()}
            >Повторить</Button
          >
        </FeedbackState>
      </div>
    {:else if telemetry && range}
      {#if analysisQuery.isError}
        <p class="rounded-md border border-warning/35 bg-warning/5 p-3 text-sm" role="alert">
          Не удалось обновить телеметрию. Показаны последние загруженные данные.
        </p>
      {/if}
      {#key `${range.from.toISOString()}/${range.to.toISOString()}`}
        <div class="overflow-hidden rounded-lg border bg-card">
          <div class="p-4 pb-3 sm:p-5">
            <DeviceLogsTimeline
              logs={telemetry.logs}
              boots={telemetry.boots}
              crashes={telemetry.crashes}
              from={range.from}
              to={range.to}
              bind:activeItemId={activeLogId}
              bind:selectedLevels={selectedLogLevels}
              onSelectLog={(id) => logsConsole?.revealLog(id)}
            />
          </div>
          <DeviceLogsConsole
            bind:this={logsConsole}
            logs={telemetry.logs}
            bind:activeLogId
            bind:selectedLevels={selectedLogLevels}
          />
        </div>
      {/key}
    {/if}
  {/if}
</div>
