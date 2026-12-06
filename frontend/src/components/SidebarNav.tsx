"use client";

import {
  Brain,
  Clock,
  GraduationCap,
  LayoutDashboard,
  Mic,
  Settings,
  X,
} from "lucide-react";
import { MiraLogoMark } from "@/components/MiraMascot";

export interface NavItem {
  id: string;
  label: string;
  icon: React.ComponentType<{ className?: string }>;
}

export const NAV_ITEMS: NavItem[] = [
  { id: "dashboard", label: "Overview", icon: LayoutDashboard },
  { id: "voice", label: "Voice", icon: Mic },
  { id: "memory", label: "Memory", icon: Brain },
  { id: "timeline", label: "Timeline", icon: Clock },
  { id: "interviews", label: "Career", icon: GraduationCap },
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
        <div className="flex items-center justify-between px-5 py-6">
          <div className="flex items-center gap-3">
            <MiraLogoMark size={32} />
            <span className="text-lg font-bold tracking-tight text-[#F7F4FF]">
              MIRA
            </span>
          </div>
          {onCloseMobile && (
            <button
              type="button"
              onClick={onCloseMobile}
              aria-label="Close navigation"
              className="md:hidden rounded-xl p-1.5 text-[#B9B0D0] hover:bg-white/10 hover:text-[#F7F4FF]"
            >
              <X className="h-4 w-4" />
            </button>
          )}
        </div>

        <nav className="space-y-1.5 px-3.5" aria-label="Primary navigation">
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
                className={`w-full flex items-center gap-3 px-3.5 py-2.5 rounded-2xl text-sm font-medium transition-all focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#8B5CF6] ${
                  active
                    ? "bg-white/[0.1] text-[#F7F4FF] border border-[#C4B5FD]/35 shadow-[inset_0_1px_0_0_rgba(255,255,255,0.18),0_8px_20px_-8px_rgba(139,92,246,0.45)] backdrop-blur-md"
                    : "border border-transparent text-[#B9B0D0] hover:text-[#F7F4FF] hover:bg-white/[0.05]"
                }`}
              >
                <Icon
                  className={`h-4 w-4 shrink-0 ${
                    active ? "text-[#C4B5FD]" : "text-[#82799F]"
                  }`}
                />
                <span>{item.label}</span>
              </button>
            );
          })}
        </nav>
      </div>

      <div className="m-3.5 rounded-2xl glass-well p-3 text-[11px] text-[#B9B0D0] space-y-1">
        <div className="font-medium text-[#C4B5FD]">Hands-Free Voice Companion</div>
        <div className="text-[#82799F]">Say &ldquo;Hey MIRA&rdquo; anytime while running.</div>
      </div>
    </div>
  );

  return (
    <>
      <aside className="hidden md:flex w-60 shrink-0 flex-col glass-sidebar">
        {navContent}
      </aside>

      {mobileOpen && (
        <div className="fixed inset-0 z-50 flex md:hidden">
          <div
            className="fixed inset-0 bg-black/75 backdrop-blur-sm"
            onClick={onCloseMobile}
            aria-hidden="true"
          />
          <aside className="relative z-10 w-68 max-w-[82vw] glass-sidebar">
            {navContent}
          </aside>
        </div>
      )}
    </>
  );
}
