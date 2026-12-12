<script lang="ts">
  import { page } from '$app/state';
  import DeviceList from '$lib/components/entities/device/DeviceList.svelte';

  const parkId = $derived(page.params.park_id ?? '');
</script>

{#key parkId}
  <DeviceList {parkId} />
{/key}
