<script lang="ts">
  import { page } from '$app/state';
  import BuildDetails from '$lib/components/entities/build/BuildDetails.svelte';

  const { park_id, build_id } = $derived(page.params);
</script>

{#key `${park_id}/${build_id}`}
  <BuildDetails parkId={park_id ?? ''} buildId={build_id ?? ''} />
{/key}
