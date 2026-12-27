export interface User {
  id: string
  email: string
  name: string
  plan: string
  created_at: string
}

export interface AuthResponse {
  user: User
  csrf_token: string
  google_auth_enabled: boolean
}

export interface Project {
  id: string
  name: string
  webhook_url: string
  check_url: string
  check_token_preview: string
  webhook_secret_preview: string
  domain: string
  verification_token: string
  verification_path: string
  is_domain_verified: boolean
  verified_at: string | null
  is_demo: boolean
  created_at: string
  updated_at: string
}

export interface ProjectPayload {
  name: string
  webhook_url: string
  check_url: string
  check_token: string
  webhook_secret: string
}

export interface PaginatedProjects {
  items: Project[]
  total: number
  page: number
  page_size: number
  total_pages: number
}

export interface ConnectionTestResult {
  reachable: boolean
  contract_valid: boolean
  status_code: number | null
  latency_ms: number
  sample_response: { orders: number; status: string } | null
  message: string
}

export interface DomainVerifyResult {
  verified: boolean
  checked_url: string
  status_code: number | null
  message: string
  project: Project
}
