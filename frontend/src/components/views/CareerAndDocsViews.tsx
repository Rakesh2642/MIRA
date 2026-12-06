"use client";

import { FormEvent, useCallback, useEffect, useState } from "react";
import {
  BookOpen,
  Bot,
  Briefcase,
  Building2,
  CheckCircle2,
  Download,
  FileText,
  GraduationCap,
  Languages,
  Lock,
  ShieldAlert,
  ShieldCheck,
  Sparkles,
  Target,
  Trash2,
  Upload,
  XCircle,
} from "lucide-react";
import {
  AutomationLogItem,
  CompanyPrepReport,
  ConsentItem,
  DocumentItem,
  IntegrationConnection,
  InterviewFullReport,
  InterviewSession,
  JDItem,
  LearningGoal,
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
                className={`flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-medium transition ${
                  active
                    ? "glass-btn-primary text-white"
                    : "glass-btn-secondary text-[#E5DEF8] hover:text-white"
                }`}
              >
                <Icon className="h-3.5 w-3.5" />
                {tab.label}
              </button>
            );
          })}
        </div>
        {statusMsg && <span className="text-[11px] text-violet-300">{statusMsg}</span>}
      </div>

      {activeTab === "interview" && (
        <div className="space-y-5">
          <section className="rounded-xl glass-panel p-5 space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h2 className="text-base font-semibold text-white flex items-center gap-2">
                <GraduationCap className="h-4 w-4 text-violet-400" />
                Career Intelligence & Mock Interview Studio
              </h2>
              {skillProgress && skillProgress.skills.length > 0 && (
                <div className="flex flex-wrap gap-1.5">
                  {skillProgress.skills.slice(0, 4).map((sk) => (
                    <span
                      key={sk.skill}
                      className="rounded-full bg-[#1D1638]/90 border border-[#34285A] px-2.5 py-0.5 text-[11px] text-[#F7F4FF]"
                    >
                      {sk.skill}: <strong className="text-violet-400">{sk.average_score}/10</strong>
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
                className="md:col-span-2 rounded-lg border border-[#34285A] bg-[#0D0920] px-3 py-2 text-xs text-white"
              />
              <select
                value={mode}
                onChange={(e) => setMode(e.target.value)}
                className="rounded-lg border border-[#34285A] bg-[#0D0920] px-3 py-2 text-xs text-[#F7F4FF]"
              >
                <option value="friendly">friendly mode</option>
                <option value="realistic">realistic mode</option>
                <option value="strict">strict mode</option>
                <option value="drill">targeted drill</option>
              </select>
              <select
                value={difficulty}
                onChange={(e) => setDifficulty(e.target.value)}
                className="rounded-lg border border-[#34285A] bg-[#0D0920] px-3 py-2 text-xs text-[#F7F4FF]"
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
                className="rounded-lg border border-[#34285A] bg-[#0D0920] px-3 py-2 text-xs text-white"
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
                className="md:col-span-3 rounded-lg border border-[#34285A] bg-[#0D0920] px-3 py-1.5 text-xs text-[#F7F4FF]"
              />
              <input
                type="text"
                value={companyName}
                onChange={(e) => setCompanyName(e.target.value)}
                placeholder="Target Company (optional)"
                className="md:col-span-3 rounded-lg border border-[#34285A] bg-[#0D0920] px-3 py-1.5 text-xs text-[#F7F4FF]"
              />
            </form>
          </section>

          {activeReport && (
            <section className="rounded-xl glass-panel p-5 space-y-4 border border-violet-500/30">
              <div className="flex items-center justify-between gap-2">
                <div>
                  <h3 className="text-sm font-semibold text-white flex items-center gap-1.5">
                    <Sparkles className="h-4 w-4 text-violet-400" />
                    Evidence-Based Coaching Report · {activeReport.topic}
                  </h3>
                  <p className="text-[11px] text-[#B9B0D0] mt-0.5">{activeReport.limitation}</p>
                </div>
                <button
                  type="button"
                  onClick={() => setActiveReport(null)}
                  className="text-xs text-[#B9B0D0] hover:text-white"
                >
                  Close Report
                </button>
              </div>
              <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                {activeReport.turns.map((turn) => (
                  <div key={turn.question_id} className="rounded-xl glass-well p-3.5 space-y-2 text-xs">
                    <div className="flex justify-between items-center gap-2">
                      <span className="font-semibold text-[#F7F4FF]">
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
                            className="rounded bg-[#15102B] px-2 py-0.5 text-[10px] text-[#E5DEF8]"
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
                      <p className="text-[#E5DEF8] text-[11px]">
                        <strong className="text-violet-400">Stronger framing:</strong>{" "}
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
                    <div key={item.day} className="rounded-lg bg-[#15102B]/90 p-2.5 border border-[#34285A]">
                      <div className="font-semibold text-violet-400">Day {item.day} · {item.focus}</div>
                      <p className="text-[#E5DEF8] mt-1">{item.practice || item.task}</p>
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
                    <span className="text-xs rounded-full bg-[#1D1638] px-2.5 py-1 text-[#F7F4FF]">
                      Score: {session.overall_score ?? "Pending"}/10 · {session.status}
                    </span>
                    <button
                      type="button"
                      onClick={() => void handleLoadReport(session.id)}
                      className="rounded-lg glass-btn-secondary px-2.5 py-1 text-[11px] text-violet-300"
                    >
                      7-Day Report
                    </button>
                  </div>
                </div>

                <div className="space-y-3">
                  {session.questions.map((q) => (
                    <div key={q.id} className="rounded-xl glass-well p-3.5 space-y-2 text-xs">
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <p className="font-medium text-[#F7F4FF]">
                          Q{q.order_index}: {q.question_text}
                        </p>
                        <div className="flex gap-1.5 text-[10px]">
                          {q.is_follow_up && (
                            <span className="rounded bg-amber-500/20 text-amber-300 px-2 py-0.5">
                              adaptive follow-up
                            </span>
                          )}
                          <span className="rounded bg-[#1D1638] text-[#E5DEF8] px-2 py-0.5">
                            {q.skill || "general"} · {q.source_type || "role_inferred"}
                          </span>
                        </div>
                      </div>
                      {q.answer ? (
                        <div className="space-y-1 rounded-lg bg-[#15102B] p-2.5 text-[#E5DEF8]">
                          <p>
                            <strong className="text-violet-400">Your Answer:</strong>{" "}
                            {q.answer.user_answer}
                          </p>
                          <p>
                            <strong className="text-emerald-300">Score:</strong> {q.answer.score}/10 —{" "}
                            {q.answer.evaluation}
                          </p>
                          <p className="text-[#B9B0D0]">
                            Strengths: {q.answer.strengths} | Improvements: {q.answer.improvements}
                          </p>
                          {q.answer.improved_answer && (
                            <p className="text-[#E5DEF8]">
                              <strong className="text-violet-300">Coach Tip:</strong>{" "}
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
                            className="flex-1 rounded border border-[#34285A] bg-[#15102B] px-2.5 py-1.5 text-white"
                          />
                          <button
                            type="button"
                            onClick={() => void handleSubmitAnswer(session.id, q.id)}
                            className="rounded bg-violet-500 px-3 py-1.5 text-white"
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
              <FileText className="h-4 w-4 text-violet-400" />
              Resume Upload & Diagnostic Audit
            </h2>
            <div className="space-y-2.5">
              <input
                type="text"
                value={resumeTitle}
                onChange={(e) => setResumeTitle(e.target.value)}
                placeholder="Version title (optional, e.g. Baseline Data Engineer)"
                className="w-full rounded-lg border border-[#34285A] bg-[#0D0920] px-3 py-2 text-xs text-white"
              />
              <label className="flex items-center justify-center gap-2 rounded-xl border border-dashed border-[#34285A] bg-[#15102B]/60 p-4 text-xs text-[#E5DEF8] cursor-pointer hover:border-violet-500">
                <Upload className="h-4 w-4 text-violet-400" />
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
                className="w-full rounded-lg border border-[#34285A] bg-[#0D0920] p-3 text-xs text-white"
              />
              <button
                type="submit"
                className="rounded-lg glass-btn-primary px-3.5 py-2 text-xs font-medium text-white"
              >
                Parse & Audit Text
              </button>
            </form>

            <div className="space-y-2">
              <h3 className="text-xs font-semibold text-[#E5DEF8]">Saved Resume Versions</h3>
              {resumes.map((rv) => (
                <button
                  key={rv.id}
                  type="button"
                  onClick={() => setSelectedResumeId(rv.id)}
                  className={`w-full text-left rounded-lg p-2.5 text-xs border transition ${
                    rv.id === selectedResume?.id
                      ? "border-violet-500 bg-violet-500/10 text-white"
                      : "border-[#34285A] bg-[#15102B]/60 text-[#E5DEF8]"
                  }`}
                >
                  <div className="font-medium">{rv.title}</div>
                  <div className="text-[11px] text-[#B9B0D0]">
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
                <div className="rounded-lg bg-[#15102B]/90 border border-[#34285A] p-3 flex items-center justify-between">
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
                    <div key={idx} className="rounded-lg glass-well p-2.5 text-[#E5DEF8]">
                      <span className="uppercase text-[10px] font-semibold text-violet-400 mr-2">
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
              <p className="text-xs text-[#B9B0D0]">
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
                <Briefcase className="h-4 w-4 text-violet-400" />
                Target Job Description
              </h2>
              <form onSubmit={handleCreateJd} className="space-y-2.5">
                <div className="grid grid-cols-3 gap-2">
                  <input
                    type="text"
                    value={jdCompany}
                    onChange={(e) => setJdCompany(e.target.value)}
                    placeholder="Company"
                    className="rounded-lg border border-[#34285A] bg-[#0D0920] px-3 py-1.5 text-xs text-white"
                  />
                  <input
                    type="text"
                    value={jdRole}
                    onChange={(e) => setJdRole(e.target.value)}
                    placeholder="Role Title"
                    className="rounded-lg border border-[#34285A] bg-[#0D0920] px-3 py-1.5 text-xs text-white"
                  />
                  <select
                    value={jdSeniority}
                    onChange={(e) => setJdSeniority(e.target.value)}
                    className="rounded-lg border border-[#34285A] bg-[#0D0920] px-3 py-1.5 text-xs text-[#F7F4FF]"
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
                  className="w-full rounded-lg border border-[#34285A] bg-[#0D0920] p-3 text-xs text-white"
                />
                <button
                  type="submit"
                  className="rounded-lg glass-btn-secondary px-3.5 py-2 text-xs font-medium text-white"
                >
                  Save Job Description
                </button>
              </form>

              <div className="pt-2 border-t border-[#34285A] space-y-2">
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
                  <select
                    value={selectedResume?.id || ""}
                    onChange={(e) => setSelectedResumeId(e.target.value)}
                    className="rounded-lg border border-[#34285A] bg-[#0D0920] px-2.5 py-1.5 text-xs text-[#F7F4FF]"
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
                    className="rounded-lg border border-[#34285A] bg-[#0D0920] px-2.5 py-1.5 text-xs text-[#F7F4FF]"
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
                    className="flex items-center gap-1.5 rounded-lg glass-btn-secondary px-3.5 py-2 text-xs font-medium text-violet-300 disabled:opacity-40"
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
                  <div className="text-[#F7F4FF]">
                    Alignment: <strong className="text-violet-400">{matchResult.overall_score}%</strong> —{" "}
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
                          <span className="text-[#B9B0D0]">({row.kind})</span>
                        </div>
                        <span
                          className={`rounded px-2 py-0.5 text-[10px] font-medium ${
                            row.status === "strong"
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
                <p className="text-xs text-[#B9B0D0]">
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
              <p className="text-xs text-[#B9B0D0]">
                No pending resume edits yet. Run Match & Propose Truthful Tailoring above.
              </p>
            ) : (
              <div className="space-y-2.5 text-xs">
                {changes.map((ch) => (
                  <div key={ch.id} className="rounded-xl glass-well p-3.5 space-y-2">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <span className="uppercase text-[10px] font-semibold text-violet-400">
                        {ch.section} · {ch.evidence_span}
                      </span>
                      <span className="rounded-full bg-[#1D1638] px-2 py-0.5 text-[10px] text-[#F7F4FF]">
                        {ch.status}
                      </span>
                    </div>
                    <p className="text-[#B9B0D0]">
                      <strong>Before:</strong> {ch.original_text}
                    </p>
                    <p className="text-emerald-200">
                      <strong>Proposed:</strong> {ch.proposed_text}
                    </p>
                    <p className="text-[11px] text-[#B9B0D0]">{ch.rationale}</p>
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
            <Building2 className="h-4 w-4 text-violet-400" />
            Source-Backed Company & Role Interview Prep
          </h2>
          <form onSubmit={handleCompanyPrep} className="grid grid-cols-1 md:grid-cols-3 gap-2.5">
            <input
              type="text"
              value={prepCompany}
              onChange={(e) => setPrepCompany(e.target.value)}
              placeholder="Company (e.g. Databricks, Snowflake)"
              className="rounded-lg border border-[#34285A] bg-[#0D0920] px-3 py-2 text-xs text-white"
            />
            <input
              type="text"
              value={prepRole}
              onChange={(e) => setPrepRole(e.target.value)}
              placeholder="Target Role"
              className="rounded-lg border border-[#34285A] bg-[#0D0920] px-3 py-2 text-xs text-white"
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
              className="md:col-span-3 rounded-lg border border-[#34285A] bg-[#0D0920] p-3 text-xs text-white"
            />
          </form>

          {prepReport && (
            <div className="space-y-3 text-xs pt-2">
              <div className="rounded-lg bg-[#15102B]/90 border border-[#34285A] p-3 space-y-1">
                <div className="font-semibold text-white">
                  {prepReport.company} · {prepReport.role}
                </div>
                <p className="text-[#E5DEF8]">{prepReport.job_summary}</p>
                <p className="text-[11px] text-amber-300">{prepReport.caveat}</p>
              </div>
              <div className="space-y-2">
                {prepReport.questions.map((q, idx) => (
                  <div key={idx} className="rounded-xl glass-well p-3 flex flex-wrap justify-between gap-2">
                    <p className="text-[#F7F4FF] flex-1">{q.prompt}</p>
                    <span className="rounded bg-[#1D1638] px-2 py-0.5 text-[10px] text-violet-300 h-fit">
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
            className="flex-1 min-w-[220px] rounded-lg border border-[#34285A] bg-[#0D0920] px-3 py-2 text-xs text-white"
          />
          <input
            type="number"
            min={7}
            max={180}
            value={days}
            onChange={(e) => setDays(Number(e.target.value))}
            className="w-24 rounded-lg border border-[#34285A] bg-[#0D0920] px-3 py-2 text-xs text-white"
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
            <div className="h-2 rounded-full bg-[#1D1638] overflow-hidden">
              <div
                className="h-full bg-gradient-to-r from-blue-500 to-emerald-400"
                style={{ width: `${g.progress_percent}%` }}
              />
            </div>
            {g.roadmap_markdown && (
              <pre className="whitespace-pre-wrap text-xs text-[#E5DEF8] bg-[#0D0920] rounded-xl p-3 border border-[#34285A]">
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
                className="flex-1 rounded-lg border border-[#34285A] bg-[#0D0920] px-3 py-1.5 text-xs text-white"
              />
              <button
                type="button"
                onClick={() => void handleProgress(g.id)}
                className="rounded-lg bg-[#1D1638] hover:bg-zinc-700 px-3 py-1.5 text-xs text-white"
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
            <FileText className="h-4 w-4 text-violet-400" />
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
            className="flex-1 rounded-lg border border-[#34285A] bg-[#0D0920] px-3 py-1.5 text-xs text-white"
          />
          <button
            type="submit"
            className="rounded-lg bg-[#1D1638] px-3 py-1.5 text-xs text-white"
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
              <p className="text-[#E5DEF8]">{d.summary}</p>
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
            className="w-full rounded-lg border border-[#34285A] bg-[#0D0920] px-3 py-2 text-xs text-white"
          />
          <textarea
            rows={3}
            value={transcript}
            onChange={(e) => setTranscript(e.target.value)}
            placeholder="Paste meeting notes or transcript (include decisions / action items)..."
            className="w-full rounded-lg border border-[#34285A] bg-[#0D0920] px-3 py-2 text-xs text-white"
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
              <p className="text-[#E5DEF8]">{m.summary}</p>
              {m.decisions && (
                <p className="text-violet-400">Decisions: {m.decisions}</p>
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
                      className="flex items-center gap-1.5 text-left text-[#E5DEF8]"
                    >
                      <CheckCircle2
                        className={`h-3.5 w-3.5 ${
                          item.completed ? "text-emerald-400" : "text-zinc-600"
                        }`}
                      />
                      <span className={item.completed ? "line-through text-[#82799F]" : ""}>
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
  const [headless, setHeadless] = useState(false);
  const [browserInfo, setBrowserInfo] = useState<{
    configured_engine: string;
    executable_path: string;
    executable_exists: boolean;
  } | null>(null);

  const load = useCallback(async () => {
    const [items, bstat] = await Promise.all([
      miraApi.listAutomationLogs(),
      miraApi.browserStatus().catch(() => null),
    ]);
    setLogs(items);
    if (bstat) {
      setBrowserInfo(bstat);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  const handleRun = async (e: FormEvent) => {
    e.preventDefault();
    await miraApi.executeAutomation(action, targetUrl, { headless });
    await load();
  };

  return (
    <section className="rounded-xl glass-panel p-5 space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 className="text-base font-semibold text-white flex items-center gap-2">
          <Bot className="h-4 w-4 text-violet-400" />
          Browser Automation &amp; Confirmation Gate
        </h2>
        {browserInfo && (
          <span className="text-[11px] rounded-full border border-white/[0.1] bg-white/[0.04] px-2.5 py-0.5 text-violet-300">
            Engine: {browserInfo.configured_engine}{" "}
            {browserInfo.executable_exists ? "(detected)" : "(fallback)"}
          </span>
        )}
      </div>

      <form onSubmit={handleRun} className="flex flex-wrap gap-2 items-center">
        <select
          value={action}
          onChange={(e) => setAction(e.target.value)}
          className="rounded-lg glass-well px-3 py-2 text-xs text-[#F7F4FF]"
        >
          <option value="navigate" className="bg-[#15102B]">navigate</option>
          <option value="extract_text" className="bg-[#15102B]">extract_text</option>
          <option value="open_tab" className="bg-[#15102B]">open_tab</option>
          <option value="list_tabs" className="bg-[#15102B]">list_tabs</option>
          <option value="submit_form" className="bg-[#15102B]">submit_form (requires confirmation)</option>
        </select>
        <input
          type="text"
          value={targetUrl}
          onChange={(e) => setTargetUrl(e.target.value)}
          placeholder="Target URL (https://...)"
          className="flex-1 min-w-[220px] rounded-lg glass-well px-3 py-2 text-xs text-white"
        />
        <label className="inline-flex items-center gap-1.5 text-[11px] text-[#E5DEF8] px-2">
          <input
            type="checkbox"
            checked={!headless}
            onChange={(e) => setHeadless(!e.target.checked)}
            className="accent-violet-400"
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
              <span className="rounded bg-[#1D1638] px-2 py-0.5 text-[11px] text-[#E5DEF8]">
                {log.status}
              </span>
            </div>
            {log.result_summary && (
              <p className="text-[#B9B0D0]">{log.result_summary}</p>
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
          <Lock className="h-4 w-4 text-violet-400" />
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
            className={`rounded-lg px-3 py-1.5 ${
              mode === "login"
                ? "glass-btn-primary text-white"
                : "glass-btn-secondary text-[#E5DEF8]"
            }`}
          >
            Login
          </button>
          <button
            type="button"
            onClick={() => setMode("register")}
            className={`rounded-lg px-3 py-1.5 ${
              mode === "register"
                ? "glass-btn-primary text-white"
                : "glass-btn-secondary text-[#E5DEF8]"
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
              className="w-full rounded-lg glass-well px-3 py-2 text-xs text-white focus:outline-none focus:ring-2 focus:ring-violet-400/70"
            />
          )}
          <input
            type="email"
            required
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            placeholder="Email address"
            className="w-full rounded-lg glass-well px-3 py-2 text-xs text-white focus:outline-none focus:ring-2 focus:ring-violet-400/70"
          />
          <input
            type="password"
            required
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            placeholder="Password (min 6 chars)"
            className="w-full rounded-lg glass-well px-3 py-2 text-xs text-white focus:outline-none focus:ring-2 focus:ring-violet-400/70"
          />
          <button
            type="submit"
            className="rounded-lg glass-btn-primary px-4 py-2 text-xs font-medium text-white"
          >
            {mode === "register" ? "Create Account" : "Sign In"}
          </button>
        </form>

        {message && <p className="text-xs text-violet-400">{message}</p>}
      </section>

      <section className="rounded-xl glass-panel p-5 space-y-4">
        <div className="flex items-center justify-between">
          <h2 className="text-base font-semibold text-white flex items-center gap-2">
            <Languages className="h-4 w-4 text-violet-400" />
            Voice, Language &amp; Privacy Controls
          </h2>
          <span className="text-[11px] rounded-full border border-white/[0.1] bg-white/[0.04] px-2.5 py-0.5 text-[#E5DEF8]">
            Zero raw audio retained
          </span>
        </div>

        {voicePref && (
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-xs">
            <label className="space-y-1">
              <span className="text-[#B9B0D0]">Input Mode</span>
              <select
                value={voicePref.input_mode}
                onChange={(e) =>
                  void updateVoice({
                    input_mode: e.target.value as "auto" | "preferred",
                  })
                }
                className="w-full rounded-lg glass-well px-2.5 py-2 text-[#F7F4FF]"
              >
                <option value="auto" className="bg-[#15102B]">
                  Auto (Detect &amp; Switch)
                </option>
                <option value="preferred" className="bg-[#15102B]">
                  Preferred Language
                </option>
              </select>
            </label>

            <label className="space-y-1">
              <span className="text-[#B9B0D0]">Preferred Language</span>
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
                className="w-full rounded-lg glass-well px-2.5 py-2 text-[#F7F4FF]"
              >
                <option value="en" className="bg-[#15102B]">
                  English (en)
                </option>
                <option value="ta" className="bg-[#15102B]">
                  Tamil · தமிழ் (ta)
                </option>
                <option value="te" className="bg-[#15102B]">
                  Telugu · తెలుగు (te)
                </option>
                <option value="hi" className="bg-[#15102B]">
                  Hindi · हिंदी (hi)
                </option>
              </select>
            </label>

            <label className="space-y-1">
              <span className="text-[#B9B0D0]">Spoken Register</span>
              <select
                value={voicePref.register}
                onChange={(e) =>
                  void updateVoice({
                    register: e.target.value as "everyday" | "polite",
                  })
                }
                className="w-full rounded-lg glass-well px-2.5 py-2 text-[#F7F4FF]"
              >
                <option value="everyday" className="bg-[#15102B]">
                  Casual &amp; General (Default)
                </option>
                <option value="polite" className="bg-[#15102B]">
                  Polite Respectful
                </option>
              </select>
            </label>

            <label className="space-y-1">
              <span className="text-[#B9B0D0]">LLM Engine</span>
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
                className="w-full rounded-lg glass-well px-2.5 py-2 text-[#F7F4FF]"
              >
                <option value="auto" className="bg-[#15102B]">
                  Auto (Gemini → Fallback)
                </option>
                <option value="gemini" className="bg-[#15102B]">
                  Gemini Cloud
                </option>
                <option value="ollama" className="bg-[#15102B]">
                  Ollama Local (Free OSS)
                </option>
                <option value="local" className="bg-[#15102B]">
                  Offline Intent Router
                </option>
              </select>
            </label>
          </div>
        )}

        {voiceHealth && (
          <div className="rounded-lg glass-well p-3 text-[11px] text-[#E5DEF8] space-y-1">
            <div className="flex items-center justify-between">
              <span className="text-[#B9B0D0]">Local ASR (faster-whisper)</span>
              <span
                className={
                  asrHealth?.fallback_asr?.installed
                    ? "text-emerald-400"
                    : "text-[#82799F]"
                }
              >
                {asrHealth?.fallback_asr?.installed
                  ? `${asrHealth.fallback_asr.model_id} ready`
                  : "not installed"}
              </span>
            </div>
            <div className="flex items-center justify-between">
              <span className="text-[#B9B0D0]">Ollama Local Runtime</span>
              <span
                className={
                  llmHealth?.ollama_reachable
                    ? "text-emerald-400"
                    : "text-[#B9B0D0]"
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
          <p className="text-xs font-medium text-[#F7F4FF] flex items-center gap-1.5">
            <ShieldCheck className="h-3.5 w-3.5 text-violet-400" />
            Consent Preferences
          </p>
          <div className="space-y-1.5">
            {consents.map((c) => (
              <label
                key={c.id}
                className="flex items-center justify-between rounded-lg glass-well px-3 py-2 text-xs cursor-pointer"
              >
                <span className="text-[#F7F4FF] capitalize">
                  {c.purpose.replaceAll("_", " ")}
                </span>
                <input
                  type="checkbox"
                  checked={c.granted}
                  onChange={() => void toggleConsent(c.purpose, c.granted)}
                  className="accent-violet-400 h-3.5 w-3.5"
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
            <Download className="h-3.5 w-3.5 text-violet-400" />
            Export My Data
          </button>
          <button
            type="button"
            onClick={() => void handleDeleteData()}
            onMouseLeave={() => setConfirmWipe(false)}
            className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs border transition-colors ${
              confirmWipe
                ? "border-rose-400/60 bg-rose-500/20 text-rose-200"
                : "border-white/[0.1] bg-white/[0.04] text-[#E5DEF8] hover:border-rose-400/40"
            }`}
          >
            <Trash2 className="h-3.5 w-3.5 text-rose-400" />
            {confirmWipe ? "Click again to confirm wipe" : "Clear History & Memory"}
          </button>
        </div>

        {privacyMsg && <p className="text-xs text-violet-400">{privacyMsg}</p>}
      </section>

      <section className="lg:col-span-2 rounded-xl glass-panel p-5 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2 className="text-base font-semibold text-white flex items-center gap-2">
            <Bot className="h-4 w-4 text-violet-400" />
            Personal Gmail &amp; Free MCP Integration Hub
          </h2>
          <span className="text-[11px] rounded-full border border-white/[0.1] bg-white/[0.04] px-2.5 py-0.5 text-[#E5DEF8]">
            100% Free · OAuth PKCE / Local ICS / FastMCP
          </span>
        </div>

        <div className="grid grid-cols-1 lg:grid-cols-2 gap-4 text-xs">
          <div className="rounded-xl glass-well p-4 space-y-3">
            <p className="font-medium text-[#F7F4FF]">
              Connect Personal Gmail Account
            </p>
            <input
              type="email"
              value={gmailAddress}
              onChange={(e) => setGmailAddress(e.target.value)}
              placeholder="your.name@gmail.com"
              className="w-full rounded-lg border border-white/[0.1] bg-black/20 px-3 py-2 text-[#F7F4FF]"
            />
            <input
              type="url"
              value={icsUrl}
              onChange={(e) => setIcsUrl(e.target.value)}
              placeholder="Optional free Google Calendar Secret .ics URL"
              className="w-full rounded-lg border border-white/[0.1] bg-black/20 px-3 py-2 text-[#F7F4FF]"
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
              <p className="font-medium text-[#F7F4FF]">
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
                  className="rounded-md border border-white/[0.08] bg-white/[0.04] px-2 py-1 text-[11px] text-violet-300 hover:bg-white/[0.08]"
                >
                  {t.name}
                </button>
              ))}
            </div>
            {mcpOutput && (
              <pre className="rounded-lg bg-black/30 p-2.5 text-[11px] text-[#E5DEF8] overflow-x-auto max-h-36 whitespace-pre-wrap">
                {mcpOutput}
              </pre>
            )}
          </div>
        </div>
      </section>
    </div>
  );
}
