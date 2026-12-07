<script lang="ts">
  import { Calendar } from '@lucide/svelte';
  import type { Timestamp } from '@bufbuild/protobuf/wkt';
  import { supplyTimestamp } from '../../supply/supply-view.js';

  let { value }: { value?: Timestamp } = $props();
  const time = $derived(value && supplyTimestamp(value));
</script>

<div class="inline-flex items-center gap-1.5 text-xs whitespace-nowrap text-muted-foreground">
  <Calendar class="size-3.5 shrink-0" aria-hidden="true" />
  {#if time}
    <time datetime={time.datetime} title={time.datetime} class="tabular-nums">
      {time.label}
    </time>
  {:else}
    <span>—</span>
  {/if}
</div>
