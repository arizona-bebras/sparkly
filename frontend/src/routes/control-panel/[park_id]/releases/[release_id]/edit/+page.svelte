<script lang="ts">
  import { page } from '$app/state';
  import ReleaseEditor from '$lib/components/entities/release/ReleaseEditor.svelte';

  const { park_id, release_id } = $derived(page.params);
</script>

{#key `${park_id}/${release_id}`}
  <ReleaseEditor parkId={park_id ?? ''} releaseId={release_id ?? ''} />
{/key}
