import type { Metadata } from "next";
import { Geist, Geist_Mono, Newsreader } from "next/font/google";

import { AppSidebar } from "@/components/app-sidebar";
import "./globals.css";

const newsreader = Newsreader({
  subsets: ["latin"],
  weight: ["400", "500", "600"],
  style: ["normal", "italic"],
  variable: "--font-newsreader",
});

const geistSans = Geist({
  subsets: ["latin"],
  weight: ["400", "500", "600"],
  variable: "--font-geist-sans",
});

const geistMono = Geist_Mono({
  subsets: ["latin"],
  weight: ["400", "500"],
  variable: "--font-geist-mono",
});

export const metadata: Metadata = {
  title: "Meridian RAG — Verified Enterprise Workspace Search",
  description:
    "Agentic RAG workspace across Jira, Gmail, and Notion with MCP v2, defense-in-depth guardrails, NLI citation verification, and Human-in-the-Loop approvals.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html
      lang="en"
      className={`${newsreader.variable} ${geistSans.variable} ${geistMono.variable}`}
    >
      <body className="min-h-screen bg-[#FAF9F6] text-[#1C1917] antialiased">
        <div className="flex min-h-screen w-full">
          <AppSidebar />
          <main className="flex min-w-0 flex-1 flex-col bg-[#FAF9F6]">
            {children}
          </main>
        </div>
      </body>
    </html>
  );
}
