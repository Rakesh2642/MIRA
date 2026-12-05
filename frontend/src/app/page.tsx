"use client";

import { FormEvent, useCallback, useEffect, useState } from "react";
import { CheckSquare, Menu, RefreshCw, Square } from "lucide-react";
import { ChatPanel } from "@/components/ChatPanel";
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
import {
  ActivityItem,
  HealthStatus,
  LearningGoal,
  miraApi,
  ProjectItem,
  ReminderItem,
  TaskItem,
} from "@/lib/api";

function formatDuration(totalMinutes: number): string {
  if (totalMinutes < 60) return `${totalMinutes}m`;
  const hrs = Math.floor(totalMinutes / 60);
  const mins = totalMinutes % 60;
  return mins > 0 ? `${hrs}h ${mins}m` : `${hrs}h`;
}

export default function MiraDashboardPage() {
  const [activeSection, setActiveSection] = useState("dashboard");
  const [mobileNavOpen, setMobileNavOpen] = useState(false);
  const [health, setHealth] = useState<HealthStatus | null>(null);
  const [tasks, setTasks] = useState<TaskItem[]>([]);
  const [activities, setActivities] = useState<ActivityItem[]>([]);
  const [reminders, setReminders] = useState<ReminderItem[]>([]);
  const [learningGoals, setLearningGoals] = useState<LearningGoal[]>([]);
  const [projects, setProjects] = useState<ProjectItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [backendError, setBackendError] = useState<string | null>(null);

  const [newTaskTitle, setNewTaskTitle] = useState("");
  const [newActivityTitle, setNewActivityTitle] = useState("");

  const refreshAll = useCallback(async () => {
    try {
      const [h, t, a, r, lg, p] = await Promise.all([
        miraApi.health(),
        miraApi.listTasks(),
        miraApi.listActivities(true),
        miraApi.listReminders(),
        miraApi.listLearningGoals(),
        miraApi.listProjects(),
      ]);
      setHealth(h);
      setTasks(t);
      setActivities(a);
      setReminders(r);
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
  }, []);

  useEffect(() => {
    void refreshAll();
  }, [refreshAll]);

  const handleAddTask = async (e: FormEvent) => {
    e.preventDefault();
    if (!newTaskTitle.trim()) return;
    await miraApi.createTask(newTaskTitle.trim(), "medium");
    setNewTaskTitle("");
    await refreshAll();
  };

  const handleCompleteTask = async (id: string) => {
    await miraApi.completeTask(id);
    await refreshAll();
  };

  const handleAddActivity = async (e: FormEvent) => {
    e.preventDefault();
    if (!newActivityTitle.trim()) return;
    await miraApi.createActivity(newActivityTitle.trim(), "general", 30);
    setNewActivityTitle("");
    await refreshAll();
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

  return (
    <AgentSessionProvider
      participantName="mira-user"
      onDataChanged={() => void refreshAll()}
    >
      <div className="min-h-screen flex text-zinc-100">
        <SidebarNav
          activeSection={activeSection}
          onSelect={setActiveSection}
          mobileOpen={mobileNavOpen}
          onCloseMobile={() => setMobileNavOpen(false)}
        />

        <div className="flex-1 flex flex-col min-w-0">
          {/* Translucent Glass Top Bar */}
          <header className="h-16 shrink-0 glass-topbar px-5 lg:px-7 flex items-center justify-between gap-4">
            <div className="flex items-center gap-3">
              <button
                type="button"
                onClick={() => setMobileNavOpen(true)}
                aria-label="Open navigation"
                className="md:hidden rounded-lg glass-btn-secondary p-1.5"
              >
                <Menu className="h-4 w-4" />
              </button>
              <h1 className="text-xl font-semibold tracking-tight text-white">
                {currentTitle}
              </h1>
            </div>

            <div className="flex items-center gap-2.5 text-xs">
              <div className="hidden sm:inline-flex items-center gap-2 rounded-lg glass-panel px-3 py-1.5 text-zinc-300">
                <span
                  className={`h-2 w-2 rounded-full ${
                    health
                      ? "bg-emerald-400 shadow-[0_0_8px_rgba(52,211,153,0.75)]"
                      : "bg-rose-500"
                  }`}
                />
                <span>
                  {health ? "API Online" : "API Offline"}
                  {health && (
                    <>
                      {" · "}
                      {health.gemini_configured ? "Gemini" : "Local AI"}
                      {" · "}
                      {health.livekit_configured ? "LiveKit" : "No LiveKit"}
                      {" · "}
                      {dbLabel}
                    </>
                  )}
                </span>
              </div>

              <button
                type="button"
                onClick={() => void refreshAll()}
                className="inline-flex items-center gap-1.5 rounded-lg glass-btn-secondary px-3 py-1.5 transition-colors"
              >
                <RefreshCw className="h-3.5 w-3.5" />
                <span>Refresh</span>
              </button>
            </div>
          </header>

          <main className="flex-1 p-5 lg:p-6 overflow-y-auto space-y-5">
            {backendError && (
              <div className="rounded-xl border border-rose-500/30 bg-rose-500/10 backdrop-blur-md p-3.5 text-xs text-rose-200">
                Backend unreachable: {backendError}. Start FastAPI on{" "}
                <code className="font-mono">http://localhost:8000</code>.
              </div>
            )}

            {activeSection === "dashboard" && (
              <div className="grid grid-cols-1 xl:grid-cols-12 gap-5 items-start">
                <div className="xl:col-span-7 space-y-5">
                  <VoicePanel compact />
                  <ChatPanel onDataChanged={() => void refreshAll()} />
                </div>

                <div className="xl:col-span-5 space-y-5">
                  {/* Pending Tasks Glass Card */}
                  <section className="rounded-xl glass-panel p-4 space-y-3.5">
                    <div className="flex items-center justify-between">
                      <h2 className="text-sm font-semibold text-zinc-100 tabular-nums">
                        Pending Tasks ({pendingTasks.length})
                      </h2>
                      <button
                        type="button"
                        onClick={() => setActiveSection("projects")}
                        className="text-xs text-zinc-400 hover:text-sky-300 transition-colors"
                      >
                        Projects
                      </button>
                    </div>

                    <form onSubmit={handleAddTask} className="flex gap-2">
                      <input
                        type="text"
                        value={newTaskTitle}
                        onChange={(e) => setNewTaskTitle(e.target.value)}
                        placeholder="Add a task..."
                        className="flex-1 rounded-lg glass-well px-3 py-2 text-[13px] text-zinc-100 placeholder:text-zinc-500 focus:outline-none focus:ring-2 focus:ring-sky-400/70"
                      />
                      <button
                        type="submit"
                        disabled={!newTaskTitle.trim()}
                        className="rounded-lg glass-btn-secondary disabled:opacity-50 px-3 py-2 text-xs font-medium"
                      >
                        Add
                      </button>
                    </form>

                    {loading ? (
                      <div className="space-y-2">
                        <div className="h-9 rounded-lg bg-white/[0.04] animate-pulse" />
                        <div className="h-9 rounded-lg bg-white/[0.04] animate-pulse" />
                      </div>
                    ) : (
                      <ul className="space-y-1.5 max-h-44 overflow-y-auto pr-1">
                        {tasks.length === 0 ? (
                          <li className="text-xs text-zinc-500 py-2">
                            No tasks yet. Add one above or ask MIRA.
                          </li>
                        ) : (
                          tasks.map((task) => (
                            <li
                              key={task.id}
                              className="flex items-center justify-between gap-2.5 rounded-lg px-2 py-1.5 hover:bg-white/[0.04] text-[13px] transition-colors"
                            >
                              <button
                                type="button"
                                disabled={task.status === "completed"}
                                onClick={() => void handleCompleteTask(task.id)}
                                className="flex items-center gap-2.5 text-left flex-1 min-w-0 disabled:cursor-default"
                              >
                                {task.status === "completed" ? (
                                  <CheckSquare className="h-4 w-4 text-emerald-400 shrink-0" />
                                ) : (
                                  <Square className="h-4 w-4 text-zinc-500 hover:text-sky-400 shrink-0" />
                                )}
                                <span
                                  className={`truncate ${
                                    task.status === "completed"
                                      ? "line-through text-zinc-500"
                                      : "text-zinc-200"
                                  }`}
                                >
                                  {task.title}
                                </span>
                              </button>
                              <span className="shrink-0 rounded-md border border-white/[0.08] bg-white/[0.04] px-2 py-0.5 text-[11px] capitalize text-zinc-400">
                                {task.priority === "medium" ? "Med" : task.priority}
                              </span>
                            </li>
                          ))
                        )}
                      </ul>
                    )}
                  </section>

                  {/* Today's Activities Glass Card */}
                  <section className="rounded-xl glass-panel p-4 space-y-3.5">
                    <div className="flex items-center justify-between">
                      <h2 className="text-sm font-semibold text-zinc-100">
                        Today&apos;s Activities
                      </h2>
                      <span className="text-xs font-medium text-zinc-400 tabular-nums">
                        {formatDuration(totalMinutesToday)}
                      </span>
                    </div>

                    <form onSubmit={handleAddActivity} className="flex gap-2">
                      <input
                        type="text"
                        value={newActivityTitle}
                        onChange={(e) => setNewActivityTitle(e.target.value)}
                        placeholder="Log activity..."
                        className="flex-1 rounded-lg glass-well px-3 py-2 text-[13px] text-zinc-100 placeholder:text-zinc-500 focus:outline-none focus:ring-2 focus:ring-sky-400/70"
                      />
                      <button
                        type="submit"
                        disabled={!newActivityTitle.trim()}
                        className="rounded-lg glass-btn-secondary disabled:opacity-50 px-3 py-2 text-xs font-medium"
                      >
                        Log
                      </button>
                    </form>

                    <ul className="space-y-1.5 max-h-40 overflow-y-auto pr-1">
                      {activities.length === 0 ? (
                        <li className="text-xs text-zinc-500 py-2">
                          No activities logged today.
                        </li>
                      ) : (
                        activities.map((act) => (
                          <li
                            key={act.id}
                            className="flex items-center justify-between gap-2 rounded-lg px-2 py-1.5 hover:bg-white/[0.04] text-[13px] transition-colors"
                          >
                            <span className="text-zinc-200 truncate">
                              {act.title}
                            </span>
                            <span className="text-xs text-zinc-400 tabular-nums shrink-0">
                              {act.duration_minutes}m
                            </span>
                          </li>
                        ))
                      )}
                    </ul>
                  </section>

                  {/* Compact 3-Stat Glass Row */}
                  <div className="grid grid-cols-3 gap-3">
                    <button
                      type="button"
                      onClick={() => setActiveSection("reminders")}
                      className="rounded-xl glass-panel hover:border-white/20 p-4 text-center space-y-1 transition-all"
                    >
                      <p className="text-xs text-zinc-400">Reminders</p>
                      <p className="text-2xl font-semibold text-white tabular-nums">
                        {upcomingReminders.length}
                      </p>
                    </button>

                    <button
                      type="button"
                      onClick={() => setActiveSection("learning")}
                      className="rounded-xl glass-panel hover:border-white/20 p-4 text-center space-y-1 transition-all"
                    >
                      <p className="text-xs text-zinc-400">Learning</p>
                      <p className="text-2xl font-semibold text-white tabular-nums">
                        {learningGoals.length}
                      </p>
                    </button>

                    <button
                      type="button"
                      onClick={() => setActiveSection("projects")}
                      className="rounded-xl glass-panel hover:border-white/20 p-4 text-center space-y-1 transition-all"
                    >
                      <p className="text-xs text-zinc-400">Projects</p>
                      <p className="text-2xl font-semibold text-white tabular-nums">
                        {projects.length}
                      </p>
                    </button>
                  </div>
                </div>
              </div>
            )}

            {activeSection === "voice" && (
              <div className="grid grid-cols-1 xl:grid-cols-12 gap-5">
                <div className="xl:col-span-7">
                  <VoicePanel />
                </div>
                <div className="xl:col-span-5">
                  <ChatPanel onDataChanged={() => void refreshAll()} />
                </div>
              </div>
            )}
            {activeSection === "memory" && <MemoryView />}
            {activeSection === "activities" && <ActivitiesView />}
            {activeSection === "interviews" && <InterviewsView />}
            {activeSection === "learning" && <LearningView />}
            {activeSection === "projects" && <ProjectsView />}
            {activeSection === "meetings" && <MeetingsDocsView />}
            {activeSection === "automation" && <AutomationView />}
            {activeSection === "reminders" && <RemindersView />}
            {activeSection === "insights" && <InsightsView />}
            {activeSection === "settings" && <SettingsAuthView />}
          </main>
        </div>

        <AgentPopup
          activeSection={activeSection}
          onOpenFullView={() => setActiveSection("voice")}
        />
      </div>
    </AgentSessionProvider>
  );
}
