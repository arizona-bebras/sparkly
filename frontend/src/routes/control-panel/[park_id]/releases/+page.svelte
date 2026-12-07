<script lang="ts">
  import { page } from '$app/state';
  import ReleaseList from '$lib/components/entities/release/ReleaseList.svelte';

  const parkId = $derived(page.params.park_id ?? '');
</script>

{#key parkId}
  <ReleaseList {parkId} />
{/key}
