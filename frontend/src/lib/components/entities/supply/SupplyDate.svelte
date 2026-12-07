<script lang="ts">
  import type { Timestamp } from '@bufbuild/protobuf/wkt';
  import { supplyTimestamp } from './supply-view.js';

  let { value }: { value?: Timestamp } = $props();
  const time = $derived(value && supplyTimestamp(value));
</script>

{#if time}
  <time
    datetime={time.datetime}
    title={time.datetime}
    class="text-sm tabular-nums text-muted-foreground"
  >
    {time.label}
  </time>
{:else}
  <span class="text-sm text-muted-foreground">Не указано</span>
{/if}
