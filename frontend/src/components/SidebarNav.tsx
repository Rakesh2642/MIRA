"use client";

import {
  Activity,
  Bell,
  BookOpen,
  Bot,
  Brain,
  FileText,
  FolderKanban,
  GraduationCap,
  LayoutDashboard,
  Mic,
  Settings,
  Sparkles,
  X,
} from "lucide-react";

export interface NavItem {
  id: string;
  label: string;
  icon: React.ComponentType<{ className?: string }>;
}

export const NAV_ITEMS: NavItem[] = [
  { id: "dashboard", label: "Overview", icon: LayoutDashboard },
  { id: "voice", label: "Voice Studio", icon: Mic },
  { id: "memory", label: "Memory", icon: Brain },
  { id: "activities", label: "Activities", icon: Activity },
  { id: "interviews", label: "Interviews", icon: GraduationCap },
  { id: "learning", label: "Learning", icon: BookOpen },
  { id: "projects", label: "Projects", icon: FolderKanban },
  { id: "meetings", label: "Meetings & Docs", icon: FileText },
  { id: "automation", label: "Automation", icon: Bot },
  { id: "reminders", label: "Reminders", icon: Bell },
  { id: "insights", label: "Insights", icon: Sparkles },
  { id: "settings", label: "Settings", icon: Settings },
];

interface SidebarNavProps {
  activeSection: string;
  onSelect: (id: string) => void;
  mobileOpen?: boolean;
  onCloseMobile?: () => void;
}

export function SidebarNav({
  activeSection,
  onSelect,
  mobileOpen = false,
  onCloseMobile,
}: SidebarNavProps) {
  const navContent = (
    <div className="flex h-full flex-col justify-between">
      <div>
        <div className="flex items-center justify-between px-4 py-5">
          <div className="flex items-center gap-2.5">
            <span className="h-2.5 w-2.5 rounded-full bg-sky-400 shadow-[0_0_12px_rgba(56,189,248,0.85)]" />
            <span className="text-lg font-bold tracking-tight text-white">
              MIRA
            </span>
          </div>
          {onCloseMobile && (
            <button
              type="button"
              onClick={onCloseMobile}
              aria-label="Close navigation"
              className="md:hidden rounded-lg p-1 text-zinc-400 hover:bg-white/10 hover:text-zinc-100"
            >
              <X className="h-4 w-4" />
            </button>
          )}
        </div>

        <nav className="space-y-1 px-2.5" aria-label="Primary navigation">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            const active = activeSection === item.id;
            return (
              <button
                key={item.id}
                type="button"
                onClick={() => {
                  onSelect(item.id);
                  onCloseMobile?.();
                }}
                className={`w-full flex items-center gap-3 px-3 py-2 rounded-lg text-[13px] font-medium transition-all focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-sky-400 ${
                  active
                    ? "bg-sky-400/15 text-sky-300 border border-sky-400/25 shadow-[inset_0_1px_0_0_rgba(56,189,248,0.18)]"
                    : "border border-transparent text-zinc-400 hover:text-zinc-100 hover:bg-white/[0.05]"
                }`}
              >
                <Icon
                  className={`h-4 w-4 shrink-0 ${
                    active ? "text-sky-300" : "text-zinc-500"
                  }`}
                />
                <span>{item.label}</span>
              </button>
            );
          })}
        </nav>
      </div>

      <div className="p-3.5 border-t border-white/[0.07] text-[11px] text-zinc-500">
        Memory Intelligence &amp; Response Assistant
      </div>
    </div>
  );

  return (
    <>
      <aside className="hidden md:flex w-56 shrink-0 flex-col glass-sidebar">
        {navContent}
      </aside>

      {mobileOpen && (
        <div className="fixed inset-0 z-50 flex md:hidden">
          <div
            className="fixed inset-0 bg-black/70 backdrop-blur-sm"
            onClick={onCloseMobile}
            aria-hidden="true"
          />
          <aside className="relative z-10 w-64 max-w-[80vw] glass-sidebar">
            {navContent}
          </aside>
        </div>
      )}
    </>
  );
}
