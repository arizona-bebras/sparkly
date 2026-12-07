<script lang="ts">
  import type { IssueSeverity } from '$proto';
  import { issueSeverities } from '../issue-view.js';

  let { severity }: { severity: IssueSeverity } = $props();
  const level = $derived(issueSeverities.find(({ value }) => value === severity));
</script>

<span
  class="inline-flex items-center gap-1.5 font-medium {level?.color ?? 'text-muted-foreground'}"
>
  <span class="size-1.5 rounded-full bg-current" aria-hidden="true"></span>
  {level?.label ?? 'Не указана'}
</span>
