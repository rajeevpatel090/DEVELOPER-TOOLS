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

export interface DemoOrder {
  id: string
  payment_intent_id: string
  status: string
  amount_cents: number
  created_at: string
}

export interface DemoShopStatus {
  project_id: string
  mode: 'buggy' | 'fixed'
  webhook_url: string
  check_url: string
  order_count: number
  orders: DemoOrder[]
}

export interface ScenarioInfo {
  key: string
  title: string
  pass_rule: string
  description: string
}

export interface RunDelivery {
  id: string
  scenario_key: string
  attempt_index: number
  label: string
  event_id: string | null
  event_type: string
  request_url: string
  request_headers: Record<string, string>
  request_body: string
  response_status: number | null
  response_body: string
  latency_ms: number | null
  error: string | null
  created_at: string
}

export interface RunFinding {
  id: string
  scenario_key: string
  title: string
  pass_rule: string
  passed: boolean
  reason: string
  evidence: Record<string, unknown>
  orders_observed: number | null
  status_observed: string | null
  duration_ms: number
  suggested_fix_code: string
  created_at?: string
}

export interface RunSummary {
  id: string
  project_id: string
  project_name: string
  project_is_demo: boolean
  mode_snapshot: string | null
  status: string
  selected_scenarios: string[]
  passed_count: number
  total_count: number
  score: number | null
  share_enabled: boolean
  share_token: string | null
  error_message?: string | null
  started_at: string
  finished_at: string | null
  created_at?: string
}

export interface RunDetail extends RunSummary {
  findings: RunFinding[]
  deliveries: RunDelivery[]
}

export interface PaginatedRuns {
  items: RunSummary[]
  total: number
  page: number
  page_size: number
  total_pages: number
}

export interface DashboardData {
  projects_count: number
  verified_count: number
  total_runs: number
  demo_project_id: string
  plan: string
  recent_runs: RunSummary[]
  score_trend: Array<{
    run_id: string
    score: number
    mode_snapshot: string | null
    created_at: string
  }>
}

export interface RunComparison {
  base: RunSummary
  target: RunSummary
  score_delta: number | null
  scenarios: Array<{
    scenario_key: string
    title: string
    pass_rule: string
    base_passed: boolean | null
    target_passed: boolean | null
    base_orders: number | null
    target_orders: number | null
    base_status: string | null
    target_status: string | null
    base_reason: string | null
    target_reason: string | null
  }>
}

export interface SharedReport {
  project_name: string
  project_is_demo: boolean
  mode_snapshot: string | null
  status: string
  score: number | null
  passed_count: number
  total_count: number
  started_at: string
  finished_at: string | null
  findings: Array<{
    scenario_key: string
    title: string
    pass_rule: string
    passed: boolean
    reason: string
    evidence: Record<string, unknown>
    suggested_fix_code: string
    orders_observed: number | null
    status_observed: string | null
    duration_ms: number
  }>
  deliveries: Array<{
    scenario_key: string
    attempt_index: number
    label: string
    event_type: string
    request_headers: Record<string, string>
    response_status: number | null
    latency_ms: number | null
    error: string | null
  }>
}
