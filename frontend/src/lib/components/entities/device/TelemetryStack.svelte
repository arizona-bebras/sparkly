<script lang="ts">
  import type { StackFrame } from '$proto';
  let { frames }: { frames: StackFrame[] } = $props();
</script>

{#if frames.length}
  <div class="space-y-1.5">
    <h3 class="text-xs font-medium text-muted-foreground">Стек вызовов</h3>
    <ol class="divide-y rounded-md border bg-background font-mono text-xs">
      {#each frames as frame, index (index)}
        <li class="grid grid-cols-[2rem_1fr] gap-2 px-3 py-1.5">
          <span class="text-muted-foreground tabular-nums">#{index}</span>
          {#if frame.file}
            <span class="break-all"
              >{frame.file}{frame.line ? `:${frame.line}` : ''}
              <span class="text-muted-foreground">0x{frame.pc.toString(16)}</span></span
            >
          {:else}
            <span>0x{frame.pc.toString(16)}</span>
          {/if}
        </li>
      {/each}
    </ol>
  </div>
{/if}
