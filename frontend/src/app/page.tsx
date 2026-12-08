"use client";

import { FormEvent, useCallback, useEffect, useRef, useState } from "react";
import {
  ArrowUpRight,
  Bell,
  Brain,
  CheckCircle2,
  Clock,
  FileText,
  Globe,
  Laptop,
  Menu,
  Mic,
  MicOff,
  Radio,
  RefreshCw,
  Search,
  Smartphone,
  Sparkles,
  Trash2,
  Volume2,
  X,
} from "lucide-react";
import { ChatPanel } from "@/components/ChatPanel";
import {
  HeroCardVisual,
  MascotMood,
  MiraLogoMark,
  MiraMascot,
} from "@/components/MiraMascot";
import { NAV_ITEMS, SidebarNav } from "@/components/SidebarNav";
import { VoicePanel } from "@/components/VoicePanel";
import { AgentPopup, AgentSessionProvider } from "@/components/agents-ui";
import {
  AutomationView,
  InterviewsView,
  LearningView,
  MeetingsDocsView,
  SettingsAuthView,
} from "@/components/views/CareerAndDocsViews";
import { MemoryView } from "@/components/views/MemoryView";
import {
  ActivitiesView,
  InsightsView,
  ProjectsView,
  RemindersView,
} from "@/components/views/ProductivityViews";
import { useWakeWordListener, WakeStatus } from "@/hooks/useWakeWord";
import {
  ActivityItem,
  HealthStatus,
  LearningGoal,
  miraApi,
  ProjectItem,
  ReminderItem,
  TaskItem,
} from "@/lib/api";

type FeedFilter = "all" | "tasks" | "activities" | "reminders";
type TimelineSubTab = "activities" | "projects" | "learning" | "reminders" | "insights";
type SettingsSubTab = "account" | "docs" | "automation";

function formatDuration(totalMinutes: number): string {
  if (totalMinutes < 60) return `${totalMinutes}m`;
  const hrs = Math.floor(totalMinutes / 60);
  const mins = totalMinutes % 60;
  return mins > 0 ? `${hrs}h ${mins}m` : `${hrs}h`;
}

function getGreeting(): string {
  const hr = new Date().getHours();
  if (hr < 12) return "Good morning";
  if (hr < 18) return "Good afternoon";
  return "Good evening";
}

function wakeStatusLabel(status: WakeStatus): string {
  if (status === "standby") return 'Listening for "Hey MIRA"';
  if (status === "listening") return "Heard Wake Word — Listening...";
  if (status === "processing") return "Thinking...";
  if (status === "speaking") return "Speaking reply...";
  return "Background Voice Off";
}

function mascotMoodForWake(status: WakeStatus): MascotMood {
  if (status === "listening") return "listening";
  if (status === "processing") return "thinking";
  if (status === "speaking") return "celebrating";
  return "default";
}

export default function MiraDashboardPage() {
  const [activeSection, setActiveSection] = useState("dashboard");
  const [timelineTab, setTimelineTab] = useState<TimelineSubTab>("activities");
  const [settingsTab, setSettingsTab] = useState<SettingsSubTab>("account");
  const [mobileNavOpen, setMobileNavOpen] = useState(false);

  const [health, setHealth] = useState<HealthStatus | null>(null);
  const [tasks, setTasks] = useState<TaskItem[]>([]);
  const [activities, setActivities] = useState<ActivityItem[]>([]);
  const [reminders, setReminders] = useState<ReminderItem[]>([]);
  const [learningGoals, setLearningGoals] = useState<LearningGoal[]>([]);
  const [projects, setProjects] = useState<ProjectItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [backendError, setBackendError] = useState<string | null>(null);

  const [feedFilter, setFeedFilter] = useState<FeedFilter>("all");
  const [dueReminders, setDueReminders] = useState<ReminderItem[]>([]);
  const [voiceTestInput, setVoiceTestInput] = useState("");
  const [speakReplies, setSpeakReplies] = useState(true);
  const [showProductTour, setShowProductTour] = useState(false);
  const announcedDueIdsRef = useRef<Set<string>>(new Set());

  const announceDueReminders = useCallback(
    (dueList: ReminderItem[]) => {
      for (const rem of dueList) {
        if (announcedDueIdsRef.current.has(rem.id)) continue;
        announcedDueIdsRef.current.add(rem.id);
        if (
          speakReplies &&
          typeof window !== "undefined" &&
          "speechSynthesis" in window
        ) {
          try {
            const utter = new SpeechSynthesisUtterance(
              `Reminder: ${rem.title}`
            );
            utter.rate = 1.02;
            window.speechSynthesis.speak(utter);
          } catch {
            // ignore audio blocked errors
          }
        }
        if (
          typeof window !== "undefined" &&
          "Notification" in window &&
          Notification.permission === "granted"
        ) {
          new Notification("MIRA Reminder", { body: rem.title });
        }
      }
    },
    [speakReplies]
  );

  const refreshAll = useCallback(async () => {
    try {
      const [h, t, a, r, due, lg, p] = await Promise.all([
        miraApi.health(),
        miraApi.listTasks(),
        miraApi.listActivities(true),
        miraApi.listReminders(true),
        miraApi.listDueReminders().catch(() => []),
        miraApi.listLearningGoals(),
        miraApi.listProjects(),
      ]);
      setHealth(h);
      setTasks(t);
      setActivities(a);
      setReminders(r);
      setDueReminders(due);
      announceDueReminders(due);
      setLearningGoals(lg);
      setProjects(p);
      setBackendError(null);
    } catch (err) {
      setBackendError(
        err instanceof Error ? err.message : "Unable to reach MIRA backend."
      );
    } finally {
      setLoading(false);
    }
  }, [announceDueReminders]);

  useEffect(() => {
    void refreshAll();
  }, [refreshAll]);

  useEffect(() => {
    const timer = window.setInterval(() => {
      void miraApi
        .listDueReminders()
        .then((due) => {
          setDueReminders(due);
          announceDueReminders(due);
        })
        .catch(() => undefined);
    }, 10000);
    return () => window.clearInterval(timer);
  }, [announceDueReminders]);

  const handleDismissReminder = async (id: string) => {
    await miraApi.completeReminder(id);
    await refreshAll();
  };

  const handleDeleteReminder = async (id: string) => {
    await miraApi.deleteReminder(id);
    await refreshAll();
  };

  const wake = useWakeWordListener({
    onDataChanged: () => void refreshAll(),
    speakReplies,
  });

  const handleVoicePromptSubmit = async (e: FormEvent) => {
    e.preventDefault();
    const text = voiceTestInput.trim();
    if (!text) return;
    setVoiceTestInput("");
    const stripped = text.replace(/^(?:hey|hi|ok|okay)\s+mira[,:\s]*/i, "").trim();
    await wake.triggerManualCommand(stripped || text);
  };

  const pendingTasks = tasks.filter((t) => t.status === "pending");
  const totalMinutesToday = activities.reduce(
    (sum, a) => sum + a.duration_minutes,
    0
  );
  const upcomingReminders = reminders.filter((r) => r.status !== "completed");
  const currentTitle =
    NAV_ITEMS.find((n) => n.id === activeSection)?.label || "Overview";

  const dbLabel = health?.database_backend.includes("sqlite")
    ? "SQLite"
    : health?.database_backend || "DB";

  const liveInsightText =
    pendingTasks.length > 0
      ? `You have ${pendingTasks.length} pending task${pendingTasks.length === 1 ? "" : "s"} and ${formatDuration(totalMinutesToday)} tracked today. Next up: "${pendingTasks[0].title}".`
      : activities.length > 0
        ? `You logged ${formatDuration(totalMinutesToday)} across ${activities.length} session${activities.length === 1 ? "" : "s"} today. Say "Hey MIRA" anytime to log more or check reminders.`
        : `Say "Hey MIRA, add task review sprint plan" or tap Listen to start capturing hands-free.`;

  const latestLog = wake.logs[0] ?? null;

  return (
    <AgentSessionProvider
      participantName="mira-user"
      onDataChanged={() => void refreshAll()}
    >
      <div className="min-h-screen flex text-[#F7F4FF] pb-16 md:pb-0">
        <SidebarNav
          activeSection={activeSection}
          onSelect={setActiveSection}
          mobileOpen={mobileNavOpen}
          onCloseMobile={() => setMobileNavOpen(false)}
        />

        <div className="flex-1 flex flex-col min-w-0">
          {/* Frosted Glass Top Bar with Global Hey MIRA Wake Pill */}
          <header className="h-16 shrink-0 glass-topbar px-5 lg:px-7 flex items-center justify-between gap-3">
            <div className="flex items-center gap-3">
              <button
                type="button"
                onClick={() => setMobileNavOpen(true)}
                aria-label="Open navigation"
                className="md:hidden rounded-xl glass-btn-secondary p-2"
              >
                <Menu className="h-4 w-4" />
              </button>
              <h1 className="text-lg font-semibold tracking-tight text-[#F7F4FF]">
                {currentTitle}
              </h1>
            </div>

            <div className="flex items-center gap-2 text-xs">
              <button
                type="button"
                onClick={wake.toggleListening}
                className={`inline-flex items-center gap-2 rounded-full px-3.5 py-1.5 font-medium transition-all ${wake.enabled
                  ? "glass-btn-primary"
                  : "glass-btn-secondary text-[#C4B5FD]"
                  }`}
              >
                <span
                  className={`h-2 w-2 rounded-full ${wake.status === "listening" || wake.status === "speaking"
                    ? "bg-[#65D6A6] animate-pulse"
                    : wake.enabled
                      ? "bg-white animate-pulse"
                      : "bg-[#82799F]"
                    }`}
                />
                <span>{wake.enabled ? 'Hey MIRA: Active' : 'Enable "Hey MIRA"'}</span>
              </button>

              <button
                type="button"
                onClick={() => setShowProductTour(true)}
                className="hidden lg:inline-flex items-center gap-1.5 rounded-xl glass-btn-secondary px-3 py-1.5 text-[#C4B5FD]"
              >
                <Sparkles className="h-3.5 w-3.5" />
                <span>About MIRA</span>
              </button>

              <div className="hidden sm:inline-flex items-center gap-2 rounded-xl glass-panel px-3 py-1.5 text-[#B9B0D0]">
                <span
                  className={`h-2 w-2 rounded-full ${health ? "bg-[#65D6A6]" : "bg-[#F28B9A]"
                    }`}
                />
                <span>
                  {health ? "Online" : "Offline"}
                  {health && ` · ${health.gemini_configured ? "Gemini" : "Local"} · ${dbLabel}`}
                </span>
              </div>

              <button
                type="button"
                onClick={() => void refreshAll()}
                aria-label="Refresh dashboard"
                className="inline-flex items-center gap-1.5 rounded-xl glass-btn-secondary px-3 py-1.5"
              >
                <RefreshCw className="h-3.5 w-3.5" />
                <span className="hidden sm:inline">Refresh</span>
              </button>
            </div>
          </header>

          <main className="flex-1 p-5 lg:p-7 overflow-y-auto space-y-6 max-w-6xl w-full mx-auto">
            {backendError && (
              <div className="rounded-2xl border border-[#F28B9A]/40 bg-[#F28B9A]/10 backdrop-blur-xl p-3.5 text-xs text-[#F7F4FF]">
                Backend unreachable: {backendError}. Start FastAPI on{" "}
                <code className="font-mono">http://localhost:8000</code>.
              </div>
            )}

            {dueReminders.length > 0 && (
              <div
                role="alert"
                className="rounded-2xl border border-[#F2C879]/50 bg-[#F2C879]/15 backdrop-blur-xl p-4 space-y-2.5"
              >
                <div className="flex items-center gap-2 text-xs font-semibold text-[#F2C879]">
                  <Bell className="h-4 w-4 animate-bounce" />
                  <span>Due Reminder{dueReminders.length > 1 ? "s" : ""} Now</span>
                </div>
                <div className="space-y-2">
                  {dueReminders.map((rem) => (
                    <div
                      key={rem.id}
                      className="flex flex-wrap items-center justify-between gap-2 rounded-xl glass-well px-3.5 py-2 text-xs"
                    >
                      <div>
                        <span className="font-semibold text-[#F7F4FF]">{rem.title}</span>{" "}
                        <span className="text-[#B9B0D0]">
                          (
                          {new Date(rem.due_at).toLocaleTimeString([], {
                            hour: "2-digit",
                            minute: "2-digit",
                          })}
                          )
                        </span>
                      </div>
                      <div className="flex items-center gap-1.5">
                        <button
                          type="button"
                          onClick={() => void handleDismissReminder(rem.id)}
                          className="rounded-lg glass-btn-primary px-2.5 py-1 text-[11px]"
                        >
                          Done
                        </button>
                        <button
                          type="button"
                          onClick={() => void handleDeleteReminder(rem.id)}
                          aria-label={`Delete reminder ${rem.title}`}
                          className="rounded-lg glass-btn-secondary p-1 text-[#F28B9A]"
                        >
                          <Trash2 className="h-3.5 w-3.5" />
                        </button>
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            )}

            {/* 1. OVERVIEW — PURE READ-ONLY VOICE-FIRST VIEW */}
            {activeSection === "dashboard" && (
              <div className="space-y-6">
                {/* Liquid-Glass Hero Card: Hey MIRA Wake Companion */}
                <section className="rounded-3xl surface-elevated p-6 lg:p-7 space-y-5 relative overflow-hidden">
                  <div className="flex flex-wrap items-center justify-between gap-4">
                    <div className="space-y-2">
                      <div className="inline-flex items-center gap-2 rounded-full glass-well px-3 py-1 text-xs text-[#C4B5FD]">
                        <Radio className="h-3.5 w-3.5 text-[#A78BFA]" />
                        <span>{wakeStatusLabel(wake.status)}</span>
                      </div>
                      <h2 className="text-2xl lg:text-[28px] font-semibold tracking-tight text-[#F7F4FF]">
                        {getGreeting()} — everything listens to your voice
                      </h2>
                      <p className="text-sm text-[#B9B0D0]">
                        Leave MIRA running in the background and say{" "}
                        <span className="text-[#F7F4FF] font-medium">&ldquo;Hey MIRA...&rdquo;</span>{" "}
                        to add tasks, save memories, log focus, or check your day.
                      </p>
                    </div>

                    <div className="flex items-center gap-4 shrink-0">
                      <MiraMascot
                        mood={mascotMoodForWake(wake.status)}
                        className="w-24 h-20 hidden sm:inline-flex"
                      />
                    </div>
                  </div>

                  {/* Primary Hands-Free Wake Action + Optional Quick Command Bar */}
                  <div className="flex flex-col lg:flex-row gap-3 items-stretch lg:items-center">
                    <button
                      type="button"
                      onClick={wake.toggleListening}
                      className={`inline-flex items-center justify-center gap-2.5 rounded-2xl px-5 py-3 text-sm font-medium shrink-0 ${wake.enabled ? "glass-btn-primary" : "glass-btn-secondary text-[#F7F4FF]"
                        }`}
                    >
                      {wake.enabled ? (
                        <>
                          <Mic className="h-4 w-4 animate-pulse" />
                          <span>Pause &ldquo;Hey MIRA&rdquo;</span>
                        </>
                      ) : (
                        <>
                          <MicOff className="h-4 w-4 text-[#C4B5FD]" />
                          <span>Start &ldquo;Hey MIRA&rdquo; Background</span>
                        </>
                      )}
                    </button>

                    <button
                      type="button"
                      onClick={() => void wake.toggleLocalMic()}
                      title="Direct microphone capture using MIRA Local Whisper (works in ego lite)"
                      className={`inline-flex items-center justify-center gap-2 rounded-2xl px-4 py-3 text-sm font-medium shrink-0 ${wake.recordingClip
                        ? "bg-rose-500/80 text-white border border-rose-300/50 animate-pulse"
                        : "glass-btn-secondary text-[#C4B5FD]"
                        }`}
                    >
                      <Mic className="h-4 w-4" />
                      <span>{wake.recordingClip ? "Stop & Send" : "Local Mic"}</span>
                    </button>

                    <form onSubmit={handleVoicePromptSubmit} className="relative flex-1 flex items-center">
                      <Search className="h-4 w-4 text-[#82799F] absolute left-4 pointer-events-none" />
                      <input
                        type="text"
                        value={voiceTestInput}
                        onChange={(e) => setVoiceTestInput(e.target.value)}
                        placeholder='Ask or test a command (e.g. "Hey MIRA, summarize my tasks")...'
                        className="w-full rounded-2xl glass-well pl-11 pr-14 py-3 text-sm text-[#F7F4FF] placeholder:text-[#82799F] focus:outline-none focus:border-[#8B5CF6] focus:ring-2 focus:ring-[#8B5CF6]/35"
                      />
                      <button
                        type="submit"
                        disabled={wake.status === "processing" || !voiceTestInput.trim()}
                        aria-label="Ask MIRA"
                        className="absolute right-2 h-8 w-8 rounded-full glass-btn-primary disabled:opacity-40 flex items-center justify-center"
                      >
                        <ArrowUpRight className="h-4 w-4" />
                      </button>
                    </form>
                  </div>

                  {wake.lastError && (
                    <p className="text-xs text-[#F2C879]">{wake.lastError}</p>
                  )}

                  {latestLog && (
                    <div className="rounded-2xl glass-well p-4 text-sm space-y-1.5">
                      <div className="flex items-center justify-between text-[11px] text-[#82799F]">
                        <span className="inline-flex items-center gap-1 text-[#C4B5FD] font-medium">
                          <Sparkles className="h-3 w-3" />
                          MIRA Assistant
                        </span>
                        <span>{latestLog.heardAt}</span>
                      </div>
                      <p className="text-xs text-[#B9B0D0]">
                        You said: &ldquo;{latestLog.transcript}&rdquo;
                      </p>
                      <p className="text-[13px] text-[#F7F4FF] leading-relaxed">
                        {latestLog.reply.replace(/\*\*/g, "")}
                      </p>
                    </div>
                  )}
                </section>

                {/* 4 Frosted Glass Visual Category Cards */}
                <section className="grid grid-cols-2 lg:grid-cols-4 gap-4">
                  <button
                    type="button"
                    onClick={() => setActiveSection("memory")}
                    className="group text-left rounded-2xl glass-panel hover:border-[#C4B5FD]/40 transition-all overflow-hidden"
                  >
                    <HeroCardVisual kind="notes" />
                    <div className="p-3.5 space-y-0.5">
                      <div className="text-sm font-semibold text-[#F7F4FF]">Memory Vault</div>
                      <div className="text-xs text-[#82799F]">Facts, notes &amp; episodes</div>
                    </div>
                  </button>

                  <button
                    type="button"
                    onClick={() => {
                      setTimelineTab("activities");
                      setActiveSection("timeline");
                    }}
                    className="group text-left rounded-2xl glass-panel hover:border-[#C4B5FD]/40 transition-all overflow-hidden"
                  >
                    <HeroCardVisual kind="ideas" />
                    <div className="p-3.5 space-y-0.5">
                      <div className="text-sm font-semibold text-[#F7F4FF]">Activity &amp; Focus</div>
                      <div className="text-xs text-[#82799F] tabular-nums">
                        {formatDuration(totalMinutesToday)} tracked today
                      </div>
                    </div>
                  </button>

                  <button
                    type="button"
                    onClick={() => setActiveSection("interviews")}
                    className="group text-left rounded-2xl glass-panel hover:border-[#C4B5FD]/40 transition-all overflow-hidden"
                  >
                    <HeroCardVisual kind="career" />
                    <div className="p-3.5 space-y-0.5">
                      <div className="text-sm font-semibold text-[#F7F4FF]">Career Studio</div>
                      <div className="text-xs text-[#82799F]">Resume, JD &amp; Mock Prep</div>
                    </div>
                  </button>

                  <button
                    type="button"
                    onClick={() => {
                      setTimelineTab("projects");
                      setActiveSection("timeline");
                    }}
                    className="group text-left rounded-2xl glass-panel hover:border-[#C4B5FD]/40 transition-all overflow-hidden"
                  >
                    <HeroCardVisual kind="people" />
                    <div className="p-3.5 space-y-0.5">
                      <div className="text-sm font-semibold text-[#F7F4FF]">Projects &amp; Goals</div>
                      <div className="text-xs text-[#82799F] tabular-nums">
                        {projects.length} project{projects.length === 1 ? "" : "s"} · {learningGoals.length} learning
                      </div>
                    </div>
                  </button>
                </section>

                {/* Pure Read-Only Live Workspace View + AI Insight */}
                <div className="grid grid-cols-1 xl:grid-cols-12 gap-5 items-start">
                  {/* Left: Read-Only Live Data Feed */}
                  <section className="xl:col-span-7 rounded-2xl glass-panel p-5 space-y-4">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div>
                        <h3 className="text-sm font-semibold text-[#F7F4FF]">
                          Live Voice-Captured Overview
                        </h3>
                        <p className="text-xs text-[#82799F]">
                          Read-only view of everything MIRA updated from your voice commands.
                        </p>
                      </div>
                      <div className="flex gap-1 rounded-xl glass-well p-1 text-xs">
                        {(["all", "tasks", "activities", "reminders"] as FeedFilter[]).map(
                          (f) => (
                            <button
                              key={f}
                              type="button"
                              onClick={() => setFeedFilter(f)}
                              className={`rounded-lg px-2.5 py-1 capitalize transition-colors ${feedFilter === f
                                ? "bg-[#8B5CF6]/30 text-[#F7F4FF]"
                                : "text-[#B9B0D0] hover:text-[#F7F4FF]"
                                }`}
                            >
                              {f}
                            </button>
                          )
                        )}
                      </div>
                    </div>

                    {loading ? (
                      <div className="space-y-2.5">
                        <div className="h-12 rounded-xl bg-white/[0.04] animate-pulse" />
                        <div className="h-12 rounded-xl bg-white/[0.04] animate-pulse" />
                      </div>
                    ) : (
                      <div className="space-y-2.5 max-h-80 overflow-y-auto pr-1 text-[13px]">
                        {(feedFilter === "all" || feedFilter === "tasks") &&
                          tasks.map((task) => (
                            <div
                              key={`task-${task.id}`}
                              className="flex items-center justify-between gap-3 rounded-xl glass-well px-3.5 py-2.5"
                            >
                              <div className="flex items-center gap-2.5 min-w-0">
                                <CheckCircle2
                                  className={`h-4 w-4 shrink-0 ${task.status === "completed"
                                    ? "text-[#65D6A6]"
                                    : "text-[#A78BFA]"
                                    }`}
                                />
                                <span
                                  className={`truncate ${task.status === "completed"
                                    ? "line-through text-[#82799F]"
                                    : "text-[#F7F4FF]"
                                    }`}
                                >
                                  {task.title}
                                </span>
                              </div>
                              <span className="shrink-0 rounded-lg bg-white/[0.06] px-2 py-0.5 text-[11px] text-[#B9B0D0]">
                                Task · {task.priority}
                              </span>
                            </div>
                          ))}

                        {(feedFilter === "all" || feedFilter === "activities") &&
                          activities.map((act) => (
                            <div
                              key={`act-${act.id}`}
                              className="flex items-center justify-between gap-3 rounded-xl glass-well px-3.5 py-2.5"
                            >
                              <div className="flex items-center gap-2.5 min-w-0">
                                <Clock className="h-4 w-4 text-[#C4B5FD] shrink-0" />
                                <span className="truncate text-[#F7F4FF]">{act.title}</span>
                              </div>
                              <span className="shrink-0 rounded-lg bg-white/[0.06] px-2 py-0.5 text-[11px] text-[#B9B0D0] tabular-nums">
                                Activity · {act.duration_minutes}m
                              </span>
                            </div>
                          ))}

                        {(feedFilter === "all" || feedFilter === "reminders") &&
                          upcomingReminders.map((rem) => (
                            <div
                              key={`rem-${rem.id}`}
                              className="flex items-center justify-between gap-3 rounded-xl glass-well px-3.5 py-2.5"
                            >
                              <div className="flex items-center gap-2.5 min-w-0">
                                <Sparkles className="h-4 w-4 text-[#F2C879] shrink-0" />
                                <span className="truncate text-[#F7F4FF]">{rem.title}</span>
                              </div>
                              <div className="flex items-center gap-2 shrink-0">
                                <span className="rounded-lg bg-white/[0.06] px-2 py-0.5 text-[11px] text-[#B9B0D0] tabular-nums">
                                  {new Date(rem.due_at).toLocaleTimeString([], {
                                    hour: "2-digit",
                                    minute: "2-digit",
                                  })}{" "}
                                  · {rem.status}
                                </span>
                                <button
                                  type="button"
                                  onClick={() => void handleDismissReminder(rem.id)}
                                  title="Mark reminder done"
                                  className="text-[11px] text-[#65D6A6] hover:underline"
                                >
                                  Done
                                </button>
                                <button
                                  type="button"
                                  onClick={() => void handleDeleteReminder(rem.id)}
                                  title="Delete reminder"
                                  aria-label={`Delete reminder ${rem.title}`}
                                  className="text-[#82799F] hover:text-[#F28B9A]"
                                >
                                  <Trash2 className="h-3.5 w-3.5" />
                                </button>
                              </div>
                            </div>
                          ))}

                        {tasks.length === 0 &&
                          activities.length === 0 &&
                          upcomingReminders.length === 0 && (
                            <div className="rounded-xl glass-well p-6 text-center text-xs text-[#82799F]">
                              Nothing captured yet today. Speak{" "}
                              <span className="text-[#C4B5FD]">&ldquo;Hey MIRA, add task finish UI review&rdquo;</span>{" "}
                              to see items stream here live.
                            </div>
                          )}
                      </div>
                    )}
                  </section>

                  {/* Right: AI Insight + Voice Activity Log */}
                  <div className="xl:col-span-5 space-y-5">
                    <section className="rounded-2xl surface-elevated p-5 space-y-4">
                      <div className="flex items-center justify-between">
                        <span className="inline-flex items-center gap-1.5 text-xs font-semibold text-[#C4B5FD]">
                          <Sparkles className="h-4 w-4 text-[#A78BFA]" />
                          AI Insight
                        </span>
                        <span className="text-[11px] text-[#82799F]">Live Summary</span>
                      </div>
                      <p className="text-sm text-[#F7F4FF] leading-relaxed">
                        {liveInsightText}
                      </p>
                      <div className="flex items-center justify-between pt-1">
                        <button
                          type="button"
                          onClick={() => {
                            setTimelineTab("insights");
                            setActiveSection("timeline");
                          }}
                          className="rounded-xl glass-btn-primary px-3.5 py-2 text-xs font-medium"
                        >
                          Open Insights
                        </button>
                        <div className="h-10 w-10 rounded-full glass-well flex items-center justify-center">
                          <Brain className="h-5 w-5 text-[#C4B5FD]" />
                        </div>
                      </div>
                    </section>

                    <section className="rounded-2xl glass-panel p-5 space-y-3">
                      <div className="flex items-center justify-between">
                        <h3 className="text-xs font-semibold text-[#F7F4FF] flex items-center gap-2">
                          <Volume2 className="h-4 w-4 text-[#A78BFA]" />
                          Recent Voice Commands
                        </h3>
                        <button
                          type="button"
                          onClick={() => setActiveSection("voice")}
                          className="text-xs text-[#A78BFA] hover:text-[#C4B5FD]"
                        >
                          Voice Hub
                        </button>
                      </div>
                      {wake.logs.length === 0 ? (
                        <p className="text-xs text-[#82799F]">
                          Enable &ldquo;Hey MIRA&rdquo; above to keep MIRA listening quietly in the background.
                        </p>
                      ) : (
                        <div className="space-y-2 text-xs max-h-40 overflow-y-auto pr-1">
                          {wake.logs.slice(0, 4).map((lg) => (
                            <div key={lg.id} className="rounded-xl glass-well p-2.5 space-y-0.5">
                              <div className="flex justify-between text-[#C4B5FD] font-medium">
                                <span className="truncate">&ldquo;{lg.transcript}&rdquo;</span>
                                <span className="text-[10px] text-[#82799F] ml-2">{lg.heardAt}</span>
                              </div>
                              <p className="text-[#B9B0D0] truncate">{lg.reply}</p>
                            </div>
                          ))}
                        </div>
                      )}
                    </section>
                  </div>
                </div>
              </div>
            )}

            {/* 2. VOICE & BACKGROUND WAKE HUB */}
            {activeSection === "voice" && (
              <div className="space-y-5">
                <section className="rounded-2xl surface-elevated p-5 flex flex-wrap items-center justify-between gap-4">
                  <div className="space-y-1">
                    <h2 className="text-base font-semibold text-[#F7F4FF] flex items-center gap-2">
                      <Radio className="h-4 w-4 text-[#A78BFA]" />
                      Background &ldquo;Hey MIRA&rdquo; Wake Companion
                    </h2>
                    <p className="text-xs text-[#B9B0D0]">
                      Start once and minimize or switch tabs — say &ldquo;Hey MIRA&rdquo; followed by any task, memory, or question.
                    </p>
                  </div>
                  <div className="flex flex-wrap items-center gap-2.5">
                    <label className="inline-flex items-center gap-2 rounded-xl glass-well px-3 py-2 text-xs text-[#E5DEF8] cursor-pointer">
                      <input
                        type="checkbox"
                        checked={speakReplies}
                        onChange={(e) => setSpeakReplies(e.target.checked)}
                        className="accent-[#8B5CF6]"
                      />
                      Speak replies aloud
                    </label>
                    <button
                      type="button"
                      onClick={wake.toggleListening}
                      className={`rounded-xl px-4 py-2 text-xs font-semibold ${wake.enabled ? "glass-btn-primary" : "glass-btn-secondary"
                        }`}
                    >
                      {wake.enabled ? 'Pause "Hey MIRA"' : 'Activate "Hey MIRA"'}
                    </button>
                  </div>
                </section>

                <div className="grid grid-cols-1 xl:grid-cols-12 gap-5">
                  <div className="xl:col-span-7">
                    <VoicePanel />
                  </div>
                  <div className="xl:col-span-5">
                    <ChatPanel onDataChanged={() => void refreshAll()} />
                  </div>
                </div>
              </div>
            )}

            {/* 3. MEMORY VAULT */}
            {activeSection === "memory" && <MemoryView />}

            {/* 4. UNIFIED TIMELINE (Activities, Projects, Learning, Reminders, Insights) */}
            {activeSection === "timeline" && (
              <div className="space-y-5">
                <div className="rounded-2xl glass-panel p-2 flex flex-wrap gap-1.5">
                  {(
                    [
                      { id: "activities", label: "Activities & Planner" },
                      { id: "projects", label: "Projects" },
                      { id: "learning", label: "Learning" },
                      { id: "reminders", label: "Reminders" },
                      { id: "insights", label: "AI Insights" },
                    ] as { id: TimelineSubTab; label: string }[]
                  ).map((tab) => (
                    <button
                      key={tab.id}
                      type="button"
                      onClick={() => setTimelineTab(tab.id)}
                      className={`rounded-xl px-3.5 py-1.5 text-xs font-medium transition-all ${timelineTab === tab.id
                        ? "glass-btn-primary"
                        : "glass-btn-secondary text-[#B9B0D0]"
                        }`}
                    >
                      {tab.label}
                    </button>
                  ))}
                </div>

                {timelineTab === "activities" && <ActivitiesView />}
                {timelineTab === "projects" && <ProjectsView />}
                {timelineTab === "learning" && <LearningView />}
                {timelineTab === "reminders" && <RemindersView />}
                {timelineTab === "insights" && <InsightsView />}
              </div>
            )}

            {/* 5. CAREER & MOCK INTERVIEW STUDIO */}
            {activeSection === "interviews" && <InterviewsView />}

            {/* 6. SETTINGS, DOCS & EGO LITE AUTOMATION */}
            {activeSection === "settings" && (
              <div className="space-y-5">
                <div className="rounded-2xl glass-panel p-2 flex flex-wrap gap-1.5">
                  {(
                    [
                      { id: "account", label: "Account, Gmail, MCP & Privacy" },
                      { id: "docs", label: "Meetings & Docs" },
                      { id: "automation", label: "ego lite Automation" },
                    ] as { id: SettingsSubTab; label: string }[]
                  ).map((tab) => (
                    <button
                      key={tab.id}
                      type="button"
                      onClick={() => setSettingsTab(tab.id)}
                      className={`rounded-xl px-3.5 py-1.5 text-xs font-medium transition-all ${settingsTab === tab.id
                        ? "glass-btn-primary"
                        : "glass-btn-secondary text-[#B9B0D0]"
                        }`}
                    >
                      {tab.label}
                    </button>
                  ))}
                </div>

                {settingsTab === "account" && <SettingsAuthView />}
                {settingsTab === "docs" && <MeetingsDocsView />}
                {settingsTab === "automation" && <AutomationView />}
              </div>
            )}
          </main>
        </div>

        {/* Mobile Quick Bottom Navigation */}
        <nav
          aria-label="Mobile quick navigation"
          className="fixed bottom-0 inset-x-0 z-40 md:hidden bg-[#0D0920]/90 backdrop-blur-2xl border-t border-[#C4B5FD]/15 px-2 py-1.5 flex items-center justify-around"
        >
          {[
            { id: "dashboard", label: "Overview" },
            { id: "voice", label: "Voice" },
            { id: "memory", label: "Memory" },
            { id: "timeline", label: "Timeline" },
            { id: "interviews", label: "Career" },
          ].map((item) => {
            const active = activeSection === item.id;
            return (
              <button
                key={item.id}
                type="button"
                onClick={() => setActiveSection(item.id)}
                className={`min-h-[40px] px-2.5 rounded-xl text-xs font-medium ${active ? "bg-white/[0.12] text-[#F7F4FF]" : "text-[#B9B0D0]"
                  }`}
              >
                {item.label}
              </button>
            );
          })}
        </nav>

        {/* Product Showcase Modal */}
        {showProductTour && (
          <div
            role="dialog"
            aria-modal="true"
            aria-label="About MIRA"
            className="fixed inset-0 z-50 bg-black/75 backdrop-blur-md flex items-center justify-center p-4"
          >
            <div className="w-full max-w-4xl rounded-3xl surface-elevated p-6 lg:p-8 relative overflow-hidden">
              <button
                type="button"
                onClick={() => setShowProductTour(false)}
                aria-label="Close about dialog"
                className="absolute right-5 top-5 rounded-xl glass-btn-secondary p-2"
              >
                <X className="h-4 w-4" />
              </button>

              <div className="grid grid-cols-1 md:grid-cols-12 gap-6 items-center">
                <div className="md:col-span-7 space-y-5">
                  <div className="space-y-1">
                    <div className="flex items-center gap-2.5">
                      <MiraLogoMark size={34} />
                      <span className="text-xl font-bold tracking-tight text-[#F7F4FF]">
                        MIRA
                      </span>
                    </div>
                    <p className="text-xs font-medium text-[#C4B5FD]">
                      MIRA — Memory Intelligence &amp; Response Assistant
                    </p>
                  </div>
                  <div className="space-y-2">
                    <h2 className="text-3xl lg:text-4xl font-bold tracking-tight leading-tight text-[#F7F4FF]">
                      Your mind.{" "}
                      <span className="text-[#A78BFA]">Organized.</span> Always with you.
                    </h2>
                    <p className="text-sm text-[#B9B0D0]">
                      Speak &ldquo;Hey MIRA&rdquo; anywhere in the background to organize notes, tasks, interviews, and insights while your dashboard stays calm and readable.
                    </p>
                  </div>
                  <div className="space-y-3 text-xs">
                    {[
                      {
                        icon: Mic,
                        title: '"Hey MIRA" Hands-Free Wake',
                        desc: "Run MIRA in the background and trigger tasks or recall by voice.",
                      },
                      {
                        icon: Brain,
                        title: "AI that understands",
                        desc: "Context-aware memory vault, resume tailoring & mock interview coach.",
                      },
                      {
                        icon: FileText,
                        title: "Read-only clarity",
                        desc: "Dashboard displays clean live data without tedious manual forms.",
                      },
                    ].map((row) => {
                      const RIcon = row.icon;
                      return (
                        <div key={row.title} className="flex items-start gap-3">
                          <div className="rounded-xl glass-btn-primary p-2 shrink-0">
                            <RIcon className="h-3.5 w-3.5" />
                          </div>
                          <div>
                            <div className="font-semibold text-[#F7F4FF]">{row.title}</div>
                            <div className="text-[#B9B0D0]">{row.desc}</div>
                          </div>
                        </div>
                      );
                    })}
                  </div>
                </div>

                <div className="md:col-span-5 flex flex-col items-center justify-center space-y-4">
                  <MiraMascot mood="celebrating" className="w-36 h-32" />
                  <div className="w-full grid grid-cols-2 gap-2.5 text-[11px]">
                    <div className="rounded-xl glass-panel p-3 -rotate-2">
                      <div className="font-semibold text-[#C4B5FD]">&ldquo;Hey MIRA&rdquo;</div>
                      <div className="text-[#82799F]">Background Wake</div>
                    </div>
                    <div className="rounded-xl glass-panel p-3 rotate-2">
                      <div className="font-semibold text-[#C4B5FD]">Live View</div>
                      <div className="text-[#82799F]">Tasks &amp; Memories</div>
                    </div>
                  </div>
                  <div className="inline-flex items-center gap-3 rounded-full glass-panel px-4 py-2 text-xs text-[#B9B0D0]">
                    <span>Available on</span>
                    <Smartphone className="h-3.5 w-3.5 text-[#C4B5FD]" />
                    <Globe className="h-3.5 w-3.5 text-[#C4B5FD]" />
                    <Laptop className="h-3.5 w-3.5 text-[#C4B5FD]" />
                  </div>
                </div>
              </div>
            </div>
          </div>
        )}

        <AgentPopup
          activeSection={activeSection}
          onOpenFullView={() => setActiveSection("voice")}
        />
      </div>
    </AgentSessionProvider>
  );
}
