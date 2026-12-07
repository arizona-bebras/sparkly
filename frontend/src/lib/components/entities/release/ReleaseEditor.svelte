<script lang="ts">
  import { goto } from '$app/navigation';
  import { page } from '$app/state';
  import { Code, ConnectError } from '@connectrpc/connect';
  import { createQuery, useQueryClient } from '@tanstack/svelte-query';
  import type { Release } from '$proto';
  import ReleaseForm from '$lib/components/forms/release/Release.svelte';
  import PageHeader from '$lib/components/ui/page-header.svelte';
  import FeedbackState from '$lib/components/ui/feedback-state.svelte';
  import SupplyResults from '../supply/SupplyResults.svelte';
  import {
    parksQueryOptions,
    releaseQueryOptions,
    supplyHref,
    supplyId,
  } from '../supply/supply-view.js';

  let { parkId, releaseId }: { parkId: string; releaseId?: string } = $props();
  const queryClient = useQueryClient();
  const parks = createQuery(parksQueryOptions);
  const park = $derived(parks.data?.parks.find(({ id }) => id === parkId));
  const query = createQuery(() => releaseQueryOptions(parkId, releaseId ?? ''));
  const release = $derived(query.data);
  const missing = $derived(
    !!releaseId &&
      (!supplyId.test(releaseId) ||
        release === null ||
        (query.isError && ConnectError.from(query.error).code === Code.NotFound)),
  );
  const title = $derived(releaseId ? 'Редактировать релиз' : 'Создать релиз');
  const cancelHref = $derived(supplyHref(parkId, 'releases', releaseId, page.url.search));

  function saved(value: Release) {
    const href = supplyHref(parkId, 'releases', value.id, page.url.search);
    queryClient.setQueryData(releaseQueryOptions(parkId, value.id).queryKey, value);
    void queryClient.invalidateQueries({ queryKey: ['releases', parkId] });
    if (
      page.url.pathname === supplyHref(parkId, 'releases', releaseId ? `${releaseId}/edit` : 'new')
    ) {
      void goto(href, { replaceState: true });
    }
  }
</script>

<svelte:head><title>{title} | Sparkly</title></svelte:head>

<div class="flex min-w-0 flex-col gap-5">
  {#if missing}
    <PageHeader title="Релиз не найден" />
    <div class="rounded-lg border bg-card">
      <FeedbackState
        title="Нет доступного релиза по этой ссылке"
        description="Проверьте выбранный парк или вернитесь к списку релизов."
      />
    </div>
  {:else if parks.isSuccess && !park}
    <PageHeader title="Парк не найден" />
    <div class="rounded-lg border bg-card">
      <FeedbackState
        title="Нет доступа к этому парку"
        description="Выберите доступный парк в навигации."
      />
    </div>
  {:else}
    <PageHeader
      {title}
      description={releaseId
        ? 'Измените название или версию. Связанные сборки сохранятся.'
        : 'Создайте запись о версии прошивки в выбранном парке.'}
    />
    <SupplyResults
      pending={parks.isPending || (!!releaseId && query.isPending)}
      error={(parks.isError && !park) || (!!releaseId && query.isError && !release)}
      title={!park ? 'Не удалось загрузить парк' : 'Не удалось загрузить релиз'}
      retry={() => (park ? query.refetch() : parks.refetch())}
    >
      {#if park}
        <ReleaseForm
          {parkId}
          parkName={park.name}
          release={release ?? undefined}
          {cancelHref}
          onSuccess={saved}
        />
      {/if}
    </SupplyResults>
  {/if}
</div>
