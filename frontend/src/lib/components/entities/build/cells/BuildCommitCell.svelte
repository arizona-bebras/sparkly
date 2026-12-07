<script lang="ts">
  import { Check, Copy, GitCommit } from '@lucide/svelte';

  let { commit }: { commit: string } = $props();

  let copied = $state(false);

  async function copyCommit() {
    if (!commit) return;
    try {
      await navigator.clipboard.writeText(commit);
      copied = true;
      setTimeout(() => {
        copied = false;
      }, 1500);
    } catch {}
  }
</script>

{#if commit}
  <div class="inline-flex items-center gap-1.5 font-mono text-xs">
    <GitCommit class="size-3.5 shrink-0 text-muted-foreground" aria-hidden="true" />
    <span class="text-foreground" title={commit}>
      {commit.slice(0, 7)}
    </span>
    <button
      type="button"
      onclick={copyCommit}
      class="inline-flex size-5 cursor-pointer items-center justify-center rounded text-muted-foreground transition-colors hover:bg-muted hover:text-foreground"
      title="Скопировать хэш коммита"
      aria-label="Скопировать коммит"
    >
      {#if copied}
        <Check class="size-3 text-emerald-500" aria-hidden="true" />
      {:else}
        <Copy class="size-3" aria-hidden="true" />
      {/if}
    </button>
  </div>
{:else}
  <span class="text-xs text-muted-foreground">—</span>
{/if}
