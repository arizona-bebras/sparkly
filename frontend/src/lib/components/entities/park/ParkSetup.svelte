<script lang="ts">
  import { page } from '$app/state';
  import { createQuery } from '@tanstack/svelte-query';
  import { ArrowLeft, Eye, EyeOff } from '@lucide/svelte';
  import { client } from '$proto';
  import * as Accordion from '$lib/components/ui/accordion/index.js';
  import { Badge } from '$lib/components/ui/badge/index.js';
  import { Button } from '$lib/components/ui/button/index.js';
  import PageHeader from '$lib/components/ui/page-header.svelte';
  import * as Tabs from '$lib/components/ui/tabs/index.js';
  import { CIcon, RustIcon } from '$lib/components/icons/index.js';
  import SupplyValue from '../supply/SupplyValue.svelte';
  import ParkCodeBlock from './ParkCodeBlock.svelte';

  let { parkId }: { parkId: string } = $props();
  const base = $derived(`/control-panel/${parkId}`);

  const initialOpen =
    page.url.searchParams.has('onboarding') ||
    page.url.searchParams.get('open') === 'onboarding' ||
    page.url.hash === '#onboarding';

  let accordionValue = $state<string>(initialOpen ? 'onboarding' : '');
  let selectedLang = $state<'rust' | 'c'>('rust');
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

  function switchLanguage(lang: 'rust' | 'c') {
    selectedLang = lang;
  }

  const examples = {
    rust: {
      file: 'main.rs',
      install: `# Установите CLI Sparkly.
cargo install sparkly-cli --locked

# В каталоге прошивки добавьте зависимости и настройте линкер.
sparkly init --chip esp32s3 --sdk-path /path/to/sparkly/agent`,
      configure: `use sparkly_agent::{counter, metric};
use sparkly_esp::{Agent, Config};

let config = Config::new(
    ENROLLMENT_URL,
    INGEST_URL,
    include_bytes!("sparkly-ca.pem"),
)
.with_enrollment_token(provisioning.enrollment_token());`,
      start: `let mut agent = Agent::start(config, &wifi, &mut credentials)?;
log::info!("Датчик запущен");`,
      sample: `let temperature = read_temperature_c();
metric!("sensor.temperature_c").set(temperature);
counter!("sensor.samples").increment(1);
if temperature > 40.0 {
    log::warn!("Высокая температура датчика: {temperature:.1} °C");
}

agent.poll().await?;`,
    },
    c: {
      file: 'main.c',
      install: `# Включите модуль в prj.conf: CONFIG_SPARKLY=y
west update sparkly`,
      configure: `#include <sparkly/zephyr.h>

const sparkly_config_t config = {
    .enrollment_url = ENROLLMENT_URL,
    .ingest_url = INGEST_URL,
    .ca_pem = sparkly_ca_pem,
    .enrollment_token = provisioning_enrollment_token(),
};`,
      start: `sparkly_agent_t *agent = NULL;
int status = sparkly_agent_start(&config, &zephyr_port, &agent);
if (status != SPARKLY_OK) {
    return status;
}
SPARKLY_LOG_INFO("Датчик запущен");`,
      sample: `double temperature = read_temperature_c();
SPARKLY_METRIC_SET("sensor.temperature_c", temperature);
SPARKLY_COUNTER_ADD("sensor.samples", 1);
if (temperature > 40.0) {
    SPARKLY_LOG_WARN("Температура датчика выше 40 °C");
}

status = sparkly_agent_poll(agent);
if (status != SPARKLY_OK) {
    return status;
}`,
    },
  };

  const example = $derived(examples[selectedLang]);
  const codeSteps = $derived([
    {
      number: 2,
      title: 'Подключите библиотеку агента',
      file: 'Терминал',
      lang: 'bash' as const,
      code: example.install,
    },
    {
      number: 3,
      title: 'Передайте настройки подключения и токен парка',
      code: example.configure,
    },
    {
      number: 4,
      title: 'Запустите агент при старте прошивки',
      code: example.start,
    },
    {
      number: 5,
      title: 'Записывайте метрики и логи, обрабатывайте очередь',
      code: example.sample,
    },
  ]);
</script>

<div class="flex min-w-0 flex-col gap-8 pb-10">
  <PageHeader
    title="Настройки парка"
    description="Конфигурация параметров парка и руководство по интеграции устройств"
  >
    {#snippet actions()}
      <Button href={base} variant="outline" class="rounded-md max-sm:h-11">
        <ArrowLeft aria-hidden="true" /> К обзору
      </Button>
    {/snippet}
  </PageHeader>

  <Accordion.Root
    id="onboarding"
    type="single"
    bind:value={accordionValue}
    class="scroll-mt-17 rounded-lg border bg-card shadow-xs"
  >
    <Accordion.Item value="onboarding" class="border-none">
      <Accordion.Trigger class="cursor-pointer px-5 py-4 hover:no-underline">
        <div class="flex items-center gap-2.5">
          <span class="text-base font-semibold">Подключение устройства к парку</span>
          <Badge variant="secondary" class="text-xs font-normal">5 шагов</Badge>
        </div>
      </Accordion.Trigger>

      <Accordion.Content class="px-5 pt-1 pb-6">
        <div class="mb-6 flex border-b border-border/60 pt-1 pb-4">
          <Tabs.Root
            value={selectedLang}
            onValueChange={(val) => {
              if (val === 'rust' || val === 'c') switchLanguage(val);
            }}
          >
            <Tabs.List class="grid w-40 grid-cols-2">
              <Tabs.Trigger
                value="rust"
                onclick={() => switchLanguage('rust')}
                class="flex cursor-pointer items-center gap-1.5 text-xs font-medium"
              >
                <RustIcon class="size-3.5 text-[#dea584]" />
                <span>Rust</span>
              </Tabs.Trigger>
              <Tabs.Trigger
                value="c"
                onclick={() => switchLanguage('c')}
                class="flex cursor-pointer items-center gap-1.5 text-xs font-medium"
              >
                <CIcon class="size-3.5" />
                <span>Zephyr</span>
              </Tabs.Trigger>
            </Tabs.List>
          </Tabs.Root>
        </div>

        <div class="flex flex-col">
          <div class="relative flex gap-4 sm:gap-5">
            <div class="flex flex-col items-center">
              <div class="flex h-8 items-center justify-center">
                <div
                  class="z-10 flex size-7 shrink-0 items-center justify-center rounded-full bg-neutral-900 text-xs font-semibold text-white shadow-xs ring-4 ring-card dark:bg-primary dark:text-primary-foreground"
                >
                  1
                </div>
              </div>
              <div
                class="my-1 w-0 flex-1 border-l-2 border-dashed border-border"
                aria-hidden="true"
              ></div>
            </div>

            <div class="flex min-w-0 flex-1 flex-col gap-2.5 pb-7">
              <div class="flex min-h-8 items-center">
                <h3 class="text-sm leading-tight font-semibold text-foreground">
                  Скопируйте токен регистрации
                </h3>
              </div>
              <p class="max-w-prose text-sm text-muted-foreground">
                Передайте токен агенту при первом запуске. Не добавляйте его в исходный код и не
                передавайте вместе с телеметрией.
              </p>
              <div
                class="flex min-w-0 flex-wrap items-center gap-2"
                aria-busy={showToken && tokenQuery.isFetching}
              >
                <Button
                  variant="outline"
                  class="cursor-pointer rounded-md max-sm:h-11"
                  onclick={toggleToken}
                >
                  {#if showToken}
                    <EyeOff aria-hidden="true" /> Скрыть токен
                  {:else}
                    <Eye aria-hidden="true" /> Показать токен
                  {/if}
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
                      onclick={() => tokenQuery.refetch()}
                    >
                      Повторить
                    </Button>
                  {:else}
                    <SupplyValue value={tokenQuery.data} label="токен регистрации" />
                  {/if}
                {/if}
              </div>
            </div>
          </div>

          {#each codeSteps as step, index (step.number)}
            <ParkCodeBlock
              number={step.number}
              title={step.title}
              file={step.file ?? example.file}
              code={step.code}
              lang={step.lang ?? selectedLang}
              isLast={index === codeSteps.length - 1}
            />
          {/each}
        </div>
      </Accordion.Content>
    </Accordion.Item>
  </Accordion.Root>
</div>
