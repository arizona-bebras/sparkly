<script lang="ts">
  import { onMount } from 'svelte';
  import { Monitor, Moon, Sun } from '@lucide/svelte';
  import { buttonVariants } from '$lib/components/ui/button/index.js';
  import * as DropdownMenu from '$lib/components/ui/dropdown-menu/index.js';

  const modes = [
    { value: 'system', label: 'Как в системе', icon: Monitor },
    { value: 'light', label: 'Светлая', icon: Sun },
    { value: 'dark', label: 'Тёмная', icon: Moon },
  ] as const;

  let selected = $state<(typeof modes)[number]['value']>('system');
  const Icon = $derived(modes.find(({ value }) => value === selected)?.icon ?? Monitor);

  onMount(() => {
    const saved = document.documentElement.dataset.theme;
    if (saved === 'light' || saved === 'dark') selected = saved;
  });

  function changeTheme(value: typeof selected) {
    selected = value;
    const root = document.documentElement;
    root.dataset.theme = value;
    localStorage.setItem('sparkly-theme', value);
    root.classList.toggle(
      'dark',
      value === 'dark' ||
        (value === 'system' && matchMedia('(prefers-color-scheme: dark)').matches),
    );
  }
</script>

<DropdownMenu.Root>
  <DropdownMenu.Trigger
    aria-label="Тема интерфейса"
    title="Тема интерфейса"
    class={buttonVariants({
      variant: 'ghost',
      size: 'icon',
      class: 'cursor-pointer rounded-md max-sm:size-11',
    })}
  >
    <Icon />
  </DropdownMenu.Trigger>
  <DropdownMenu.Content align="end" class="min-w-40 rounded-lg">
    <DropdownMenu.RadioGroup value={selected}>
      {#each modes as { value, label, icon: ModeIcon } (value)}
        <DropdownMenu.RadioItem
          class="rounded-md"
          {value}
          closeOnSelect
          onSelect={() => changeTheme(value)}
        >
          <ModeIcon />
          {label}
        </DropdownMenu.RadioItem>
      {/each}
    </DropdownMenu.RadioGroup>
  </DropdownMenu.Content>
</DropdownMenu.Root>
