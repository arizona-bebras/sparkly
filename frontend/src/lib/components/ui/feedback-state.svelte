<script lang="ts">
  import { CircleAlert, Inbox } from '@lucide/svelte';
  import type { Snippet } from 'svelte';

  let {
    title,
    description,
    error = false,
    children,
  }: { title: string; description: string; error?: boolean; children?: Snippet } = $props();
</script>

<div
  class="flex flex-col items-center gap-2 px-5 py-10 text-center"
  role={error ? 'alert' : undefined}
>
  {#if error}
    <CircleAlert class="mb-1 size-5 text-destructive" aria-hidden="true" />
  {:else}
    <Inbox class="mb-1 size-5 text-muted-foreground" aria-hidden="true" />
  {/if}
  <h2 class="text-sm font-semibold text-foreground">{title}</h2>
  <p class="max-w-sm text-sm text-muted-foreground">{description}</p>
  {#if children}
    <div class="mt-2">{@render children()}</div>
  {/if}
</div>
