# 📜 Engineering Rules, Coding Standards & Best Practices

**Project:** Enterprise Agentic RAG System with Evaluation & Guardrails  
**Version:** 1.0 (Implementation Rules)  
**Author:** Nikhil Koltharkar  
**Status:** Approved for Implementation  

---

## 📑 Table of Contents
1. [Core Development Principles](#1-core-development-principles)
2. [Code Organization & Architecture Rules](#2-code-organization--architecture-rules)
3. [Python Coding Standards & Typing Rules](#3-python-coding-standards--typing-rules)
4. [LangGraph State & Node Execution Rules](#4-langgraph-state--node-execution-rules)
5. [Model Context Protocol (MCP) & Sandbox Rules](#5-model-context-protocol-mcp--sandbox-rules)
6. [Security & Guardrail Enforcement Rules](#6-security--guardrail-enforcement-rules)
7. [Testing, CI/CD & Evaluation Gate Rules](#7-testing-cicd--evaluation-gate-rules)
8. [Git, Commit & Pull Request Discipline](#8-git-commit--pull-request-discipline)

---

## 1. Core Development Principles

1. **Zero Silent Failures:** Every tool call, vector search, and LLM invocation must have explicit error handling and structured logging. Never use bare `except:` or suppress exceptions silently.
2. **Determinism over Magic:** Agent flows must execute as explicit nodes in LangGraph with strictly typed states, rather than unconstrained recursive loops.
3. **Defense-in-Depth:** Never pass raw user inputs directly to an LLM, and never deliver LLM outputs directly to the user without NLI entailment and schema validation.
4. **Offline Resilience:** All MCP connectors must support a **Sandbox Mode** backed by mock JSON fixtures to guarantee 100% reliable CI test runs and live recruiter demos.
5. **Budget & Latency Consciousness:** Keep local dependencies lightweight (< 2.0 GB RAM) and maintain p95 latency under 2.5 seconds.

---

## 2. Code Organization & Architecture Rules

```
agentic-rag-system/
├── src/
│   ├── agents/          # LangGraph state machine, nodes, and router logic ONLY
│   ├── mcp/             # MCP client wrappers and live/mock connectors ONLY
│   ├── retrieval/       # FastEmbed, ChromaDB vector store, and FlashRank reranker ONLY
│   ├── guardrails/      # LLM Guard, Presidio, NLI DeBERTa, and HITL handlers ONLY
│   ├── observability/   # LangSmith & OpenTelemetry tracers ONLY
│   ├── config.py        # Pydantic BaseSettings environment config ONLY
│   └── main.py          # FastAPI application routes & SSE endpoints ONLY
├── data/
│   ├── eval_dataset.json # 50-pair golden evaluation dataset
│   └── mock_fixtures/   # Deterministic JSON fixtures for Gmail, Notion, Jira
└── tests/               # Pytest unit tests, integration tests, and eval harnesses
```

* **Rule 2.1 (Single Responsibility):** A module inside `src/retrieval/` must never import agent routing logic from `src/agents/`. State graphs consume retrieval components, not vice-versa.
* **Rule 2.2 (No Circular Imports):** All shared models, schemas, and TypedDicts must live in `src/agents/state.py` or dedicated `schemas.py` files.
* **Rule 2.3 (Configuration Isolation):** Hardcoded credentials, URLs, model names, or ports in code are strictly forbidden. All environment values must be declared in `src/config.py` using `pydantic-settings` (`from pydantic_settings import BaseSettings`).

---

## 3. Python Coding Standards & Typing Rules

* **Python Version:** Minimum `Python 3.11+`.
* **Strict Type Hinting:**
  * Every function, method, and graph node must have complete type annotations for all arguments and return values.
  * Use `typing.Annotated`, `typing.TypedDict`, `typing.Optional`, `typing.List`, `typing.Dict`, and `pydantic.BaseModel`.
* **Docstrings & Comments:**
  * Every public module, class, and function must include Google-style docstrings describing inputs, outputs, and edge cases.
* **Formatting & Linting:**
  * Code linting and formatting must comply with **`ruff`** (line length 100): `ruff check .` and `ruff format --check .` (replacing legacy `black`).

---

## 4. LangGraph State & Node Execution Rules

* **Rule 4.1 (Immutable State Updates):** Graph nodes must return a dictionary of state modifications and never mutate the incoming state object in-place.
* **Rule 4.2 (Message Reducers):** Use `Annotated[list[AnyMessage], add_messages]` (from `langgraph.graph.message`) for message streams to prevent accidental history overwrites.
* **Rule 4.3 (Native HITL Usage):**
  * Human approval must be implemented via the modern LangGraph `interrupt()` primitive inside the node (`from langgraph.types import interrupt, Command`), paired with `Command(resume=...)` on the controller side.
* **Rule 4.4 (Checkpointer Selection):**
  * Local development and CI must default to `InMemorySaver` or `AsyncSqliteSaver` (`langgraph-checkpoint-sqlite` with `aiosqlite`).
  * Production deployments must utilize `AsyncPostgresSaver` (`langgraph-checkpoint-postgres`).

---

## 5. Model Context Protocol (MCP) & Sandbox Rules

* **Rule 5.1 (Protocol Adherence):** All tool calls must adhere strictly to the JSON-RPC 2.0 MCP standard (`tools/list`, `tools/call`).
* **Rule 5.2 (Sandbox Fallback Guarantee):**
  * When `MCP_SANDBOX_MODE=true`, connectors must read from `data/mock_fixtures/*.json` and return realistic payloads with zero network calls.
* **Rule 5.3 (Timeout Enforcement):** All live MCP tool calls must enforce an explicit timeout limit (default: $5.0\text{s}$) to avoid stalling the agent graph.

---

## 6. Security & Guardrail Enforcement Rules

```
+-----------------------------------------------------------------------------------+
|                        MANDATORY SECURITY ENFORCEMENT                             |
+-----------------------------------------------------------------------------------+

 1. INPUT LAYER:
    - LLM Guard: Must run prompt injection and jailbreak scanners on raw queries.
    - Presidio: Must mask email addresses, telephone numbers, and SSNs.

 2. EXECUTION LAYER:
    - Destructive Tools (Email Send, Jira Issue Update) MUST trigger HITL interrupt.
    - Execution cannot proceed without an explicit 'APPROVED' resume payload.

 3. OUTPUT LAYER:
    - Pydantic Validation: Must strictly enforce output structure via Instructor.
    - NLI Verification: Every sentence with a citation must achieve an entailment
      score >= 0.95 from DeBERTa-v3 cross-encoder. Otherwise, re-prompt or drop claim.
```

---

## 7. Testing, CI/CD & Evaluation Gate Rules

* **Rule 7.1 (Unit Test Coverage):**
  * All guardrails, retrieval fusion logic, and state nodes must have comprehensive unit tests in `tests/`.
* **Rule 7.2 (Evaluation Quality Gate):**
  * Pull requests must run `.github/workflows/eval.yml` against `data/eval_dataset.json`.
  * **Merge Block Conditions:**
    * Ragas **Faithfulness** $< 0.90$
    * Promptfoo **Answer Correctness** $< 0.85$
    * LLM Guard **Injection Block Rate** $< 90\%$
* **Rule 7.3 (Badge Automation):**
  * Successful CI runs must automatically update the metrics badges in `README.md`.

---

## 8. Git, Commit & Pull Request Discipline

* **Branch Naming Convention:**
  * `feat/<feature-name>` (e.g., `feat/crag-relevance-grader`)
  * `fix/<bug-name>` (e.g., `fix/presidio-regex-edgecase`)
  * `eval/<eval-update>` (e.g., `eval/add-multihop-dataset`)
* **Conventional Commits:**
  * All commit messages must follow the Conventional Commits format:
    * `feat(agent): add adaptive query router node`
    * `fix(guardrails): update deberta nli threshold to 0.95`
    * `test(eval): add 10 adversarial prompt injection test cases`
    * `docs(arch): update C4 container diagram`
* **Pull Request Checklist:**
  - [ ] All unit tests pass (`pytest tests/`)
  - [ ] Linting and formatting pass (`ruff check .` and `ruff format --check .`)
  - [ ] Golden dataset evaluation completes with metrics meeting KPI thresholds
  - [ ] No hardcoded keys or unmasked secrets in codebase
