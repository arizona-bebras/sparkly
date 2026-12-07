import { createColumnHelper, renderComponent } from '@tanstack/svelte-table';
import type { Device } from '$proto';
import type { DataTableFeatures } from '$lib/components/ui/data-table/data-table-features.js';
import DeviceGroupsCell from './cells/DeviceGroupsCell.svelte';
import DeviceNameCell from './cells/DeviceNameCell.svelte';
import DeviceOpenCell from './cells/DeviceOpenCell.svelte';

const column = createColumnHelper<DataTableFeatures, Device>();

export function deviceColumns(search: () => string, groupNames: () => ReadonlyMap<string, string>) {
  return column.columns([
    column.accessor('name', {
      header: 'Устройство',
      cell: ({ row: { original: device } }) =>
        renderComponent(DeviceNameCell, { device, search: search() }),
    }),
    column.accessor('groupIds', {
      header: 'Группы',
      cell: ({ row: { original: device } }) =>
        renderComponent(DeviceGroupsCell, {
          groupIds: device.groupIds,
          parkId: device.parkId,
          names: groupNames(),
        }),
    }),
    column.display({
      id: 'open',
      header: '',
      cell: ({ row: { original: device } }) =>
        renderComponent(DeviceOpenCell, { device, search: search() }),
    }),
  ]);
}
