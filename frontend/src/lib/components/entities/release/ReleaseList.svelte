<script lang="ts">
  import { page } from '$app/state';
  import { createQuery, keepPreviousData, useQueryClient } from '@tanstack/svelte-query';
  import { History, List, Plus, RefreshCw } from '@lucide/svelte';
  import { Button, buttonVariants } from '$lib/components/ui/button/index.js';
  import * as Dialog from '$lib/components/ui/dialog/index.js';
  import DataTable from '$lib/components/ui/data-table/data-table.svelte';
  import FeedbackState from '$lib/components/ui/feedback-state.svelte';
  import PageHeader from '$lib/components/ui/page-header.svelte';
  import ReleaseForm from '$lib/components/forms/release/Release.svelte';
  import SupplyFilters from '../supply/SupplyFilters.svelte';
  import SupplyResults from '../supply/SupplyResults.svelte';
  import {
    changeSupplyFilters,
    changeSupplyPage,
    releasesQueryOptions,
    supplyDateRange,
    supplyHref,
    supplyPageIndex,
    supplyPageSize,
    updateSupplyRange,
  } from '../supply/supply-view.js';
  import { releaseColumns } from './columns.js';
  import ReleaseTimeline from './ReleaseTimeline.svelte';

  let { parkId }: { parkId: string } = $props();
  const queryClient = useQueryClient();
  let isCreateOpen = $state(false);
  const search = $derived(page.url.searchParams);
  const name = $derived(search.get('q')?.trim() ?? '');
  const version = $derived(search.get('version')?.trim() ?? '');
  const from = $derived(search.get('from') ?? '');
  const to = $derived(search.get('to') ?? '');
  const range = $derived(supplyDateRange(from, to));
  const filtered = $derived(!!(name || version || range));
  const history = $derived(search.get('view') !== 'table');

  const query = createQuery(() => ({
    ...releasesQueryOptions(parkId, name, version, from, to),
    placeholderData: keepPreviousData,
    retry: false,
  }));
  const releases = $derived(query.data ?? []);
  const columns = releaseColumns(() => page.url.search);

  function viewHref(showHistory: boolean) {
    const params = new URLSearchParams(search);
    if (showHistory) params.delete('view');
    else params.set('view', 'table');
    const queryString = params.toString();
    return supplyHref(parkId, 'releases', undefined, queryString ? `?${queryString}` : '');
  }
</script>

<svelte:head><title>Релизы | Sparkly</title></svelte:head>

<div class="flex min-w-0 flex-col gap-5">
  <PageHeader
    title="Релизы"
    description="Сравнивайте версии прошивок и переходите к связанным сборкам."
  >
    {#snippet actions()}
      <Button
        variant="outline"
        class="rounded-md max-sm:h-11"
        disabled={query.isFetching}
        onclick={() => query.refetch()}
      >
        <RefreshCw class="size-4" aria-hidden="true" /> Обновить
      </Button>
      <Button class="cursor-pointer rounded-md max-sm:h-11" onclick={() => (isCreateOpen = true)}>
        <Plus class="size-4" aria-hidden="true" /> Создать релиз
      </Button>
    {/snippet}
  </PageHeader>

  <div class="flex flex-wrap items-start justify-between gap-3">
    <SupplyFilters
      value={name}
      label="Поиск по названию"
      placeholder="Название релиза"
      secondary={{ value: version, label: 'Поиск по версии', placeholder: 'Версия' }}
      {range}
      {filtered}
      onApply={(q, v, dateRange) =>
        changeSupplyFilters({ q, version: v, ...updateSupplyRange(dateRange) })}
      onReset={() => changeSupplyFilters({ q: '', version: '', from: '', to: '' })}
    />
    <nav
      aria-label="Вид списка релизов"
      class="inline-flex shrink-0 gap-0.5 rounded-lg border bg-card p-0.5"
    >
      <a
        href={viewHref(true)}
        aria-current={history ? 'page' : undefined}
        class={buttonVariants({
          variant: history ? 'secondary' : 'ghost',
          size: 'sm',
          class: 'rounded-md max-sm:h-11',
        })}
      >
        <History class="size-4" aria-hidden="true" /> История
      </a>
      <a
        href={viewHref(false)}
        aria-current={!history ? 'page' : undefined}
        class={buttonVariants({
          variant: !history ? 'secondary' : 'ghost',
          size: 'sm',
          class: 'rounded-md max-sm:h-11',
        })}
      >
        <List class="size-4" aria-hidden="true" /> Таблица
      </a>
    </nav>
  </div>

  {#snippet empty()}
    {#if filtered}
      <FeedbackState
        title="Релизы не найдены"
        description="Измените название, версию или дату создания, чтобы расширить результаты."
      />
    {:else}
      <FeedbackState
        title="Релизов пока нет"
        description="Создайте запись о первой версии прошивки в этом парке."
      />
    {/if}
  {/snippet}

  <SupplyResults
    pending={query.isPending}
    updating={query.isPlaceholderData}
    error={query.isError}
    title="Не удалось загрузить релизы"
    retry={() => query.refetch()}
  >
    {#if history}
      {#if releases.length}
        <ReleaseTimeline {parkId} {releases} {filtered} search={page.url.search} />
      {:else}
        <div class="rounded-lg border bg-card">{@render empty()}</div>
      {/if}
    {:else}
      <DataTable
        data={releases}
        {columns}
        showSearch={false}
        {empty}
        pageControl={{
          pageIndex: supplyPageIndex(search, releases.length),
          pageSize: supplyPageSize,
          onChange: changeSupplyPage,
        }}
      />
    {/if}
  </SupplyResults>
</div>

<Dialog.Root bind:open={isCreateOpen}>
  <Dialog.Content class="sm:max-w-md">
    <Dialog.Header>
      <Dialog.Title>Создать релиз</Dialog.Title>
      <Dialog.Description>
        Укажите версию и название для создания нового релиза устройств парка.
      </Dialog.Description>
    </Dialog.Header>

    <ReleaseForm
      {parkId}
      onSuccess={() => {
        isCreateOpen = false;
        void queryClient.invalidateQueries({ queryKey: ['releases', parkId] });
      }}
    />
  </Dialog.Content>
</Dialog.Root>
