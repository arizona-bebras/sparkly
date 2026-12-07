<script lang="ts">
  import { ChevronRight } from '@lucide/svelte';
  import type { Device } from '$proto';

  let { device, search }: { device: Device; search: string } = $props();
</script>

<div class="flex justify-end">
  <a
    href={`/control-panel/${device.parkId}/devices/${device.id}${search}`}
    aria-label={`Открыть устройство ${device.name || device.id}`}
    title="Открыть устройство"
    class="inline-flex size-8 items-center justify-center rounded-md text-muted-foreground transition-colors hover:bg-muted hover:text-foreground focus-visible:outline-2 focus-visible:outline-ring"
  >
    <ChevronRight class="size-4" aria-hidden="true" />
  </a>
</div>
