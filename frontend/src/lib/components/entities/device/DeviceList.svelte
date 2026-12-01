<script lang="ts">
  import { goto } from '$app/navigation';
  import { page } from '$app/state';
  import { createQuery, keepPreviousData } from '@tanstack/svelte-query';
  import { Folder, RefreshCw, Search } from '@lucide/svelte';
  import { client } from '$proto';
  import { Button, buttonVariants } from '$lib/components/ui/button/index.js';
  import * as DropdownMenu from '$lib/components/ui/dropdown-menu/index.js';
  import { Input } from '$lib/components/ui/input/index.js';
  import { Skeleton } from '$lib/components/ui/skeleton/index.js';
  import DataTable from '$lib/components/ui/data-table/data-table.svelte';
  import FeedbackState from '$lib/components/ui/feedback-state.svelte';
  import PageHeader from '$lib/components/ui/page-header.svelte';
  import { deviceColumns } from './columns.js';
  import { devicePageSize, uuidPattern } from './device-view.js';

  let { parkId }: { parkId: string } = $props();
  const appliedSearch = $derived((page.url.searchParams.get('q') ?? '').trim());
  const groupIds = $derived.by(() => {
    const groups = page.url.searchParams.getAll('group');
    const legacy = page.url.searchParams.get('group_id');
    return [
      ...new Set(
        (groups.length || !legacy ? groups : [legacy]).filter((id) => uuidPattern.test(id)),
      ),
    ];
  });
  const rawPage = $derived(Number(page.url.searchParams.get('page')));
  const requestedIndex = $derived(Number.isSafeInteger(rawPage) ? Math.max(0, rawPage - 1) : 0);
  let draftSearch = $state('');
  $effect(() => {
    draftSearch = appliedSearch;
  });

  function updateView(search: string, groups: string[], index = 0, replaceState = true) {
    const url = new URL(page.url);
    url.search = '';
    if (search) url.searchParams.set('q', search);
    for (const id of groups) url.searchParams.append('group', id);
    if (index) url.searchParams.set('page', String(index + 1));
    if (url.search !== page.url.search)
      void goto(url, { replaceState, keepFocus: true, noScroll: true });
  }

  function applySearch(event: SubmitEvent) {
    event.preventDefault();
    const search = draftSearch.trim();
    if (uuidPattern.test(search) || search.length <= 30) updateView(search, groupIds);
  }

  const groupsQuery = createQuery(() => ({
    queryKey: ['groups', parkId],
    queryFn: ({ signal }) => client.park.getGroups({ parkId }, { signal }),
  }));
  const isId = $derived(uuidPattern.test(appliedSearch));
  const invalidSearch = $derived(appliedSearch.length > 30 && !isId);
  const devicesQuery = createQuery(() => ({
    queryKey: ['devices', parkId, groupIds, appliedSearch],
    queryFn: ({ signal }) =>
      client.device.getDevices(
        {
          parkId,
          groupIds,
          deviceIds: isId ? [appliedSearch] : [],
          name: !isId && appliedSearch ? appliedSearch : undefined,
        },
        { signal },
      ),
    enabled: !invalidSearch,
    placeholderData: keepPreviousData,
  }));
  const devices = $derived(devicesQuery.data?.devices ?? []);
  const groups = $derived(groupsQuery.data?.groups ?? []);
  const groupNames = $derived(new Map(groups.map((group) => [group.id, group.name])));
  const pageIndex = $derived(
    Math.min(requestedIndex, Math.max(0, Math.ceil(devices.length / devicePageSize) - 1)),
  );
  const listSearch = $derived(page.url.search);
  const columns = deviceColumns(
    () => listSearch,
    () => groupNames,
  );
</script>

<svelte:head><title>Устройства | Sparkly</title></svelte:head>

<div class="flex min-w-0 flex-col gap-5">
  <PageHeader
    title="Устройства"
    description="Найдите устройство в парке и откройте его логи, запуски и сбои."
  >
    {#snippet actions()}
      <Button
        variant="outline"
        class="rounded-md"
        disabled={devicesQuery.isFetching || invalidSearch}
        onclick={() => devicesQuery.refetch()}
      >
        <RefreshCw class="size-4" aria-hidden="true" /> Обновить
      </Button>
    {/snippet}
  </PageHeader>

  <div class="flex flex-wrap items-start gap-2">
    <form
      class="flex w-full max-w-md flex-wrap items-center gap-2 sm:w-auto"
      onsubmit={applySearch}
    >
      <div class="relative min-w-40 flex-1 sm:w-68">
        <Search
          class="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-muted-foreground"
          aria-hidden="true"
        />
        <Input
          class="rounded-md pl-9"
          type="search"
          placeholder="Название или полный ID"
          aria-label="Поиск устройства"
          bind:value={draftSearch}
        />
      </div>
      <Button
        variant="outline"
        class="rounded-md"
        type="submit"
        disabled={draftSearch.trim().length > 30 && !uuidPattern.test(draftSearch.trim())}
        >Найти</Button
      >
      {#if draftSearch.trim().length > 30 && !uuidPattern.test(draftSearch.trim())}
        <p class="w-full text-xs text-destructive" aria-live="polite">
          Введите полный UUID или до 30 символов названия.
        </p>
      {/if}
    </form>

    <DropdownMenu.Root>
      <DropdownMenu.Trigger class={buttonVariants({ variant: 'outline', class: 'rounded-md' })}>
        <Folder class="size-4" aria-hidden="true" /> Группы{groupIds.length
          ? ` · ${groupIds.length}`
          : ''}
      </DropdownMenu.Trigger>
      <DropdownMenu.Content align="start" class="max-h-72 overflow-auto">
        {#if groupsQuery.isError}
          <DropdownMenu.Item onSelect={() => groupsQuery.refetch()}
            >Повторить загрузку групп</DropdownMenu.Item
          >
        {:else if groupsQuery.isPending}
          <DropdownMenu.Label>Загрузка групп…</DropdownMenu.Label>
        {:else if !groups.length}
          <DropdownMenu.Label>В парке нет групп</DropdownMenu.Label>
        {/if}
        {#each groups as group (group.id)}
          <DropdownMenu.CheckboxItem
            checked={groupIds.includes(group.id)}
            onCheckedChange={(checked) =>
              updateView(
                appliedSearch,
                checked ? [...groupIds, group.id] : groupIds.filter((id) => id !== group.id),
              )}>{group.name}</DropdownMenu.CheckboxItem
          >
        {/each}
      </DropdownMenu.Content>
    </DropdownMenu.Root>
    {#if appliedSearch || groupIds.length}
      <Button variant="ghost" class="rounded-md" onclick={() => updateView('', [])}>Сбросить</Button
      >
    {/if}
  </div>

  {#if invalidSearch}
    <div class="rounded-lg border">
      <FeedbackState
        title="Поиск не выполнен"
        description="Измените запрос: для поиска по ID нужен полный UUID."
      />
    </div>
  {:else if devicesQuery.isError && !devicesQuery.data}
    <div class="rounded-lg border">
      <FeedbackState
        title="Не удалось загрузить устройства"
        description="Повторите запрос. Выбранные фильтры сохранятся."
        error
      >
        <Button variant="outline" class="rounded-md" onclick={() => devicesQuery.refetch()}
          >Повторить</Button
        >
      </FeedbackState>
    </div>
  {:else if devicesQuery.isPending}
    <div class="divide-y rounded-lg border" aria-busy="true" aria-label="Загрузка устройств">
      <div class="h-10 bg-muted"></div>
      {#each [0, 1, 2, 3, 4] as row (row)}
        <div class="flex items-center gap-6 px-3 py-4">
          <Skeleton class="h-4 w-2/5 rounded-sm" /><Skeleton class="h-4 w-1/6 rounded-sm" />
        </div>
      {/each}
    </div>
  {:else}
    {#if devicesQuery.isError}
      <p class="text-sm text-warning" role="alert">
        Не удалось обновить список. Показаны последние загруженные данные.
      </p>
    {/if}
    <div aria-busy={devicesQuery.isPlaceholderData}>
      {#if devicesQuery.isPlaceholderData}
        <p class="mb-2 text-sm text-muted-foreground" role="status">Применяем фильтры…</p>
      {/if}
      <div inert={devicesQuery.isPlaceholderData} class:opacity-60={devicesQuery.isPlaceholderData}>
        <DataTable
          data={devices}
          {columns}
          showSearch={false}
          pageControl={{
            pageIndex,
            pageSize: devicePageSize,
            onChange: (index) => updateView(appliedSearch, groupIds, index, false),
          }}
        >
          {#snippet empty()}
            {#if appliedSearch || groupIds.length}
              <FeedbackState
                title="Ничего не найдено"
                description="Проверьте название, ID устройства или выбранные группы."
              >
                <Button variant="outline" class="rounded-md" onclick={() => updateView('', [])}
                  >Сбросить фильтры</Button
                >
              </FeedbackState>
            {:else}
              <FeedbackState
                title="Устройств пока нет"
                description="Устройства появятся здесь после регистрации в этом парке."
              />
            {/if}
          {/snippet}
        </DataTable>
      </div>
    </div>
  {/if}
</div>
