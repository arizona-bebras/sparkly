<script lang="ts">
  import { page } from '$app/state';
  import DeviceDetails from '$lib/components/entities/device/DeviceDetails.svelte';

  const parkId = $derived(page.params.park_id ?? '');
  const deviceId = $derived(page.params.device_id ?? '');
</script>

{#key `${parkId}/${deviceId}`}
  <DeviceDetails {parkId} {deviceId} />
{/key}
