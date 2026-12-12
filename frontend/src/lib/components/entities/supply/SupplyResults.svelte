<script lang="ts">
  import type { Snippet } from 'svelte';
  import { Button } from '$lib/components/ui/button/index.js';
  import FeedbackState from '$lib/components/ui/feedback-state.svelte';
  import { Skeleton } from '$lib/components/ui/skeleton/index.js';

  let {
    pending,
    updating,
    error,
    title,
    retry,
    children,
  }: {
    pending: boolean;
    updating?: boolean;
    error: boolean;
    title: string;
    retry: () => void;
    children: Snippet;
  } = $props();
</script>

{#if pending}
  <div
    class="space-y-3 rounded-lg border bg-card p-4"
    aria-busy="true"
    aria-label="Загрузка данных"
  >
    {#each [0, 1, 2] as row (row)}
      <Skeleton class="h-9 w-full" />
    {/each}
  </div>
{:else if error}
  <div class="rounded-lg border bg-card">
    <FeedbackState {title} description="Проверьте соединение и повторите запрос." error>
      <Button variant="outline" class="rounded-md max-sm:h-11" onclick={retry}>Повторить</Button>
    </FeedbackState>
  </div>
{:else}
  {#if updating}<p role="status" class="text-xs text-muted-foreground">Обновляем список…</p>{/if}
  <div inert={updating} aria-busy={updating} class:opacity-60={updating}>
    {@render children()}
  </div>
{/if}
