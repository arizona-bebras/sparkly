<script lang="ts">
  import { page } from '$app/state';
  import BuildList from '$lib/components/entities/build/BuildList.svelte';

  const parkId = $derived(page.params.park_id ?? '');
</script>

{#key parkId}
  <BuildList {parkId} />
{/key}
