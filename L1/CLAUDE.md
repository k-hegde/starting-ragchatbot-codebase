# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Running the Application

**Prerequisites:** Set `ANTHROPIC_API_KEY` in a `.env` file (copy from `.env.example`).

```bash
# Install dependencies (one-time)
uv sync

# Start the server (from repo root)
./run.sh

# Or manually
cd backend && uv run uvicorn app:app --reload --port 8000
```

App runs at `http://localhost:8000`, API docs at `http://localhost:8000/docs`.

All backend commands must be run from the `backend/` directory (imports are relative, no package structure).

**Windows**: Use Git Bash — `run.sh` requires a Unix shell.

**Resetting the vector store**: Delete `backend/chroma_db/` to force full re-indexing on next startup.

## Architecture

This is a **tool-use RAG system** — Claude decides per-query whether to search the vector store or answer from general knowledge.

**Request flow:**
```
POST /api/query → RAGSystem.query()
  → AIGenerator.generate_response()   # first Claude API call
      → if stop_reason == "tool_use"
          → CourseSearchTool.execute() → VectorStore.search()
          → AIGenerator._handle_tool_execution()  # second Claude API call with tool results
  → SessionManager.add_exchange()     # persist conversation turn
```

**Key design points:**

- `RAGSystem` (`rag_system.py`) is the central orchestrator, wiring together all components.
- `AIGenerator` (`ai_generator.py`) handles both the initial Claude call and the follow-up after tool execution. Tools are stripped from the second call to force a plain text response.
- `VectorStore` (`vector_store.py`) maintains two ChromaDB collections: `course_catalog` (course-level metadata, used for fuzzy course name resolution) and `course_content` (chunked lesson text, used for semantic search). Course title is the primary key/ID for both.
- `CourseSearchTool` (`search_tools.py`) is the only registered tool. It accepts `query`, optional `course_name` (fuzzy matched via `course_catalog`), and optional `lesson_number`.
- `SessionManager` stores conversation history in-memory (not persisted across restarts). History is injected into the system prompt as formatted text, not as structured messages.
- `DocumentProcessor` (`document_processor.py`) parses `.txt` course files with a specific format (see below). No external parsing libraries are used.

## Course Document Format

Files in `docs/` must follow this structure:

```
Course Title: <title>
Course Link: <url>
Course Instructor: <name>

Lesson 1: <lesson title>
Lesson Link: <url>
<lesson content...>

Lesson 2: <lesson title>
...
```

The course title is used as the unique ID in ChromaDB — duplicate titles are skipped on startup without re-indexing.

## Configuration

All tunable parameters are in `backend/config.py`:

| Setting | Default | Effect |
|---|---|---|
| `CHUNK_SIZE` | 800 | Max chars per vector chunk |
| `CHUNK_OVERLAP` | 100 | Overlap between chunks |
| `MAX_RESULTS` | 5 | Max search results returned to Claude |
| `MAX_HISTORY` | 2 | Conversation turns retained per session |
| `ANTHROPIC_MODEL` | `claude-sonnet-4-20250514` | Model used for generation |
| `EMBEDDING_MODEL` | `all-MiniLM-L6-v2` | SentenceTransformer model for embeddings |
| `CHROMA_PATH` | `./chroma_db` | Persistent ChromaDB storage (relative to `backend/`) |

## Frontend

Plain HTML/CSS/JS in `frontend/` — no build step. Served as static files by FastAPI. Uses `marked.js` (CDN) to render markdown in chat responses. Communicates with the backend via `POST /api/query` and `GET /api/courses`.
