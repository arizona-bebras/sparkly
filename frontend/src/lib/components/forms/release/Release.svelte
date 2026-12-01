<script lang="ts">
  import { Code, ConnectError } from '@connectrpc/connect';
  import { createMutation } from '@tanstack/svelte-query';
  import { onMount } from 'svelte';
  import SubmitBtn from '$lib/components/forms/SubmitBtn.svelte';
  import { buttonVariants } from '$lib/components/ui/button/index.js';
  import * as Form from '$lib/components/ui/form/index.js';
  import { Input } from '$lib/components/ui/input/index.js';
  import { spaForm } from '$lib/form-spa-util.svelte';
  import { client, type Release } from '$proto';
  import { formSchema } from './schema.js';

  let {
    parkId,
    parkName,
    release,
    cancelHref,
    onSuccess,
  }: {
    parkId: string;
    parkName: string;
    release?: Release;
    cancelHref: string;
    onSuccess: (release: Release) => void;
  } = $props();

  const save = createMutation(() => ({
    mutationFn: async (data: { version: string; name: string }) => {
      const response = release
        ? await client.release.updateRelease({ id: release.id, ...data })
        : await client.release.createRelease({ parkId, ...data });
      if (!response.release) throw new Error('Save was not confirmed');
      return response.release;
    },
    onSuccess,
  }));
  const { form, formData, enhance } = spaForm(formSchema, {
    resetForm: false,
    onSubmit({ cancel }) {
      if (save.isPending) cancel();
    },
    onUpdated({ form }) {
      if (form.valid && !save.isPending) save.mutate(form.data);
    },
  });
  const valid = $derived(formSchema.safeParse($formData).success);
  const error = $derived.by(() => {
    if (!save.isError) return '';
    const code = ConnectError.from(save.error).code;
    if (code === Code.PermissionDenied)
      return 'У вас нет доступа для сохранения релиза в этом парке.';
    if (code === Code.NotFound)
      return release
        ? 'Релиз больше недоступен. Проверьте список релизов.'
        : 'Парк больше недоступен.';
    return 'Не удалось сохранить релиз. Введённые данные сохранены в форме. Повторите попытку.';
  });

  onMount(() => {
    if (release) $formData = { name: release.name, version: release.version };
  });
</script>

<form
  method="POST"
  use:enhance
  aria-busy={save.isPending}
  class="flex w-full max-w-xl flex-col gap-5 rounded-lg border bg-card p-4 sm:p-5"
>
  <div class="space-y-1">
    <p class="text-sm text-muted-foreground">
      Парк: <strong class="font-medium text-foreground [overflow-wrap:anywhere]">{parkName}</strong>
    </p>
    {#if !release}
      <p class="text-sm text-muted-foreground">
        Создание релиза не отправляет прошивку на устройства и не назначает целевую группу.
      </p>
    {/if}
  </div>

  <fieldset disabled={save.isPending} class="grid min-w-0 gap-4">
    <Form.Field {form} name="name">
      <Form.Control>
        {#snippet children({ props })}
          <Form.Label>Название</Form.Label>
          <Input
            {...props}
            class="mt-1.5 rounded-md max-sm:h-11"
            placeholder="Например, Стабильная ветка шлюза"
            maxlength={100}
            bind:value={$formData.name}
          />
        {/snippet}
      </Form.Control>
      <Form.FieldErrors />
    </Form.Field>
    <Form.Field {form} name="version">
      <Form.Control>
        {#snippet children({ props })}
          <Form.Label>Версия</Form.Label>
          <Input
            {...props}
            class="mt-1.5 rounded-md font-mono max-sm:h-11"
            placeholder="Например, v2.6.1"
            maxlength={30}
            bind:value={$formData.version}
          />
        {/snippet}
      </Form.Control>
      <Form.Description
        >До 30 символов. Используйте версию, по которой команда узнает прошивку.</Form.Description
      >
      <Form.FieldErrors />
    </Form.Field>
  </fieldset>

  {#if error}<p
      class="rounded-md border border-destructive/35 p-3 text-sm text-destructive"
      role="alert"
    >
      {error}
    </p>{/if}

  <div class="flex flex-wrap items-center justify-end gap-2 border-t pt-4">
    <a
      href={save.isPending ? undefined : cancelHref}
      aria-disabled={save.isPending || undefined}
      class={buttonVariants({
        variant: 'outline',
        class: 'rounded-md max-sm:h-11 aria-disabled:opacity-50',
      })}>Отмена</a
    >
    <SubmitBtn
      isValid={() => valid && !save.isPending}
      label={save.isPending ? 'Сохранение…' : release ? 'Сохранить изменения' : 'Создать релиз'}
      isAuthError={false}
      isLoading={save.isPending}
      buttonClass="w-auto rounded-md max-sm:h-11"
    />
  </div>
</form>
