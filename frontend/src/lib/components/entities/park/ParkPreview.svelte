<script lang="ts">
  import { ArrowRight } from '@lucide/svelte';
  import type { Snippet } from 'svelte';
  import { Skeleton } from '$lib/components/ui/skeleton/index.js';

  let {
    title,
    description,
    href,
    linkText,
    pending,
    error,
    hasData,
    children,
  }: {
    title: string;
    description: string;
    href: string;
    linkText: string;
    pending: boolean;
    error: boolean;
    hasData: boolean;
    children: Snippet;
  } = $props();
  const headingId = $props.id();
</script>

<section aria-labelledby={headingId} class="min-w-0 rounded-lg border bg-card">
  <div class="flex flex-wrap items-center justify-between gap-x-3 gap-y-1 border-b px-4 py-2.5">
    <div class="min-w-0">
      <h2 id={headingId} class="text-base font-semibold">{title}</h2>
      <p class="text-xs text-muted-foreground">{description}</p>
    </div>
    <a
      class="inline-flex min-h-8 shrink-0 items-center gap-1.5 rounded-sm text-sm font-medium text-signal hover:underline max-sm:min-h-11"
      {href}
    >
      {linkText}
      <ArrowRight class="size-3.5" aria-hidden="true" />
    </a>
  </div>
  {#if pending}
    <div class="space-y-2 px-4 py-4" aria-busy="true" aria-label="Загрузка: {title}">
      <Skeleton class="h-4 w-1/2" />
      <Skeleton class="h-3 w-1/4" />
    </div>
  {:else}
    {#if error}
      <p role="alert" class="border-b px-4 py-3 text-sm text-destructive last:border-b-0">
        {hasData
          ? 'Не удалось обновить список. Показаны последние загруженные данные.'
          : 'Не удалось загрузить список. Нажмите «Обновить», чтобы повторить.'}
      </p>
    {/if}
    {#if hasData}
      {@render children()}
    {/if}
  {/if}
</section>
