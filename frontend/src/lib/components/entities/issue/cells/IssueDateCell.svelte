<script lang="ts">
  import type { Timestamp } from '@bufbuild/protobuf/wkt';
  import { describeIssueTime } from '../issue-view.js';

  let { value }: { value?: Timestamp } = $props();
  const time = $derived(describeIssueTime(value));
</script>

{#if time}
  <time class="text-sm tabular-nums" datetime={time.iso} title={time.iso}>{time.label}</time>
{:else}
  <span class="text-muted-foreground">Не указано</span>
{/if}
