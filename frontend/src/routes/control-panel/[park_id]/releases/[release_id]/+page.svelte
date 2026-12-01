<script lang="ts">
  import { page } from '$app/state';
  import ReleaseDetails from '$lib/components/entities/release/ReleaseDetails.svelte';

  const { park_id, release_id } = $derived(page.params);
</script>

{#key `${park_id}/${release_id}`}
  <ReleaseDetails parkId={park_id ?? ''} releaseId={release_id ?? ''} />
{/key}
