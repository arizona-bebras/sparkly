<script lang="ts">
  import { createMutation } from '@tanstack/svelte-query';
  import { Trash2 } from '@lucide/svelte';
  import type { Snippet } from 'svelte';
  import { Button, buttonVariants } from '$lib/components/ui/button/index.js';
  import * as Dialog from '$lib/components/ui/dialog/index.js';

  let {
    label,
    description,
    onDelete,
    onDeleted,
    children,
  }: {
    label: string;
    description: string;
    onDelete: () => Promise<{ success: boolean }>;
    onDeleted: () => void;
    children: Snippet;
  } = $props();

  let open = $state(false);
  let cancel = $state<HTMLButtonElement | null>(null);
  const deletion = createMutation(() => ({
    mutationFn: async () => {
      if (!(await onDelete()).success) throw new Error('Deletion was not confirmed');
    },
    onSuccess: () => {
      open = false;
      onDeleted();
    },
  }));

  function changeOpen(next: boolean) {
    if (deletion.isPending) return;
    if (next) deletion.reset();
    open = next;
  }
</script>

<Dialog.Root bind:open={() => open, changeOpen}>
  <Dialog.Trigger
    class={buttonVariants({
      variant: 'outline',
      class: 'rounded-md text-destructive hover:text-destructive max-sm:h-11',
    })}
  >
    <Trash2 class="size-4" aria-hidden="true" />
    {label}
  </Dialog.Trigger>
  <Dialog.Content
    class="max-h-[calc(100dvh-2rem)] gap-4 overflow-y-auto rounded-xl p-5 sm:max-w-md"
    showCloseButton={false}
    onOpenAutoFocus={(event) => {
      event.preventDefault();
      cancel?.focus();
    }}
  >
    <Dialog.Header>
      <Dialog.Title>{label}?</Dialog.Title>
      <Dialog.Description>{description}</Dialog.Description>
    </Dialog.Header>
    <dl class="grid gap-3 rounded-lg border bg-muted/35 p-3 text-sm">{@render children()}</dl>
    {#if deletion.isError}
      <p class="text-sm text-destructive" role="alert">
        Не удалось удалить запись. Повторите попытку.
      </p>
    {/if}
    <Dialog.Footer class="flex-col sm:flex-row">
      <Button
        bind:ref={cancel}
        variant="outline"
        class="rounded-md max-sm:h-11"
        disabled={deletion.isPending}
        onclick={() => changeOpen(false)}>Отмена</Button
      >
      <Button
        variant="destructive"
        class="rounded-md max-sm:h-11"
        disabled={deletion.isPending}
        onclick={() => deletion.mutate()}
      >
        {deletion.isPending ? 'Удаление…' : label}
      </Button>
    </Dialog.Footer>
  </Dialog.Content>
</Dialog.Root>
