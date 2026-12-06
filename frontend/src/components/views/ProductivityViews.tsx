"use client";

import { FormEvent, useCallback, useEffect, useState } from "react";
import {
  Activity,
  Bell,
  Calendar,
  CheckCircle2,
  Circle,
  Clock,
  FolderKanban,
  Lock,
  Play,
  Plus,
  Sparkles,
  Square,
  StickyNote,
  Unlock,
} from "lucide-react";
import {
  ActivityItem,
  ActivitySummary,
  DailyPlanItem,
  DailyReport,
  FocusSessionItem,
  InsightsData,
  miraApi,
  NoteItem,
  ProjectItem,
  ReminderItem,
  TaskItem,
} from "@/lib/api";

export function ActivitiesView() {
  const [activities, setActivities] = useState<ActivityItem[]>([]);
  const [summary, setSummary] = useState<ActivitySummary | null>(null);
  const [title, setTitle] = useState("");
  const [category, setCategory] = useState("coding");
  const [minutes, setMinutes] = useState(30);

  const [scopeFilter, setScopeFilter] = useState<string>("ALL");
  const [captureInput, setCaptureInput] = useState("");
  const [captureNotice, setCaptureNotice] = useState<string | null>(null);
  const [plan, setPlan] = useState<DailyPlanItem | null>(null);
  const [report, setReport] = useState<DailyReport | null>(null);
  const [notes, setNotes] = useState<NoteItem[]>([]);
  const [noteBody, setNoteBody] = useState("");
  const [activeFocus, setActiveFocus] = useState<FocusSessionItem | null>(null);
  const [focusTitle, setFocusTitle] = useState("Deep Work Block");

  const load = useCallback(async () => {
    const scopeParam = scopeFilter === "ALL" ? undefined : scopeFilter;
    const [items, sum, p, rep, ns] = await Promise.all([
      miraApi.listActivities(false),
      miraApi.activitySummary(7),
      miraApi.getTodayPlan().catch(() => null),
      miraApi.getDailyReport(scopeParam).catch(() => null),
      miraApi.listNotes(scopeParam).catch(() => []),
    ]);
    setActivities(items);
    setSummary(sum);
    setPlan(p);
    setReport(rep);
    setNotes(ns);
  }, [scopeFilter]);

  useEffect(() => {
    void load();
  }, [load]);

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    if (!title.trim()) return;
    await miraApi.createActivity(title.trim(), category, minutes);
    setTitle("");
    await load();
  };

  const handleCapture = async (e: FormEvent) => {
    e.preventDefault();
    if (!captureInput.trim()) return;
    const res = await miraApi.captureItems(
      captureInput.trim(),
      scopeFilter === "ALL" ? undefined : scopeFilter
    );
    setCaptureInput("");
    setCaptureNotice(
      `Captured ${res.created_tasks.length} task(s), ${res.created_notes.length} note(s).` +
        (res.clarifications.length ? ` ${res.clarifications[0]}` : "")
    );
    await load();
  };

  const handleGeneratePlan = async () => {
    const generated = await miraApi.generatePlan(
      scopeFilter === "ALL" ? undefined : scopeFilter
    );
    setPlan(generated);
    await load();
  };

  const handleCreateNote = async (e: FormEvent) => {
    e.preventDefault();
    if (!noteBody.trim()) return;
    await miraApi.createNote(
      noteBody.trim(),
      scopeFilter === "ALL" ? "PERSONAL" : scopeFilter
    );
    setNoteBody("");
    await load();
  };

  const handleStartFocus = async () => {
    const sess = await miraApi.startFocus(
      focusTitle.trim() || "Focus Session",
      scopeFilter === "ALL" ? "PERSONAL" : scopeFilter
    );
    setActiveFocus(sess);
  };

  const handleStopFocus = async () => {
    if (!activeFocus) return;
    await miraApi.stopFocus(activeFocus.id);
    setActiveFocus(null);
    await load();
  };

  return (
    <div className="space-y-6">
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        <div className="rounded-xl glass-panel p-4">
          <p className="text-xs text-[#B9B0D0]">7-Day Activities</p>
          <p className="text-2xl font-bold text-white mt-1">
            {summary?.total_activities ?? 0}
          </p>
        </div>
        <div className="rounded-xl glass-panel p-4">
          <p className="text-xs text-[#B9B0D0]">7-Day Time Logged</p>
          <p className="text-2xl font-bold text-emerald-400 mt-1">
            {summary?.total_minutes ?? 0} min
          </p>
        </div>
        <div className="rounded-xl glass-panel p-4">
          <p className="text-xs text-[#B9B0D0]">Categories Tracked</p>
          <p className="text-2xl font-bold text-violet-400 mt-1">
            {summary ? Object.keys(summary.by_category).length : 0}
          </p>
        </div>
      </div>

      <section className="rounded-xl glass-panel p-5 space-y-4">
        <h2 className="text-base font-semibold text-white flex items-center gap-2">
          <Activity className="h-4 w-4 text-emerald-400" />
          Log Work &amp; Learning Activity
        </h2>
        <form onSubmit={handleSubmit} className="flex flex-wrap gap-2">
          <input
            type="text"
            value={title}
            onChange={(e) => setTitle(e.target.value)}
            placeholder="What did you work on?"
            className="flex-1 min-w-[220px] rounded-lg border border-[#34285A] bg-[#0D0920] px-3 py-2 text-xs text-white"
          />
          <select
            value={category}
            onChange={(e) => setCategory(e.target.value)}
            className="rounded-lg border border-[#34285A] bg-[#0D0920] px-3 py-2 text-xs text-[#F7F4FF]"
          >
            <option value="coding">coding</option>
            <option value="learning">learning</option>
            <option value="meeting">meeting</option>
            <option value="planning">planning</option>
            <option value="general">general</option>
          </select>
          <input
            type="number"
            min={5}
            max={480}
            value={minutes}
            onChange={(e) => setMinutes(Number(e.target.value))}
            className="w-24 rounded-lg border border-[#34285A] bg-[#0D0920] px-3 py-2 text-xs text-white"
          />
          <button
            type="submit"
            className="inline-flex items-center gap-1 rounded-lg glass-btn-primary px-3.5 py-2 text-xs font-medium text-white"
          >
            <Plus className="h-3.5 w-3.5" />
            Log
          </button>
        </form>

        <ul className="space-y-2 max-h-96 overflow-y-auto">
          {activities.map((act) => (
            <li
              key={act.id}
              className="flex items-center justify-between rounded-xl glass-well px-3.5 py-2.5 text-xs"
            >
              <span className="text-[#F7F4FF] font-medium">{act.title}</span>
              <span className="text-[#B9B0D0] flex items-center gap-2">
                <span className="rounded bg-[#1D1638] px-1.5 py-0.5">{act.category}</span>
                <Clock className="h-3 w-3" />
                {act.duration_minutes}m
              </span>
            </li>
          ))}
        </ul>
      </section>

      <section className="rounded-xl glass-panel p-5 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2 className="text-base font-semibold text-white flex items-center gap-2">
            <Calendar className="h-4 w-4 text-violet-400" />
            Daily Planner, Scope Capture &amp; Focus Timer
          </h2>
          <div className="flex rounded-lg glass-well p-0.5 text-[11px]">
            {(["ALL", "WORK", "PERSONAL", "UNCLASSIFIED"] as const).map((sc) => (
              <button
                key={sc}
                type="button"
                onClick={() => setScopeFilter(sc)}
                className={`px-2.5 py-1 rounded-md transition-colors ${
                  scopeFilter === sc
                    ? "bg-white/[0.12] text-violet-300 font-medium"
                    : "text-[#B9B0D0] hover:text-[#F7F4FF]"
                }`}
              >
                {sc}
              </button>
            ))}
          </div>
        </div>

        <form onSubmit={handleCapture} className="flex flex-wrap gap-2">
          <input
            type="text"
            value={captureInput}
            onChange={(e) => setCaptureInput(e.target.value)}
            placeholder="Natural multi-item capture (e.g. Tomorrow finish client report, and buy groceries. Groceries are personal.)"
            className="flex-1 min-w-[240px] rounded-lg glass-well px-3 py-2 text-xs text-white"
          />
          <button
            type="submit"
            className="rounded-lg glass-btn-primary px-3.5 py-2 text-xs font-medium text-white"
          >
            Capture
          </button>
        </form>
        {captureNotice && <p className="text-xs text-violet-400">{captureNotice}</p>}

        <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
          <div className="rounded-xl glass-well p-4 space-y-3 text-xs">
            <div className="flex items-center justify-between">
              <p className="font-semibold text-[#F7F4FF]">
                Constraint-Based Daily Schedule
              </p>
              <div className="flex gap-1.5">
                <button
                  type="button"
                  onClick={() => void handleGeneratePlan()}
                  className="rounded-lg glass-btn-secondary px-2.5 py-1 text-[11px]"
                >
                  Generate Plan
                </button>
                {plan && plan.state === "draft" && (
                  <button
                    type="button"
                    onClick={() => void miraApi.acceptPlan(plan.id).then(load)}
                    className="rounded-lg glass-btn-primary px-2.5 py-1 text-[11px] text-white"
                  >
                    Accept
                  </button>
                )}
              </div>
            </div>

            {plan ? (
              <div className="space-y-2">
                <p className="text-[11px] text-[#B9B0D0]">
                  v{plan.version} · {plan.state} — {plan.rationale_summary}
                </p>
                {plan.blocks.map((blk) => (
                  <div
                    key={blk.id}
                    className="flex items-center justify-between rounded-lg border border-white/[0.08] bg-white/[0.03] px-2.5 py-2"
                  >
                    <div>
                      <p className="text-[#F7F4FF] font-medium">
                        {new Date(blk.start_at).toISOString().slice(11, 16)}–
                        {new Date(blk.end_at).toISOString().slice(11, 16)} · {blk.title}
                      </p>
                      <p className="text-[10px] text-[#B9B0D0]">
                        [{blk.scope}] {blk.score_explanation}
                      </p>
                    </div>
                    <button
                      type="button"
                      onClick={() =>
                        void miraApi.toggleBlockLock(blk.id, !blk.locked).then(load)
                      }
                      className="p-1 text-[#B9B0D0] hover:text-violet-400"
                      title={blk.locked ? "Unlock block" : "Lock block"}
                    >
                      {blk.locked ? (
                        <Lock className="h-3.5 w-3.5 text-violet-400" />
                      ) : (
                        <Unlock className="h-3.5 w-3.5" />
                      )}
                    </button>
                  </div>
                ))}
              </div>
            ) : (
              <p className="text-[#82799F]">No schedule generated for today yet.</p>
            )}
          </div>

          <div className="space-y-3 text-xs">
            <div className="rounded-xl glass-well p-4 space-y-2.5">
              <p className="font-semibold text-[#F7F4FF]">
                Focus Timer &amp; Evidence Report ({report?.scope_filter || scopeFilter})
              </p>
              <div className="flex gap-2">
                <input
                  type="text"
                  value={focusTitle}
                  onChange={(e) => setFocusTitle(e.target.value)}
                  disabled={Boolean(activeFocus)}
                  className="flex-1 rounded-lg border border-white/[0.1] bg-black/20 px-2.5 py-1.5 text-[#F7F4FF]"
                />
                {activeFocus ? (
                  <button
                    type="button"
                    onClick={() => void handleStopFocus()}
                    className="inline-flex items-center gap-1 rounded-lg bg-rose-500/80 px-3 py-1.5 text-white"
                  >
                    <Square className="h-3 w-3" />
                    Stop Focus
                  </button>
                ) : (
                  <button
                    type="button"
                    onClick={() => void handleStartFocus()}
                    className="inline-flex items-center gap-1 rounded-lg glass-btn-primary px-3 py-1.5 text-white"
                  >
                    <Play className="h-3 w-3" />
                    Start Focus
                  </button>
                )}
              </div>
              {report && (
                <div className="grid grid-cols-2 sm:grid-cols-4 gap-2 pt-1 text-[11px]">
                  <div className="rounded bg-white/[0.04] p-2">
                    <span className="text-[#B9B0D0]">Done</span>
                    <p className="font-bold text-emerald-400">{report.completed_count}</p>
                  </div>
                  <div className="rounded bg-white/[0.04] p-2">
                    <span className="text-[#B9B0D0]">Open</span>
                    <p className="font-bold text-[#F7F4FF]">{report.open_count}</p>
                  </div>
                  <div className="rounded bg-white/[0.04] p-2">
                    <span className="text-[#B9B0D0]">Scheduled</span>
                    <p className="font-bold text-violet-400">{report.scheduled_minutes}m</p>
                  </div>
                  <div className="rounded bg-white/[0.04] p-2">
                    <span className="text-[#B9B0D0]">Tracked Focus</span>
                    <p className="font-bold text-emerald-300">{report.tracked_focus_minutes}m</p>
                  </div>
                </div>
              )}
            </div>

            <div className="rounded-xl glass-well p-4 space-y-2.5">
              <p className="font-semibold text-[#F7F4FF] flex items-center gap-1.5">
                <StickyNote className="h-3.5 w-3.5 text-violet-400" />
                Scoped Notes ({notes.length})
              </p>
              <form onSubmit={handleCreateNote} className="flex gap-2">
                <input
                  type="text"
                  value={noteBody}
                  onChange={(e) => setNoteBody(e.target.value)}
                  placeholder="Save a scoped note..."
                  className="flex-1 rounded-lg border border-white/[0.1] bg-black/20 px-2.5 py-1.5 text-[#F7F4FF]"
                />
                <button
                  type="submit"
                  className="rounded-lg glass-btn-secondary px-2.5 py-1.5"
                >
                  Add Note
                </button>
              </form>
              <div className="space-y-1.5 max-h-32 overflow-y-auto">
                {notes.map((n) => (
                  <div
                    key={n.id}
                    className="flex items-center justify-between gap-2 rounded bg-white/[0.03] px-2.5 py-1.5"
                  >
                    <span className="text-[#F7F4FF] truncate">
                      [{n.scope}] {n.body}
                    </span>
                    <button
                      type="button"
                      onClick={() => void miraApi.convertNoteToTasks(n.id).then(load)}
                      className="shrink-0 text-[10px] text-violet-400 hover:underline"
                    >
                      → To Tasks
                    </button>
                  </div>
                ))}
              </div>
            </div>
          </div>
        </div>
      </section>
    </div>
  );
}

export function ProjectsView() {
  const [projects, setProjects] = useState<ProjectItem[]>([]);
  const [tasks, setTasks] = useState<TaskItem[]>([]);
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [milestoneInputs, setMilestoneInputs] = useState<Record<string, string>>({});

  const load = useCallback(async () => {
    const [p, t] = await Promise.all([miraApi.listProjects(), miraApi.listTasks()]);
    setProjects(p);
    setTasks(t);
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  const handleCreateProject = async (e: FormEvent) => {
    e.preventDefault();
    if (!name.trim()) return;
    await miraApi.createProject(name.trim(), description.trim() || undefined);
    setName("");
    setDescription("");
    await load();
  };

  const handleAddMilestone = async (projectId: string) => {
    const title = milestoneInputs[projectId]?.trim();
    if (!title) return;
    await miraApi.addMilestone(projectId, title);
    setMilestoneInputs((prev) => ({ ...prev, [projectId]: "" }));
    await load();
  };

  return (
    <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
      <section className="lg:col-span-7 rounded-xl glass-panel p-5 space-y-4">
        <h2 className="text-base font-semibold text-white flex items-center gap-2">
          <FolderKanban className="h-4 w-4 text-violet-400" />
          Projects &amp; Milestones ({projects.length})
        </h2>

        <form onSubmit={handleCreateProject} className="space-y-2">
          <div className="flex gap-2">
            <input
              type="text"
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder="Project name..."
              className="flex-1 rounded-lg border border-[#34285A] bg-[#0D0920] px-3 py-2 text-xs text-white"
            />
            <button
              type="submit"
              className="rounded-lg glass-btn-primary px-3.5 py-2 text-xs font-medium text-white"
            >
              Create Project
            </button>
          </div>
          <input
            type="text"
            value={description}
            onChange={(e) => setDescription(e.target.value)}
            placeholder="Short description or objective (optional)"
            className="w-full rounded-lg border border-[#34285A] bg-[#0D0920] px-3 py-2 text-xs text-white"
          />
        </form>

        <div className="space-y-3">
          {projects.map((proj) => (
            <div
              key={proj.id}
              className="rounded-xl glass-well p-4 space-y-3"
            >
              <div className="flex items-start justify-between">
                <div>
                  <h3 className="text-sm font-semibold text-white">{proj.name}</h3>
                  {proj.description && (
                    <p className="text-xs text-[#B9B0D0] mt-0.5">{proj.description}</p>
                  )}
                </div>
                <span className="text-[10px] rounded-full bg-emerald-500/15 text-emerald-300 px-2 py-0.5">
                  {proj.status}
                </span>
              </div>

              <div className="flex gap-2">
                <input
                  type="text"
                  value={milestoneInputs[proj.id] || ""}
                  onChange={(e) =>
                    setMilestoneInputs((prev) => ({
                      ...prev,
                      [proj.id]: e.target.value,
                    }))
                  }
                  placeholder="Add milestone..."
                  className="flex-1 rounded border border-[#34285A] bg-[#15102B] px-2.5 py-1.5 text-xs text-white"
                />
                <button
                  type="button"
                  onClick={() => void handleAddMilestone(proj.id)}
                  className="rounded bg-[#1D1638] hover:bg-zinc-700 px-2.5 py-1.5 text-xs text-white"
                >
                  Add
                </button>
              </div>

              <ul className="space-y-1">
                {proj.milestones.map((m) => (
                  <li key={m.id}>
                    <button
                      type="button"
                      onClick={() =>
                        void miraApi.toggleMilestone(proj.id, m.id).then(() => load())
                      }
                      className="flex items-center gap-2 text-xs text-[#E5DEF8] hover:text-white"
                    >
                      {m.status === "completed" ? (
                        <CheckCircle2 className="h-3.5 w-3.5 text-emerald-400" />
                      ) : (
                        <Circle className="h-3.5 w-3.5 text-[#82799F]" />
                      )}
                      <span className={m.status === "completed" ? "line-through text-[#82799F]" : ""}>
                        {m.title}
                      </span>
                    </button>
                  </li>
                ))}
              </ul>
            </div>
          ))}
        </div>
      </section>

      <section className="lg:col-span-5 rounded-xl glass-panel p-5 space-y-3">
        <h2 className="text-base font-semibold text-white">
          All Tasks ({tasks.length})
        </h2>
        <ul className="space-y-2 max-h-[460px] overflow-y-auto">
          {tasks.map((t) => (
            <li
              key={t.id}
              className="flex items-center justify-between rounded-lg glass-well px-3 py-2 text-xs"
            >
              <button
                type="button"
                disabled={t.status === "completed"}
                onClick={() => void miraApi.completeTask(t.id).then(() => load())}
                className="flex items-center gap-2 text-left"
              >
                {t.status === "completed" ? (
                  <CheckCircle2 className="h-4 w-4 text-emerald-400" />
                ) : (
                  <Circle className="h-4 w-4 text-[#82799F]" />
                )}
                <span className={t.status === "completed" ? "line-through text-[#82799F]" : "text-[#F7F4FF]"}>
                  {t.title}
                </span>
              </button>
              <span className="text-[10px] uppercase text-[#B9B0D0]">{t.priority}</span>
            </li>
          ))}
        </ul>
      </section>
    </div>
  );
}

export function RemindersView() {
  const [reminders, setReminders] = useState<ReminderItem[]>([]);
  const [title, setTitle] = useState("");
  const [dueAt, setDueAt] = useState(() => {
    const dt = new Date(Date.now() + 3600 * 1000);
    return dt.toISOString().slice(0, 16);
  });
  const [recurrence, setRecurrence] = useState("once");

  const load = useCallback(async () => {
    setReminders(await miraApi.listReminders());
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    if (!title.trim()) return;
    await miraApi.createReminder(
      title.trim(),
      new Date(dueAt).toISOString(),
      recurrence
    );
    setTitle("");
    await load();
  };

  return (
    <section className="rounded-xl glass-panel p-5 space-y-4">
      <h2 className="text-base font-semibold text-white flex items-center gap-2">
        <Bell className="h-4 w-4 text-amber-400" />
        APScheduler Reminders &amp; Schedules
      </h2>

      <form onSubmit={handleSubmit} className="flex flex-wrap gap-2">
        <input
          type="text"
          value={title}
          onChange={(e) => setTitle(e.target.value)}
          placeholder="Reminder title..."
          className="flex-1 min-w-[200px] rounded-lg border border-[#34285A] bg-[#0D0920] px-3 py-2 text-xs text-white"
        />
        <input
          type="datetime-local"
          value={dueAt}
          onChange={(e) => setDueAt(e.target.value)}
          className="rounded-lg border border-[#34285A] bg-[#0D0920] px-3 py-2 text-xs text-white"
        />
        <select
          value={recurrence}
          onChange={(e) => setRecurrence(e.target.value)}
          className="rounded-lg border border-[#34285A] bg-[#0D0920] px-3 py-2 text-xs text-[#F7F4FF]"
        >
          <option value="once">once</option>
          <option value="daily">daily</option>
          <option value="weekly">weekly</option>
        </select>
        <button
          type="submit"
          className="rounded-lg glass-btn-primary px-3.5 py-2 text-xs font-medium text-white"
        >
          Schedule
        </button>
      </form>

      <ul className="space-y-2">
        {reminders.map((r) => (
          <li
            key={r.id}
            className="flex items-center justify-between rounded-xl glass-well px-3.5 py-2.5 text-xs"
          >
            <div>
              <p className={r.status === "completed" ? "line-through text-[#82799F]" : "text-[#F7F4FF] font-medium"}>
                {r.title}
              </p>
              <p className="text-[11px] text-[#B9B0D0]">
                Due: {new Date(r.due_at).toLocaleString()} · {r.recurrence} · {r.status}
              </p>
            </div>
            {r.status !== "completed" && (
              <button
                type="button"
                onClick={() => void miraApi.completeReminder(r.id).then(() => load())}
                className="rounded bg-emerald-500/15 text-emerald-300 border border-emerald-500/30 px-2.5 py-1"
              >
                Complete
              </button>
            )}
          </li>
        ))}
      </ul>
    </section>
  );
}

export function InsightsView() {
  const [insights, setInsights] = useState<InsightsData | null>(null);

  useEffect(() => {
    void miraApi.getInsights().then(setInsights);
  }, []);

  if (!insights) {
    return <p className="text-xs text-[#B9B0D0]">Loading productivity insights...</p>;
  }

  return (
    <div className="space-y-6">
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        <div className="rounded-xl glass-panel p-4">
          <p className="text-xs text-[#B9B0D0]">Pending / Completed Tasks</p>
          <p className="text-xl font-bold text-white mt-1">
            {insights.pending_tasks} / {insights.completed_tasks}
          </p>
        </div>
        <div className="rounded-xl glass-panel p-4">
          <p className="text-xs text-[#B9B0D0]">Weekly Minutes Logged</p>
          <p className="text-xl font-bold text-emerald-400 mt-1">
            {insights.weekly_activity_minutes}m
          </p>
        </div>
        <div className="rounded-xl glass-panel p-4">
          <p className="text-xs text-[#B9B0D0]">Avg Learning Progress</p>
          <p className="text-xl font-bold text-violet-400 mt-1">
            {insights.avg_learning_progress}%
          </p>
        </div>
        <div className="rounded-xl glass-panel p-4">
          <p className="text-xs text-[#B9B0D0]">Avg Mock Interview Score</p>
          <p className="text-xl font-bold text-violet-400 mt-1">
            {insights.avg_interview_score !== null ? `${insights.avg_interview_score}/10` : "—"}
          </p>
        </div>
      </div>

      <section className="rounded-xl glass-panel p-5 space-y-4">
        <h2 className="text-base font-semibold text-white flex items-center gap-2">
          <Sparkles className="h-4 w-4 text-violet-400" />
          AI Productivity Narrative &amp; Proactive Recommendations
        </h2>
        <p className="text-sm text-[#F7F4FF] leading-relaxed">{insights.narrative}</p>
        <ul className="space-y-2">
          {insights.recommendations.map((rec, idx) => (
            <li
              key={idx}
              className="rounded-lg border border-blue-500/20 bg-violet-500/10 px-3.5 py-2.5 text-xs text-blue-200"
            >
              {rec}
            </li>
          ))}
        </ul>
      </section>
    </div>
  );
}
