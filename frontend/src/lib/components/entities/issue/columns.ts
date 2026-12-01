import { createColumnHelper, renderComponent } from '@tanstack/svelte-table';
import { type Issue } from '$proto';
import type { DataTableFeatures } from '$lib/components/ui/data-table/data-table-features.js';
import IssueDateCell from './cells/IssueDateCell.svelte';
import IssueSeverityCell from './cells/IssueSeverityCell.svelte';
import IssueStatusCell from './cells/IssueStatusCell.svelte';
import IssueTitleCell from './cells/IssueTitleCell.svelte';

const columnHelper = createColumnHelper<DataTableFeatures, Issue>();

export function createColumns(getSearch: () => string) {
  return columnHelper.columns([
    columnHelper.accessor('title', {
      header: 'Проблема',
      cell: ({ row }) =>
        renderComponent(IssueTitleCell, {
          title: row.original.title,
          id: row.original.id,
          parkId: row.original.parkId,
          description: row.original.description,
          search: getSearch(),
        }),
    }),
    columnHelper.accessor('severity', {
      header: 'Важность',
      cell: ({ row }) =>
        renderComponent(IssueSeverityCell, {
          severity: row.original.severity,
        }),
    }),
    columnHelper.display({
      id: 'status',
      header: 'Статус',
      cell: ({ row }) => renderComponent(IssueStatusCell, { isResolved: row.original.isResolved }),
    }),
    columnHelper.accessor('firstAt', {
      header: 'Первое появление',
      cell: ({ row }) =>
        renderComponent(IssueDateCell, {
          value: row.original.firstAt,
        }),
    }),
    columnHelper.accessor('lastAt', {
      header: 'Последнее появление',
      cell: ({ row }) =>
        renderComponent(IssueDateCell, {
          value: row.original.lastAt,
        }),
    }),
  ]);
}
