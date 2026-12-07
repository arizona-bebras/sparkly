import { timestampDate, type Timestamp } from '@bufbuild/protobuf/wkt';
import { LogLevel, type Log } from '$proto';

export const devicePageSize = 10;
export const uuidPattern = /^[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}$/i;

export function deviceListHref(parkId: string, searchParams?: URLSearchParams) {
  const params = new URLSearchParams();
  if (searchParams) {
    for (const [key, value] of searchParams) {
      if (key === 'q' || key === 'group' || key === 'group_id' || key === 'page') {
        params.append(key, value);
      }
    }
  }
  const search = params.toString();
  return `/control-panel/${parkId}/devices${search ? `?${search}` : ''}`;
}

const dateFormat = new Intl.DateTimeFormat('ru-RU', {
  day: 'numeric',
  month: 'short',
  year: 'numeric',
  hour: '2-digit',
  minute: '2-digit',
});

const logTimeFormat = new Intl.DateTimeFormat('ru-RU', {
  day: '2-digit',
  month: '2-digit',
  hour: '2-digit',
  minute: '2-digit',
  second: '2-digit',
  fractionalSecondDigits: 3,
});

export function receivedTime(value?: Timestamp, precise = false) {
  if (!value) return undefined;
  const date = timestampDate(value);
  return { iso: date.toISOString(), label: (precise ? logTimeFormat : dateFormat).format(date) };
}

export const logLevels = [
  { value: LogLevel.FATAL, label: 'FATAL', tone: 'text-destructive' },
  { value: LogLevel.ERROR, label: 'ERROR', tone: 'text-destructive' },
  { value: LogLevel.WARN, label: 'WARN', tone: 'text-warning' },
  { value: LogLevel.INFO, label: 'INFO', tone: 'text-foreground' },
  { value: LogLevel.DEBUG, label: 'DEBUG', tone: 'text-muted-foreground' },
  { value: LogLevel.TRACE, label: 'TRACE', tone: 'text-muted-foreground' },
  { value: LogLevel.UNSPECIFIED, label: 'Без уровня', tone: 'text-muted-foreground' },
];

export function logLevel(value: LogLevel) {
  return logLevels.find((item) => item.value === value) ?? logLevels[logLevels.length - 1];
}

export interface LogWindow {
  from: number;
  to: number;
}

export function logItemId(log: Log, index: number): string {
  const sec = log.timestamp?.seconds ?? 0n;
  const nanos = log.timestamp?.nanos ?? 0;
  return `log-${index}-${sec}-${nanos}`;
}

export function inLogWindow(timestamp: Timestamp | undefined, window: LogWindow) {
  if (!timestamp) return false;
  const ms = timestampDate(timestamp).getTime();
  return ms >= window.from && ms < window.to;
}
