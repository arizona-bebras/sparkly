<script lang="ts" generics="TData extends RowData">
  import {
    type ColumnDef,
    type PaginationState,
    type RowData,
    createTable,
    FlexRender,
  } from '@tanstack/svelte-table';
  import type { Snippet } from 'svelte';
  import * as Table from '$lib/components/ui/table/index.js';
  import { Button } from '$lib/components/ui/button/index.js';
  import { DebouncedInput } from '$lib/components/ui/debounced-input/index.js';
  import { ChevronLeft, ChevronRight } from '@lucide/svelte';
  import { features, type DataTableFeatures } from './data-table-features.js';

  type DataTableProps<TData extends RowData> = {
    columns: ColumnDef<DataTableFeatures, TData>[];
    data: TData[];
    searchColumn?: string;
    searchPlaceholder?: string;
    emptyMessage?: string;
    searchValue?: string;
    debounce?: number;
    toolbar?: Snippet;
    empty?: Snippet;
    showSearch?: boolean;
    pageControl?: PaginationState & { onChange: (pageIndex: number) => void };
  };

  let {
    data,
    columns,
    searchColumn = 'name',
    searchPlaceholder = 'Поиск по названию...',
    emptyMessage = 'Устройства не найдены.',
    searchValue = $bindable(''),
    debounce = 350,
    toolbar,
    empty,
    showSearch = true,
    pageControl,
  }: DataTableProps<TData> = $props();

  let localPagination = $state<PaginationState>({ pageIndex: 0, pageSize: 10 });

  const table = createTable({
    features,
    get data() {
      return data;
    },
    get columns() {
      return columns;
    },
    state: {
      get pagination() {
        return pageControl ?? localPagination;
      },
    },
    get autoResetPageIndex() {
      return !pageControl;
    },
    onPaginationChange: (change) => {
      const prev = pageControl ?? localPagination;
      const next = typeof change === 'function' ? change(prev) : change;
      if (pageControl) pageControl.onChange(next.pageIndex);
      else localPagination = next;
    },
  });

  $effect(() => {
    if (showSearch && searchColumn) table.getColumn(searchColumn)?.setFilterValue(searchValue);
  });

  const pagination = $derived(table.atoms.pagination.get());
</script>

<div class="flex flex-col gap-4">
  {#if showSearch || toolbar}
    <div class="flex flex-1 flex-wrap items-center gap-2">
      {#if showSearch}
        <DebouncedInput
          placeholder={searchPlaceholder}
          aria-label={searchPlaceholder}
          bind:value={searchValue}
          {debounce}
          showIcon
        />
      {/if}
      {@render toolbar?.()}
    </div>
  {/if}

  <div
    class="overflow-hidden rounded-lg border bg-card text-card-foreground [&_[data-slot=table-container]]:max-h-[65vh]"
  >
    <Table.Root>
      <Table.Header class="sticky top-0 z-[1] bg-muted">
        {#each table.getHeaderGroups() as headerGroup (headerGroup.id)}
          <Table.Row class="hover:bg-muted">
            {#each headerGroup.headers as header (header.id)}
              <Table.Head colspan={header.colSpan}>
                {#if !header.isPlaceholder}
                  <FlexRender {header} />
                {/if}
              </Table.Head>
            {/each}
          </Table.Row>
        {/each}
      </Table.Header>
      <Table.Body>
        {#each table.getRowModel().rows as row (row.id)}
          <Table.Row data-state={row.getIsSelected() && 'selected'} class="hover:bg-muted/50">
            {#each row.getVisibleCells() as cell (cell.id)}
              <Table.Cell>
                <FlexRender {cell} />
              </Table.Cell>
            {/each}
          </Table.Row>
        {:else}
          <Table.Row>
            <Table.Cell
              colspan={columns.length}
              class="h-24 whitespace-normal p-0 text-center text-muted-foreground"
            >
              {#if empty}
                {@render empty()}
              {:else}
                {emptyMessage}
              {/if}
            </Table.Cell>
          </Table.Row>
        {/each}
      </Table.Body>
    </Table.Root>
  </div>

  <div class="flex flex-wrap items-center justify-between gap-2 text-sm text-muted-foreground">
    <p class="tabular-nums">
      Всего: <span class="font-medium text-foreground"
        >{table.getFilteredRowModel().rows.length}</span
      >
      {#if table.getPageCount() > 1}
        <span aria-hidden="true" class="mx-1">·</span>
        Страница {pagination.pageIndex + 1} из {table.getPageCount()}
      {/if}
    </p>
    {#if table.getPageCount() > 1}
      <div class="flex items-center gap-2">
        <Button
          variant="outline"
          size="sm"
          class="gap-1 rounded-md"
          onclick={() => table.previousPage()}
          disabled={!table.getCanPreviousPage()}
        >
          <ChevronLeft class="size-4" />
          <span>Назад</span>
        </Button>
        <Button
          variant="outline"
          size="sm"
          class="gap-1 rounded-md"
          onclick={() => table.nextPage()}
          disabled={!table.getCanNextPage()}
        >
          <span>Вперёд</span>
          <ChevronRight class="size-4" />
        </Button>
      </div>
    {/if}
  </div>
</div>
