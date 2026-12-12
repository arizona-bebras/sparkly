<script lang="ts">
  import { page } from '$app/state';
  import type { LayoutProps } from './$types';
  import { ChevronRight } from '@lucide/svelte';
  import { createQuery } from '@tanstack/svelte-query';
  import { client } from '$proto';
  import * as Sidebar from '$lib/components/ui/sidebar/index.js';
  import AppSidebar from '$lib/components/entities/sidebar/app-sidebar.svelte';
  import ThemeControl from '$lib/components/entities/sidebar/ThemeControl.svelte';
  import { consoleSection } from '$lib/components/entities/sidebar/console-navigation.js';
  import { deviceListHref } from '$lib/components/entities/device/device-view.js';

  let { children, data }: LayoutProps = $props();

  const parkId = $derived(page.params.park_id ?? '');
  const base = $derived(`/control-panel/${parkId}`);
  const section = $derived(consoleSection(page.url.pathname, parkId));
  const sectionHref = $derived(section.path ? `${base}/${section.path}` : base);
  const inDetail = $derived(
    !!(
      page.params.issue_id ||
      page.params.device_id ||
      page.params.build_id ||
      page.params.release_id ||
      page.route.id?.endsWith('/releases/new')
    ),
  );
  const detailLabel = $derived(
    page.route.id?.endsWith('/releases/new')
      ? 'Новый релиз'
      : page.route.id?.endsWith('/edit')
        ? 'Редактирование'
        : 'Детали',
  );
  const parksQuery = createQuery(() => ({
    queryKey: ['parks'],
    queryFn: ({ signal }) => client.park.getAllParks({}, { signal }),
    enabled: !!parkId,
  }));
  const parks = $derived(parksQuery.data?.parks ?? []);
  const park = $derived(parks.find(({ id }) => id === parkId));
</script>

<Sidebar.Provider open={data.sidebarOpen} style="--sidebar-width: 14.5rem;">
  <AppSidebar
    {parkId}
    {park}
    {parks}
    section={section.path}
    loading={parksQuery.isPending}
    error={parksQuery.isError}
    onRetry={() => parksQuery.refetch()}
  />
  <Sidebar.Inset class="min-w-0">
    <header
      class="sticky top-0 z-20 flex h-13 shrink-0 items-center gap-2 border-b bg-background px-3 sm:px-5"
    >
      <Sidebar.Trigger class="shrink-0 cursor-pointer rounded-md max-md:size-11" />
      <nav class="flex min-w-0 flex-1 items-center gap-1.5 text-sm" aria-label="Путь к странице">
        <a
          href={base}
          class="min-w-0 max-w-[30%] truncate rounded-sm text-muted-foreground hover:text-foreground sm:max-w-[40%]"
          title={park?.name}>{park?.name ?? 'Парк'}</a
        >
        <ChevronRight class="size-3.5 shrink-0 text-muted-foreground" aria-hidden="true" />
        {#if inDetail}
          <a
            href={page.params.device_id
              ? deviceListHref(parkId, page.url.searchParams)
              : `${sectionHref}${page.url.search}`}
            class="shrink-0 rounded-sm font-medium text-signal hover:underline">{section.label}</a
          >
          <ChevronRight class="size-3.5 shrink-0 text-muted-foreground" aria-hidden="true" />
          <span class="truncate font-medium" aria-current="page">{detailLabel}</span>
        {:else}
          <span class="truncate font-medium" aria-current="page">{section.label}</span>
        {/if}
      </nav>
      <ThemeControl />
    </header>
    <div class="flex min-w-0 flex-1 flex-col p-4 sm:p-6 lg:px-8">
      {@render children?.()}
    </div>
  </Sidebar.Inset>
</Sidebar.Provider>
