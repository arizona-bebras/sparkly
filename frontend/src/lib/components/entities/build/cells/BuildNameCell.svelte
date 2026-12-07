<script lang="ts">
  import { Package } from '@lucide/svelte';
  import type { Build } from '$proto';

  let { build, href }: { build: Build; href: string } = $props();
</script>

<a
  {href}
  title={build.id}
  class="inline-flex min-h-9 items-center gap-1.5 rounded-sm font-mono text-xs font-medium text-signal hover:underline max-sm:min-h-11"
>
  <Package class="size-3.5 shrink-0 text-muted-foreground" aria-hidden="true" />
  <span>#{build.id.slice(0, 8)}</span>
</a>
