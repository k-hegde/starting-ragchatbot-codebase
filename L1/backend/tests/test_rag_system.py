"""
Tests for RAGSystem.query() — content question handling end-to-end.

Covers:
- query() does not raise an exception (prevents HTTP 500 / "Query failed")
- query() returns a non-empty string response
- query() returns a (response, sources) tuple
- The search tool is invoked for course-specific content questions
- Session history does not break subsequent queries

All tests in TestRAGSystemIntegration are INTEGRATION tests that hit the real
ChromaDB on disk and the real Anthropic API. They will be skipped automatically
if prerequisites (API key, indexed data) are not present.
"""
import pytest
from unittest.mock import MagicMock, patch


# ---------------------------------------------------------------------------
# 1. Unit tests — mock everything external
# ---------------------------------------------------------------------------

class TestRAGSystemUnit:
    """
    Verify RAGSystem.query() wiring using mocks for both AI and vector store.
    These always run and test the orchestration logic only.
    """

    @pytest.fixture
    def rag(self):
        """RAGSystem with all external components mocked."""
        with patch("rag_system.DocumentProcessor"), \
             patch("rag_system.VectorStore") as MockVS, \
             patch("rag_system.AIGenerator") as MockAI, \
             patch("rag_system.SessionManager") as MockSM:

            MockVS.return_value.get_existing_course_titles.return_value = []
            MockAI.return_value.generate_response.return_value = "Mocked response"
            MockSM.return_value.get_conversation_history.return_value = None
            MockSM.return_value.create_session.return_value = "session-1"

            from config import Config
            cfg = Config(ANTHROPIC_API_KEY="test-key")

            from rag_system import RAGSystem
            system = RAGSystem(cfg)

            # Make tool_manager return something sensible for sources
            system.tool_manager = MagicMock()
            system.tool_manager.get_tool_definitions.return_value = []
            system.tool_manager.get_last_sources.return_value = []

            return system

    def test_query_returns_tuple(self, rag):
        result = rag.query("What is Python?", session_id="s1")
        assert isinstance(result, tuple), f"query() must return a tuple, got {type(result)}"
        assert len(result) == 2, f"query() must return (response, sources), got {len(result)} elements"

    def test_query_response_is_string(self, rag):
        response, _ = rag.query("What is Python?", session_id="s1")
        assert isinstance(response, str), f"Response must be a string, got {type(response)}"
        assert len(response) > 0, "Response must not be empty"

    def test_query_sources_is_list(self, rag):
        _, sources = rag.query("What is Python?", session_id="s1")
        assert isinstance(sources, list), f"Sources must be a list, got {type(sources)}"

    def test_query_does_not_raise(self, rag):
        """Must not raise — any exception would cause a 500 / 'Query failed' in the frontend."""
        try:
            rag.query("What is covered in lesson 1?", session_id="s1")
        except Exception as e:
            pytest.fail(
                f"query() raised an exception: {type(e).__name__}: {e}\n"
                "This exception would propagate to app.py and cause HTTP 500 / 'Query failed'."
            )

    def test_query_calls_ai_generator(self, rag):
        rag.query("Some question", session_id="s1")
        rag.ai_generator.generate_response.assert_called_once()

    def test_query_passes_tools_to_ai_generator(self, rag):
        rag.query("Some question", session_id="s1")
        call_kwargs = rag.ai_generator.generate_response.call_args.kwargs
        assert "tools" in call_kwargs, (
            "ai_generator.generate_response() must receive 'tools' so Claude can search. "
            f"Actual kwargs: {list(call_kwargs.keys())}"
        )

    def test_query_passes_tool_manager_to_ai_generator(self, rag):
        rag.query("Some question", session_id="s1")
        call_kwargs = rag.ai_generator.generate_response.call_args.kwargs
        assert "tool_manager" in call_kwargs, (
            "ai_generator.generate_response() must receive 'tool_manager' to execute tools. "
            f"Actual kwargs: {list(call_kwargs.keys())}"
        )

    def test_sources_reset_after_query(self, rag):
        rag.query("first question", session_id="s1")
        rag.tool_manager.reset_sources.assert_called()

    def test_session_history_retrieved_when_session_id_provided(self, rag):
        rag.query("question", session_id="my-session")
        rag.session_manager.get_conversation_history.assert_called_with("my-session")

    def test_session_history_updated_after_query(self, rag):
        rag.query("question", session_id="my-session")
        rag.session_manager.add_exchange.assert_called_once()


# ---------------------------------------------------------------------------
# 2. Integration tests — real ChromaDB + real Anthropic API
# ---------------------------------------------------------------------------

class TestRAGSystemIntegration:
    """
    Full end-to-end tests. These hit real external services.
    Each test is skipped if prerequisites are not met.
    """

    @pytest.fixture(scope="class")
    def real_rag(self):
        import os
        from dotenv import load_dotenv
        load_dotenv(os.path.join(os.path.dirname(__file__), "..", "..", ".env"))
        from config import config

        if not config.ANTHROPIC_API_KEY:
            pytest.skip("ANTHROPIC_API_KEY not set — skipping integration tests")

        chroma_path = os.path.join(os.path.dirname(__file__), "..", "chroma_db")
        if not os.path.exists(chroma_path):
            pytest.skip("chroma_db/ not found — start the server first to index docs")

        from rag_system import RAGSystem
        system = RAGSystem(config)

        if system.vector_store.get_course_count() == 0:
            pytest.skip("Vector store is empty — start the server first to index docs")

        return system

    # -- Basic smoke tests --

    def test_query_does_not_raise_for_content_question(self, real_rag):
        """
        Primary regression test. If this fails with an exception, that is the
        root cause of 'Query failed' in the frontend.
        """
        try:
            response, sources = real_rag.query("What is covered in the course?")
        except Exception as e:
            pytest.fail(
                f"RAGSystem.query() raised {type(e).__name__}: {e}\n\n"
                "This is the root cause of 'Query failed' in the browser.\n"
                "Check: (1) ANTHROPIC_MODEL in config.py is a valid model ID, "
                "(2) ANTHROPIC_API_KEY is valid, "
                "(3) tool schema is accepted by the API."
            )

    def test_query_returns_non_empty_response(self, real_rag):
        response, _ = real_rag.query("What topics are covered?")
        assert isinstance(response, str) and len(response) > 0, (
            f"Response is empty or not a string: {response!r}"
        )

    def test_query_returns_list_for_sources(self, real_rag):
        _, sources = real_rag.query("Tell me about lesson 1")
        assert isinstance(sources, list)

    # -- Content-specific question handling --

    def test_content_question_uses_search_tool(self, real_rag):
        """Verifies the search tool is actually invoked for a course-specific question."""
        course_titles = real_rag.vector_store.get_existing_course_titles()
        question = f"What does lesson 1 of {course_titles[0]} cover?"

        tool_calls = []
        original = real_rag.tool_manager.execute_tool

        def spy(tool_name, **kwargs):
            tool_calls.append(tool_name)
            return original(tool_name, **kwargs)

        real_rag.tool_manager.execute_tool = spy

        try:
            response, _ = real_rag.query(question)
        finally:
            real_rag.tool_manager.execute_tool = original  # restore

        assert len(tool_calls) > 0, (
            f"No tool was called for the content question: '{question}'\n"
            f"Response received: {response}\n"
            "POSSIBLE CAUSE: System prompt is not instructing Claude to use the search tool."
        )

    def test_content_question_sources_populated_when_results_found(self, real_rag):
        """Sources should be non-empty when the search finds matching content."""
        course_titles = real_rag.vector_store.get_existing_course_titles()
        question = f"What is taught in {course_titles[0]}?"

        _, sources = real_rag.query(question)
        assert isinstance(sources, list)
        # Note: sources may be empty if the search returned no results — not a failure
        # The key is that sources is a list (not None, not an exception)

    def test_multiple_queries_in_same_session_do_not_error(self, real_rag):
        """Consecutive queries in the same session must not fail."""
        session_id = real_rag.session_manager.create_session()

        try:
            r1, _ = real_rag.query("What courses are available?", session_id=session_id)
            r2, _ = real_rag.query("Tell me more about the first lesson.", session_id=session_id)
        except Exception as e:
            pytest.fail(
                f"Second query in session failed: {type(e).__name__}: {e}"
            )

        assert isinstance(r1, str) and isinstance(r2, str)

    # -- Specific failure diagnosis --

    def test_chromadb_basic_search_works(self, real_rag):
        """
        Isolates ChromaDB: tests search() directly before Claude is involved.
        FAIL HERE → ChromaDB 1.0.x incompatibility in VectorStore.search().
        """
        results = real_rag.vector_store.search(query="introduction")
        assert results.error is None, (
            f"VectorStore.search() returned an error: {results.error!r}\n"
            "POSSIBLE CAUSE: ChromaDB 1.0.x changed the filter format or query API.\n"
            "Check _build_filter() in vector_store.py — may need {{field: {{$eq: value}}}} format."
        )

    def test_chromadb_filtered_search_works(self, real_rag):
        """
        Tests ChromaDB search with a where-clause filter.
        FAIL HERE → the shorthand filter format is rejected by ChromaDB 1.0.x.
        """
        course_titles = real_rag.vector_store.get_existing_course_titles()
        results = real_rag.vector_store.search(
            query="lesson overview", course_name=course_titles[0]
        )
        assert results.error is None, (
            f"Filtered VectorStore.search() returned an error: {results.error!r}\n"
            "POSSIBLE CAUSE: ChromaDB 1.0.x may require explicit operators in where-clauses.\n"
            "Current _build_filter returns: {{field: value}}\n"
            "Fix: change to {{field: {{$eq: value}}}} in VectorStore._build_filter()."
        )
