<script lang="ts">
  import type { Build } from '$proto';

  let { build, href }: { build: Build; href: string } = $props();
</script>

<a
  {href}
  title={build.id}
  class="inline-flex min-h-9 items-center rounded-sm font-medium text-signal hover:underline max-sm:min-h-11"
>
  <span>Сборка <code class="font-mono text-xs">…{build.id.slice(-8)}</code></span>
</a>
