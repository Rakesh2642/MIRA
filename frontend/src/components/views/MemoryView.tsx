"use client";

import { FormEvent, useCallback, useEffect, useState } from "react";
import { Brain, Edit3, Plus, Search, Trash2 } from "lucide-react";
import { MemoryItem, MemorySearchHit, miraApi, PreferenceItem } from "@/lib/api";

export function MemoryView() {
  const [memories, setMemories] = useState<MemoryItem[]>([]);
  const [prefs, setPrefs] = useState<PreferenceItem[]>([]);
  const [searchQuery, setSearchQuery] = useState("");
  const [searchHits, setSearchHits] = useState<MemorySearchHit[] | null>(null);

  const [newContent, setNewContent] = useState("");
  const [newCategory, setNewCategory] = useState("general");
  const [editingId, setEditingId] = useState<string | null>(null);
  const [editingContent, setEditingContent] = useState("");

  const [prefKey, setPrefKey] = useState("");
  const [prefValue, setPrefValue] = useState("");

  const load = useCallback(async () => {
    const [m, p] = await Promise.all([
      miraApi.listMemories(),
      miraApi.listPreferences(),
    ]);
    setMemories(m);
    setPrefs(p);
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  const handleCreate = async (e: FormEvent) => {
    e.preventDefault();
    if (!newContent.trim()) return;
    await miraApi.createMemory(newContent.trim(), newCategory);
    setNewContent("");
    setSearchHits(null);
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

  const handleSaveEdit = async (id: string) => {
    if (!editingContent.trim()) return;
    await miraApi.updateMemory(id, editingContent.trim());
    setEditingId(null);
    await load();
  };

  const handleDelete = async (id: string) => {
    await miraApi.deleteMemory(id);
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

  return (
    <div className="space-y-6">
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        <section className="lg:col-span-8 rounded-xl glass-panel p-5 space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="text-base font-semibold text-white flex items-center gap-2">
              <Brain className="h-4 w-4 text-sky-400" />
              Long-Term Personal Memory ({memories.length})
            </h2>
          </div>

          <form onSubmit={handleSearch} className="flex gap-2">
            <input
              type="text"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              placeholder="Semantic search across saved memories..."
              className="flex-1 rounded-lg border border-zinc-700 bg-[#0c0c0f] px-3 py-2 text-xs text-white"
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
                className="rounded-lg border border-zinc-700 px-3 py-2 text-xs text-zinc-300"
              >
                Clear
              </button>
            )}
          </form>

          {searchHits && (
            <div className="rounded-xl border border-cyan-500/30 bg-cyan-500/5 p-3 space-y-2">
              <p className="text-xs font-medium text-sky-400">
                Search Results ({searchHits.length})
              </p>
              {searchHits.map((hit) => (
                <div
                  key={hit.id}
                  className="text-xs text-zinc-200 flex justify-between gap-2 bg-[#0c0c0f] rounded p-2"
                >
                  <span>{hit.content}</span>
                  <span className="text-sky-400 font-mono">
                    {hit.score.toFixed(2)}
                  </span>
                </div>
              ))}
            </div>
          )}

          <form onSubmit={handleCreate} className="flex flex-wrap gap-2">
            <input
              type="text"
              value={newContent}
              onChange={(e) => setNewContent(e.target.value)}
              placeholder="Add an important fact, decision, or preference..."
              className="flex-1 min-w-[220px] rounded-lg border border-zinc-700 bg-[#0c0c0f] px-3 py-2 text-xs text-white"
            />
            <select
              value={newCategory}
              onChange={(e) => setNewCategory(e.target.value)}
              className="rounded-lg border border-zinc-700 bg-[#0c0c0f] px-2.5 py-2 text-xs text-zinc-200"
            >
              <option value="general">general</option>
              <option value="preference">preference</option>
              <option value="project">project</option>
              <option value="learning">learning</option>
              <option value="decision">decision</option>
            </select>
            <button
              type="submit"
              className="inline-flex items-center gap-1 rounded-lg bg-zinc-800 hover:bg-zinc-700 px-3 py-2 text-xs font-medium text-white"
            >
              <Plus className="h-3.5 w-3.5" />
              Save Memory
            </button>
          </form>

          <ul className="space-y-2 max-h-[420px] overflow-y-auto pr-1">
            {memories.length === 0 ? (
              <li className="text-xs text-zinc-500 py-3">
                No saved memories yet.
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
                        className="flex-1 rounded border border-blue-500 bg-zinc-900 px-2.5 py-1.5 text-white"
                      />
                      <button
                        type="button"
                        onClick={() => void handleSaveEdit(mem.id)}
                        className="rounded bg-sky-500 px-2.5 py-1 text-white"
                      >
                        Save
                      </button>
                    </div>
                  ) : (
                    <div className="flex items-start justify-between gap-3">
                      <div className="space-y-1">
                        <p className="text-zinc-100">{mem.content}</p>
                        <div className="flex gap-2 text-[10px] text-zinc-400">
                          <span className="rounded bg-zinc-800 px-1.5 py-0.5">
                            {mem.category}
                          </span>
                          <span>source: {mem.source}</span>
                        </div>
                      </div>
                      <div className="flex items-center gap-1.5 shrink-0">
                        <button
                          type="button"
                          onClick={() => {
                            setEditingId(mem.id);
                            setEditingContent(mem.content);
                          }}
                          className="p-1 text-zinc-400 hover:text-sky-400"
                          title="Edit memory"
                        >
                          <Edit3 className="h-3.5 w-3.5" />
                        </button>
                        <button
                          type="button"
                          onClick={() => void handleDelete(mem.id)}
                          className="p-1 text-zinc-400 hover:text-rose-400"
                          title="Delete memory"
                        >
                          <Trash2 className="h-3.5 w-3.5" />
                        </button>
                      </div>
                    </div>
                  )}
                </li>
              ))
            )}
          </ul>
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
              className="w-full rounded-lg border border-zinc-700 bg-[#0c0c0f] px-3 py-2 text-xs text-white"
            />
            <input
              type="text"
              value={prefValue}
              onChange={(e) => setPrefValue(e.target.value)}
              placeholder="Value (e.g. morning 8am)"
              className="w-full rounded-lg border border-zinc-700 bg-[#0c0c0f] px-3 py-2 text-xs text-white"
            />
            <button
              type="submit"
              className="w-full rounded-lg bg-zinc-800 hover:bg-zinc-700 py-2 text-xs font-medium text-white"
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
                <span className="font-mono text-sky-400">{p.key}</span>
                <span className="text-zinc-200">{p.value}</span>
              </li>
            ))}
          </ul>
        </section>
      </div>
    </div>
  );
}
