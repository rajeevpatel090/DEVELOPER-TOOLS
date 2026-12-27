import type {
  AuthResponse,
  ConnectionTestResult,
  DashboardData,
  DemoShopStatus,
  DomainVerifyResult,
  PaginatedProjects,
  PaginatedRuns,
  Project,
  ProjectPayload,
  RunComparison,
  RunDetail,
  RunSummary,
  ScenarioInfo,
  SharedReport,
} from '@/types/api'

export class ApiError extends Error {
  status: number
  code: string

  constructor(message: string, status: number, code = 'http_error') {
    super(message)
    this.status = status
    this.code = code
  }
}

let inMemoryCsrfToken = ''

export function setCsrfToken(token: string) {
  inMemoryCsrfToken = token
}

function readCookie(name: string): string {
  const match = document.cookie.match(new RegExp(`(?:^|; )${name}=([^;]*)`))
  return match ? decodeURIComponent(match[1]) : ''
}

function getCsrfToken(): string {
  return inMemoryCsrfToken || readCookie('pp_csrf')
}

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const method = (init.method ?? 'GET').toUpperCase()
  const headers: Record<string, string> = {
    'Content-Type': 'application/json',
    ...((init.headers as Record<string, string> | undefined) ?? {}),
  }

  if (method !== 'GET' && method !== 'HEAD') {
    const csrf = getCsrfToken()
    if (csrf) {
      headers['X-CSRF-Token'] = csrf
    }
  }

  const response = await fetch(path, {
    ...init,
    method,
    headers,
    credentials: 'include',
  })

  if (!response.ok) {
    let message = `Request failed (${response.status})`
    let code = 'http_error'
    try {
      const body = await response.json()
      if (body?.error?.message) {
        message = String(body.error.message)
        code = String(body.error.code ?? code)
      }
    } catch {
      // Keep status fallback message.
    }
    throw new ApiError(message, response.status, code)
  }

  if (response.status === 204) {
    return undefined as T
  }
  return (await response.json()) as T
}

export const api = {
  providers(): Promise<{ google_auth_enabled: boolean }> {
    return request('/api/auth/providers')
  },
  signup(payload: { name: string; email: string; password: string }): Promise<AuthResponse> {
    return request<AuthResponse>('/api/auth/signup', {
      method: 'POST',
      body: JSON.stringify(payload),
    })
  },
  login(payload: { email: string; password: string }): Promise<AuthResponse> {
    return request<AuthResponse>('/api/auth/login', {
      method: 'POST',
      body: JSON.stringify(payload),
    })
  },
  me(): Promise<AuthResponse> {
    return request<AuthResponse>('/api/auth/me')
  },
  logout(): Promise<{ ok: boolean }> {
    return request<{ ok: boolean }>('/api/auth/logout', { method: 'POST' })
  },
  listProjects(params: { page?: number; page_size?: number; q?: string } = {}): Promise<PaginatedProjects> {
    const query = new URLSearchParams()
    if (params.page) query.set('page', String(params.page))
    if (params.page_size) query.set('page_size', String(params.page_size))
    if (params.q?.trim()) query.set('q', params.q.trim())
    return request<PaginatedProjects>(`/api/projects?${query.toString()}`)
  },
  createProject(payload: ProjectPayload): Promise<Project> {
    return request<Project>('/api/projects', {
      method: 'POST',
      body: JSON.stringify(payload),
    })
  },
  updateProject(id: string, payload: Partial<ProjectPayload>): Promise<Project> {
    return request<Project>(`/api/projects/${id}`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    })
  },
  deleteProject(id: string): Promise<void> {
    return request<void>(`/api/projects/${id}`, { method: 'DELETE' })
  },
  testConnectionPreview(payload: {
    check_url: string
    check_token: string
  }): Promise<ConnectionTestResult> {
    return request<ConnectionTestResult>('/api/projects/test-connection-preview', {
      method: 'POST',
      body: JSON.stringify(payload),
    })
  },
  testConnection(id: string): Promise<ConnectionTestResult> {
    return request<ConnectionTestResult>(`/api/projects/${id}/test-connection`, {
      method: 'POST',
    })
  },
  verifyDomain(id: string): Promise<DomainVerifyResult> {
    return request<DomainVerifyResult>(`/api/projects/${id}/verify-domain`, {
      method: 'POST',
    })
  },
  rotateVerifyToken(id: string): Promise<Project> {
    return request<Project>(`/api/projects/${id}/rotate-verify-token`, {
      method: 'POST',
    })
  },
  demoShopStatus(): Promise<DemoShopStatus> {
    return request<DemoShopStatus>('/api/demo-shop')
  },
  setDemoShopMode(mode: 'buggy' | 'fixed'): Promise<{ mode: 'buggy' | 'fixed' }> {
    return request('/api/demo-shop/mode', {
      method: 'PATCH',
      body: JSON.stringify({ mode }),
    })
  },
  resetDemoShop(): Promise<{ reset: boolean }> {
    return request('/api/demo-shop/reset', { method: 'POST' })
  },
  scenarios(): Promise<ScenarioInfo[]> {
    return request<ScenarioInfo[]>('/api/runs/scenarios')
  },
  dashboard(): Promise<DashboardData> {
    return request<DashboardData>('/api/runs/dashboard')
  },
  listRuns(params: { page?: number; page_size?: number; project_id?: string } = {}): Promise<PaginatedRuns> {
    const query = new URLSearchParams()
    if (params.page) query.set('page', String(params.page))
    if (params.page_size) query.set('page_size', String(params.page_size))
    if (params.project_id) query.set('project_id', params.project_id)
    return request<PaginatedRuns>(`/api/runs?${query.toString()}`)
  },
  startRun(projectId: string, scenarioKeys?: string[]): Promise<RunSummary> {
    return request<RunSummary>('/api/runs', {
      method: 'POST',
      body: JSON.stringify({ project_id: projectId, scenario_keys: scenarioKeys }),
    })
  },
  getRun(runId: string): Promise<RunDetail> {
    return request<RunDetail>(`/api/runs/${runId}`)
  },
  compareRuns(base: string, target: string): Promise<RunComparison> {
    return request<RunComparison>(
      `/api/runs/compare?base=${encodeURIComponent(base)}&target=${encodeURIComponent(target)}`,
    )
  },
  setShareEnabled(
    runId: string,
    enabled: boolean,
  ): Promise<{ share_enabled: boolean; share_token: string | null; share_path: string | null }> {
    return request(`/api/runs/${runId}/share`, {
      method: 'POST',
      body: JSON.stringify({ enabled }),
    })
  },
  getSharedReport(token: string): Promise<SharedReport> {
    return request<SharedReport>(`/api/share/${encodeURIComponent(token)}`)
  },
  startBillingCheckout(): Promise<{ checkout_url: string }> {
    return request('/api/billing/checkout', { method: 'POST' })
  },
  openBillingPortal(): Promise<{ portal_url: string }> {
    return request('/api/billing/portal', { method: 'POST' })
  },
}
