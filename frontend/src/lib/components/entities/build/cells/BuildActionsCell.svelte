<script lang="ts">
  import { Trash2 } from '@lucide/svelte';

  let { onDelete }: { onDelete: () => void } = $props();
</script>

<div class="flex items-center justify-end">
  <button
    type="button"
    onclick={onDelete}
    class="inline-flex size-8 cursor-pointer items-center justify-center rounded-lg text-muted-foreground transition-colors hover:bg-destructive/10 hover:text-destructive"
    title="Удалить сборку"
    aria-label="Удалить сборку"
  >
    <Trash2 class="size-4" aria-hidden="true" />
  </button>
</div>
