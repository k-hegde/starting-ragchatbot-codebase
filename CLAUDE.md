# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Layout

All application code lives under `L1/`. The root directory contains only this subdirectory.

See `L1/CLAUDE.md` for the full developer guide. Key points summarized below.

## Commands (run from `L1/`)

```bash
# Install dependencies (one-time)
uv sync

# Start the server
./run.sh
# or: cd backend && uv run uvicorn app:app --reload --port 8000
```

App at `http://localhost:8000`, API docs at `http://localhost:8000/docs`.

**Windows**: Use Git Bash for shell commands.

**Required**: Create `L1/.env` with `ANTHROPIC_API_KEY=your-key` (copy from `.env.example`).

## Architecture

Tool-use RAG system — Claude decides per-query whether to search the vector store or answer from memory.

```
POST /api/query → RAGSystem.query()
  → AIGenerator.generate_response()       # first Claude API call
      → if stop_reason == "tool_use"
          → CourseSearchTool.execute() → VectorStore.search()
          → AIGenerator._handle_tool_execution()  # second Claude call with results
  → SessionManager.add_exchange()         # persist conversation turn
```

**Key modules** (all in `L1/backend/`):

| File | Role |
|---|---|
| `rag_system.py` | Central orchestrator wiring all components |
| `ai_generator.py` | Claude API calls; strips tools from second call to force plain-text response |
| `vector_store.py` | ChromaDB with two collections: `course_catalog` (course metadata, fuzzy name resolution) and `course_content` (chunked lesson text) |
| `search_tools.py` | Single registered tool: accepts `query`, optional `course_name`, optional `lesson_number` |
| `document_processor.py` | Parses `.txt` files in `docs/` with sentence-boundary chunking |
| `session_manager.py` | In-memory conversation history (lost on restart); injected as text into system prompt |
| `config.py` | All tunable parameters (chunk size, model, ChromaDB path, etc.) |

## Course Document Format

Files in `L1/docs/` must follow:
```
Course Title: <title>
Course Link: <url>
Course Instructor: <name>

Lesson 1: <title>
Lesson Link: <url>
<content...>
```

Course title is the ChromaDB primary key — duplicates are silently skipped on startup.

## Resetting the Vector Store

Delete `L1/backend/chroma_db/` to force full re-indexing on next startup.
