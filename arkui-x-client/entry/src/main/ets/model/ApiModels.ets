import { MemoryTurnReceipt } from './MemoryModels';

export interface DataEvidence {
  source_id: string;
  label: string;
  kind: string;
  status: string;
  updated_at: string | null;
  expires_at: string | null;
  url: string | null;
  note: string;
}

export interface WeatherForecast {
  date: string;
  location_label: string;
  available: boolean;
  condition: string | null;
  temperature_min_c: number | null;
  temperature_max_c: number | null;
  precipitation_probability: number | null;
  evidence: DataEvidence[];
}

export interface UserProfile {
  user_id: string;
  email: string;
  display_name: string;
  school: string | null;
  campus: string | null;
  semester: string | null;
  onboarding_complete: boolean;
  role: string;
  api_key_configured: boolean;
  api_key_hint: string | null;
}

export interface BaiduMapCredentialStatus {
  configured: boolean;
  source: string;
  hint: string | null;
}

export interface BaiduMapCredentialSettings {
  browser: BaiduMapCredentialStatus;
  server: BaiduMapCredentialStatus;
}

export interface BaiduMapCredentialUpdate {
  browser_ak?: string | null;
  server_ak?: string | null;
}

export interface BaiduMapConfig {
  configured: boolean;
  browser_ak: string;
  route_configured: boolean;
  campus_query: string;
  city: string;
}

export interface AuthResponse {
  user: UserProfile;
  access_token: string;
  token_type: string;
}

export interface TimetableEntry {
  date: string;
  title: string;
  start_time: string;
  end_time: string;
  location: string;
  teacher: string;
}

export interface TimetableSnapshot {
  entries: TimetableEntry[];
  revision: string;
  evidence?: DataEvidence[];
}

export interface TimetableSaveReceipt {
  operation_id: string;
  status: string;
  previous_revision: string;
  revision: string;
  entry_count: number;
  applied_at: string;
}

export interface ScheduleImportIssue {
  field: string;
  code: string;
  severity: string;
  message: string;
}

export interface ScheduleImportSourceTime {
  start_value: string | null;
  end_value: string | null;
  start_tzid: string | null;
  end_tzid: string | null;
  start_value_type: string | null;
  end_value_type: string | null;
}

export interface ScheduleImportRow {
  source_index: number;
  status: string;
  input: TimetableEntry;
  entry: TimetableEntry | null;
  source_time: ScheduleImportSourceTime;
  issues: ScheduleImportIssue[];
}

export interface ScheduleSubscriptionPreview {
  provider: string;
  calendar_name: string;
  event_count: number;
  entries: TimetableEntry[];
  warnings: string[];
  // Optional for wire compatibility; the editable import review requires diagnostics v1.
  diagnostics_version?: number;
  source_event_count?: number;
  timezone_policy?: string;
  rows?: ScheduleImportRow[];
}

export interface CampusMapSummary {
  campus_name: string;
  places: CampusPlaceImport[];
  warnings: string[];
}

export interface CampusPlaceImport {
  name: string;
  category: string;
  zone: string;
  aliases: string[];
}

export interface UserContextResponse {
  timetable: TimetableEntry[];
  campus_map: CampusMapSummary;
}

export interface CourseOverlap {
  course_key: string;
  course: TimetableEntry;
  overlap_start_at: string;
  overlap_end_at: string;
}

export interface CourseOverlapState {
  state: string;
  checked_at: string;
  timetable_version: number;
  task_version: number;
  acknowledgement_id: string | null;
  overlaps: CourseOverlap[];
  reason: string;
}

export interface CourseReview {
  candidate_id: string;
  task_id: string | null;
  allow_during_course: boolean;
  state: string;
  review_digest: string;
  requires_acknowledgement: boolean;
  revoke_only: boolean;
  school: string;
  campus: string;
  timezone: string;
  timetable_version: number;
  planning_version: number;
  task_version: number | null;
  candidate_digest: string;
  overlaps: CourseOverlap[];
}

export interface CourseAcknowledgement { candidate_id: string; review_digest: string; }
export interface CoursePermissionChoice { candidate_id: string; allow_during_course: boolean; }
export interface ActionStateVersion { timetable: number; planning: number; }
export interface CandidateTaskReceipt { candidate_id: string; task_id: string; }
export interface CourseAcknowledgementReceipt { candidate_id: string; acknowledgement_id: string; }

// A milestone candidate is the same task draft as a standalone candidate.
// Sharing its declared type keeps callbacks and validators nominally compatible in ArkTS.
export type PendingTaskPreview = PlanningTaskDraft;

export interface PendingMilestonePreview {
  title: string;
  due_at: string | null;
  tasks: PendingTaskPreview[];
}

export interface PlanningTaskDraft {
  candidate_id?: string;
  allow_during_course?: boolean;
  title: string;
  start_at: string | null;
  end_at: string | null;
  reminder_minutes: number | null;
  location: string | null;
}

export interface PlanningPlanDraft {
  title: string;
  summary: string;
  target_date: string | null;
}

export interface PlanningActionRequest {
  operation: string;
  task_id?: string;
  plan_id?: string;
  task?: PlanningTaskDraft;
  plan?: PlanningPlanDraft;
  reason?: string;
}

export interface ActionReceipt {
  candidate_tasks?: CandidateTaskReceipt[];
  course_acknowledgement_ids?: string[];
  course_acknowledgements?: CourseAcknowledgementReceipt[];
  receipt_id: string;
  proposal_id: string;
  action: string;
  kind: string;
  applied_at: string;
  task_ids: string[];
  plan_ids: string[];
  milestone_ids: string[];
  retained_task_ids: string[];
}

export interface PendingActionPayload {
  source?: string;
  task?: PlanningTaskDraft;
  plan?: PlanningPlanDraft;
  summary?: string;
  target_date?: string | null;
  location?: string | null;
  milestones?: PendingMilestonePreview[];
}

export interface PendingAction {
  course_policy_version?: number;
  state_version?: ActionStateVersion;
  course_reviews?: CourseReview[];
  replacement_proposal_id?: string | null;
  warnings?: string[];
  contract_version?: number;
  created_at?: string;
  expires_at?: string;
  target_task_id?: string | null;
  target_plan_id?: string | null;
  before_task?: PlanningTask | null;
  before_plan?: PlanSummary | null;
  receipt?: ActionReceipt | null;
  proposal_id: string;
  action: string;
  kind: string;
  title: string;
  start_at: string | null;
  end_at: string | null;
  reminder_minutes: number | null;
  reason: string | null;
  payload: PendingActionPayload;
  conflicts: string[];
  status: string;
}

export interface ToolDisplaySummary {
  label: string;
  state: string;
  summary: string;
  evidence?: DataEvidence[];
}

// Conversation history only keeps the server's display projection.
export interface ToolTrace {
  tool_call_id: string;
  tool_name: string;
  display?: ToolDisplaySummary | null;
  status?: string | null;
}

// Narrow this field only for plan_campus_route, then validate and project it for the map.
export interface RouteToolTrace extends ToolTrace {
  result?: CampusRoute | null;
}

export interface AgentRouteIntent {
  scope: string;
  runId: string;
  requestId: number;
  route: CampusRoute;
}

export interface ChatResponse {
  session_id: string;
  message: string;
  pending_actions: PendingAction[];
  tool_traces?: ToolTrace[];
}

export type RunStatus = 'queued' | 'running' | 'succeeded' | 'failed' | 'cancelled' | 'timed_out' | 'budget_exceeded' | 'interrupted';

export interface RunStartRequest {
  session_mode?: string | null;
  expected_context_revision?: string | null;
  run_id: string;
  session_id: string;
  model: string;
  message: string;
}

export interface RunToolProgress {
  call_id: string;
  tool_name: string;
  label: string;
  state: string;
  summary: string;
}

export interface RunPhaseDiagnostic {
  phase: string;
  elapsed_ms?: number;
  context_chars?: number;
  system_chars?: number;
  schema_chars?: number;
  data_chars?: number;
  reasoning_chars?: number;
  answer_chars?: number;
  argument_chars?: number;
  requested_calls?: number;
  checkpoint?: string;
  limit_chars?: number;
  history_chars?: number;
  tool_result_chars?: number;
  before_context_chars?: number;
  after_context_chars?: number;
}

export interface RunSnapshot {
  memory_receipt?: MemoryTurnReceipt | null;
  phase?: string | null;
  diagnostics?: RunPhaseDiagnostic[];
  // Server-owned proposals prepared before an incomplete response; never an execution receipt.
  prepared_actions?: PendingAction[];
  session_mode?: string | null;
  input_context_revision?: string | null;
  run_id: string;
  session_id: string;
  model: string;
  message: string;
  status: RunStatus;
  created_at: string;
  updated_at: string;
  seq: number;
  partial_answer: string;
  tool_progress: RunToolProgress[];
  model_calls: number;
  tool_calls: number;
  result: ChatResponse | null;
  error_code: string | null;
  error_message: string | null;
}

export interface RunEventData {
  text?: string;
  call_id?: string;
  tool_name?: string;
  label?: string;
  state?: string;
  summary?: string;
  count?: number;
  status?: string;
}

export interface RunEvent {
  seq: number;
  kind: string;
  at: string;
  data: RunEventData;
}

export interface RunEventsPage {
  run_id: string;
  events: RunEvent[];
  snapshot: RunSnapshot;
}

export interface ConfirmActionResponse {
  receipt?: ActionReceipt | null;
  applied: boolean;
  message: string;
  action: PendingAction;
}

export interface ChatMessage {
  role: string;
  content: string;
}

export interface HistoryMessage {
  role: string;
  content: string;
  created_at: string;
  tools?: ToolDisplaySummary[] | null;
}

export interface SessionTitleChange {
  sessionId: string;
  title: string;
}

export interface SessionSummary {
  session_id: string;
  title: string;
  model_name: string;
  last_message: string;
  message_count: number;
  created_at: string;
  updated_at: string;
  status?: string;
}

export interface SessionContext {
  user_id: string;
  session_id: string;
  summary: SessionSummary;
  messages: HistoryMessage[];
  context_revision: string;
  active_run: RunSnapshot | null;
}

// Baidu BD-09 latitude / longitude. Never reuse legacy image x/y values.
export interface CampusGeoPoint {
  lat: number;
  lng: number;
}

export interface CampusPlaceSelection {
  place_id: string;
  name: string;
  address: string;
  baidu_uid: string;
  location: CampusGeoPoint;
  confirmed_at: string;
}

export interface CampusPlaceCandidate {
  name: string;
  address: string;
  baidu_uid: string;
  location: CampusGeoPoint;
  selection_token: string;
}

export interface CampusPlaceCandidates {
  place_id: string;
  query: string;
  page: number;
  page_size: number;
  total: number;
  has_more: boolean;
  truncated: boolean;
  candidates: CampusPlaceCandidate[];
  expires_at: string;
}

export interface CampusDataPlace {
  place_id: string;
  name: string;
  category: string;
  zone: string;
  aliases: string[];
  open_now: boolean | null;
  open_hours: string;
  location?: CampusGeoPoint | null;
  baidu_uid?: string | null;
  selection?: CampusPlaceSelection | null;
  evidence?: DataEvidence[];
}

export interface CampusDataPackage {
  package_id: string;
  school: string;
  campus: string;
  version: string;
  evidence?: DataEvidence[];
}

export interface CampusDataSnapshot {
  package: CampusDataPackage;
  places: CampusDataPlace[];
}

export interface CampusRoutePoint {
  x: number;
  y: number;
  label: string;
  place_id: string | null;
}

export interface CampusRouteStep {
  index: number;
  instruction: string;
  minutes: number;
}

export interface CampusRoute {
  // Optional fields keep older saved route records readable as reference data.
  provider?: 'baidu' | 'reference';
  coordinate_system?: 'bd09ll' | 'image';
  polyline?: CampusGeoPoint[];
  distance_meters?: number | null;
  duration_seconds?: number | null;
  queried_at?: string | null;
  package_id: string;
  package_version: string;
  origin: CampusDataPlace;
  destination: CampusDataPlace;
  total_minutes: number;
  estimated_distance_meters: number;
  path: CampusRoutePoint[];
  steps: CampusRouteStep[];
  note: string;
  is_estimate?: boolean;
  evidence?: DataEvidence[];
}

export interface PlanningTask extends PlanningTaskDraft {
  task_version?: number;
  completion_operation_id?: string | null;
  course_overlap?: CourseOverlapState;
  task_id: string;
  plan_id: string | null;
  milestone_id: string | null;
  status: string;
  source: string;
  created_at: string;
  completed_at: string | null;
}

export interface TaskCompleteRequest {
  operation_id: string;
  kind: 'complete';
  expected_revision: number;
}

export interface TaskRestoreRequest {
  operation_id: string;
  kind: 'restore';
  expected_revision: number;
  source_operation_id: string;
}

export type TaskStatusRequest = TaskCompleteRequest | TaskRestoreRequest;
export type TaskStatusStartRequest = TaskStatusRequest;

export interface TaskStatusPreview {
  task: PlanningTask;
  from_status: 'completed';
  to_status: 'pending';
  candidate_id: string;
  course_review: CourseReview;
  state_version: ActionStateVersion;
  conflicts: string[];
  warnings: string[];
}

export interface TaskStatusReceipt {
  operation_id: string;
  task_id: string;
  kind: 'complete' | 'restore';
  source_operation_id: string | null;
  before_revision: number;
  after_revision: number;
  before_status: 'pending' | 'completed';
  after_status: 'pending' | 'completed';
  before_completed_at: string | null;
  after_completed_at: string | null;
  applied_at: string;
  candidate_id: string | null;
  course_acknowledgement_ids: string[];
  course_acknowledgements: CourseAcknowledgementReceipt[];
}

export interface TaskStatusOperation {
  contract_version: number;
  user_id: string;
  operation_id: string;
  task_id: string;
  kind: 'complete' | 'restore';
  state: 'pending' | 'applied' | 'cancelled';
  expected_revision: number;
  source_operation_id: string | null;
  created_at: string;
  expires_at: string | null;
  preview: TaskStatusPreview | null;
  receipt: TaskStatusReceipt | null;
}

export interface PlanMilestone {
  milestone_id: string;
  title: string;
  due_at: string | null;
  task_count: number;
  completed_count: number;
}

export interface PlanSummary extends PlanningPlanDraft {
  plan_id: string;
  status: string;
  progress: number;
  task_count: number;
  completed_count: number;
  overdue_count: number;
  milestones: PlanMilestone[];
  created_at: string;
}

export interface PlanningOverview {
  plans: PlanSummary[];
  tasks: PlanningTask[];
  total_tasks: number;
  completed_tasks: number;
  due_today: number;
  overdue_tasks: number;
  progress: number;
}

export interface PlanningCourseConflict {
  task_id: string;
  title: string;
  start_at: string;
  end_at: string;
  courses: TimetableEntry[];
}

export interface ReplanUnresolved {
  task_id: string;
  title: string;
  reason: string;
}

export interface PlanningConflictReport {
  checked_at: string;
  policy: string;
  conflicts: PlanningCourseConflict[];
  unchecked: ReplanUnresolved[];
  // Older servers omit both fields; omission is not evidence of no accepted/review overlaps.
  accepted_course_overlaps?: PlanningCourseConflict[];
  course_overlap_reviews?: PlanningCourseConflict[];
}

export interface ReplanChange {
  task_id: string;
  title: string;
  old_start_at: string;
  old_end_at: string;
  new_start_at: string;
  new_end_at: string;
}

export interface ReplanPreview {
  replan_id: string;
  status: string;
  created_at: string;
  expires_at: string;
  policy: string;
  changes: ReplanChange[];
  unresolved: ReplanUnresolved[];
}

export interface SkillPermission {
  code: string;
  label: string;
  description: string;
  access: string;
}

export interface SkillSummary {
  skill_id: string;
  name: string;
  description: string;
  category: string;
  version: string;
  author: string;
  official: boolean;
  permissions: SkillPermission[];
  capabilities: string[];
  installed: boolean;
  enabled: boolean;
  installed_version: string | null;
  update_available: boolean;
}

export interface ScheduleSubscriptionStatus {
  configured: boolean;
  provider: string | null;
  source_host: string | null;
  event_count: number;
  last_synced_at: string | null;
}

export interface OnboardingSnapshot {
  revision: string;
  user: UserProfile;
  timetable: TimetableEntry[];
  campus_map: CampusMapSummary;
}

export interface OnboardingSaveReceipt {
  operation_id: string;
  status: string;
  previous_revision: string;
  revision: string;
  timetable_count: number;
  campus_place_count: number;
  applied_at: string;
}

export interface OnboardingResponse {
  receipt?: OnboardingSaveReceipt | null;
  user: UserProfile;
  timetable_count: number;
  campus_place_count: number;
}

export interface SyncResponse {
  imported_count: number;
  status: ScheduleSubscriptionStatus;
  warnings: string[];
}

export type CampusDataIssue = 'not_connected' | 'auth_invalid' | 'forbidden' | 'timeout' | 'upstream_error' |
  'connection_changed' | 'cache_unreadable' | 'not_open' | 'service_authorization';

export interface CampusDataStatus {
  state: 'live' | 'cached' | 'stale' | 'unverified' | 'unavailable';
  updated_at: string | null;
  expires_at: string | null;
  issue: CampusDataIssue | null;
  message: string;
  action: 'retry' | 'connect' | 'none';
}

export interface HDUHelpConnectionStatus {
  configured: boolean;
  connection_state?: 'connected' | 'not_connected' | 'auth_invalid';
  provider: string | null;
  auth_mode: string | null;
  token_hint: string | null;
  scopes: string[];
  external_name: string | null;
  identity_type: string | null;
  expires_at: string | null;
  connected_at: string | null;
  last_synced_at: string | null;
  last_error: string | null;
  resources: string[];
}

export interface HDUHelpConnectResponse {
  authorize_url: string;
  expires_at: string;
  scopes: string[];
}

export interface HDUHelpSyncResponse {
  status: HDUHelpConnectionStatus;
  synced_resources: string[];
  errors: Record<string, string>;
}

export interface HDUHelpDisplayItem {
  label: string;
  value: string;
  emphasis: boolean;
}

export interface HDUHelpDisplaySection {
  resource: string;
  title: string;
  summary: string;
  items: HDUHelpDisplayItem[];
  evidence?: DataEvidence[];
}

export interface HDUHelpSuggestedPrompt {
  prompt_id: string;
  title: string;
  prompt: string;
  resource: string | null;
}

export interface HDUHelpDataResponse {
  status: HDUHelpConnectionStatus;
  sections: HDUHelpDisplaySection[];
  suggested_prompts: HDUHelpSuggestedPrompt[];
  sync_errors: Record<string, string>;
  resource_statuses?: Record<string, CampusDataStatus>;
}

export interface ClassroomItem {
  building_id: string;
  building_name: string;
  location_id: string;
  location_name: string;
  capacity: number;
  self_study: boolean;
  available: boolean;
  school_year: string;
  semester: string;
}

export interface ClassroomSearchResponse {
  raw_count?: number;
  query_label: string;
  items: ClassroomItem[];
  total: number;
  has_more: boolean;
  evidence?: DataEvidence[];
  data_status?: CampusDataStatus;
}

export interface ClassroomUsageItem {
  week: number;
  weekday: number;
  section: number;
  course_name: string;
  location_name: string;
  start_time: string;
  end_time: string;
}

export interface ClassroomUsageResponse {
  location_id: string;
  items: ClassroomUsageItem[];
  evidence?: DataEvidence[];
  data_status?: CampusDataStatus;
}

export interface ElectricityHistoryItem {
  date: string;
  balance: string;
  change: string;
}

export interface ElectricityOverview {
  bound: boolean;
  room_name: string;
  campus_name: string;
  building_name: string;
  floor_name: string;
  meter_hint: string;
  balance: number | null;
  balance_updated_at: string | null;
  daily_average: string;
  history: ElectricityHistoryItem[];
  evidence?: DataEvidence[];
  data_status?: CampusDataStatus;
}

export interface AdminUserSummary {
  user_id: string;
  email: string;
  display_name: string;
  school: string | null;
  campus: string | null;
  role: string;
  onboarding_complete: boolean;
  api_key_configured: boolean;
  created_at: string;
  timetable_count: number;
  campus_place_count: number;
}

export interface ModelOption {
  id: string; label: string; provider: string; supports_tools: boolean; supports_streaming: boolean;
  supports_reasoning: boolean; available: boolean; unavailable_reason: string;
}
export interface ModelCatalog { models: ModelOption[]; default_model: string; }
export interface LearningPreferenceValues {
  enabled: boolean; session_minutes: number; break_minutes: number; preferred_period: string; daily_minutes: number;
}
export interface LearningPreferenceSnapshot extends LearningPreferenceValues { revision: number; updated_at: string | null; }
export interface LearningPreferenceWrite extends LearningPreferenceValues { base_revision: number; operation_id: string; }
export interface LearningPreferenceDelete { base_revision: number; operation_id: string; }
export interface KnowledgeHit {
  source_id: string; title: string; section: string; url: string | null; excerpt: string; summary: string;
  document_name?: string | null;
  reviewed_at: string; school: string; campus: string;
}
export interface KnowledgeSearch {
  query: string; status: string; message: string; hits: KnowledgeHit[]; evidence: DataEvidence[];
}
export interface KnowledgeCatalogGroup {
  category_id: string;
  title: string;
  sources: KnowledgeHit[];
}
export interface KnowledgeCatalog {
  status: string;
  groups: KnowledgeCatalogGroup[];
}
