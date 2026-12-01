<script lang="ts">
  import { goto } from '$app/navigation';
  import { page } from '$app/state';
  import { Code, ConnectError } from '@connectrpc/connect';
  import { createQuery, useQueryClient } from '@tanstack/svelte-query';
  import { Pencil } from '@lucide/svelte';
  import { client } from '$proto';
  import { buttonVariants } from '$lib/components/ui/button/index.js';
  import PageHeader from '$lib/components/ui/page-header.svelte';
  import FeedbackState from '$lib/components/ui/feedback-state.svelte';
  import BuildNameCell from '../build/cells/BuildNameCell.svelte';
  import SupplyDate from '../supply/SupplyDate.svelte';
  import SupplyDelete from '../supply/SupplyDelete.svelte';
  import SupplyResults from '../supply/SupplyResults.svelte';
  import SupplyValue from '../supply/SupplyValue.svelte';
  import {
    buildsQueryOptions,
    parksQueryOptions,
    releaseQueryOptions,
    supplyHref,
    supplyId,
  } from '../supply/supply-view.js';

  let { parkId, releaseId }: { parkId: string; releaseId: string } = $props();
  const queryClient = useQueryClient();
  const parks = createQuery(parksQueryOptions);
  const parkName = $derived(parks.data?.parks.find((park) => park.id === parkId)?.name ?? parkId);
  const query = createQuery(() => releaseQueryOptions(parkId, releaseId));
  const release = $derived(query.data);
  const buildsQuery = createQuery(() => ({
    ...buildsQueryOptions(parkId, releaseId),
    enabled: !!release,
    retry: false,
  }));
  const builds = $derived(buildsQuery.data ?? []);
  const missing = $derived(
    !supplyId.test(releaseId) ||
      release === null ||
      (query.isError && ConnectError.from(query.error).code === Code.NotFound),
  );
  const listHref = $derived(supplyHref(parkId, 'releases', undefined, page.url.search));
  const buildsSearch = $derived(`?release=${releaseId}`);
  const buildsHref = $derived(supplyHref(parkId, 'builds', undefined, buildsSearch));

  function afterDelete() {
    const navigation =
      page.url.pathname === supplyHref(parkId, 'releases', releaseId)
        ? goto(listHref, { replaceState: true })
        : Promise.resolve();
    void navigation.then(() => {
      queryClient.setQueryData(releaseQueryOptions(parkId, releaseId).queryKey, null);
      return Promise.all([
        queryClient.invalidateQueries({ queryKey: ['releases', parkId] }),
        queryClient.invalidateQueries({ queryKey: ['builds', parkId] }),
      ]);
    });
  }
</script>

<svelte:head><title>{release?.name || 'Релиз'} | Sparkly</title></svelte:head>

<div class="flex min-w-0 flex-col gap-5">
  {#if missing}
    <PageHeader title="Релиз не найден" />
    <div class="rounded-lg border bg-card">
      <FeedbackState
        title="Нет доступного релиза по этой ссылке"
        description="Проверьте выбранный парк или вернитесь к списку релизов."
      />
    </div>
  {:else}
    <PageHeader
      title={release?.name || 'Релиз'}
      description="Версия прошивки и связанные сборки этого парка."
    >
      {#snippet actions()}
        {#if release}
          <a
            href={supplyHref(parkId, 'releases', `${releaseId}/edit`, page.url.search)}
            class={buttonVariants({ variant: 'outline', class: 'rounded-md max-sm:h-11' })}
          >
            <Pencil class="size-4" aria-hidden="true" /> Редактировать
          </a>
          <SupplyDelete
            label="Удалить релиз"
            description="Запись релиза и записи всех привязанных сборок будут удалены. Установленная на устройствах прошивка не изменится."
            onDelete={() => client.release.deleteRelease({ id: releaseId })}
            onDeleted={afterDelete}
          >
            <div class="min-w-0">
              <dt class="text-xs text-muted-foreground">Парк</dt>
              <dd class="break-all font-medium">{parkName}</dd>
            </div>
            <div class="min-w-0">
              <dt class="text-xs text-muted-foreground">Релиз</dt>
              <dd class="break-all">{release.name} · <code>{release.version}</code></dd>
            </div>
            <div>
              <dt class="text-xs text-muted-foreground">Записи сборок</dt>
              <dd>{buildsQuery.isSuccess ? builds.length : 'Все привязанные сборки'}</dd>
            </div>
          </SupplyDelete>
        {/if}
      {/snippet}
    </PageHeader>

    <SupplyResults
      pending={query.isPending}
      error={query.isError && !release}
      title="Не удалось загрузить релиз"
      retry={() => query.refetch()}
    >
      {#if release}
        <section
          class="overflow-hidden rounded-lg border bg-card"
          aria-labelledby="release-metadata-heading"
        >
          <h2
            id="release-metadata-heading"
            class="border-b bg-muted/40 px-4 py-3 text-sm font-semibold"
          >
            Сведения о релизе
          </h2>
          <dl class="grid gap-x-6 gap-y-4 p-4 sm:grid-cols-2">
            <div class="space-y-2">
              <dt class="text-xs text-muted-foreground">Версия</dt>
              <dd>
                <code class="font-mono text-sm break-all">{release.version || 'Не указана'}</code>
              </dd>
            </div>
            <div class="space-y-2">
              <dt class="text-xs text-muted-foreground">Дата создания</dt>
              <dd><SupplyDate value={release.createdAt} /></dd>
            </div>
            <div class="min-w-0">
              <dt class="text-xs text-muted-foreground">ID релиза</dt>
              <dd><SupplyValue value={release.id} label="ID релиза" /></dd>
            </div>
            <div class="space-y-2">
              <dt class="text-xs text-muted-foreground">Целевая группа</dt>
              <dd class="text-sm text-muted-foreground">Не назначается при создании релиза.</dd>
            </div>
          </dl>
        </section>

        <section class="mt-5 space-y-3" aria-labelledby="release-builds-heading">
          <div class="flex flex-wrap items-center justify-between gap-2">
            <h2 id="release-builds-heading" class="font-semibold">Связанные сборки</h2>
            {#if builds.length}
              <a
                href={buildsHref}
                class={buttonVariants({ variant: 'outline', class: 'rounded-md max-sm:h-11' })}
                >Все сборки релиза ({builds.length})</a
              >
            {/if}
          </div>
          <SupplyResults
            pending={buildsQuery.isPending}
            error={buildsQuery.isError}
            title="Не удалось загрузить связанные сборки"
            retry={() => buildsQuery.refetch()}
          >
            {#if builds.length}
              <ul class="divide-y rounded-lg border bg-card">
                {#each builds.slice(0, 5) as build (build.id)}
                  <li class="flex flex-wrap items-center justify-between gap-x-4 px-4 py-1.5">
                    <BuildNameCell
                      {build}
                      href={supplyHref(parkId, 'builds', build.id, buildsSearch)}
                    />
                    <div class="flex flex-wrap items-center gap-x-4 gap-y-1">
                      {#if build.commit}<code class="text-xs text-muted-foreground"
                          >{build.commit.slice(0, 10)}</code
                        >{/if}
                      <SupplyDate value={build.createdAt} />
                    </div>
                  </li>
                {/each}
              </ul>
            {:else}
              <div class="rounded-lg border bg-card">
                <FeedbackState
                  title="Нет связанных сборок"
                  description="Сборки появятся здесь, когда при загрузке артефакта укажут ID этого релиза."
                />
              </div>
            {/if}
          </SupplyResults>
        </section>
      {/if}
    </SupplyResults>
  {/if}
</div>
