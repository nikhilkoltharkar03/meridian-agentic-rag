import { FileText } from "lucide-react";

import type { SourceType } from "@/lib/api";

export function MeridianLogo({ className = "h-5 w-5" }: { className?: string }) {
  return (
    <svg viewBox="0 0 28 28" fill="none" className={className} aria-hidden="true">
      <rect x="2" y="2" width="24" height="24" rx="7" fill="#1C1917" />
      <path
        d="M8.5 19.5V9.5L14 15.2L19.5 9.5V19.5"
        stroke="#FAF9F6"
        strokeWidth="2"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
      <circle cx="14" cy="8.2" r="1.6" fill="#C2410C" />
    </svg>
  );
}

export function JiraIcon({ className = "h-4 w-4" }: { className?: string }) {
  return (
    <svg viewBox="0 0 24 24" fill="none" className={className} aria-hidden="true">
      <path
        d="M11.53 2c0 2.4 1.97 4.35 4.35 4.35h1.78v1.7c0 2.4 1.94 4.34 4.34 4.35V2.84a.84.84 0 0 0-.84-.84h-9.63Z"
        fill="#2684FF"
      />
      <path
        d="M6.77 6.8a4.362 4.362 0 0 0 4.34 4.34h1.8v1.72a4.362 4.362 0 0 0 4.34 4.34V7.63a.84.84 0 0 0-.83-.83H6.77Z"
        fill="#0052CC"
      />
      <path
        d="M2 11.6c0 2.4 1.95 4.34 4.35 4.35h1.78v1.72c.01 2.39 1.95 4.33 4.34 4.33v-9.57a.84.84 0 0 0-.84-.84H2Z"
        fill="#2684FF"
      />
    </svg>
  );
}

export function GmailIcon({ className = "h-4 w-4" }: { className?: string }) {
  return (
    <svg viewBox="0 0 24 24" fill="none" className={className} aria-hidden="true">
      <path d="M2 6.5V18a1.5 1.5 0 0 0 1.5 1.5H6V11l6 4.5L18 11v8.5h2.5A1.5 1.5 0 0 0 22 18V6.5l-10 7.5-10-7.5Z" fill="#EA4335" />
      <path d="M2 6.5A1.5 1.5 0 0 1 3.5 5H5l7 5.25L19 5h1.5A1.5 1.5 0 0 1 22 6.5L12 14 2 6.5Z" fill="#C5221F" />
    </svg>
  );
}

export function NotionIcon({ className = "h-4 w-4" }: { className?: string }) {
  return (
    <svg viewBox="0 0 24 24" fill="none" className={className} aria-hidden="true">
      <rect x="3" y="3" width="18" height="18" rx="3" stroke="#1C1917" strokeWidth="1.8" fill="#FFFFFF" />
      <path
        d="M8.5 16.5V7.5L15.2 16.5V7.5"
        stroke="#1C1917"
        strokeWidth="2"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
    </svg>
  );
}

export function SourceBrandIcon({
  sourceType,
  className = "h-4 w-4",
}: {
  sourceType: SourceType;
  className?: string;
}) {
  if (sourceType === "jira") return <JiraIcon className={className} />;
  if (sourceType === "gmail") return <GmailIcon className={className} />;
  if (sourceType === "upload") return <FileText className={`${className} text-[#C2410C]`} strokeWidth={1.75} />;
  return <NotionIcon className={className} />;
}
