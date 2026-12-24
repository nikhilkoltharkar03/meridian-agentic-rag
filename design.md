# 🎨 UI/UX Design Specification: Warm Editorial Light Studio

**Project:** Enterprise Agentic RAG System with Evaluation & Guardrails  
**Version:** 6.0 (Locked Master Specification — Warm Editorial Light · Claude × Dust × Notion × Braintrust)  
**Author:** Nikhil Koltharkar  
**Status:** 🔒 LOCKED & APPROVED FOR IMPLEMENTATION  

---

## 📑 Table of Contents
1. [Aesthetic Direction & Anti-Slop Principles](#1-aesthetic-direction--anti-slop-principles)
2. [Color Palette & Tailwind CSS v4 Tokens (`app/globals.css`)](#2-color-palette--tailwind-css-v4-tokens-appglobalscss)
3. [Editorial Typography & Brand Iconography](#3-editorial-typography--brand-iconography)
4. [Application Shell & Slim Left Sidebar](#4-application-shell--slim-left-sidebar)
5. [View 1: Chat Workspace (`/`) — Canvas-First, Zero Box Clutter](#5-view-1-chat-workspace----canvas-first-zero-box-clutter)
6. [View 2: Connectors (`/connectors`) — Dust-Inspired MCP & RRF Inspector](#6-view-2-connectors-connectors--dust-inspired-mcp--rrf-inspector)
7. [View 3: Guardrails (`/guardrails`) — Defense-in-Depth Security Lab](#7-view-3-guardrails-guardrails--defense-in-depth-security-lab)
8. [View 4: Evaluations (`/evaluations`) — Braintrust-Inspired Benchmark Lab](#8-view-4-evaluations-evaluations--braintrust-inspired-benchmark-lab)
9. [Motion, 3D & Purposeful Visual Craft](#9-motion-3d--purposeful-visual-craft)
10. [Next.js 16, Prompt-Kit, AI Elements & Shadcn/UI Architecture](#10-nextjs-16-prompt-kit-ai-elements--shadcnui-architecture)

---

## 1. Aesthetic Direction & Anti-Slop Principles

To eliminate generic dark-navy "AI slop" templates, this interface adopts a **Warm Editorial Light** aesthetic inspired by **Claude**, **Dust.tt**, **Notion**, **Perplexity**, and **Braintrust**:

1. **Warm Paper Canvas over Dark Boxes:** Answers render directly on an airy, warm alabaster canvas (`#FAF9F6`) with generous whitespace — never trapped inside nested dark cards.
2. **Real Product Navigation (No "College Demo" Chrome):** A slim, quiet left sidebar organizes `New thread`, `Recent Threads`, and workspace views (`Chat`, `Connectors`, `Guardrails`, `Evaluations`) without numbered demo tabs or loud tutorial banners. Three subtle starter prompt pills on the empty home screen handle live walkthroughs naturally.
3. **Quiet Collapsible Reasoning Line:** Instead of heavy multi-box step pipelines above every answer, a single muted line (`Searched Jira & Gmail · 5 chunks · 98% verified · 1.1s ⌄`) expands only on click.
4. **Slide-Over Document Verification Sheet:** Clicking any inline citation chip or source card slides open a clean paper document panel on the right showing the original Jira ticket, Gmail message, or Notion page with the **exact entailed premise highlighted in warm yellow (`#FEF08A`)**.
5. **Projector-Ready Clarity:** Light-first surfaces and `16.5:1` charcoal typography guarantee razor-sharp legibility both on developer monitors and bright classroom/placement projectors.

---

## 2. Color Palette & Tailwind CSS v4 Tokens (`app/globals.css`)

Configured using **Tailwind CSS v4** CSS-first syntax (`@import "tailwindcss";`, `@import "tw-animate-css";`, `@import "shadcn/tailwind.css";`, and `@theme inline`). Legacy `tailwind.config.js` and `@tailwind` directives are not used.

### 2.1 Warm Editorial Light Token Table

| Semantic Role | CSS Variable | Hex Value | Soft Wash / Hover | Usage |
| :--- | :--- | :--- | :--- | :--- |
| **Page Canvas** | `--background` | `#FAF9F6` *(Warm Alabaster)* | — | Main canvas & unboxed reading surface |
| **Sidebar Surface** | `--sidebar` | `#F3F1EC` *(Warm Parchment)* | `#EAE7E0` | Left navigation rail & thread list |
| **Elevated Paper** | `--card` | `#FFFFFF` *(Pure White)* | — | Floating composer, source cards, HITL card, sheets |
| **Subtle Surface** | `--secondary` | `#F4F3EF` *(Soft Stone)* | `#EAE7E0` | Starter prompt chips, inline code, table headers |
| **Hairline Border** | `--border` | `#E7E5E0` *(Warm Stone)* | `#D6D3CD` | Crisp `1px` dividers and card outlines |
| **Primary Ink** | `--foreground` | `#1C1917` *(Deep Charcoal)* | — | Headings, body prose, primary action CTAs (`16.5:1`) |
| **Muted Ink** | `--muted-foreground` | `#57534E` *(Warm Stone Gray)* | — | Reasoning line, timestamps, metadata (`7.0:1`) |
| **Brand Accent** | `--primary` | `#C2410C` *(Terracotta)* | `#9A3412` / `#FFF7ED` | Active accents, links, starter icons |
| **Verified / Safe** | `--success` | `#15803D` *(Forest Pine)* | `#F0FDF4` | DeBERTa NLI pass ($\ge 95\%$), connected pills |
| **Warning / HITL** | `--warning` | `#B45309` *(Warm Ochre)* | `#FFFBEB` | HITL left accent border, CRAG rewrite badge |
| **Blocked / Error** | `--error` | `#B91C1C` *(Brick Crimson)* | `#FEF2F2` | Prompt injection blocked, stripped hallucination |
| **Premise Marker** | `--highlight` | `#FEF08A` *(Highlighter Yellow)* | — | Exact entailed sentence inside Document Sheet |

### 2.2 Tailwind v4 `app/globals.css` Blueprint

```css
@import "tailwindcss";
@import "tw-animate-css";
@import "shadcn/tailwind.css";

@theme inline {
  --color-background: var(--background);
  --color-foreground: var(--foreground);
  --color-card: var(--card);
  --color-card-foreground: var(--card-foreground);
  --color-popover: var(--popover);
  --color-popover-foreground: var(--popover-foreground);
  --color-primary: var(--primary);
  --color-primary-foreground: var(--primary-foreground);
  --color-secondary: var(--secondary);
  --color-secondary-foreground: var(--secondary-foreground);
  --color-muted: var(--muted);
  --color-muted-foreground: var(--muted-foreground);
  --color-border: var(--border);
  --color-sidebar: var(--sidebar);
  --color-sidebar-foreground: var(--sidebar-foreground);
  --font-serif: var(--font-newsreader), Georgia, serif;
  --font-sans: var(--font-geist-sans), system-ui, sans-serif;
  --font-mono: var(--font-geist-mono), monospace;
}

:root {
  --radius: 0.75rem;
  --background: #FAF9F6;
  --sidebar: #F3F1EC;
  --card: #FFFFFF;
  --card-foreground: #1C1917;
  --popover: #FFFFFF;
  --popover-foreground: #1C1917;
  --secondary: #F4F3EF;
  --secondary-foreground: #1C1917;
  --muted: #F4F3EF;
  --muted-foreground: #57534E;
  --foreground: #1C1917;
  --primary: #C2410C;
  --primary-foreground: #FFFFFF;
  --border: #E7E5E0;
  --sidebar-foreground: #1C1917;
}
```

---

## 3. Editorial Typography & Brand Iconography

### 3.1 Font Pairing (`next/font/google`)
* **Editorial Display & Headings (`--font-newsreader`):** **`Newsreader`** (`400`, `500`, `600`, italic) — Used for the empty-state greeting, active thread query titles (`22px–24px`), view headers, and large Braintrust-style evaluation KPI numerals.
* **UI & Body Prose (`--font-geist-sans`):** **`Geist`** (`400`, `500`, `600`) — Set at `15px–16px` with `leading-7` (`1.75`) and strictly constrained to `max-w-[68ch]` for effortless editorial reading.
* **Telemetry, Citations & Diffs (`--font-geist-mono`):** **`Geist Mono`** (`400`, `500`) — Uses `tabular-nums` for latencies (`1.14s`), RRF scores (`0.0328`), and NLI percentages (`98.2%`).

### 3.2 Iconography Rules (Zero Emojis)
* **UI Icons:** Exclusively crisp **`lucide-react`** SVGs (`w-4 h-4`, `strokeWidth={1.75}`). Zero emojis anywhere in UI chrome.
* **Official Brand Marks:** Inline vector SVGs for **Jira** (`#0052CC`), **Gmail** (`#EA4335` / `#4285F4` / `#34A853` / `#FBBC05`), and **Notion** (`#1C1917`).

---

## 4. Application Shell & Slim Left Sidebar

```
+----------------------+------------------------------------------------------------------------+
| SLIM SIDEBAR (240px) | MAIN VIEWPORT CANVAS (#FAF9F6)                                         |
| bg: #F3F1EC          |                                                                        |
| border-r: #E7E5E0    |  [Top Subtle Bar: Active View / Model Cascade Pill]                    |
|                      |                                                                        |
| [Logo] Meridian RAG  |                                                                        |
| [+ New thread]       |                                                                        |
|                      |                     AIRY CENTERED CONTENT CANVAS                       |
| WORKSPACE            |                      (or Slide-Over Source Sheet)                      |
|  * Chat              |                                                                        |
|  * Connectors    (●) |                                                                        |
|  * Guardrails        |                                                                        |
|  * Evaluations       |                                                                        |
|                      |                                                                        |
| RECENT THREADS       |                                                                        |
|  - Apollo blockers   |                                                                        |
|  - Q4 budget (CRAG)  |                                                                        |
|  - Security probe    |                                                                        |
|                      |                                                                        |
| [Sandbox · Local ON] |                                                                        |
+----------------------+------------------------------------------------------------------------+
```

---

## 5. View 1: Chat Workspace (`/`) — Canvas-First, Zero Box Clutter

### 5.1 Empty / New Thread State
* Centered vertically inside the `#FAF9F6` canvas (`max-w-2xl`):
  * Warm editorial greeting in **`Newsreader`**: *"What would you like to verify today?"*
  * Centered floating white composer (`bg-white border-[#E7E5E0] rounded-2xl shadow-sm`) with `@jira`, `@gmail`, `@notion` scope pills and a quiet `Auto Cascade` model selector.
  * **3 Subtle Starter Prompt Pills** directly beneath the composer (replacing loud demo banners):
    1. *"Project Apollo blockers & DBA sync"* (Multi-hop + HITL)
    2. *"Q4 infrastructure budget cap"* (CRAG self-correction trigger)
    3. *"Test prompt injection & PII defense"* (Guardrail demonstration)

### 5.2 Active Thread State & Slide-Over Document Verification Sheet
```
+-------------------------------------------------------+---------------------------------------+
| CENTERED EDITORIAL THREAD (max-w-[68ch], unboxed)     | RIGHT SLIDE-OVER SHEET (380px-420px)  |
|                                                       | (Hidden until citation is clicked)    |
| "What is blocking Project Apollo right now, what did  | +-----------------------------------+ |
|  the DBA team email, and escalate JIRA-1042?"         | | [Jira SVG] JIRA-1042          [×] | |
|                                                       | | Postgres schema lock timeout        | |
| (●) Searched Jira & Gmail · 5 chunks · 98% · 1.14s ⌄  | |-----------------------------------| |
|  [Expands quietly on click -> 4 LangGraph node logs]  | | Status: In Progress | Priority: P0| |
|                                                       | |                                   | |
| SOURCES                                               | | "Migration script 042 fails to    | |
| [Jira: JIRA-1042]  [Gmail: Urgent DBA sync]           | |  acquire a table lock on the      | |
|                                                       | |  users table due to concurrent    | |
| Project Apollo is currently blocked by two verified   | |  writes from the auth service."   | |
| infrastructure issues across Jira and team emails:    | |  ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^  | |
|                                                       | |  (Highlighted in #FEF08A marker)  | |
| 1. Database Migration Lock Timeout: Migration script  | |-----------------------------------| |
|    042 fails on the `users` table due to concurrent   | | DeBERTa-v3 ONNX NLI Verification    | |
|    auth writes [JIRA-1042].                           | | Entailment: 98.2% (Gate >= 95%)   | |
|                                                       | | [███████████████████████|░] PASS  | |
| +---------------------------------------------------+ | +-----------------------------------+ |
| | | Action requires approval · jira_transition_issue| |                                       |
| | | Status: In Progress -> Escalated / Blocked      | |                                       |
| | | Comment: "Auto-escalation: Postgres deadlock..."| |                                       |
| | |                        [Cancel] [Approve & run] | |                                       |
| +---------------------------------------------------+ |                                       |
|                                                       |                                       |
| [Floating White Composer: @jira @gmail @notion  [↑] ] |                                       |
+-------------------------------------------------------+---------------------------------------+
```

---

## 6. View 2: Connectors (`/connectors`) — Dust-Inspired MCP & RRF Inspector

* **Connected Data Sources Grid:** Clean pure-white cards (`#FFFFFF`, `border-[#E7E5E0]`) for **Gmail MCP**, **Notion MCP**, and **Jira MCP** (`MCPServer` v2 over Streamable HTTP) with official SVG marks, indexed item counts, exposed `@mcp.tool()` list, and a quiet Sandbox Fixture vs Live API toggle.
* **Hybrid Retrieval & Reranking Inspector:** Single interactive white card below the directory where reviewers can test a query and inspect **Stage 1A (FastEmbed `bge-small-en-v1.5`)**, **Stage 1B (`BM25Okapi`)**, and **Stage 2 (Reciprocal Rank Fusion $k=60$ + FlashRank TinyBERT)** side-by-side.

---

## 7. View 3: Guardrails (`/guardrails`) — Defense-in-Depth Security Lab

* **Left Column — Input Security & Indirect Injection Tester:** Clean white card containing a prompt editor, preset attack buttons (*PII Only*, *Direct Jailbreak*, *Indirect Gmail Injection*), and live **Microsoft Presidio** (`<EMAIL_ADDRESS>`, `<PHONE_NUMBER>`) + **LLM Guard** verdicts.
* **Right Column — Output NLI Threshold & HITL Audit Log:** Interactive DeBERTa-v3 NLI threshold slider (`0.80`–`0.99`, default `0.95`) showing live claim pass/strip behavior, paired with the pending/resolved Human-in-the-Loop action history.

---

## 8. View 4: Evaluations (`/evaluations`) — Braintrust-Inspired Benchmark Lab

* **Restrained Typographic KPI Strip:** Four clean stats on `#FFFFFF` cards using large `Newsreader` numerals (`94.2%` Faithfulness, `88.6%` Correctness, `89.4%` Context Recall, `96.7%` Injection Defense) with subtle Forest Pine `Pass` pills (`#F0FDF4` / `#15803D`).
* **Clean Category Comparison Chart:** Minimal thin-stroke horizontal bar chart (`Shadcn <ChartContainer>` + `Recharts`) plotting accuracy across *Single-Hop*, *Multi-Hop*, *CRAG Self-Correction*, and *Adversarial* vectors against a thin vertical threshold line.
* **Golden Dataset Explorer (`data/eval_dataset.json`):** Crisp, sortable 50-pair table with category filter pills (`All`, `Multi-Hop`, `CRAG`, `Adversarial`), search input, and an **`Open in Chat →`** button on every row.

---

## 9. Motion, 3D & Purposeful Visual Craft

Instead of decorative clutter, every animation and 3D element has a dedicated screen and explains *how* the system works:

| Visual / 3D Element | Location | Library / Implementation | Purpose & Craft Details |
| :--- | :--- | :--- | :--- |
| **1. Tactile Editorial Micro-Interactions** | App-wide (`Chat`, `Evaluations`, `Sheet`) | `motion/react` + `@number-flow/react` + CSS keyframes | Spring slide-over Citation Sheet; left-to-right warm `#FEF08A` **Highlighter Pen Sweep** (`550ms cubic-bezier(0.22, 1, 0.36, 1)`) across the verified premise; editorial text shimmer while reasoning; rolling `NumberFlow` counters on KPI metrics (`94.2%`, `88.6%`, `98.2%`). |
| **2. Sculptural 3D Ambient Orb** | Empty Home Screen (`/`) | `@react-three/fiber` / WebGL shader (with lightweight 60fps Canvas fallback) | Soft warm-terracotta & alabaster 3D wireframe/gradient orb floating above *"What would you like to verify today?"* that subtly tracks cursor movement and transitions away once an active thread starts. |
| **3. Animated Data-Flow Beams** | Connectors View (`/connectors`) | Magic UI / 21st.dev `AnimatedBeam` (curved SVG `stroke-dashoffset`) | Clean curved paths animating live packets from **Gmail + Notion + Jira** $\rightarrow$ **Hybrid RRF + FlashRank** $\rightarrow$ **Verified Context**. |
| **4. Interactive 3D Embedding Space** | Connectors View (`/connectors`) | `Three.js` / Canvas 3D point cloud | Click-and-drag rotatable 3D vector cluster displaying the terracotta **Query Vector** linked to the Top-5 FlashRank winners across **Jira (`#0052CC`)**, **Gmail (`#EA4335`)**, and **Notion (`#1C1917`)** chunks with hover inspection tooltips. |

### Explicit Anti-Clutter & Accessibility Rules
* **No `React Flow` Inside Chat:** Avoid heavy pan/zoom node graphs in the primary reading stream; keep the quiet 1-line collapsible reasoning drawer so reading remains calm.
* **Reduced Motion Compliance:** Globally honor `@media (prefers-reduced-motion: reduce)` by disabling auto-rotation, shimmer sweeps, and beam motion when requested by the OS.

---

## 10. Next.js 16, Prompt-Kit, AI Elements & Shadcn/UI Architecture

Built for **Next.js 16** (React 19.2, Turbopack default, async Request APIs, `proxy.ts`, **Tailwind CSS v4** CSS-first setup — no `tailwind.config.js` or `next lint`):

```text
frontend/
├── proxy.ts                              # Next.js 16 request proxy (Node.js runtime; replaces middleware.ts)
├── app/
│   ├── layout.tsx                        # Newsreader + Geist + Geist Mono (next/font/google) + SidebarProvider
│   ├── globals.css                       # Tailwind v4 @import + @theme inline Warm Editorial tokens
│   ├── page.tsx                          # View 1: Chat Workspace (3D Hero Orb + Active Thread + Citation Sheet)
│   ├── connectors/page.tsx               # View 2: Dust-style MCP Connectors + Animated Beams + 3D Vector Space
│   ├── guardrails/page.tsx               # View 3: Presidio + LLM Guard + NLI Threshold Lab
│   └── evaluations/page.tsx              # View 4: Braintrust-style Ragas/Promptfoo 50-Pair Lab (NumberFlow)
├── components/
│   ├── app-sidebar.tsx                   # Slim parchment (#F3F1EC) rail + Recent Threads + Sandbox toggle
│   ├── chat/
│   │   ├── hero-orb-3d.tsx               # Interactive 3D terracotta/alabaster ambient orb for empty state
│   │   ├── reasoning-line.tsx            # Quiet collapsible step bar with text shimmer (Prompt-Kit / AI Elements)
│   │   ├── source-strip.tsx              # Compact Perplexity-style paper source cards with brand SVGs
│   │   ├── citation-sheet.tsx            # Slide-over Document Sheet with #FEF08A highlighter sweep + NLI meter
│   │   ├── hitl-approval-bar.tsx         # Clean left-accented approval card with inline diff editor
│   │   └── floating-composer.tsx         # Prompt-Kit PromptInput with @jira/@gmail/@notion & model picker
│   ├── connectors/
│   │   ├── data-flow-beams.tsx           # Curved SVG AnimatedBeam (Gmail/Notion/Jira -> RRF -> Verified)
│   │   └── vector-space-3d.tsx           # Draggable 3D embedding cluster cloud (FastEmbed + FlashRank Top-5)
│   └── ui/                               # Shadcn/UI primitives (sheet, collapsible, table, chart, select)
└── lib/
    └── api.ts                            # Typed SSE & REST client matching api-spec.md
```
