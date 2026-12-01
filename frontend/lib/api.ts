export function apiUrl(path: string) {
  return "/api/v1" + path;
}

export class ApiError extends Error {
  constructor(readonly status: number, message: string) {
    super(message);
  }
}

export async function fetchApi(path: string, options: RequestInit = {}): Promise<Response> {
  const response = await fetch(apiUrl(path), {
    ...options,
    cache: "no-store",
    credentials: "same-origin",
  });
  if (!response.ok) {
    const failure = await response.json().catch(() => null);
    const detail = typeof failure?.detail === "string" ? failure.detail : "Request failed. Try again.";
    throw new ApiError(response.status, detail);
  }
  return response;
}

export async function requestApi<T>(path: string, options: RequestInit = {}): Promise<T> {
  const response = await fetchApi(path, options);
  if (response.status === 204) return undefined as T;
  return (await response.json()) as T;
}
