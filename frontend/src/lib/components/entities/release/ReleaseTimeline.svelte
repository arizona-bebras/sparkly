<script lang="ts">
  import { Calendar, Check, Copy, Pencil, Sparkles, Tag, Trash2 } from '@lucide/svelte';
  import { createMutation, useQueryClient } from '@tanstack/svelte-query';
  import { Badge } from '$lib/components/ui/badge/index.js';
  import { Button } from '$lib/components/ui/button/index.js';
  import * as Card from '$lib/components/ui/card/index.js';
  import * as Dialog from '$lib/components/ui/dialog/index.js';
  import ReleaseForm from '$lib/components/forms/release/Release.svelte';
  import { cn } from '$lib/utils.js';
  import { client, type Release } from '$proto';
  import { supplyHref } from '../supply/supply-view.js';

  let {
    parkId,
    releases,
    filtered = false,
    search,
  }: {
    parkId: string;
    releases: Release[];
    filtered?: boolean;
    search: string;
  } = $props();

  const queryClient = useQueryClient();

  let copiedId = $state<string | null>(null);
  let isEditOpen = $state(false);
  let selectedRelease = $state<Release | undefined>(undefined);
  let deletingReleaseId = $state<string | null>(null);

  const deleteMutation = createMutation(() => ({
    mutationKey: ['deleteRelease', parkId],
    mutationFn: async (id: string) => {
      return await client.release.deleteRelease({ id });
    },
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ['releases', parkId] });
    },
  }));

  const sortedReleases = $derived.by(() => {
    const list = releases.slice();
    list.sort((a, b) => {
      const aSec = Number(a.createdAt?.seconds ?? 0n);
      const bSec = Number(b.createdAt?.seconds ?? 0n);
      if (bSec !== aSec) return bSec - aSec;
      return (b.createdAt?.nanos ?? 0) - (a.createdAt?.nanos ?? 0);
    });
    return list;
  });

  function formatDate(ts?: { seconds: bigint; nanos: number }): string {
    if (!ts || Number(ts.seconds) === 0) return '—';
    const ms = Number(ts.seconds) * 1000 + Math.floor(ts.nanos / 1_000_000);
    const date = new Date(ms);
    return new Intl.DateTimeFormat('ru-RU', {
      day: 'numeric',
      month: 'long',
      year: 'numeric',
      hour: '2-digit',
      minute: '2-digit',
    }).format(date);
  }

  async function copyId(id: string) {
    try {
      await navigator.clipboard.writeText(id);
      copiedId = id;
      setTimeout(() => {
        if (copiedId === id) copiedId = null;
      }, 1500);
    } catch {}
  }
</script>

<div
  class="relative flex flex-col gap-6 pl-12 before:absolute before:top-6 before:bottom-4 before:left-6 before:w-0.5 before:-translate-x-1/2 before:bg-border/80"
  aria-label="История создания релизов"
>
  {#each sortedReleases as release, index (release.id)}
    {@const isLatest = index === 0 && !filtered}
    <div class="relative flex items-start">
      <div class="absolute top-6 -left-12 z-10 flex w-12 items-center justify-center">
        {#if isLatest}
          <div
            class="flex size-7 items-center justify-center rounded-full bg-primary text-primary-foreground shadow-xs ring-4 ring-background"
          >
            <Sparkles class="size-3.5" aria-hidden="true" />
          </div>
        {:else}
          <div
            class="flex size-7 items-center justify-center rounded-full border border-border bg-muted text-muted-foreground ring-4 ring-background"
          >
            <Tag class="size-3.5" aria-hidden="true" />
          </div>
        {/if}
      </div>

      <Card.Root
        class={cn(
          'w-full transition-all hover:border-foreground/30',
          isLatest && 'border-primary/40 shadow-xs',
        )}
      >
        <Card.Header class="pb-3">
          <div class="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
            <div class="flex items-center gap-2.5">
              <a
                href={supplyHref(parkId, 'releases', release.id, search)}
                class="font-mono text-lg font-bold tracking-tight text-foreground hover:underline"
              >
                {release.version}
              </a>
              {#if isLatest}
                <Badge
                  variant="secondary"
                  class="gap-1.5 border border-emerald-500/20 bg-emerald-500/15 px-2 py-0.5 text-[11px] font-medium text-emerald-600 dark:text-emerald-400"
                >
                  <span class="size-1.5 animate-pulse rounded-full bg-emerald-500"></span>
                  <span>Последний релиз</span>
                </Badge>
              {/if}
            </div>

            <div class="flex items-center gap-3">
              <div class="flex items-center gap-1.5 text-xs text-muted-foreground">
                <Calendar class="size-3.5 shrink-0" aria-hidden="true" />
                <span>{formatDate(release.createdAt)}</span>
              </div>
              <div class="flex items-center gap-1">
                <Button
                  variant="ghost"
                  size="icon-sm"
                  class="size-7 cursor-pointer text-muted-foreground hover:text-foreground"
                  title="Редактировать"
                  aria-label="Редактировать релиз"
                  onclick={() => {
                    selectedRelease = release;
                    isEditOpen = true;
                  }}
                >
                  <Pencil class="size-3.5" aria-hidden="true" />
                </Button>
                <Button
                  variant="ghost"
                  size="icon-sm"
                  class="size-7 cursor-pointer text-muted-foreground hover:text-destructive"
                  title="Удалить"
                  aria-label="Удалить релиз"
                  onclick={() => (deletingReleaseId = release.id)}
                >
                  <Trash2 class="size-3.5" aria-hidden="true" />
                </Button>
              </div>
            </div>
          </div>
        </Card.Header>

        <Card.Content class="flex flex-col gap-3 pt-0">
          {#if release.name}
            <p class="text-sm text-muted-foreground">
              {release.name}
            </p>
          {/if}

          <div class="flex items-center gap-2">
            <div
              class="inline-flex items-center gap-1.5 rounded-md border border-border/60 bg-muted/70 px-2.5 py-1 font-mono text-xs text-foreground"
              title="ID релиза: {release.id}"
            >
              <Tag class="size-3.5 text-muted-foreground" aria-hidden="true" />
              <span>{release.id.slice(0, 8)}</span>
              <button
                type="button"
                class="ml-1 cursor-pointer text-muted-foreground transition-colors hover:text-foreground"
                onclick={() => copyId(release.id)}
                title="Скопировать ID релиза"
                aria-label="Скопировать ID релиза"
              >
                {#if copiedId === release.id}
                  <Check class="size-3.5 text-emerald-500" aria-hidden="true" />
                {:else}
                  <Copy class="size-3.5" aria-hidden="true" />
                {/if}
              </button>
            </div>
          </div>
        </Card.Content>
      </Card.Root>
    </div>
  {/each}
</div>

<Dialog.Root
  open={isEditOpen}
  onOpenChange={(open) => {
    isEditOpen = open;
    if (!open) selectedRelease = undefined;
  }}
>
  <Dialog.Content class="sm:max-w-md">
    <Dialog.Header>
      <Dialog.Title>Редактировать релиз</Dialog.Title>
      <Dialog.Description>Измените информацию о релизе.</Dialog.Description>
    </Dialog.Header>

    {#if selectedRelease}
      <ReleaseForm
        {parkId}
        release={selectedRelease}
        onSuccess={() => {
          isEditOpen = false;
          selectedRelease = undefined;
          void queryClient.invalidateQueries({ queryKey: ['releases', parkId] });
        }}
      />
    {/if}
  </Dialog.Content>
</Dialog.Root>

<Dialog.Root
  open={!!deletingReleaseId}
  onOpenChange={(open) => {
    if (!open) deletingReleaseId = null;
  }}
>
  <Dialog.Content class="sm:max-w-md">
    <Dialog.Header>
      <Dialog.Title>Удалить релиз</Dialog.Title>
      <Dialog.Description>
        Вы уверены, что хотите удалить этот релиз? Это действие нельзя отменить.
      </Dialog.Description>
    </Dialog.Header>

    <Dialog.Footer class="gap-2 sm:gap-0">
      <Button variant="outline" onclick={() => (deletingReleaseId = null)}>Отмена</Button>
      <Button
        variant="destructive"
        disabled={deleteMutation.isPending}
        onclick={async () => {
          if (deletingReleaseId) {
            await deleteMutation.mutateAsync(deletingReleaseId);
            deletingReleaseId = null;
          }
        }}
      >
        Удалить
      </Button>
    </Dialog.Footer>
  </Dialog.Content>
</Dialog.Root>
