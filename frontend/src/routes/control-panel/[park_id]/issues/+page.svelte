<script lang="ts">
  import { page } from '$app/state';
  import IssueList from '$lib/components/entities/issue/IssueList.svelte';

  const parkId = $derived(page.params.park_id ?? '');
</script>

<svelte:head>
  <title>Проблемы | Sparkly</title>
</svelte:head>

<IssueList {parkId} />
