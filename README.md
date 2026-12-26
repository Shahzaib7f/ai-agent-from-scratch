# AI Agent From Scratch

A full-stack, multi-step AI agent built from scratch in Python and React—**with no agent orchestration frameworks**—featuring a custom ReAct-style agent loop, real-time NDJSON streaming, Pydantic-validated tool calling, conversation memory, and automated single-turn and multi-turn LLM-as-judge evaluations.

## Key Features

- **Autonomous Multi-Step Agent Loop (`server/agent/run.py`):** Iteratively streams model outputs, executes requested tool calls, appends `function_result` steps matched by `call_id`, and loops until the task is complete (with a `MAX_ROUNDS = 20` safety cap and exponential retry handling).
- **Real-Time Streaming Architecture:** Decoupled callback system (`AgentCallbacks`) streams Gemini tokens and live tool execution updates (`tool_start`, `tool_end`, `token`, `error`) from a worker thread through a `queue.Queue` as NDJSON (`application/x-ndjson`) to a React 19 UI.
- **Conversation Memory:** Preserves multi-turn chat context across requests by converting prior user/assistant turns into model steps (`history_to_steps`) while gracefully dropping failed turns.
- **Schema-Validated Tool System (`server/agent/tools/`):**
  - `get_weather` — Live weather via Open-Meteo geocoding + forecast APIs with location disambiguation
  - `search_web` — Grounded web search via Gemini Google Search tool
  - `calculate` — Safe AST-based arithmetic evaluator (no `eval()`)
  - `get_date_time` — Timezone-aware local date, weekday, and time
  - `roll_dice` — Random dice roller for multi-step dependent tool tests
  - All tool arguments are validated with Pydantic schemas and wrapped in error recovery so tool failures return structured feedback to the model instead of crashing the loop.
- **Automated Evaluation Suite & Observability (`evals/`):**
  - **Single-turn tool selection evals** across golden, negative, and secondary (F1) test cases (`file_tools`, `shell_tools`, `extra_tools`).
  - **Multi-turn whole-task evals** running the real agent loop against injectable mocked tools, graded by deterministic scorers (`tool_order_correct`, `tools_avoided`) plus a structured **LLM-as-judge** (`Verdict` Pydantic schema with high-level reasoning).
  - Integrated with **Laminar (`lmnr`)** for LLM/tool span tracing and evaluation dashboards (with local fallback when no Laminar key is configured).

## Architecture

```text
React 19 UI (src/App.jsx)
   │  POST /api/chat { message, history }
   ▼
FastAPI Streaming Server (server/main.py)
   │  Background thread + queue.Queue -> NDJSON stream
   ▼
Agent Loop (server/agent/run.py)
   ├─► Gemini Interactions API (stream=True)
   ├─► execute_tool() + Pydantic validation (server/agent/execute_tool.py)
   └─► Tools: weather | search_web | calculate | date_time | roll_dice
```

## Tech Stack

| Layer | Technologies |
| --- | --- |
| **Backend & Agent** | Python 3.14+, FastAPI, Pydantic, `google-genai` (Interactions API), `python-dotenv`, `uv` |
| **Frontend** | React 19, Vite 8, native `fetch` stream reader (`ReadableStream` + NDJSON) |
| **Evaluations & Tracing** | Laminar (`lmnr`), custom deterministic scorers (accuracy, F1, tool order), structured LLM-as-judge |

## Project Structure

```text
.
├── server/
│   ├── main.py                  # FastAPI /api/chat NDJSON streaming endpoint
│   └── agent/
│       ├── run.py               # Multi-round streaming agent loop & history builder
│       ├── callbacks.py         # Decoupled lifecycle callbacks (token, tool start/end, complete)
│       ├── execute_tool.py      # Pydantic validation & crash-safe tool dispatcher
│       ├── prompt.py            # System prompt
│       └── tools/               # Modular tool definitions (weather, search, calculate, date/time, dice)
├── src/
│   ├── App.jsx                  # Streaming chat UI with live tool status & conversation history
│   └── index.css                # Clean responsive chat layout
└── evals/
    ├── executors.py             # Single-turn & multi-turn mock-tool executors
    ├── evaluators.py            # Deterministic scorers + structured LLM-as-judge
    ├── run_evals.py             # Concurrent runner (Laminar + local fallback)
    ├── *_eval.py                # Eval entry points
    └── data/*.json              # Evaluation datasets
```

## Getting Started

### Prerequisites
- [Python 3.14+](https://www.python.org/) and [uv](https://docs.astral.sh/uv/)
- [Node.js 22.12+](https://nodejs.org/)
- A [Google Gemini API key](https://aistudio.google.com/apikey)

### Setup & Run

1. **Clone the repository**
   ```bash
   git clone https://github.com/Shahzaib7f/ai-agent-from-scratch.git
   cd ai-agent-from-scratch
   ```

2. **Configure environment variables**
   ```bash
   cp .env.example .env
   ```
   Add your `GEMINI_API_KEY` (and optionally `LMNR_PROJECT_API_KEY` for Laminar tracing) to `.env`.

3. **Install dependencies**
   ```bash
   uv sync
   npm install
   ```

4. **Start the backend and frontend together**
   ```bash
   npm run dev
   ```
   Open [http://localhost:5173](http://localhost:5173) in your browser.

## Running Evaluations

Run the full evaluation suite (single-turn + multi-turn):
```bash
npm run eval
```

Run only the multi-turn whole-task evaluations with LLM-as-judge:
```bash
npm run eval:multiturn
```
