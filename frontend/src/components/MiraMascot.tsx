"use client";

export type MascotMood = "default" | "listening" | "thinking" | "celebrating";

export function MiraLogoMark({ size = 32 }: { size?: number }) {
  return (
    <div
      style={{ width: size, height: size }}
      className="shrink-0 rounded-xl bg-gradient-to-br from-[#A78BFA] via-[#8B5CF6] to-[#6D28D9] p-1 shadow-[0_6px_18px_-4px_rgba(139,92,246,0.6)] flex items-center justify-center border border-white/20"
      aria-hidden="true"
    >
      <svg viewBox="0 0 40 34" className="w-full h-full" fill="none">
        <path
          d="M11 27C6.8 27 4 24.3 4 20.6C4 17.5 6.1 15 9.1 14.3C9.9 9.7 13.8 6.5 18.5 6.5C21.8 6.5 24.7 8.1 26.4 10.6C27.2 10.3 28 10.1 28.9 10.1C33.1 10.1 36 13.1 36 17.1C36 18.2 35.8 19.2 35.3 20.1C36.4 21.1 37 22.5 37 24.1C37 26 35.4 27 33 27H11Z"
          fill="#F5F3FF"
        />
        <ellipse cx="15.2" cy="18.2" rx="1.9" ry="2.4" fill="#1D1638" />
        <ellipse cx="24.8" cy="18.2" rx="1.9" ry="2.4" fill="#1D1638" />
        <circle cx="14.6" cy="17.3" r="0.65" fill="#FFFFFF" />
        <circle cx="24.2" cy="17.3" r="0.65" fill="#FFFFFF" />
        <ellipse cx="12.1" cy="20.6" rx="1.7" ry="1.0" fill="#E9A8E8" opacity="0.85" />
        <ellipse cx="27.9" cy="20.6" rx="1.7" ry="1.0" fill="#E9A8E8" opacity="0.85" />
        <path
          d="M17.8 21.1C18.4 22.1 21.6 22.1 22.2 21.1"
          stroke="#1D1638"
          strokeWidth="1.6"
          strokeLinecap="round"
        />
      </svg>
    </div>
  );
}

export function MiraMascot({
  mood = "default",
  className = "w-28 h-24",
}: {
  mood?: MascotMood;
  className?: string;
}) {
  return (
    <div className={`relative inline-flex items-center justify-center ${className}`} aria-hidden="true">
      <div className="hero-glow absolute inset-0 rounded-full blur-xl pointer-events-none" />
      <svg
        viewBox="0 0 140 112"
        className="relative w-full h-full drop-shadow-[0_10px_28px_rgba(139,92,246,0.45)] mira-float"
        fill="none"
      >
        <defs>
          <linearGradient id="mira-cloud-grad" x1="70" y1="12" x2="70" y2="96" gradientUnits="userSpaceOnUse">
            <stop offset="0%" stopColor="#F5F3FF" />
            <stop offset="55%" stopColor="#DDD6FE" />
            <stop offset="100%" stopColor="#A78BFA" />
          </linearGradient>
        </defs>
        {/* Subtle decorative sparkles */}
        <path d="M18 32L20 26L22 32L28 34L22 36L20 42L18 36L12 34L18 32Z" fill="#C4B5FD" opacity="0.75" />
        <path d="M118 24L119.5 19L121 24L126 25.5L121 27L119.5 32L118 27L113 25.5L118 24Z" fill="#E9A8E8" opacity="0.85" />
        {mood === "thinking" && (
          <circle cx="116" cy="48" r="3.5" fill="#C4B5FD" opacity="0.75" />
        )}

        {/* 6-lobe cloud body matching Section 6.2 silhouette */}
        <path
          d="M36 90C21 90 12 80 12 67C12 56 19.5 47 30 44.5C32.5 29 45.5 18 61.5 18C73 18 83 23.5 89 32C91.8 30.8 95 30 98.5 30C113 30 124 40.5 124 54.5C124 58.2 123.2 61.5 121.8 64.5C125.6 68 128 72.8 128 78.2C128 85 122 90 113 90H36Z"
          fill="url(#mira-cloud-grad)"
          stroke="rgba(255,255,255,0.55)"
          strokeWidth="1.5"
        />

        {/* Expressive dark oval eyes + highlights */}
        <g transform={mood === "thinking" ? "translate(2, -2)" : undefined}>
          <ellipse cx="52" cy="58" rx="6.2" ry="7.8" fill="#17102E" />
          <ellipse cx="86" cy="58" rx="6.2" ry="7.8" fill="#17102E" />
          <circle cx="49.8" cy="55" r="2.2" fill="#FFFFFF" />
          <circle cx="83.8" cy="55" r="2.2" fill="#FFFFFF" />
          <circle cx="53.6" cy="60.6" r="1.0" fill="#FFFFFF" opacity="0.65" />
          <circle cx="87.6" cy="60.6" r="1.0" fill="#FFFFFF" opacity="0.65" />
        </g>

        {/* Warm pink cheeks */}
        <ellipse cx="40.5" cy="67" rx="5.5" ry="3.2" fill="#E9A8E8" opacity="0.82" />
        <ellipse cx="97.5" cy="67" rx="5.5" ry="3.2" fill="#E9A8E8" opacity="0.82" />

        {/* Mouth by expression */}
        {mood === "celebrating" ? (
          <path d="M62 66C64 74 74 74 76 66Z" fill="#17102E" />
        ) : (
          <path
            d="M62.5 67.5C64.5 72.5 73.5 72.5 75.5 67.5"
            stroke="#17102E"
            strokeWidth="2.8"
            strokeLinecap="round"
          />
        )}

        {mood === "listening" && (
          <path
            d="M129 48C133 52 133 60 129 64"
            stroke="#C4B5FD"
            strokeWidth="2.5"
            strokeLinecap="round"
          />
        )}
      </svg>
    </div>
  );
}

export function HeroCardVisual({ kind }: { kind: "notes" | "ideas" | "career" | "people" }) {
  if (kind === "notes") {
    return (
      <div className="relative h-20 w-full overflow-hidden rounded-t-2xl bg-gradient-to-br from-[#282047] via-[#1D1638] to-[#15102B] flex items-center justify-center">
        <div className="h-14 w-20 rounded-lg bg-gradient-to-br from-[#DDD6FE]/25 to-[#8B5CF6]/20 border border-white/15 flex items-center justify-center shadow-inner">
          <div className="space-y-1.5 w-12">
            <div className="h-1.5 rounded bg-[#C4B5FD]/80 w-10" />
            <div className="h-1.5 rounded bg-[#B9B0D0]/50 w-12" />
            <div className="h-1.5 rounded bg-[#B9B0D0]/40 w-8" />
          </div>
        </div>
      </div>
    );
  }
  if (kind === "ideas") {
    return (
      <div className="relative h-20 w-full overflow-hidden rounded-t-2xl bg-gradient-to-br from-[#34235E] via-[#221744] to-[#15102B] flex items-center justify-center">
        <div className="h-10 w-10 rounded-full bg-[#F2C879]/25 border border-[#F2C879]/50 shadow-[0_0_24px_rgba(242,200,121,0.35)] flex items-center justify-center">
          <div className="h-4 w-4 rounded-full bg-[#F2C879]" />
        </div>
      </div>
    );
  }
  if (kind === "career") {
    return (
      <div className="relative h-20 w-full overflow-hidden rounded-t-2xl bg-gradient-to-br from-[#3C2259] via-[#281845] to-[#15102B] flex items-end justify-center px-3">
        <svg viewBox="0 0 120 56" className="w-full h-14" fill="none" aria-hidden="true">
          <path d="M8 56L44 18L76 56H8Z" fill="rgba(196,181,253,0.28)" />
          <path d="M46 56L78 12L114 56H46Z" fill="rgba(233,168,232,0.34)" />
        </svg>
      </div>
    );
  }
  return (
    <div className="relative h-20 w-full overflow-hidden rounded-t-2xl bg-gradient-to-br from-[#282047] via-[#1B1436] to-[#15102B] flex items-center justify-center gap-2">
      <div className="h-7 w-7 rounded-full bg-[#8B5CF6]/45 border border-[#C4B5FD]/40" />
      <div className="h-9 w-9 rounded-full bg-[#A78BFA]/55 border border-[#C4B5FD]/55 -mx-2 z-10" />
      <div className="h-7 w-7 rounded-full bg-[#8B5CF6]/45 border border-[#C4B5FD]/40" />
    </div>
  );
}
