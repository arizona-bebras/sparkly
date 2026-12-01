import { goto } from '$app/navigation';
import { page } from '$app/state';
import { timestampDate, timestampFromDate, type Timestamp } from '@bufbuild/protobuf/wkt';
import { getLocalTimeZone, parseDate } from '@internationalized/date';
import type { DateRange } from 'bits-ui';
import { client } from '$proto';

export const supplyPageSize = 10;
export const supplyId = /^[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}$/i;

export function supplyHref(
  parkId: string,
  section: 'builds' | 'releases',
  id?: string,
  search = '',
) {
  return `/control-panel/${parkId}/${section}${id ? `/${id}` : ''}${search}`;
}

export function changeSupplyFilters(values: Record<string, string>) {
  const url = new URL(page.url);
  url.searchParams.delete('page');
  for (const [key, value] of Object.entries(values)) {
    if (value) url.searchParams.set(key, value);
    else url.searchParams.delete(key);
  }
  if (url.search !== page.url.search) void goto(url, { keepFocus: true, noScroll: true });
}

export function supplyPageIndex(search: URLSearchParams, count: number) {
  const pageNumber = Number(search.get('page'));
  return Number.isSafeInteger(pageNumber)
    ? Math.min(Math.max(0, pageNumber - 1), Math.max(0, Math.ceil(count / supplyPageSize) - 1))
    : 0;
}

export function changeSupplyPage(index: number) {
  const url = new URL(page.url);
  if (index > 0) url.searchParams.set('page', String(index + 1));
  else url.searchParams.delete('page');
  void goto(url, { keepFocus: true, noScroll: true });
}

export function supplyDateRange(from: string, to: string): DateRange | undefined {
  if (!from) return undefined;
  try {
    const start = parseDate(from);
    const end = to ? parseDate(to) : undefined;
    if (!end || start.compare(end) <= 0) return { start, end };
  } catch {
    return undefined;
  }
}

export function updateSupplyRange(range?: DateRange) {
  return { from: range?.start?.toString() ?? '', to: range?.end?.toString() ?? '' };
}

function dateBounds(from: string, to: string) {
  const range = supplyDateRange(from, to);
  if (!range?.start) return {};
  const zone = getLocalTimeZone();
  const fromTime = timestampFromDate(range.start.toDate(zone));
  const nextDay = (range.end ?? range.start).add({ days: 1 }).toDate(zone);
  const toTime = timestampFromDate(new Date(nextDay.getTime() - 1));
  toTime.nanos += 999_000;
  return { fromTime, toTime };
}

export function newestFirst<T extends { id: string; createdAt?: Timestamp }>(a: T, b: T) {
  return (
    Number((b.createdAt?.seconds ?? 0n) - (a.createdAt?.seconds ?? 0n)) ||
    (b.createdAt?.nanos ?? 0) - (a.createdAt?.nanos ?? 0) ||
    b.id.localeCompare(a.id)
  );
}

const dateFormat = new Intl.DateTimeFormat('ru-RU', { dateStyle: 'medium', timeStyle: 'short' });

export function supplyTimestamp(value: Timestamp) {
  const date = timestampDate(value);
  return { datetime: date.toISOString(), label: dateFormat.format(date) };
}

export function buildsQueryOptions(
  parkId: string,
  releaseId = '',
  commit = '',
  from = '',
  to = '',
) {
  return {
    queryKey: ['builds', parkId, releaseId, commit, from, to],
    queryFn: async ({ signal }: { signal: AbortSignal }) => {
      const { builds } = await client.build.getBuilds(
        {
          parkId,
          releaseId: releaseId || undefined,
          commit: commit || undefined,
          ...dateBounds(from, to),
        },
        { signal },
      );
      return builds.sort(newestFirst);
    },
  };
}

export function releasesQueryOptions(parkId: string, name = '', version = '', from = '', to = '') {
  return {
    queryKey: ['releases', parkId, name, version, from, to],
    queryFn: async ({ signal }: { signal: AbortSignal }) => {
      const { releases } = await client.release.getReleases(
        { parkId, name: name || undefined, version: version || undefined, ...dateBounds(from, to) },
        { signal },
      );
      return releases.sort(newestFirst);
    },
  };
}

export function releaseQueryOptions(parkId: string, id: string) {
  return {
    queryKey: ['releases', parkId, 'detail', id],
    enabled: supplyId.test(id),
    retry: false as const,
    queryFn: async ({ signal }: { signal: AbortSignal }) => {
      const { release } = await client.release.getRelease({ id }, { signal });
      return release?.parkId === parkId ? release : null;
    },
  };
}

export function parksQueryOptions() {
  return {
    queryKey: ['parks'],
    queryFn: ({ signal }: { signal: AbortSignal }) => client.park.getAllParks({}, { signal }),
  };
}
