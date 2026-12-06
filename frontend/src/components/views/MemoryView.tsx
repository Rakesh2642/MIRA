"use client";

import { FormEvent, useCallback, useEffect, useState } from "react";
import {
  AlertTriangle,
  Archive,
  BookOpen,
  Brain,
  Check,
  Edit3,
  History,
  Layers,
  Plus,
  Search,
  Sparkles,
  Trash2,
} from "lucide-react";
import {
  EpisodeItem,
  MemoryDetail,
  MemoryItem,
  MemorySearchHit,
  miraApi,
  OpenConflictItem,
  PreferenceItem,
  ResearchJobItem,
  RoutineItem,
} from "@/lib/api";

type ExplorerTab =
  | "active"
  | "candidate"
  | "conflicts"
  | "episodes"
  | "research"
  | "archived";

export function MemoryView() {
  const [tab, setTab] = useState<ExplorerTab>("active");
  const [memories, setMemories] = useState<MemoryItem[]>([]);
  const [conflicts, setConflicts] = useState<OpenConflictItem[]>([]);
  const [episodes, setEpisodes] = useState<EpisodeItem[]>([]);
  const [routines, setRoutines] = useState<RoutineItem[]>([]);
  const [researchJobs, setResearchJobs] = useState<ResearchJobItem[]>([]);
  const [prefs, setPrefs] = useState<PreferenceItem[]>([]);
  const [searchQuery, setSearchQuery] = useState("");
  const [searchHits, setSearchHits] = useState<MemorySearchHit[] | null>(null);

  const [newContent, setNewContent] = useState("");
  const [newCategory, setNewCategory] = useState("general");
  const [editingId, setEditingId] = useState<string | null>(null);
  const [editingContent, setEditingContent] = useState("");
  const [historyDetail, setHistoryDetail] = useState<MemoryDetail | null>(null);

  const [researchTopic, setResearchTopic] = useState("");
  const [researchQuestion, setResearchQuestion] = useState("");
  const [statusNotice, setStatusNotice] = useState<string | null>(null);

  const [prefKey, setPrefKey] = useState("");
  const [prefValue, setPrefValue] = useState("");

  const load = useCallback(async () => {
    const statusFilter =
      tab === "active" || tab === "candidate" || tab === "archived"
        ? tab
        : "active";
    const [m, p, c, eps, rts, rjobs] = await Promise.all([
      miraApi.listMemories(statusFilter),
      miraApi.listPreferences(),
      miraApi.listOpenConflicts().catch(() => []),
      miraApi.listEpisodes().catch(() => []),
      miraApi.listRoutines().catch(() => []),
      miraApi.listResearchJobs().catch(() => []),
    ]);
    setMemories(m);
    setPrefs(p);
    setConflicts(c);
    setEpisodes(eps);
    setRoutines(rts);
    setResearchJobs(rjobs);
  }, [tab]);

  useEffect(() => {
    void load();
  }, [load]);

  const handleCreate = async (e: FormEvent) => {
    e.preventDefault();
    if (!newContent.trim()) return;
    await miraApi.createMemory(newContent.trim(), newCategory);
    setNewContent("");
    setSearchHits(null);
    setStatusNotice("Saved memory with provenance.");
    await load();
  };

  const handleSearch = async (e: FormEvent) => {
    e.preventDefault();
    if (!searchQuery.trim()) {
      setSearchHits(null);
      return;
    }
    const hits = await miraApi.searchMemories(searchQuery.trim());
    setSearchHits(hits);
  };

  const handleSaveCorrection = async (id: string) => {
    if (!editingContent.trim()) return;
    await miraApi.correctMemory(id, editingContent.trim(), "ui_correction");
    setEditingId(null);
    setStatusNotice("Recorded versioned correction.");
    await load();
  };

  const handleApprove = async (id: string) => {
    await miraApi.approveMemory(id);
    setStatusNotice("Candidate memory approved to Active.");
    await load();
  };

  const handleArchive = async (id: string) => {
    await miraApi.archiveMemory(id);
    setStatusNotice("Memory archived with validity end timestamp.");
    await load();
  };

  const handleDelete = async (id: string) => {
    await miraApi.deleteMemory(id);
    if (historyDetail?.memory.id === id) setHistoryDetail(null);
    await load();
  };

  const handleToggleHistory = async (id: string) => {
    if (historyDetail?.memory.id === id) {
      setHistoryDetail(null);
      return;
    }
    setHistoryDetail(await miraApi.getMemoryDetail(id));
  };

  const handleResolveConflict = async (
    conflictId: string,
    resolution:
      | "resolved_keep_existing"
      | "resolved_use_new"
      | "resolved_both_temporal"
  ) => {
    await miraApi.resolveConflict(conflictId, resolution);
    setStatusNotice("Conflict resolved and versioned.");
    await load();
  };

  const handleConsolidate = async () => {
    const res = await miraApi.runConsolidation();
    setStatusNotice(
      `Consolidated ${res.consolidated_episodes} episode(s) into traceable summary.`
    );
    await load();
  };

  const handleRunResearch = async (e: FormEvent) => {
    e.preventDefault();
    if (!researchTopic.trim() || !researchQuestion.trim()) return;
    await miraApi.createResearchJob(
      researchTopic.trim(),
      researchQuestion.trim()
    );
    setResearchTopic("");
    setResearchQuestion("");
    setStatusNotice("Research job completed with source trust tiers.");
    await load();
  };

  const handleUpsertPref = async (e: FormEvent) => {
    e.preventDefault();
    if (!prefKey.trim() || !prefValue.trim()) return;
    await miraApi.upsertPreference(prefKey.trim(), prefValue.trim());
    setPrefKey("");
    setPrefValue("");
    await load();
  };

  const tabs: { id: ExplorerTab; label: string; count?: number }[] = [
    { id: "active", label: "Active", count: tab === "active" ? memories.length : undefined },
    { id: "candidate", label: "Approvals" },
    { id: "conflicts", label: "Conflicts", count: conflicts.length },
    { id: "episodes", label: "Episodes & Routines", count: episodes.length },
    { id: "research", label: "Research KB", count: researchJobs.length },
    { id: "archived", label: "Archived" },
  ];

  return (
    <div className="space-y-6">
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        <section className="lg:col-span-8 rounded-xl glass-panel p-5 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h2 className="text-base font-semibold text-white flex items-center gap-2">
              <Brain className="h-4 w-4 text-violet-400" />
              Governed Memory &amp; Knowledge Explorer
            </h2>
            <div className="flex flex-wrap gap-1 rounded-lg glass-well p-1 text-[11px]">
              {tabs.map((t) => (
                <button
                  key={t.id}
                  type="button"
                  onClick={() => setTab(t.id)}
                  className={`px-2.5 py-1 rounded-md transition-colors ${tab === t.id
                      ? "bg-white/[0.12] text-violet-300 font-medium"
                      : "text-[#B9B0D0] hover:text-[#F7F4FF]"
                    }`}
                >
                  {t.label}
                  {typeof t.count === "number" && t.count > 0 ? ` (${t.count})` : ""}
                </button>
              ))}
            </div>
          </div>

          {statusNotice && (
            <p className="text-xs text-violet-400">{statusNotice}</p>
          )}

          {(tab === "active" || tab === "candidate" || tab === "archived") && (
            <>
              <form onSubmit={handleSearch} className="flex gap-2">
                <input
                  type="text"
                  value={searchQuery}
                  onChange={(e) => setSearchQuery(e.target.value)}
                  placeholder="Hybrid lexical + vector RRF search across memories..."
                  className="flex-1 rounded-lg glass-well px-3 py-2 text-xs text-white focus:outline-none focus:ring-2 focus:ring-violet-400/70"
                />
                <button
                  type="submit"
                  className="inline-flex items-center gap-1 rounded-lg glass-btn-primary px-3 py-2 text-xs font-medium text-white"
                >
                  <Search className="h-3.5 w-3.5" />
                  Search
                </button>
                {searchHits && (
                  <button
                    type="button"
                    onClick={() => {
                      setSearchHits(null);
                      setSearchQuery("");
                    }}
                    className="rounded-lg glass-btn-secondary px-3 py-2 text-xs text-[#E5DEF8]"
                  >
                    Clear
                  </button>
                )}
              </form>

              {searchHits && (
                <div className="rounded-xl border border-violet-400/30 bg-violet-400/5 p-3 space-y-2">
                  <p className="text-xs font-medium text-violet-400">
                    Hybrid RRF Evidence Results ({searchHits.length})
                  </p>
                  {searchHits.map((hit) => (
                    <div
                      key={hit.id}
                      className="text-xs text-[#F7F4FF] flex justify-between gap-2 glass-well rounded p-2"
                    >
                      <span>{hit.content}</span>
                      <span className="text-violet-400 font-mono">
                        {hit.score.toFixed(2)}
                      </span>
                    </div>
                  ))}
                </div>
              )}

              {tab === "active" && (
                <form onSubmit={handleCreate} className="flex flex-wrap gap-2">
                  <input
                    type="text"
                    value={newContent}
                    onChange={(e) => setNewContent(e.target.value)}
                    placeholder="Add an evidence-backed fact, decision, or preference..."
                    className="flex-1 min-w-[220px] rounded-lg glass-well px-3 py-2 text-xs text-white focus:outline-none focus:ring-2 focus:ring-violet-400/70"
                  />
                  <select
                    value={newCategory}
                    onChange={(e) => setNewCategory(e.target.value)}
                    className="rounded-lg glass-well px-2.5 py-2 text-xs text-[#F7F4FF]"
                  >
                    <option value="general" className="bg-[#15102B]">general</option>
                    <option value="preference" className="bg-[#15102B]">preference</option>
                    <option value="project" className="bg-[#15102B]">project</option>
                    <option value="learning" className="bg-[#15102B]">learning</option>
                    <option value="decision" className="bg-[#15102B]">decision</option>
                  </select>
                  <button
                    type="submit"
                    className="inline-flex items-center gap-1 rounded-lg glass-btn-secondary px-3 py-2 text-xs font-medium text-white"
                  >
                    <Plus className="h-3.5 w-3.5" />
                    Save Memory
                  </button>
                </form>
              )}

              <ul className="space-y-2 max-h-[420px] overflow-y-auto pr-1">
                {memories.length === 0 ? (
                  <li className="text-xs text-[#82799F] py-3">
                    No {tab} memories found.
                  </li>
                ) : (
                  memories.map((mem) => (
                    <li
                      key={mem.id}
                      className="rounded-xl glass-well p-3 text-xs space-y-2"
                    >
                      {editingId === mem.id ? (
                        <div className="flex gap-2">
                          <input
                            type="text"
                            value={editingContent}
                            onChange={(e) => setEditingContent(e.target.value)}
                            className="flex-1 rounded border border-violet-400 bg-[#15102B] px-2.5 py-1.5 text-white"
                          />
                          <button
                            type="button"
                            onClick={() => void handleSaveCorrection(mem.id)}
                            className="rounded glass-btn-primary px-2.5 py-1 text-white"
                          >
                            Commit Correction
                          </button>
                        </div>
                      ) : (
                        <div className="flex items-start justify-between gap-3">
                          <div className="space-y-1.5">
                            <p className="text-[#F7F4FF]">{mem.content}</p>
                            <div className="flex flex-wrap gap-1.5 text-[10px] text-[#B9B0D0]">
                              <span className="rounded bg-white/[0.06] px-1.5 py-0.5 text-[#E5DEF8]">
                                {mem.memory_type || "fact"} · {mem.category}
                              </span>
                              <span className="rounded bg-white/[0.06] px-1.5 py-0.5">
                                {mem.sensitivity || "personal"}
                              </span>
                              {typeof mem.confidence === "number" && (
                                <span className="rounded bg-white/[0.06] px-1.5 py-0.5 tabular-nums">
                                  {Math.round(mem.confidence * 100)}% conf
                                </span>
                              )}
                              <span>source: {mem.source}</span>
                            </div>
                          </div>
                          <div className="flex items-center gap-1 shrink-0">
                            {tab === "candidate" && (
                              <button
                                type="button"
                                onClick={() => void handleApprove(mem.id)}
                                className="p-1 text-emerald-400 hover:text-emerald-300"
                                title="Approve candidate"
                              >
                                <Check className="h-3.5 w-3.5" />
                              </button>
                            )}
                            <button
                              type="button"
                              onClick={() => void handleToggleHistory(mem.id)}
                              className="p-1 text-[#B9B0D0] hover:text-violet-400"
                              title="Version history"
                            >
                              <History className="h-3.5 w-3.5" />
                            </button>
                            <button
                              type="button"
                              onClick={() => {
                                setEditingId(mem.id);
                                setEditingContent(mem.content);
                              }}
                              className="p-1 text-[#B9B0D0] hover:text-violet-400"
                              title="Correct memory"
                            >
                              <Edit3 className="h-3.5 w-3.5" />
                            </button>
                            {tab === "active" && (
                              <button
                                type="button"
                                onClick={() => void handleArchive(mem.id)}
                                className="p-1 text-[#B9B0D0] hover:text-amber-300"
                                title="Archive memory"
                              >
                                <Archive className="h-3.5 w-3.5" />
                              </button>
                            )}
                            <button
                              type="button"
                              onClick={() => void handleDelete(mem.id)}
                              className="p-1 text-[#B9B0D0] hover:text-rose-400"
                              title="Delete memory"
                            >
                              <Trash2 className="h-3.5 w-3.5" />
                            </button>
                          </div>
                        </div>
                      )}

                      {historyDetail?.memory.id === mem.id && (
                        <div className="mt-2 pt-2 border-t border-white/[0.08] space-y-1 text-[11px] text-[#B9B0D0]">
                          <p className="font-medium text-violet-300">
                            Version History ({historyDetail.versions.length})
                          </p>
                          {historyDetail.versions.map((v) => (
                            <div key={v.id} className="flex justify-between gap-2">
                              <span>
                                v{v.version} ({v.reason}): {v.new_value}
                              </span>
                              <span className="text-[#82799F]">{v.actor}</span>
                            </div>
                          ))}
                        </div>
                      )}
                    </li>
                  ))
                )}
              </ul>
            </>
          )}

          {tab === "conflicts" && (
            <div className="space-y-3">
              {conflicts.length === 0 ? (
                <p className="text-xs text-[#B9B0D0] py-3">
                  No open memory conflicts. MIRA holds contradictions here instead of silently overwriting facts.
                </p>
              ) : (
                conflicts.map((c) => (
                  <div key={c.id} className="rounded-xl glass-well p-3.5 space-y-2.5 text-xs">
                    <div className="flex items-center gap-1.5 text-amber-300 font-medium">
                      <AlertTriangle className="h-3.5 w-3.5" />
                      Contradiction Detected
                    </div>
                    <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
                      <div className="rounded-lg border border-white/[0.08] bg-white/[0.02] p-2.5">
                        <p className="text-[10px] uppercase text-[#B9B0D0] mb-1">Existing</p>
                        <p className="text-[#F7F4FF]">{c.existing?.content ?? "-"}</p>
                      </div>
                      <div className="rounded-lg border border-violet-400/20 bg-violet-400/5 p-2.5">
                        <p className="text-[10px] uppercase text-violet-300 mb-1">New Candidate</p>
                        <p className="text-[#F7F4FF]">{c.candidate?.content ?? "-"}</p>
                      </div>
                    </div>
                    <div className="flex flex-wrap gap-2">
                      <button
                        type="button"
                        onClick={() => void handleResolveConflict(c.id, "resolved_keep_existing")}
                        className="rounded-lg glass-btn-secondary px-2.5 py-1"
                      >
                        Keep Existing
                      </button>
                      <button
                        type="button"
                        onClick={() => void handleResolveConflict(c.id, "resolved_use_new")}
                        className="rounded-lg glass-btn-primary px-2.5 py-1 text-white"
                      >
                        Use New (Supersede)
                      </button>
                      <button
                        type="button"
                        onClick={() => void handleResolveConflict(c.id, "resolved_both_temporal")}
                        className="rounded-lg glass-btn-secondary px-2.5 py-1"
                      >
                        Keep Both Temporally
                      </button>
                    </div>
                  </div>
                ))
              )}
            </div>
          )}

          {tab === "episodes" && (
            <div className="space-y-4 text-xs">
              <div className="flex items-center justify-between">
                <p className="text-[#E5DEF8] font-medium flex items-center gap-1.5">
                  <Layers className="h-3.5 w-3.5 text-violet-400" />
                  Episodic Trace &amp; Routine Candidates
                </p>
                <button
                  type="button"
                  onClick={() => void handleConsolidate()}
                  className="inline-flex items-center gap-1 rounded-lg glass-btn-secondary px-2.5 py-1"
                >
                  <Sparkles className="h-3 w-3 text-violet-400" />
                  Consolidate Unmerged Episodes
                </button>
              </div>
              {routines.length > 0 && (
                <div className="space-y-2">
                  <p className="text-[11px] text-[#B9B0D0]">Detected Routines</p>
                  {routines.map((r) => (
                    <div key={r.id} className="rounded-lg glass-well p-2.5 flex items-center justify-between">
                      <div>
                        <p className="text-[#F7F4FF] font-medium">{r.name}</p>
                        <p className="text-[10px] text-[#B9B0D0]">
                          Observed {r.observation_count}x · {r.confirmation_status}
                        </p>
                      </div>
                      {r.confirmation_status === "candidate" && (
                        <button
                          type="button"
                          onClick={() => void miraApi.confirmRoutine(r.id, true).then(load)}
                          className="rounded glass-btn-primary px-2.5 py-1 text-white"
                        >
                          Confirm Routine
                        </button>
                      )}
                    </div>
                  ))}
                </div>
              )}
              <div className="space-y-2 max-h-[280px] overflow-y-auto">
                {episodes.length === 0 ? (
                  <p className="text-[#82799F]">No episodes recorded yet.</p>
                ) : (
                  episodes.map((ep) => (
                    <div key={ep.id} className="rounded-lg glass-well p-2.5 space-y-1">
                      <div className="flex justify-between">
                        <span className="text-[#F7F4FF] font-medium">{ep.title}</span>
                        <span className="text-[10px] text-[#B9B0D0]">
                          {ep.sentiment_label} {ep.consolidated ? "· merged" : ""}
                        </span>
                      </div>
                      <p className="text-[#B9B0D0]">{ep.outcome || ep.context}</p>
                    </div>
                  ))
                )}
              </div>
            </div>
          )}

          {tab === "research" && (
            <div className="space-y-4 text-xs">
              <form onSubmit={handleRunResearch} className="flex flex-wrap gap-2">
                <input
                  type="text"
                  value={researchTopic}
                  onChange={(e) => setResearchTopic(e.target.value)}
                  placeholder="Topic (e.g. pgvector HNSW)"
                  className="w-44 rounded-lg glass-well px-3 py-2 text-white"
                />
                <input
                  type="text"
                  value={researchQuestion}
                  onChange={(e) => setResearchQuestion(e.target.value)}
                  placeholder="Question to research with source trust tiers..."
                  className="flex-1 min-w-[200px] rounded-lg glass-well px-3 py-2 text-white"
                />
                <button
                  type="submit"
                  className="inline-flex items-center gap-1 rounded-lg glass-btn-primary px-3 py-2 font-medium text-white"
                >
                  <BookOpen className="h-3.5 w-3.5" />
                  Ingest Research
                </button>
              </form>
              <div className="space-y-2 max-h-[300px] overflow-y-auto">
                {researchJobs.length === 0 ? (
                  <p className="text-[#82799F]">No research ingestion jobs run yet.</p>
                ) : (
                  researchJobs.map((job) => (
                    <div key={job.id} className="rounded-lg glass-well p-3 space-y-1">
                      <div className="flex justify-between font-medium text-[#F7F4FF]">
                        <span>{job.topic}</span>
                        <span className="text-[10px] text-violet-400 uppercase">{job.status}</span>
                      </div>
                      <p className="text-[#E5DEF8] whitespace-pre-wrap">{job.summary}</p>
                    </div>
                  ))
                )}
              </div>
            </div>
          )}
        </section>

        <section className="lg:col-span-4 rounded-xl glass-panel p-5 space-y-4">
          <h2 className="text-base font-semibold text-white">
            User Preferences
          </h2>
          <form onSubmit={handleUpsertPref} className="space-y-2">
            <input
              type="text"
              value={prefKey}
              onChange={(e) => setPrefKey(e.target.value)}
              placeholder="Preference key (e.g. proactive_digest)"
              className="w-full rounded-lg glass-well px-3 py-2 text-xs text-white"
            />
            <input
              type="text"
              value={prefValue}
              onChange={(e) => setPrefValue(e.target.value)}
              placeholder="Value (e.g. morning 8am)"
              className="w-full rounded-lg glass-well px-3 py-2 text-xs text-white"
            />
            <button
              type="submit"
              className="w-full rounded-lg glass-btn-secondary py-2 text-xs font-medium text-white"
            >
              Save Preference
            </button>
          </form>

          <ul className="space-y-2">
            {prefs.map((p) => (
              <li
                key={p.id}
                className="flex justify-between rounded-lg glass-well px-3 py-2 text-xs"
              >
                <span className="font-mono text-violet-400">{p.key}</span>
                <span className="text-[#F7F4FF]">{p.value}</span>
              </li>
            ))}
          </ul>
        </section>
      </div>
    </div>
  );
}
