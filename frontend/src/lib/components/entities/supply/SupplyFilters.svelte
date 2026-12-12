<script lang="ts">
  import type { Snippet } from 'svelte';
  import type { DateRange } from 'bits-ui';
  import { Search } from '@lucide/svelte';
  import { Button } from '$lib/components/ui/button/index.js';
  import { DateRangePicker } from '$lib/components/ui/date-range-picker/index.js';
  import { Input } from '$lib/components/ui/input/index.js';

  let {
    value,
    label,
    placeholder,
    secondary,
    range,
    filtered,
    onApply,
    onReset,
    filters,
  }: {
    value: string;
    label: string;
    placeholder: string;
    secondary?: { value: string; label: string; placeholder: string };
    range?: DateRange;
    filtered: boolean;
    onApply: (value: string, second: string, range?: DateRange) => void;
    onReset: () => void;
    filters?: Snippet;
  } = $props();

  let draft = $state('');
  let draftSecond = $state('');
  let draftRange = $state<DateRange>();
  $effect(() => {
    draft = value;
  });
  $effect(() => {
    draftSecond = secondary?.value ?? '';
  });
  $effect(() => {
    draftRange = range;
  });

  function apply(event: SubmitEvent) {
    event.preventDefault();
    onApply(draft.trim(), draftSecond.trim(), draftRange);
  }

  function reset() {
    draft = '';
    draftSecond = '';
    draftRange = undefined;
    onReset();
  }
</script>

<form class="flex flex-wrap items-center gap-2" onsubmit={apply}>
  <div class="relative w-full sm:w-62">
    <Search
      class="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-muted-foreground"
      aria-hidden="true"
    />
    <Input
      type="search"
      class="rounded-md pl-9 max-sm:h-11"
      aria-label={label}
      {placeholder}
      bind:value={draft}
    />
  </div>
  {#if secondary}
    <Input
      type="search"
      class="min-w-32 basis-32 rounded-md max-sm:h-11 max-sm:flex-1"
      aria-label={secondary.label}
      placeholder={secondary.placeholder}
      bind:value={draftSecond}
    />
  {/if}
  {@render filters?.()}
  <DateRangePicker bind:value={draftRange} placeholder="Дата создания" />
  <Button type="submit" variant="outline" class="rounded-md max-sm:h-11">Применить</Button>
  {#if filtered || draft || draftSecond || draftRange?.start}
    <Button type="button" variant="ghost" class="rounded-md max-sm:h-11" onclick={reset}
      >Сбросить</Button
    >
  {/if}
</form>
