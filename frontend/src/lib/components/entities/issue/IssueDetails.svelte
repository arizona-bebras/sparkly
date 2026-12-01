<script lang="ts">
  import { page } from '$app/state';
  import { client } from '$proto';
  import { Code, ConnectError } from '@connectrpc/connect';
  import { createQuery, createMutation, useQueryClient } from '@tanstack/svelte-query';
  import { Check, Copy, RefreshCw } from '@lucide/svelte';
  import { Button } from '$lib/components/ui/button/index.js';
  import FeedbackState from '$lib/components/ui/feedback-state.svelte';
  import PageHeader from '$lib/components/ui/page-header.svelte';
  import { Skeleton } from '$lib/components/ui/skeleton/index.js';
  import IssueDateCell from './cells/IssueDateCell.svelte';
  import IssueSeverityCell from './cells/IssueSeverityCell.svelte';
  import IssueStatusCell from './cells/IssueStatusCell.svelte';

  let { parkId, issueId }: { parkId: string; issueId: string } = $props();

  const queryClient = useQueryClient();
  const backHref = $derived(`/control-panel/${parkId}/issues${page.url.search}`);

  const detailKey = (targetPark: string, id: string) => ['issue', targetPark, id];

  const issueQuery = createQuery(() => {
    const targetPark = parkId;
    const id = issueId;
    return {
      queryKey: detailKey(targetPark, id),
      queryFn: async ({ signal }) => {
        const { issue } = await client.issue.getIssue({ id }, { signal });
        return issue?.parkId === targetPark ? issue : null;
      },
      enabled: !!(targetPark && id),
    };
  });

  const resolveMutation = createMutation(() => ({
    mutationKey: ['resolveIssue'],
    mutationFn: ({ id }: { id: string; park: string }) => client.issue.resolveIssue({ id }),
    onSuccess: ({ issue }, { id, park }) => {
      if (issue?.parkId === park) queryClient.setQueryData(detailKey(park, id), issue);
      void queryClient.invalidateQueries({ queryKey: ['issues', park] });
      void queryClient.invalidateQueries({ queryKey: detailKey(park, id) });
    },
  }));

  const issue = $derived(issueQuery.data);
  const notFound = $derived(
    issue === null ||
      (issueQuery.error instanceof ConnectError && issueQuery.error.code === Code.NotFound),
  );
  const currentMutation = $derived(
    resolveMutation.variables?.id === issueId && resolveMutation.variables?.park === parkId,
  );
  let copyResult = $state<{ id: string; copied: boolean }>();

  async function copyId(id: string) {
    try {
      await navigator.clipboard.writeText(id);
      copyResult = { id, copied: true };
    } catch {
      copyResult = { id, copied: false };
    }
  }
</script>

{#if issueQuery.isPending}
  <div class="space-y-5" aria-busy="true" aria-label="Загрузка проблемы">
    <Skeleton class="h-8 w-72 max-w-full rounded-sm" />
    <Skeleton class="h-32 w-full rounded-md" />
  </div>
{:else if !issue}
  <div class="rounded-lg border">
    <FeedbackState
      title={notFound ? 'Проблема не найдена' : 'Не удалось загрузить проблему'}
      description={notFound
        ? 'Проверьте, что ссылка относится к текущему парку.'
        : 'Повторите загрузку или вернитесь к списку.'}
      error
    >
      <div class="flex flex-wrap justify-center gap-2">
        {#if !notFound}
          <Button
            variant="outline"
            class="rounded-md"
            onclick={() => issueQuery.refetch()}
            disabled={issueQuery.isFetching}>Повторить</Button
          >
        {/if}
        <Button variant="outline" class="rounded-md" href={backHref}>К списку проблем</Button>
      </div>
    </FeedbackState>
  </div>
{:else}
  <div class="flex min-w-0 flex-col gap-5">
    <PageHeader title={issue.title}>
      {#snippet actions()}
        <Button
          variant="outline"
          size="icon"
          class="cursor-pointer rounded-md max-sm:size-11"
          aria-label="Обновить проблему"
          title="Обновить проблему"
          disabled={issueQuery.isFetching}
          onclick={() => issueQuery.refetch()}
        >
          <RefreshCw class={issueQuery.isFetching ? 'motion-safe:animate-spin' : ''} />
        </Button>
        {#if !issue.isResolved}
          <Button
            class="cursor-pointer rounded-md max-sm:h-11"
            disabled={currentMutation && resolveMutation.isPending}
            onclick={() => resolveMutation.mutate({ id: issue.id, park: parkId })}
          >
            <Check />
            {currentMutation && resolveMutation.isPending ? 'Сохраняем…' : 'Отметить как решённую'}
          </Button>
        {/if}
      {/snippet}
      <div class="flex flex-wrap items-center gap-x-5 gap-y-1 pt-1 text-sm">
        <IssueStatusCell isResolved={issue.isResolved} />
        <IssueSeverityCell severity={issue.severity} />
      </div>
    </PageHeader>

    {#if currentMutation && resolveMutation.isError && !issue.isResolved}
      <p class="rounded-md border border-destructive/35 bg-destructive/5 p-3 text-sm" role="alert">
        Не удалось отметить проблему как решённую. Она остаётся открытой; попробуйте ещё раз.
      </p>
    {:else if issueQuery.isError}
      <p class="rounded-md border border-warning/35 bg-warning/5 p-3 text-sm" role="alert">
        Не удалось обновить проблему. Показаны последние загруженные данные.
      </p>
    {/if}

    <div class="grid min-w-0 items-start gap-5 lg:grid-cols-[minmax(0,1fr)_17rem]">
      <section
        class="min-w-0 overflow-hidden rounded-lg border"
        aria-labelledby="issue-description"
      >
        <h2 id="issue-description" class="border-b bg-muted px-4 py-3 text-sm font-semibold">
          Описание
        </h2>
        {#if issue.description}
          <p
            class="max-w-[75ch] px-4 py-4 text-sm leading-6 whitespace-pre-wrap [overflow-wrap:anywhere]"
          >
            {issue.description}
          </p>
        {:else}
          <p class="px-4 py-4 text-sm text-muted-foreground">У этой проблемы нет описания.</p>
        {/if}
        <p class="border-t px-4 py-3 text-sm text-muted-foreground">
          Связанные события, устройства и логи пока недоступны.
        </p>
      </section>

      <aside class="min-w-0 overflow-hidden rounded-lg border" aria-labelledby="issue-context">
        <h2 id="issue-context" class="border-b bg-muted px-4 py-3 text-sm font-semibold">
          О проблеме
        </h2>
        <dl class="divide-y text-sm">
          <div class="space-y-1 px-4 py-3">
            <dt class="text-muted-foreground">Первое появление</dt>
            <dd><IssueDateCell value={issue.firstAt} /></dd>
          </div>
          <div class="space-y-1 px-4 py-3">
            <dt class="text-muted-foreground">Последнее появление</dt>
            <dd><IssueDateCell value={issue.lastAt} /></dd>
          </div>
          {#if issue.isResolved}
            <div class="space-y-1 px-4 py-3">
              <dt class="text-muted-foreground">Отмечена как решённая</dt>
              <dd><IssueDateCell value={issue.resolvedAt} /></dd>
            </div>
          {/if}
          <div class="space-y-1 px-4 py-3">
            <dt class="text-muted-foreground">Идентификатор</dt>
            <dd class="flex items-start justify-between gap-2">
              <code class="min-w-0 pt-1 font-mono text-xs leading-5 [overflow-wrap:anywhere]"
                >{issue.id}</code
              >
              <Button
                variant="ghost"
                size="icon-sm"
                class="cursor-pointer rounded-md max-sm:size-11"
                aria-label="Скопировать ID проблемы"
                title="Скопировать ID проблемы"
                onclick={() => copyId(issue.id)}
              >
                {#if copyResult?.id === issue.id && copyResult.copied}
                  <Check class="text-success" />
                {:else}
                  <Copy />
                {/if}
              </Button>
            </dd>
            <dd class="text-xs text-muted-foreground empty:sr-only" role="status">
              {copyResult?.id === issue.id
                ? copyResult.copied
                  ? 'ID скопирован.'
                  : 'Не удалось скопировать ID. Выделите и скопируйте его вручную.'
                : ''}
            </dd>
          </div>
        </dl>
        <p class="border-t px-4 py-2 text-xs text-muted-foreground">
          Даты и время — в вашей часовой зоне.
        </p>
      </aside>
    </div>
  </div>
{/if}
