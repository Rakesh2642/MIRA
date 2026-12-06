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
  minutes_spent: number;
  progress_delta: number;
  created_at: string;
}

export interface LearningGoal {
  id: string;
  topic: string;
  target_days: number;
  roadmap_markdown: string | null;
  progress_percent: number;
  status: string;
  created_at: string;
  progress_entries: LearningProgressItem[];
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
  tech_notes: string | null;
  github_repo: string | null;
  status: string;
  created_at: string;
  milestones: ProjectMilestone[];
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
  due_at: string;
  recurrence: string;
  status: string;
  created_at: string;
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
  createTask: (title: string, priority = "medium") =>
    request<TaskItem>("/api/v1/tasks", {
      method: "POST",
      body: JSON.stringify({ title, priority }),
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

  listLearningGoals: () => request<LearningGoal[]>("/api/v1/learning/goals"),
  createLearningGoal: (topic: string, targetDays = 30) =>
    request<LearningGoal>("/api/v1/learning/goals", {
      method: "POST",
      body: JSON.stringify({ topic, target_days: targetDays }),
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

  listProjects: () => request<ProjectItem[]>("/api/v1/projects"),
  createProject: (name: string, description?: string, objectives?: string) =>
    request<ProjectItem>("/api/v1/projects", {
      method: "POST",
      body: JSON.stringify({ name, description, objectives }),
    }),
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

  listReminders: (activeOnly = false) =>
    request<ReminderItem[]>(
      activeOnly ? "/api/v1/reminders?active_only=true" : "/api/v1/reminders"
    ),
  listDueReminders: () => request<ReminderItem[]>("/api/v1/reminders/due"),
  createReminder: (title: string, dueAt: string, recurrence = "once") =>
    request<ReminderItem>("/api/v1/reminders", {
      method: "POST",
      body: JSON.stringify({ title, due_at: dueAt, recurrence }),
    }),
  completeReminder: (id: string) =>
    request<ReminderItem>(`/api/v1/reminders/${id}/complete`, { method: "POST" }),
  deleteReminder: (id: string) =>
    request<{ deleted: boolean }>(`/api/v1/reminders/${id}`, { method: "DELETE" }),

  getInsights: () => request<InsightsData>("/api/v1/insights"),

  getVoicePreferences: () => request<VoicePreference>("/api/v1/preferences/voice"),
  updateVoicePreferences: (patch: Partial<VoicePreference>) =>
    request<VoicePreference>("/api/v1/preferences/voice", {
      method: "PATCH",
      body: JSON.stringify(patch),
    }),
  getVoiceHealth: () => request<VoiceHealth>("/api/v1/voice/health"),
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
