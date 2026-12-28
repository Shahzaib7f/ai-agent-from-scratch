# AI Agent From Scratch

A full-stack, multi-step AI agent built from scratch in Python and React—**with no agent orchestration frameworks**—featuring a streaming agent loop, sandboxed file tools, Firecrawl web search and page reading, context-window management, human-in-the-loop approvals, unit tests, and automated single-turn and multi-turn LLM-as-judge evaluations.

## Key Features

- **Autonomous Multi-Step Agent Loop (`server/agent/run.py`):** Iteratively streams Gemini Interactions API outputs, dispatches validated tool calls, appends `function_result` steps by `call_id`, and loops until done (`MAX_ROUNDS = 20` cap + exponential retry backoff).
- **Real-Time NDJSON Streaming & Approval Flow (`server/main.py`, `src/App.jsx`):** Runs the agent in a background thread streaming `token`, `tool_start`, `tool_end`, `approval`, and `error` events via `queue.Queue` to a React 19 UI.
- **Human-in-the-Loop Approvals (`server/agent/execute_tool.py`, `src/App.jsx`):**
  - Destructive tools (`write_file`, `delete_file`) require explicit **Allow / Deny** approval in the UI before executing, displaying the exact validated arguments in full.
  - **Fail-closed by default:** missing approval callback, timeout (5 min), or error all deny execution.
  - Single-use approval IDs (`POST /api/approvals/{id}`) prevent replay/double-click actions.
- **Context Window Engineering (`server/agent/context.py`):**
  - Truncates oversized file/web outputs (`MAX_CHARS = 20_000`).
  - Clears old tool results beyond the token budget while keeping the newest 3 results and preserving `call_id` steps so the agent can re-fetch if needed.
  - Summarises old conversation history with a dedicated `SUMMARY_PROMPT` while keeping the newest 6 messages intact.
- **Sandboxed File & Web Tools (`server/agent/tools/`):**
  - `list_files`, `read_file`, `write_file`, `delete_file` — Strictly sandboxed to `workspace/` via `safe_path()` (blocks path traversal and symlinks escaping the workspace).
  - `web_search` & `read_page` — Two-step web research via Firecrawl v2 API (5 concise search snippets first, then Markdown scrape only for chosen pages), paired with indirect prompt injection defenses.
  - `get_date_time` — Timezone-aware local date, weekday, and time.
- **Automated Tests & LLM-as-Judge Evaluations (`tests/`, `evals/`):**
  - Unit tests (`pytest`) covering workspace sandboxing, mocked Firecrawl web tools, context clearing/summarisation, and human approval invariants.
  - Single-turn tool selection evals (`file_tools`, `shell_tools`, `extra_tools`, `web_tools`) and whole-task multi-turn evals with deterministic scorers + structured LLM-as-judge (`Verdict` Pydantic schema) + Laminar (`lmnr`) tracing.

## Architecture

```text
React 19 UI (src/App.jsx)
   │  POST /api/chat { message, history }  ◄── NDJSON stream (tokens, tools, approval cards)
   │  POST /api/approvals/{id} { approved }
   ▼
FastAPI Server (server/main.py)
   │  Background worker thread + queue.Queue + approval wait queue
   ▼
Agent Loop (server/agent/run.py)
   ├─► Context Budget (server/agent/context.py: clear_old_results, shorten_history)
   ├─► Gemini Interactions API (stream=True)
   ├─► Approval-Gated Dispatcher (server/agent/execute_tool.py)
   └─► Tools: files (sandboxed workspace/) | web (Firecrawl) | date_time
```

## Tech Stack

| Layer | Technologies |
| --- | --- |
| **Backend & Agent** | Python 3.14+, FastAPI, Pydantic, `google-genai`, `httpx`, `python-dotenv`, `uv` |
| **Frontend** | React 19, Vite 8, native `ReadableStream` NDJSON client |
| **Web Search** | Firecrawl v2 API (`/search`, `/scrape` Markdown) |
| **Testing & Evals** | `pytest`, Laminar (`lmnr`), deterministic scorers (accuracy, F1, tool order), structured LLM-as-judge |

## Getting Started

### Prerequisites
- [Python 3.14+](https://www.python.org/) and [uv](https://docs.astral.sh/uv/)
- [Node.js 22.12+](https://nodejs.org/)
- A [Google Gemini API key](https://aistudio.google.com/apikey) and a [Firecrawl API key](https://www.firecrawl.dev/)

### Setup & Run

```bash
git clone https://github.com/Shahzaib7f/ai-agent-from-scratch.git
cd ai-agent-from-scratch
cp .env.example .env   # add GEMINI_API_KEY and FIRECRAWL_API_KEY
uv sync
npm install
npm run dev
```

Open [http://localhost:5173](http://localhost:5173) in your browser.

## Tests & Evaluations

```bash
# Run unit tests (files, web, context, human approval)
uv run pytest

# Run all evaluations (single-turn + multi-turn LLM-as-judge)
npm run eval

# Run targeted eval suites
npm run eval:web
npm run eval:multiturn
```
