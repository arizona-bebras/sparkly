import { createClient } from '@connectrpc/connect';
import { createConnectTransport } from '@connectrpc/connect-web';
import {
  BuildService,
  DeviceSchema,
  DeviceService,
  IssueSchema,
  IssueService,
  ParkService,
  ReleaseSchema,
  ReleaseService,
  UserService,
  type Build,
  type Device,
  type DeviceGroup,
  type Issue,
  type Release,
  IssueSeverity,
} from './gen/backend/proto/service_pb';
import { AnalyticsService, LogLevel } from './gen/analytics/proto/service_pb';

const transport = createConnectTransport({ baseUrl: '/' });

export const client = {
  user: createClient(UserService, transport),
  park: createClient(ParkService, transport),
  device: createClient(DeviceService, transport),
  issue: createClient(IssueService, transport),
  build: createClient(BuildService, transport),
  release: createClient(ReleaseService, transport),
  analytics: createClient(AnalyticsService, transport),
};

export type { Build, Device, DeviceGroup, Issue, Release };
export type {
  AnalyzeDeviceResponse,
  Boot,
  Crash,
  Log,
  StackFrame,
} from './gen/analytics/proto/service_pb';
export { IssueSeverity, DeviceSchema, IssueSchema, ReleaseSchema, LogLevel };
