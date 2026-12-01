<script lang="ts">
  import { page } from '$app/state';
  import ParkSetup from '$lib/components/entities/park/ParkSetup.svelte';

  const parkId = $derived(page.params.park_id ?? '');
</script>

<svelte:head>
  <title>Настройки парка | Sparkly</title>
</svelte:head>

{#key parkId}
  <ParkSetup {parkId} />
{/key}
