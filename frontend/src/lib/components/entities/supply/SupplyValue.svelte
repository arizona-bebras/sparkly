<script lang="ts">
  import { Check, Copy } from '@lucide/svelte';
  import { Button } from '$lib/components/ui/button/index.js';

  let { value, label, short }: { value: string; label: string; short?: string } = $props();
  let status = $state<{ value: string; ok: boolean }>();

  async function copy() {
    const text = value;
    try {
      await navigator.clipboard.writeText(text);
      status = { value: text, ok: true };
    } catch {
      status = { value: text, ok: false };
    }
  }
</script>

{#if value}
  <div class="flex min-w-0 items-center gap-1.5">
    <code
      class={[
        'font-mono text-xs select-all',
        short ? 'whitespace-nowrap' : 'break-all whitespace-normal',
      ]}
      title={short ? value : undefined}
    >
      {short ?? value}
    </code>
    <Button
      variant="ghost"
      size="icon-sm"
      class="shrink-0 rounded-md text-muted-foreground max-sm:size-11"
      onclick={copy}
      aria-label={`Скопировать ${label}`}
      title={`Скопировать ${label}`}
    >
      {#if status?.value === value && status.ok}
        <Check class="size-3.5 text-success" aria-hidden="true" />
      {:else}
        <Copy class="size-3.5" aria-hidden="true" />
      {/if}
    </Button>
    <span class="sr-only" role="status">
      {status?.value === value ? (status.ok ? 'Скопировано.' : 'Не удалось скопировать.') : ''}
    </span>
  </div>
{:else}
  <span class="text-sm text-muted-foreground">Не указано</span>
{/if}
