<script lang="ts">
  import { createQuery } from '@tanstack/svelte-query';
  import { ArrowLeft, ArrowUpRight, Eye, EyeOff } from '@lucide/svelte';
  import { client } from '$proto';
  import { Button } from '$lib/components/ui/button/index.js';
  import * as CodeBlock from '$lib/components/ui/code-block/index.js';
  import PageHeader from '$lib/components/ui/page-header.svelte';
  import SupplyValue from '../supply/SupplyValue.svelte';
  import { useHighlightedCode } from '$lib/hooks/use-highlighted-code.svelte.js';

  let { parkId }: { parkId: string } = $props();
  const base = $derived(`/control-panel/${parkId}`);
  const agentDocs = 'https://github.com/arizona-bebras/sparkly/tree/main/agent';
  let showToken = $state(false);
  const tokenQuery = createQuery(() => ({
    queryKey: ['park', parkId, 'enrollment'],
    queryFn: async ({ signal }) => {
      const { park } = await client.park.getPark({ id: parkId }, { signal });
      return park?.token ?? '';
    },
    enabled: false,
    gcTime: 0,
    retry: false,
  }));

  function toggleToken() {
    showToken = !showToken;
    if (showToken) void tokenQuery.refetch();
  }

  const hostExample = `mkdir -p ../step-ca/local
docker compose cp step-ca:/run/envoy-pki/root_ca.crt ../step-ca/local/root_ca.crt
export SPARKLY_CA_CERT="$PWD/../step-ca/local/root_ca.crt"
cargo build -p sparkly-cli --bins
cargo rustc -p sparkly-host-example -- -C linker=target/debug/sparkly-link -C linker-flavor=gcc

read -rsp 'Токен регистрации: ' SPARKLY_ENROLLMENT_TOKEN
printf '\\n'
SPARKLY_ENROLLMENT_TOKEN="$SPARKLY_ENROLLMENT_TOKEN" \\
  SPARKLY_ENROLLMENT_URL=https://localhost:10002/devices/reg \\
  SPARKLY_INGEST_URL=https://localhost:10001/ingest \\
  target/debug/sparkly-host-example
unset SPARKLY_ENROLLMENT_TOKEN`;
  const commandLines = useHighlightedCode(
    () => hostExample,
    () => 'bash',
  );
</script>

<div class="flex min-w-0 flex-col gap-6 pb-8">
  <PageHeader
    title="Настройки парка"
    description="Регистрация устройств и проверка первой отправки телеметрии."
  >
    {#snippet actions()}
      <Button href={base} variant="outline" class="rounded-md max-sm:h-11"
        ><ArrowLeft aria-hidden="true" /> К обзору</Button
      >
    {/snippet}
  </PageHeader>

  <section
    id="onboarding"
    aria-labelledby="setup-title"
    class="min-w-0 max-w-4xl scroll-mt-17 rounded-lg border bg-card"
  >
    <header class="space-y-1 border-b p-4 sm:px-5">
      <h2 id="setup-title" class="text-base font-semibold">Подключение устройства</h2>
      <p class="max-w-prose text-sm text-muted-foreground">
        Для первого пакета используйте Linux-пример. Он регистрирует устройство и отправляет
        телеметрию по HTTPS с клиентским сертификатом.
      </p>
    </header>
    <ol class="divide-y">
      <li class="flex min-w-0 flex-col gap-2 p-4 sm:px-5">
        <h3 class="text-sm font-semibold">1. Скопируйте токен регистрации</h3>
        <p class="max-w-prose text-sm text-muted-foreground">
          Передайте токен агенту при первом запуске. Не добавляйте его в исходный код и не
          передавайте вместе с телеметрией.
        </p>
        <div
          class="flex min-w-0 flex-wrap items-center gap-2"
          aria-busy={showToken && tokenQuery.isFetching}
        >
          <Button variant="outline" class="rounded-md max-sm:h-11" onclick={toggleToken}>
            {#if showToken}<EyeOff aria-hidden="true" /> Скрыть токен{:else}<Eye
                aria-hidden="true"
              /> Показать токен{/if}
          </Button>
          {#if showToken}
            {#if tokenQuery.isFetching}
              <p role="status" class="text-sm text-muted-foreground">Загружаем токен…</p>
            {:else if tokenQuery.isError || !tokenQuery.data}
              <p role="alert" class="text-sm text-destructive">
                Не удалось получить токен этого парка.
              </p>
              <Button
                variant="ghost"
                class="rounded-md max-sm:h-11"
                onclick={() => tokenQuery.refetch()}>Повторить</Button
              >
            {:else}
              <SupplyValue value={tokenQuery.data} label="токен регистрации" />
            {/if}
          {/if}
        </div>
      </li>
      <li class="flex min-w-0 flex-col gap-2 p-4 sm:px-5">
        <h3 class="text-sm font-semibold">2. Запустите пример и отправьте пакет</h3>
        <p class="max-w-prose text-sm text-muted-foreground">
          Команды для Bash из каталога <code class="font-mono text-xs">agent/</code> при локальном запуске
          Compose. Для своего сервера укажите его адреса регистрации и приёма и сверяйте отпечаток PEM-сертификата
          CA с доверенным источником.
        </p>
        <CodeBlock.Root
          class="dark overflow-hidden rounded-lg border bg-background text-foreground"
        >
          <CodeBlock.Header class="flex items-center justify-between border-b bg-muted px-3 py-1.5">
            <CodeBlock.Title class="font-mono text-xs text-muted-foreground"
              >Bash · Linux</CodeBlock.Title
            >
            <CodeBlock.Actions>
              <CodeBlock.CopyButton
                value={hostExample}
                aria-label="Скопировать команды"
                class="max-sm:size-11"
              />
            </CodeBlock.Actions>
          </CodeBlock.Header>
          <CodeBlock.Content lineNumbers wrap class="px-3 py-3 font-mono text-xs leading-relaxed">
            {#each commandLines.current as line, index (index)}
              <CodeBlock.Line code={line} />
            {/each}
          </CodeBlock.Content>
        </CodeBlock.Root>
        <div class="mt-1 flex flex-wrap gap-x-5 gap-y-1 text-sm">
          <a
            class="inline-flex min-h-8 items-center gap-1 rounded-sm font-medium text-signal hover:underline max-sm:min-h-11"
            href={`${agentDocs}/examples/host`}
            >Требования Linux-примера <ArrowUpRight class="size-3.5" aria-hidden="true" /></a
          >
          <a
            class="inline-flex min-h-8 items-center gap-1 rounded-sm font-medium text-signal hover:underline max-sm:min-h-11"
            href={`${agentDocs}/crates/sparkly-esp`}
            >ESP32-S3: SDK и свой транспорт <ArrowUpRight class="size-3.5" aria-hidden="true" /></a
          >
        </div>
      </li>
      <li class="flex min-w-0 flex-col items-start gap-2 p-4 sm:px-5">
        <h3 class="text-sm font-semibold">3. Проверьте приём в Sparkly</h3>
        <p class="max-w-prose text-sm text-muted-foreground">
          Вернитесь в обзор и нажмите «Обновить». Устройство сначала появится в реестре; когда пакет
          сохранится, обзор покажет время его приёма.
        </p>
        <Button href={base} class="mt-1 rounded-md max-sm:h-11">Проверить приём</Button>
      </li>
    </ol>
  </section>
</div>
