<script lang="ts">
  import { onMount } from 'svelte';
  import { page } from '$app/state';
  import { goto } from '$app/navigation';
  import type { DateRange } from 'bits-ui';
  import { today, getLocalTimeZone } from '@internationalized/date';
  import { Calendar, ChevronDown, Clock } from '@lucide/svelte';
  import { Button, buttonVariants } from '$lib/components/ui/button/index.js';
  import { Input } from '$lib/components/ui/input/index.js';
  import * as Popover from '$lib/components/ui/popover/index.js';
  import { RangeCalendar } from '$lib/components/ui/range-calendar/index.js';
  import { cn } from '$lib/utils.js';
  import {
    PRESETS,
    calendarDateToDate,
    dateToCalendarDate,
    formatDisplayDates,
    formatDisplayTimes,
    getTimeString,
    type PresetKey,
    type TimeRange,
  } from './types.js';

  let {
    value = $bindable(),
    syncUrl = true,
    class: className,
  }: {
    value?: TimeRange;
    syncUrl?: boolean;
    class?: string;
  } = $props();

  let isOpen = $state(false);
  let rangeError = $state('');

  const defaultPreset = PRESETS.find((p) => p.id === '24h')!;

  function initFromUrlOrState(): TimeRange {
    if (syncUrl) {
      const urlRange = page.url.searchParams.get('range') as PresetKey | null;
      if (urlRange) {
        const found = PRESETS.find((p) => p.id === urlRange);
        if (found) {
          return { ...found.getRange(), preset: found.id };
        }
      }

      const urlFrom = page.url.searchParams.get('from');
      const urlTo = page.url.searchParams.get('to');
      if (urlFrom && urlTo) {
        const f = new Date(urlFrom);
        const t = new Date(urlTo);
        if (f.getTime() < t.getTime()) {
          return { from: f, to: t };
        }
      }
    }

    if (value) return value;
    return { ...defaultPreset.getRange(), preset: defaultPreset.id };
  }

  const initialRange = initFromUrlOrState();
  let internalValue = $state<TimeRange>(initialRange);

  $effect(() => {
    if (!value) {
      value = internalValue;
    }
  });

  let calendarRange = $state<DateRange>({
    start: dateToCalendarDate(initialRange.from),
    end: dateToCalendarDate(initialRange.to),
  });
  let fromTimeString = $state(getTimeString(initialRange.from));
  let toTimeString = $state(getTimeString(initialRange.to));

  let selectedPresetRange = $state<{
    id: PresetKey;
    startDateStr: string;
    endDateStr: string;
    fromTime: string;
    toTime: string;
  } | null>(
    initialRange.preset
      ? {
          id: initialRange.preset,
          startDateStr: dateToCalendarDate(initialRange.from).toString(),
          endDateStr: dateToCalendarDate(initialRange.to).toString(),
          fromTime: getTimeString(initialRange.from),
          toTime: getTimeString(initialRange.to),
        }
      : null,
  );

  const draftPreset = $derived.by(() => {
    if (!selectedPresetRange) return undefined;
    const currentStart = calendarRange.start?.toString();
    const currentEnd = calendarRange.end
      ? calendarRange.end.toString()
      : calendarRange.start?.toString();

    if (
      currentStart !== selectedPresetRange.startDateStr ||
      currentEnd !== selectedPresetRange.endDateStr ||
      fromTimeString !== selectedPresetRange.fromTime ||
      toTimeString !== selectedPresetRange.toTime
    ) {
      return undefined;
    }
    return selectedPresetRange.id;
  });

  $effect(() => {
    if (isOpen) {
      rangeError = '';
      const startCd = dateToCalendarDate(internalValue.from);
      const endCd = dateToCalendarDate(internalValue.to);
      const fTime = getTimeString(internalValue.from);
      const tTime = getTimeString(internalValue.to);

      calendarRange = {
        start: startCd,
        end: endCd,
      };
      fromTimeString = fTime;
      toTimeString = tTime;

      if (internalValue.preset) {
        selectedPresetRange = {
          id: internalValue.preset,
          startDateStr: startCd.toString(),
          endDateStr: endCd.toString(),
          fromTime: fTime,
          toTime: tTime,
        };
      } else {
        selectedPresetRange = null;
      }
    }
  });

  function updateUrl(range: TimeRange) {
    if (!syncUrl) return;
    const url = new URL(page.url);
    if (range.preset) {
      url.searchParams.set('range', range.preset);
      url.searchParams.delete('from');
      url.searchParams.delete('to');
    } else {
      url.searchParams.delete('range');
      url.searchParams.set('from', range.from.toISOString());
      url.searchParams.set('to', range.to.toISOString());
    }

    if (url.search !== page.url.search) {
      goto(url.toString(), {
        replaceState: true,
        noScroll: true,
        keepFocus: true,
      });
    }
  }

  function selectPreset(presetId: PresetKey) {
    const preset = PRESETS.find((p) => p.id === presetId);
    if (!preset) return;
    const range = preset.getRange();

    const startCd = dateToCalendarDate(range.from);
    const endCd = dateToCalendarDate(range.to);
    const fTime = getTimeString(range.from);
    const tTime = getTimeString(range.to);

    calendarRange = {
      start: startCd,
      end: endCd,
    };
    fromTimeString = fTime;
    toTimeString = tTime;

    selectedPresetRange = {
      id: preset.id,
      startDateStr: startCd.toString(),
      endDateStr: endCd.toString(),
      fromTime: fTime,
      toTime: tTime,
    };
  }

  function parseTime(str: string, defaultH: number, defaultM: number): [number, number] {
    const parts = str.split(':').map((p) => parseInt(p, 10));
    const h = !isNaN(parts[0]) && parts[0] >= 0 && parts[0] <= 23 ? parts[0] : defaultH;
    const m = !isNaN(parts[1]) && parts[1] >= 0 && parts[1] <= 59 ? parts[1] : defaultM;
    return [h, m];
  }

  function handleTimeInput(e: Event, setter: (val: string) => void) {
    selectedPresetRange = null;
    const target = e.currentTarget as HTMLInputElement;
    let val = target.value.replace(/[^\d:]/g, '');
    if (val.length === 2 && !val.includes(':')) {
      val = val + ':';
    }
    if (val.length > 5) {
      val = val.slice(0, 5);
    }
    target.value = val;
    setter(val);
  }

  function applyCustomRange() {
    if (!calendarRange.start) return;

    const startDate = calendarDateToDate(calendarRange.start);
    const endDate = calendarRange.end ? calendarDateToDate(calendarRange.end) : new Date(startDate);

    const [fromH, fromM] = parseTime(fromTimeString, 0, 0);
    const [toH, toM] = parseTime(toTimeString, 23, 59);
    const preset = PRESETS.find((item) => item.id === draftPreset);
    if (preset) {
      const newRange = { ...preset.getRange(), preset: preset.id };
      internalValue = newRange;
      value = newRange;
      updateUrl(newRange);
      isOpen = false;
      return;
    }

    startDate.setHours(fromH, fromM, 0, 0);
    endDate.setHours(toH, toM, 59, 999);
    if (startDate >= endDate) {
      rangeError = 'Конец периода должен быть позже начала.';
      return;
    }

    const newRange: TimeRange = {
      from: startDate,
      to: endDate,
      preset: draftPreset,
    };

    internalValue = newRange;
    value = newRange;
    updateUrl(newRange);
    isOpen = false;
  }

  function setToNow() {
    selectedPresetRange = null;
    calendarRange = {
      ...calendarRange,
      end: today(getLocalTimeZone()),
    };
    toTimeString = getTimeString(new Date());
  }

  const displayDates = $derived(formatDisplayDates(internalValue.from, internalValue.to));
  const displayTimes = $derived(formatDisplayTimes(internalValue.from, internalValue.to));

  onMount(() => {
    if (syncUrl && !page.url.searchParams.get('range') && !page.url.searchParams.get('from')) {
      updateUrl(internalValue);
    }
  });
</script>

<Popover.Root bind:open={isOpen}>
  <Popover.Trigger
    aria-label={`Период: ${displayDates}, ${displayTimes}`}
    class={buttonVariants({
      variant: 'outline',
      class: cn(
        'h-9 px-2.5 py-1 gap-2 cursor-pointer text-left bg-background hover:bg-muted/50 border-border/80 rounded-lg transition-colors shrink-0',
        className,
      ),
    })}
  >
    <Calendar class="size-3.5 text-muted-foreground shrink-0 self-center" />

    <div class="flex flex-col justify-center min-w-0 leading-none gap-0.5">
      <span class="text-xs font-semibold tracking-tight text-foreground select-none">
        {displayDates}
      </span>
      <span class="text-[10px] font-mono text-muted-foreground/80 tracking-tight select-none">
        {displayTimes}
      </span>
    </div>

    <ChevronDown
      class={cn(
        'size-3 text-muted-foreground/70 shrink-0 ml-0.5 self-center transition-transform duration-200',
        isOpen && 'rotate-180',
      )}
    />
  </Popover.Trigger>

  <Popover.Content
    class="max-h-[min(42rem,var(--bits-popover-content-available-height,80dvh))] w-auto max-w-[calc(100vw-1rem)] gap-0 overflow-hidden rounded-lg p-0"
    align="end"
    collisionPadding={8}
  >
    <div class="flex min-h-0 flex-col divide-y overflow-auto sm:flex-row sm:divide-x sm:divide-y-0">
      <div class="flex w-[295px] max-w-full shrink-0 flex-col gap-2.5 p-3.5">
        <div class="flex items-center justify-between">
          <span class="text-xs font-semibold uppercase tracking-wider text-muted-foreground">
            Выбор даты
          </span>
          <Calendar class="size-3.5 text-muted-foreground" />
        </div>

        <div class="flex justify-center">
          <RangeCalendar
            bind:value={calendarRange}
            numberOfMonths={1}
            locale="ru-RU"
            maxValue={today(getLocalTimeZone())}
          />
        </div>
      </div>

      <div class="flex shrink-0 flex-col gap-2.5 bg-muted/20 p-3.5 sm:w-[245px]">
        <span
          class="text-[11px] font-semibold uppercase tracking-wider text-muted-foreground px-0.5"
        >
          Быстрые диапазоны
        </span>

        <div
          class="grid grid-cols-2 gap-0.5 sm:flex sm:max-h-[300px] sm:flex-col sm:overflow-y-auto sm:pr-0.5"
        >
          {#each PRESETS as preset (preset.id)}
            {@const isActive = draftPreset === preset.id}
            <button
              type="button"
              class={cn(
                'flex items-center justify-between px-2.5 py-1.5 text-xs rounded-md text-left transition-colors cursor-pointer',
                isActive
                  ? 'bg-primary/10 font-medium text-primary'
                  : 'text-foreground/80 hover:bg-muted hover:text-foreground',
              )}
              onclick={() => selectPreset(preset.id)}
            >
              <span>{preset.label}</span>
              {#if isActive}
                <span class="size-1.5 rounded-full bg-primary shrink-0"></span>
              {/if}
            </button>
          {/each}
        </div>
      </div>
    </div>

    <div
      class="flex shrink-0 flex-col gap-3 border-t border-border bg-muted/40 p-3 sm:flex-row sm:items-center sm:justify-between"
    >
      <div class="flex items-center gap-2 text-xs">
        <span class="text-muted-foreground font-medium">От:</span>
        <Input
          type="text"
          aria-label="Время начала"
          inputmode="numeric"
          placeholder="00:00"
          maxlength={5}
          bind:value={fromTimeString}
          oninput={(e) => handleTimeInput(e, (v) => (fromTimeString = v))}
          class="h-8 w-16 text-xs font-mono text-center px-1 bg-background"
        />

        <span class="text-muted-foreground font-medium ml-1">До:</span>
        <Input
          type="text"
          aria-label="Время окончания"
          inputmode="numeric"
          placeholder="23:59"
          maxlength={5}
          bind:value={toTimeString}
          oninput={(e) => handleTimeInput(e, (v) => (toTimeString = v))}
          class="h-8 w-16 text-xs font-mono text-center px-1 bg-background"
        />

        <Button
          variant="outline"
          size="sm"
          class="h-8 px-2 text-xs text-muted-foreground hover:text-foreground shrink-0 cursor-pointer bg-background"
          onclick={setToNow}
          title="Установить текущее время"
        >
          Сейчас
        </Button>
      </div>

      <Button size="sm" class="h-8 gap-1.5 cursor-pointer shrink-0" onclick={applyCustomRange}>
        Применить диапазон
      </Button>
    </div>
    {#if rangeError}
      <p class="px-3 pb-3 text-xs text-destructive" role="alert">{rangeError}</p>
    {/if}
  </Popover.Content>
</Popover.Root>
