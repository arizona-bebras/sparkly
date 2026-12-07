<script lang="ts">
  import { goto } from '$app/navigation';
  import { page } from '$app/state';
  import { Code, ConnectError } from '@connectrpc/connect';
  import { createQuery, useQueryClient } from '@tanstack/svelte-query';
  import { client } from '$proto';
  import PageHeader from '$lib/components/ui/page-header.svelte';
  import FeedbackState from '$lib/components/ui/feedback-state.svelte';
  import SupplyDate from '../supply/SupplyDate.svelte';
  import SupplyDelete from '../supply/SupplyDelete.svelte';
  import SupplyResults from '../supply/SupplyResults.svelte';
  import SupplyValue from '../supply/SupplyValue.svelte';
  import {
    parksQueryOptions,
    releaseQueryOptions,
    supplyHref,
    supplyId,
  } from '../supply/supply-view.js';
  import BuildReleaseCell from './cells/BuildReleaseCell.svelte';

  let { parkId, buildId }: { parkId: string; buildId: string } = $props();
  const queryClient = useQueryClient();
  const parks = createQuery(parksQueryOptions);
  const parkName = $derived(parks.data?.parks.find((park) => park.id === parkId)?.name ?? parkId);
  const valid = $derived(supplyId.test(buildId));
  const buildQuery = createQuery(() => ({
    queryKey: ['builds', parkId, 'detail', buildId],
    enabled: valid,
    retry: false,
    queryFn: async ({ signal }) => {
      const { build } = await client.build.getBuild({ id: buildId }, { signal });
      return build?.parkId === parkId ? build : null;
    },
  }));
  const build = $derived(buildQuery.data);
  const release = createQuery(() => releaseQueryOptions(parkId, build?.releaseId ?? ''));
  const missing = $derived(
    !valid ||
      build === null ||
      (buildQuery.isError && ConnectError.from(buildQuery.error).code === Code.NotFound),
  );
  const listHref = $derived(supplyHref(parkId, 'builds', undefined, page.url.search));

  function afterDelete() {
    const navigation =
      page.url.pathname === supplyHref(parkId, 'builds', buildId)
        ? goto(listHref, { replaceState: true })
        : Promise.resolve();
    void navigation.then(() => {
      queryClient.setQueryData(['builds', parkId, 'detail', buildId], null);
      return queryClient.invalidateQueries({ queryKey: ['builds', parkId] });
    });
  }
</script>

<svelte:head><title>Сборка | Sparkly</title></svelte:head>

<div class="flex min-w-0 flex-col gap-5">
  {#if missing}
    <PageHeader title="Сборка не найдена" />
    <div class="rounded-lg border bg-card">
      <FeedbackState
        title="Нет доступной сборки по этой ссылке"
        description="Проверьте выбранный парк или вернитесь к списку сборок."
      />
    </div>
  {:else}
    <PageHeader
      title={build ? `Сборка …${build.id.slice(-8)}` : 'Сборка'}
      description="Сведения об артефактах и связи с релизом."
    >
      {#snippet actions()}
        {#if build}
          <SupplyDelete
            label="Удалить сборку"
            description="Запись сборки и её ELF-файл будут удалены. Это действие нельзя отменить."
            onDelete={() => client.build.deleteBuild({ id: buildId })}
            onDeleted={afterDelete}
          >
            <div class="min-w-0">
              <dt class="text-xs text-muted-foreground">Парк</dt>
              <dd class="break-all font-medium">{parkName}</dd>
            </div>
            <div class="min-w-0">
              <dt class="text-xs text-muted-foreground">ID сборки</dt>
              <dd class="font-mono text-xs break-all">{build.id}</dd>
            </div>
            <div>
              <dt class="text-xs text-muted-foreground">Релиз</dt>
              <dd class="break-all">{release.data?.version || build.releaseId || 'Без релиза'}</dd>
            </div>
          </SupplyDelete>
        {/if}
      {/snippet}
    </PageHeader>

    <SupplyResults
      pending={buildQuery.isPending}
      error={buildQuery.isError && !build}
      title="Не удалось загрузить сборку"
      retry={() => buildQuery.refetch()}
    >
      {#if build}
        <section
          class="overflow-hidden rounded-lg border bg-card"
          aria-labelledby="build-metadata-heading"
        >
          <h2
            id="build-metadata-heading"
            class="border-b bg-muted/40 px-4 py-3 text-sm font-semibold"
          >
            Сведения о сборке
          </h2>
          <dl class="grid gap-x-6 gap-y-4 p-4 sm:grid-cols-2">
            <div class="min-w-0">
              <dt class="text-xs text-muted-foreground">ID сборки</dt>
              <dd><SupplyValue value={build.id} label="ID сборки" /></dd>
            </div>
            <div class="min-w-0">
              <dt class="text-xs text-muted-foreground">Git-коммит</dt>
              <dd><SupplyValue value={build.commit} label="Git-коммит" /></dd>
            </div>
            <div>
              <dt class="text-xs text-muted-foreground">Версия релиза</dt>
              <dd>
                <BuildReleaseCell
                  {parkId}
                  id={build.releaseId}
                  release={release.data ?? undefined}
                />
              </dd>
            </div>
            <div class="space-y-2">
              <dt class="text-xs text-muted-foreground">Дата создания</dt>
              <dd><SupplyDate value={build.createdAt} /></dd>
            </div>
          </dl>
        </section>
        <section
          class="mt-5 overflow-hidden rounded-lg border bg-card"
          aria-labelledby="build-artifacts-heading"
        >
          <h2
            id="build-artifacts-heading"
            class="border-b bg-muted/40 px-4 py-3 text-sm font-semibold"
          >
            Артефакты
          </h2>
          <dl class="divide-y">
            <div class="grid min-w-0 gap-1 px-4 py-2 sm:grid-cols-[6rem_1fr] sm:items-center">
              <dt class="font-mono text-sm">ELF</dt>
              <dd class="min-w-0"><SupplyValue value={build.elfObjectKey} label="ключ ELF" /></dd>
            </div>
            <div class="grid min-w-0 gap-1 px-4 py-2 sm:grid-cols-[6rem_1fr] sm:items-center">
              <dt class="font-mono text-sm">DWARF</dt>
              <dd class="min-w-0">
                <SupplyValue value={build.dwarfObjectKey} label="ключ DWARF" />
              </dd>
            </div>
          </dl>
        </section>
      {/if}
    </SupplyResults>
  {/if}
</div>
