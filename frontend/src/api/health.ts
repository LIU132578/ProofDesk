export interface HealthResponse {
  status: "ok";
  service: string;
  version: string;
  timestamp: string;
}

export const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL?.replace(/\/+$/, "") || "http://localhost:8000";

export async function fetchApiHealth(signal?: AbortSignal): Promise<HealthResponse> {
  const response = await fetch(`${API_BASE_URL}/api/v1/health`, {
    method: "GET",
    headers: { Accept: "application/json" },
    signal,
  });

  if (!response.ok) {
    throw new Error(`HTTP ${response.status}: 无法获取后端健康状态`);
  }

  return (await response.json()) as HealthResponse;
}
