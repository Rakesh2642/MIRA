"use client";

import { FormEvent, useCallback, useEffect, useState } from "react";
import {
  Activity,
  AlertTriangle,
  Bell,
  Calendar,
  CheckCircle2,
  Circle,
  Clock,
  Code2,
  FileCode2,
  FolderKanban,
  GitBranch,
  GitPullRequest,
  Lock,
  Play,
  Plus,
  RefreshCw,
  ShieldCheck,
  Sparkles,
  Square,
  StickyNote,
  Unlock,
  Users,
} from "lucide-react";
import {
  AchievementClaimItem,
  ActivityItem,
  ActivitySummary,
  AudienceStatusUpdate,
  AvailabilityResult,
  CodeAssistResult,
  DailyPlanItem,
  DailyReport,
  DeliveryAuditItem,
  DeliveryTeamMember,
  EventProposalItem,
  FocusSessionItem,
  FollowupRuleItem,
  InsightsData,
  InterpretScheduleProposal,
  miraApi,
  NoteItem,
  ProactiveInsightItem,
  ProjectIntelligenceData,
  ProjectItem,
  ReminderItem,
  SchedulingApprovalItem,
  SchedulingMetricsData,
  SchedulingPreferenceData,
  TaskItem,
  TechDocResult,
  WorkActivityItem,
  WorkBlockerItem,
  WorkReportItem,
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

type CopilotTab = "overview" | "tasks" | "github" | "docs_code" | "team_audit";

export function ProjectsView() {
  const [projects, setProjects] = useState<ProjectItem[]>([]);
  const [selectedProjectId, setSelectedProjectId] = useState<string>("");
  const [copilotTab, setCopilotTab] = useState<CopilotTab>("overview");
  const [intel, setIntel] = useState<ProjectIntelligenceData | null>(null);
  const [team, setTeam] = useState<DeliveryTeamMember[]>([]);
  const [auditLogs, setAuditLogs] = useState<DeliveryAuditItem[]>([]);

  // Create Project fields
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [sprintName, setSprintName] = useState("Sprint 24");
  const [githubRepo, setGithubRepo] = useState("org/mira-checkout");
  const [deadline, setDeadline] = useState("2027-02-15");

  // Milestone + Task creation fields
  const [milestoneTitle, setMilestoneTitle] = useState("");
  const [taskTitle, setTaskTitle] = useState("");
  const [ticketKey, setTicketKey] = useState("PAY-123");
  const [reqSkills, setReqSkills] = useState("Node.js, PostgreSQL, Payments");
  const [taskPriority, setTaskPriority] = useState("high");
  const [estHours, setEstHours] = useState(8);

  // Copilot Overview & Q&A
  const [audience, setAudience] = useState("team_lead");
  const [audienceReport, setAudienceReport] = useState<AudienceStatusUpdate | null>(null);
  const [copilotQuestion, setCopilotQuestion] = useState("");
  const [copilotAnswer, setCopilotAnswer] = useState<{ answer: string; citations: string[] } | null>(null);

  // GitHub event simulator
  const [ghType, setGhType] = useState("pull_request.closed");
  const [ghBranch, setGhBranch] = useState("feature/payment-refund-123");
  const [ghTitle, setGhTitle] = useState("Add idempotent refund endpoint");
  const [ghPrNum, setGhPrNum] = useState(123);
  const [ghCi, setGhCi] = useState("passing");

  // Tech Docs + Code Assist
  const [docType, setDocType] = useState("api_docs");
  const [docFocus, setDocFocus] = useState("projects");
  const [docResult, setDocResult] = useState<TechDocResult | null>(null);
  const [assistMode, setAssistMode] = useState("debug");
  const [assistPrompt, setAssistPrompt] = useState(
    "This checkout API sometimes returns a 500 error when the user refreshes during payment."
  );
  const [assistResult, setAssistResult] = useState<CodeAssistResult | null>(null);

  const load = useCallback(async () => {
    const [p, tm] = await Promise.all([
      miraApi.listProjects(),
      miraApi.getDeliveryTeam().catch(() => []),
    ]);
    setProjects(p);
    setTeam(tm);
    setSelectedProjectId((prev) => {
      if (prev && p.some((x) => x.id === prev)) return prev;
      return p[0]?.id ?? "";
    });
  }, []);

  const loadSelectedDetails = useCallback(async (projId: string) => {
    if (!projId) {
      setIntel(null);
      setAuditLogs([]);
      return;
    }
    const [intelData, auditData] = await Promise.all([
      miraApi.getProjectIntelligence(projId).catch(() => null),
      miraApi.getProjectAuditLog(projId).catch(() => []),
    ]);
    setIntel(intelData);
    setAuditLogs(auditData);
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  useEffect(() => {
    if (selectedProjectId) {
      void loadSelectedDetails(selectedProjectId);
    }
  }, [selectedProjectId, loadSelectedDetails]);

  const activeProject =
    projects.find((p) => p.id === selectedProjectId) ?? projects[0] ?? null;

  const handleCreateProject = async (e: FormEvent) => {
    e.preventDefault();
    if (!name.trim()) return;
    const created = await miraApi.createProject(
      name.trim(),
      description.trim() || undefined,
      description.trim() || undefined,
      {
        sprint_name: sprintName.trim() || "Sprint 1",
        github_repo: githubRepo.trim() || undefined,
        deadline: deadline.trim() || undefined,
      }
    );
    setName("");
    setDescription("");
    setSelectedProjectId(created.id);
    await load();
    await loadSelectedDetails(created.id);
  };

  const handleAddMilestone = async () => {
    if (!activeProject || !milestoneTitle.trim()) return;
    await miraApi.addMilestone(activeProject.id, milestoneTitle.trim());
    setMilestoneTitle("");
    await load();
  };

  const handleCreateProjectTask = async (e: FormEvent) => {
    e.preventDefault();
    if (!activeProject || !taskTitle.trim()) return;
    await miraApi.createTask(taskTitle.trim(), taskPriority, {
      project_id: activeProject.id,
      ticket_key: ticketKey.trim(),
      task_type: "story",
      required_skills: reqSkills
        .split(",")
        .map((s) => s.trim())
        .filter(Boolean),
      estimated_minutes: estHours * 60,
      scope: "WORK",
    });
    setTaskTitle("");
    await loadSelectedDetails(activeProject.id);
  };

  const handleRecommend = async (taskId: string) => {
    if (!activeProject) return;
    await miraApi.recommendTaskAssignee(activeProject.id, taskId);
    await loadSelectedDetails(activeProject.id);
  };

  const handleDecide = async (recId: string, approved: boolean) => {
    if (!activeProject) return;
    await miraApi.decideTaskAssignee(recId, approved);
    await load();
    await loadSelectedDetails(activeProject.id);
  };

  const handleIngestGitHub = async (e: FormEvent) => {
    e.preventDefault();
    if (!activeProject) return;
    await miraApi.ingestGitHubEvent(activeProject.id, {
      event_type: ghType,
      branch_name: ghBranch.trim(),
      title: ghTitle.trim() || ghType,
      pr_number: ghPrNum,
      ci_status: ghType === "workflow_run" ? ghCi : ghCi,
      merged: ghType === "pull_request.closed",
    });
    await loadSelectedDetails(activeProject.id);
  };

  const handleSyncLocalGit = async () => {
    if (!activeProject) return;
    await miraApi.syncLocalGitActivity(activeProject.id);
    await loadSelectedDetails(activeProject.id);
  };

  const handleAudienceBrief = async () => {
    if (!activeProject) return;
    setAudienceReport(await miraApi.generateAudienceStatus(activeProject.id, audience));
    await loadSelectedDetails(activeProject.id);
  };

  const handleAskCopilot = async (e: FormEvent) => {
    e.preventDefault();
    if (!activeProject || !copilotQuestion.trim()) return;
    setCopilotAnswer(
      await miraApi.askDeliveryCopilot(activeProject.id, copilotQuestion.trim())
    );
  };

  const handleGenerateDoc = async () => {
    if (!activeProject) return;
    setDocResult(
      await miraApi.generateProjectTechDoc(activeProject.id, docType, docFocus.trim())
    );
    await loadSelectedDetails(activeProject.id);
  };

  const handleRunCodeAssist = async (e: FormEvent) => {
    e.preventDefault();
    if (!activeProject || !assistPrompt.trim()) return;
    setAssistResult(
      await miraApi.runProjectCodeAssist(activeProject.id, assistMode, assistPrompt.trim())
    );
    await loadSelectedDetails(activeProject.id);
  };

  return (
    <div className="space-y-6">
      {/* Structured Project Intake */}
      <section className="rounded-2xl glass-panel p-5 space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2 className="text-base font-semibold text-white flex items-center gap-2">
            <FolderKanban className="h-4 w-4 text-violet-400" />
            AI Delivery Copilot ({projects.length} Project{projects.length === 1 ? "" : "s"})
          </h2>
          <span className="text-[11px] text-[#B9B0D0]">
            Human-in-the-loop assignments &bull; Facts vs AI suggestions &bull; Repo-grounded docs
          </span>
        </div>

        <form onSubmit={handleCreateProject} className="grid grid-cols-1 md:grid-cols-6 gap-2.5">
          <input
            type="text"
            value={name}
            onChange={(e) => setName(e.target.value)}
            placeholder="Project name (e.g. E-commerce Checkout Revamp)..."
            className="md:col-span-2 rounded-xl border border-[#34285A] bg-[#0D0920] px-3 py-2 text-xs text-white"
          />
          <input
            type="text"
            value={description}
            onChange={(e) => setDescription(e.target.value)}
            placeholder="Business goal / outcome..."
            className="md:col-span-2 rounded-xl border border-[#34285A] bg-[#0D0920] px-3 py-2 text-xs text-white"
          />
          <input
            type="text"
            value={githubRepo}
            onChange={(e) => setGithubRepo(e.target.value)}
            placeholder="GitHub repo (org/repo)"
            className="rounded-xl border border-[#34285A] bg-[#0D0920] px-3 py-2 text-xs text-white"
          />
          <button
            type="submit"
            className="rounded-xl glass-btn-primary px-3.5 py-2 text-xs font-medium text-white"
          >
            Create Project
          </button>
          <input
            type="text"
            value={sprintName}
            onChange={(e) => setSprintName(e.target.value)}
            placeholder="Sprint name"
            className="rounded-xl border border-[#34285A] bg-[#0D0920] px-3 py-1.5 text-xs text-white"
          />
          <input
            type="text"
            value={deadline}
            onChange={(e) => setDeadline(e.target.value)}
            placeholder="Deadline YYYY-MM-DD"
            className="rounded-xl border border-[#34285A] bg-[#0D0920] px-3 py-1.5 text-xs text-white"
          />
        </form>
      </section>

      {/* Project Switcher */}
      {projects.length > 0 && (
        <div className="flex flex-wrap gap-2">
          {projects.map((p) => (
            <button
              key={p.id}
              type="button"
              onClick={() => {
                setSelectedProjectId(p.id);
                setAudienceReport(null);
                setCopilotAnswer(null);
              }}
              className={`rounded-xl px-3.5 py-2 text-xs font-medium transition border ${
                activeProject?.id === p.id
                  ? "bg-violet-500/25 border-violet-400/50 text-white"
                  : "bg-white/5 border-white/10 text-[#B9B0D0] hover:bg-white/10"
              }`}
            >
              {p.name} ({p.sprint_name || "Sprint 1"})
            </button>
          ))}
        </div>
      )}

      {/* Selected Project Copilot Workspace */}
      {activeProject && (
        <section className="rounded-2xl glass-panel p-5 space-y-5">
          {/* Health & Responsible Metrics Banner */}
          <div className="flex flex-wrap items-start justify-between gap-4">
            <div className="space-y-1">
              <div className="flex flex-wrap items-center gap-2">
                <h3 className="text-base font-semibold text-white">{activeProject.name}</h3>
                <span
                  className={`rounded-full px-2.5 py-0.5 text-[11px] font-medium ${
                    intel?.health_status === "blocked"
                      ? "bg-rose-500/20 text-rose-200 border border-rose-400/30"
                      : intel?.health_status === "at_risk"
                        ? "bg-amber-500/20 text-amber-200 border border-amber-400/30"
                        : "bg-emerald-500/20 text-emerald-200 border border-emerald-400/30"
                  }`}
                >
                  {intel?.health_status || activeProject.health_status || "on_track"}
                </span>
                {activeProject.github_repo && (
                  <span className="rounded-full bg-white/10 px-2.5 py-0.5 text-[11px] text-[#C4B5FD]">
                    {activeProject.github_repo}
                  </span>
                )}
              </div>
              <p className="text-xs text-[#B9B0D0]">
                {intel?.risk_summary || activeProject.description || "Connected delivery intelligence"}
              </p>
            </div>
            {intel && (
              <div className="flex flex-wrap gap-2 text-[11px]">
                <div className="rounded-xl glass-well px-3 py-1.5 text-center">
                  <div className="text-[#82799F]">Completion</div>
                  <div className="font-semibold text-emerald-300">{intel.completion_percent}%</div>
                </div>
                <div className="rounded-xl glass-well px-3 py-1.5 text-center">
                  <div className="text-[#82799F]">CI Pass</div>
                  <div className="font-semibold text-[#F7F4FF]">{intel.metrics.ci_pass_rate_pct}%</div>
                </div>
                <div className="rounded-xl glass-well px-3 py-1.5 text-center">
                  <div className="text-[#82799F]">QA Ready</div>
                  <div className="font-semibold text-[#C4B5FD]">{intel.metrics.ready_for_qa_tasks}</div>
                </div>
                <div className="rounded-xl glass-well px-3 py-1.5 text-center">
                  <div className="text-[#82799F]">Blocked</div>
                  <div className="font-semibold text-amber-300">{intel.metrics.blocked_tasks_count}</div>
                </div>
              </div>
            )}
          </div>

          {/* Copilot Navigation Tabs */}
          <div className="flex flex-wrap gap-2 border-b border-white/10 pb-3">
            {(
              [
                ["overview", "Overview & Status Updates", Sparkles],
                ["tasks", `Tasks & AI Assignment (${intel?.tasks.length ?? 0})`, CheckCircle2],
                ["github", `GitHub & CI/CD (${intel?.recent_events.length ?? 0})`, GitPullRequest],
                ["docs_code", "Docs & Code Copilot", FileCode2],
                ["team_audit", "Team Capacity & Audit", Users],
              ] as const
            ).map(([key, label, Icon]) => (
              <button
                key={key}
                type="button"
                onClick={() => setCopilotTab(key)}
                className={`flex items-center gap-1.5 rounded-xl px-3 py-1.5 text-xs font-medium transition ${
                  copilotTab === key
                    ? "bg-violet-500/30 text-white border border-violet-400/40"
                    : "text-[#B9B0D0] hover:bg-white/5"
                }`}
              >
                <Icon className="h-3.5 w-3.5" />
                {label}
              </button>
            ))}
          </div>

          {/* Tab 1: Overview, Milestones & Audience Updates */}
          {copilotTab === "overview" && (
            <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
              <div className="lg:col-span-5 rounded-xl glass-well p-4 space-y-3 border border-white/10">
                <h4 className="text-xs font-semibold text-white">Milestones</h4>
                <div className="flex gap-2">
                  <input
                    type="text"
                    value={milestoneTitle}
                    onChange={(e) => setMilestoneTitle(e.target.value)}
                    placeholder="Add delivery milestone..."
                    className="flex-1 rounded-lg border border-[#34285A] bg-[#0D0920] px-2.5 py-1.5 text-xs text-white"
                  />
                  <button
                    type="button"
                    onClick={() => void handleAddMilestone()}
                    className="rounded-lg bg-white/10 hover:bg-white/20 px-3 py-1.5 text-xs text-white"
                  >
                    Add
                  </button>
                </div>
                <ul className="space-y-1.5">
                  {activeProject.milestones.map((m) => (
                    <li key={m.id}>
                      <button
                        type="button"
                        onClick={() =>
                          void miraApi
                            .toggleMilestone(activeProject.id, m.id)
                            .then(() => load())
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

              <div className="lg:col-span-7 space-y-4">
                <div className="rounded-xl glass-well p-4 space-y-3 border border-white/10">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <h4 className="text-xs font-semibold text-white">
                      Audience-Aware Status Generator
                    </h4>
                    <div className="flex gap-2">
                      <select
                        value={audience}
                        onChange={(e) => setAudience(e.target.value)}
                        className="rounded-lg border border-[#34285A] bg-[#0D0920] px-2.5 py-1 text-xs text-white"
                      >
                        <option value="developer">Developer (Standup)</option>
                        <option value="team_lead">Team Lead (Sprint)</option>
                        <option value="product_manager">Product Manager</option>
                        <option value="executive">Executive</option>
                        <option value="client">Client Milestone</option>
                      </select>
                      <button
                        type="button"
                        onClick={() => void handleAudienceBrief()}
                        className="rounded-lg glass-btn-primary px-3 py-1 text-xs text-white"
                      >
                        Generate Brief
                      </button>
                    </div>
                  </div>
                  {audienceReport && (
                    <div className="space-y-2 text-xs">
                      <p className="text-[#F7F4FF] font-medium">{audienceReport.summary}</p>
                      <div className="rounded-lg bg-emerald-500/10 border border-emerald-400/20 p-2.5 text-emerald-200">
                        <strong>Verified Facts:</strong> {audienceReport.verified_facts.join(" ")}
                      </div>
                      <div className="rounded-lg bg-violet-500/10 border border-violet-400/20 p-2.5 text-violet-200">
                        <strong>AI Suggestions:</strong> {audienceReport.ai_suggestions.join(" ")}
                      </div>
                    </div>
                  )}
                </div>

                <form
                  onSubmit={handleAskCopilot}
                  className="rounded-xl glass-well p-4 space-y-2 border border-white/10"
                >
                  <h4 className="text-xs font-semibold text-white">Ask Delivery Copilot</h4>
                  <div className="flex gap-2">
                    <input
                      type="text"
                      value={copilotQuestion}
                      onChange={(e) => setCopilotQuestion(e.target.value)}
                      placeholder="e.g. Which tasks are blocking release? Who has capacity?"
                      className="flex-1 rounded-lg border border-[#34285A] bg-[#0D0920] px-3 py-1.5 text-xs text-white"
                    />
                    <button
                      type="submit"
                      className="rounded-lg bg-white/10 hover:bg-white/20 px-3 py-1.5 text-xs text-white"
                    >
                      Ask
                    </button>
                  </div>
                  {copilotAnswer && (
                    <div className="text-xs text-[#E5DEF8] pt-1">
                      <p>{copilotAnswer.answer}</p>
                      <p className="text-[10px] text-[#82799F] mt-1">
                        Citations: {copilotAnswer.citations.join(", ")}
                      </p>
                    </div>
                  )}
                </form>
              </div>
            </div>
          )}

          {/* Tab 2: Tasks & Human-Approved Smart Assignments */}
          {copilotTab === "tasks" && (
            <div className="space-y-4">
              <form onSubmit={handleCreateProjectTask} className="grid grid-cols-1 md:grid-cols-6 gap-2">
                <input
                  type="text"
                  value={ticketKey}
                  onChange={(e) => setTicketKey(e.target.value)}
                  placeholder="Key (PAY-123)"
                  className="rounded-xl border border-[#34285A] bg-[#0D0920] px-3 py-2 text-xs text-white"
                />
                <input
                  type="text"
                  value={taskTitle}
                  onChange={(e) => setTaskTitle(e.target.value)}
                  placeholder="Task title (e.g. Implement refund API)..."
                  className="md:col-span-2 rounded-xl border border-[#34285A] bg-[#0D0920] px-3 py-2 text-xs text-white"
                />
                <input
                  type="text"
                  value={reqSkills}
                  onChange={(e) => setReqSkills(e.target.value)}
                  placeholder="Required skills (comma-separated)"
                  className="rounded-xl border border-[#34285A] bg-[#0D0920] px-3 py-2 text-xs text-white"
                />
                <select
                  value={taskPriority}
                  onChange={(e) => setTaskPriority(e.target.value)}
                  className="rounded-xl border border-[#34285A] bg-[#0D0920] px-2.5 py-2 text-xs text-white"
                >
                  <option value="high">High</option>
                  <option value="medium">Medium</option>
                  <option value="low">Low</option>
                </select>
                <button
                  type="submit"
                  className="rounded-xl glass-btn-primary px-3 py-2 text-xs font-medium text-white"
                >
                  Add Task ({estHours}h)
                </button>
              </form>

              {intel && intel.pending_recommendations.some((r) => r.status === "pending") && (
                <div className="space-y-2">
                  <div className="text-xs font-medium text-amber-200 flex items-center gap-1.5">
                    <AlertTriangle className="h-3.5 w-3.5" />
                    Pending Human Assignment Approvals
                  </div>
                  {intel.pending_recommendations
                    .filter((r) => r.status === "pending")
                    .map((r) => (
                      <div
                        key={r.id}
                        className="rounded-xl glass-well p-3.5 border border-amber-400/30 flex flex-wrap items-center justify-between gap-3 text-xs"
                      >
                        <div className="space-y-0.5 max-w-2xl">
                          <div className="font-semibold text-white">
                            Suggest: {r.recommended_assignee} (Reviewer: {r.recommended_reviewer})
                          </div>
                          <p className="text-[#B9B0D0]">{r.rationale}</p>
                        </div>
                        <div className="flex gap-2">
                          <button
                            type="button"
                            onClick={() => void handleDecide(r.id, true)}
                            className="rounded-lg bg-emerald-500/25 hover:bg-emerald-500/40 px-3 py-1.5 text-xs text-emerald-200"
                          >
                            Approve Assignment
                          </button>
                          <button
                            type="button"
                            onClick={() => void handleDecide(r.id, false)}
                            className="rounded-lg bg-rose-500/20 hover:bg-rose-500/35 px-3 py-1.5 text-xs text-rose-200"
                          >
                            Reject
                          </button>
                        </div>
                      </div>
                    ))}
                </div>
              )}

              <div className="space-y-2">
                {intel?.tasks.map((t) => (
                  <div
                    key={t.id}
                    className="rounded-xl glass-well p-3.5 border border-white/10 flex flex-wrap items-center justify-between gap-2 text-xs"
                  >
                    <div className="space-y-1">
                      <div className="flex flex-wrap items-center gap-2">
                        {t.ticket_key && (
                          <span className="rounded bg-violet-500/25 px-2 py-0.5 text-[10px] font-semibold text-violet-200">
                            {t.ticket_key}
                          </span>
                        )}
                        <span className="font-semibold text-white">{t.title}</span>
                        <span className="rounded-full bg-white/10 px-2 py-0.5 text-[10px] text-[#E5DEF8]">
                          {t.status}
                        </span>
                        {t.linked_branch && (
                          <span className="text-[11px] text-emerald-300 flex items-center gap-1">
                            <GitBranch className="h-3 w-3" /> {t.linked_branch}
                          </span>
                        )}
                      </div>
                      <div className="text-[11px] text-[#B9B0D0]">
                        Assignee: {t.assignee_name || "Unassigned"} &bull; Reviewer:{" "}
                        {t.reviewer_name || "Unassigned"} &bull; CI: {t.ci_status}
                      </div>
                    </div>
                    <div className="flex gap-2">
                      <button
                        type="button"
                        onClick={() => void handleRecommend(t.id)}
                        className="rounded-lg bg-white/10 hover:bg-white/20 px-2.5 py-1.5 text-[11px] text-white"
                      >
                        AI Recommend Assignee
                      </button>
                      {t.status !== "completed" && (
                        <button
                          type="button"
                          onClick={() =>
                            void miraApi
                              .completeTask(t.id)
                              .then(() => loadSelectedDetails(activeProject.id))
                          }
                          className="rounded-lg bg-emerald-500/20 hover:bg-emerald-500/35 px-2.5 py-1.5 text-[11px] text-emerald-200"
                        >
                          QA Sign-Off Done
                        </button>
                      )}
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}

          {/* Tab 3: GitHub & CI/CD Events */}
          {copilotTab === "github" && (
            <div className="space-y-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h4 className="text-xs font-semibold text-white">
                  Ingest GitHub Webhook / Sync Local Repo Activity
                </h4>
                <button
                  type="button"
                  onClick={() => void handleSyncLocalGit()}
                  className="flex items-center gap-1.5 rounded-xl bg-white/10 hover:bg-white/20 px-3 py-1.5 text-xs text-white"
                >
                  <RefreshCw className="h-3.5 w-3.5" /> Sync Local Git Commits
                </button>
              </div>
              <form onSubmit={handleIngestGitHub} className="grid grid-cols-1 md:grid-cols-6 gap-2">
                <select
                  value={ghType}
                  onChange={(e) => setGhType(e.target.value)}
                  className="rounded-xl border border-[#34285A] bg-[#0D0920] px-2.5 py-2 text-xs text-white"
                >
                  <option value="issues.opened">issues.opened</option>
                  <option value="create_branch">create_branch</option>
                  <option value="push">push</option>
                  <option value="pull_request.opened">pull_request.opened</option>
                  <option value="workflow_run">workflow_run (CI)</option>
                  <option value="pull_request.closed">pull_request.closed (merge -&gt; QA)</option>
                  <option value="deployment">deployment</option>
                </select>
                <input
                  type="text"
                  value={ghBranch}
                  onChange={(e) => setGhBranch(e.target.value)}
                  placeholder="Branch (feature/payment-refund-123)"
                  className="md:col-span-2 rounded-xl border border-[#34285A] bg-[#0D0920] px-3 py-2 text-xs text-white"
                />
                <input
                  type="text"
                  value={ghTitle}
                  onChange={(e) => setGhTitle(e.target.value)}
                  placeholder="PR / Commit / Event title"
                  className="md:col-span-2 rounded-xl border border-[#34285A] bg-[#0D0920] px-3 py-2 text-xs text-white"
                />
                <button
                  type="submit"
                  className="rounded-xl glass-btn-primary px-3 py-2 text-xs font-medium text-white"
                >
                  Ingest Event
                </button>
              </form>
              <div className="space-y-2 max-h-72 overflow-y-auto">
                {intel?.recent_events.map((ev) => (
                  <div
                    key={ev.id}
                    className="rounded-xl glass-well p-3 border border-white/10 text-xs flex justify-between gap-2"
                  >
                    <div>
                      <span className="font-semibold text-[#C4B5FD]">{ev.event_type}</span>{" "}
                      <span className="text-[#F7F4FF]">{ev.summary}</span>
                    </div>
                    <span className="text-[11px] text-[#82799F] shrink-0">
                      {ev.actor}
                    </span>
                  </div>
                ))}
              </div>
            </div>
          )}

          {/* Tab 4: Technical Docs & Read-Only Code Assistance */}
          {copilotTab === "docs_code" && (
            <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
              <div className="rounded-xl glass-well p-4 space-y-3 border border-white/10">
                <h4 className="text-xs font-semibold text-white flex items-center gap-1.5">
                  <FileCode2 className="h-3.5 w-3.5 text-emerald-300" />
                  Technical Documentation Generator (Secret-Redacted)
                </h4>
                <div className="flex flex-wrap gap-2">
                  <select
                    value={docType}
                    onChange={(e) => setDocType(e.target.value)}
                    className="rounded-lg border border-[#34285A] bg-[#0D0920] px-2.5 py-1.5 text-xs text-white"
                  >
                    <option value="api_docs">API Documentation</option>
                    <option value="architecture">System Architecture</option>
                    <option value="onboarding">Onboarding Guide</option>
                    <option value="deployment_runbook">Deployment Runbook</option>
                    <option value="release_notes">Release Notes</option>
                    <option value="decision_record">Decision Record (ADR)</option>
                  </select>
                  <input
                    type="text"
                    value={docFocus}
                    onChange={(e) => setDocFocus(e.target.value)}
                    placeholder="Focus module/endpoint..."
                    className="flex-1 rounded-lg border border-[#34285A] bg-[#0D0920] px-2.5 py-1.5 text-xs text-white"
                  />
                  <button
                    type="button"
                    onClick={() => void handleGenerateDoc()}
                    className="rounded-lg glass-btn-primary px-3 py-1.5 text-xs text-white"
                  >
                    Generate Doc
                  </button>
                </div>
                {docResult && (
                  <pre className="whitespace-pre-wrap text-[11px] text-[#E5DEF8] bg-[#0D0920] rounded-xl p-3 border border-[#34285A] max-h-64 overflow-y-auto">
                    {docResult.markdown}
                  </pre>
                )}
              </div>

              <form
                onSubmit={handleRunCodeAssist}
                className="rounded-xl glass-well p-4 space-y-3 border border-white/10"
              >
                <h4 className="text-xs font-semibold text-white flex items-center gap-1.5">
                  <Code2 className="h-3.5 w-3.5 text-violet-300" />
                  Repo Code Assistant (Read-Only)
                </h4>
                <div className="flex gap-2">
                  <select
                    value={assistMode}
                    onChange={(e) => setAssistMode(e.target.value)}
                    className="rounded-lg border border-[#34285A] bg-[#0D0920] px-2.5 py-1.5 text-xs text-white"
                  >
                    <option value="debug">Debug Error / Stack Trace</option>
                    <option value="explain">Explain Code</option>
                    <option value="review">Code Review</option>
                    <option value="refactor">Refactor Guidance</option>
                    <option value="test_cases">Generate Test Cases</option>
                  </select>
                  <button
                    type="submit"
                    className="ml-auto rounded-lg glass-btn-primary px-3 py-1.5 text-xs text-white"
                  >
                    Analyze
                  </button>
                </div>
                <textarea
                  rows={2}
                  value={assistPrompt}
                  onChange={(e) => setAssistPrompt(e.target.value)}
                  className="w-full rounded-lg border border-[#34285A] bg-[#0D0920] px-3 py-2 text-xs text-white"
                />
                {assistResult && (
                  <div className="space-y-2 text-xs">
                    <p className="text-[#F7F4FF]">{assistResult.analysis}</p>
                    <pre className="whitespace-pre-wrap text-[11px] text-emerald-200 bg-[#0D0920] rounded-xl p-3 border border-[#34285A]">
                      {assistResult.suggested_snippet}
                    </pre>
                  </div>
                )}
              </form>
            </div>
          )}

          {/* Tab 5: Team Capacity & Audit Trail */}
          {copilotTab === "team_audit" && (
            <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
              <div className="space-y-2">
                <h4 className="text-xs font-semibold text-white">Team Skills & Sprint Capacity</h4>
                {team.map((tm) => (
                  <div
                    key={tm.id}
                    className="rounded-xl glass-well p-3 border border-white/10 text-xs flex justify-between items-center gap-2"
                  >
                    <div>
                      <div className="font-semibold text-white">
                        {tm.name} &bull; {tm.experience_level}
                      </div>
                      <div className="text-[11px] text-[#B9B0D0]">{tm.role}</div>
                    </div>
                    <div className="text-right text-[11px]">
                      <div className="text-emerald-300">
                        {Math.max(0, tm.sprint_capacity_hours - tm.assigned_hours)}h free /{" "}
                        {tm.sprint_capacity_hours}h
                      </div>
                      <div className="text-[#82799F]">{tm.availability_status}</div>
                    </div>
                  </div>
                ))}
              </div>
              <div className="space-y-2">
                <h4 className="text-xs font-semibold text-white flex items-center gap-1.5">
                  <ShieldCheck className="h-3.5 w-3.5 text-emerald-300" />
                  Delivery Audit Log ({auditLogs.length})
                </h4>
                <div className="space-y-2 max-h-64 overflow-y-auto">
                  {auditLogs.map((a) => (
                    <div
                      key={a.id}
                      className="rounded-xl glass-well p-3 border border-white/10 text-xs space-y-0.5"
                    >
                      <div className="flex justify-between text-[11px]">
                        <span className="font-semibold text-[#C4B5FD]">{a.action}</span>
                        <span className="rounded bg-white/10 px-1.5 py-0.5 text-[10px] text-[#E5DEF8]">
                          {a.fact_vs_suggestion}
                        </span>
                      </div>
                      <p className="text-[#E5DEF8]">{a.detail}</p>
                    </div>
                  ))}
                </div>
              </div>
            </div>
          )}
        </section>
      )}
    </div>
  );
}

type ReminderTab = "reminders" | "calendar" | "followups" | "preferences";

export function RemindersView() {
  const [activeTab, setActiveTab] = useState<ReminderTab>("reminders");
  const [reminders, setReminders] = useState<ReminderItem[]>([]);
  const [prefs, setPrefs] = useState<SchedulingPreferenceData | null>(null);
  const [approvals, setApprovals] = useState<SchedulingApprovalItem[]>([]);
  const [metricsData, setMetricsData] = useState<SchedulingMetricsData | null>(null);
  const [availability, setAvailability] = useState<AvailabilityResult | null>(null);
  const [proposals, setProposals] = useState<EventProposalItem[]>([]);
  const [followups, setFollowups] = useState<FollowupRuleItem[]>([]);

  // NL Interpret + Form inputs
  const [nlMessage, setNlMessage] = useState("");
  const [nlProposal, setNlProposal] = useState<InterpretScheduleProposal | null>(null);
  const [title, setTitle] = useState("");
  const [dueAt, setDueAt] = useState(() => {
    const dt = new Date(Date.now() + 3600 * 1000);
    return dt.toISOString().slice(0, 16);
  });
  const [recurrence, setRecurrence] = useState("once");
  const [priority, setPriority] = useState("medium");
  const [escalation, setEscalation] = useState(false);

  // Follow-up & Prefs forms
  const [fuTitle, setFuTitle] = useState("");
  const [fuRecipient, setFuRecipient] = useState("");
  const [fuDays, setFuDays] = useState(3);
  const [workStart, setWorkStart] = useState("09:00");
  const [workEnd, setWorkEnd] = useState("18:00");
  const [noMeetingsBefore, setNoMeetingsBefore] = useState("10:00");

  const load = useCallback(async () => {
    const [rems, pr, apps, met, propsList, fuList] = await Promise.all([
      miraApi.listReminders(),
      miraApi.getSchedulingPreferences().catch(() => null),
      miraApi.listSchedulingApprovals().catch(() => []),
      miraApi.getSchedulingMetrics().catch(() => null),
      miraApi.listEventProposals().catch(() => []),
      miraApi.listFollowups().catch(() => []),
    ]);
    setReminders(rems);
    if (pr) {
      setPrefs(pr);
      setWorkStart(pr.work_start);
      setWorkEnd(pr.work_end);
      setNoMeetingsBefore(pr.no_meetings_before);
    }
    setApprovals(apps);
    setMetricsData(met);
    setProposals(propsList);
    setFollowups(fuList);
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  const handleInterpret = async (e: FormEvent) => {
    e.preventDefault();
    if (!nlMessage.trim()) return;
    setNlProposal(await miraApi.interpretSchedule(nlMessage.trim(), prefs?.timezone));
  };

  const handleConfirmNlProposal = async () => {
    if (!nlProposal) return;
    await miraApi.createReminder(
      nlProposal.action.title,
      nlProposal.action.due_at_utc,
      nlProposal.action.recurrence,
      {
        rrule: nlProposal.action.rrule,
        timezone_iana: nlProposal.action.timezone,
      }
    );
    setNlProposal(null);
    setNlMessage("");
    await load();
  };

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    if (!title.trim()) return;
    await miraApi.createReminder(
      title.trim(),
      new Date(dueAt).toISOString(),
      recurrence,
      { priority, escalation_enabled: escalation, timezone_iana: prefs?.timezone ?? "Asia/Kolkata" }
    );
    setTitle("");
    await load();
  };

  const handleCheckAvailability = async () => {
    setAvailability(await miraApi.checkCalendarAvailability(30));
  };

  const handleProposeSlot = async (startUtc: string, endUtc: string) => {
    await miraApi.createEventProposal({
      title: "Scheduled Sync (MIRA Copilot)",
      starts_at: startUtc,
      ends_at: endUtc,
    });
    await load();
  };

  const handleCreateFollowup = async (e: FormEvent) => {
    e.preventDefault();
    if (!fuTitle.trim()) return;
    await miraApi.createFollowupRule({
      title: fuTitle.trim(),
      recipient: fuRecipient.trim(),
      wait_business_days: fuDays,
    });
    setFuTitle("");
    setFuRecipient("");
    await load();
  };

  const handleSavePrefs = async (e: FormEvent) => {
    e.preventDefault();
    await miraApi.updateSchedulingPreferences({
      work_start: workStart,
      work_end: workEnd,
      no_meetings_before: noMeetingsBefore,
    });
    await load();
  };

  return (
    <div className="space-y-6">
      <section className="rounded-2xl glass-panel p-5 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h2 className="text-base font-semibold text-white flex items-center gap-2">
              <Bell className="h-4 w-4 text-amber-400" />
              Scheduling &amp; Reminder Control Plane
            </h2>
            <p className="text-[11px] text-[#B9B0D0]">
              Zone: {prefs?.timezone ?? "Asia/Kolkata"} &bull; Durable Occurrences &bull; RFC 5545 RRULE &bull; Hash-Bound Approvals
            </p>
          </div>
          {prefs && (
            <button
              type="button"
              onClick={() => void miraApi.toggleSchedulingPause(!prefs.global_paused).then(() => load())}
              className={`rounded-xl px-3 py-1.5 text-xs font-medium border ${
                prefs.global_paused
                  ? "bg-amber-500/25 border-amber-400/40 text-amber-200"
                  : "bg-white/5 border-white/15 text-[#E5DEF8]"
              }`}
            >
              {prefs.global_paused ? "Automation Paused (Resume)" : "Pause All Dispatch"}
            </button>
          )}
        </div>

        <div className="flex flex-wrap gap-2 border-b border-white/10 pb-3">
          {(
            [
              ["reminders", `Reminders (${reminders.length})`],
              ["calendar", `Calendar & Approvals (${approvals.length})`],
              ["followups", `Business-Day Follow-Ups (${followups.length})`],
              ["preferences", "Preferences & Delivery Ledger"],
            ] as const
          ).map(([tabKey, label]) => (
            <button
              key={tabKey}
              type="button"
              onClick={() => setActiveTab(tabKey)}
              className={`rounded-xl px-3 py-1.5 text-xs font-medium transition ${
                activeTab === tabKey
                  ? "bg-violet-500/30 text-white border border-violet-400/40"
                  : "text-[#B9B0D0] hover:bg-white/5"
              }`}
            >
              {label}
            </button>
          ))}
        </div>

        {/* Tab 1: NL Interpreter + Smart Reminders */}
        {activeTab === "reminders" && (
          <div className="space-y-4">
            <form onSubmit={handleInterpret} className="flex flex-wrap gap-2">
              <input
                type="text"
                value={nlMessage}
                onChange={(e) => setNlMessage(e.target.value)}
                placeholder="Ask naturally: 'Remind me to practice DSA every Monday, Wednesday and Friday at 7 PM'..."
                className="flex-1 min-w-[240px] rounded-xl border border-[#34285A] bg-[#0D0920] px-3.5 py-2 text-xs text-white"
              />
              <button
                type="submit"
                className="rounded-xl bg-white/10 hover:bg-white/20 px-3.5 py-2 text-xs text-white"
              >
                Interpret Intent
              </button>
            </form>

            {nlProposal && (
              <div className="rounded-xl glass-well p-3.5 border border-violet-400/30 text-xs flex flex-wrap items-center justify-between gap-2">
                <div>
                  <span className="font-semibold text-[#C4B5FD]">{nlProposal.intent}</span>:{" "}
                  <strong className="text-white">{nlProposal.action.title}</strong> ({nlProposal.action.timezone}{" "}
                  {nlProposal.action.local_time}
                  {nlProposal.action.rrule ? ` • ${nlProposal.action.rrule}` : ""})
                </div>
                <button
                  type="button"
                  onClick={() => void handleConfirmNlProposal()}
                  className="rounded-lg glass-btn-primary px-3 py-1.5 text-xs text-white"
                >
                  Confirm &amp; Schedule
                </button>
              </div>
            )}

            <form onSubmit={handleSubmit} className="flex flex-wrap gap-2 items-center">
              <input
                type="text"
                value={title}
                onChange={(e) => setTitle(e.target.value)}
                placeholder="Reminder title..."
                className="flex-1 min-w-[180px] rounded-xl border border-[#34285A] bg-[#0D0920] px-3 py-2 text-xs text-white"
              />
              <input
                type="datetime-local"
                value={dueAt}
                onChange={(e) => setDueAt(e.target.value)}
                className="rounded-xl border border-[#34285A] bg-[#0D0920] px-3 py-2 text-xs text-white"
              />
              <select
                value={recurrence}
                onChange={(e) => setRecurrence(e.target.value)}
                className="rounded-xl border border-[#34285A] bg-[#0D0920] px-3 py-2 text-xs text-[#F7F4FF]"
              >
                <option value="once">once</option>
                <option value="daily">daily</option>
                <option value="weekly">weekly</option>
              </select>
              <select
                value={priority}
                onChange={(e) => setPriority(e.target.value)}
                className="rounded-xl border border-[#34285A] bg-[#0D0920] px-3 py-2 text-xs text-[#F7F4FF]"
              >
                <option value="low">low</option>
                <option value="medium">medium</option>
                <option value="high">high</option>
                <option value="critical">critical</option>
              </select>
              <label className="flex items-center gap-1.5 text-[11px] text-[#B9B0D0]">
                <input
                  type="checkbox"
                  checked={escalation}
                  onChange={(e) => setEscalation(e.target.checked)}
                  className="accent-violet-500"
                />
                Escalate
              </label>
              <button
                type="submit"
                className="rounded-xl glass-btn-primary px-3.5 py-2 text-xs font-medium text-white"
              >
                Schedule
              </button>
            </form>

            <ul className="space-y-2">
              {reminders.map((r) => (
                <li
                  key={r.id}
                  className="flex flex-wrap items-center justify-between gap-2 rounded-xl glass-well px-3.5 py-2.5 text-xs"
                >
                  <div>
                    <p className={r.status === "completed" ? "line-through text-[#82799F]" : "text-[#F7F4FF] font-medium"}>
                      {r.title} {r.priority && <span className="text-[10px] text-[#C4B5FD]">[{r.priority}]</span>}
                    </p>
                    <p className="text-[11px] text-[#B9B0D0]">
                      Due: {new Date(r.due_at).toLocaleString()} &bull; {r.rrule || r.recurrence} &bull; {r.status}
                      {r.suppress_reason ? ` (${r.suppress_reason})` : ""}
                    </p>
                  </div>
                  <div className="flex gap-1.5">
                    {r.status !== "completed" && (
                      <>
                        <button
                          type="button"
                          onClick={() => void miraApi.snoozeReminder(r.id, 15).then(() => load())}
                          className="rounded-lg bg-white/10 hover:bg-white/20 px-2.5 py-1 text-[11px] text-white"
                        >
                          Snooze 15m
                        </button>
                        <button
                          type="button"
                          onClick={() => void miraApi.completeReminder(r.id).then(() => load())}
                          className="rounded-lg bg-emerald-500/15 text-emerald-300 border border-emerald-500/30 px-2.5 py-1 text-[11px]"
                        >
                          Complete
                        </button>
                      </>
                    )}
                    <button
                      type="button"
                      onClick={() => void miraApi.deleteReminder(r.id).then(() => load())}
                      className="rounded-lg bg-rose-500/15 text-rose-200 px-2 py-1 text-[11px]"
                    >
                      Delete
                    </button>
                  </div>
                </li>
              ))}
            </ul>
          </div>
        )}

        {/* Tab 2: Calendar Availability & Approval Inbox */}
        {activeTab === "calendar" && (
          <div className="space-y-4">
            <div className="flex items-center justify-between">
              <h3 className="text-xs font-semibold text-white">Find Conflict-Free Slots</h3>
              <button
                type="button"
                onClick={() => void handleCheckAvailability()}
                className="rounded-xl glass-btn-primary px-3.5 py-1.5 text-xs text-white"
              >
                Find 30m Free Slots
              </button>
            </div>
            {availability && (
              <div className="grid grid-cols-1 md:grid-cols-3 gap-2.5">
                {availability.slots.map((sl, idx) => (
                  <div key={idx} className="rounded-xl glass-well p-3 border border-white/10 text-xs space-y-1.5">
                    <div className="font-semibold text-white">{sl.start_local}</div>
                    <p className="text-[11px] text-[#B9B0D0]">{sl.rationale}</p>
                    <button
                      type="button"
                      onClick={() => void handleProposeSlot(sl.start_utc, sl.end_utc)}
                      className="rounded-lg bg-violet-500/25 hover:bg-violet-500/40 px-2.5 py-1 text-[11px] text-white"
                    >
                      Create Approval Proposal
                    </button>
                  </div>
                ))}
              </div>
            )}

            {approvals.length > 0 && (
              <div className="space-y-2">
                <h3 className="text-xs font-semibold text-amber-200">
                  Approval Inbox (Hash-Bound External Writes)
                </h3>
                {approvals.map((a) => (
                  <div
                    key={a.id}
                    className="rounded-xl glass-well p-3 border border-amber-400/30 flex flex-wrap items-center justify-between gap-2 text-xs"
                  >
                    <div>
                      <div className="font-semibold text-white">{a.summary}</div>
                      {a.conflict_detected && (
                        <div className="text-[11px] text-rose-300">{a.conflict_details}</div>
                      )}
                    </div>
                    <div className="flex gap-2">
                      <button
                        type="button"
                        onClick={() =>
                          void miraApi
                            .decideSchedulingApproval(a.kind, a.id, false, a.action_hash)
                            .then(() => load())
                        }
                        className="rounded-lg bg-rose-500/20 px-2.5 py-1 text-rose-200"
                      >
                        Reject
                      </button>
                      <button
                        type="button"
                        onClick={() =>
                          void miraApi
                            .decideSchedulingApproval(a.kind, a.id, true, a.action_hash)
                            .then(() => load())
                        }
                        className="rounded-lg bg-emerald-500/25 px-2.5 py-1 text-emerald-100"
                      >
                        Approve Exact Action
                      </button>
                    </div>
                  </div>
                ))}
              </div>
            )}

            {proposals.length > 0 && (
              <div className="space-y-1.5 text-xs">
                <div className="text-[#B9B0D0] font-medium">Calendar Proposals History</div>
                {proposals.map((p) => (
                  <div key={p.id} className="rounded-lg glass-well px-3 py-2 flex justify-between">
                    <span className="text-white">{p.title}</span>
                    <span className="text-[#C4B5FD]">{p.status}</span>
                  </div>
                ))}
              </div>
            )}
          </div>
        )}

        {/* Tab 3: Business-Day Follow-Ups */}
        {activeTab === "followups" && (
          <div className="space-y-4">
            <form onSubmit={handleCreateFollowup} className="grid grid-cols-1 md:grid-cols-5 gap-2">
              <input
                type="text"
                value={fuTitle}
                onChange={(e) => setFuTitle(e.target.value)}
                placeholder="Follow-up subject (e.g. Client Demo Confirmation)"
                className="md:col-span-2 rounded-xl border border-[#34285A] bg-[#0D0920] px-3 py-2 text-xs text-white"
              />
              <input
                type="text"
                value={fuRecipient}
                onChange={(e) => setFuRecipient(e.target.value)}
                placeholder="Recipient email"
                className="rounded-xl border border-[#34285A] bg-[#0D0920] px-3 py-2 text-xs text-white"
              />
              <input
                type="number"
                min={1}
                max={30}
                value={fuDays}
                onChange={(e) => setFuDays(Number(e.target.value))}
                className="rounded-xl border border-[#34285A] bg-[#0D0920] px-3 py-2 text-xs text-white"
                title="Business days to wait"
              />
              <button
                type="submit"
                className="rounded-xl glass-btn-primary px-3 py-2 text-xs font-medium text-white"
              >
                Create Rule
              </button>
            </form>
            <div className="space-y-2">
              {followups.map((f) => (
                <div key={f.id} className="rounded-xl glass-well p-3 border border-white/10 text-xs flex justify-between items-center gap-2">
                  <div>
                    <div className="font-semibold text-white">
                      {f.title} ({f.wait_business_days} business days)
                    </div>
                    <div className="text-[11px] text-[#B9B0D0]">
                      Status: {f.status} {f.auto_reply_detected ? "• Ignored OOO auto-reply" : ""} &bull; Deadline:{" "}
                      {new Date(f.deadline_at).toLocaleDateString()}
                    </div>
                  </div>
                  {f.status === "waiting" && (
                    <button
                      type="button"
                      onClick={() =>
                        void miraApi.evaluateFollowupRule(f.id, "", true).then(() => load())
                      }
                      className="rounded-lg bg-white/10 hover:bg-white/20 px-2.5 py-1 text-[11px] text-white"
                    >
                      Trigger Draft Check
                    </button>
                  )}
                </div>
              ))}
            </div>
          </div>
        )}

        {/* Tab 4: Preferences & Delivery Metrics */}
        {activeTab === "preferences" && (
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
            <form onSubmit={handleSavePrefs} className="rounded-xl glass-well p-4 border border-white/10 space-y-3 text-xs">
              <div className="font-semibold text-white">Working Hours &amp; Constraints</div>
              <div className="grid grid-cols-3 gap-2">
                <input
                  type="text"
                  value={workStart}
                  onChange={(e) => setWorkStart(e.target.value)}
                  className="rounded-lg border border-[#34285A] bg-[#0D0920] px-2.5 py-1.5 text-white"
                />
                <input
                  type="text"
                  value={workEnd}
                  onChange={(e) => setWorkEnd(e.target.value)}
                  className="rounded-lg border border-[#34285A] bg-[#0D0920] px-2.5 py-1.5 text-white"
                />
                <input
                  type="text"
                  value={noMeetingsBefore}
                  onChange={(e) => setNoMeetingsBefore(e.target.value)}
                  className="rounded-lg border border-[#34285A] bg-[#0D0920] px-2.5 py-1.5 text-white"
                />
              </div>
              <button type="submit" className="rounded-lg glass-btn-primary px-3 py-1.5 text-white">
                Save Scheduling Policy
              </button>
            </form>

            {metricsData && (
              <div className="rounded-xl glass-well p-4 border border-white/10 space-y-2 text-xs">
                <div className="font-semibold text-white">Idempotent Delivery Ledger &amp; Metrics</div>
                <div className="text-[#B9B0D0]">
                  Scheduled: {metricsData.metrics.reminders_scheduled} &bull; Triggered:{" "}
                  {metricsData.metrics.reminders_triggered} &bull; Suppressed:{" "}
                  {metricsData.metrics.reminders_suppressed} &bull; Deliveries:{" "}
                  {metricsData.metrics.deliveries_logged}
                </div>
                <div className="max-h-36 overflow-y-auto space-y-1">
                  {metricsData.deliveries.slice(0, 6).map((d) => (
                    <div key={d.id} className="rounded bg-black/30 px-2.5 py-1 text-[11px] text-[#E5DEF8]">
                      [{d.channel}] {d.status} &bull; key={d.idempotency_key.slice(0, 18)}...
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>
        )}
      </section>
    </div>
  );
}

type InsightStudioTab = "capture" | "ranked" | "reports" | "claims";

export function InsightsView() {
  const [insights, setInsights] = useState<InsightsData | null>(null);
  const [studioTab, setStudioTab] = useState<InsightStudioTab>("capture");
  const [workActivities, setWorkActivities] = useState<WorkActivityItem[]>([]);
  const [blockers, setBlockers] = useState<WorkBlockerItem[]>([]);
  const [ranked, setRanked] = useState<ProactiveInsightItem[]>([]);
  const [claims, setClaims] = useState<AchievementClaimItem[]>([]);
  const [reports, setReports] = useState<WorkReportItem[]>([]);
  const [studioError, setStudioError] = useState<string | null>(null);

  // Capture inputs
  const [waSummary, setWaSummary] = useState("");
  const [waProject, setWaProject] = useState("");
  const [waOutcome, setWaOutcome] = useState("");

  // Claim inputs
  const [claimTitle, setClaimTitle] = useState("");
  const [claimText, setClaimText] = useState("");
  const [claimType, setClaimType] = useState("delivery");

  const loadAll = useCallback(async () => {
    const [base, acts, blks, rnk, cls, reps] = await Promise.all([
      miraApi.getInsights(),
      miraApi.listWorkActivities().catch(() => []),
      miraApi.listWorkBlockers().catch(() => []),
      miraApi.listRankedInsights().catch(() => []),
      miraApi.listClaims().catch(() => []),
      miraApi.listWorkReports().catch(() => []),
    ]);
    setInsights(base);
    setWorkActivities(acts);
    setBlockers(blks);
    setRanked(rnk);
    setClaims(cls);
    setReports(reps);
  }, []);

  useEffect(() => {
    void loadAll();
  }, [loadAll]);

  const handleCaptureWork = async (e: FormEvent) => {
    e.preventDefault();
    setStudioError(null);
    if (!waSummary.trim()) return;
    await miraApi.captureWorkActivity({
      summary: waSummary.trim(),
      project_ref: waProject.trim(),
      outcome: waOutcome.trim(),
      capture_method: "text",
    });
    setWaSummary("");
    setWaProject("");
    setWaOutcome("");
    await loadAll();
  };

  const handleCreateClaim = async (e: FormEvent) => {
    e.preventDefault();
    setStudioError(null);
    if (!claimTitle.trim() || !claimText.trim()) return;
    const confirmedEv = workActivities
      .filter((a) => a.verification_status === "confirmed")
      .slice(0, 3)
      .map((a) => a.id);
    await miraApi.createClaim({
      title: claimTitle.trim(),
      claim_text: claimText.trim(),
      claim_type: claimType,
      evidence_ids: confirmedEv,
    });
    setClaimTitle("");
    setClaimText("");
    await loadAll();
  };

  const handleConfirmClaim = async (id: string) => {
    setStudioError(null);
    try {
      await miraApi.updateClaim(id, { verification_status: "confirmed" });
      await loadAll();
    } catch (err) {
      setStudioError(err instanceof Error ? err.message : "Failed to confirm claim");
    }
  };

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

      {/* Evidence-First Work Intelligence & Appraisal Studio */}
      <section className="rounded-2xl glass-panel p-5 space-y-4">
        <div className="flex flex-wrap gap-2 border-b border-white/10 pb-3">
          {(
            [
              ["capture", `Work Capture & Review (${workActivities.length})`],
              ["ranked", `Ranked Insights & Blockers (${ranked.length}/${blockers.filter((b) => b.status === "active").length})`],
              ["reports", `Weekly & Appraisal Reports (${reports.length})`],
              ["claims", `Achievement Claim Ledger (${claims.length})`],
            ] as const
          ).map(([key, label]) => (
            <button
              key={key}
              type="button"
              onClick={() => setStudioTab(key)}
              className={`rounded-xl px-3 py-1.5 text-xs font-medium transition ${
                studioTab === key
                  ? "bg-violet-500/30 text-white border border-violet-400/40"
                  : "text-[#B9B0D0] hover:bg-white/5"
              }`}
            >
              {label}
            </button>
          ))}
        </div>

        {studioError && (
          <div className="rounded-xl border border-rose-400/40 bg-rose-500/15 px-3.5 py-2 text-xs text-rose-200">
            {studioError}
          </div>
        )}

        {/* Tab 1: Daily Work Capture & Confirmation */}
        {studioTab === "capture" && (
          <div className="space-y-4">
            <form onSubmit={handleCaptureWork} className="grid grid-cols-1 md:grid-cols-6 gap-2">
              <input
                type="text"
                value={waSummary}
                onChange={(e) => setWaSummary(e.target.value)}
                placeholder="Work update (e.g. Fixed Calfrac report refresh joins; waiting for David review)..."
                className="md:col-span-3 rounded-xl border border-[#34285A] bg-[#0D0920] px-3 py-2 text-xs text-white"
              />
              <input
                type="text"
                value={waProject}
                onChange={(e) => setWaProject(e.target.value)}
                placeholder="Project ref (optional)"
                className="rounded-xl border border-[#34285A] bg-[#0D0920] px-3 py-2 text-xs text-white"
              />
              <input
                type="text"
                value={waOutcome}
                onChange={(e) => setWaOutcome(e.target.value)}
                placeholder="Measured outcome (optional)"
                className="rounded-xl border border-[#34285A] bg-[#0D0920] px-3 py-2 text-xs text-white"
              />
              <button
                type="submit"
                className="rounded-xl glass-btn-primary px-3 py-2 text-xs font-medium text-white"
              >
                Capture Work
              </button>
            </form>

            <div className="space-y-2">
              {workActivities.map((a) => (
                <div
                  key={a.id}
                  className="rounded-xl glass-well p-3 border border-white/10 text-xs flex flex-wrap items-center justify-between gap-2"
                >
                  <div>
                    <div className="font-semibold text-white">
                      {a.summary}{" "}
                      <span className="rounded bg-white/10 px-1.5 py-0.5 text-[10px] text-[#C4B5FD]">
                        Class {a.evidence_class} &bull; {a.verification_status}
                      </span>
                    </div>
                    <div className="text-[11px] text-[#B9B0D0]">
                      Project: {a.project_ref || "Unassigned"} &bull; Outcome: {a.outcome || "None recorded"}
                    </div>
                  </div>
                  {a.verification_status === "unverified" && (
                    <div className="flex gap-1.5">
                      <button
                        type="button"
                        onClick={() =>
                          void miraApi
                            .updateWorkActivity(a.id, { verification_status: "confirmed" })
                            .then(() => loadAll())
                        }
                        className="rounded-lg bg-emerald-500/20 px-2.5 py-1 text-emerald-200"
                      >
                        Confirm
                      </button>
                      <button
                        type="button"
                        onClick={() =>
                          void miraApi
                            .updateWorkActivity(a.id, { verification_status: "rejected" })
                            .then(() => loadAll())
                        }
                        className="rounded-lg bg-rose-500/20 px-2.5 py-1 text-rose-200"
                      >
                        Reject
                      </button>
                    </div>
                  )}
                </div>
              ))}
            </div>
          </div>
        )}

        {/* Tab 2: Weighted Ranked Insights & Blocker Lifecycle */}
        {studioTab === "ranked" && (
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
            <div className="space-y-2">
              <div className="text-xs font-semibold text-white">Weighted Ranked Insights</div>
              {ranked.map((r) => (
                <div key={r.id} className="rounded-xl glass-well p-3 border border-white/10 text-xs space-y-1.5">
                  <div className="flex justify-between">
                    <span className="font-semibold text-white">{r.title}</span>
                    <span className="rounded bg-violet-500/25 px-2 py-0.5 text-[10px] text-violet-200">
                      Score {r.priority_score} ({r.severity})
                    </span>
                  </div>
                  <p className="text-[#B9B0D0]">{r.summary}</p>
                  <p className="text-[11px] text-[#82799F]">Why: {r.why_it_matters}</p>
                  <div className="flex gap-1.5 pt-1">
                    {(["accept", "snooze", "dismiss", "mark_incorrect"] as const).map((act) => (
                      <button
                        key={act}
                        type="button"
                        onClick={() => void miraApi.feedbackInsight(r.id, act).then(() => loadAll())}
                        className="rounded bg-white/10 hover:bg-white/20 px-2 py-0.5 text-[10px] text-white"
                      >
                        {act}
                      </button>
                    ))}
                  </div>
                </div>
              ))}
            </div>

            <div className="space-y-2">
              <div className="text-xs font-semibold text-white">Active &amp; Past Blockers</div>
              {blockers.map((b) => (
                <div key={b.id} className="rounded-xl glass-well p-3 border border-white/10 text-xs flex justify-between items-center gap-2">
                  <div>
                    <div className="font-semibold text-white">{b.title}</div>
                    <div className="text-[11px] text-[#B9B0D0]">
                      Owner: {b.owner} &bull; ETA: {b.eta} &bull; Status: {b.status}
                    </div>
                  </div>
                  {b.status === "active" && (
                    <button
                      type="button"
                      onClick={() =>
                        void miraApi
                          .updateWorkBlocker(b.id, { status: "resolved" })
                          .then(() => loadAll())
                      }
                      className="rounded-lg bg-emerald-500/20 px-2.5 py-1 text-[11px] text-emerald-200"
                    >
                      Mark Resolved
                    </button>
                  )}
                </div>
              ))}
            </div>
          </div>
        )}

        {/* Tab 3: Weekly & Appraisal Reports + DOCX Export */}
        {studioTab === "reports" && (
          <div className="space-y-4">
            <div className="flex flex-wrap gap-2">
              <button
                type="button"
                onClick={() => void miraApi.generateWeeklyReport().then(() => loadAll())}
                className="rounded-xl glass-btn-primary px-3.5 py-2 text-xs text-white"
              >
                Generate Weekly Report Draft
              </button>
              <button
                type="button"
                onClick={() => void miraApi.generateAppraisalReport("quarterly").then(() => loadAll())}
                className="rounded-xl bg-white/10 hover:bg-white/20 px-3.5 py-2 text-xs text-white"
              >
                Generate Quarterly Appraisal Draft
              </button>
            </div>
            <div className="space-y-3">
              {reports.map((rep) => (
                <div key={rep.id} className="rounded-xl glass-well p-4 border border-white/10 space-y-2 text-xs">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="font-semibold text-white">
                      {rep.report_type.toUpperCase()} v{rep.version} ({rep.period_start} → {rep.period_end}, {rep.timezone})
                    </span>
                    <div className="flex gap-2">
                      {rep.status === "draft" && (
                        <button
                          type="button"
                          onClick={() => void miraApi.confirmWorkReport(rep.id).then(() => loadAll())}
                          className="rounded-lg bg-emerald-500/20 px-2.5 py-1 text-emerald-200"
                        >
                          Confirm Version
                        </button>
                      )}
                      <button
                        type="button"
                        onClick={() =>
                          void miraApi.downloadWorkReportDocx(
                            rep.id,
                            `mira-${rep.report_type}-v${rep.version}.docx`
                          )
                        }
                        className="rounded-lg bg-violet-500/25 hover:bg-violet-500/40 px-2.5 py-1 text-white"
                      >
                        Export DOCX
                      </button>
                    </div>
                  </div>
                  <pre className="whitespace-pre-wrap text-[11px] text-[#E5DEF8] bg-[#0D0920] rounded-lg p-3 border border-[#34285A]">
                    {rep.sections_json}
                  </pre>
                </div>
              ))}
            </div>
          </div>
        )}

        {/* Tab 4: Achievement Claim Ledger */}
        {studioTab === "claims" && (
          <div className="space-y-4">
            <form onSubmit={handleCreateClaim} className="grid grid-cols-1 md:grid-cols-6 gap-2">
              <input
                type="text"
                value={claimTitle}
                onChange={(e) => setClaimTitle(e.target.value)}
                placeholder="Achievement title..."
                className="md:col-span-2 rounded-xl border border-[#34285A] bg-[#0D0920] px-3 py-2 text-xs text-white"
              />
              <input
                type="text"
                value={claimText}
                onChange={(e) => setClaimText(e.target.value)}
                placeholder="Evidence-backed contribution & outcome..."
                className="md:col-span-2 rounded-xl border border-[#34285A] bg-[#0D0920] px-3 py-2 text-xs text-white"
              />
              <select
                value={claimType}
                onChange={(e) => setClaimType(e.target.value)}
                className="rounded-xl border border-[#34285A] bg-[#0D0920] px-2.5 py-2 text-xs text-white"
              >
                <option value="delivery">delivery</option>
                <option value="reliability">reliability</option>
                <option value="efficiency">efficiency</option>
                <option value="ownership">ownership</option>
                <option value="learning">learning</option>
              </select>
              <button
                type="submit"
                className="rounded-xl glass-btn-primary px-3 py-2 text-xs font-medium text-white"
              >
                Add Claim Draft
              </button>
            </form>
            <div className="space-y-2">
              {claims.map((c) => (
                <div key={c.id} className="rounded-xl glass-well p-3 border border-white/10 text-xs flex flex-wrap justify-between items-center gap-2">
                  <div>
                    <div className="font-semibold text-white">
                      {c.title}{" "}
                      <span className="rounded bg-white/10 px-1.5 py-0.5 text-[10px] text-[#C4B5FD]">
                        {c.claim_type} &bull; {c.verification_status}
                      </span>
                    </div>
                    <p className="text-[#B9B0D0]">{c.claim_text}</p>
                    {c.grounding_warnings_json !== "[]" && (
                      <p className="text-[11px] text-amber-300">Warnings: {c.grounding_warnings_json}</p>
                    )}
                  </div>
                  {c.verification_status !== "confirmed" && (
                    <button
                      type="button"
                      onClick={() => void handleConfirmClaim(c.id)}
                      className="rounded-lg bg-emerald-500/20 px-2.5 py-1 text-emerald-200"
                    >
                      Confirm Claim
                    </button>
                  )}
                </div>
              ))}
            </div>
          </div>
        )}
      </section>
    </div>
  );
}
