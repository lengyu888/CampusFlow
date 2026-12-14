// Shared declarations only: importing these contracts never initializes a device service.
export interface PlatformClockReading { wall_ms?: number; monotonic_ms?: number; }
export interface PlatformClockSource { read(): Promise<PlatformClockReading>; }
export interface PlatformCommandArguments {
  operation_id?: string;
  text?: string;
}
export interface PlatformServiceResult extends PlatformClockReading {
  recognition?: boolean;
  synthesis?: boolean;
}
export interface PlatformServicePort {
  request(op: string, args?: PlatformCommandArguments): Promise<PlatformServiceResult>;
}
