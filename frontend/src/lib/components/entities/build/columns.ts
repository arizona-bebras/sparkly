import { createColumnHelper, renderComponent } from '@tanstack/svelte-table';
import type { Build, Release } from '$proto';
import type { DataTableFeatures } from '$lib/components/ui/data-table/data-table-features.js';
import { supplyHref } from '../supply/supply-view.js';
import BuildActionsCell from './cells/BuildActionsCell.svelte';
import BuildCommitCell from './cells/BuildCommitCell.svelte';
import BuildDateCell from './cells/BuildDateCell.svelte';
import BuildNameCell from './cells/BuildNameCell.svelte';
import BuildReleaseCell from './cells/BuildReleaseCell.svelte';

const columnHelper = createColumnHelper<DataTableFeatures, Build>();

export function buildColumns(
  getSearch: () => string,
  getReleases: () => Map<string, Release>,
  onDelete: (build: Build) => void,
) {
  return columnHelper.columns([
    columnHelper.accessor('id', {
      header: 'Сборка',
      cell: ({ row }) =>
        renderComponent(BuildNameCell, {
          build: row.original,
          href: supplyHref(row.original.parkId, 'builds', row.original.id, getSearch()),
        }),
    }),
    columnHelper.accessor('releaseId', {
      header: 'Версия релиза',
      cell: ({ row }) =>
        renderComponent(BuildReleaseCell, {
          parkId: row.original.parkId,
          id: row.original.releaseId,
          release: getReleases().get(row.original.releaseId),
        }),
    }),
    columnHelper.accessor('commit', {
      header: 'Git-коммит',
      cell: ({ getValue }) => renderComponent(BuildCommitCell, { commit: getValue() }),
    }),
    columnHelper.accessor('createdAt', {
      header: 'Дата создания',
      cell: ({ getValue }) => renderComponent(BuildDateCell, { value: getValue() }),
    }),
    columnHelper.display({
      id: 'actions',
      header: '',
      cell: ({ row }) =>
        renderComponent(BuildActionsCell, {
          onDelete: () => onDelete(row.original),
        }),
    }),
  ]);
}
