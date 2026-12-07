<script lang="ts">
  import type { Release } from '$proto';
  import { supplyHref } from '../../supply/supply-view.js';

  let { release, search }: { release: Release; search: string } = $props();
</script>

<a
  href={supplyHref(release.parkId, 'releases', release.id, search)}
  class="group/link inline-flex min-h-11 max-w-[min(60vw,30rem)] flex-col justify-center gap-0.5 rounded-sm py-1 whitespace-normal [overflow-wrap:anywhere]"
>
  <span class="font-medium text-signal group-hover/link:underline"
    >{release.name || 'Релиз без названия'}</span
  >
  <code class="font-mono text-xs text-muted-foreground"
    >{release.version || 'Версия не указана'}</code
  >
</a>
