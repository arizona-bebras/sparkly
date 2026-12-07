<script lang="ts">
  import { goto } from '$app/navigation';
  import { ArrowLeft, ChevronsUpDown, Layers2 } from '@lucide/svelte';
  import logoFull from '$assets/logo-full.svg';
  import logoShort from '$assets/logo-short.svg';
  import * as DropdownMenu from '$lib/components/ui/dropdown-menu/index.js';
  import * as Sidebar from '$lib/components/ui/sidebar/index.js';
  import { Skeleton } from '$lib/components/ui/skeleton/index.js';
  import type { Park } from '../../../../../proto/gen/backend/proto/service_pb';
  import { navigationGroups, overview, settings } from './console-navigation.js';

  let {
    parkId,
    park,
    parks,
    section,
    loading,
    error,
    onRetry,
  }: {
    parkId: string;
    park?: Park;
    parks: Park[];
    section: string;
    loading: boolean;
    error: boolean;
    onRetry: () => void;
  } = $props();

  const sidebar = Sidebar.useSidebar();
  const compact = $derived(!sidebar.open && !sidebar.isMobile);
  const parkName = $derived(park?.name ?? 'Парк');

  function sectionHref(target: string, path: string) {
    return `/control-panel/${target}${path ? `/${path}` : ''}`;
  }

  function switchPark(id: string) {
    sidebar.setOpenMobile(false);
    if (id !== parkId) void goto(sectionHref(id, section));
  }
</script>

{#snippet navItem(item: typeof overview)}
  <Sidebar.MenuItem>
    <Sidebar.MenuButton
      tooltipContent={item.label}
      isActive={section === item.path}
      class="rounded-md text-sidebar-foreground/85 data-active:bg-signal/10 data-active:text-signal max-md:h-11"
    >
      {#snippet child({ props })}
        <a
          {...props}
          href={sectionHref(parkId, item.path)}
          aria-current={section === item.path ? 'page' : undefined}
          aria-label={compact ? item.label : undefined}
          onclick={() => sidebar.setOpenMobile(false)}
        >
          <item.icon />
          {#if !compact}
            <span>{item.label}</span>
          {/if}
        </a>
      {/snippet}
    </Sidebar.MenuButton>
  </Sidebar.MenuItem>
{/snippet}

<Sidebar.Root collapsible="icon">
  <Sidebar.Header class="gap-0 p-0">
    <a
      href="/"
      aria-label="Sparkly — все парки"
      class="flex h-13 items-center justify-center border-b border-sidebar-border"
      onclick={() => sidebar.setOpenMobile(false)}
    >
      {#if compact}
        <img
          src={logoShort}
          alt=""
          width="279"
          height="281"
          class="h-6 w-auto invert dark:invert-0"
        />
      {:else}
        <img
          src={logoFull}
          alt=""
          width="1044"
          height="327"
          class="h-8 w-auto invert dark:invert-0"
        />
      {/if}
    </a>
    <Sidebar.Menu
      class="px-2 pt-3 group-data-[collapsible=icon]:items-center group-data-[collapsible=icon]:px-0"
    >
      <Sidebar.MenuItem>
        <DropdownMenu.Root>
          <DropdownMenu.Trigger
            class="flex h-10 w-full cursor-pointer items-center gap-2 rounded-md border border-sidebar-border bg-background px-2 text-left text-sm outline-ring hover:bg-sidebar-accent focus-visible:outline-2 group-data-[collapsible=icon]:size-8 group-data-[collapsible=icon]:justify-center group-data-[collapsible=icon]:px-0"
            aria-label="Выбрать парк: {parkName}"
            title={parkName}
          >
            <Layers2 class="size-4 shrink-0 text-muted-foreground" />
            {#if !compact}
              {#if loading}
                <Skeleton class="h-4 w-24 rounded-sm" />
              {:else}
                <span class="min-w-0 flex-1 truncate font-medium">{parkName}</span>
              {/if}
              <ChevronsUpDown class="size-3.5 shrink-0 text-muted-foreground" />
            {/if}
          </DropdownMenu.Trigger>
          <DropdownMenu.Content align="start" class="min-w-52 max-w-72 rounded-lg">
            <DropdownMenu.Label>Парки устройств</DropdownMenu.Label>
            {#if loading}
              <p class="px-3 py-2 text-sm text-muted-foreground">Загружаем парки…</p>
            {:else if error && parks.length === 0}
              <p class="px-3 py-2 text-sm text-muted-foreground">Не удалось загрузить парки.</p>
              <DropdownMenu.Item class="rounded-md" onSelect={onRetry}>Повторить</DropdownMenu.Item>
            {:else if parks.length}
              <DropdownMenu.RadioGroup value={parkId}>
                {#each parks as item (item.id)}
                  <DropdownMenu.RadioItem
                    value={item.id}
                    class="rounded-md"
                    closeOnSelect
                    onSelect={() => switchPark(item.id)}
                  >
                    <span class="truncate">{item.name}</span>
                  </DropdownMenu.RadioItem>
                {/each}
              </DropdownMenu.RadioGroup>
            {:else}
              <p class="px-3 py-2 text-sm text-muted-foreground">Доступных парков нет.</p>
            {/if}
            <DropdownMenu.Separator />
            <DropdownMenu.Item
              class="rounded-md"
              onSelect={() => {
                sidebar.setOpenMobile(false);
                void goto('/');
              }}
            >
              <ArrowLeft />
              Все парки
            </DropdownMenu.Item>
          </DropdownMenu.Content>
        </DropdownMenu.Root>
      </Sidebar.MenuItem>
    </Sidebar.Menu>
  </Sidebar.Header>

  <Sidebar.Content>
    <nav aria-label="Разделы парка">
      <Sidebar.Group>
        <Sidebar.Menu>{@render navItem(overview)}</Sidebar.Menu>
      </Sidebar.Group>

      {#each navigationGroups as group (group.label)}
        <Sidebar.Group class="pt-0">
          {#if !compact}
            <Sidebar.GroupLabel class="h-7 text-muted-foreground">{group.label}</Sidebar.GroupLabel>
          {/if}
          <Sidebar.Menu>
            {#each group.items as item (item.path)}
              {@render navItem(item)}
            {/each}
          </Sidebar.Menu>
        </Sidebar.Group>
      {/each}
    </nav>
  </Sidebar.Content>

  <Sidebar.Footer class="border-t border-sidebar-border">
    <Sidebar.Menu>{@render navItem(settings)}</Sidebar.Menu>
  </Sidebar.Footer>
  <Sidebar.Rail />
</Sidebar.Root>
