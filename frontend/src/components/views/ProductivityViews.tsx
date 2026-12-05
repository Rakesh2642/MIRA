"use client";

import { FormEvent, useCallback, useEffect, useState } from "react";
import {
  Activity,
  Bell,
  CheckCircle2,
  Circle,
  Clock,
  FolderKanban,
  Plus,
  Sparkles,
} from "lucide-react";
import {
  ActivityItem,
  ActivitySummary,
  InsightsData,
  miraApi,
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

  const load = useCallback(async () => {
    const [items, sum] = await Promise.all([
      miraApi.listActivities(false),
      miraApi.activitySummary(7),
    ]);
    setActivities(items);
    setSummary(sum);
  }, []);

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

  return (
    <div className="space-y-6">
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        <div className="rounded-xl glass-panel p-4">
          <p className="text-xs text-zinc-400">7-Day Activities</p>
          <p className="text-2xl font-bold text-white mt-1">
            {summary?.total_activities ?? 0}
          </p>
        </div>
        <div className="rounded-xl glass-panel p-4">
          <p className="text-xs text-zinc-400">7-Day Time Logged</p>
          <p className="text-2xl font-bold text-emerald-400 mt-1">
            {summary?.total_minutes ?? 0} min
          </p>
        </div>
        <div className="rounded-xl glass-panel p-4">
          <p className="text-xs text-zinc-400">Categories Tracked</p>
          <p className="text-2xl font-bold text-sky-400 mt-1">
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
            className="flex-1 min-w-[220px] rounded-lg border border-zinc-700 bg-[#0c0c0f] px-3 py-2 text-xs text-white"
          />
          <select
            value={category}
            onChange={(e) => setCategory(e.target.value)}
            className="rounded-lg border border-zinc-700 bg-[#0c0c0f] px-3 py-2 text-xs text-zinc-200"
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
            className="w-24 rounded-lg border border-zinc-700 bg-[#0c0c0f] px-3 py-2 text-xs text-white"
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
              <span className="text-zinc-100 font-medium">{act.title}</span>
              <span className="text-zinc-400 flex items-center gap-2">
                <span className="rounded bg-zinc-800 px-1.5 py-0.5">{act.category}</span>
                <Clock className="h-3 w-3" />
                {act.duration_minutes}m
              </span>
            </li>
          ))}
        </ul>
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
          <FolderKanban className="h-4 w-4 text-sky-400" />
          Projects &amp; Milestones ({projects.length})
        </h2>

        <form onSubmit={handleCreateProject} className="space-y-2">
          <div className="flex gap-2">
            <input
              type="text"
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder="Project name..."
              className="flex-1 rounded-lg border border-zinc-700 bg-[#0c0c0f] px-3 py-2 text-xs text-white"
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
            className="w-full rounded-lg border border-zinc-700 bg-[#0c0c0f] px-3 py-2 text-xs text-white"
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
                    <p className="text-xs text-zinc-400 mt-0.5">{proj.description}</p>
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
                  className="flex-1 rounded border border-zinc-700 bg-zinc-900 px-2.5 py-1.5 text-xs text-white"
                />
                <button
                  type="button"
                  onClick={() => void handleAddMilestone(proj.id)}
                  className="rounded bg-zinc-800 hover:bg-zinc-700 px-2.5 py-1.5 text-xs text-white"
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
                      className="flex items-center gap-2 text-xs text-zinc-300 hover:text-white"
                    >
                      {m.status === "completed" ? (
                        <CheckCircle2 className="h-3.5 w-3.5 text-emerald-400" />
                      ) : (
                        <Circle className="h-3.5 w-3.5 text-zinc-500" />
                      )}
                      <span className={m.status === "completed" ? "line-through text-zinc-500" : ""}>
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
                  <Circle className="h-4 w-4 text-zinc-500" />
                )}
                <span className={t.status === "completed" ? "line-through text-zinc-500" : "text-zinc-200"}>
                  {t.title}
                </span>
              </button>
              <span className="text-[10px] uppercase text-zinc-400">{t.priority}</span>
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
          className="flex-1 min-w-[200px] rounded-lg border border-zinc-700 bg-[#0c0c0f] px-3 py-2 text-xs text-white"
        />
        <input
          type="datetime-local"
          value={dueAt}
          onChange={(e) => setDueAt(e.target.value)}
          className="rounded-lg border border-zinc-700 bg-[#0c0c0f] px-3 py-2 text-xs text-white"
        />
        <select
          value={recurrence}
          onChange={(e) => setRecurrence(e.target.value)}
          className="rounded-lg border border-zinc-700 bg-[#0c0c0f] px-3 py-2 text-xs text-zinc-200"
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
              <p className={r.status === "completed" ? "line-through text-zinc-500" : "text-zinc-100 font-medium"}>
                {r.title}
              </p>
              <p className="text-[11px] text-zinc-400">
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
    return <p className="text-xs text-zinc-400">Loading productivity insights...</p>;
  }

  return (
    <div className="space-y-6">
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        <div className="rounded-xl glass-panel p-4">
          <p className="text-xs text-zinc-400">Pending / Completed Tasks</p>
          <p className="text-xl font-bold text-white mt-1">
            {insights.pending_tasks} / {insights.completed_tasks}
          </p>
        </div>
        <div className="rounded-xl glass-panel p-4">
          <p className="text-xs text-zinc-400">Weekly Minutes Logged</p>
          <p className="text-xl font-bold text-emerald-400 mt-1">
            {insights.weekly_activity_minutes}m
          </p>
        </div>
        <div className="rounded-xl glass-panel p-4">
          <p className="text-xs text-zinc-400">Avg Learning Progress</p>
          <p className="text-xl font-bold text-sky-400 mt-1">
            {insights.avg_learning_progress}%
          </p>
        </div>
        <div className="rounded-xl glass-panel p-4">
          <p className="text-xs text-zinc-400">Avg Mock Interview Score</p>
          <p className="text-xl font-bold text-sky-400 mt-1">
            {insights.avg_interview_score !== null ? `${insights.avg_interview_score}/10` : "—"}
          </p>
        </div>
      </div>

      <section className="rounded-xl glass-panel p-5 space-y-4">
        <h2 className="text-base font-semibold text-white flex items-center gap-2">
          <Sparkles className="h-4 w-4 text-sky-400" />
          AI Productivity Narrative &amp; Proactive Recommendations
        </h2>
        <p className="text-sm text-zinc-200 leading-relaxed">{insights.narrative}</p>
        <ul className="space-y-2">
          {insights.recommendations.map((rec, idx) => (
            <li
              key={idx}
              className="rounded-lg border border-blue-500/20 bg-sky-500/10 px-3.5 py-2.5 text-xs text-blue-200"
            >
              {rec}
            </li>
          ))}
        </ul>
      </section>
    </div>
  );
}
