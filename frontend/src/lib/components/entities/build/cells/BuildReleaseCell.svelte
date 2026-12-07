<script lang="ts">
  import type { Release } from '$proto';
  import { supplyHref } from '../../supply/supply-view.js';

  let { parkId, id, release }: { parkId: string; id: string; release?: Release } = $props();
</script>

{#if id}
  <a
    href={supplyHref(parkId, 'releases', id)}
    title={release?.name ?? id}
    class="inline-flex min-h-9 items-center rounded-sm font-medium text-signal hover:underline max-sm:min-h-11"
  >
    {release?.version || `Релиз …${id.slice(-8)}`}
  </a>
{:else}
  <span class="text-sm text-muted-foreground">Без релиза</span>
{/if}
