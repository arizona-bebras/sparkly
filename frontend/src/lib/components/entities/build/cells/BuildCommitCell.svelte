<script lang="ts">
  import SupplyValue from '../../supply/SupplyValue.svelte';

  let { commit }: { commit: string } = $props();
</script>

<SupplyValue value={commit} short={commit.slice(0, 10)} label="Git-коммит" />
