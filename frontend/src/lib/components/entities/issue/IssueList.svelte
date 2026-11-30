<script lang="ts">
  import { goto } from '$app/navigation';
  import { page } from '$app/state';
  import { client } from '$proto';
  import { createQuery } from '@tanstack/svelte-query';
  import { RefreshCw } from '@lucide/svelte';
  import { Button } from '$lib/components/ui/button/index.js';
  import DataTable from '$lib/components/ui/data-table/data-table.svelte';
  import FeedbackState from '$lib/components/ui/feedback-state.svelte';
  import PageHeader from '$lib/components/ui/page-header.svelte';
  import { Skeleton } from '$lib/components/ui/skeleton/index.js';
  import { createColumns } from './columns.js';
  import IssueFilters from './IssueFilters.svelte';
  import { issueTimeBounds, readIssueView, sortIssues } from './issue-view.js';

  let { parkId }: { parkId: string } = $props();

  const pageSize = 10;
  const columns = createColumns(() => page.url.search);
  const view = $derived(readIssueView(page.url.searchParams));
  const severity = $derived(view.severities.length === 1 ? view.severities[0] : undefined);
  const from = $derived(view.range?.start?.toString());
  const to = $derived(view.range?.end?.toString());
  const hasFilters = $derived(Boolean(view.search || view.range || view.severities.length));

  const issuesQuery = createQuery(() => {
    const request = {
      parkId,
      title: view.search || undefined,
      isResolved: view.status === 'all' ? undefined : view.status === 'resolved',
      severity,
      ...issueTimeBounds(view.range),
    };

    return {
      queryKey: ['issues', parkId, view.status, severity, from, to, request.title],
      queryFn: ({ signal }) => client.issue.getIssues(request, { signal }),
      placeholderData: (previous, previousQuery) =>
        previousQuery?.queryKey[1] === request.parkId ? previous : undefined,
      staleTime: 60_000,
      enabled: !!parkId,
    };
  });

  const issues = $derived.by(() => {
    const rows = issuesQuery.data?.issues;
    if (!rows?.length) return [];
    return sortIssues(
      view.severities.length > 1
        ? rows.filter((row) => view.severities.includes(row.severity))
        : rows,
      view.sort,
    );
  });

  const pageIndex = $derived(
    Math.min(view.pageIndex, Math.max(0, Math.ceil(issues.length / pageSize) - 1)),
  );

  function updateView(values: Record<string, string | undefined>, resetPage = true) {
    const next = new URL(page.url);
    if (resetPage) next.searchParams.delete('page');
    for (const [key, value] of Object.entries(values)) {
      if (value) next.searchParams.set(key, value);
      else next.searchParams.delete(key);
    }
    if (next.search !== page.url.search) {
      void goto(next, { replaceState: true, noScroll: true, keepFocus: true });
    }
  }

  function resetFilters() {
    updateView({ q: undefined, severity: undefined, from: undefined, to: undefined });
  }
</script>

<div class="flex min-w-0 flex-col gap-5">
  <PageHeader title="Проблемы" description="Сбои и ошибки устройств в этом парке.">
    {#snippet actions()}
      <Button
        variant="outline"
        class="cursor-pointer rounded-md max-sm:h-11"
        disabled={issuesQuery.isFetching}
        onclick={() => issuesQuery.refetch()}
      >
        <RefreshCw class={issuesQuery.isFetching ? 'motion-safe:animate-spin' : ''} />
        Обновить
      </Button>
    {/snippet}
  </PageHeader>

  <IssueFilters
    {view}
    onStatus={(status) => updateView({ status: status === 'open' ? undefined : status })}
    onSearch={(q) => updateView({ q: q.trim() || undefined })}
    onSeverities={(severities) => updateView({ severity: severities.join(',') || undefined })}
    onRange={(range) => updateView({ from: range?.start?.toString(), to: range?.end?.toString() })}
    onSort={(sort) => updateView({ sort: sort === 'recent' ? undefined : sort })}
    onReset={resetFilters}
  />

  {#if issuesQuery.isError && !issuesQuery.data}
    <div class="rounded-lg border">
      <FeedbackState
        title="Не удалось загрузить проблемы"
        description="Обновите список. Поиск и фильтры сохранятся."
        error
      >
        <Button
          variant="outline"
          class="rounded-md"
          onclick={() => issuesQuery.refetch()}
          disabled={issuesQuery.isFetching}>Повторить</Button
        >
      </FeedbackState>
    </div>
  {:else if issuesQuery.isPending}
    <div class="overflow-hidden rounded-lg border" aria-busy="true" aria-label="Загрузка проблем">
      <div class="h-10 border-b bg-muted"></div>
      {#each [0, 1, 2, 3, 4] as row (row)}
        <div class="flex items-center gap-6 border-b px-3 py-4 last:border-b-0">
          <Skeleton class="h-4 w-2/5 rounded-sm" />
          <Skeleton class="h-4 w-1/6 rounded-sm" />
          <Skeleton class="h-4 w-1/5 rounded-sm" />
        </div>
      {/each}
    </div>
  {:else}
    {#if issuesQuery.isError}
      <p class="rounded-md border border-warning/35 bg-warning/5 p-3 text-sm" role="alert">
        Не удалось обновить список. Показаны последние загруженные данные.
      </p>
    {/if}
    <div class="relative" aria-busy={issuesQuery.isPlaceholderData}>
      {#if issuesQuery.isPlaceholderData}
        <div
          class="pointer-events-none absolute inset-x-0 top-0 z-10 flex justify-center"
          role="status"
        >
          <span class="rounded-b-md border border-t-0 bg-background px-3 py-1 text-sm"
            >Применяем фильтры…</span
          >
        </div>
      {/if}
      <div inert={issuesQuery.isPlaceholderData} class:opacity-60={issuesQuery.isPlaceholderData}>
        <DataTable
          data={issues}
          {columns}
          showSearch={false}
          pageControl={{
            pageIndex,
            pageSize,
            onChange: (index) => updateView({ page: index ? String(index + 1) : undefined }, false),
          }}
        >
          {#snippet empty()}
            {#if hasFilters}
              <FeedbackState
                title="Ничего не найдено"
                description="Измените запрос или сбросьте фильтры."
              >
                <Button variant="outline" class="rounded-md" onclick={resetFilters}
                  >Сбросить фильтры</Button
                >
              </FeedbackState>
            {:else if view.status !== 'all'}
              <FeedbackState
                title={view.status === 'open' ? 'Открытых проблем нет' : 'Решённых проблем нет'}
                description="Перейдите к полному списку, чтобы проверить остальные статусы."
              >
                <Button
                  variant="outline"
                  class="rounded-md"
                  onclick={() => updateView({ status: 'all' })}
                >
                  Все проблемы
                </Button>
              </FeedbackState>
            {:else}
              <FeedbackState
                title="Проблем пока нет"
                description="В этом парке ещё не зарегистрировано ни одной проблемы."
              />
            {/if}
          {/snippet}
        </DataTable>
      </div>
    </div>
  {/if}
</div>
