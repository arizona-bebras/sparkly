<script lang="ts">
  import { Circle, CircleCheck } from '@lucide/svelte';
  let { isResolved }: { isResolved: boolean } = $props();
</script>

<span
  class="inline-flex items-center gap-1.5 text-sm {isResolved
    ? 'text-success'
    : 'text-muted-foreground'}"
>
  {#if isResolved}
    <CircleCheck class="size-4" aria-hidden="true" />
    Решена
  {:else}
    <Circle class="size-4" aria-hidden="true" />
    Открыта
  {/if}
</span>
