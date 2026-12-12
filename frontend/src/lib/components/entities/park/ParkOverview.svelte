<script lang="ts">
  import { createQuery } from '@tanstack/svelte-query';
  import { Activity, ArrowRight, CircleAlert, Cpu, RefreshCw } from '@lucide/svelte';
  import { client } from '$proto';
  import { Button } from '$lib/components/ui/button/index.js';
  import FeedbackState from '$lib/components/ui/feedback-state.svelte';
  import PageHeader from '$lib/components/ui/page-header.svelte';
  import { Skeleton } from '$lib/components/ui/skeleton/index.js';
  import { receivedTime } from '../device/device-view.js';
  import IssueDate from '../issue/cells/IssueDateCell.svelte';
  import IssueSeverity from '../issue/cells/IssueSeverityCell.svelte';
  import { issuesQueryOptions, sortIssues } from '../issue/issue-view.js';
  import SupplyDate from '../supply/SupplyDate.svelte';
  import { parksQueryOptions, releasesQueryOptions } from '../supply/supply-view.js';
  import ParkPreview from './ParkPreview.svelte';

  let { parkId }: { parkId: string } = $props();
  const base = $derived(`/control-panel/${parkId}`);
  const setupHref = $derived(`${base}/settings#onboarding`);
  const parks = createQuery(() => ({ ...parksQueryOptions(), staleTime: 0 }));
  const park = $derived(parks.data?.parks.find(({ id }) => id === parkId));
  const hasDevices = $derived((park?.deviceCount ?? 0) > 0);
  const issues = createQuery(() => ({
    ...issuesQueryOptions(parkId),
    enabled: !!park,
    select: ({ issues }) => sortIssues(issues, 'recent').slice(0, 3),
  }));
  const releases = createQuery(() => ({
    ...releasesQueryOptions(parkId),
    enabled: !!park,
    select: (rows) => rows.slice(0, 3),
  }));
  const telemetry = createQuery(() => ({
    queryKey: ['park-telemetry', parkId],
    queryFn: ({ signal }) => client.analytics.getDevicesSummary({ parkId }, { signal }),
    enabled: hasDevices,
    staleTime: 0,
    retry: false,
  }));
  const lastPacket = $derived.by(() => {
    let latest;
    for (const { lastSeenAt } of telemetry.data?.devices ?? []) {
      if (
        lastSeenAt &&
        (!latest ||
          lastSeenAt.seconds > latest.seconds ||
          (lastSeenAt.seconds === latest.seconds && lastSeenAt.nanos > latest.nanos))
      )
        latest = lastSeenAt;
    }
    return receivedTime(latest);
  });
  const checkedAt = $derived(receivedTime(telemetry.data?.timestamp));
  const refreshing = $derived(
    parks.isFetching || issues.isFetching || releases.isFetching || telemetry.isFetching,
  );

  function refresh() {
    void parks.refetch();
    if (park) {
      void issues.refetch();
      void releases.refetch();
      if (hasDevices) void telemetry.refetch();
    }
  }
</script>

<div class="flex min-w-0 flex-col gap-6">
  <PageHeader title="Обзор парка" description={park?.name ?? 'Проблемы, релизы и приём телеметрии'}>
    {#snippet actions()}
      {#if park}
        <Button
          variant="outline"
          class="rounded-md max-sm:h-11"
          disabled={refreshing}
          onclick={refresh}
        >
          <RefreshCw class={refreshing ? 'motion-safe:animate-spin' : ''} aria-hidden="true" />
          {refreshing ? 'Обновляем…' : 'Обновить'}
        </Button>
      {/if}
    {/snippet}
  </PageHeader>

  {#if parks.isPending}
    <div class="space-y-3 rounded-lg border p-5" aria-busy="true" aria-label="Загрузка парка">
      <Skeleton class="h-5 w-48 max-w-full" />
      <Skeleton class="h-4 w-72 max-w-full" />
    </div>
  {:else if !park}
    <div class="rounded-lg border bg-card">
      {#if parks.isError}
        <FeedbackState
          title="Не удалось загрузить парк"
          description="Повторите запрос к списку парков."
          error
        >
          <Button variant="outline" disabled={parks.isFetching} onclick={() => parks.refetch()}
            >Повторить</Button
          >
        </FeedbackState>
      {:else}
        <FeedbackState
          title="Парк недоступен"
          description="Проверьте ссылку или выберите парк, к которому у вас есть доступ."
        >
          <Button href="/" variant="outline">К списку парков</Button>
        </FeedbackState>
      {/if}
    </div>
  {:else}
    {#if parks.isError}
      <p class="rounded-md border border-warning/35 bg-warning/5 p-3 text-sm" role="alert">
        Не удалось обновить реестр парка. Показаны последние загруженные данные об устройствах.
      </p>
    {/if}

    {#if !hasDevices}
      <section
        aria-labelledby="first-device"
        class="grid gap-6 rounded-lg border bg-card p-5 lg:grid-cols-[1.05fr_1fr] lg:gap-8 lg:p-6"
      >
        <div class="flex min-w-0 flex-col items-start gap-3">
          <Cpu class="size-6 text-signal" aria-hidden="true" />
          <div class="space-y-1.5">
            <h2 id="first-device" class="text-xl font-semibold tracking-tight">
              Подключите первое устройство
            </h2>
            <p class="max-w-[48ch] text-sm text-muted-foreground">
              В парке ещё нет зарегистрированных устройств. После первого пакета здесь появится
              время приёма, а в карточке устройства — доступные события.
            </p>
          </div>
          <Button href={setupHref} class="mt-1 rounded-md max-sm:h-11">
            Открыть инструкцию <ArrowRight aria-hidden="true" />
          </Button>
        </div>
        <ol class="grid gap-4 border-t pt-5 text-sm lg:border-t-0 lg:border-l lg:pt-0 lg:pl-8">
          {#each [['Возьмите токен парка', 'Он нужен только для регистрации устройства.'], ['Запустите агент', 'Для первого запуска подойдёт пример на Linux.'], ['Проверьте приём', 'После отправки пакета вернитесь сюда и нажмите «Обновить».']] as [title, description], index (title)}
            <li class="grid grid-cols-[1.5rem_1fr] gap-x-3 gap-y-0.5">
              <span
                class="row-span-2 grid size-6 place-items-center rounded-full border text-xs tabular-nums text-muted-foreground"
                aria-hidden="true">{index + 1}</span
              >
              <span class="font-medium">{title}</span>
              <span class="text-muted-foreground">{description}</span>
            </li>
          {/each}
        </ol>
      </section>
    {/if}

    <div class="grid min-w-0 items-start gap-5 lg:grid-cols-[minmax(0,1.3fr)_minmax(0,1fr)]">
      <ParkPreview
        title="Открытые проблемы"
        description="По последнему появлению"
        href={`${base}/issues`}
        linkText="Все открытые"
        pending={issues.isPending}
        error={issues.isError}
        hasData={!!issues.data}
      >
        {#if issues.data?.length}
          <ul class="divide-y">
            {#each issues.data as issue (issue.id)}
              <li
                class="flex min-w-0 flex-wrap items-baseline justify-between gap-x-3 gap-y-1 px-4 py-2.5 text-sm"
              >
                <div class="min-w-0 basis-full sm:basis-auto sm:flex-1">
                  <a
                    class="inline-block min-h-6 font-medium text-signal [overflow-wrap:anywhere] hover:underline"
                    href={`${base}/issues/${issue.id}`}>{issue.title}</a
                  >
                  <div class="mt-0.5 text-xs"><IssueSeverity severity={issue.severity} /></div>
                </div>
                <IssueDate value={issue.lastAt} />
              </li>
            {/each}
          </ul>
        {:else}
          <p class="px-4 py-4 text-sm text-muted-foreground">Открытых проблем в списке нет.</p>
        {/if}
      </ParkPreview>
      <ParkPreview
        title="Недавние релизы"
        description="По дате создания"
        href={`${base}/releases`}
        linkText="Все релизы"
        pending={releases.isPending}
        error={releases.isError}
        hasData={!!releases.data}
      >
        {#if releases.data?.length}
          <ul class="divide-y">
            {#each releases.data as release (release.id)}
              <li
                class="flex min-w-0 flex-wrap items-baseline justify-between gap-x-3 gap-y-1 px-4 py-2.5 text-sm"
              >
                <div class="min-w-0 flex-1">
                  <a
                    class="inline-block min-h-6 font-medium text-signal [overflow-wrap:anywhere] hover:underline"
                    href={`${base}/releases/${release.id}`}>{release.name}</a
                  >
                  <p class="font-mono text-xs break-all text-muted-foreground">{release.version}</p>
                </div>
                <SupplyDate value={release.createdAt} />
              </li>
            {/each}
          </ul>
        {:else}
          <p class="px-4 py-4 text-sm text-muted-foreground">В парке ещё нет релизов.</p>
        {/if}
      </ParkPreview>
    </div>

    {#if hasDevices}
      <section aria-labelledby="fleet-summary" class="rounded-lg border bg-card">
        <h2 id="fleet-summary" class="border-b px-4 py-3 text-base font-semibold">
          Устройства и телеметрия
        </h2>
        <div
          class="grid divide-y md:grid-cols-[minmax(0,1fr)_minmax(0,2fr)] md:divide-x md:divide-y-0"
        >
          <div class="space-y-1 px-4 py-3">
            <h3 class="flex items-center gap-2 text-sm font-medium">
              <Cpu class="size-4 text-muted-foreground" aria-hidden="true" /> Зарегистрировано
            </h3>
            <a
              class="inline-flex min-h-8 items-center gap-2 rounded-sm text-sm font-medium text-signal hover:underline max-sm:min-h-11"
              href={`${base}/devices`}
            >
              Устройства: {park.deviceCount.toLocaleString('ru-RU')}
              <ArrowRight class="size-3.5" aria-hidden="true" />
            </a>
            <p class="text-xs text-muted-foreground">Всего в реестре парка.</p>
          </div>
          <div
            class="min-w-0 space-y-1.5 px-4 py-3"
            aria-live="polite"
            aria-busy={telemetry.isFetching}
          >
            <h3 class="flex items-center gap-2 text-sm font-medium">
              <Activity class="size-4 text-muted-foreground" aria-hidden="true" /> Приём телеметрии
            </h3>
            {#if telemetry.isPending}
              <Skeleton class="h-5 w-52 max-w-full" aria-label="Проверяем приём телеметрии" />
            {:else}
              {#if telemetry.isError}
                <p class="flex items-center gap-2 text-sm text-destructive" role="alert">
                  <CircleAlert class="size-4 shrink-0" aria-hidden="true" /> Не удалось проверить приём
                  телеметрии.
                </p>
              {/if}
              {#if telemetry.data}
                {#if lastPacket}
                  <p class="text-sm">
                    Последний сохранённый пакет:
                    <time
                      datetime={lastPacket.iso}
                      title={lastPacket.iso}
                      class="font-medium tabular-nums">{lastPacket.label}</time
                    >
                  </p>
                {:else if telemetry.data.devices.length}
                  <p class="text-sm">Время последнего пакета не указано.</p>
                {:else}
                  <p class="text-sm">Пакеты ещё не найдены.</p>
                  <p class="text-sm text-muted-foreground">
                    Проверьте адрес приёма и попробуйте отправить пакет ещё раз.
                    <a class="text-signal underline underline-offset-2" href={setupHref}
                      >Настройки подключения</a
                    >
                  </p>
                {/if}
                {#if checkedAt}
                  <p class="text-xs text-muted-foreground">
                    {telemetry.isError ? 'Последняя успешная проверка' : 'Проверено'}:
                    <time datetime={checkedAt.iso} title={checkedAt.iso}>{checkedAt.label}</time>
                  </p>
                {/if}
              {/if}
            {/if}
          </div>
        </div>
      </section>
    {/if}
  {/if}
</div>
