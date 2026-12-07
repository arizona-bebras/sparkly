<script lang="ts">
  import { page } from '$app/state';
  import ReleaseEditor from '$lib/components/entities/release/ReleaseEditor.svelte';

  const parkId = $derived(page.params.park_id ?? '');
</script>

{#key parkId}
  <ReleaseEditor {parkId} />
{/key}
