<script lang="ts" module>
  import { type VariantProps, tv } from 'tailwind-variants';

  export const labelInputVariants = tv({
    base: 'peer text-foreground block h-10 w-full rounded-lg border border-input bg-transparent px-3.5 text-sm shadow-xs transition-[color,box-shadow,border-color] outline-none autofill:shadow-[inset_0_0_0px_1000px_var(--background)] focus:ring-[2px] disabled:cursor-not-allowed disabled:opacity-50',
    variants: {
      ringColor: {
        muted: 'focus:ring-ring/40',
        primary: 'focus:ring-primary',
        secondary: 'focus:ring-secondary',
        destructive: 'focus:ring-destructive',
        red: 'focus:ring-red-600',
        blue: 'focus:ring-blue-600',
        green: 'focus:ring-green-600',
        yellow: 'focus:ring-yellow-600',
        purple: 'focus:ring-purple-600',
        pink: 'focus:ring-pink-600',
        orange: 'focus:ring-orange-600',
        cyan: 'focus:ring-cyan-600',
        indigo: 'focus:ring-indigo-600',
        violet: 'focus:ring-violet-600',
        rose: 'focus:ring-rose-600',
        amber: 'focus:ring-amber-600',
        lime: 'focus:ring-lime-600',
        emerald: 'focus:ring-emerald-600',
        sky: 'focus:ring-sky-600',
        slate: 'focus:ring-slate-600',
        fuchsia: 'focus:ring-fuchsia-600',
      },
      hasPasswordToggle: {
        true: 'pr-9',
      },
    },
    defaultVariants: {
      ringColor: 'muted',
    },
  });

  export type RingColor = VariantProps<typeof labelInputVariants>['ringColor'];
</script>

<script lang="ts">
  import EyeIcon from '@lucide/svelte/icons/eye';
  import EyeOffIcon from '@lucide/svelte/icons/eye-off';
  import { cn, type WithElementRef } from '$lib/utils.js';
  import type { HTMLInputAttributes as InputAttributes } from 'svelte/elements';

  type InputType = 'text' | 'email' | 'password' | 'search' | 'tel' | 'url' | 'number' | 'hidden';

  export type Props = WithElementRef<
    Omit<InputAttributes, 'type'> & {
      type?: InputType;
      label?: string;
      ringColor?: RingColor;
      containerClassName?: string;
      inputClassName?: string;
    },
    HTMLInputElement
  >;

  let {
    ref = $bindable(null),
    value = $bindable(),
    label = '',
    ringColor = 'muted',
    containerClassName,
    inputClassName,
    class: className,
    type = 'text',
    placeholder = '',
    disabled = false,
    ...restProps
  }: Props = $props();

  let isVisible = $state(false);
  let isPasswordType = $derived(type === 'password');
  let inputType = $derived(isPasswordType ? (isVisible ? 'text' : 'password') : type);

  function toggleVisibility() {
    isVisible = !isVisible;
  }
  let id = $props.id();
</script>

<div class={cn('group relative w-full', className, containerClassName)}>
  <input
    bind:this={ref}
    bind:value
    data-slot="label-input"
    class={cn(
      labelInputVariants({ ringColor, hasPasswordToggle: isPasswordType }),
      inputClassName,
      'placeholder:opacity-0 placeholder:transition-opacity focus:placeholder:opacity-100 focus:placeholder:delay-100 focus:placeholder:duration-200',
    )}
    {placeholder}
    type={inputType}
    {disabled}
    {id}
    {...restProps}
  />

  <label
    class="bg-background in-data-[slot=card]:bg-card in-data-[slot=dialog-content]:bg-popover in-data-[slot=popover-content]:bg-popover text-muted-foreground pointer-events-none absolute inset-y-0 left-1.75 my-auto block h-fit origin-top-left -translate-y-[19px] scale-[.8] rounded-sm px-2 text-sm whitespace-nowrap transition-transform duration-200 will-change-transform peer-placeholder-shown:translate-y-0 peer-placeholder-shown:scale-100 peer-focus:-translate-y-[19px] peer-focus:scale-[.8]"
    for={id}
  >
    {label}
  </label>

  {#if isPasswordType}
    <button
      class="text-muted-foreground/80 hover:text-foreground focus-visible:border-ring focus-visible:ring-ring/50 absolute inset-y-0 end-0 flex h-full w-9 items-center justify-center rounded-e-md transition-[color,box-shadow] outline-none focus:z-10 focus-visible:ring-[3px] disabled:pointer-events-none disabled:cursor-not-allowed disabled:opacity-50"
      type="button"
      onclick={toggleVisibility}
      aria-label={isVisible ? 'Hide password' : 'Show password'}
      aria-pressed={isVisible}
      {disabled}
    >
      {#if isVisible}
        <EyeOffIcon class="size-4" aria-hidden="true" />
      {:else}
        <EyeIcon class="size-4" aria-hidden="true" />
      {/if}
    </button>
  {/if}
</div>
