export type ConnectionState = "connected" | "disconnected";

export interface SystemStatus {
  api: ConnectionState;
  database: ConnectionState;
  redis: ConnectionState;
}
