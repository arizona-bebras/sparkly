import { createColumnHelper, renderComponent } from '@tanstack/svelte-table';
import type { Release } from '$proto';
import type { DataTableFeatures } from '$lib/components/ui/data-table/data-table-features.js';
import SupplyDate from '../supply/SupplyDate.svelte';
import ReleaseNameCell from './cells/ReleaseNameCell.svelte';

const columnHelper = createColumnHelper<DataTableFeatures, Release>();

export function releaseColumns(getSearch: () => string) {
  return columnHelper.columns([
    columnHelper.accessor('name', {
      header: 'Релиз',
      cell: ({ row }) =>
        renderComponent(ReleaseNameCell, { release: row.original, search: getSearch() }),
    }),
    columnHelper.accessor('createdAt', {
      header: 'Дата создания',
      cell: ({ getValue }) => renderComponent(SupplyDate, { value: getValue() }),
    }),
  ]);
}
