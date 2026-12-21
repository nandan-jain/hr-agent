import { APP_NAME, APP_TAGLINE } from "@/lib/brand";

/** The app mark (same artwork as the favicon, src/app/icon.svg). */
export function Logo({ size = 28 }: { size?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 32 32" aria-hidden="true">
      <defs>
        <linearGradient id="logo-g" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0" stopColor="#6366f1" />
          <stop offset="1" stopColor="#8b5cf6" />
        </linearGradient>
      </defs>
      <rect width="32" height="32" rx="8" fill="url(#logo-g)" />
      <path
        d="M7 10l3.2 12L16 12l5.8 10L25 10"
        fill="none"
        stroke="#fff"
        strokeWidth="2.6"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
      <path d="M25 4.5l.8 1.7 1.7.8-1.7.8-.8 1.7-.8-1.7-1.7-.8 1.7-.8z" fill="#fff" />
    </svg>
  );
}

export function Footer() {
  return (
    <footer className="border-t border-neutral-200 px-6 py-4 text-xs text-neutral-500 dark:border-neutral-800">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <span>
          © {APP_NAME}. All rights reserved.
        </span>
        <span>{APP_TAGLINE}</span>
      </div>
    </footer>
  );
}
