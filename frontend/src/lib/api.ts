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
  created_at: string;
  updated_at: string;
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
  status: "pending" | "completed";
  priority: string;
  created_at: string;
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
}

export interface InterviewQuestion {
  id: string;
  order_index: number;
  question_text: string;
  expected_focus: string | null;
  answer: InterviewAnswer | null;
}

export interface InterviewSession {
  id: string;
  topic: string;
  difficulty: string;
  status: string;
  overall_score: number | null;
  feedback_summary: string | null;
  created_at: string;
  questions: InterviewQuestion[];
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

  listMemories: () => request<MemoryItem[]>("/api/v1/memories"),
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
  startInterview: (topic: string, difficulty = "intermediate", numQuestions = 3) =>
    request<InterviewSession>("/api/v1/interviews", {
      method: "POST",
      body: JSON.stringify({ topic, difficulty, num_questions: numQuestions }),
    }),
  answerInterview: (interviewId: string, questionId: string, answer: string) =>
    request<InterviewSession>(`/api/v1/interviews/${interviewId}/answer`, {
      method: "POST",
      body: JSON.stringify({ question_id: questionId, answer }),
    }),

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

  listReminders: () => request<ReminderItem[]>("/api/v1/reminders"),
  createReminder: (title: string, dueAt: string, recurrence = "once") =>
    request<ReminderItem>("/api/v1/reminders", {
      method: "POST",
      body: JSON.stringify({ title, due_at: dueAt, recurrence }),
    }),
  completeReminder: (id: string) =>
    request<ReminderItem>(`/api/v1/reminders/${id}/complete`, { method: "POST" }),

  getInsights: () => request<InsightsData>("/api/v1/insights"),
};
