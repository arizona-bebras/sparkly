<script lang="ts">
  import type { DateRange } from 'bits-ui';
  import CalendarIcon from '@lucide/svelte/icons/calendar';
  import { DateFormatter, getLocalTimeZone, today, type DateValue } from '@internationalized/date';
  import { MediaQuery } from 'svelte/reactivity';
  import * as Popover from '$lib/components/ui/popover/index.js';
  import { RangeCalendar } from '$lib/components/ui/range-calendar/index.js';
  import { buttonVariants } from '$lib/components/ui/button/index.js';
  import { Separator } from '$lib/components/ui/separator/index.js';
  import { Badge } from '$lib/components/ui/badge/index.js';
  import { cn } from '$lib/utils.js';

  let {
    value = $bindable(),
    placeholder = 'Период',
    class: className,
    maxValue = today(getLocalTimeZone()),
  }: {
    value?: DateRange;
    placeholder?: string;
    class?: string;
    maxValue?: DateValue;
  } = $props();

  let calendarPlaceholder = $state<DateValue>(value?.start ?? today(getLocalTimeZone()));
  const emptyRange: DateRange = { start: undefined, end: undefined };

  function setCalendarRange(range?: DateRange) {
    value = range?.start ? range : undefined;
  }

  const df = new DateFormatter('ru-RU', {
    month: 'short',
    day: 'numeric',
  });
  const wide = new MediaQuery('(min-width: 640px)');
</script>

<Popover.Root>
  <Popover.Trigger
    class={buttonVariants({
      variant: 'outline',
      size: 'sm',
      class: cn('h-9 gap-1.5 rounded-md cursor-pointer max-sm:h-11', className),
    })}
  >
    <CalendarIcon class="size-3.5 text-muted-foreground" />
    <span>{placeholder}</span>
    {#if value?.start}
      <Separator orientation="vertical" class="mx-1 h-4" />
      <Badge variant="secondary" class="rounded-sm px-1.5 font-normal text-[11px]">
        {#if value.end}
          {df.format(value.start.toDate(getLocalTimeZone()))} - {df.format(
            value.end.toDate(getLocalTimeZone()),
          )}
        {:else}
          {df.format(value.start.toDate(getLocalTimeZone()))}
        {/if}
      </Badge>
    {/if}
  </Popover.Trigger>
  <Popover.Content class="w-auto rounded-lg p-0" align="start">
    <RangeCalendar
      bind:value={() => value ?? emptyRange, setCalendarRange}
      bind:placeholder={calendarPlaceholder}
      numberOfMonths={wide.current ? 2 : 1}
      locale="ru-RU"
      {maxValue}
    />
  </Popover.Content>
</Popover.Root>
