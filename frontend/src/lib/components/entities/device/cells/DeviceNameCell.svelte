<script lang="ts">
  import type { Device } from '$proto';
  let { device, search }: { device: Device; search: string } = $props();
</script>

<div class="flex min-w-48 flex-col items-start gap-0.5">
  <a
    href={`/control-panel/${device.parkId}/devices/${device.id}${search}`}
    class="max-w-full rounded-sm font-medium text-signal break-words hover:underline"
  >
    {device.name || 'Без названия'}
  </a>
  <span class="font-mono text-xs break-all text-muted-foreground select-all">{device.id}</span>
</div>
