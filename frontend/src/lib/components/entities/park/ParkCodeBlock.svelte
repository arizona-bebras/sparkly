<script lang="ts">
  import * as CodeBlock from '$lib/components/ui/code-block/index.js';
  import { useHighlightedCode } from '$lib/hooks/use-highlighted-code.svelte.js';
  import { RustIcon, CIcon } from '$lib/components/icons/index.js';
  import { cn } from '$lib/utils.js';

  let {
    number,
    title,
    file,
    code,
    lang,
    isLast = false,
    class: className,
  }: {
    number?: number | string;
    title?: string;
    file: string;
    code: string;
    lang: 'rust' | 'c' | 'bash';
    isLast?: boolean;
    class?: string;
  } = $props();

  const lines = useHighlightedCode(
    () => code,
    () => lang,
  );
</script>

{#snippet content()}
  <div class="flex flex-col gap-2.5">
    {#if title}
      <div class="flex min-h-8 items-center">
        <h3 class="text-sm leading-tight font-semibold text-foreground">
          {title}
        </h3>
      </div>
    {/if}

    <CodeBlock.Root
      class="dark overflow-hidden rounded-xl border border-neutral-800 bg-neutral-950 text-neutral-100 shadow-xs"
    >
      <CodeBlock.Header
        class="flex items-center justify-between border-b border-neutral-800/80 bg-neutral-900/60 px-4 py-2"
      >
        <CodeBlock.Title class="flex items-center gap-1.5 font-mono text-xs text-neutral-400">
          {#if lang === 'rust'}
            <RustIcon class="size-3.5 text-[#dea584]" />
          {:else if lang === 'c'}
            <CIcon class="size-3.5" />
          {/if}
          <span>{file}</span>
        </CodeBlock.Title>
        <CodeBlock.Actions>
          <CodeBlock.CopyButton value={code} class="text-neutral-400 hover:text-white" />
        </CodeBlock.Actions>
      </CodeBlock.Header>

      <CodeBlock.Content
        lineNumbers
        wrap
        class="overflow-hidden px-5 py-3.5 font-mono text-xs leading-relaxed text-neutral-200"
      >
        {#each lines.current as line, lineIndex (lineIndex)}
          <CodeBlock.Line code={line} />
        {/each}
      </CodeBlock.Content>
    </CodeBlock.Root>
  </div>
{/snippet}

{#if number !== undefined}
  <div class={cn('relative flex gap-4 sm:gap-5', className)}>
    <div class="flex flex-col items-center">
      <div class="flex h-8 items-center justify-center">
        <div
          class="z-10 flex size-7 shrink-0 items-center justify-center rounded-full bg-neutral-900 text-xs font-semibold text-white shadow-xs ring-4 ring-card dark:bg-primary dark:text-primary-foreground"
        >
          {number}
        </div>
      </div>

      {#if !isLast}
        <div
          class="my-1 w-0 flex-1 border-l-2 border-dashed border-border"
          aria-hidden="true"
        ></div>
      {/if}
    </div>

    <div class="min-w-0 flex-1 {!isLast ? 'pb-7' : 'pb-2'}">
      {@render content()}
    </div>
  </div>
{:else}
  <div class={className}>
    {@render content()}
  </div>
{/if}
