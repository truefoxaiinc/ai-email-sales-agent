import { backendUrl } from "@/lib/config";
import type { SystemStatus } from "@/types/system";

const disconnectedStatus: SystemStatus = {
  api: "disconnected",
  database: "disconnected",
  redis: "disconnected",
};

export async function getSystemStatus(): Promise<SystemStatus> {
  try {
    const response = await fetch(`${backendUrl}/api/v1/system/status`, {
      cache: "no-store",
      signal: AbortSignal.timeout(5000),
    });

    if (!response.ok) {
      return disconnectedStatus;
    }

    return (await response.json()) as SystemStatus;
  } catch {
    return disconnectedStatus;
  }
}
