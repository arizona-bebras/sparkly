<script lang="ts">
  import type { Release } from '$proto';
  import SupplyDate from '../supply/SupplyDate.svelte';
  import ReleaseNameCell from './cells/ReleaseNameCell.svelte';

  let { releases, search }: { releases: Release[]; search: string } = $props();
</script>

<ol class="rounded-lg border bg-card px-4 sm:px-5" aria-label="История создания релизов">
  {#each releases as release, index (release.id)}
    <li
      class="relative grid gap-1 py-3 pl-6 sm:grid-cols-[minmax(0,1fr)_auto] sm:items-center sm:gap-4"
    >
      {#if index < releases.length - 1}
        <span class="absolute top-7 -bottom-7 left-1 block w-px bg-border" aria-hidden="true"
        ></span>
      {/if}
      <span
        class="absolute top-7 left-0 size-2.25 rounded-full border border-muted-foreground bg-card"
        aria-hidden="true"
      ></span>
      <ReleaseNameCell {release} {search} />
      <SupplyDate value={release.createdAt} />
    </li>
  {/each}
</ol>
