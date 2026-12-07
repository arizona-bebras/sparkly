<script lang="ts">
  import { Badge } from '$lib/components/ui/badge/index.js';
  import { deviceListHref } from '../device-view.js';

  let {
    groupIds,
    parkId,
    names,
  }: { groupIds: string[]; parkId: string; names: ReadonlyMap<string, string> } = $props();
</script>

{#if groupIds.length}
  <div class="flex flex-wrap gap-1.5">
    {#each groupIds as id (id)}
      <a
        href={deviceListHref(parkId, new URLSearchParams({ group: id }))}
        class="group rounded-sm"
        title={id}
      >
        <Badge variant="secondary" class="rounded-sm font-normal group-hover:underline"
          >{names.get(id) ?? id.slice(0, 8)}</Badge
        >
      </a>
    {/each}
  </div>
{:else}
  <span class="text-xs text-muted-foreground">Без группы</span>
{/if}
