<script lang="ts">
  import { page } from '$app/state';
  import {
    createMutation,
    createQuery,
    keepPreviousData,
    useQueryClient,
  } from '@tanstack/svelte-query';
  import { RefreshCw } from '@lucide/svelte';
  import { Button } from '$lib/components/ui/button/index.js';
  import * as Dialog from '$lib/components/ui/dialog/index.js';
  import DataTable from '$lib/components/ui/data-table/data-table.svelte';
  import FeedbackState from '$lib/components/ui/feedback-state.svelte';
  import PageHeader from '$lib/components/ui/page-header.svelte';
  import { client, type Build } from '$proto';
  import SupplyFilters from '../supply/SupplyFilters.svelte';
  import SupplyResults from '../supply/SupplyResults.svelte';
  import {
    buildsQueryOptions,
    changeSupplyFilters,
    changeSupplyPage,
    releasesQueryOptions,
    supplyDateRange,
    supplyId,
    supplyPageIndex,
    supplyPageSize,
    updateSupplyRange,
  } from '../supply/supply-view.js';
  import { buildColumns } from './columns.js';

  let { parkId }: { parkId: string } = $props();
  const queryClient = useQueryClient();
  let deletingBuild = $state<Build | null>(null);
  const search = $derived(page.url.searchParams);
  const commit = $derived(search.get('q')?.trim() ?? '');
  const requestedRelease = $derived(search.get('release') ?? '');
  const releaseId = $derived(supplyId.test(requestedRelease) ? requestedRelease : '');
  const from = $derived(search.get('from') ?? '');
  const to = $derived(search.get('to') ?? '');
  const dateRange = $derived(supplyDateRange(from, to));
  const filtered = $derived(!!(commit || releaseId || dateRange));
  let draftRelease = $state('');
  $effect(() => {
    draftRelease = releaseId;
  });

  const buildsQuery = createQuery(() => ({
    ...buildsQueryOptions(parkId, releaseId, commit, from, to),
    placeholderData: keepPreviousData,
    retry: false,
  }));
  const releaseQuery = createQuery(() => ({ ...releasesQueryOptions(parkId), retry: false }));
  const releases = $derived(releaseQuery.data ?? []);
  const releasesById = $derived(new Map(releases.map((release) => [release.id, release])));
  const deleteMutation = createMutation(() => ({
    mutationKey: ['deleteBuild', parkId],
    mutationFn: async (id: string) => {
      return await client.build.deleteBuild({ id });
    },
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ['builds', parkId] });
    },
  }));

  const builds = $derived(buildsQuery.data ?? []);
  const columns = buildColumns(
    () => page.url.search,
    () => releasesById,
    (build) => {
      deletingBuild = build;
    },
  );

  function reset() {
    draftRelease = '';
    changeSupplyFilters({ q: '', release: '', from: '', to: '' });
  }
</script>

<svelte:head><title>Сборки | Sparkly</title></svelte:head>

<div class="flex min-w-0 flex-col gap-5">
  <PageHeader
    title="Сборки"
    description="Артефакты прошивки, Git-коммиты и связанные релизы этого парка."
  >
    {#snippet actions()}
      <Button
        variant="outline"
        class="rounded-md max-sm:h-11"
        disabled={buildsQuery.isFetching || releaseQuery.isFetching}
        onclick={() => {
          void buildsQuery.refetch();
          void releaseQuery.refetch();
        }}
      >
        <RefreshCw class="size-4" aria-hidden="true" /> Обновить
      </Button>
    {/snippet}
  </PageHeader>

  {#snippet releaseFilter()}
    <select
      aria-label="Релиз"
      class="h-9 min-w-0 max-w-56 rounded-md border bg-background px-2.5 text-sm focus-visible:outline-ring max-sm:h-11"
      bind:value={draftRelease}
    >
      <option value="">Все релизы</option>
      {#if draftRelease && !releasesById.has(draftRelease)}
        <option value={draftRelease}>Релиз · {draftRelease.slice(-8)}</option>
      {/if}
      {#each releases as release (release.id)}
        <option value={release.id}>{release.version} · {release.name}</option>
      {/each}
    </select>
  {/snippet}

  <SupplyFilters
    value={commit}
    label="Поиск по Git-коммиту"
    placeholder="Git-коммит"
    range={dateRange}
    filtered={filtered || !!draftRelease}
    filters={releaseFilter}
    onApply={(q, _, range) =>
      changeSupplyFilters({ q, release: draftRelease, ...updateSupplyRange(range) })}
    onReset={reset}
  />
  {#if releaseQuery.isError}
    <div class="flex flex-wrap items-center gap-2 text-sm text-muted-foreground" role="status">
      <span>Не удалось загрузить версии релизов. Список сборок доступен.</span>
      <Button variant="outline" size="sm" class="rounded-md" onclick={() => releaseQuery.refetch()}
        >Повторить загрузку релизов</Button
      >
    </div>
  {/if}

  <SupplyResults
    pending={buildsQuery.isPending}
    updating={buildsQuery.isPlaceholderData}
    error={buildsQuery.isError}
    title="Не удалось загрузить сборки"
    retry={() => buildsQuery.refetch()}
  >
    <DataTable
      data={builds}
      {columns}
      showSearch={false}
      pageControl={{
        pageIndex: supplyPageIndex(search, builds.length),
        pageSize: supplyPageSize,
        onChange: changeSupplyPage,
      }}
    >
      {#snippet empty()}
        {#if filtered}
          <FeedbackState
            title="Сборки не найдены"
            description="Измените Git-коммит, релиз или дату создания, чтобы расширить результаты."
          />
        {:else}
          <FeedbackState
            title="Сборок пока нет"
            description="Загруженные через API артефакты прошивки появятся в этом списке."
          />
        {/if}
      {/snippet}
    </DataTable>
  </SupplyResults>
</div>

<Dialog.Root
  open={!!deletingBuild}
  onOpenChange={(open) => {
    if (!open) deletingBuild = null;
  }}
>
  <Dialog.Content class="sm:max-w-md">
    <Dialog.Header>
      <Dialog.Title>Удалить сборку</Dialog.Title>
      <Dialog.Description>
        Вы уверены, что хотите удалить эту сборку? Это действие нельзя отменить.
      </Dialog.Description>
    </Dialog.Header>

    <Dialog.Footer class="gap-2 sm:gap-0">
      <Button variant="outline" onclick={() => (deletingBuild = null)}>Отмена</Button>
      <Button
        variant="destructive"
        disabled={deleteMutation.isPending}
        onclick={async () => {
          if (deletingBuild) {
            await deleteMutation.mutateAsync(deletingBuild.id);
            deletingBuild = null;
          }
        }}
      >
        Удалить
      </Button>
    </Dialog.Footer>
  </Dialog.Content>
</Dialog.Root>
