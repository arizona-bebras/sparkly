<script lang="ts">
  let {
    title,
    id,
    parkId,
    description,
    search,
  }: {
    title: string;
    id: string;
    parkId: string;
    description?: string;
    search: string;
  } = $props();
</script>

<div class="flex min-w-52 max-w-xl flex-col gap-0.5 whitespace-normal">
  <a
    href="/control-panel/{parkId}/issues/{id}{search}"
    class="w-fit max-w-full rounded-xs font-medium break-words text-signal underline-offset-3 hover:underline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring"
  >
    {title}
  </a>
  {#if description}
    <span class="line-clamp-1 break-words text-xs text-muted-foreground">{description}</span>
  {/if}
</div>
