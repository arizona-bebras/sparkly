<script lang="ts">
  import { page } from '$app/state';
  import ParkOverview from '$lib/components/entities/park/ParkOverview.svelte';

  const parkId = $derived(page.params.park_id ?? '');
</script>

<svelte:head>
  <title>Обзор парка | Sparkly</title>
</svelte:head>

<ParkOverview {parkId} />
