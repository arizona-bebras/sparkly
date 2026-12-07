import { timestampDate, timestampFromDate, type Timestamp } from '@bufbuild/protobuf/wkt';
import type { DateRange } from 'bits-ui';
import { getLocalTimeZone, parseDate } from '@internationalized/date';
import { client, IssueSeverity, type Issue } from '$proto';

export const issueStatuses = [
  { value: 'open', label: 'Открытые' },
  { value: 'all', label: 'Все' },
  { value: 'resolved', label: 'Решённые' },
] as const;

export const issueSorts = [
  { value: 'recent', label: 'Последнее появление' },
  { value: 'first', label: 'Первое появление' },
  { value: 'severity', label: 'Важность' },
] as const;

export const issueSeverities = [
  { value: IssueSeverity.CRITICAL, label: 'Критическая', color: 'text-destructive' },
  { value: IssueSeverity.HIGH, label: 'Высокая', color: 'text-destructive' },
  { value: IssueSeverity.MEDIUM, label: 'Средняя', color: 'text-warning' },
  { value: IssueSeverity.LOW, label: 'Низкая', color: 'text-muted-foreground' },
  { value: IssueSeverity.INFO, label: 'Инфо', color: 'text-signal' },
];

export interface IssueView {
  status: (typeof issueStatuses)[number]['value'];
  sort: (typeof issueSorts)[number]['value'];
  search: string;
  severities: IssueSeverity[];
  range?: DateRange;
  pageIndex: number;
}

export function readIssueView(params: URLSearchParams): IssueView {
  const start = readDate(params.get('from'));
  const end = readDate(params.get('to'));
  const severities = params.get('severity')?.split(',') ?? [];
  const pageNumber = Number(params.get('page'));

  return {
    status: issueStatuses.find(({ value }) => value === params.get('status'))?.value ?? 'open',
    sort: issueSorts.find(({ value }) => value === params.get('sort'))?.value ?? 'recent',
    search: params.get('q')?.trim() ?? '',
    severities: issueSeverities
      .filter(({ value }) => severities.includes(String(value)))
      .map(({ value }) => value),
    range: start ? { start, end: end && end.compare(start) >= 0 ? end : start } : undefined,
    pageIndex: Number.isSafeInteger(pageNumber) && pageNumber > 1 ? pageNumber - 1 : 0,
  };
}

export function issueTimeBounds(range?: DateRange) {
  if (!range?.start) return {};
  const zone = getLocalTimeZone();
  const from = range.start.toDate(zone);
  const to = (range.end ?? range.start).toDate(zone);
  to.setHours(23, 59, 59, 999);
  const toTime = timestampFromDate(to);
  toTime.nanos += 999_000;
  return { fromTime: timestampFromDate(from), toTime };
}

export function issuesQueryOptions(
  parkId: string,
  { status = 'open', search, range }: Partial<Pick<IssueView, 'status' | 'search' | 'range'>> = {},
  severity?: IssueSeverity,
) {
  const request = {
    parkId,
    title: search || undefined,
    isResolved: status === 'all' ? undefined : status === 'resolved',
    severity,
    ...issueTimeBounds(range),
  };
  return {
    queryKey: [
      'issues',
      parkId,
      status,
      severity,
      range?.start?.toString(),
      range?.end?.toString(),
      request.title,
    ],
    queryFn: ({ signal }: { signal: AbortSignal }) => client.issue.getIssues(request, { signal }),
    staleTime: 60_000,
  };
}

function readDate(value: string | null) {
  if (!value || !/^\d{4}-\d{2}-\d{2}$/.test(value)) return undefined;
  try {
    const date = parseDate(value);
    return date.toString() === value ? date : undefined;
  } catch {
    return undefined;
  }
}

const goZeroTimeSeconds = -62135596800n;

function hasTime(value?: Timestamp): value is Timestamp {
  return value !== undefined && (value.seconds !== goZeroTimeSeconds || value.nanos !== 0);
}

function compareTime(a: Timestamp | undefined, b: Timestamp | undefined, direction: 1 | -1) {
  if (!hasTime(a)) return hasTime(b) ? 1 : 0;
  if (!hasTime(b)) return -1;
  if (a.seconds === b.seconds) return (a.nanos - b.nanos) * direction;
  return (a.seconds < b.seconds ? -1 : 1) * direction;
}

export function sortIssues(issues: Issue[], sort: IssueView['sort']) {
  return issues.toSorted((a, b) => {
    if (sort === 'severity') {
      const difference = b.severity - a.severity;
      if (difference) return difference;
    }
    const time =
      sort === 'first' ? compareTime(a.firstAt, b.firstAt, 1) : compareTime(a.lastAt, b.lastAt, -1);
    return time || a.id.localeCompare(b.id);
  });
}

const timestampFormat = new Intl.DateTimeFormat('ru-RU', {
  day: '2-digit',
  month: 'short',
  year: 'numeric',
  hour: '2-digit',
  minute: '2-digit',
  timeZone: getLocalTimeZone(),
});

export function describeIssueTime(value?: Timestamp) {
  if (!hasTime(value)) return undefined;
  const date = timestampDate(value);
  return { label: timestampFormat.format(date), iso: date.toISOString() };
}
