"use client";

import { FormEvent, useCallback, useEffect, useState } from "react";
import {
  Bell,
  BookOpen,
  Bot,
  Briefcase,
  Building2,
  CalendarClock,
  CheckCircle2,
  Code2,
  Compass,
  Download,
  ExternalLink,
  FileText,
  FlaskConical,
  GraduationCap,
  Languages,
  Lock,
  RefreshCw,
  ShieldAlert,
  ShieldCheck,
  Sparkles,
  Target,
  Trash2,
  Upload,
  XCircle,
} from "lucide-react";
import {
  AutomationAuditItem,
  AutomationLogItem,
  AutomationTemplateItem,
  BrowserDomainPermissionItem,
  CompanyPrepReport,
  ConsentItem,
  DesktopActionApprovalItem,
  DesktopAuditEventItem,
  DesktopCapabilitiesInfo,
  DesktopControlTarget,
  DesktopWindowInfo,
  DocumentItem,
  ExtensionActiveTabItem,
  IntegrationConnection,
  InterviewFullReport,
  InterviewSession,
  JDItem,
  LearnerProfileData,
  LearningCompanionData,
  LearningExplanation,
  LearningGoal,
  LearningLabGuide,
  LearningPhaseItem,
  MatchAssessmentItem,
  MatchMatrixRow,
  MCPToolInfo,
  MeetingItem,
  miraApi,
  ResumeAuditReport,
  ResumeChangeItem,
  ResumeVersionItem,
  setStoredToken,
  SkillProgressData,
  SupervisedPlanResponse,
  SupervisedRunDetail,
  SupervisedTaskItem,
  UserProfile,
  VoiceHealth,
  VoicePreference,
} from "@/lib/api";

type CareerTab = "interview" | "resume" | "tailor" | "company";

function safeParseJson<T>(raw: string | undefined | null, fallback: T): T {
  if (!raw) return fallback;
  try {
    return JSON.parse(raw) as T;
  } catch {
    return fallback;
  }
}

export function InterviewsView() {
  const [activeTab, setActiveTab] = useState<CareerTab>("interview");
  const [statusMsg, setStatusMsg] = useState<string | null>(null);

  // Mock Interview state
  const [sessions, setSessions] = useState<InterviewSession[]>([]);
  const [skillProgress, setSkillProgress] = useState<SkillProgressData | null>(null);
  const [activeReport, setActiveReport] = useState<InterviewFullReport | null>(null);
  const [topic, setTopic] = useState("SQL & Databricks Data Engineering");
  const [difficulty, setDifficulty] = useState("intermediate");
  const [mode, setMode] = useState("realistic");
  const [expYears, setExpYears] = useState(3);
  const [targetRole, setTargetRole] = useState("Senior Data Engineer");
  const [companyName, setCompanyName] = useState("");
  const [answers, setAnswers] = useState<Record<string, string>>({});

  // Resume Workspace state
  const [resumes, setResumes] = useState<ResumeVersionItem[]>([]);
  const [selectedResumeId, setSelectedResumeId] = useState<string>("");
  const [resumeTitle, setResumeTitle] = useState("");
  const [resumeRawText, setResumeRawText] = useState("");

  // JD Match & Tailoring state
  const [jds, setJds] = useState<JDItem[]>([]);
  const [selectedJdId, setSelectedJdId] = useState<string>("");
  const [jdCompany, setJdCompany] = useState("Acme Data");
  const [jdRole, setJdRole] = useState("Data Engineer");
  const [jdSeniority, setJdSeniority] = useState("mid");
  const [jdRawText, setJdRawText] = useState("");
  const [matchResult, setMatchResult] = useState<MatchAssessmentItem | null>(null);
  const [changes, setChanges] = useState<ResumeChangeItem[]>([]);

  // Company Prep state
  const [prepCompany, setPrepCompany] = useState("Databricks");
  const [prepRole, setPrepRole] = useState("Data Engineer");
  const [prepJdText, setPrepJdText] = useState("");
  const [prepReport, setPrepReport] = useState<CompanyPrepReport | null>(null);

  const loadAll = useCallback(async () => {
    const [ivList, prog, rvList, jdList] = await Promise.all([
      miraApi.listInterviews(),
      miraApi.getSkillProgress().catch(() => null),
      miraApi.listCareerResumes().catch(() => []),
      miraApi.listJobDescriptions().catch(() => []),
    ]);
    setSessions(ivList);
    if (prog) setSkillProgress(prog);
    setResumes(rvList);
    if (rvList.length > 0) {
      setSelectedResumeId((prev) => prev || rvList[0].id);
    }
    setJds(jdList);
    if (jdList.length > 0) {
      setSelectedJdId((prev) => prev || jdList[0].id);
    }
  }, []);

  useEffect(() => {
    void loadAll();
  }, [loadAll]);

  useEffect(() => {
    if (!selectedResumeId) {
      setChanges([]);
      return;
    }
    void miraApi
      .listResumeChanges(selectedResumeId)
      .then(setChanges)
      .catch(() => setChanges([]));
  }, [selectedResumeId]);

  const handleStartInterview = async (e: FormEvent) => {
    e.preventDefault();
    if (!topic.trim()) return;
    await miraApi.startInterview(topic.trim(), difficulty, 3, {
      mode,
      experience_years: expYears,
      target_role: targetRole.trim(),
      company_name: companyName.trim(),
    });
    await loadAll();
  };

  const handleSubmitAnswer = async (interviewId: string, questionId: string) => {
    const ans = answers[questionId]?.trim();
    if (!ans) return;
    await miraApi.answerInterview(interviewId, questionId, ans);
    setAnswers((prev) => ({ ...prev, [questionId]: "" }));
    await loadAll();
  };

  const handleLoadReport = async (interviewId: string) => {
    const rep = await miraApi.getInterviewReport(interviewId);
    setActiveReport(rep);
  };

  const handleResumeUpload = async (file: File | null) => {
    if (!file) return;
    try {
      const res = await miraApi.uploadCareerResume(file, resumeTitle || undefined);
      setSelectedResumeId(res.resume_version.id);
      setStatusMsg(`Parsed ${res.resume_version.filename} (Diagnostic: ${res.audit.diagnostic_score}/100)`);
      await loadAll();
    } catch (err) {
      setStatusMsg(err instanceof Error ? err.message : "Failed to parse resume");
    }
  };

  const handleResumePasteImport = async (e: FormEvent) => {
    e.preventDefault();
    if (resumeRawText.trim().length < 20) return;
    const res = await miraApi.importResumeText(
      resumeRawText.trim(),
      "pasted-resume.txt",
      resumeTitle || "Pasted Baseline Resume"
    );
    setSelectedResumeId(res.resume_version.id);
    setResumeRawText("");
    setStatusMsg(`Imported resume text (Diagnostic: ${res.audit.diagnostic_score}/100)`);
    await loadAll();
  };

  const handleCreateJd = async (e: FormEvent) => {
    e.preventDefault();
    if (!jdRole.trim() || jdRawText.trim().length < 20) return;
    const created = await miraApi.createJobDescription({
      company: jdCompany.trim(),
      role: jdRole.trim(),
      seniority: jdSeniority,
      raw_text: jdRawText.trim(),
    });
    setSelectedJdId(created.id);
    setJdRawText("");
    setStatusMsg(`Saved JD: ${created.role} (${created.company || "Target Co."})`);
    await loadAll();
  };

  const handleRunMatch = async () => {
    if (!selectedResumeId || !selectedJdId) return;
    const m = await miraApi.matchResumeToJd(selectedResumeId, selectedJdId);
    setMatchResult(m);
    const ch = await miraApi.proposeResumeTailoring(selectedResumeId, selectedJdId);
    setChanges(ch);
    setStatusMsg(`Match complete (${m.overall_score}%) and ${ch.length} evidence-backed edit(s) proposed.`);
  };

  const handleDecideChange = async (changeId: string, approved: boolean) => {
    const updated = await miraApi.decideResumeChange(changeId, approved);
    setChanges((prev) => prev.map((c) => (c.id === changeId ? updated : c)));
  };

  const handleDownloadDocx = async () => {
    if (!selectedResumeId) return;
    const blob = await miraApi.downloadTailoredDocx(selectedResumeId);
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `tailored-resume-${selectedResumeId.slice(0, 8)}.docx`;
    a.click();
    URL.revokeObjectURL(url);
  };

  const handleCompanyPrep = async (e: FormEvent) => {
    e.preventDefault();
    if (!prepCompany.trim() || !prepRole.trim()) return;
    const rep = await miraApi.runCompanyPrep({
      company: prepCompany.trim(),
      role: prepRole.trim(),
      jd_text: prepJdText.trim(),
    });
    setPrepReport(rep);
  };

  const selectedResume = resumes.find((r) => r.id === selectedResumeId) ?? resumes[0] ?? null;
  const selectedAudit = selectedResume
    ? safeParseJson<ResumeAuditReport | null>(selectedResume.audit_report_json, null)
    : null;
  const matchMatrix = matchResult
    ? safeParseJson<MatchMatrixRow[]>(matchResult.matrix_json, [])
    : [];

  return (
    <div className="space-y-6">
      <div className="rounded-xl glass-panel p-3 flex flex-wrap items-center justify-between gap-2">
        <div className="flex flex-wrap gap-1.5">
          {[
            { id: "interview" as CareerTab, label: "Mock Interview & Coaching", icon: GraduationCap },
            { id: "resume" as CareerTab, label: "Resume Workspace & Audit", icon: FileText },
            { id: "tailor" as CareerTab, label: "JD Match & Tailoring", icon: Target },
            { id: "company" as CareerTab, label: "Company Prep", icon: Building2 },
          ].map((tab) => {
            const Icon = tab.icon;
            const active = activeTab === tab.id;
            return (
              <button
                key={tab.id}
                type="button"
                onClick={() => setActiveTab(tab.id)}
                className={`flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-medium transition ${active
                  ? "glass-btn-primary text-white"
                  : "glass-btn-secondary text-zinc-300 hover:text-white"
                  }`}
              >
                <Icon className="h-3.5 w-3.5" />
                {tab.label}
              </button>
            );
          })}
        </div>
        {statusMsg && <span className="text-[11px] text-sky-300">{statusMsg}</span>}
      </div>

      {activeTab === "interview" && (
        <div className="space-y-5">
          <section className="rounded-xl glass-panel p-5 space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h2 className="text-base font-semibold text-white flex items-center gap-2">
                <GraduationCap className="h-4 w-4 text-sky-400" />
                Career Intelligence & Mock Interview Studio
              </h2>
              {skillProgress && skillProgress.skills.length > 0 && (
                <div className="flex flex-wrap gap-1.5">
                  {skillProgress.skills.slice(0, 4).map((sk) => (
                    <span
                      key={sk.skill}
                      className="rounded-full bg-zinc-800/90 border border-zinc-700 px-2.5 py-0.5 text-[11px] text-zinc-200"
                    >
                      {sk.skill}: <strong className="text-sky-400">{sk.average_score}/10</strong>
                    </span>
                  ))}
                </div>
              )}
            </div>

            <form onSubmit={handleStartInterview} className="grid grid-cols-1 md:grid-cols-6 gap-2.5">
              <input
                type="text"
                value={topic}
                onChange={(e) => setTopic(e.target.value)}
                placeholder="Topic (SQL, Databricks, Python, Behavioural)..."
                className="md:col-span-2 rounded-lg border border-zinc-700 bg-[#0c0c0f] px-3 py-2 text-xs text-white"
              />
              <select
                value={mode}
                onChange={(e) => setMode(e.target.value)}
                className="rounded-lg border border-zinc-700 bg-[#0c0c0f] px-3 py-2 text-xs text-zinc-200"
              >
                <option value="friendly">friendly mode</option>
                <option value="realistic">realistic mode</option>
                <option value="strict">strict mode</option>
                <option value="drill">targeted drill</option>
              </select>
              <select
                value={difficulty}
                onChange={(e) => setDifficulty(e.target.value)}
                className="rounded-lg border border-zinc-700 bg-[#0c0c0f] px-3 py-2 text-xs text-zinc-200"
              >
                <option value="beginner">beginner</option>
                <option value="intermediate">intermediate</option>
                <option value="advanced">advanced</option>
              </select>
              <input
                type="number"
                min={0}
                max={30}
                value={expYears}
                onChange={(e) => setExpYears(Number(e.target.value))}
                placeholder="Years Exp"
                className="rounded-lg border border-zinc-700 bg-[#0c0c0f] px-3 py-2 text-xs text-white"
              />
              <button
                type="submit"
                className="rounded-lg glass-btn-primary px-3.5 py-2 text-xs font-medium text-white"
              >
                Start Mock Interview
              </button>
              <input
                type="text"
                value={targetRole}
                onChange={(e) => setTargetRole(e.target.value)}
                placeholder="Target Role"
                className="md:col-span-3 rounded-lg border border-zinc-700 bg-[#0c0c0f] px-3 py-1.5 text-xs text-zinc-200"
              />
              <input
                type="text"
                value={companyName}
                onChange={(e) => setCompanyName(e.target.value)}
                placeholder="Target Company (optional)"
                className="md:col-span-3 rounded-lg border border-zinc-700 bg-[#0c0c0f] px-3 py-1.5 text-xs text-zinc-200"
              />
            </form>
          </section>

          {activeReport && (
            <section className="rounded-xl glass-panel p-5 space-y-4 border border-sky-500/30">
              <div className="flex items-center justify-between gap-2">
                <div>
                  <h3 className="text-sm font-semibold text-white flex items-center gap-1.5">
                    <Sparkles className="h-4 w-4 text-sky-400" />
                    Evidence-Based Coaching Report · {activeReport.topic}
                  </h3>
                  <p className="text-[11px] text-zinc-400 mt-0.5">{activeReport.limitation}</p>
                </div>
                <button
                  type="button"
                  onClick={() => setActiveReport(null)}
                  className="text-xs text-zinc-400 hover:text-white"
                >
                  Close Report
                </button>
              </div>
              <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                {activeReport.turns.map((turn) => (
                  <div key={turn.question_id} className="rounded-xl glass-well p-3.5 space-y-2 text-xs">
                    <div className="flex justify-between items-center gap-2">
                      <span className="font-semibold text-zinc-100">
                        Q{turn.order_index} ({turn.skill})
                      </span>
                      <span className="text-emerald-300 font-medium">
                        {turn.score ?? "-"}/10
                      </span>
                    </div>
                    {Object.keys(turn.dimension_scores).length > 0 && (
                      <div className="flex flex-wrap gap-1.5">
                        {Object.entries(turn.dimension_scores).map(([dim, val]) => (
                          <span
                            key={dim}
                            className="rounded bg-zinc-900 px-2 py-0.5 text-[10px] text-zinc-300"
                          >
                            {dim.replace("_", " ")}: {val}/5
                          </span>
                        ))}
                      </div>
                    )}
                    {turn.mistakes.length > 0 && (
                      <p className="text-amber-300 text-[11px]">
                        Gaps: {turn.mistakes.join(" | ")}
                      </p>
                    )}
                    {turn.improved_answer && (
                      <p className="text-zinc-300 text-[11px]">
                        <strong className="text-sky-400">Stronger framing:</strong>{" "}
                        {turn.improved_answer}
                      </p>
                    )}
                  </div>
                ))}
              </div>
              <div className="rounded-xl glass-well p-3.5 space-y-2">
                <h4 className="text-xs font-semibold text-white">7-Day Targeted Practice Plan</h4>
                <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-2 text-[11px]">
                  {activeReport.practice_plan.map((item) => (
                    <div key={item.day} className="rounded-lg bg-zinc-900/90 p-2.5 border border-zinc-800">
                      <div className="font-semibold text-sky-400">Day {item.day} · {item.focus}</div>
                      <p className="text-zinc-300 mt-1">{item.practice || item.task}</p>
                    </div>
                  ))}
                </div>
              </div>
            </section>
          )}

          <div className="space-y-4">
            {sessions.map((session) => (
              <div key={session.id} className="rounded-xl glass-panel p-5 space-y-4">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <h3 className="text-sm font-semibold text-white">
                      {session.topic} ({session.difficulty} · {session.mode || "realistic"} ·{" "}
                      {session.experience_years ?? 2}y)
                    </h3>
                    {session.feedback_summary && (
                      <p className="text-xs text-emerald-300 mt-0.5">{session.feedback_summary}</p>
                    )}
                  </div>
                  <div className="flex items-center gap-2">
                    <span className="text-xs rounded-full bg-zinc-800 px-2.5 py-1 text-zinc-200">
                      Score: {session.overall_score ?? "Pending"}/10 · {session.status}
                    </span>
                    <button
                      type="button"
                      onClick={() => void handleLoadReport(session.id)}
                      className="rounded-lg glass-btn-secondary px-2.5 py-1 text-[11px] text-sky-300"
                    >
                      7-Day Report
                    </button>
                  </div>
                </div>

                <div className="space-y-3">
                  {session.questions.map((q) => (
                    <div key={q.id} className="rounded-xl glass-well p-3.5 space-y-2 text-xs">
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <p className="font-medium text-zinc-100">
                          Q{q.order_index}: {q.question_text}
                        </p>
                        <div className="flex gap-1.5 text-[10px]">
                          {q.is_follow_up && (
                            <span className="rounded bg-amber-500/20 text-amber-300 px-2 py-0.5">
                              adaptive follow-up
                            </span>
                          )}
                          <span className="rounded bg-zinc-800 text-zinc-300 px-2 py-0.5">
                            {q.skill || "general"} · {q.source_type || "role_inferred"}
                          </span>
                        </div>
                      </div>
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
                          {q.answer.improved_answer && (
                            <p className="text-zinc-300">
                              <strong className="text-sky-300">Coach Tip:</strong>{" "}
                              {q.answer.improved_answer}
                            </p>
                          )}
                        </div>
                      ) : (
                        <div className="flex gap-2">
                          <input
                            type="text"
                            value={answers[q.id] || ""}
                            onChange={(e) =>
                              setAnswers((prev) => ({ ...prev, [q.id]: e.target.value }))
                            }
                            placeholder="Type your answer for 7-dimension evaluation..."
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
      )}

      {activeTab === "resume" && (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
          <section className="rounded-xl glass-panel p-5 space-y-4">
            <h2 className="text-base font-semibold text-white flex items-center gap-2">
              <FileText className="h-4 w-4 text-sky-400" />
              Resume Upload & Diagnostic Audit
            </h2>
            <div className="space-y-2.5">
              <input
                type="text"
                value={resumeTitle}
                onChange={(e) => setResumeTitle(e.target.value)}
                placeholder="Version title (optional, e.g. Baseline Data Engineer)"
                className="w-full rounded-lg border border-zinc-700 bg-[#0c0c0f] px-3 py-2 text-xs text-white"
              />
              <label className="flex items-center justify-center gap-2 rounded-xl border border-dashed border-zinc-700 bg-zinc-900/60 p-4 text-xs text-zinc-300 cursor-pointer hover:border-sky-500">
                <Upload className="h-4 w-4 text-sky-400" />
                <span>Upload PDF, DOCX, or TXT resume (local PyMuPDF / python-docx)</span>
                <input
                  type="file"
                  accept=".pdf,.docx,.txt,.md"
                  className="hidden"
                  onChange={(e) => void handleResumeUpload(e.target.files?.[0] ?? null)}
                />
              </label>
            </div>

            <form onSubmit={handleResumePasteImport} className="space-y-2">
              <textarea
                rows={6}
                value={resumeRawText}
                onChange={(e) => setResumeRawText(e.target.value)}
                placeholder="Or paste your resume text here..."
                className="w-full rounded-lg border border-zinc-700 bg-[#0c0c0f] p-3 text-xs text-white"
              />
              <button
                type="submit"
                className="rounded-lg glass-btn-primary px-3.5 py-2 text-xs font-medium text-white"
              >
                Parse & Audit Text
              </button>
            </form>

            <div className="space-y-2">
              <h3 className="text-xs font-semibold text-zinc-300">Saved Resume Versions</h3>
              {resumes.map((rv) => (
                <button
                  key={rv.id}
                  type="button"
                  onClick={() => setSelectedResumeId(rv.id)}
                  className={`w-full text-left rounded-lg p-2.5 text-xs border transition ${rv.id === selectedResume?.id
                    ? "border-sky-500 bg-sky-500/10 text-white"
                    : "border-zinc-800 bg-zinc-900/60 text-zinc-300"
                    }`}
                >
                  <div className="font-medium">{rv.title}</div>
                  <div className="text-[11px] text-zinc-400">
                    v{rv.version} · {rv.filename} · {rv.parser_version}
                  </div>
                </button>
              ))}
            </div>
          </section>

          <section className="rounded-xl glass-panel p-5 space-y-4">
            <h3 className="text-sm font-semibold text-white flex items-center gap-2">
              <ShieldCheck className="h-4 w-4 text-emerald-400" />
              Diagnostic Findings (Non-Vendor ATS Estimate)
            </h3>
            {selectedAudit ? (
              <div className="space-y-3 text-xs">
                <div className="rounded-lg bg-zinc-900/90 border border-zinc-800 p-3 flex items-center justify-between">
                  <div>
                    <div className="text-sm font-semibold text-white">
                      MIRA Diagnostic: {selectedAudit.diagnostic_score}/100
                    </div>
                    <p className="text-[11px] text-amber-300 mt-0.5">{selectedAudit.disclaimer}</p>
                  </div>
                </div>
                {selectedAudit.unsupported_keywords.length > 0 && (
                  <div className="rounded-lg glass-well p-3">
                    <div className="font-medium text-amber-300 mb-1">
                      Skills without supporting project/work bullets:
                    </div>
                    <div className="flex flex-wrap gap-1.5">
                      {selectedAudit.unsupported_keywords.map((kw) => (
                        <span
                          key={kw}
                          className="rounded bg-amber-500/15 px-2 py-0.5 text-[11px] text-amber-200"
                        >
                          {kw}
                        </span>
                      ))}
                    </div>
                  </div>
                )}
                <div className="space-y-2">
                  {selectedAudit.findings.map((f, idx) => (
                    <div key={idx} className="rounded-lg glass-well p-2.5 text-zinc-300">
                      <span className="uppercase text-[10px] font-semibold text-sky-400 mr-2">
                        {f.dimension} ({f.severity})
                      </span>
                      {f.finding}
                    </div>
                  ))}
                  {selectedAudit.findings.length === 0 && (
                    <p className="text-emerald-300">No structural or parsing issues detected.</p>
                  )}
                </div>
              </div>
            ) : (
              <p className="text-xs text-zinc-400">
                Upload or paste a resume on the left to inspect parsing quality and evidence audit.
              </p>
            )}
          </section>
        </div>
      )}

      {activeTab === "tailor" && (
        <div className="space-y-5">
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
            <section className="rounded-xl glass-panel p-5 space-y-3">
              <h2 className="text-base font-semibold text-white flex items-center gap-2">
                <Briefcase className="h-4 w-4 text-sky-400" />
                Target Job Description
              </h2>
              <form onSubmit={handleCreateJd} className="space-y-2.5">
                <div className="grid grid-cols-3 gap-2">
                  <input
                    type="text"
                    value={jdCompany}
                    onChange={(e) => setJdCompany(e.target.value)}
                    placeholder="Company"
                    className="rounded-lg border border-zinc-700 bg-[#0c0c0f] px-3 py-1.5 text-xs text-white"
                  />
                  <input
                    type="text"
                    value={jdRole}
                    onChange={(e) => setJdRole(e.target.value)}
                    placeholder="Role Title"
                    className="rounded-lg border border-zinc-700 bg-[#0c0c0f] px-3 py-1.5 text-xs text-white"
                  />
                  <select
                    value={jdSeniority}
                    onChange={(e) => setJdSeniority(e.target.value)}
                    className="rounded-lg border border-zinc-700 bg-[#0c0c0f] px-3 py-1.5 text-xs text-zinc-200"
                  >
                    <option value="junior">junior</option>
                    <option value="mid">mid</option>
                    <option value="senior">senior</option>
                  </select>
                </div>
                <textarea
                  rows={4}
                  value={jdRawText}
                  onChange={(e) => setJdRawText(e.target.value)}
                  placeholder="Paste JD requirements (SQL, Python, Databricks, Airflow...)..."
                  className="w-full rounded-lg border border-zinc-700 bg-[#0c0c0f] p-3 text-xs text-white"
                />
                <button
                  type="submit"
                  className="rounded-lg glass-btn-secondary px-3.5 py-2 text-xs font-medium text-white"
                >
                  Save Job Description
                </button>
              </form>

              <div className="pt-2 border-t border-zinc-800 space-y-2">
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
                  <select
                    value={selectedResume?.id || ""}
                    onChange={(e) => setSelectedResumeId(e.target.value)}
                    className="rounded-lg border border-zinc-700 bg-[#0c0c0f] px-2.5 py-1.5 text-xs text-zinc-200"
                  >
                    {resumes.map((r) => (
                      <option key={r.id} value={r.id}>
                        {r.title}
                      </option>
                    ))}
                  </select>
                  <select
                    value={selectedJdId}
                    onChange={(e) => setSelectedJdId(e.target.value)}
                    className="rounded-lg border border-zinc-700 bg-[#0c0c0f] px-2.5 py-1.5 text-xs text-zinc-200"
                  >
                    {jds.map((j) => (
                      <option key={j.id} value={j.id}>
                        {j.role} · {j.company || "Co."}
                      </option>
                    ))}
                  </select>
                </div>
                <div className="flex flex-wrap gap-2">
                  <button
                    type="button"
                    disabled={!selectedResume?.id || !selectedJdId}
                    onClick={() => void handleRunMatch()}
                    className="rounded-lg glass-btn-primary px-3.5 py-2 text-xs font-medium text-white disabled:opacity-40"
                  >
                    Run Match & Propose Truthful Tailoring
                  </button>
                  <button
                    type="button"
                    disabled={!selectedResume?.id}
                    onClick={() => void handleDownloadDocx()}
                    className="flex items-center gap-1.5 rounded-lg glass-btn-secondary px-3.5 py-2 text-xs font-medium text-sky-300 disabled:opacity-40"
                  >
                    <Download className="h-3.5 w-3.5" />
                    Export Tailored DOCX
                  </button>
                </div>
              </div>
            </section>

            <section className="rounded-xl glass-panel p-5 space-y-3">
              <h3 className="text-sm font-semibold text-white">Requirement-to-Evidence Match Matrix</h3>
              {matchResult ? (
                <div className="space-y-2.5 text-xs">
                  <div className="text-zinc-200">
                    Alignment: <strong className="text-sky-400">{matchResult.overall_score}%</strong> —{" "}
                    {matchResult.gaps_summary}
                  </div>
                  <div className="space-y-1.5 max-h-60 overflow-y-auto pr-1">
                    {matchMatrix.map((row, idx) => (
                      <div
                        key={idx}
                        className="flex items-center justify-between rounded-lg glass-well px-3 py-2"
                      >
                        <div>
                          <span className="font-medium text-white">{row.requirement}</span>{" "}
                          <span className="text-zinc-400">({row.kind})</span>
                        </div>
                        <span
                          className={`rounded px-2 py-0.5 text-[10px] font-medium ${row.status === "strong"
                            ? "bg-emerald-500/20 text-emerald-300"
                            : row.status === "partial"
                              ? "bg-amber-500/20 text-amber-300"
                              : "bg-rose-500/20 text-rose-300"
                            }`}
                        >
                          {row.status}
                        </span>
                      </div>
                    ))}
                  </div>
                </div>
              ) : (
                <p className="text-xs text-zinc-400">
                  Select a resume and JD, then click Run Match to inspect evidence coverage.
                </p>
              )}
            </section>
          </div>

          <section className="rounded-xl glass-panel p-5 space-y-3">
            <h3 className="text-sm font-semibold text-white">
              Truthful Diff Approval Queue (Anti-Fabrication Guardrail Active)
            </h3>
            {changes.length === 0 ? (
              <p className="text-xs text-zinc-400">
                No pending resume edits yet. Run Match & Propose Truthful Tailoring above.
              </p>
            ) : (
              <div className="space-y-2.5 text-xs">
                {changes.map((ch) => (
                  <div key={ch.id} className="rounded-xl glass-well p-3.5 space-y-2">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <span className="uppercase text-[10px] font-semibold text-sky-400">
                        {ch.section} · {ch.evidence_span}
                      </span>
                      <span className="rounded-full bg-zinc-800 px-2 py-0.5 text-[10px] text-zinc-200">
                        {ch.status}
                      </span>
                    </div>
                    <p className="text-zinc-400">
                      <strong>Before:</strong> {ch.original_text}
                    </p>
                    <p className="text-emerald-200">
                      <strong>Proposed:</strong> {ch.proposed_text}
                    </p>
                    <p className="text-[11px] text-zinc-400">{ch.rationale}</p>
                    <div className="flex gap-2">
                      <button
                        type="button"
                        onClick={() => void handleDecideChange(ch.id, true)}
                        className="flex items-center gap-1 rounded bg-emerald-600/80 px-2.5 py-1 text-[11px] text-white"
                      >
                        <CheckCircle2 className="h-3 w-3" />
                        Approve
                      </button>
                      <button
                        type="button"
                        onClick={() => void handleDecideChange(ch.id, false)}
                        className="flex items-center gap-1 rounded bg-rose-600/70 px-2.5 py-1 text-[11px] text-white"
                      >
                        <XCircle className="h-3 w-3" />
                        Reject
                      </button>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </section>
        </div>
      )}

      {activeTab === "company" && (
        <section className="rounded-xl glass-panel p-5 space-y-4">
          <h2 className="text-base font-semibold text-white flex items-center gap-2">
            <Building2 className="h-4 w-4 text-sky-400" />
            Source-Backed Company & Role Interview Prep
          </h2>
          <form onSubmit={handleCompanyPrep} className="grid grid-cols-1 md:grid-cols-3 gap-2.5">
            <input
              type="text"
              value={prepCompany}
              onChange={(e) => setPrepCompany(e.target.value)}
              placeholder="Company (e.g. Databricks, Snowflake)"
              className="rounded-lg border border-zinc-700 bg-[#0c0c0f] px-3 py-2 text-xs text-white"
            />
            <input
              type="text"
              value={prepRole}
              onChange={(e) => setPrepRole(e.target.value)}
              placeholder="Target Role"
              className="rounded-lg border border-zinc-700 bg-[#0c0c0f] px-3 py-2 text-xs text-white"
            />
            <button
              type="submit"
              className="rounded-lg glass-btn-primary px-3.5 py-2 text-xs font-medium text-white"
            >
              Generate Company Brief
            </button>
            <textarea
              rows={3}
              value={prepJdText}
              onChange={(e) => setPrepJdText(e.target.value)}
              placeholder="Optional JD snippet to anchor role-inferred practice prompts..."
              className="md:col-span-3 rounded-lg border border-zinc-700 bg-[#0c0c0f] p-3 text-xs text-white"
            />
          </form>

          {prepReport && (
            <div className="space-y-3 text-xs pt-2">
              <div className="rounded-lg bg-zinc-900/90 border border-zinc-800 p-3 space-y-1">
                <div className="font-semibold text-white">
                  {prepReport.company} · {prepReport.role}
                </div>
                <p className="text-zinc-300">{prepReport.job_summary}</p>
                <p className="text-[11px] text-amber-300">{prepReport.caveat}</p>
              </div>
              <div className="space-y-2">
                {prepReport.questions.map((q, idx) => (
                  <div key={idx} className="rounded-xl glass-well p-3 flex flex-wrap justify-between gap-2">
                    <p className="text-zinc-100 flex-1">{q.prompt}</p>
                    <span className="rounded bg-zinc-800 px-2 py-0.5 text-[10px] text-sky-300 h-fit">
                      {q.origin} · Tier {q.trust_tier}
                    </span>
                  </div>
                ))}
              </div>
            </div>
          )}
        </section>
      )}
    </div>
  );
}

type LearningTab = "roadmap" | "resources" | "tutor" | "lab" | "checkpoint";

export function LearningView() {
  const [goals, setGoals] = useState<LearningGoal[]>([]);
  const [selectedGoalId, setSelectedGoalId] = useState<string>("");
  const [activeTab, setActiveTab] = useState<LearningTab>("roadmap");
  const [companion, setCompanion] = useState<LearningCompanionData | null>(null);
  const [profile, setProfile] = useState<LearnerProfileData | null>(null);
  const [showProfileEdit, setShowProfileEdit] = useState(false);

  // Profile editor fields
  const [profRole, setProfRole] = useState("Software / Data Engineer");
  const [profTools, setProfTools] = useState("Python, FastAPI, SQL");
  const [profMinutes, setProfMinutes] = useState(30);
  const [profQuietHours, setProfQuietHours] = useState("22:00-07:00");

  // New goal intake fields
  const [topic, setTopic] = useState("");
  const [days, setDays] = useState(30);
  const [outcome, setOutcome] = useState("practical_skill");
  const [level, setLevel] = useState("beginner");
  const [dailyMins, setDailyMins] = useState(30);
  const [costPref, setCostPref] = useState("free_first");
  const [liveResearch, setLiveResearch] = useState(true);
  const [creating, setCreating] = useState(false);

  // Resource discovery / Tutor / Lab / Checkpoint state
  const [resourceFilter, setResourceFilter] = useState<string>("all");
  const [researching, setResearching] = useState(false);
  const [conceptInput, setConceptInput] = useState("");
  const [conceptDepth, setConceptDepth] = useState<"beginner" | "intermediate" | "deep_dive">("intermediate");
  const [explaining, setExplaining] = useState(false);
  const [explanation, setExplanation] = useState<LearningExplanation | null>(null);
  const [labFocus, setLabFocus] = useState("");
  const [generatingLab, setGeneratingLab] = useState(false);
  const [labGuide, setLabGuide] = useState<LearningLabGuide | null>(null);

  const [cpNote, setCpNote] = useState("");
  const [cpNextStep, setCpNextStep] = useState("");
  const [cpEvidence, setCpEvidence] = useState("confirmation");
  const [cpMinutes, setCpMinutes] = useState(30);
  const [cpReminder, setCpReminder] = useState(true);
  const [savingCp, setSavingCp] = useState(false);

  const load = useCallback(async () => {
    const [goalsList, compData, profData] = await Promise.all([
      miraApi.listLearningGoals(),
      miraApi.getLearningCompanion().catch(() => null),
      miraApi.getLearnerProfile().catch(() => null),
    ]);
    setGoals(goalsList);
    setCompanion(compData);
    if (profData) {
      setProfile(profData);
      setProfRole(profData.role);
      const parsedTools = safeParseJson<string[]>(profData.primary_tools_json, []);
      setProfTools(parsedTools.join(", "));
      setProfMinutes(profData.daily_study_minutes);
      setProfQuietHours(profData.quiet_hours);
    }
    setSelectedGoalId((prev) => {
      if (prev && goalsList.some((g) => g.id === prev)) return prev;
      return goalsList[0]?.id ?? "";
    });
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  const activeGoal = goals.find((g) => g.id === selectedGoalId) ?? goals[0] ?? null;

  const handleSaveProfile = async (e: FormEvent) => {
    e.preventDefault();
    const toolsList = profTools
      .split(",")
      .map((s) => s.trim())
      .filter(Boolean);
    await miraApi.updateLearnerProfile({
      role: profRole.trim(),
      primary_tools: toolsList,
      daily_study_minutes: profMinutes,
      quiet_hours: profQuietHours.trim() || "22:00-07:00",
    });
    setShowProfileEdit(false);
    await load();
  };

  const handleCreate = async (e: FormEvent) => {
    e.preventDefault();
    if (!topic.trim() || creating) return;
    setCreating(true);
    try {
      const created = await miraApi.createLearningGoal(topic.trim(), days, {
        target_outcome: outcome,
        current_level: level,
        daily_minutes: dailyMins,
        cost_preference: costPref,
        include_live_search: liveResearch,
      });
      setTopic("");
      setSelectedGoalId(created.id);
      setActiveTab("roadmap");
      await load();
    } finally {
      setCreating(false);
    }
  };

  const handleApproveRoadmap = async (goalId: string, approved: boolean) => {
    await miraApi.approveLearningRoadmap(goalId, { approved });
    await load();
  };

  const handleRefreshResearch = async (goalId: string) => {
    setResearching(true);
    try {
      await miraApi.discoverLearningResources(goalId, true);
      await load();
    } finally {
      setResearching(false);
    }
  };

  const handleExplain = async (e: FormEvent) => {
    e.preventDefault();
    if (!activeGoal || !conceptInput.trim() || explaining) return;
    setExplaining(true);
    try {
      const res = await miraApi.explainLearningConcept(
        activeGoal.id,
        conceptInput.trim(),
        conceptDepth
      );
      setExplanation(res);
    } finally {
      setExplaining(false);
    }
  };

  const handleGenerateLab = async () => {
    if (!activeGoal || generatingLab) return;
    setGeneratingLab(true);
    try {
      const res = await miraApi.generateLearningLab(activeGoal.id, labFocus.trim());
      setLabGuide(res);
    } finally {
      setGeneratingLab(false);
    }
  };

  const handleCheckpoint = async (e: FormEvent) => {
    e.preventDefault();
    if (!activeGoal || savingCp) return;
    setSavingCp(true);
    try {
      const note = cpNote.trim() || `Completed step on ${activeGoal.topic}`;
      await miraApi.recordLearningCheckpoint(activeGoal.id, {
        note,
        milestone_step: note,
        evidence_type: cpEvidence,
        minutes_spent: cpMinutes,
        progress_delta: 15,
        next_step: cpNextStep.trim(),
        schedule_friendly_reminder: cpReminder,
      });
      setCpNote("");
      setCpNextStep("");
      await load();
    } finally {
      setSavingCp(false);
    }
  };

  const handleDeleteGoal = async (goalId: string) => {
    await miraApi.deleteLearningGoal(goalId);
    setExplanation(null);
    setLabGuide(null);
    await load();
  };

  const activePhases = safeParseJson<LearningPhaseItem[]>(
    activeGoal?.phases_json,
    []
  );
  const allResources = activeGoal?.resources ?? [];
  const filteredResources =
    resourceFilter === "all"
      ? allResources
      : allResources.filter((r) => r.resource_type === resourceFilter);

  return (
    <div className="space-y-6">
      {/* Friendly Companion & Calendar-Aware Daily Brief */}
      <section className="rounded-2xl glass-panel p-5 space-y-4">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div className="space-y-1 max-w-3xl">
            <div className="flex items-center gap-2 text-xs font-medium text-[#C4B5FD]">
              <Sparkles className="h-3.5 w-3.5" />
              MIRA Learning Companion
              {profile && (
                <span className="rounded-full bg-white/5 px-2.5 py-0.5 text-[11px] text-[#B9B0D0]">
                  {profile.role} • {profile.daily_study_minutes}m/day • Quiet {profile.quiet_hours}
                </span>
              )}
            </div>
            <p className="text-sm font-medium text-[#F7F4FF] leading-relaxed">
              {companion?.friendly_greeting ??
                "Hey! Tell me what you'd like to master (like Amazon Cloud or Databricks) and I'll map your roadmap, hands-on labs, certifications, and daily workflow examples."}
            </p>
          </div>
          <button
            type="button"
            onClick={() => setShowProfileEdit((v) => !v)}
            className="rounded-xl border border-white/15 bg-white/5 hover:bg-white/10 px-3 py-1.5 text-xs text-[#E5DEF8] transition"
          >
            {showProfileEdit ? "Close Stack Profile" : "Edit Work Context"}
          </button>
        </div>

        {showProfileEdit && (
          <form
            onSubmit={handleSaveProfile}
            className="rounded-xl glass-well p-4 grid grid-cols-1 md:grid-cols-4 gap-3"
          >
            <input
              type="text"
              value={profRole}
              onChange={(e) => setProfRole(e.target.value)}
              placeholder="Your Role (e.g. Data Engineer)"
              className="rounded-lg border border-[#34285A] bg-[#0D0920] px-3 py-2 text-xs text-white"
            />
            <input
              type="text"
              value={profTools}
              onChange={(e) => setProfTools(e.target.value)}
              placeholder="Stack / Tools (comma-separated)"
              className="rounded-lg border border-[#34285A] bg-[#0D0920] px-3 py-2 text-xs text-white md:col-span-2"
            />
            <div className="flex gap-2">
              <input
                type="number"
                min={10}
                max={240}
                value={profMinutes}
                onChange={(e) => setProfMinutes(Number(e.target.value))}
                className="w-20 rounded-lg border border-[#34285A] bg-[#0D0920] px-2.5 py-2 text-xs text-white"
                title="Daily study minutes"
              />
              <input
                type="text"
                value={profQuietHours}
                onChange={(e) => setProfQuietHours(e.target.value)}
                placeholder="22:00-07:00"
                className="flex-1 rounded-lg border border-[#34285A] bg-[#0D0920] px-2.5 py-2 text-xs text-white"
              />
              <button
                type="submit"
                className="rounded-lg glass-btn-primary px-3 py-2 text-xs font-medium text-white"
              >
                Save
              </button>
            </div>
          </form>
        )}

        {companion && (companion.daily_recommendations.length > 0 || companion.upcoming_learning_reminders.length > 0) && (
          <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
            {companion.daily_recommendations.map((rec, idx) => (
              <div
                key={idx}
                className="rounded-xl glass-well p-3.5 space-y-1 border border-white/10"
              >
                <div className="flex items-center justify-between gap-2 text-xs font-medium text-emerald-300">
                  <span className="flex items-center gap-1.5">
                    <CalendarClock className="h-3.5 w-3.5" />
                    Today&apos;s Pick ({rec.recommended_minutes}m)
                  </span>
                  <span className="text-[11px] text-[#82799F]">
                    {rec.current_local_time}
                  </span>
                </div>
                <p className="text-xs font-semibold text-[#F7F4FF]">{rec.title}</p>
                <p className="text-[11px] text-[#B9B0D0]">{rec.reason}</p>
              </div>
            ))}
            {companion.upcoming_learning_reminders.slice(0, 2).map((rem) => (
              <div
                key={rem.id}
                className="rounded-xl glass-well p-3.5 space-y-1 border border-white/10"
              >
                <div className="flex items-center gap-1.5 text-xs font-medium text-[#C4B5FD]">
                  <Bell className="h-3.5 w-3.5" />
                  Friendly Reminder Scheduled
                </div>
                <p className="text-xs font-semibold text-[#F7F4FF]">{rem.title}</p>
                <p className="text-[11px] text-[#B9B0D0]">
                  Due: {new Date(rem.due_at).toLocaleString()}
                </p>
              </div>
            ))}
          </div>
        )}
      </section>

      {/* Personalized Learning Roadmap Intake */}
      <section className="rounded-2xl glass-panel p-5 space-y-4">
        <h2 className="text-base font-semibold text-white flex items-center gap-2">
          <BookOpen className="h-4 w-4 text-emerald-400" />
          Start a Personalized Learning Roadmap
        </h2>
        <form onSubmit={handleCreate} className="grid grid-cols-1 md:grid-cols-6 gap-2.5">
          <input
            type="text"
            value={topic}
            onChange={(e) => setTopic(e.target.value)}
            placeholder="What do you want to learn? (e.g. Amazon Cloud AWS, Databricks, Kubernetes)..."
            className="md:col-span-3 rounded-xl border border-[#34285A] bg-[#0D0920] px-3.5 py-2 text-xs text-white"
          />
          <select
            value={outcome}
            onChange={(e) => setOutcome(e.target.value)}
            className="rounded-xl border border-[#34285A] bg-[#0D0920] px-3 py-2 text-xs text-white"
          >
            <option value="practical_skill">Outcome: Practical Skill</option>
            <option value="job_readiness">Outcome: Job Readiness</option>
            <option value="certification">Outcome: Certification</option>
          </select>
          <select
            value={level}
            onChange={(e) => setLevel(e.target.value)}
            className="rounded-xl border border-[#34285A] bg-[#0D0920] px-3 py-2 text-xs text-white"
          >
            <option value="beginner">Level: Beginner</option>
            <option value="intermediate">Level: Intermediate</option>
            <option value="advanced">Level: Advanced</option>
          </select>
          <select
            value={costPref}
            onChange={(e) => setCostPref(e.target.value)}
            className="rounded-xl border border-[#34285A] bg-[#0D0920] px-3 py-2 text-xs text-white"
          >
            <option value="free_first">Free-First Resources</option>
            <option value="balanced">Balanced (Free + Paid)</option>
          </select>

          <div className="md:col-span-6 flex flex-wrap items-center gap-3 pt-1">
            <label className="flex items-center gap-1.5 text-xs text-[#B9B0D0]">
              Days:
              <input
                type="number"
                min={7}
                max={180}
                value={days}
                onChange={(e) => setDays(Number(e.target.value))}
                className="w-20 rounded-lg border border-[#34285A] bg-[#0D0920] px-2.5 py-1.5 text-xs text-white"
              />
            </label>
            <label className="flex items-center gap-1.5 text-xs text-[#B9B0D0]">
              Daily Mins:
              <input
                type="number"
                min={10}
                max={180}
                value={dailyMins}
                onChange={(e) => setDailyMins(Number(e.target.value))}
                className="w-20 rounded-lg border border-[#34285A] bg-[#0D0920] px-2.5 py-1.5 text-xs text-white"
              />
            </label>
            <label className="flex items-center gap-1.5 text-xs text-[#B9B0D0] cursor-pointer">
              <input
                type="checkbox"
                checked={liveResearch}
                onChange={(e) => setLiveResearch(e.target.checked)}
                className="accent-violet-500"
              />
              Fetch live docs, workshops & events
            </label>
            <button
              type="submit"
              disabled={creating}
              className="ml-auto rounded-xl glass-btn-primary px-4 py-2 text-xs font-medium text-white disabled:opacity-50"
            >
              {creating ? "Building Roadmap..." : "Build Personalized Roadmap"}
            </button>
          </div>
        </form>
      </section>

      {/* Active Goal Switcher */}
      {goals.length > 0 && (
        <div className="flex flex-wrap gap-2">
          {goals.map((g) => (
            <button
              key={g.id}
              type="button"
              onClick={() => {
                setSelectedGoalId(g.id);
                setExplanation(null);
                setLabGuide(null);
              }}
              className={`rounded-xl px-3.5 py-2 text-xs font-medium transition border ${activeGoal?.id === g.id
                ? "bg-violet-500/25 border-violet-400/50 text-white"
                : "bg-white/5 border-white/10 text-[#B9B0D0] hover:bg-white/10"
                }`}
            >
              {g.topic} • {g.progress_percent}%
            </button>
          ))}
        </div>
      )}

      {/* Selected Goal Studio */}
      {activeGoal && (
        <section className="rounded-2xl glass-panel p-5 space-y-5">
          <div className="flex flex-wrap items-start justify-between gap-3">
            <div className="space-y-1">
              <div className="flex flex-wrap items-center gap-2">
                <h3 className="text-base font-semibold text-white">
                  {activeGoal.topic} ({activeGoal.target_days} days)
                </h3>
                {activeGoal.roadmap_approved ? (
                  <span className="rounded-full bg-emerald-500/20 border border-emerald-400/30 px-2.5 py-0.5 text-[11px] text-emerald-300">
                    Approved Plan
                  </span>
                ) : (
                  <button
                    type="button"
                    onClick={() => void handleApproveRoadmap(activeGoal.id, true)}
                    className="rounded-full bg-violet-500/25 hover:bg-violet-500/40 border border-violet-400/40 px-2.5 py-0.5 text-[11px] text-violet-100"
                  >
                    Approve Roadmap
                  </button>
                )}
                {activeGoal.skill_states?.map((s) => (
                  <span
                    key={s.id}
                    className="rounded-full bg-white/10 px-2.5 py-0.5 text-[11px] text-[#E5DEF8]"
                  >
                    Mastery: {s.mastery_state} ({Math.round(s.confidence * 100)}%)
                  </span>
                ))}
              </div>
              <p className="text-xs text-[#B9B0D0]">
                <strong className="text-[#F7F4FF]">Last completed:</strong>{" "}
                {activeGoal.last_completed_step || "Starting fresh"}{" "}
                <span className="mx-1.5">•</span>
                <strong className="text-emerald-300">Next up:</strong>{" "}
                {activeGoal.next_step || "Begin Phase 1"}
              </p>
            </div>
            <div className="flex items-center gap-3">
              <span className="text-xs font-semibold text-emerald-300">
                {activeGoal.progress_percent}% complete
              </span>
              <button
                type="button"
                onClick={() => void handleDeleteGoal(activeGoal.id)}
                className="rounded-lg p-1.5 text-[#82799F] hover:text-rose-300 hover:bg-rose-500/10"
                title="Delete learning goal"
              >
                <Trash2 className="h-4 w-4" />
              </button>
            </div>
          </div>

          <div className="h-2 rounded-full bg-[#1D1638] overflow-hidden">
            <div
              className="h-full bg-gradient-to-r from-violet-500 via-blue-500 to-emerald-400 transition-all"
              style={{ width: `${activeGoal.progress_percent}%` }}
            />
          </div>

          {/* Studio Sub-Navigation */}
          <div className="flex flex-wrap gap-2 border-b border-white/10 pb-3">
            {(
              [
                ["roadmap", "Roadmap Phases", Compass],
                ["resources", `Docs, Labs, Certs & Events (${allResources.length})`, ExternalLink],
                ["tutor", "Work-Context Tutor", Code2],
                ["lab", "Guided Lab", FlaskConical],
                ["checkpoint", "Save Checkpoint & Memory", CheckCircle2],
              ] as const
            ).map(([tabKey, label, Icon]) => (
              <button
                key={tabKey}
                type="button"
                onClick={() => setActiveTab(tabKey)}
                className={`flex items-center gap-1.5 rounded-xl px-3 py-1.5 text-xs font-medium transition ${activeTab === tabKey
                  ? "bg-violet-500/30 text-white border border-violet-400/40"
                  : "text-[#B9B0D0] hover:bg-white/5"
                  }`}
              >
                <Icon className="h-3.5 w-3.5" />
                {label}
              </button>
            ))}
          </div>

          {/* Tab 1: Roadmap Phases */}
          {activeTab === "roadmap" && (
            <div className="space-y-4">
              {activePhases.length > 0 && (
                <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                  {activePhases.map((ph) => (
                    <div
                      key={ph.phase}
                      className={`rounded-xl glass-well p-4 space-y-2 border ${ph.completed ? "border-emerald-400/40" : "border-white/10"
                        }`}
                    >
                      <div className="flex items-center justify-between text-xs font-semibold text-white">
                        <span>
                          Phase {ph.phase}: {ph.title}
                        </span>
                        <span className="text-[11px] text-[#C4B5FD]">{ph.days}</span>
                      </div>
                      <ul className="space-y-1 text-xs text-[#E5DEF8] list-disc pl-4">
                        {ph.steps.map((st, idx) => (
                          <li key={idx}>{st}</li>
                        ))}
                      </ul>
                    </div>
                  ))}
                </div>
              )}
              {activeGoal.roadmap_markdown && (
                <pre className="whitespace-pre-wrap text-xs text-[#E5DEF8] bg-[#0D0920] rounded-xl p-4 border border-[#34285A]">
                  {activeGoal.roadmap_markdown}
                </pre>
              )}
            </div>
          )}

          {/* Tab 2: Curated & Live Resources */}
          {activeTab === "resources" && (
            <div className="space-y-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex flex-wrap gap-1.5">
                  {["all", "doc", "lab", "certification", "workshop", "event"].map((cat) => (
                    <button
                      key={cat}
                      type="button"
                      onClick={() => setResourceFilter(cat)}
                      className={`rounded-lg px-2.5 py-1 text-[11px] capitalize ${resourceFilter === cat
                        ? "bg-violet-500/30 text-white border border-violet-400/40"
                        : "bg-white/5 text-[#B9B0D0]"
                        }`}
                    >
                      {cat}
                    </button>
                  ))}
                </div>
                <button
                  type="button"
                  onClick={() => void handleRefreshResearch(activeGoal.id)}
                  disabled={researching}
                  className="flex items-center gap-1.5 rounded-xl bg-white/10 hover:bg-white/15 px-3 py-1.5 text-xs text-white"
                >
                  <RefreshCw className={`h-3.5 w-3.5 ${researching ? "animate-spin" : ""}`} />
                  {researching ? "Discovering..." : "Refresh Web Discovery"}
                </button>
              </div>
              <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                {filteredResources.map((r) => (
                  <div
                    key={r.id}
                    className="rounded-xl glass-well p-4 space-y-2 border border-white/10"
                  >
                    <div className="flex items-start justify-between gap-2">
                      <div>
                        <span className="inline-block rounded bg-violet-500/20 px-2 py-0.5 text-[10px] uppercase tracking-wider text-violet-200 mb-1">
                          {r.resource_type} • {r.provider}
                        </span>
                        <h4 className="text-xs font-semibold text-white">{r.title}</h4>
                      </div>
                      <a
                        href={r.url}
                        target="_blank"
                        rel="noreferrer"
                        className="rounded-lg bg-white/10 hover:bg-white/20 p-1.5 text-[#E5DEF8]"
                        title="Open resource"
                      >
                        <ExternalLink className="h-3.5 w-3.5" />
                      </a>
                    </div>
                    <p className="text-[11px] text-[#B9B0D0]">{r.relevance_reason}</p>
                    <div className="flex flex-wrap gap-2 text-[10px] text-[#82799F]">
                      <span>Cost: {r.cost_notes}</span>
                      <span>•</span>
                      <span>Status: {r.verified_status}</span>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}

          {/* Tab 3: Work-Context Concept Tutor */}
          {activeTab === "tutor" && (
            <div className="space-y-4">
              <form onSubmit={handleExplain} className="flex flex-wrap gap-2">
                <input
                  type="text"
                  value={conceptInput}
                  onChange={(e) => setConceptInput(e.target.value)}
                  placeholder={`Concept to map to your daily work (e.g. IAM Roles, S3 Event Triggers, Delta Live Tables)...`}
                  className="flex-1 min-w-[240px] rounded-xl border border-[#34285A] bg-[#0D0920] px-3.5 py-2 text-xs text-white"
                />
                <select
                  value={conceptDepth}
                  onChange={(e) =>
                    setConceptDepth(e.target.value as "beginner" | "intermediate" | "deep_dive")
                  }
                  className="rounded-xl border border-[#34285A] bg-[#0D0920] px-3 py-2 text-xs text-white"
                >
                  <option value="beginner">Beginner</option>
                  <option value="intermediate">Intermediate</option>
                  <option value="deep_dive">Deep Dive</option>
                </select>
                <button
                  type="submit"
                  disabled={explaining}
                  className="rounded-xl glass-btn-primary px-4 py-2 text-xs font-medium text-white"
                >
                  {explaining ? "Explaining..." : "Explain in My Use Case"}
                </button>
              </form>

              {explanation && (
                <div className="rounded-xl glass-well p-4 space-y-3 border border-white/10">
                  <div className="text-xs text-[#C4B5FD]">
                    Grounded in your role: <strong>{explanation.grounded_user_context.role}</strong> • Stack:{" "}
                    <strong>{explanation.grounded_user_context.tools.join(", ")}</strong> • Project:{" "}
                    <strong>{explanation.grounded_user_context.project_reference}</strong>
                  </div>
                  <p className="text-xs text-[#F7F4FF] leading-relaxed">
                    {explanation.why_it_matters_in_your_work}
                  </p>
                  <div className="rounded-lg bg-white/5 p-3 text-xs text-[#E5DEF8]">
                    <strong className="text-emerald-300">How you apply it daily: </strong>
                    {explanation.daily_use_case_example}
                  </div>
                  <pre className="whitespace-pre-wrap text-xs text-[#E5DEF8] bg-[#0D0920] rounded-xl p-3 border border-[#34285A]">
                    {explanation.code_snippet}
                  </pre>
                  <div className="text-xs text-[#B9B0D0]">
                    <strong className="text-amber-300">Watch out for: </strong>
                    {explanation.common_mistakes.join(" | ")}
                  </div>
                  <div className="text-xs text-violet-200">
                    <strong>Quick self-check:</strong> {explanation.check_question}
                  </div>
                </div>
              )}
            </div>
          )}

          {/* Tab 4: Guided Hands-On Lab */}
          {activeTab === "lab" && (
            <div className="space-y-4">
              <div className="flex flex-wrap gap-2">
                <input
                  type="text"
                  value={labFocus}
                  onChange={(e) => setLabFocus(e.target.value)}
                  placeholder="Optional lab focus (defaults to your next roadmap step)..."
                  className="flex-1 min-w-[240px] rounded-xl border border-[#34285A] bg-[#0D0920] px-3.5 py-2 text-xs text-white"
                />
                <button
                  type="button"
                  onClick={() => void handleGenerateLab()}
                  disabled={generatingLab}
                  className="rounded-xl glass-btn-primary px-4 py-2 text-xs font-medium text-white"
                >
                  {generatingLab ? "Generating Lab..." : "Generate Hands-On Lab"}
                </button>
              </div>
              {labGuide && (
                <div className="rounded-xl glass-well p-4 space-y-3 border border-white/10 text-xs">
                  <h4 className="text-sm font-semibold text-white">{labGuide.lab_title}</h4>
                  <div className="rounded-lg bg-amber-500/15 border border-amber-400/30 p-3 text-amber-200">
                    {labGuide.cloud_cost_and_cleanup}
                  </div>
                  <div>
                    <strong className="text-[#C4B5FD]">Prerequisites & Setup:</strong>
                    <ul className="list-disc pl-5 mt-1 text-[#E5DEF8] space-y-0.5">
                      {labGuide.prerequisites.concat(labGuide.setup).map((s, idx) => (
                        <li key={idx}>{s}</li>
                      ))}
                    </ul>
                  </div>
                  <div>
                    <strong className="text-[#C4B5FD]">Steps:</strong>
                    <ul className="mt-1 text-[#F7F4FF] space-y-1">
                      {labGuide.steps.map((s, idx) => (
                        <li key={idx}>{s}</li>
                      ))}
                    </ul>
                  </div>
                  <p className="text-emerald-300">
                    <strong>Expected Verification:</strong> {labGuide.expected_output} —{" "}
                    {labGuide.verification}
                  </p>
                </div>
              )}
            </div>
          )}

          {/* Tab 5: Checkpoint & Memory Sync */}
          {activeTab === "checkpoint" && (
            <form onSubmit={handleCheckpoint} className="space-y-3">
              <div className="grid grid-cols-1 md:grid-cols-3 gap-2.5">
                <input
                  type="text"
                  value={cpNote}
                  onChange={(e) => setCpNote(e.target.value)}
                  placeholder="What did you finish or stop at? (saved to Memory)..."
                  className="md:col-span-2 rounded-xl border border-[#34285A] bg-[#0D0920] px-3.5 py-2 text-xs text-white"
                />
                <input
                  type="text"
                  value={cpNextStep}
                  onChange={(e) => setCpNextStep(e.target.value)}
                  placeholder="Next topic to resume from..."
                  className="rounded-xl border border-[#34285A] bg-[#0D0920] px-3.5 py-2 text-xs text-white"
                />
              </div>
              <div className="flex flex-wrap items-center gap-3">
                <select
                  value={cpEvidence}
                  onChange={(e) => setCpEvidence(e.target.value)}
                  className="rounded-xl border border-[#34285A] bg-[#0D0920] px-3 py-1.5 text-xs text-white"
                >
                  <option value="confirmation">Evidence: Studied Topic</option>
                  <option value="lab">Evidence: Completed Hands-On Lab</option>
                  <option value="quiz">Evidence: Self-Check / Quiz</option>
                  <option value="project">Evidence: Real Project Applied</option>
                </select>
                <label className="flex items-center gap-1.5 text-xs text-[#B9B0D0]">
                  Minutes:
                  <input
                    type="number"
                    min={5}
                    max={240}
                    value={cpMinutes}
                    onChange={(e) => setCpMinutes(Number(e.target.value))}
                    className="w-16 rounded-lg border border-[#34285A] bg-[#0D0920] px-2 py-1 text-xs text-white"
                  />
                </label>
                <label className="flex items-center gap-1.5 text-xs text-[#B9B0D0] cursor-pointer">
                  <input
                    type="checkbox"
                    checked={cpReminder}
                    onChange={(e) => setCpReminder(e.target.checked)}
                    className="accent-violet-500"
                  />
                  Schedule friendly continuation reminder
                </label>
                <button
                  type="submit"
                  disabled={savingCp}
                  className="ml-auto rounded-xl glass-btn-primary px-4 py-2 text-xs font-medium text-white"
                >
                  {savingCp ? "Saving Checkpoint..." : "Save Checkpoint to Memory (+15%)"}
                </button>
              </div>
              {activeGoal.progress_entries.length > 0 && (
                <div className="pt-2 space-y-1.5">
                  <div className="text-xs font-medium text-[#C4B5FD]">Recent Checkpoints</div>
                  {activeGoal.progress_entries.slice(0, 4).map((p) => (
                    <div
                      key={p.id}
                      className="rounded-lg bg-white/5 px-3 py-2 text-xs text-[#E5DEF8] flex justify-between gap-2"
                    >
                      <span>{p.note}</span>
                      <span className="text-[#82799F]">
                        {p.minutes_spent}m (+{p.progress_delta}%)
                      </span>
                    </div>
                  ))}
                </div>
              )}
            </form>
          )}
        </section>
      )}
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
                        className={`h-3.5 w-3.5 ${item.completed ? "text-emerald-400" : "text-zinc-600"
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

type AutoTab = "supervised" | "desktop" | "templates" | "permissions" | "quick_browser" | "audit";

export function AutomationView() {
  const [activeTab, setActiveTab] = useState<AutoTab>("supervised");
  const [browserInfo, setBrowserInfo] = useState<{
    configured_engine: string;
    executable_path: string;
    executable_exists: boolean;
  } | null>(null);

  // Desktop Perception & Native Control state
  const [desktopCaps, setDesktopCaps] = useState<DesktopCapabilitiesInfo | null>(null);
  const [desktopWindows, setDesktopWindows] = useState<DesktopWindowInfo[]>([]);
  const [desktopControls, setDesktopControls] = useState<DesktopControlTarget[]>([]);
  const [desktopShot, setDesktopShot] = useState<string | null>(null);
  const [controlQuery, setControlQuery] = useState("");
  const [foundTarget, setFoundTarget] = useState<{
    window?: DesktopWindowInfo;
    target?: DesktopControlTarget;
    message?: string;
  } | null>(null);
  const [desktopApprovals, setDesktopApprovals] = useState<DesktopActionApprovalItem[]>([]);
  const [desktopAudit, setDesktopAudit] = useState<DesktopAuditEventItem[]>([]);
  const [extTab, setExtTab] = useState<ExtensionActiveTabItem | null>(null);
  const [syncedTabs, setSyncedTabs] = useState<{ tab_id?: number | null; url: string; title: string; domain: string; active: boolean }[]>([]);
  const [desktopOcrText, setDesktopOcrText] = useState<string>("");
  const [appLaunchInput, setAppLaunchInput] = useState("notepad");
  const [extUrlInput, setExtUrlInput] = useState("");
  const [desktopNotice, setDesktopNotice] = useState<string | null>(null);

  // Supervised workflow state
  const [tasks, setTasks] = useState<SupervisedTaskItem[]>([]);
  const [runs, setRuns] = useState<{ run_id: string; task_id: string; status: string; report_summary: string }[]>([]);
  const [activePlan, setActivePlan] = useState<SupervisedPlanResponse | null>(null);
  const [activeRun, setActiveRun] = useState<SupervisedRunDetail | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  // Composer inputs
  const [taskTitle, setTaskTitle] = useState("Collect supplier laptop stand quotes");
  const [instruction, setInstruction] = useState(
    "Visit approved supplier portal, extract price and delivery estimate, prepare quote form using profile values, pause before final submit."
  );
  const [mode, setMode] = useState("supervised");
  const [domainsInput, setDomainsInput] = useState("supplier-a.example");
  const [approvalComment, setApprovalComment] = useState("");

  // Templates & Permissions & Audit
  const [templates, setTemplates] = useState<AutomationTemplateItem[]>([]);
  const [permissions, setPermissions] = useState<BrowserDomainPermissionItem[]>([]);
  const [auditEvents, setAuditEvents] = useState<AutomationAuditItem[]>([]);
  const [newDomain, setNewDomain] = useState("");
  const [newPermLevel, setNewPermLevel] = useState("read_only");

  // Legacy quick Playwright runner state
  const [logs, setLogs] = useState<AutomationLogItem[]>([]);
  const [action, setAction] = useState("navigate");
  const [targetUrl, setTargetUrl] = useState("https://example.com");
  const [headless, setHeadless] = useState(false);

  const load = useCallback(async () => {
    const [bstat, tlist, rlist, tplList, permList, audList, legacyLogs, dcaps, dapprovals, daudit, exttab, syncRes] = await Promise.all([
      miraApi.browserStatus().catch(() => null),
      miraApi.listSupervisedTasks().catch(() => []),
      miraApi.listSupervisedRuns().catch(() => []),
      miraApi.listAutomationTemplates().catch(() => []),
      miraApi.listDomainPermissions().catch(() => []),
      miraApi.listAutomationAudit().catch(() => []),
      miraApi.listAutomationLogs().catch(() => []),
      miraApi.getDesktopCapabilities().catch(() => null),
      miraApi.listDesktopApprovals().catch(() => []),
      miraApi.listDesktopAudit().catch(() => []),
      miraApi.getExtensionActiveTab().catch(() => null),
      miraApi.getExtensionSyncedTabs().catch(() => ({ active_snapshot: null, tabs: [] })),
    ]);
    if (bstat) setBrowserInfo(bstat);
    if (dcaps) setDesktopCaps(dcaps);
    setDesktopApprovals(dapprovals);
    setDesktopAudit(daudit);
    setExtTab(exttab);
    setSyncedTabs(syncRes.tabs || []);
    setTasks(tlist);
    setRuns(rlist);
    setTemplates(tplList);
    setPermissions(permList);
    setAuditEvents(audList);
    setLogs(legacyLogs);
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  const handlePlanTask = async (e: FormEvent) => {
    e.preventDefault();
    setErrorMsg(null);
    if (!taskTitle.trim() || !instruction.trim()) return;
    try {
      const doms = domainsInput
        .split(",")
        .map((d) => d.trim())
        .filter(Boolean);
      const created = await miraApi.createSupervisedTask({
        title: taskTitle.trim(),
        instruction: instruction.trim(),
        mode,
        domains: doms,
        output_schema: "supplier_quote_v1",
      });
      const plan = await miraApi.generateSupervisedPlan(created.id);
      setActivePlan(plan);
      setActiveRun(null);
      await load();
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Failed to plan task");
    }
  };

  const handleStartRun = async (taskId: string) => {
    setErrorMsg(null);
    try {
      const run = await miraApi.startSupervisedRun(taskId);
      setActiveRun(run);
      await load();
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Failed to start run");
    }
  };

  const handleApprovalDecision = async (
    approvalId: string,
    fingerprint: string,
    decision: "approve" | "reject"
  ) => {
    setErrorMsg(null);
    try {
      const updated = await miraApi.decideSupervisedApproval(
        approvalId,
        decision,
        fingerprint,
        approvalComment.trim()
      );
      setActiveRun(updated);
      setApprovalComment("");
      await load();
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Approval failed");
    }
  };

  const handleControlRun = async (runId: string, ctrl: "pause" | "resume" | "cancel") => {
    setActiveRun(await miraApi.controlSupervisedRun(runId, ctrl));
    await load();
  };

  const handleGrantDomain = async (e: FormEvent) => {
    e.preventDefault();
    if (!newDomain.trim()) return;
    await miraApi.grantDomainPermission(newDomain.trim(), newPermLevel);
    setNewDomain("");
    await load();
  };

  const handleLegacyRun = async (e: FormEvent) => {
    e.preventDefault();
    await miraApi.executeAutomation(action, targetUrl, { headless });
    await load();
  };

  return (
    <div className="space-y-6">
      <section className="rounded-2xl glass-panel p-5 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h2 className="text-base font-semibold text-white flex items-center gap-2">
              <Bot className="h-4 w-4 text-sky-400" />
              Supervised Browser Copilot &amp; Policy Gateway
            </h2>
            <p className="text-[11px] text-[#B9B0D0]">
              Hybrid AI planning + SSRF/allowlist enforcement + SHA-256 fingerprint approval gates
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            {browserInfo && (
              <span className="text-[11px] rounded-full border border-white/10 bg-white/5 px-3 py-1 text-sky-300">
                Runtime: {browserInfo.configured_engine}{" "}
                {browserInfo.executable_exists ? "(ego lite / Chromium ready)" : "(Playwright fallback)"}
              </span>
            )}
            {desktopCaps?.emergency_stopped ? (
              <button
                type="button"
                onClick={() => void miraApi.resumeDesktopAutomation().then(() => load())}
                className="rounded-xl bg-emerald-500/20 border border-emerald-400/40 px-3 py-1 text-[11px] font-medium text-emerald-200"
              >
                Resume Automation
              </button>
            ) : (
              <button
                type="button"
                onClick={() => void miraApi.emergencyStopDesktop("Manual UI Emergency Stop").then(() => load())}
                className="rounded-xl bg-rose-500/25 border border-rose-400/40 px-3 py-1 text-[11px] font-medium text-rose-200"
              >
                Emergency Stop All
              </button>
            )}
          </div>
        </div>

        <div className="flex flex-wrap gap-2 border-b border-white/10 pb-3">
          {(
            [
              ["supervised", "Plan, Run & Approvals", ShieldCheck],
              ["desktop", `Desktop Perception (${desktopApprovals.filter((a) => a.status === "pending").length})`, ShieldAlert],
              ["templates", `Templates (${templates.length})`, Sparkles],
              ["permissions", `Domain Allowlist (${permissions.length})`, Lock],
              ["quick_browser", `Direct Browser Actions (${logs.length})`, Bot],
              ["audit", `Security Audit (${auditEvents.length + desktopAudit.length})`, ShieldAlert],
            ] as const
          ).map(([tabKey, label, Icon]) => (
            <button
              key={tabKey}
              type="button"
              onClick={() => setActiveTab(tabKey)}
              className={`flex items-center gap-1.5 rounded-xl px-3 py-1.5 text-xs font-medium transition ${activeTab === tabKey
                ? "bg-violet-500/30 text-white border border-violet-400/40"
                : "text-[#B9B0D0] hover:bg-white/5"
                }`}
            >
              <Icon className="h-3.5 w-3.5" />
              {label}
            </button>
          ))}
        </div>

        {errorMsg && (
          <div className="rounded-xl border border-rose-400/40 bg-rose-500/15 px-3.5 py-2 text-xs text-rose-200">
            {errorMsg}
          </div>
        )}

        {/* Tab 1: Supervised Composer, Plan Preview, Live Run & Fingerprint Approval */}
        {activeTab === "supervised" && (
          <div className="space-y-4">
            <form onSubmit={handlePlanTask} className="grid grid-cols-1 md:grid-cols-6 gap-2.5">
              <input
                type="text"
                value={taskTitle}
                onChange={(e) => setTaskTitle(e.target.value)}
                placeholder="Task title..."
                className="md:col-span-2 rounded-xl border border-[#34285A] bg-[#0D0920] px-3 py-2 text-xs text-white"
              />
              <input
                type="text"
                value={domainsInput}
                onChange={(e) => setDomainsInput(e.target.value)}
                placeholder="Approved domains (comma-separated)"
                className="md:col-span-2 rounded-xl border border-[#34285A] bg-[#0D0920] px-3 py-2 text-xs text-white"
              />
              <select
                value={mode}
                onChange={(e) => setMode(e.target.value)}
                className="rounded-xl border border-[#34285A] bg-[#0D0920] px-2.5 py-2 text-xs text-white"
              >
                <option value="read_only">read_only (R0)</option>
                <option value="prepare_only">prepare_only (R0-R1 draft)</option>
                <option value="supervised">supervised (R2 gated)</option>
              </select>
              <button
                type="submit"
                className="rounded-xl glass-btn-primary px-3.5 py-2 text-xs font-medium text-white"
              >
                Generate Safe Plan
              </button>
              <textarea
                rows={2}
                value={instruction}
                onChange={(e) => setInstruction(e.target.value)}
                placeholder="Natural-language web workflow instruction..."
                className="md:col-span-6 rounded-xl border border-[#34285A] bg-[#0D0920] px-3 py-2 text-xs text-white"
              />
            </form>

            {activePlan && (
              <div className="rounded-xl glass-well p-4 border border-white/10 space-y-3">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="text-xs font-semibold text-white">
                    Plan v{activePlan.version} ({activePlan.plan.mode}) &bull; Policy:{" "}
                    <span
                      className={
                        activePlan.policy_result === "allow"
                          ? "text-emerald-300"
                          : "text-rose-300"
                      }
                    >
                      {activePlan.policy_result}
                    </span>
                  </div>
                  {activePlan.policy_result === "allow" && (
                    <button
                      type="button"
                      onClick={() => void handleStartRun(activePlan.task_id)}
                      className="rounded-lg bg-emerald-500/25 hover:bg-emerald-500/40 px-3 py-1.5 text-xs font-medium text-emerald-100"
                    >
                      Start Supervised Run
                    </button>
                  )}
                </div>
                {activePlan.plan.policy_violations.length > 0 && (
                  <p className="text-xs text-rose-300">
                    Violations: {activePlan.plan.policy_violations.join("; ")}
                  </p>
                )}
                <div className="space-y-1.5">
                  {activePlan.plan.steps.map((s) => (
                    <div
                      key={s.step_id}
                      className="flex flex-wrap items-center justify-between gap-2 rounded-lg bg-white/5 px-3 py-1.5 text-xs"
                    >
                      <span className="text-[#F7F4FF]">
                        <strong>{s.step_id}</strong>: {s.action}{" "}
                        <span className="text-[#B9B0D0]">{s.url}</span>
                      </span>
                      <span className="rounded bg-violet-500/25 px-2 py-0.5 text-[10px] text-violet-200">
                        {s.risk_tier} &bull; {s.requires_approval ? "Approval Required" : s.policy_decision}
                      </span>
                    </div>
                  ))}
                </div>
              </div>
            )}

            {activeRun && (
              <div className="rounded-xl glass-well p-4 border border-white/10 space-y-4">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <span className="text-xs font-semibold text-white">
                      Run {activeRun.run_id.slice(0, 8)} &bull; Status: {activeRun.status}
                    </span>
                    <p className="text-[11px] text-[#B9B0D0] mt-0.5">{activeRun.report_summary}</p>
                  </div>
                  <div className="flex gap-1.5">
                    <button
                      type="button"
                      onClick={() => void handleControlRun(activeRun.run_id, "pause")}
                      className="rounded-lg bg-white/10 px-2.5 py-1 text-[11px] text-white"
                    >
                      Pause
                    </button>
                    <button
                      type="button"
                      onClick={() => void handleControlRun(activeRun.run_id, "resume")}
                      className="rounded-lg bg-white/10 px-2.5 py-1 text-[11px] text-white"
                    >
                      Resume
                    </button>
                    <button
                      type="button"
                      onClick={() => void handleControlRun(activeRun.run_id, "cancel")}
                      className="rounded-lg bg-rose-500/20 px-2.5 py-1 text-[11px] text-rose-200"
                    >
                      Cancel
                    </button>
                  </div>
                </div>

                {activeRun.approvals
                  .filter((a) => a.decision === "pending")
                  .map((appr) => (
                    <div
                      key={appr.approval_id}
                      className="rounded-xl border border-amber-400/40 bg-amber-500/10 p-4 space-y-2.5 text-xs"
                    >
                      <div className="font-semibold text-amber-200 flex items-center gap-1.5">
                        <ShieldAlert className="h-4 w-4" />
                        Sensitive Action Requires Explicit Approval ({appr.risk})
                      </div>
                      <p className="text-[#F7F4FF]">{appr.summary}</p>
                      <p className="text-[11px] text-[#B9B0D0]">
                        Destination: {appr.destination} &bull; Fingerprint:{" "}
                        <code className="text-violet-200">{appr.action_fingerprint.slice(0, 24)}...</code>
                      </p>
                      {appr.fields.length > 0 && (
                        <div className="grid grid-cols-1 md:grid-cols-2 gap-1.5">
                          {appr.fields.map((f, idx) => (
                            <div key={idx} className="rounded bg-black/30 px-2.5 py-1 text-[11px] text-[#E5DEF8]">
                              {f.label}: <strong>{f.value}</strong> ({f.sensitivity})
                            </div>
                          ))}
                        </div>
                      )}
                      <div className="flex flex-wrap gap-2 pt-1">
                        <input
                          type="text"
                          value={approvalComment}
                          onChange={(e) => setApprovalComment(e.target.value)}
                          placeholder="Review note (optional)..."
                          className="flex-1 min-w-[180px] rounded-lg border border-[#34285A] bg-[#0D0920] px-2.5 py-1 text-xs text-white"
                        />
                        <button
                          type="button"
                          onClick={() =>
                            void handleApprovalDecision(
                              appr.approval_id,
                              appr.action_fingerprint,
                              "reject"
                            )
                          }
                          className="rounded-lg bg-rose-500/25 hover:bg-rose-500/40 px-3 py-1.5 text-rose-100"
                        >
                          Reject
                        </button>
                        <button
                          type="button"
                          onClick={() =>
                            void handleApprovalDecision(
                              appr.approval_id,
                              appr.action_fingerprint,
                              "approve"
                            )
                          }
                          className="rounded-lg bg-emerald-500/25 hover:bg-emerald-500/40 px-3 py-1.5 text-emerald-100"
                        >
                          Approve Exact Payload
                        </button>
                      </div>
                    </div>
                  ))}

                {activeRun.extracted_data.length > 0 && (
                  <div className="space-y-1.5">
                    <div className="text-xs font-semibold text-emerald-300">
                      Schema-Validated Extractions ({activeRun.extracted_data.length})
                    </div>
                    {activeRun.extracted_data.map((ex, idx) => (
                      <div key={idx} className="rounded-lg bg-black/30 p-3 text-[11px] text-[#E5DEF8]">
                        <div>
                          Source: <strong>{ex.source.url}</strong> &bull; Artifact:{" "}
                          {ex.source.evidence_artifact_id}
                        </div>
                        <pre className="whitespace-pre-wrap mt-1 text-[#C4B5FD]">
                          {JSON.stringify(ex.data, null, 2)}
                        </pre>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            )}

            {tasks.length > 0 && runs.length === 0 && !activePlan && (
              <p className="text-xs text-[#B9B0D0]">
                Select or generate a plan above to inspect steps and launch a supervised run.
              </p>
            )}
          </div>
        )}

        {/* Tab 2: Workflow Templates */}
        {activeTab === "templates" && (
          <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
            {templates.map((tpl) => (
              <div key={tpl.id} className="rounded-xl glass-well p-4 border border-white/10 space-y-2 text-xs">
                <div className="flex items-center justify-between">
                  <span className="font-semibold text-white">{tpl.name}</span>
                  <span className="rounded bg-violet-500/20 px-2 py-0.5 text-[10px] text-violet-200">
                    {tpl.mode}
                  </span>
                </div>
                <div className="text-[11px] text-[#B9B0D0]">
                  Schema: {tpl.extract_schema} &bull; TZ: {tpl.timezone}
                </div>
                <div className="text-[11px] text-[#82799F]">
                  Domains: {tpl.allowed_domains_json}
                </div>
                {tpl.schedule_cron && (
                  <div className="text-[11px] text-emerald-300">
                    Schedule cron: {tpl.schedule_cron} ({tpl.schedule_enabled ? "active" : "paused"})
                  </div>
                )}
              </div>
            ))}
          </div>
        )}

        {/* Tab 3: Domain Permissions Allowlist */}
        {activeTab === "permissions" && (
          <div className="space-y-4">
            <form onSubmit={handleGrantDomain} className="flex flex-wrap gap-2">
              <input
                type="text"
                value={newDomain}
                onChange={(e) => setNewDomain(e.target.value)}
                placeholder="Approved hostname (e.g. supplier-a.example)"
                className="flex-1 min-w-[220px] rounded-xl border border-[#34285A] bg-[#0D0920] px-3 py-2 text-xs text-white"
              />
              <select
                value={newPermLevel}
                onChange={(e) => setNewPermLevel(e.target.value)}
                className="rounded-xl border border-[#34285A] bg-[#0D0920] px-3 py-2 text-xs text-white"
              >
                <option value="read_only">read_only</option>
                <option value="prepare_only">prepare_only</option>
                <option value="supervised">supervised</option>
              </select>
              <button
                type="submit"
                className="rounded-xl glass-btn-primary px-4 py-2 text-xs font-medium text-white"
              >
                Allow Domain
              </button>
            </form>
            <div className="space-y-2">
              {permissions.map((perm) => (
                <div
                  key={perm.id}
                  className="rounded-xl glass-well px-3.5 py-2.5 border border-white/10 text-xs flex items-center justify-between"
                >
                  <div>
                    <span className="font-semibold text-white">{perm.domain}</span>{" "}
                    <span className="text-[#C4B5FD]">({perm.permission_level})</span>
                  </div>
                  <button
                    type="button"
                    onClick={() => void miraApi.revokeDomainPermission(perm.id).then(() => load())}
                    className="rounded-lg bg-rose-500/20 px-2.5 py-1 text-[11px] text-rose-200"
                  >
                    Revoke
                  </button>
                </div>
              ))}
            </div>
          </div>
        )}

        {/* Tab 4: Direct Playwright Browser Actions */}
        {activeTab === "quick_browser" && (
          <div className="space-y-4">
            <form onSubmit={handleLegacyRun} className="flex flex-wrap gap-2 items-center">
              <select
                value={action}
                onChange={(e) => setAction(e.target.value)}
                className="rounded-lg glass-well px-3 py-2 text-xs text-zinc-200"
              >
                <option value="navigate" className="bg-zinc-900">navigate</option>
                <option value="inspect_page" className="bg-zinc-900">inspect_page</option>
                <option value="extract_text" className="bg-zinc-900">extract_text</option>
                <option value="open_tab" className="bg-zinc-900">open_tab</option>
                <option value="list_tabs" className="bg-zinc-900">list_tabs</option>
                <option value="submit_form" className="bg-zinc-900">submit_form (requires confirmation)</option>
              </select>
              <input
                type="text"
                value={targetUrl}
                onChange={(e) => setTargetUrl(e.target.value)}
                placeholder="Target URL (https://...)"
                className="flex-1 min-w-[220px] rounded-lg glass-well px-3 py-2 text-xs text-white"
              />
              <label className="inline-flex items-center gap-1.5 text-[11px] text-zinc-300 px-2">
                <input
                  type="checkbox"
                  checked={!headless}
                  onChange={(e) => setHeadless(!e.target.checked)}
                  className="accent-sky-400"
                />
                Visible Window
              </label>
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
          </div>
        )}

        {/* Desktop Perception, UI Automation, Emergency Stop & Extension Bridge */}
        {activeTab === "desktop" && (
          <div className="space-y-4">
            {desktopCaps && (
              <div className="rounded-xl glass-well p-3 border border-white/10 text-xs space-y-2">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="font-semibold text-white">
                    Host Adapter: <span className="text-sky-300">{desktopCaps.platform}</span>
                  </span>
                  <span className={desktopCaps.emergency_stopped ? "text-rose-300 font-semibold" : "text-emerald-300"}>
                    {desktopCaps.emergency_stopped
                      ? `STOPPED: ${desktopCaps.emergency_stop_reason}`
                      : "Perception Ready · Actions Gated"}
                  </span>
                </div>
                <div className="grid grid-cols-1 md:grid-cols-3 gap-2 text-[11px] text-[#B9B0D0]">
                  {Object.entries(desktopCaps.platform_matrix || {}).map(([osName, note]) => (
                    <div key={osName} className="rounded-lg bg-white/5 p-2">
                      <div className="font-medium text-white uppercase">{osName}</div>
                      <div>{note}</div>
                    </div>
                  ))}
                </div>
              </div>
            )}

            <div className="rounded-xl glass-well p-3 border border-violet-400/25 text-xs flex flex-wrap items-center justify-between gap-2">
              <div>
                <div className="font-semibold text-violet-200">
                  System-Wide Windows Companion HUD (Alt+Shift+M / Alt+Shift+S)
                </div>
                <div className="text-[11px] text-[#B9B0D0]">
                  Run <code className="text-sky-300">.\start_mira_system.ps1</code> to summon MIRA floating over every OS app &amp; auto-sync all open <code className="text-sky-300">ego lite</code> tabs.
                </div>
              </div>
              {desktopNotice && (
                <span className="text-[11px] text-emerald-300">{desktopNotice}</span>
              )}
            </div>

            <div className="flex flex-wrap gap-2">
              <button
                type="button"
                onClick={() => void miraApi.listDesktopWindows().then(setDesktopWindows)}
                className="rounded-xl glass-btn-secondary px-3 py-1.5 text-xs text-white"
              >
                Enumerate Windows
              </button>
              <button
                type="button"
                onClick={() =>
                  void miraApi.inspectDesktopControls().then((r) => setDesktopControls(r.controls || []))
                }
                className="rounded-xl glass-btn-secondary px-3 py-1.5 text-xs text-white"
              >
                Inspect Active UI Tree
              </button>
              <button
                type="button"
                onClick={() =>
                  void miraApi.ocrDesktopScreen().then((r) => {
                    if (r.ok) {
                      setDesktopOcrText(r.text || "(Screen scanned — no OCR text recognized)");
                    } else if (r.message) {
                      setErrorMsg(r.message);
                    }
                  })
                }
                className="rounded-xl glass-btn-secondary px-3 py-1.5 text-xs text-sky-200"
              >
                Read Screen (OCR)
              </button>
              <button
                type="button"
                onClick={() =>
                  void miraApi.captureDesktopScreen().then((r) => {
                    if (r.ok && r.image_base64_png) {
                      setDesktopShot(`data:image/png;base64,${r.image_base64_png}`);
                    } else if (r.message) {
                      setErrorMsg(r.message);
                    }
                  })
                }
                className="rounded-xl glass-btn-primary px-3 py-1.5 text-xs text-white"
              >
                Capture Active Screen
              </button>
            </div>

            <div className="flex flex-wrap gap-2 items-center">
              <input
                type="text"
                value={appLaunchInput}
                onChange={(e) => setAppLaunchInput(e.target.value)}
                placeholder="Open desktop app (e.g. notepad, calc, explorer, code, ego_lite)"
                className="flex-1 min-w-[200px] rounded-xl border border-[#34285A] bg-[#0D0920] px-3 py-2 text-xs text-white"
              />
              <button
                type="button"
                onClick={() => {
                  if (!appLaunchInput.trim()) return;
                  void miraApi.openDesktopApp(appLaunchInput.trim()).then((r) => {
                    setDesktopNotice(r.message || (r.ok ? "Launched." : "Action recorded."));
                    void load();
                  });
                }}
                className="rounded-xl glass-btn-secondary px-3 py-2 text-xs text-emerald-300"
              >
                Open Desktop App
              </button>
            </div>

            <div className="flex flex-wrap gap-2 items-center">
              <input
                type="text"
                value={controlQuery}
                onChange={(e) => setControlQuery(e.target.value)}
                placeholder="Find accessible UI control by name (e.g. Save)"
                className="flex-1 min-w-[220px] rounded-xl border border-[#34285A] bg-[#0D0920] px-3 py-2 text-xs text-white"
              />
              <button
                type="button"
                onClick={() => {
                  if (!controlQuery.trim()) return;
                  void miraApi.findDesktopControl(controlQuery.trim()).then(setFoundTarget);
                }}
                className="rounded-xl glass-btn-secondary px-3 py-2 text-xs text-sky-300"
              >
                Find Control
              </button>
              {foundTarget?.target && foundTarget.window && (
                <button
                  type="button"
                  onClick={() =>
                    void miraApi
                      .proposeDesktopAction({
                        action: "invoke",
                        window_title: foundTarget.window!.title,
                        process_name: foundTarget.window!.process_name,
                        target_name: foundTarget.target!.name,
                        target_role: foundTarget.target!.role,
                        target_source: foundTarget.target!.source,
                        bounds: foundTarget.target!.bounds,
                      })
                      .then(() => load())
                  }
                  className="rounded-xl bg-amber-500/25 border border-amber-400/40 px-3 py-2 text-xs text-amber-200"
                >
                  Propose Invoke (Approval Required)
                </button>
              )}
            </div>

            {foundTarget && (
              <div className="rounded-xl glass-well p-3 text-xs text-[#E5DEF8]">
                {foundTarget.target
                  ? `Found ${foundTarget.target.role} "${foundTarget.target.name}" (${foundTarget.target.source}) at [${foundTarget.target.bounds.join(", ")}]`
                  : foundTarget.message || "Control not found."}
              </div>
            )}

            {desktopOcrText && (
              <div className="rounded-xl glass-well p-3 border border-sky-400/25 text-xs space-y-1">
                <div className="font-semibold text-sky-300">Windows OCR Recognized Screen Text</div>
                <pre className="whitespace-pre-wrap text-[11px] text-[#E5DEF8] max-h-40 overflow-y-auto font-sans">
                  {desktopOcrText}
                </pre>
              </div>
            )}

            {desktopShot && (
              <div className="rounded-xl glass-well p-3 space-y-2">
                <div className="text-[11px] text-[#B9B0D0]">Captured Active Window Preview</div>
                {/* eslint-disable-next-line @next/next/no-img-element */}
                <img src={desktopShot} alt="Captured screen" className="rounded-lg max-h-64 border border-white/10" />
              </div>
            )}

            {desktopWindows.length > 0 && (
              <div className="grid grid-cols-1 md:grid-cols-2 gap-2 max-h-48 overflow-y-auto text-xs">
                {desktopWindows.slice(0, 10).map((w) => (
                  <div key={w.hwnd} className="rounded-xl glass-well p-2.5 border border-white/10 flex items-center justify-between gap-2">
                    <div className="min-w-0">
                      <div className="font-semibold text-white truncate">
                        {w.is_foreground ? "* " : ""}{w.title}
                      </div>
                      <div className="text-[11px] text-[#82799F]">
                        {w.process_name} · [{w.bounds.join(", ")}] {w.protected ? "· PROTECTED" : ""}
                      </div>
                    </div>
                    {!w.protected && (
                      <button
                        type="button"
                        onClick={() =>
                          void miraApi.switchDesktopWindow(w.title).then((r) => {
                            setDesktopNotice(r.message || "Window switched.");
                          })
                        }
                        className="shrink-0 rounded-lg bg-white/10 hover:bg-white/20 px-2.5 py-1 text-[11px] text-white"
                      >
                        Switch
                      </button>
                    )}
                  </div>
                ))}
              </div>
            )}

            {desktopControls.length > 0 && (
              <div className="rounded-xl glass-well p-3 text-[11px] text-[#B9B0D0] max-h-40 overflow-y-auto space-y-1">
                <div className="font-semibold text-white text-xs">UI Automation Controls ({desktopControls.length})</div>
                {desktopControls.map((c, idx) => (
                  <div key={idx}>
                    [{c.role}] <span className="text-white">{c.name}</span> · [{c.bounds.join(", ")}]
                  </div>
                ))}
              </div>
            )}

            {(extTab || syncedTabs.length > 0) && (
              <div className="rounded-xl glass-well p-3 border border-sky-400/30 text-xs space-y-2">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="font-semibold text-sky-300">
                    ego lite Extension Synced Tabs ({syncedTabs.length})
                  </div>
                  <div className="flex items-center gap-1.5">
                    <input
                      type="text"
                      value={extUrlInput}
                      onChange={(e) => setExtUrlInput(e.target.value)}
                      placeholder="https://... open in ego lite"
                      className="rounded-lg border border-[#34285A] bg-[#0D0920] px-2.5 py-1 text-[11px] text-white w-52"
                    />
                    <button
                      type="button"
                      onClick={() => {
                        if (!extUrlInput.trim()) return;
                        void miraApi
                          .enqueueExtensionCommand("open_url", { url: extUrlInput.trim() })
                          .then(() => {
                            setDesktopNotice(`Queued open_url -> ${extUrlInput.trim()}`);
                            setExtUrlInput("");
                          });
                      }}
                      className="rounded-lg bg-sky-500/25 px-2.5 py-1 text-[11px] text-sky-200"
                    >
                      Open Tab
                    </button>
                  </div>
                </div>
                {extTab && (
                  <div className="text-[11px] text-[#E5DEF8]">
                    Active: <strong>{extTab.title || extTab.tab_url}</strong> ({extTab.tab_url})
                  </div>
                )}
                {syncedTabs.length > 0 && (
                  <div className="space-y-1 max-h-36 overflow-y-auto">
                    {syncedTabs.map((t, idx) => (
                      <div key={`${t.tab_id ?? idx}-${t.url}`} className="flex items-center justify-between gap-2 rounded-lg bg-white/5 px-2.5 py-1.5">
                        <div className="min-w-0 truncate text-[11px] text-white">
                          {t.active ? "* " : ""}{t.title || t.domain} <span className="text-[#82799F]">({t.domain})</span>
                        </div>
                        <button
                          type="button"
                          onClick={() =>
                            void miraApi
                              .enqueueExtensionCommand("switch_tab", { tab_id: t.tab_id, url: t.url, query: t.title })
                              .then(() => setDesktopNotice(`Queued switch_tab -> ${t.title || t.url}`))
                          }
                          className="shrink-0 rounded bg-violet-500/30 px-2 py-0.5 text-[10px] text-violet-100"
                        >
                          Focus Tab
                        </button>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            )}

            {desktopApprovals.length > 0 && (
              <div className="space-y-2">
                <div className="text-xs font-semibold text-amber-200">Desktop Action Approvals</div>
                {desktopApprovals.map((ap) => (
                  <div key={ap.id} className="rounded-xl glass-well p-3 border border-amber-400/25 text-xs space-y-2">
                    <div className="flex justify-between">
                      <span className="font-semibold text-white">
                        {ap.action} → {ap.target_name || ap.window_title}
                      </span>
                      <span className="rounded bg-white/10 px-2 py-0.5 text-[11px] text-amber-300">{ap.status}</span>
                    </div>
                    <div className="font-mono text-[10px] text-[#82799F] break-all">
                      {ap.action_fingerprint}
                    </div>
                    {ap.status === "pending" && (
                      <div className="flex gap-2">
                        <button
                          type="button"
                          onClick={() =>
                            void miraApi.decideDesktopApproval(ap.id, true, ap.action_fingerprint).then(() => load())
                          }
                          className="rounded-lg bg-emerald-500/25 px-3 py-1 text-emerald-100"
                        >
                          Approve &amp; Execute
                        </button>
                        <button
                          type="button"
                          onClick={() =>
                            void miraApi.decideDesktopApproval(ap.id, false, ap.action_fingerprint).then(() => load())
                          }
                          className="rounded-lg bg-rose-500/25 px-3 py-1 text-rose-200"
                        >
                          Reject
                        </button>
                      </div>
                    )}
                  </div>
                ))}
              </div>
            )}
          </div>
        )}

        {/* Tab 5: Redacted Security Audit Trail */}
        {activeTab === "audit" && (
          <div className="space-y-2 max-h-96 overflow-y-auto">
            {desktopAudit.map((ev) => (
              <div
                key={`desk-${ev.id}`}
                className="rounded-xl glass-well p-3 border border-sky-400/20 text-xs flex justify-between gap-2"
              >
                <div>
                  <span className="font-semibold text-sky-300">{ev.event_type}</span> &bull;{" "}
                  <span className="text-white">{ev.action}</span>{" "}
                  {ev.app_name && <span className="text-[#B9B0D0]">({ev.app_name})</span>}
                </div>
                <span className="rounded bg-white/10 px-2 py-0.5 text-[10px] text-emerald-300">
                  {ev.policy_decision} • {ev.result}
                </span>
              </div>
            ))}
            {auditEvents.map((ev) => (
              <div
                key={ev.id}
                className="rounded-xl glass-well p-3 border border-white/10 text-xs flex justify-between gap-2"
              >
                <div>
                  <span className="font-semibold text-[#C4B5FD]">{ev.event_type}</span> &bull;{" "}
                  <span className="text-white">{ev.action || "policy"}</span>{" "}
                  {ev.domain && <span className="text-[#B9B0D0]">({ev.domain})</span>}
                </div>
                <span className="rounded bg-white/10 px-2 py-0.5 text-[10px] text-emerald-300">
                  {ev.policy_decision} {ev.redaction_applied ? "• redacted" : ""}
                </span>
              </div>
            ))}
          </div>
        )}
      </section>
    </div>
  );
}

export function SettingsAuthView() {
  const [user, setUser] = useState<UserProfile | null>(null);
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [fullName, setFullName] = useState("");
  const [mode, setMode] = useState<"login" | "register">("login");
  const [message, setMessage] = useState<string | null>(null);

  const [voicePref, setVoicePref] = useState<VoicePreference | null>(null);
  const [voiceHealth, setVoiceHealth] = useState<VoiceHealth | null>(null);
  const [consents, setConsents] = useState<ConsentItem[]>([]);
  const [privacyMsg, setPrivacyMsg] = useState<string | null>(null);
  const [confirmWipe, setConfirmWipe] = useState(false);

  const [gmailAddress, setGmailAddress] = useState("");
  const [icsUrl, setIcsUrl] = useState("");
  const [connections, setConnections] = useState<IntegrationConnection[]>([]);
  const [mcpTools, setMcpTools] = useState<MCPToolInfo[]>([]);
  const [mcpOutput, setMcpOutput] = useState<string | null>(null);

  const loadAll = useCallback(async () => {
    try {
      setUser(await miraApi.me());
    } catch {
      setUser(null);
    }
    try {
      const [pref, health, cons, conns, tools] = await Promise.all([
        miraApi.getVoicePreferences(),
        miraApi.getVoiceHealth(),
        miraApi.getConsents(),
        miraApi.listIntegrations().catch(() => []),
        miraApi.listMcpTools().catch(() => []),
      ]);
      setVoicePref(pref);
      setVoiceHealth(health);
      setConsents(cons);
      setConnections(conns);
      setMcpTools(tools);
      if (conns[0]?.account_email) {
        setGmailAddress((prev) => prev || conns[0].account_email);
      }
    } catch {
      // Keep UI resilient if backend is still booting
    }
  }, []);

  useEffect(() => {
    void loadAll();
  }, [loadAll]);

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
      void loadAll();
    } catch (err) {
      setMessage(err instanceof Error ? err.message : "Authentication failed");
    }
  };

  const handleLogout = () => {
    setStoredToken(null);
    setMessage("Signed out (falling back to local workspace session).");
    void loadAll();
  };

  const updateVoice = async (patch: Partial<VoicePreference>) => {
    try {
      const updated = await miraApi.updateVoicePreferences(patch);
      setVoicePref(updated);
      setPrivacyMsg("Voice & language settings updated.");
    } catch (err) {
      setPrivacyMsg(err instanceof Error ? err.message : "Could not update preference");
    }
  };

  const toggleConsent = async (purpose: string, current: boolean) => {
    try {
      const updated = await miraApi.setConsent(purpose, !current);
      setConsents((prev) =>
        prev.map((c) => (c.purpose === updated.purpose ? updated : c))
      );
      if (purpose === "emotion_adaptation") {
        setVoicePref((prev) =>
          prev ? { ...prev, emotion_adaptation_enabled: !current } : prev
        );
      }
      setPrivacyMsg(`Consent updated: ${purpose.replaceAll("_", " ")}`);
    } catch (err) {
      setPrivacyMsg(err instanceof Error ? err.message : "Could not update consent");
    }
  };

  const handleExport = async () => {
    setPrivacyMsg(null);
    try {
      const payload = await miraApi.exportPrivacyData();
      const blob = new Blob([JSON.stringify(payload, null, 2)], {
        type: "application/json",
      });
      const url = URL.createObjectURL(blob);
      const anchor = document.createElement("a");
      anchor.href = url;
      anchor.download = `mira-privacy-export-${Date.now()}.json`;
      anchor.click();
      URL.revokeObjectURL(url);
      setPrivacyMsg("Exported user data JSON.");
    } catch (err) {
      setPrivacyMsg(err instanceof Error ? err.message : "Export failed");
    }
  };

  const handleDeleteData = async () => {
    if (!confirmWipe) {
      setConfirmWipe(true);
      return;
    }
    try {
      await miraApi.deletePrivacyData("conversations_and_memory");
      setConfirmWipe(false);
      setPrivacyMsg("Conversations, turns, and memories deleted.");
    } catch (err) {
      setPrivacyMsg(err instanceof Error ? err.message : "Deletion failed");
    }
  };

  const asrHealth = voiceHealth?.asr as
    | {
      fallback_asr?: { model_id?: string; installed?: boolean };
      primary_indic_asr?: { model_id?: string; configured?: boolean };
    }
    | undefined;
  const llmHealth = voiceHealth?.llm as
    | { ollama_reachable?: boolean; ollama_model?: string; gemini_configured?: boolean }
    | undefined;

  return (
    <div className="grid grid-cols-1 lg:grid-cols-2 gap-4 items-start">
      <section className="rounded-xl glass-panel p-5 space-y-5">
        <h2 className="text-base font-semibold text-white flex items-center gap-2">
          <Lock className="h-4 w-4 text-sky-400" />
          Account &amp; Authentication (JWT + Argon2)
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
            className={`rounded-lg px-3 py-1.5 ${mode === "login"
              ? "glass-btn-primary text-white"
              : "glass-btn-secondary text-zinc-300"
              }`}
          >
            Login
          </button>
          <button
            type="button"
            onClick={() => setMode("register")}
            className={`rounded-lg px-3 py-1.5 ${mode === "register"
              ? "glass-btn-primary text-white"
              : "glass-btn-secondary text-zinc-300"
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
              className="w-full rounded-lg glass-well px-3 py-2 text-xs text-white focus:outline-none focus:ring-2 focus:ring-sky-400/70"
            />
          )}
          <input
            type="email"
            required
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            placeholder="Email address"
            className="w-full rounded-lg glass-well px-3 py-2 text-xs text-white focus:outline-none focus:ring-2 focus:ring-sky-400/70"
          />
          <input
            type="password"
            required
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            placeholder="Password (min 6 chars)"
            className="w-full rounded-lg glass-well px-3 py-2 text-xs text-white focus:outline-none focus:ring-2 focus:ring-sky-400/70"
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

      <section className="rounded-xl glass-panel p-5 space-y-4">
        <div className="flex items-center justify-between">
          <h2 className="text-base font-semibold text-white flex items-center gap-2">
            <Languages className="h-4 w-4 text-sky-400" />
            Voice, Language &amp; Privacy Controls
          </h2>
          <span className="text-[11px] rounded-full border border-white/[0.1] bg-white/[0.04] px-2.5 py-0.5 text-zinc-300">
            Zero raw audio retained
          </span>
        </div>

        {voicePref && (
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-xs">
            <label className="space-y-1">
              <span className="text-zinc-400">Input Mode</span>
              <select
                value={voicePref.input_mode}
                onChange={(e) =>
                  void updateVoice({
                    input_mode: e.target.value as "auto" | "preferred",
                  })
                }
                className="w-full rounded-lg glass-well px-2.5 py-2 text-zinc-100"
              >
                <option value="auto" className="bg-zinc-900">
                  Auto (Detect &amp; Switch)
                </option>
                <option value="preferred" className="bg-zinc-900">
                  Preferred Language
                </option>
              </select>
            </label>

            <label className="space-y-1">
              <span className="text-zinc-400">Preferred Language</span>
              <select
                value={voicePref.preferred_response_language}
                onChange={(e) =>
                  void updateVoice({
                    preferred_response_language: e.target.value as
                      | "en"
                      | "ta"
                      | "te"
                      | "hi",
                  })
                }
                className="w-full rounded-lg glass-well px-2.5 py-2 text-zinc-100"
              >
                <option value="en" className="bg-zinc-900">
                  English (en)
                </option>
                <option value="ta" className="bg-zinc-900">
                  Tamil · தமிழ் (ta)
                </option>
                <option value="te" className="bg-zinc-900">
                  Telugu · తెలుగు (te)
                </option>
                <option value="hi" className="bg-zinc-900">
                  Hindi · हिंदी (hi)
                </option>
              </select>
            </label>

            <label className="space-y-1">
              <span className="text-zinc-400">Spoken Register</span>
              <select
                value={voicePref.register}
                onChange={(e) =>
                  void updateVoice({
                    register: e.target.value as "everyday" | "polite",
                  })
                }
                className="w-full rounded-lg glass-well px-2.5 py-2 text-zinc-100"
              >
                <option value="everyday" className="bg-zinc-900">
                  Casual &amp; General (Default)
                </option>
                <option value="polite" className="bg-zinc-900">
                  Polite Respectful
                </option>
              </select>
            </label>

            <label className="space-y-1">
              <span className="text-zinc-400">LLM Engine</span>
              <select
                value={voicePref.llm_provider}
                onChange={(e) =>
                  void updateVoice({
                    llm_provider: e.target.value as
                      | "auto"
                      | "gemini"
                      | "ollama"
                      | "local",
                  })
                }
                className="w-full rounded-lg glass-well px-2.5 py-2 text-zinc-100"
              >
                <option value="auto" className="bg-zinc-900">
                  Auto (Gemini → Fallback)
                </option>
                <option value="gemini" className="bg-zinc-900">
                  Gemini Cloud
                </option>
                <option value="ollama" className="bg-zinc-900">
                  Ollama Local (Free OSS)
                </option>
                <option value="local" className="bg-zinc-900">
                  Offline Intent Router
                </option>
              </select>
            </label>
          </div>
        )}

        {voiceHealth && (
          <div className="rounded-lg glass-well p-3 text-[11px] text-zinc-300 space-y-1">
            <div className="flex items-center justify-between">
              <span className="text-zinc-400">Local ASR (faster-whisper)</span>
              <span
                className={
                  asrHealth?.fallback_asr?.installed
                    ? "text-emerald-400"
                    : "text-zinc-500"
                }
              >
                {asrHealth?.fallback_asr?.installed
                  ? `${asrHealth.fallback_asr.model_id} ready`
                  : "not installed"}
              </span>
            </div>
            <div className="flex items-center justify-between">
              <span className="text-zinc-400">Ollama Local Runtime</span>
              <span
                className={
                  llmHealth?.ollama_reachable
                    ? "text-emerald-400"
                    : "text-zinc-400"
                }
              >
                {llmHealth?.ollama_reachable
                  ? `${llmHealth.ollama_model} online`
                  : "standby (start docker --profile local-ai)"}
              </span>
            </div>
          </div>
        )}

        <div className="space-y-2 pt-1 border-t border-white/[0.08]">
          <p className="text-xs font-medium text-zinc-200 flex items-center gap-1.5">
            <ShieldCheck className="h-3.5 w-3.5 text-sky-400" />
            Consent Preferences
          </p>
          <div className="space-y-1.5">
            {consents.map((c) => (
              <label
                key={c.id}
                className="flex items-center justify-between rounded-lg glass-well px-3 py-2 text-xs cursor-pointer"
              >
                <span className="text-zinc-200 capitalize">
                  {c.purpose.replaceAll("_", " ")}
                </span>
                <input
                  type="checkbox"
                  checked={c.granted}
                  onChange={() => void toggleConsent(c.purpose, c.granted)}
                  className="accent-sky-400 h-3.5 w-3.5"
                />
              </label>
            ))}
          </div>
        </div>

        <div className="flex flex-wrap gap-2 pt-1">
          <button
            type="button"
            onClick={() => void handleExport()}
            className="inline-flex items-center gap-1.5 rounded-lg glass-btn-secondary px-3 py-1.5 text-xs"
          >
            <Download className="h-3.5 w-3.5 text-sky-400" />
            Export My Data
          </button>
          <button
            type="button"
            onClick={() => void handleDeleteData()}
            onMouseLeave={() => setConfirmWipe(false)}
            className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs border transition-colors ${confirmWipe
              ? "border-rose-400/60 bg-rose-500/20 text-rose-200"
              : "border-white/[0.1] bg-white/[0.04] text-zinc-300 hover:border-rose-400/40"
              }`}
          >
            <Trash2 className="h-3.5 w-3.5 text-rose-400" />
            {confirmWipe ? "Click again to confirm wipe" : "Clear History & Memory"}
          </button>
        </div>

        {privacyMsg && <p className="text-xs text-sky-400">{privacyMsg}</p>}
      </section>

      <section className="lg:col-span-2 rounded-xl glass-panel p-5 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2 className="text-base font-semibold text-white flex items-center gap-2">
            <Bot className="h-4 w-4 text-sky-400" />
            Personal Gmail &amp; Free MCP Integration Hub
          </h2>
          <span className="text-[11px] rounded-full border border-white/[0.1] bg-white/[0.04] px-2.5 py-0.5 text-zinc-300">
            100% Free · OAuth PKCE / Local ICS / FastMCP
          </span>
        </div>

        <div className="grid grid-cols-1 lg:grid-cols-2 gap-4 text-xs">
          <div className="rounded-xl glass-well p-4 space-y-3">
            <p className="font-medium text-zinc-100">
              Connect Personal Gmail Account
            </p>
            <input
              type="email"
              value={gmailAddress}
              onChange={(e) => setGmailAddress(e.target.value)}
              placeholder="your.name@gmail.com"
              className="w-full rounded-lg border border-white/[0.1] bg-black/20 px-3 py-2 text-zinc-100"
            />
            <input
              type="url"
              value={icsUrl}
              onChange={(e) => setIcsUrl(e.target.value)}
              placeholder="Optional free Google Calendar Secret .ics URL"
              className="w-full rounded-lg border border-white/[0.1] bg-black/20 px-3 py-2 text-zinc-100"
            />
            <div className="flex flex-wrap gap-2">
              <button
                type="button"
                onClick={async () => {
                  if (!gmailAddress.trim()) return;
                  await miraApi.connectGoogleLocal(
                    gmailAddress.trim(),
                    icsUrl.trim() || undefined
                  );
                  setMcpOutput(`Connected personal Gmail identity: ${gmailAddress.trim()}`);
                  void loadAll();
                }}
                className="rounded-lg glass-btn-primary px-3 py-1.5 text-white font-medium"
              >
                Connect Gmail / ICS (Zero-Cost)
              </button>
              <button
                type="button"
                onClick={async () => {
                  const res = await miraApi.startGoogleOAuth(gmailAddress.trim());
                  if (res.auth_url) {
                    window.open(res.auth_url, "_blank", "noopener,noreferrer");
                  }
                  setMcpOutput(res.message);
                }}
                className="rounded-lg glass-btn-secondary px-3 py-1.5"
              >
                Free OAuth PKCE Flow
              </button>
              <button
                type="button"
                onClick={async () => {
                  const res = await miraApi.syncGoogle();
                  setMcpOutput(
                    `Calendar sync (${res.source}): ${res.events.length} event(s) fetched.`
                  );
                }}
                className="rounded-lg glass-btn-secondary px-3 py-1.5"
              >
                Sync Calendar
              </button>
            </div>
            {connections.map((c) => (
              <div
                key={c.id}
                className="rounded-lg border border-emerald-400/20 bg-emerald-400/5 px-3 py-2 text-[11px] text-emerald-200"
              >
                Connected: {c.account_email} ({c.status})
              </div>
            ))}
          </div>

          <div className="rounded-xl glass-well p-4 space-y-3">
            <div className="flex items-center justify-between">
              <p className="font-medium text-zinc-100">
                MIRA Open-Source MCP Tools ({mcpTools.length})
              </p>
              <button
                type="button"
                onClick={async () => {
                  const res = await miraApi.callMcpTool("daily_report", {});
                  setMcpOutput(JSON.stringify(res.result, null, 2));
                }}
                className="rounded-lg glass-btn-secondary px-2.5 py-1 text-[11px]"
              >
                Test MCP daily_report
              </button>
            </div>
            <div className="flex flex-wrap gap-1.5">
              {mcpTools.map((t) => (
                <button
                  key={t.name}
                  type="button"
                  title={t.description}
                  onClick={async () => {
                    if (
                      t.name === "daily_report" ||
                      t.name === "plan_preview" ||
                      t.name === "calendar_availability" ||
                      t.name === "gmail_inbox_digest"
                    ) {
                      const res = await miraApi.callMcpTool(t.name, {});
                      setMcpOutput(JSON.stringify(res.result, null, 2));
                    } else {
                      setMcpOutput(`${t.name}: ${t.description} (params: ${t.parameters.join(", ")})`);
                    }
                  }}
                  className="rounded-md border border-white/[0.08] bg-white/[0.04] px-2 py-1 text-[11px] text-sky-300 hover:bg-white/[0.08]"
                >
                  {t.name}
                </button>
              ))}
            </div>
            {mcpOutput && (
              <pre className="rounded-lg bg-black/30 p-2.5 text-[11px] text-zinc-300 overflow-x-auto max-h-36 whitespace-pre-wrap">
                {mcpOutput}
              </pre>
            )}
          </div>
        </div>
      </section>
    </div>
  );
}
