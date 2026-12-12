<script lang="ts">
  import { Code, ConnectError } from '@connectrpc/connect';
  import { createMutation } from '@tanstack/svelte-query';
  import { onMount } from 'svelte';
  import type { HTMLAttributes } from 'svelte/elements';
  import SubmitBtn from '$lib/components/forms/SubmitBtn.svelte';
  import { buttonVariants } from '$lib/components/ui/button/index.js';
  import { FieldGroup } from '$lib/components/ui/field/index.js';
  import * as Form from '$lib/components/ui/form/index.js';
  import { Input } from '$lib/components/ui/input/index.js';
  import { spaForm } from '$lib/form-spa-util.svelte';
  import { cn } from '$lib/utils.js';
  import { client, type Release } from '$proto';
  import { formSchema } from './schema.js';

  let {
    class: className,
    parkId,
    parkName,
    release,
    cancelHref,
    onSuccess,
    ...restProps
  }: HTMLAttributes<HTMLFormElement> & {
    parkId: string;
    parkName?: string;
    release?: Release;
    cancelHref?: string;
    onSuccess?: (release: Release) => void;
  } = $props();

  const save = createMutation(() => ({
    mutationFn: async (data: { version: string; name: string }) => {
      const response = release
        ? await client.release.updateRelease({ id: release.id, ...data })
        : await client.release.createRelease({ parkId, ...data });
      if (!response.release) throw new Error('Save was not confirmed');
      return response.release;
    },
    onSuccess: (savedRelease) => {
      onSuccess?.(savedRelease);
    },
  }));

  const { form, formData, isValid, enhance } = spaForm(formSchema, {
    resetForm: false,
    onSubmit({ cancel }) {
      if (save.isPending) cancel();
    },
    async onUpdated({ form }) {
      if (form.valid && !save.isPending) {
        await save.mutateAsync({
          version: form.data.version,
          name: form.data.name,
        });
      }
    },
  });

  const errorMessage = $derived.by(() => {
    if (!save.isError) return 'Не удалось сохранить релиз. Попробуйте снова.';
    const code = ConnectError.from(save.error).code;
    if (code === Code.PermissionDenied)
      return 'У вас нет доступа для сохранения релиза в этом парке.';
    if (code === Code.NotFound)
      return release
        ? 'Релиз больше недоступен. Проверьте список релизов.'
        : 'Парк больше недоступен.';
    return 'Не удалось сохранить релиз. Попробуйте снова.';
  });

  onMount(() => {
    if (release) {
      $formData.version = release.version;
      $formData.name = release.name;
    }
  });
</script>

<form
  method="POST"
  use:enhance
  aria-busy={save.isPending}
  class={cn(
    'flex flex-col gap-4',
    cancelHref && 'w-full max-w-xl rounded-lg border bg-card p-4 sm:p-5',
    className,
  )}
  {...restProps}
>
  {#if parkName}
    <p class="text-sm text-muted-foreground">
      Парк: <strong class="font-medium text-foreground [overflow-wrap:anywhere]">{parkName}</strong>
    </p>
  {/if}

  <FieldGroup>
    <Form.Field {form} name="version">
      <Form.Control>
        {#snippet children({ props })}
          <Input
            type="magic"
            magicProps={{ type: 'text', label: 'Версия', placeholder: 'Например, v1.0.0' }}
            {...props}
            bind:value={$formData.version}
          />
        {/snippet}
      </Form.Control>
      <Form.Description>Версия релиза (от 1 до 30 символов).</Form.Description>
      <Form.FieldErrors />
    </Form.Field>

    <Form.Field {form} name="name">
      <Form.Control>
        {#snippet children({ props })}
          <Input
            type="magic"
            magicProps={{
              type: 'text',
              label: 'Название',
              placeholder: 'Например, Стабильная версия с новыми датчиками',
            }}
            {...props}
            bind:value={$formData.name}
          />
        {/snippet}
      </Form.Control>
      <Form.Description>Краткое описание или название релиза.</Form.Description>
      <Form.FieldErrors />
    </Form.Field>

    {#if cancelHref}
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
          {isValid}
          label={release ? 'Обновить релиз' : 'Создать релиз'}
          isAuthError={save.isError}
          isLoading={save.isPending}
          {errorMessage}
          buttonClass="w-auto rounded-md max-sm:h-11"
        />
      </div>
    {:else}
      <SubmitBtn
        {isValid}
        label={release ? 'Обновить релиз' : 'Создать релиз'}
        isAuthError={save.isError}
        isLoading={save.isPending}
        {errorMessage}
      />
    {/if}
  </FieldGroup>
</form>
