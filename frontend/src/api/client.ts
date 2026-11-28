/**
 * Centralized HTTP client for the Vultur Shift backend.
 *
 * Design decisions worth understanding:
 * - Every request goes through one `request()` function so error handling,
 *   JSON parsing and the base path are defined once instead of per-call.
 * - Paths are relative ("/api/..."), not absolute URLs. In development,
 *   vite.config.ts proxies them to the backend origin; in production they
 *   are served from the same origin as the built frontend. This keeps the
 *   backend origin out of frontend source and avoids CORS configuration.
 * - The backend always returns a fixed-vocabulary {"detail": "<code>"} body
 *   on error (see backend/app/main.py exception handlers), never raw
 *   exception text or input echoes. ApiError preserves that code so callers
 *   can show a specific message without parsing free-text strings.
 */

export class ApiError extends Error {
  readonly status: number
  readonly code: string

  constructor(status: number, code: string) {
    super(`Request failed with status ${status}: ${code}`)
    this.name = 'ApiError'
    this.status = status
    this.code = code
  }
}

/** Thrown when fetch itself fails (offline, backend not running, DNS, etc.). */
export class NetworkError extends Error {
  constructor(cause: unknown) {
    super('Network request failed')
    this.name = 'NetworkError'
    this.cause = cause
  }
}

async function parseErrorDetail(response: Response): Promise<string> {
  try {
    const body: unknown = await response.json()
    if (
      typeof body === 'object' &&
      body !== null &&
      'detail' in body &&
      typeof (body as { detail: unknown }).detail === 'string'
    ) {
      return (body as { detail: string }).detail
    }
  } catch {
    // Response was not JSON; fall through to the generic code below.
  }
  return 'unknown_error'
}

interface RequestOptions {
  method?: 'GET' | 'POST'
  query?: Record<string, string | number | undefined>
  body?: unknown
}

function buildUrl(path: string, query?: RequestOptions['query']): string {
  if (!query) return path
  const params = new URLSearchParams()
  for (const [key, value] of Object.entries(query)) {
    if (value !== undefined) params.set(key, String(value))
  }
  const search = params.toString()
  return search ? `${path}?${search}` : path
}

export async function request<T>(
  path: string,
  { method = 'GET', query, body }: RequestOptions = {},
): Promise<T> {
  let response: Response
  try {
    response = await fetch(buildUrl(path, query), {
      method,
      headers: body !== undefined ? { 'Content-Type': 'application/json' } : undefined,
      body: body !== undefined ? JSON.stringify(body) : undefined,
    })
  } catch (cause) {
    // The backend process is unreachable (not running, wrong port, offline).
    throw new NetworkError(cause)
  }

  if (!response.ok) {
    const code = await parseErrorDetail(response)
    throw new ApiError(response.status, code)
  }

  // GET /health and similar routes always return a JSON body on success.
  return (await response.json()) as T
}
