export const API_URL =
  process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

const TOKEN_STORAGE_KEY = "mira_access_token";

export function getStoredToken(): string | null {
  if (typeof window === "undefined") return null;
  return window.localStorage.getItem(TOKEN_STORAGE_KEY);
}

export function setStoredToken(token: string | null): void {
  if (typeof window === "undefined") return;
  if (token) {
    window.localStorage.setItem(TOKEN_STORAGE_KEY, token);
  } else {
    window.localStorage.removeItem(TOKEN_STORAGE_KEY);
  }
}

export interface HealthStatus {
  status: string;
  app: string;
  environment: string;
  gemini_configured: boolean;
  livekit_configured: boolean;
  database_backend: string;
}

export interface UserProfile {
  id: string;
  email: string;
  full_name: string;
  is_active: boolean;
  created_at: string;
}

export interface AuthResponse {
  access_token: string;
  token_type: string;
  user: UserProfile;
}

export interface ModuleInfo {
  id: string;
  number: number;
  name: string;
  phase: string;
  status: "active" | "planned";
  description: string;
}

export interface ToolCallRecord {
  name: string;
  arguments: Record<string, unknown>;
  result: unknown;
}

export interface ChatResponse {
  conversation_id: string;
  reply: string;
  intent: string;
  module: string;
  provider: string;
  tool_calls: ToolCallRecord[];
  detected_language?: string;
  response_language?: string;
  is_code_mixed?: boolean;
  tone_hint?: string;
  latency_ms?: number;
}

export interface VoicePreference {
  id: string;
  user_id: string;
  input_mode: "auto" | "preferred";
  preferred_response_language: "en" | "ta" | "te" | "hi";
  script: "native" | "roman";
  register: "everyday" | "polite";
  dialect: string | null;
  speed: number;
  emotion_adaptation_enabled: boolean;
  llm_provider: "auto" | "gemini" | "ollama" | "local";
  updated_at: string;
}

export interface VoiceHealth {
  livekit: Record<string, unknown>;
  llm: Record<string, unknown>;
  asr: Record<string, unknown>;
  tts: Record<string, unknown>;
  privacy: Record<string, unknown>;
  supported_languages: Record<string, string>;
}

export interface ConsentItem {
  id: string;
  purpose: string;
  granted: boolean;
  granted_at: string | null;
  revoked_at: string | null;
  policy_version: string;
  updated_at: string;
}

export interface VoiceTokenResponse {
  configured: boolean;
  livekit_url: string;
  room_name: string;
  token: string | null;
  message: string;
}

export interface MemoryItem {
  id: string;
  content: string;
  category: string;
  source: string;
  memory_type?: string;
  title?: string;
  status?: string;
  confidence?: number;
  importance?: number;
  sensitivity?: string;
  explicitness?: string;
  source_message_id?: string | null;
  valid_from?: string | null;
  valid_to?: string | null;
  supersedes_id?: string | null;
  created_at: string;
  updated_at: string;
}

export interface MemoryVersionItem {
  id: string;
  memory_id: string;
  version: number;
  previous_value: string | null;
  new_value: string;
  reason: string;
  actor: string;
  source_message_id: string | null;
  created_at: string;
}

export interface MemoryDetail {
  memory: MemoryItem;
  versions: MemoryVersionItem[];
  conflicts: { id: string; conflict_type: string; resolution_status: string; created_at: string }[];
}

export interface OpenConflictItem {
  id: string;
  conflict_type: string;
  resolution_status: string;
  created_at: string;
  candidate: { id: string; content: string; created_at: string } | null;
  existing: { id: string; content: string; created_at: string } | null;
}

export interface EpisodeItem {
  id: string;
  title: string;
  context: string;
  outcome: string;
  sentiment_label: string;
  consolidated: boolean;
  occurred_at: string;
}

export interface RoutineItem {
  id: string;
  name: string;
  trigger_condition: string;
  steps_json: string;
  observation_count: number;
  confirmation_status: string;
  last_observed_at: string;
}

export interface ResearchJobItem {
  id: string;
  topic: string;
  question: string;
  status: string;
  summary: string;
  error: string | null;
  created_at: string;
}

export interface MemorySearchHit {
  id: string;
  content: string;
  category: string;
  score: number;
}

export interface PreferenceItem {
  id: string;
  key: string;
  value: string;
  updated_at: string;
}

export interface TaskItem {
  id: string;
  project_id: string | null;
  title: string;
  description: string | null;
  status: string;
  priority: string;
  scope?: "WORK" | "PERSONAL" | "SHARED" | "UNCLASSIFIED";
  importance?: number;
  urgency?: number;
  estimated_minutes?: number;
  created_at: string;
}

export interface NoteItem {
  id: string;
  title: string;
  body: string;
  scope: string;
  tags_json: string;
  linked_task_id: string | null;
  linked_project_id: string | null;
  created_at: string;
  updated_at: string;
}

export interface PlanBlockItem {
  id: string;
  plan_id: string;
  task_id: string | null;
  title: string;
  scope: string;
  start_at: string;
  end_at: string;
  locked: boolean;
  status: string;
  score_explanation: string;
}

export interface DailyPlanItem {
  id: string;
  plan_date: string;
  version: number;
  state: string;
  work_start_hour: number;
  work_end_hour: number;
  unscheduled_json: string;
  rationale_summary: string;
  blocks: PlanBlockItem[];
}

export interface FocusSessionItem {
  id: string;
  task_id: string | null;
  title: string;
  scope: string;
  status: string;
  started_at: string;
  ended_at: string | null;
  accumulated_seconds: number;
}

export interface DailyReport {
  date: string;
  scope_filter: string;
  completed_count: number;
  open_count: number;
  blocked_count: number;
  overdue_count: number;
  scheduled_minutes: number;
  tracked_focus_minutes: number;
  completed_titles: string[];
  open_titles: string[];
  blocked_titles: string[];
}

export interface IntegrationConnection {
  id: string;
  provider: string;
  account_email: string;
  scopes_json: string;
  ics_url: string | null;
  status: string;
  last_synced_at: string | null;
  created_at: string;
}

export interface MCPToolInfo {
  name: string;
  description: string;
  parameters: string[];
}

export interface ActivityItem {
  id: string;
  title: string;
  category: string;
  duration_minutes: number;
  notes: string | null;
  created_at: string;
}

export interface ActivitySummary {
  days: number;
  total_activities: number;
  total_minutes: int;
  by_category: Record<string, number>;
}

export interface InterviewAnswer {
  id: string;
  user_answer: string;
  score: number;
  evaluation: string;
  strengths: string | null;
  improvements: string | null;
  dimension_scores_json?: string;
  evidence_quote?: string | null;
  mistakes_json?: string;
  improved_answer?: string | null;
}

export interface InterviewQuestion {
  id: string;
  order_index: number;
  question_text: string;
  expected_focus: string | null;
  skill?: string;
  source_type?: string;
  source_url?: string | null;
  is_follow_up?: boolean;
  answer: InterviewAnswer | null;
}

export interface InterviewSession {
  id: string;
  topic: string;
  difficulty: string;
  mode?: string;
  experience_years?: number;
  target_role?: string | null;
  company_name?: string | null;
  feedback_timing?: string;
  status: string;
  overall_score: number | null;
  feedback_summary: string | null;
  created_at: string;
  questions: InterviewQuestion[];
}

export interface CandidateProfileData {
  id: string;
  display_name: string;
  headline: string;
  summary: string;
  target_roles_json: string;
  skills_json: string;
  experience_json: string;
  projects_json: string;
  education_json: string;
  warnings_json: string;
  updated_at: string;
}

export interface ResumeAuditFinding {
  dimension: string;
  severity: string;
  finding: string;
}

export interface ResumeAuditReport {
  diagnostic_score: number;
  disclaimer: string;
  quality: Record<string, unknown>;
  findings: ResumeAuditFinding[];
  unsupported_keywords: string[];
  weak_bullets: string[];
}

export interface ResumeVersionItem {
  id: string;
  filename: string;
  checksum: string;
  parser_version: string;
  version: number;
  title: string;
  raw_text: string;
  structured_profile_json: string;
  audit_report_json: string;
  status: string;
  created_at: string;
}

export interface JDItem {
  id: string;
  company: string;
  role: string;
  location: string;
  seniority: string;
  raw_text: string;
  required_skills_json: string;
  preferred_skills_json: string;
  responsibilities_json: string;
  created_at: string;
}

export interface MatchMatrixRow {
  requirement: string;
  kind: string;
  status: string;
  evidence: string;
}

export interface MatchAssessmentItem {
  id: string;
  resume_version_id: string;
  jd_id: string;
  overall_score: number;
  matrix_json: string;
  gaps_summary: string;
  created_at: string;
}

export interface ResumeChangeItem {
  id: string;
  resume_version_id: string;
  jd_id: string | null;
  section: string;
  original_text: string;
  proposed_text: string;
  rationale: string;
  evidence_span: string;
  status: string;
  created_at: string;
}

export interface CompanyPrepQuestion {
  prompt: string;
  origin: string;
  source_url: string | null;
  trust_tier: string;
  confidence: number;
}

export interface CompanyPrepReport {
  company: string;
  role: string;
  research_timestamp: string;
  job_summary: string;
  required_skills: string[];
  questions: CompanyPrepQuestion[];
  caveat: string;
}

export interface InterviewReportTurn {
  question_id: string;
  order_index: number;
  skill: string;
  source_type: string;
  is_follow_up: boolean;
  question_text: string;
  user_answer: string | null;
  score: number | null;
  dimension_scores: Record<string, number>;
  evidence_quote: string;
  mistakes: string[];
  improved_answer: string;
}

export interface InterviewFullReport {
  interview_id: string;
  topic: string;
  difficulty: string;
  mode: string;
  experience_years: number;
  status: string;
  overall_score: number | null;
  feedback_summary: string | null;
  turns: InterviewReportTurn[];
  practice_plan: { day: number | string; focus: string; practice?: string; task?: string }[];
  limitation: string;
}

export interface SkillProgressData {
  total_sessions: number;
  skills: {
    skill: string;
    attempts: number;
    latest_score: number;
    average_score: number;
  }[];
}

export interface LearningProgressItem {
  id: string;
  note: string;
  evidence_type?: string;
  milestone_step?: string;
  minutes_spent: number;
  progress_delta: number;
  created_at: string;
}

export interface LearningResourceItem {
  id: string;
  goal_id: string;
  title: string;
  provider: string;
  resource_type: string;
  url: string;
  level: string;
  cost_notes: string;
  prerequisites: string;
  duration_notes: string;
  relevance_reason: string;
  verified_status: string;
  event_date: string | null;
  last_checked_at: string;
}

export interface LearnerSkillStateItem {
  id: string;
  goal_id: string;
  skill_name: string;
  mastery_state: string;
  confidence: number;
  evidence_summary: string;
  last_assessed_at: string | null;
  next_review_at: string | null;
}

export interface LearningPhaseItem {
  phase: number;
  title: string;
  days: string;
  steps: string[];
  completed?: boolean;
}

export interface LearningGoal {
  id: string;
  topic: string;
  target_days: number;
  target_outcome?: string;
  current_level?: string;
  daily_minutes?: number;
  cost_preference?: string;
  roadmap_markdown: string | null;
  phases_json?: string;
  roadmap_version?: number;
  roadmap_approved?: boolean;
  current_topic?: string;
  last_completed_step?: string;
  next_step?: string;
  blocker_note?: string;
  reminder_enabled?: boolean;
  progress_percent: number;
  status: string;
  last_studied_at?: string | null;
  created_at: string;
  progress_entries: LearningProgressItem[];
  resources?: LearningResourceItem[];
  skill_states?: LearnerSkillStateItem[];
}

export interface LearnerProfileData {
  id: string;
  role: string;
  experience_years: number;
  primary_tools_json: string;
  preferred_style: string;
  daily_study_minutes: number;
  cost_preference: string;
  quiet_hours: string;
  consent_calendar: boolean;
  updated_at: string;
}

export interface LearningCompanionResumeCard {
  goal_id: string;
  topic: string;
  progress_percent: number;
  current_topic: string;
  last_completed_step: string;
  next_step: string;
  blocker_note: string;
  friendly_prompt: string;
  upcoming_workshops_and_certs: {
    title: string;
    url: string;
    type: string;
    verified_status: string;
  }[];
  skill_states: {
    skill_name: string;
    mastery_state: string;
    confidence: number;
  }[];
}

export interface LearningCompanionData {
  friendly_greeting: string;
  profile: {
    role: string;
    tools: string[];
    daily_study_minutes: number;
    cost_preference: string;
    quiet_hours: string;
  };
  resume_cards: LearningCompanionResumeCard[];
  daily_recommendations: {
    title: string;
    reason: string;
    recommended_minutes: number;
    current_local_time: string;
  }[];
  upcoming_calendar_events: {
    title?: string;
    due_at?: string;
    start_at?: string;
    priority?: string;
  }[];
  upcoming_learning_reminders: {
    id: string;
    title: string;
    due_at: string;
    status: string;
  }[];
}

export interface LearningExplanation {
  goal_id: string;
  topic: string;
  concept: string;
  depth: string;
  grounded_user_context: {
    role: string;
    tools: string[];
    project_reference: string;
  };
  why_it_matters_in_your_work: string;
  daily_use_case_example: string;
  code_snippet: string;
  common_mistakes: string[];
  check_question: string;
}

export interface LearningLabGuide {
  goal_id: string;
  lab_title: string;
  grounded_stack: string[];
  prerequisites: string[];
  setup: string[];
  steps: string[];
  expected_output: string;
  verification: string;
  troubleshooting: string;
  cloud_cost_and_cleanup: string;
}

export interface ProjectMilestone {
  id: string;
  title: string;
  status: string;
  created_at: string;
}

export interface ProjectItem {
  id: string;
  name: string;
  description: string | null;
  objectives: string | null;
  business_outcome?: string | null;
  sprint_name?: string;
  start_date?: string | null;
  deadline?: string | null;
  health_status?: string;
  risk_summary?: string;
  budget_notes?: string;
  scope_changes_count?: number;
  epics_json?: string;
  tech_notes: string | null;
  github_repo: string | null;
  status: string;
  created_at: string;
  milestones: ProjectMilestone[];
}

export interface DeliveryTeamMember {
  id: string;
  name: string;
  role: string;
  skills_json: string;
  experience_level: string;
  sprint_capacity_hours: number;
  assigned_hours: number;
  availability_status: string;
  timezone: string;
  domain_tags_json: string;
  past_performance_notes: string;
  github_username: string;
}

export interface AssignmentRecommendationItem {
  id: string;
  project_id: string;
  task_id: string;
  recommended_assignee: string;
  recommended_reviewer: string;
  rationale: string;
  score_breakdown_json: string;
  status: string;
  decided_by: string;
  created_at?: string;
}

export interface ProjectIntelligenceData {
  project_id: string;
  name: string;
  goal: string;
  business_outcome: string;
  sprint_name: string;
  deadline: string | null;
  health_status: string;
  completion_percent: number;
  risk_summary: string;
  metrics: {
    task_completion_rate_pct: number;
    completed_tasks: number;
    ready_for_qa_tasks: number;
    in_progress_tasks: number;
    blocked_tasks_count: number;
    ci_pass_rate_pct: number;
    pull_requests_tracked: number;
    deployments_tracked: number;
    scope_change_count: number;
    metrics_policy: string;
  };
  tasks: {
    id: string;
    ticket_key: string;
    title: string;
    task_type: string;
    priority: string;
    status: string;
    assignee_name: string;
    reviewer_name: string;
    linked_branch: string;
    linked_pr_number: number | null;
    ci_status: string;
    blocker_reason: string;
    required_skills: string[];
    estimated_minutes: number;
  }[];
  recent_events: {
    id: string;
    event_type: string;
    actor: string;
    branch_name: string;
    pr_number: number | null;
    title: string;
    summary: string;
    linked_ticket_key: string;
    ci_status: string;
    created_at: string;
  }[];
  pending_recommendations: AssignmentRecommendationItem[];
}

export interface AudienceStatusUpdate {
  project_id: string;
  audience: string;
  summary: string;
  verified_facts: string[];
  ai_suggestions: string[];
  citations: string[];
}

export interface TechDocResult {
  project_id: string;
  doc_type: string;
  title: string;
  markdown: string;
  citations: string[];
  secrets_redacted: boolean;
}

export interface CodeAssistResult {
  project_id: string;
  mode: string;
  read_only: boolean;
  analysis: string;
  suggested_snippet: string;
  citations: string[];
}

export interface DeliveryAuditItem {
  id: string;
  project_id: string;
  action: string;
  actor: string;
  fact_vs_suggestion: string;
  detail: string;
  citations_json: string;
  created_at: string;
}

export interface BrowserDomainPermissionItem {
  id: string;
  domain: string;
  permission_level: string;
  expires_at: string | null;
  created_at: string;
}

export interface SupervisedTaskItem {
  id: string;
  title: string;
  prompt: string;
  mode: string;
  allowed_domains_json: string;
  output_schema: string;
  limits_json: string;
  status: string;
  created_at: string;
}

export interface SupervisedPlanResponse {
  plan_id: string;
  task_id: string;
  version: number;
  policy_result: string;
  plan: {
    plan_version: string;
    goal: string;
    mode: string;
    allowed_domains: string[];
    steps: {
      step_id: string;
      action: string;
      url?: string;
      risk_tier: string;
      policy_decision: string;
      requires_approval: boolean;
    }[];
    approval_points: string[];
    success_criteria: string[];
    policy_violations: string[];
    missing_inputs: string[];
  };
}

export interface SupervisedApprovalItem {
  approval_id: string;
  step_id: string;
  action: string;
  destination: string;
  summary: string;
  fields: { label: string; value: string; sensitivity: string }[];
  risk: string;
  action_fingerprint: string;
  expires_at: string;
  decision: string;
}

export interface SupervisedRunDetail {
  run_id: string;
  task_id: string;
  status: string;
  idempotency_key: string;
  current_step: number;
  extracted_data: {
    schema: string;
    source: { url: string; captured_at: string; page_title: string; evidence_artifact_id: string };
    data: Record<string, { value: unknown; currency?: string; confidence: number }>;
    validation: { valid: boolean; warnings: string[] };
  }[];
  warnings: string[];
  report_summary: string;
  steps: {
    id: string;
    step_no: number;
    step_id: string;
    action_type: string;
    target_domain: string;
    output_ref: string;
    status: string;
  }[];
  approvals: SupervisedApprovalItem[];
  artifacts: {
    artifact_id: string;
    type: string;
    object_key: string;
    sha256: string;
    expires_at: string;
  }[];
  events: {
    event_id: string;
    timestamp: string;
    event_type: string;
    domain: string;
    action: string;
    result: string;
    policy_decision: string;
    redaction_applied: boolean;
  }[];
}

export interface AutomationTemplateItem {
  id: string;
  name: string;
  version: number;
  mode: string;
  allowed_domains_json: string;
  extract_schema: string;
  schedule_cron: string;
  timezone: string;
  schedule_enabled: boolean;
  enabled: boolean;
  created_at: string;
}

export interface AutomationAuditItem {
  id: string;
  task_id: string;
  run_id: string;
  step_id: string;
  event_type: string;
  domain: string;
  action: string;
  result: string;
  policy_decision: string;
  redaction_applied: boolean;
  created_at: string;
}

export interface DocumentItem {
  id: string;
  filename: string;
  content_type: string;
  summary: string | null;
  extracted_text: string;
  created_at: string;
}

export interface MeetingActionItem {
  id: string;
  description: string;
  owner: string | null;
  completed: boolean;
}

export interface MeetingItem {
  id: string;
  title: string;
  transcript: string;
  summary: string | null;
  decisions: string | null;
  created_at: string;
  action_items: MeetingActionItem[];
}

export interface AutomationLogItem {
  id: string;
  action: string;
  target_url: string | null;
  requires_confirmation: boolean;
  status: string;
  result_summary: string | null;
  created_at: string;
}

export interface ReminderItem {
  id: string;
  title: string;
  reminder_type?: string;
  due_at: string;
  timezone_iana?: string;
  local_wall_time?: string;
  recurrence: string;
  rrule?: string;
  priority?: string;
  related_task_id?: string | null;
  escalation_enabled?: boolean;
  escalation_count?: number;
  snoozed_until?: string | null;
  suppress_reason?: string;
  status: string;
  created_at: string;
}

export interface InterpretScheduleProposal {
  proposal_id: string;
  intent: string;
  needs_clarification: boolean;
  summary: string;
  action: {
    title: string;
    due_at_utc: string;
    local_time: string;
    start_date: string;
    timezone: string;
    recurrence: string;
    rrule: string;
    skip_if_conflict: boolean;
  };
  approval_required: boolean;
  warnings: string[];
}

export interface SchedulingPreferenceData {
  id: string;
  timezone: string;
  work_start: string;
  work_end: string;
  weekends_available: boolean;
  quiet_hours_start: string;
  quiet_hours_end: string;
  no_meetings_before: string;
  lunch_window_json: string;
  focus_blocks_json: string;
  max_meetings_per_day: number;
  meeting_buffer_minutes: number;
  holidays_json: string;
  allow_auto_calendar_writes: boolean;
  global_paused: boolean;
  updated_at: string;
}

export interface AvailabilityResult {
  date: string;
  timezone: string;
  duration_minutes: number;
  slots: {
    start_local: string;
    end_local: string;
    start_utc: string;
    end_utc: string;
    timezone: string;
    rationale: string;
  }[];
}

export interface EventProposalItem {
  id: string;
  title: string;
  starts_at_utc: string;
  ends_at_utc: string;
  timezone: string;
  participants_json: string;
  conflict_detected: boolean;
  conflict_details: string;
  action_hash: string;
  status: string;
  created_at: string;
}

export interface FollowupRuleItem {
  id: string;
  title: string;
  trigger_type: string;
  recipient: string;
  wait_business_days: number;
  deadline_at: string;
  draft_message: string;
  action_hash: string;
  status: string;
  auto_reply_detected: boolean;
  created_at: string;
}

export interface SchedulingApprovalItem {
  id: string;
  kind: "event_proposal" | "followup";
  title: string;
  summary: string;
  conflict_detected: boolean;
  conflict_details: string;
  action_hash: string;
  status: string;
}

export interface SchedulingMetricsData {
  metrics: {
    reminders_scheduled: number;
    reminders_triggered: number;
    reminders_suppressed: number;
    reminders_completed: number;
    deliveries_logged: number;
    pending_tasks_linked: number;
  };
  deliveries: {
    id: string;
    occurrence_id: string;
    channel: string;
    idempotency_key: string;
    status: string;
    sent_at: string | null;
  }[];
  audit_events: {
    id: string;
    actor: string;
    action: string;
    entity_type: string;
    entity_id: string;
    correlation_id: string;
    created_at: string;
  }[];
}

export interface InsightsData {
  pending_tasks: number;
  completed_tasks: number;
  weekly_activity_minutes: number;
  weekly_activities_count: number;
  activity_by_category: Record<string, number>;
  active_projects: number;
  learning_goals_count: number;
  avg_learning_progress: number;
  avg_interview_score: number | null;
  upcoming_reminders: number;
  narrative: string;
  recommendations: string[];
}

export interface WorkActivityItem {
  id: string;
  source_event_id: string | null;
  project_ref: string;
  work_item_ref: string;
  summary: string;
  actions_json: string;
  outcome: string;
  blocker_text: string;
  evidence_class: string;
  verification_status: string;
  confidence: number;
  timezone: string;
  occurred_at: string;
  created_at: string;
}

export interface WorkBlockerItem {
  id: string;
  project_ref: string;
  title: string;
  cause: string;
  impact: string;
  owner: string;
  eta: string;
  severity: string;
  status: string;
  evidence_ids_json: string;
  created_at: string;
}

export interface ProactiveInsightItem {
  id: string;
  insight_type: string;
  title: string;
  summary: string;
  why_it_matters: string;
  evidence_ids_json: string;
  confidence: number;
  severity: string;
  priority_score: number;
  recommended_action_json: string;
  status: string;
  created_at: string;
}

export interface AchievementClaimItem {
  id: string;
  project_ref: string;
  title: string;
  claim_text: string;
  claim_type: string;
  competency_tags_json: string;
  evidence_ids_json: string;
  impact_metric_json: string;
  period_start: string;
  period_end: string;
  verification_status: string;
  grounding_warnings_json: string;
  created_at: string;
}

export interface WorkReportItem {
  id: string;
  report_type: string;
  period_start: string;
  period_end: string;
  timezone: string;
  status: string;
  version: number;
  sections_json: string;
  data_quality_json: string;
  model_version: string;
  prompt_version: string;
  created_at: string;
}

export interface DesktopWindowInfo {
  hwnd: number;
  pid: number;
  process_name: string;
  title: string;
  bounds: number[];
  is_foreground: boolean;
  protected: boolean;
}

export interface DesktopCapabilitiesInfo {
  platform: string;
  active_host: boolean;
  window_discovery: boolean;
  screenshots: boolean;
  accessibility: boolean;
  ocr: boolean;
  native_actions: boolean;
  emergency_stopped: boolean;
  emergency_stop_reason: string;
  platform_matrix: Record<string, string>;
  note?: string;
}

export interface DesktopControlTarget {
  name: string;
  role: string;
  enabled: boolean;
  bounds: number[];
  source: string;
}

export interface DesktopActionApprovalItem {
  id: string;
  action: string;
  window_title: string;
  process_name: string;
  target_name: string;
  target_role: string;
  target_source: string;
  bounds_json: string;
  value_masked: string;
  action_fingerprint: string;
  status: string;
  after_state_json: string;
  error_code: string;
  error_message: string;
  created_at: string;
}

export interface DesktopAuditEventItem {
  id: string;
  event_type: string;
  app_name: string;
  window_title: string;
  action: string;
  policy_decision: string;
  result: string;
  target_source: string;
  redaction_applied: boolean;
  created_at: string;
}

export interface ExtensionActiveTabItem {
  id: string;
  browser_name: string;
  tab_url: string;
  domain: string;
  title: string;
  selected_text: string;
  controls_json: string;
  tabs_json?: string;
  captured_at: string;
}

export interface ExtensionTabEntry {
  tab_id?: number | null;
  window_id?: number | null;
  url: string;
  title: string;
  domain: string;
  active: boolean;
}

export interface ExtensionCommandItem {
  id: string;
  command_type: string;
  payload: Record<string, unknown>;
  status: string;
  result: Record<string, unknown>;
  created_at: string;
  completed_at?: string | null;
}

type int = number;

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const token = getStoredToken();
  const isFormData = init?.body instanceof FormData;
  const headers: Record<string, string> = {
    ...(isFormData ? {} : { "Content-Type": "application/json" }),
    ...(token ? { Authorization: `Bearer ${token}` } : {}),
  };

  const res = await fetch(`${API_URL}${path}`, {
    ...init,
    headers: {
      ...headers,
      ...(init?.headers as Record<string, string> | undefined),
    },
  });
  if (!res.ok) {
    throw new Error(`API error ${res.status}: ${await res.text()}`);
  }
  return res.json() as Promise<T>;
}

export const miraApi = {
  health: () => request<HealthStatus>("/api/v1/health"),
  modules: () => request<ModuleInfo[]>("/api/v1/modules"),

  register: (email: string, password: string, full_name: string) =>
    request<AuthResponse>("/api/v1/auth/register", {
      method: "POST",
      body: JSON.stringify({ email, password, full_name }),
    }),
  login: (email: string, password: string) =>
    request<AuthResponse>("/api/v1/auth/login", {
      method: "POST",
      body: JSON.stringify({ email, password }),
    }),
  me: () => request<UserProfile>("/api/v1/auth/me"),

  chat: (message: string, conversationId?: string | null) =>
    request<ChatResponse>("/api/v1/chat", {
      method: "POST",
      body: JSON.stringify({
        message,
        conversation_id: conversationId ?? null,
        channel: "text",
      }),
    }),
  voiceToken: (roomName?: string, participantName = "user") =>
    request<VoiceTokenResponse>("/api/v1/voice/token", {
      method: "POST",
      body: JSON.stringify({
        room_name: roomName ?? null,
        participant_name: participantName,
      }),
    }),

  listMemories: (status?: string) =>
    request<MemoryItem[]>(
      status ? `/api/v1/memories?status=${encodeURIComponent(status)}` : "/api/v1/memories"
    ),
  getMemoryDetail: (id: string) => request<MemoryDetail>(`/api/v1/memories/${id}`),
  correctMemory: (id: string, content: string, reason = "user_correction") =>
    request<MemoryDetail>(`/api/v1/memories/${id}/corrections`, {
      method: "POST",
      body: JSON.stringify({ content, reason }),
    }),
  approveMemory: (id: string) =>
    request<MemoryItem>(`/api/v1/memories/${id}/approve`, { method: "POST" }),
  archiveMemory: (id: string) =>
    request<MemoryItem>(`/api/v1/memories/${id}/archive`, { method: "POST" }),
  listOpenConflicts: () =>
    request<OpenConflictItem[]>("/api/v1/memories/conflicts/open"),
  resolveConflict: (
    conflictId: string,
    resolution:
      | "resolved_keep_existing"
      | "resolved_use_new"
      | "resolved_both_temporal"
  ) =>
    request<{ id: string; resolution_status: string }>(
      `/api/v1/memories/conflicts/${conflictId}/resolve`,
      {
        method: "POST",
        body: JSON.stringify({ resolution }),
      }
    ),
  listEpisodes: () => request<EpisodeItem[]>("/api/v1/episodes"),
  listRoutines: () => request<RoutineItem[]>("/api/v1/routines"),
  confirmRoutine: (routineId: string, approved = true) =>
    request<RoutineItem>(`/api/v1/routines/${routineId}/confirm`, {
      method: "POST",
      body: JSON.stringify({ approved }),
    }),
  runConsolidation: () =>
    request<{ consolidated_episodes: number; summary_memory_id: string | null }>(
      "/api/v1/consolidation/run",
      { method: "POST" }
    ),
  listResearchJobs: () => request<ResearchJobItem[]>("/api/v1/research/jobs"),
  createResearchJob: (topic: string, question: string) =>
    request<{ job: ResearchJobItem }>("/api/v1/research/jobs", {
      method: "POST",
      body: JSON.stringify({ topic, question }),
    }),
  searchMemories: (q: string) =>
    request<MemorySearchHit[]>(`/api/v1/memories/search?q=${encodeURIComponent(q)}`),
  createMemory: (content: string, category = "general") =>
    request<MemoryItem>("/api/v1/memories", {
      method: "POST",
      body: JSON.stringify({ content, category }),
    }),
  updateMemory: (id: string, content: string, category?: string) =>
    request<MemoryItem>(`/api/v1/memories/${id}`, {
      method: "PATCH",
      body: JSON.stringify({ content, category }),
    }),
  deleteMemory: (id: string) =>
    request<{ deleted: boolean }>(`/api/v1/memories/${id}`, { method: "DELETE" }),

  listPreferences: () => request<PreferenceItem[]>("/api/v1/preferences"),
  upsertPreference: (key: string, value: string) =>
    request<PreferenceItem>("/api/v1/preferences", {
      method: "PUT",
      body: JSON.stringify({ key, value }),
    }),

  listTasks: () => request<TaskItem[]>("/api/v1/tasks"),
  createTask: (
    title: string,
    priority = "medium",
    extra?: {
      project_id?: string;
      ticket_key?: string;
      task_type?: string;
      required_skills?: string[];
      estimated_minutes?: number;
      scope?: string;
    }
  ) =>
    request<TaskItem>("/api/v1/tasks", {
      method: "POST",
      body: JSON.stringify({
        title,
        priority,
        project_id: extra?.project_id,
        ticket_key: extra?.ticket_key ?? "",
        task_type: extra?.task_type ?? "task",
        required_skills: extra?.required_skills ?? [],
        estimated_minutes: extra?.estimated_minutes ?? 60,
        scope: extra?.scope ?? "WORK",
      }),
    }),
  completeTask: (taskId: string) =>
    request<TaskItem>(`/api/v1/tasks/${taskId}/complete`, { method: "POST" }),

  listActivities: (todayOnly = true) =>
    request<ActivityItem[]>(`/api/v1/activities?today_only=${todayOnly}`),
  createActivity: (title: string, category = "general", durationMinutes = 30) =>
    request<ActivityItem>("/api/v1/activities", {
      method: "POST",
      body: JSON.stringify({
        title,
        category,
        duration_minutes: durationMinutes,
      }),
    }),
  activitySummary: (days = 7) =>
    request<ActivitySummary>(`/api/v1/activities/summary?days=${days}`),

  listInterviews: () => request<InterviewSession[]>("/api/v1/interviews"),
  startInterview: (
    topic: string,
    difficulty = "intermediate",
    numQuestions = 3,
    options?: {
      mode?: string;
      experience_years?: number;
      target_role?: string;
      company_name?: string;
      feedback_timing?: string;
    }
  ) =>
    request<InterviewSession>("/api/v1/interviews", {
      method: "POST",
      body: JSON.stringify({
        topic,
        difficulty,
        num_questions: numQuestions,
        ...(options ?? {}),
      }),
    }),
  answerInterview: (interviewId: string, questionId: string, answer: string) =>
    request<InterviewSession>(`/api/v1/interviews/${interviewId}/answer`, {
      method: "POST",
      body: JSON.stringify({ question_id: questionId, answer }),
    }),
  getInterviewReport: (interviewId: string) =>
    request<InterviewFullReport>(`/api/v1/interviews/${interviewId}/report`),
  getSkillProgress: () =>
    request<SkillProgressData>("/api/v1/progress/skills"),

  getLearnerProfile: () =>
    request<LearnerProfileData>("/api/v1/learning/profile"),
  updateLearnerProfile: (payload: {
    role?: string;
    experience_years?: number;
    primary_tools?: string[];
    preferred_style?: string;
    daily_study_minutes?: number;
    cost_preference?: string;
    quiet_hours?: string;
    consent_calendar?: boolean;
  }) =>
    request<LearnerProfileData>("/api/v1/learning/profile", {
      method: "PUT",
      body: JSON.stringify(payload),
    }),
  getLearningCompanion: () =>
    request<LearningCompanionData>("/api/v1/learning/companion"),
  listLearningGoals: () => request<LearningGoal[]>("/api/v1/learning/goals"),
  createLearningGoal: (
    topic: string,
    targetDays = 30,
    options?: {
      target_outcome?: string;
      current_level?: string;
      daily_minutes?: number;
      cost_preference?: string;
      include_live_search?: boolean;
    }
  ) =>
    request<LearningGoal>("/api/v1/learning/goals", {
      method: "POST",
      body: JSON.stringify({
        topic,
        target_days: targetDays,
        target_outcome: options?.target_outcome ?? "practical_skill",
        current_level: options?.current_level ?? "beginner",
        daily_minutes: options?.daily_minutes ?? 30,
        cost_preference: options?.cost_preference ?? "free_first",
        include_live_search: options?.include_live_search ?? false,
      }),
    }),
  approveLearningRoadmap: (
    goalId: string,
    payload: { approved?: boolean; target_days?: number; reminder_enabled?: boolean }
  ) =>
    request<LearningGoal>(`/api/v1/learning/goals/${goalId}/approve`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  discoverLearningResources: (goalId: string, includeLiveSearch = true) =>
    request<LearningResourceItem[]>(`/api/v1/learning/goals/${goalId}/research`, {
      method: "POST",
      body: JSON.stringify({ include_live_search: includeLiveSearch }),
    }),
  explainLearningConcept: (
    goalId: string,
    concept: string,
    depth: "beginner" | "intermediate" | "deep_dive" = "intermediate"
  ) =>
    request<LearningExplanation>(`/api/v1/learning/goals/${goalId}/explain`, {
      method: "POST",
      body: JSON.stringify({ concept, depth }),
    }),
  generateLearningLab: (goalId: string, focusTopic = "") =>
    request<LearningLabGuide>(`/api/v1/learning/goals/${goalId}/lab`, {
      method: "POST",
      body: JSON.stringify({ focus_topic: focusTopic }),
    }),
  recordLearningCheckpoint: (
    goalId: string,
    payload: {
      note: string;
      milestone_step?: string;
      evidence_type?: string;
      minutes_spent?: number;
      progress_delta?: number;
      next_step?: string;
      blocker_note?: string;
      schedule_friendly_reminder?: boolean;
    }
  ) =>
    request<LearningGoal>(`/api/v1/learning/goals/${goalId}/checkpoint`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  logLearningProgress: (
    goalId: string,
    note: string,
    minutesSpent = 30,
    progressDelta = 10
  ) =>
    request<LearningGoal>(`/api/v1/learning/goals/${goalId}/progress`, {
      method: "POST",
      body: JSON.stringify({
        note,
        minutes_spent: minutesSpent,
        progress_delta: progressDelta,
      }),
    }),
  deleteLearningGoal: (goalId: string) =>
    request<{ deleted: boolean; goal_id: string }>(
      `/api/v1/learning/goals/${goalId}`,
      { method: "DELETE" }
    ),

  listProjects: () => request<ProjectItem[]>("/api/v1/projects"),
  createProject: (
    name: string,
    description?: string,
    objectives?: string,
    extra?: {
      business_outcome?: string;
      sprint_name?: string;
      deadline?: string;
      github_repo?: string;
    }
  ) =>
    request<ProjectItem>("/api/v1/projects", {
      method: "POST",
      body: JSON.stringify({
        name,
        description,
        objectives,
        business_outcome: extra?.business_outcome,
        sprint_name: extra?.sprint_name ?? "Sprint 1",
        deadline: extra?.deadline,
        github_repo: extra?.github_repo,
      }),
    }),
  getDeliveryTeam: () => request<DeliveryTeamMember[]>("/api/v1/projects/team"),
  upsertDeliveryTeamMember: (payload: {
    name: string;
    role: string;
    skills: string[];
    experience_level?: string;
    sprint_capacity_hours?: number;
    availability_status?: string;
  }) =>
    request<DeliveryTeamMember>("/api/v1/projects/team", {
      method: "PUT",
      body: JSON.stringify(payload),
    }),
  getProjectIntelligence: (projectId: string) =>
    request<ProjectIntelligenceData>(`/api/v1/projects/${projectId}/intelligence`),
  recommendTaskAssignee: (projectId: string, taskId: string) =>
    request<AssignmentRecommendationItem>(
      `/api/v1/projects/${projectId}/tasks/${taskId}/recommend-assignee`,
      { method: "POST" }
    ),
  decideTaskAssignee: (recommendationId: string, approved: boolean) =>
    request<AssignmentRecommendationItem>(
      `/api/v1/projects/recommendations/${recommendationId}/decide`,
      {
        method: "POST",
        body: JSON.stringify({ approved }),
      }
    ),
  ingestGitHubEvent: (
    projectId: string,
    payload: {
      event_type: string;
      actor?: string;
      branch_name?: string;
      pr_number?: number;
      title?: string;
      ticket_key?: string;
      ci_status?: string;
      merged?: boolean;
    }
  ) =>
    request<{ event_id: string; actions_taken: string[]; summary: string }>(
      `/api/v1/projects/${projectId}/github/events`,
      {
        method: "POST",
        body: JSON.stringify(payload),
      }
    ),
  syncLocalGitActivity: (projectId: string) =>
    request<{ synced_commits: number; branch: string }>(
      `/api/v1/projects/${projectId}/github/sync-local`,
      { method: "POST" }
    ),
  generateAudienceStatus: (projectId: string, audience: string) =>
    request<AudienceStatusUpdate>(`/api/v1/projects/${projectId}/status-update`, {
      method: "POST",
      body: JSON.stringify({ audience }),
    }),
  generateProjectTechDoc: (projectId: string, docType: string, focusQuery: string) =>
    request<TechDocResult>(`/api/v1/projects/${projectId}/docs/generate`, {
      method: "POST",
      body: JSON.stringify({ doc_type: docType, focus_query: focusQuery }),
    }),
  runProjectCodeAssist: (
    projectId: string,
    mode: string,
    prompt: string,
    filePath = ""
  ) =>
    request<CodeAssistResult>(`/api/v1/projects/${projectId}/code-assist`, {
      method: "POST",
      body: JSON.stringify({ mode, prompt, file_path: filePath }),
    }),
  askDeliveryCopilot: (projectId: string, question: string) =>
    request<{ answer: string; citations: string[] }>(
      `/api/v1/projects/${projectId}/ask`,
      {
        method: "POST",
        body: JSON.stringify({ question }),
      }
    ),
  getProjectAuditLog: (projectId: string) =>
    request<DeliveryAuditItem[]>(`/api/v1/projects/${projectId}/audit`),
  addMilestone: (projectId: string, title: string) =>
    request<ProjectItem>(`/api/v1/projects/${projectId}/milestones`, {
      method: "POST",
      body: JSON.stringify({ title }),
    }),
  toggleMilestone: (projectId: string, milestoneId: string) =>
    request<ProjectItem>(
      `/api/v1/projects/${projectId}/milestones/${milestoneId}/toggle`,
      { method: "POST" }
    ),

  listDocuments: () => request<DocumentItem[]>("/api/v1/documents"),
  searchDocuments: (q: string) =>
    request<DocumentItem[]>(`/api/v1/documents/search?q=${encodeURIComponent(q)}`),
  uploadDocument: (file: File) => {
    const form = new FormData();
    form.append("file", file);
    return request<DocumentItem>("/api/v1/documents/upload", {
      method: "POST",
      body: form,
    });
  },

  listMeetings: () => request<MeetingItem[]>("/api/v1/meetings"),
  createMeeting: (title: string, transcript: string) =>
    request<MeetingItem>("/api/v1/meetings", {
      method: "POST",
      body: JSON.stringify({ title, transcript }),
    }),
  toggleMeetingAction: (meetingId: string, itemId: string) =>
    request<MeetingItem>(
      `/api/v1/meetings/${meetingId}/action-items/${itemId}/toggle`,
      { method: "POST" }
    ),

  listAutomationLogs: () => request<AutomationLogItem[]>("/api/v1/automation/logs"),
  browserStatus: () =>
    request<{
      configured_engine: string;
      executable_path: string;
      executable_exists: boolean;
      headless_default: boolean;
      connected: boolean;
      active_engine: string;
    }>("/api/v1/automation/browser/status"),
  executeAutomation: (
    action: string,
    targetUrl?: string,
    parameters: Record<string, unknown> = {}
  ) =>
    request<AutomationLogItem>("/api/v1/automation/execute", {
      method: "POST",
      body: JSON.stringify({
        action,
        target_url: targetUrl || null,
        parameters,
      }),
    }),
  confirmAutomation: (logId: string, approved: boolean) =>
    request<AutomationLogItem>(`/api/v1/automation/${logId}/confirm`, {
      method: "POST",
      body: JSON.stringify({ approved }),
    }),
  listDomainPermissions: () =>
    request<BrowserDomainPermissionItem[]>("/api/v1/automation/permissions/domains"),
  grantDomainPermission: (domain: string, permissionLevel = "read_only") =>
    request<BrowserDomainPermissionItem>("/api/v1/automation/permissions/domains", {
      method: "PUT",
      body: JSON.stringify({ domain, permission_level: permissionLevel }),
    }),
  revokeDomainPermission: (id: string) =>
    request<{ revoked: boolean }>(`/api/v1/automation/permissions/domains/${id}`, {
      method: "DELETE",
    }),
  listSupervisedTasks: () =>
    request<SupervisedTaskItem[]>("/api/v1/automation/tasks"),
  createSupervisedTask: (payload: {
    title: string;
    instruction: string;
    mode: string;
    domains: string[];
    output_schema?: string;
  }) =>
    request<SupervisedTaskItem>("/api/v1/automation/tasks", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  generateSupervisedPlan: (taskId: string) =>
    request<SupervisedPlanResponse>(`/api/v1/automation/tasks/${taskId}/plan`, {
      method: "POST",
    }),
  startSupervisedRun: (taskId: string) =>
    request<SupervisedRunDetail>(`/api/v1/automation/tasks/${taskId}/runs`, {
      method: "POST",
      body: JSON.stringify({}),
    }),
  listSupervisedRuns: () =>
    request<
      {
        run_id: string;
        task_id: string;
        status: string;
        current_step: number;
        report_summary: string;
        created_at: string;
      }[]
    >("/api/v1/automation/runs"),
  getSupervisedRun: (runId: string) =>
    request<SupervisedRunDetail>(`/api/v1/automation/runs/${runId}`),
  decideSupervisedApproval: (
    approvalId: string,
    decision: "approve" | "reject",
    actionFingerprint: string,
    comment = ""
  ) =>
    request<SupervisedRunDetail>(`/api/v1/automation/approvals/${approvalId}/decision`, {
      method: "POST",
      body: JSON.stringify({
        decision,
        action_fingerprint: actionFingerprint,
        comment,
      }),
    }),
  controlSupervisedRun: (runId: string, action: "pause" | "resume" | "cancel") =>
    request<SupervisedRunDetail>(`/api/v1/automation/runs/${runId}/${action}`, {
      method: "POST",
    }),
  listAutomationTemplates: () =>
    request<AutomationTemplateItem[]>("/api/v1/automation/templates"),
  createAutomationTemplate: (payload: {
    name: string;
    mode: string;
    allowed_domains: string[];
    extract_schema?: string;
    schedule_cron?: string;
  }) =>
    request<AutomationTemplateItem>("/api/v1/automation/templates", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  listAutomationAudit: () =>
    request<AutomationAuditItem[]>("/api/v1/automation/audit"),

  listReminders: (activeOnly = false) =>
    request<ReminderItem[]>(
      activeOnly ? "/api/v1/reminders?active_only=true" : "/api/v1/reminders"
    ),
  listDueReminders: () => request<ReminderItem[]>("/api/v1/reminders/due"),
  createReminder: (
    title: string,
    dueAt: string,
    recurrence = "once",
    extra?: { rrule?: string; priority?: string; escalation_enabled?: boolean; timezone_iana?: string }
  ) =>
    request<ReminderItem>("/api/v1/reminders", {
      method: "POST",
      body: JSON.stringify({
        title,
        due_at: dueAt,
        recurrence,
        rrule: extra?.rrule ?? "",
        priority: extra?.priority ?? "medium",
        escalation_enabled: extra?.escalation_enabled ?? false,
        timezone_iana: extra?.timezone_iana ?? "Asia/Kolkata",
      }),
    }),
  snoozeReminder: (id: string, snoozeMinutes = 15) =>
    request<ReminderItem>(`/api/v1/reminders/${id}/snooze`, {
      method: "POST",
      body: JSON.stringify({ snooze_minutes: snoozeMinutes }),
    }),
  completeReminder: (id: string) =>
    request<ReminderItem>(`/api/v1/reminders/${id}/complete`, { method: "POST" }),
  deleteReminder: (id: string) =>
    request<{ deleted: boolean }>(`/api/v1/reminders/${id}`, { method: "DELETE" }),
  interpretSchedule: (message: string, timezone?: string) =>
    request<InterpretScheduleProposal>("/api/v1/assistant/interpret", {
      method: "POST",
      body: JSON.stringify({ message, timezone }),
    }),
  getSchedulingPreferences: () =>
    request<SchedulingPreferenceData>("/api/v1/scheduling/preferences"),
  updateSchedulingPreferences: (patch: Record<string, unknown>) =>
    request<SchedulingPreferenceData>("/api/v1/scheduling/preferences", {
      method: "PUT",
      body: JSON.stringify(patch),
    }),
  toggleSchedulingPause: (paused: boolean) =>
    request<SchedulingPreferenceData>(`/api/v1/scheduling/pause?paused=${paused}`, {
      method: "POST",
    }),
  checkCalendarAvailability: (durationMinutes = 30, targetDate?: string) =>
    request<AvailabilityResult>("/api/v1/calendar/availability", {
      method: "POST",
      body: JSON.stringify({ duration_minutes: durationMinutes, target_date: targetDate }),
    }),
  listEventProposals: () =>
    request<EventProposalItem[]>("/api/v1/calendar/events/proposals"),
  createEventProposal: (payload: {
    title: string;
    starts_at: string;
    ends_at: string;
    participants?: string[];
  }) =>
    request<EventProposalItem>("/api/v1/calendar/events/proposals", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  listFollowups: () => request<FollowupRuleItem[]>("/api/v1/followups"),
  createFollowupRule: (payload: {
    title: string;
    recipient: string;
    wait_business_days: number;
    draft_message?: string;
  }) =>
    request<FollowupRuleItem>("/api/v1/followups", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  evaluateFollowupRule: (
    ruleId: string,
    incomingReplyText = "",
    forceDeadlineElapsed = false
  ) =>
    request<FollowupRuleItem>(`/api/v1/followups/${ruleId}/evaluate`, {
      method: "POST",
      body: JSON.stringify({
        incoming_reply_text: incomingReplyText,
        force_deadline_elapsed: forceDeadlineElapsed,
      }),
    }),
  listSchedulingApprovals: () =>
    request<SchedulingApprovalItem[]>("/api/v1/scheduling/approvals"),
  decideSchedulingApproval: (
    kind: string,
    entityId: string,
    approved: boolean,
    actionHash: string
  ) =>
    request<{ id: string; kind: string; status: string }>(
      `/api/v1/scheduling/approvals/${kind}/${entityId}/decide`,
      {
        method: "POST",
        body: JSON.stringify({ approved, action_hash: actionHash }),
      }
    ),
  getSchedulingMetrics: () =>
    request<SchedulingMetricsData>("/api/v1/scheduling/metrics"),

  getInsights: () => request<InsightsData>("/api/v1/insights"),
  captureWorkActivity: (payload: {
    summary: string;
    project_ref?: string;
    outcome?: string;
    blocker?: string | null;
    capture_method?: string;
  }) =>
    request<{
      activity: WorkActivityItem;
      source_event_id: string;
      blocker_created_id: string | null;
    }>("/api/v1/work-activities", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  listWorkActivities: () => request<WorkActivityItem[]>("/api/v1/work-activities"),
  updateWorkActivity: (
    id: string,
    patch: { verification_status?: string; project_ref?: string; outcome?: string; summary?: string }
  ) =>
    request<WorkActivityItem>(`/api/v1/work-activities/${id}`, {
      method: "PATCH",
      body: JSON.stringify(patch),
    }),
  listWorkBlockers: () => request<WorkBlockerItem[]>("/api/v1/blockers"),
  updateWorkBlocker: (
    id: string,
    patch: { owner?: string; eta?: string; cause?: string; status?: string }
  ) =>
    request<WorkBlockerItem>(`/api/v1/blockers/${id}`, {
      method: "PATCH",
      body: JSON.stringify(patch),
    }),
  listRankedInsights: () => request<ProactiveInsightItem[]>("/api/v1/insights/ranked"),
  feedbackInsight: (id: string, action: "accept" | "dismiss" | "snooze" | "mark_incorrect") =>
    request<ProactiveInsightItem>(`/api/v1/insights/${id}/feedback`, {
      method: "POST",
      body: JSON.stringify({ action }),
    }),
  listClaims: () => request<AchievementClaimItem[]>("/api/v1/claims"),
  createClaim: (payload: {
    title: string;
    claim_text: string;
    claim_type?: string;
    project_ref?: string;
    evidence_ids?: string[];
    impact_metric?: Record<string, unknown>;
  }) =>
    request<AchievementClaimItem>("/api/v1/claims", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  updateClaim: (
    id: string,
    patch: { claim_text?: string; verification_status?: string; impact_metric?: Record<string, unknown> }
  ) =>
    request<AchievementClaimItem>(`/api/v1/claims/${id}`, {
      method: "PATCH",
      body: JSON.stringify(patch),
    }),
  listWorkReports: () => request<WorkReportItem[]>("/api/v1/reports"),
  generateWeeklyReport: (timezone = "Asia/Kolkata") =>
    request<WorkReportItem>("/api/v1/reports/weekly/generate", {
      method: "POST",
      body: JSON.stringify({ report_type: "weekly", timezone }),
    }),
  generateAppraisalReport: (reportType: "quarterly" | "annual" = "quarterly", timezone = "Asia/Kolkata") =>
    request<WorkReportItem>("/api/v1/reports/appraisal/generate", {
      method: "POST",
      body: JSON.stringify({ report_type: reportType, timezone }),
    }),
  confirmWorkReport: (id: string) =>
    request<WorkReportItem>(`/api/v1/reports/${id}/confirm`, { method: "POST" }),
  downloadWorkReportDocx: async (reportId: string, filename = "mira-report.docx") => {
    const token = getStoredToken();
    const res = await fetch(`${API_URL}/api/v1/reports/${reportId}/export-docx`, {
      headers: token ? { Authorization: `Bearer ${token}` } : {},
    });
    if (!res.ok) throw new Error(`DOCX export failed (${res.status})`);
    const blob = await res.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    a.remove();
    URL.revokeObjectURL(url);
  },

  getVoicePreferences: () => request<VoicePreference>("/api/v1/preferences/voice"),
  updateVoicePreferences: (patch: Partial<VoicePreference>) =>
    request<VoicePreference>("/api/v1/preferences/voice", {
      method: "PATCH",
      body: JSON.stringify(patch),
    }),
  getVoiceHealth: () => request<VoiceHealth>("/api/v1/voice/health"),
  transcribeVoice: (audioBlob: Blob, languageHint?: string) => {
    const form = new FormData();
    form.append("file", audioBlob, "voice.webm");
    const qs = languageHint ? `?language_hint=${encodeURIComponent(languageHint)}` : "";
    return request<{
      text_raw: string;
      text_normalized: string;
      detected_language: string;
      response_language: string;
      confidence: number;
      model_id: string;
      latency_ms: number;
      raw_audio_retained: boolean;
    }>(`/api/v1/voice/transcribe${qs}`, {
      method: "POST",
      body: form,
    });
  },
  getConsents: () => request<ConsentItem[]>("/api/v1/privacy/consent"),
  setConsent: (purpose: string, granted: boolean) =>
    request<ConsentItem>("/api/v1/privacy/consent", {
      method: "PUT",
      body: JSON.stringify({ purpose, granted }),
    }),
  exportPrivacyData: () =>
    request<Record<string, unknown>>("/api/v1/privacy/export", {
      method: "POST",
    }),
  deletePrivacyData: (
    scope: "conversations_and_memory" | "all" = "conversations_and_memory"
  ) =>
    request<{ deleted: boolean; scope: string; timestamp: string }>(
      "/api/v1/privacy/delete",
      {
        method: "POST",
        body: JSON.stringify({ scope }),
      }
    ),

  // Desktop Perception, Native Control & Browser Extension Active-Tab Bridge
  getShellState: () =>
    request<{
      ok: boolean;
      backend: string;
      emergency_stopped: boolean;
      emergency_stop_reason: string;
      pending_approvals: number;
      overlay_state: string;
      shell_offline_safe: boolean;
    }>("/api/v1/shell/state"),
  getDesktopCapabilities: () => request<DesktopCapabilitiesInfo>("/api/v1/desktop/capabilities"),
  listDesktopWindows: () => request<DesktopWindowInfo[]>("/api/v1/desktop/windows"),
  getDesktopActiveWindow: () =>
    request<{ ok: boolean; window?: DesktopWindowInfo; error_code?: string; message?: string }>(
      "/api/v1/desktop/active-window"
    ),
  captureDesktopScreen: (windowTitle?: string) =>
    request<{
      ok: boolean;
      width?: number;
      height?: number;
      image_base64_png?: string;
      error_code?: string;
      message?: string;
    }>("/api/v1/desktop/capture", {
      method: "POST",
      body: JSON.stringify({ window_title: windowTitle || null }),
    }),
  inspectDesktopControls: (windowTitle?: string) =>
    request<{
      ok: boolean;
      window?: DesktopWindowInfo;
      controls: DesktopControlTarget[];
      error_code?: string;
      message?: string;
    }>("/api/v1/desktop/inspect", {
      method: "POST",
      body: JSON.stringify({ window_title: windowTitle || null }),
    }),
  findDesktopControl: (name: string, role?: string, windowTitle?: string) =>
    request<{
      ok: boolean;
      window?: DesktopWindowInfo;
      target?: DesktopControlTarget;
      source?: string;
      error_code?: string;
      message?: string;
    }>("/api/v1/desktop/find-control", {
      method: "POST",
      body: JSON.stringify({ name, role: role || null, window_title: windowTitle || null }),
    }),
  proposeDesktopAction: (payload: {
    action: string;
    window_title: string;
    process_name?: string;
    target_name?: string;
    target_role?: string;
    target_source?: string;
    bounds?: number[];
    value?: string;
  }) =>
    request<DesktopActionApprovalItem>("/api/v1/desktop/actions", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  listDesktopApprovals: () => request<DesktopActionApprovalItem[]>("/api/v1/desktop/approvals"),
  decideDesktopApproval: (approvalId: string, approved: boolean, actionFingerprint: string) =>
    request<DesktopActionApprovalItem>(`/api/v1/desktop/approvals/${approvalId}/decide`, {
      method: "POST",
      body: JSON.stringify({ approved, action_fingerprint: actionFingerprint }),
    }),
  emergencyStopDesktop: (reason = "User clicked Emergency Stop") =>
    request<{ emergency_stopped: boolean; reason: string }>(
      `/api/v1/desktop/emergency-stop?reason=${encodeURIComponent(reason)}`,
      { method: "POST" }
    ),
  resumeDesktopAutomation: () =>
    request<{ emergency_stopped: boolean; reason: string }>("/api/v1/desktop/resume", {
      method: "POST",
    }),
  listDesktopAudit: () => request<DesktopAuditEventItem[]>("/api/v1/desktop/audit"),
  getExtensionActiveTab: () =>
    request<ExtensionActiveTabItem | null>("/api/v1/automation/extension/active-tab"),
  getExtensionSyncedTabs: () =>
    request<{ active_snapshot: ExtensionActiveTabItem | null; tabs: ExtensionTabEntry[] }>(
      "/api/v1/automation/extension/tabs"
    ),
  enqueueExtensionCommand: (command_type: string, payload: Record<string, unknown>) =>
    request<ExtensionCommandItem>("/api/v1/automation/extension/commands", {
      method: "POST",
      body: JSON.stringify({ command_type, payload }),
    }),
  ocrDesktopScreen: (windowTitle?: string) =>
    request<{
      ok: boolean;
      text: string;
      lines: { text: string; bounds: number[]; source: string }[];
      source?: string;
      error_code?: string;
      message?: string;
    }>("/api/v1/desktop/ocr", {
      method: "POST",
      body: JSON.stringify({ window_title: windowTitle || null }),
    }),
  switchDesktopWindow: (windowTitle: string) =>
    request<{ ok: boolean; window?: DesktopWindowInfo; error_code?: string; message?: string }>(
      "/api/v1/desktop/switch-window",
      {
        method: "POST",
        body: JSON.stringify({ window_title: windowTitle }),
      }
    ),
  openDesktopApp: (appName: string) =>
    request<{
      ok: boolean;
      policy_decision?: string;
      approval?: DesktopActionApprovalItem;
      error_code?: string;
      message?: string;
    }>("/api/v1/desktop/open-app", {
      method: "POST",
      body: JSON.stringify({ app_name: appName }),
    }),

  captureItems: (rawText: string, scope?: string) =>
    request<{
      capture_id: string;
      created_tasks: TaskItem[];
      created_notes: NoteItem[];
      clarifications: string[];
    }>("/api/v1/captures", {
      method: "POST",
      body: JSON.stringify({ raw_text: rawText, channel: "ui", scope: scope || null }),
    }),
  listNotes: (scope?: string) =>
    request<NoteItem[]>(
      scope ? `/api/v1/notes?scope=${encodeURIComponent(scope)}` : "/api/v1/notes"
    ),
  createNote: (body: string, scope = "PERSONAL", title = "") =>
    request<NoteItem>("/api/v1/notes", {
      method: "POST",
      body: JSON.stringify({ body, scope, title }),
    }),
  convertNoteToTasks: (noteId: string) =>
    request<TaskItem[]>(`/api/v1/notes/${noteId}/to-tasks`, { method: "POST" }),
  changeTaskScope: (taskId: string, scope: string) =>
    request<TaskItem>(`/api/v1/tasks/${taskId}/scope`, {
      method: "POST",
      body: JSON.stringify({ scope }),
    }),
  generatePlan: (scope?: string, workStartHour = 9, workEndHour = 18) =>
    request<DailyPlanItem>("/api/v1/plans/generate", {
      method: "POST",
      body: JSON.stringify({
        scope: scope || null,
        work_start_hour: workStartHour,
        work_end_hour: workEndHour,
      }),
    }),
  getTodayPlan: () => request<DailyPlanItem | null>("/api/v1/plans/today"),
  acceptPlan: (planId: string) =>
    request<DailyPlanItem>(`/api/v1/plans/${planId}/accept`, { method: "POST" }),
  toggleBlockLock: (blockId: string, locked: boolean) =>
    request<PlanBlockItem>(`/api/v1/plans/blocks/${blockId}/lock`, {
      method: "POST",
      body: JSON.stringify({ locked }),
    }),
  startFocus: (title: string, scope = "PERSONAL", taskId?: string) =>
    request<FocusSessionItem>("/api/v1/focus/start", {
      method: "POST",
      body: JSON.stringify({ title, scope, task_id: taskId ?? null }),
    }),
  stopFocus: (sessionId: string) =>
    request<FocusSessionItem>(`/api/v1/focus/${sessionId}/stop`, {
      method: "POST",
    }),
  getDailyReport: (scope?: string) =>
    request<DailyReport>(
      scope ? `/api/v1/reports/daily?scope=${encodeURIComponent(scope)}` : "/api/v1/reports/daily"
    ),
  listIntegrations: () =>
    request<IntegrationConnection[]>("/api/v1/integrations/connections"),
  startGoogleOAuth: (accountHint = "") =>
    request<{ configured: boolean; auth_url: string | null; message: string }>(
      `/api/v1/integrations/google/oauth/start?account_hint=${encodeURIComponent(accountHint)}`,
      { method: "POST" }
    ),
  connectGoogleLocal: (accountEmail: string, icsUrl?: string) =>
    request<IntegrationConnection>("/api/v1/integrations/google/connect-local", {
      method: "POST",
      body: JSON.stringify({ account_email: accountEmail, ics_url: icsUrl || null }),
    }),
  syncGoogle: () =>
    request<{
      connected: boolean;
      account_email?: string;
      events: { summary: string; start: string; end: string }[];
      source: string;
    }>("/api/v1/integrations/google/sync", { method: "POST" }),
  getGmailDigest: () =>
    request<{
      connected: boolean;
      account_email?: string;
      messages: { id: string; subject: string; from: string; snippet: string }[];
      note?: string;
    }>("/api/v1/integrations/google/gmail/digest"),
  listMcpTools: () => request<MCPToolInfo[]>("/api/v1/integrations/mcp/tools"),
  callMcpTool: (toolName: string, args: Record<string, unknown> = {}) =>
    request<{ tool_name: string; result: unknown }>("/api/v1/integrations/mcp/call", {
      method: "POST",
      body: JSON.stringify({ tool_name: toolName, arguments: args }),
    }),

  getCandidateProfile: () =>
    request<CandidateProfileData>("/api/v1/candidates/me/profile"),
  patchCandidateProfile: (patch: {
    display_name?: string;
    headline?: string;
    summary?: string;
    target_roles?: string[];
  }) =>
    request<CandidateProfileData>("/api/v1/candidates/me/profile", {
      method: "PATCH",
      body: JSON.stringify(patch),
    }),
  listCareerResumes: () =>
    request<ResumeVersionItem[]>("/api/v1/career/resumes"),
  uploadCareerResume: (file: File, title?: string) => {
    const form = new FormData();
    form.append("file", file);
    const qs = title ? `?title=${encodeURIComponent(title)}` : "";
    return request<{ resume_version: ResumeVersionItem; audit: ResumeAuditReport }>(
      `/api/v1/career/resumes/upload${qs}`,
      { method: "POST", body: form }
    );
  },
  importResumeText: (rawText: string, filename = "resume.txt", title?: string) =>
    request<{ resume_version: ResumeVersionItem; audit: ResumeAuditReport }>(
      "/api/v1/career/resumes/import-text",
      {
        method: "POST",
        body: JSON.stringify({ raw_text: rawText, filename, title }),
      }
    ),
  analyseResume: (resumeId: string) =>
    request<{ resume_version: ResumeVersionItem; audit: ResumeAuditReport }>(
      `/api/v1/career/resumes/${resumeId}/analyse`,
      { method: "POST" }
    ),
  listJobDescriptions: () =>
    request<JDItem[]>("/api/v1/career/job-descriptions"),
  createJobDescription: (payload: {
    company?: string;
    role: string;
    location?: string;
    seniority?: string;
    raw_text: string;
  }) =>
    request<JDItem>("/api/v1/career/job-descriptions", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  matchResumeToJd: (resumeVersionId: string, jdId: string) =>
    request<MatchAssessmentItem>("/api/v1/career/matches", {
      method: "POST",
      body: JSON.stringify({ resume_version_id: resumeVersionId, jd_id: jdId }),
    }),
  listResumeChanges: (resumeId: string) =>
    request<ResumeChangeItem[]>(`/api/v1/career/resumes/${resumeId}/changes`),
  proposeResumeTailoring: (resumeId: string, jdId: string) =>
    request<ResumeChangeItem[]>(`/api/v1/career/resumes/${resumeId}/tailor`, {
      method: "POST",
      body: JSON.stringify({ jd_id: jdId }),
    }),
  decideResumeChange: (changeId: string, approved: boolean) =>
    request<ResumeChangeItem>(`/api/v1/career/changes/${changeId}/decide`, {
      method: "POST",
      body: JSON.stringify({ approved }),
    }),
  downloadTailoredDocx: async (resumeId: string): Promise<Blob> => {
    const token = getStoredToken();
    const res = await fetch(`${API_URL}/api/v1/career/resumes/${resumeId}/export-docx`, {
      headers: token ? { Authorization: `Bearer ${token}` } : {},
    });
    if (!res.ok) {
      throw new Error(`Export failed (${res.status})`);
    }
    return res.blob();
  },
  runCompanyPrep: (payload: {
    company: string;
    role: string;
    jd_text?: string;
  }) =>
    request<CompanyPrepReport>("/api/v1/career/company-prep", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
};
