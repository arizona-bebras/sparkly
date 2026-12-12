<script lang="ts">
  import type { Snippet } from 'svelte';

  let {
    title,
    description,
    actions,
    children,
  }: {
    title: string;
    description?: string;
    actions?: Snippet;
    children?: Snippet;
  } = $props();
</script>

<div class="flex flex-col items-start gap-3 sm:flex-row sm:justify-between sm:gap-6">
  <div class="min-w-0 space-y-1.5">
    <h1 class="text-2xl leading-tight font-semibold tracking-tight [overflow-wrap:anywhere]">
      {title}
    </h1>
    {#if description}
      <p class="max-w-prose text-sm text-muted-foreground">{description}</p>
    {/if}
    {@render children?.()}
  </div>
  {#if actions}
    <div class="flex shrink-0 flex-wrap items-center gap-2">{@render actions()}</div>
  {/if}
</div>
