"use client";

import { FormEvent, useCallback, useEffect, useState } from "react";
import {
  BookOpen,
  Bot,
  CheckCircle2,
  FileText,
  GraduationCap,
  Lock,
  ShieldAlert,
  Upload,
} from "lucide-react";
import {
  AutomationLogItem,
  DocumentItem,
  InterviewSession,
  LearningGoal,
  MeetingItem,
  miraApi,
  setStoredToken,
  UserProfile,
} from "@/lib/api";

export function InterviewsView() {
  const [sessions, setSessions] = useState<InterviewSession[]>([]);
  const [topic, setTopic] = useState("Databricks Data Engineering");
  const [difficulty, setDifficulty] = useState("intermediate");
  const [answers, setAnswers] = useState<Record<string, string>>({});

  const load = useCallback(async () => {
    setSessions(await miraApi.listInterviews());
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  const handleStart = async (e: FormEvent) => {
    e.preventDefault();
    if (!topic.trim()) return;
    await miraApi.startInterview(topic.trim(), difficulty, 3);
    await load();
  };

  const handleSubmitAnswer = async (interviewId: string, questionId: string) => {
    const ans = answers[questionId]?.trim();
    if (!ans) return;
    await miraApi.answerInterview(interviewId, questionId, ans);
    await load();
  };

  return (
    <div className="space-y-6">
      <section className="rounded-xl glass-panel p-5 space-y-4">
        <h2 className="text-base font-semibold text-white flex items-center gap-2">
          <GraduationCap className="h-4 w-4 text-sky-400" />
          AI Mock Interview Studio
        </h2>
        <form onSubmit={handleStart} className="flex flex-wrap gap-2">
          <input
            type="text"
            value={topic}
            onChange={(e) => setTopic(e.target.value)}
            placeholder="Topic (e.g. Databricks, Python, FastAPI)..."
            className="flex-1 min-w-[220px] rounded-lg border border-zinc-700 bg-[#0c0c0f] px-3 py-2 text-xs text-white"
          />
          <select
            value={difficulty}
            onChange={(e) => setDifficulty(e.target.value)}
            className="rounded-lg border border-zinc-700 bg-[#0c0c0f] px-3 py-2 text-xs text-zinc-200"
          >
            <option value="beginner">beginner</option>
            <option value="intermediate">intermediate</option>
            <option value="advanced">advanced</option>
          </select>
          <button
            type="submit"
            className="rounded-lg glass-btn-primary px-3.5 py-2 text-xs font-medium text-white"
          >
            Start Mock Interview
          </button>
        </form>
      </section>

      <div className="space-y-4">
        {sessions.map((session) => (
          <div
            key={session.id}
            className="rounded-xl glass-panel p-5 space-y-4"
          >
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <h3 className="text-sm font-semibold text-white">
                  {session.topic} ({session.difficulty})
                </h3>
                {session.feedback_summary && (
                  <p className="text-xs text-emerald-300 mt-0.5">{session.feedback_summary}</p>
                )}
              </div>
              <span className="text-xs rounded-full bg-zinc-800 px-2.5 py-1 text-zinc-200">
                Score: {session.overall_score ?? "Pending"}/10 · {session.status}
              </span>
            </div>

            <div className="space-y-3">
              {session.questions.map((q) => (
                <div
                  key={q.id}
                  className="rounded-xl glass-well p-3.5 space-y-2 text-xs"
                >
                  <p className="font-medium text-zinc-100">
                    Q{q.order_index}: {q.question_text}
                  </p>
                  {q.answer ? (
                    <div className="space-y-1 rounded-lg bg-zinc-900 p-2.5 text-zinc-300">
                      <p>
                        <strong className="text-sky-400">Your Answer:</strong>{" "}
                        {q.answer.user_answer}
                      </p>
                      <p>
                        <strong className="text-emerald-300">Score:</strong> {q.answer.score}/10 —{" "}
                        {q.answer.evaluation}
                      </p>
                      <p className="text-zinc-400">
                        Strengths: {q.answer.strengths} | Improvements: {q.answer.improvements}
                      </p>
                    </div>
                  ) : (
                    <div className="flex gap-2">
                      <input
                        type="text"
                        value={answers[q.id] || ""}
                        onChange={(e) =>
                          setAnswers((prev) => ({ ...prev, [q.id]: e.target.value }))
                        }
                        placeholder="Type your answer for evaluation..."
                        className="flex-1 rounded border border-zinc-700 bg-zinc-900 px-2.5 py-1.5 text-white"
                      />
                      <button
                        type="button"
                        onClick={() => void handleSubmitAnswer(session.id, q.id)}
                        className="rounded bg-sky-500 px-3 py-1.5 text-white"
                      >
                        Evaluate
                      </button>
                    </div>
                  )}
                </div>
              ))}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}

export function LearningView() {
  const [goals, setGoals] = useState<LearningGoal[]>([]);
  const [topic, setTopic] = useState("");
  const [days, setDays] = useState(30);
  const [notes, setNotes] = useState<Record<string, string>>({});

  const load = useCallback(async () => {
    setGoals(await miraApi.listLearningGoals());
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  const handleCreate = async (e: FormEvent) => {
    e.preventDefault();
    if (!topic.trim()) return;
    await miraApi.createLearningGoal(topic.trim(), days);
    setTopic("");
    await load();
  };

  const handleProgress = async (goalId: string) => {
    const note = notes[goalId]?.trim() || "Completed daily study session";
    await miraApi.logLearningProgress(goalId, note, 30, 15);
    setNotes((prev) => ({ ...prev, [goalId]: "" }));
    await load();
  };

  return (
    <div className="space-y-6">
      <section className="rounded-xl glass-panel p-5 space-y-4">
        <h2 className="text-base font-semibold text-white flex items-center gap-2">
          <BookOpen className="h-4 w-4 text-emerald-400" />
          Personalized Learning Roadmaps
        </h2>
        <form onSubmit={handleCreate} className="flex flex-wrap gap-2">
          <input
            type="text"
            value={topic}
            onChange={(e) => setTopic(e.target.value)}
            placeholder="Skill or topic (e.g. Unity Catalog, System Design)..."
            className="flex-1 min-w-[220px] rounded-lg border border-zinc-700 bg-[#0c0c0f] px-3 py-2 text-xs text-white"
          />
          <input
            type="number"
            min={7}
            max={180}
            value={days}
            onChange={(e) => setDays(Number(e.target.value))}
            className="w-24 rounded-lg border border-zinc-700 bg-[#0c0c0f] px-3 py-2 text-xs text-white"
          />
          <button
            type="submit"
            className="rounded-lg glass-btn-primary px-3.5 py-2 text-xs font-medium text-white"
          >
            Generate Roadmap
          </button>
        </form>
      </section>

      <div className="space-y-4">
        {goals.map((g) => (
          <div
            key={g.id}
            className="rounded-xl glass-panel p-5 space-y-3"
          >
            <div className="flex items-center justify-between">
              <h3 className="text-sm font-semibold text-white">
                {g.topic} ({g.target_days} days)
              </h3>
              <span className="text-xs font-medium text-emerald-300">
                {g.progress_percent}% complete
              </span>
            </div>
            <div className="h-2 rounded-full bg-zinc-800 overflow-hidden">
              <div
                className="h-full bg-gradient-to-r from-blue-500 to-emerald-400"
                style={{ width: `${g.progress_percent}%` }}
              />
            </div>
            {g.roadmap_markdown && (
              <pre className="whitespace-pre-wrap text-xs text-zinc-300 bg-[#0c0c0f] rounded-xl p-3 border border-zinc-800">
                {g.roadmap_markdown}
              </pre>
            )}
            <div className="flex gap-2">
              <input
                type="text"
                value={notes[g.id] || ""}
                onChange={(e) =>
                  setNotes((prev) => ({ ...prev, [g.id]: e.target.value }))
                }
                placeholder="Log today's learning milestone (+15%)..."
                className="flex-1 rounded-lg border border-zinc-700 bg-[#0c0c0f] px-3 py-1.5 text-xs text-white"
              />
              <button
                type="button"
                onClick={() => void handleProgress(g.id)}
                className="rounded-lg bg-zinc-800 hover:bg-zinc-700 px-3 py-1.5 text-xs text-white"
              >
                Log Progress
              </button>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}

export function MeetingsDocsView() {
  const [docs, setDocs] = useState<DocumentItem[]>([]);
  const [meetings, setMeetings] = useState<MeetingItem[]>([]);
  const [docSearch, setDocSearch] = useState("");
  const [meetingTitle, setMeetingTitle] = useState("");
  const [transcript, setTranscript] = useState("");

  const load = useCallback(async () => {
    const [d, m] = await Promise.all([
      miraApi.listDocuments(),
      miraApi.listMeetings(),
    ]);
    setDocs(d);
    setMeetings(m);
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  const handleUpload = async (file: File | undefined) => {
    if (!file) return;
    await miraApi.uploadDocument(file);
    await load();
  };

  const handleSearchDocs = async (e: FormEvent) => {
    e.preventDefault();
    setDocs(await miraApi.searchDocuments(docSearch));
  };

  const handleCreateMeeting = async (e: FormEvent) => {
    e.preventDefault();
    if (!meetingTitle.trim() || !transcript.trim()) return;
    await miraApi.createMeeting(meetingTitle.trim(), transcript.trim());
    setMeetingTitle("");
    setTranscript("");
    await load();
  };

  return (
    <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
      <section className="lg:col-span-6 rounded-xl glass-panel p-5 space-y-4">
        <div className="flex items-center justify-between">
          <h2 className="text-base font-semibold text-white flex items-center gap-2">
            <FileText className="h-4 w-4 text-sky-400" />
            Documents (PDF / DOCX / TXT)
          </h2>
          <label className="cursor-pointer inline-flex items-center gap-1.5 rounded-lg glass-btn-primary px-3 py-1.5 text-xs font-medium text-white">
            <Upload className="h-3.5 w-3.5" />
            Upload
            <input
              type="file"
              accept=".pdf,.docx,.txt,.md"
              className="hidden"
              onChange={(e) => void handleUpload(e.target.files?.[0])}
            />
          </label>
        </div>

        <form onSubmit={handleSearchDocs} className="flex gap-2">
          <input
            type="text"
            value={docSearch}
            onChange={(e) => setDocSearch(e.target.value)}
            placeholder="Search indexed documents..."
            className="flex-1 rounded-lg border border-zinc-700 bg-[#0c0c0f] px-3 py-1.5 text-xs text-white"
          />
          <button
            type="submit"
            className="rounded-lg bg-zinc-800 px-3 py-1.5 text-xs text-white"
          >
            Search
          </button>
        </form>

        <div className="space-y-3 max-h-96 overflow-y-auto">
          {docs.map((d) => (
            <div
              key={d.id}
              className="rounded-xl glass-well p-3 space-y-1 text-xs"
            >
              <p className="font-semibold text-white">{d.filename}</p>
              <p className="text-zinc-300">{d.summary}</p>
            </div>
          ))}
        </div>
      </section>

      <section className="lg:col-span-6 rounded-xl glass-panel p-5 space-y-4">
        <h2 className="text-base font-semibold text-white">
          Meeting Intelligence
        </h2>
        <form onSubmit={handleCreateMeeting} className="space-y-2">
          <input
            type="text"
            value={meetingTitle}
            onChange={(e) => setMeetingTitle(e.target.value)}
            placeholder="Meeting title..."
            className="w-full rounded-lg border border-zinc-700 bg-[#0c0c0f] px-3 py-2 text-xs text-white"
          />
          <textarea
            rows={3}
            value={transcript}
            onChange={(e) => setTranscript(e.target.value)}
            placeholder="Paste meeting notes or transcript (include decisions / action items)..."
            className="w-full rounded-lg border border-zinc-700 bg-[#0c0c0f] px-3 py-2 text-xs text-white"
          />
          <button
            type="submit"
            className="rounded-lg glass-btn-primary px-3.5 py-2 text-xs font-medium text-white"
          >
            Analyze Meeting
          </button>
        </form>

        <div className="space-y-3 max-h-80 overflow-y-auto">
          {meetings.map((m) => (
            <div
              key={m.id}
              className="rounded-xl glass-well p-3 space-y-2 text-xs"
            >
              <p className="font-semibold text-white">{m.title}</p>
              <p className="text-zinc-300">{m.summary}</p>
              {m.decisions && (
                <p className="text-sky-400">Decisions: {m.decisions}</p>
              )}
              <ul className="space-y-1">
                {m.action_items.map((item) => (
                  <li key={item.id}>
                    <button
                      type="button"
                      onClick={() =>
                        void miraApi
                          .toggleMeetingAction(m.id, item.id)
                          .then(() => load())
                      }
                      className="flex items-center gap-1.5 text-left text-zinc-300"
                    >
                      <CheckCircle2
                        className={`h-3.5 w-3.5 ${
                          item.completed ? "text-emerald-400" : "text-zinc-600"
                        }`}
                      />
                      <span className={item.completed ? "line-through text-zinc-500" : ""}>
                        {item.description}
                      </span>
                    </button>
                  </li>
                ))}
              </ul>
            </div>
          ))}
        </div>
      </section>
    </div>
  );
}

export function AutomationView() {
  const [logs, setLogs] = useState<AutomationLogItem[]>([]);
  const [action, setAction] = useState("navigate");
  const [targetUrl, setTargetUrl] = useState("https://example.com");

  const load = useCallback(async () => {
    setLogs(await miraApi.listAutomationLogs());
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  const handleRun = async (e: FormEvent) => {
    e.preventDefault();
    await miraApi.executeAutomation(action, targetUrl);
    await load();
  };

  return (
    <section className="rounded-xl glass-panel p-5 space-y-4">
      <h2 className="text-base font-semibold text-white flex items-center gap-2">
        <Bot className="h-4 w-4 text-sky-400" />
        Playwright Browser Automation &amp; Confirmation Gate
      </h2>

      <form onSubmit={handleRun} className="flex flex-wrap gap-2">
        <select
          value={action}
          onChange={(e) => setAction(e.target.value)}
          className="rounded-lg border border-zinc-700 bg-[#0c0c0f] px-3 py-2 text-xs text-zinc-200"
        >
          <option value="navigate">navigate</option>
          <option value="extract_text">extract_text</option>
          <option value="open_tab">open_tab</option>
          <option value="list_tabs">list_tabs</option>
          <option value="submit_form">submit_form (requires confirmation)</option>
        </select>
        <input
          type="text"
          value={targetUrl}
          onChange={(e) => setTargetUrl(e.target.value)}
          placeholder="Target URL (https://...)"
          className="flex-1 min-w-[220px] rounded-lg border border-zinc-700 bg-[#0c0c0f] px-3 py-2 text-xs text-white"
        />
        <button
          type="submit"
          className="rounded-lg glass-btn-primary px-3.5 py-2 text-xs font-medium text-white"
        >
          Execute
        </button>
      </form>

      <div className="space-y-2">
        {logs.map((log) => (
          <div
            key={log.id}
            className="rounded-xl glass-well p-3 text-xs space-y-2"
          >
            <div className="flex items-center justify-between">
              <span className="font-semibold text-white">
                {log.action} {log.target_url ? `→ ${log.target_url}` : ""}
              </span>
              <span className="rounded bg-zinc-800 px-2 py-0.5 text-[11px] text-zinc-300">
                {log.status}
              </span>
            </div>
            {log.result_summary && (
              <p className="text-zinc-400">{log.result_summary}</p>
            )}
            {log.status === "pending_confirmation" && (
              <div className="flex items-center gap-2 pt-1">
                <ShieldAlert className="h-4 w-4 text-amber-400" />
                <button
                  type="button"
                  onClick={() =>
                    void miraApi.confirmAutomation(log.id, true).then(() => load())
                  }
                  className="rounded bg-emerald-500/20 text-emerald-300 border border-emerald-500/30 px-2.5 py-1"
                >
                  Approve &amp; Execute
                </button>
                <button
                  type="button"
                  onClick={() =>
                    void miraApi.confirmAutomation(log.id, false).then(() => load())
                  }
                  className="rounded bg-rose-500/20 text-rose-300 border border-rose-500/30 px-2.5 py-1"
                >
                  Reject
                </button>
              </div>
            )}
          </div>
        ))}
      </div>
    </section>
  );
}

export function SettingsAuthView() {
  const [user, setUser] = useState<UserProfile | null>(null);
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [fullName, setFullName] = useState("");
  const [mode, setMode] = useState<"login" | "register">("login");
  const [message, setMessage] = useState<string | null>(null);

  const loadUser = useCallback(async () => {
    try {
      setUser(await miraApi.me());
    } catch {
      setUser(null);
    }
  }, []);

  useEffect(() => {
    void loadUser();
  }, [loadUser]);

  const handleAuth = async (e: FormEvent) => {
    e.preventDefault();
    setMessage(null);
    try {
      const res =
        mode === "register"
          ? await miraApi.register(email, password, fullName || "MIRA User")
          : await miraApi.login(email, password);
      setStoredToken(res.access_token);
      setUser(res.user);
      setMessage(`Signed in as ${res.user.email}`);
    } catch (err) {
      setMessage(err instanceof Error ? err.message : "Authentication failed");
    }
  };

  const handleLogout = () => {
    setStoredToken(null);
    setMessage("Signed out (falling back to local workspace session).");
    void loadUser();
  };

  return (
    <section className="rounded-xl glass-panel p-5 space-y-5 max-w-xl">
      <h2 className="text-base font-semibold text-white flex items-center gap-2">
        <Lock className="h-4 w-4 text-sky-400" />
        Authentication &amp; Account Settings (JWT + Argon2)
      </h2>

      {user && (
        <div className="rounded-xl border border-emerald-500/30 bg-emerald-500/10 p-3.5 text-xs text-emerald-200 flex items-center justify-between">
          <div>
            <p className="font-medium">Active Profile: {user.full_name}</p>
            <p className="text-emerald-200/80">{user.email}</p>
          </div>
          <button
            type="button"
            onClick={handleLogout}
            className="rounded-lg border border-emerald-400/30 px-2.5 py-1 hover:bg-emerald-500/20"
          >
            Sign Out
          </button>
        </div>
      )}

      <div className="flex gap-2 text-xs">
        <button
          type="button"
          onClick={() => setMode("login")}
          className={`rounded-lg px-3 py-1.5 ${
            mode === "login"
              ? "bg-sky-500 text-white"
              : "bg-zinc-800 text-zinc-300"
          }`}
        >
          Login
        </button>
        <button
          type="button"
          onClick={() => setMode("register")}
          className={`rounded-lg px-3 py-1.5 ${
            mode === "register"
              ? "bg-sky-500 text-white"
              : "bg-zinc-800 text-zinc-300"
          }`}
        >
          Register
        </button>
      </div>

      <form onSubmit={handleAuth} className="space-y-3">
        {mode === "register" && (
          <input
            type="text"
            value={fullName}
            onChange={(e) => setFullName(e.target.value)}
            placeholder="Full name"
            className="w-full rounded-lg border border-zinc-700 bg-[#0c0c0f] px-3 py-2 text-xs text-white"
          />
        )}
        <input
          type="email"
          required
          value={email}
          onChange={(e) => setEmail(e.target.value)}
          placeholder="Email address"
          className="w-full rounded-lg border border-zinc-700 bg-[#0c0c0f] px-3 py-2 text-xs text-white"
        />
        <input
          type="password"
          required
          value={password}
          onChange={(e) => setPassword(e.target.value)}
          placeholder="Password (min 6 chars)"
          className="w-full rounded-lg border border-zinc-700 bg-[#0c0c0f] px-3 py-2 text-xs text-white"
        />
        <button
          type="submit"
          className="rounded-lg glass-btn-primary px-4 py-2 text-xs font-medium text-white"
        >
          {mode === "register" ? "Create Account" : "Sign In"}
        </button>
      </form>

      {message && <p className="text-xs text-sky-400">{message}</p>}
    </section>
  );
}
