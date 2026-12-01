<script lang="ts">
  import type { DateRange } from 'bits-ui';
  import { ArrowDownWideNarrow, ChevronDown, ListFilter, X } from '@lucide/svelte';
  import { Button, buttonVariants } from '$lib/components/ui/button/index.js';
  import { DateRangePicker } from '$lib/components/ui/date-range-picker/index.js';
  import { DebouncedInput } from '$lib/components/ui/debounced-input/index.js';
  import * as DropdownMenu from '$lib/components/ui/dropdown-menu/index.js';
  import { issueSeverities, issueSorts, issueStatuses, type IssueView } from './issue-view.js';

  let {
    view,
    onStatus,
    onSearch,
    onSeverities,
    onRange,
    onSort,
    onReset,
  }: {
    view: IssueView;
    onStatus: (status: IssueView['status']) => void;
    onSearch: (search: string) => void;
    onSeverities: (severities: IssueView['severities']) => void;
    onRange: (range?: DateRange) => void;
    onSort: (sort: IssueView['sort']) => void;
    onReset: () => void;
  } = $props();

  const control = buttonVariants({
    variant: 'outline',
    class: 'cursor-pointer rounded-md max-sm:h-11',
  });

  const activeSeverities = $derived(
    issueSeverities.filter(({ value }) => view.severities.includes(value)),
  );
  const sortLabel = $derived(issueSorts.find(({ value }) => value === view.sort)?.label);
</script>

<div class="flex flex-col gap-3">
  <div class="flex flex-wrap items-end gap-x-5 border-b" role="group" aria-label="Статус проблем">
    {#each issueStatuses as { value, label } (value)}
      <button
        type="button"
        aria-pressed={view.status === value}
        class="-mb-px min-h-11 cursor-pointer border-b-2 border-transparent px-0.5 text-sm font-medium text-muted-foreground outline-ring hover:text-foreground focus-visible:outline-2 aria-pressed:border-signal aria-pressed:text-signal"
        onclick={() => onStatus(value)}
      >
        {label}
      </button>
    {/each}
  </div>

  <div class="flex flex-wrap items-center gap-2" role="group" aria-label="Фильтры проблем">
    <DebouncedInput
      showIcon
      value={view.search}
      onDebounce={onSearch}
      placeholder="Поиск по названию…"
      aria-label="Поиск по названию"
      class="rounded-md max-sm:h-11"
    />

    <DateRangePicker bind:value={() => view.range, onRange} placeholder="Период" />

    <DropdownMenu.Root>
      <DropdownMenu.Trigger class={control}>
        <ListFilter class="text-muted-foreground" />
        Важность
        <ChevronDown class="size-3 text-muted-foreground" />
      </DropdownMenu.Trigger>
      <DropdownMenu.Content align="start" class="min-w-44 rounded-lg">
        {#each issueSeverities as { value, label, color } (value)}
          <DropdownMenu.CheckboxItem
            class="rounded-md"
            checked={view.severities.includes(value)}
            onCheckedChange={(checked) =>
              onSeverities(
                checked
                  ? [...view.severities, value]
                  : view.severities.filter((selected) => selected !== value),
              )}
          >
            <span class="size-1.5 rounded-full bg-current {color}" aria-hidden="true"></span>
            {label}
          </DropdownMenu.CheckboxItem>
        {/each}
      </DropdownMenu.Content>
    </DropdownMenu.Root>

    <DropdownMenu.Root>
      <DropdownMenu.Trigger class="{control} lg:ml-auto" aria-label="Сортировка: {sortLabel}">
        <ArrowDownWideNarrow class="text-muted-foreground" />
        <span>{sortLabel}</span>
        <ChevronDown class="size-3 text-muted-foreground" />
      </DropdownMenu.Trigger>
      <DropdownMenu.Content align="end" class="min-w-52 rounded-lg">
        <DropdownMenu.Label>Сортировать по</DropdownMenu.Label>
        <DropdownMenu.RadioGroup value={view.sort}>
          {#each issueSorts as { value, label } (value)}
            <DropdownMenu.RadioItem
              class="rounded-md"
              {value}
              closeOnSelect
              onSelect={() => onSort(value)}
            >
              {label}
            </DropdownMenu.RadioItem>
          {/each}
        </DropdownMenu.RadioGroup>
      </DropdownMenu.Content>
    </DropdownMenu.Root>
  </div>

  {#if view.search || view.range || activeSeverities.length}
    <div class="flex flex-wrap items-center gap-1.5" aria-label="Активные фильтры">
      {#each activeSeverities as { value, label, color } (value)}
        <Button
          variant="secondary"
          size="xs"
          class="cursor-pointer rounded-md max-sm:min-h-8"
          aria-label="Убрать фильтр «{label}»"
          onclick={() => onSeverities(view.severities.filter((selected) => selected !== value))}
        >
          <span class="size-1.5 rounded-full bg-current {color}" aria-hidden="true"></span>
          {label}
          <X />
        </Button>
      {/each}
      <Button
        variant="ghost"
        size="xs"
        class="cursor-pointer rounded-md text-muted-foreground max-sm:min-h-8"
        onclick={onReset}>Сбросить фильтры</Button
      >
      {#if view.range}
        <p class="basis-full text-xs text-muted-foreground">
          Первое и последнее появление должны попасть в период по вашему местному времени.
        </p>
      {/if}
    </div>
  {/if}
</div>
