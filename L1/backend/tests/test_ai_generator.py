"""
Tests for AIGenerator — verifying it correctly invokes CourseSearchTool via tool_use.

Covers:
- Direct text response (no tool use)
- Tool use flow: stop_reason == "tool_use" triggers _handle_tool_execution
- _handle_tool_execution: calls tool_manager, sends tool result back, returns final text
- Second API call has NO tools (preventing infinite tool loops)
- INTEGRATION: real Anthropic API call validates the configured model name
- INTEGRATION: real API call verifies Claude selects search_course_content for content questions
"""
import pytest
from unittest.mock import MagicMock, patch, call
from ai_generator import AIGenerator


# ---------------------------------------------------------------------------
# Mock builder helpers
# ---------------------------------------------------------------------------

def _text_response(text="Direct answer."):
    """Simulate a Claude response that returns plain text (no tool call)."""
    block = MagicMock()
    block.type = "text"
    block.text = text
    response = MagicMock()
    response.stop_reason = "end_turn"
    response.content = [block]
    return response


def _tool_use_response(tool_name="search_course_content",
                       tool_input=None,
                       tool_id="tu_abc123"):
    """Simulate a Claude response that requests a tool call."""
    if tool_input is None:
        tool_input = {"query": "What is Python?"}
    block = MagicMock()
    block.type = "tool_use"
    block.name = tool_name
    block.input = tool_input
    block.id = tool_id
    response = MagicMock()
    response.stop_reason = "tool_use"
    response.content = [block]
    return response


def _make_generator():
    return AIGenerator(api_key="test-key", model="claude-test-model")


# ---------------------------------------------------------------------------
# 1. Direct text response (no tool use)
# ---------------------------------------------------------------------------

class TestDirectTextResponse:

    @patch("ai_generator.anthropic.Anthropic")
    def test_returns_text_when_stop_reason_is_end_turn(self, mock_anthropic_cls):
        client = MagicMock()
        mock_anthropic_cls.return_value = client
        client.messages.create.return_value = _text_response("42")

        gen = _make_generator()
        result = gen.generate_response("What is 2+2?")

        assert result == "42"

    @patch("ai_generator.anthropic.Anthropic")
    def test_only_one_api_call_when_no_tool_use(self, mock_anthropic_cls):
        client = MagicMock()
        mock_anthropic_cls.return_value = client
        client.messages.create.return_value = _text_response("answer")

        gen = _make_generator()
        gen.generate_response("General question?")

        assert client.messages.create.call_count == 1, (
            f"Expected exactly 1 API call for non-tool response, got {client.messages.create.call_count}"
        )

    @patch("ai_generator.anthropic.Anthropic")
    def test_no_tools_in_call_when_tools_param_is_none(self, mock_anthropic_cls):
        client = MagicMock()
        mock_anthropic_cls.return_value = client
        client.messages.create.return_value = _text_response("answer")

        gen = _make_generator()
        gen.generate_response("Question?", tools=None)

        call_kwargs = client.messages.create.call_args.kwargs
        assert "tools" not in call_kwargs, (
            "tools should not be included in API call when tools=None"
        )
        assert "tool_choice" not in call_kwargs, (
            "tool_choice should not be included in API call when tools=None"
        )


# ---------------------------------------------------------------------------
# 2. Tool use flow
# ---------------------------------------------------------------------------

class TestToolUseFlow:

    @patch("ai_generator.anthropic.Anthropic")
    def test_handle_tool_execution_called_when_stop_reason_is_tool_use(self, mock_anthropic_cls):
        client = MagicMock()
        mock_anthropic_cls.return_value = client

        first_response = _tool_use_response()
        second_response = _text_response("Here is what I found.")
        client.messages.create.side_effect = [first_response, second_response]

        tool_manager = MagicMock()
        tool_manager.execute_tool.return_value = "Search result text"

        dummy_tool_def = [{"name": "search_course_content", "description": "...", "input_schema": {}}]

        gen = _make_generator()
        result = gen.generate_response("What does lesson 1 cover?", tools=dummy_tool_def, tool_manager=tool_manager)

        assert result == "Here is what I found."
        assert client.messages.create.call_count == 2, (
            f"Expected 2 API calls (initial + follow-up), got {client.messages.create.call_count}"
        )

    @patch("ai_generator.anthropic.Anthropic")
    def test_tool_manager_execute_tool_is_called(self, mock_anthropic_cls):
        client = MagicMock()
        mock_anthropic_cls.return_value = client
        client.messages.create.side_effect = [
            _tool_use_response(tool_name="search_course_content",
                               tool_input={"query": "lesson content"},
                               tool_id="tu_001"),
            _text_response("Final answer"),
        ]

        tool_manager = MagicMock()
        tool_manager.execute_tool.return_value = "Lesson 1: intro to Python"

        gen = _make_generator()
        gen.generate_response("Content question?", tools=[{}], tool_manager=tool_manager)

        tool_manager.execute_tool.assert_called_once_with(
            "search_course_content", query="lesson content"
        )

    @patch("ai_generator.anthropic.Anthropic")
    def test_final_call_has_no_tools_when_rounds_exhausted(self, mock_anthropic_cls):
        """After 2 tool rounds, the final API call must NOT include tools (forces plain-text)."""
        client = MagicMock()
        mock_anthropic_cls.return_value = client
        client.messages.create.side_effect = [
            _tool_use_response(tool_id="tu_r1"),
            _tool_use_response(tool_id="tu_r2"),
            _text_response("Done"),
        ]

        tool_manager = MagicMock()
        tool_manager.execute_tool.return_value = "result"

        gen = _make_generator()
        gen.generate_response("question", tools=[{"name": "search_course_content"}], tool_manager=tool_manager)

        assert client.messages.create.call_count == 3
        final_call_kwargs = client.messages.create.call_args_list[2].kwargs
        assert "tools" not in final_call_kwargs, (
            "Final API call (after rounds exhausted) must NOT include tools. "
            f"Found: {list(final_call_kwargs.keys())}"
        )
        assert "tool_choice" not in final_call_kwargs, (
            "Final API call must NOT include tool_choice. "
            f"Found: {list(final_call_kwargs.keys())}"
        )

    @patch("ai_generator.anthropic.Anthropic")
    def test_tool_result_is_included_in_second_call_messages(self, mock_anthropic_cls):
        """The tool result must be sent back to Claude in the follow-up call."""
        client = MagicMock()
        mock_anthropic_cls.return_value = client
        client.messages.create.side_effect = [
            _tool_use_response(tool_id="tu_xyz"),
            _text_response("Answer based on tool"),
        ]

        tool_manager = MagicMock()
        tool_manager.execute_tool.return_value = "Tool output here"

        gen = _make_generator()
        gen.generate_response("question", tools=[{}], tool_manager=tool_manager)

        second_call_messages = client.messages.create.call_args_list[1].kwargs["messages"]
        # The second-to-last message should be the tool result from the user role
        tool_result_message = next(
            (m for m in second_call_messages if m.get("role") == "user" and isinstance(m.get("content"), list)),
            None
        )
        assert tool_result_message is not None, (
            "Tool result message (role=user, content=[tool_result]) not found in follow-up call. "
            f"Messages: {second_call_messages}"
        )
        tool_result_block = tool_result_message["content"][0]
        assert tool_result_block["type"] == "tool_result"
        assert tool_result_block["content"] == "Tool output here"
        assert tool_result_block["tool_use_id"] == "tu_xyz"

    @patch("ai_generator.anthropic.Anthropic")
    def test_system_prompt_preserved_in_second_call(self, mock_anthropic_cls):
        client = MagicMock()
        mock_anthropic_cls.return_value = client
        client.messages.create.side_effect = [
            _tool_use_response(),
            _text_response("Answer"),
        ]

        tool_manager = MagicMock()
        tool_manager.execute_tool.return_value = "result"

        gen = _make_generator()
        gen.generate_response("question", tools=[{}], tool_manager=tool_manager)

        second_call_kwargs = client.messages.create.call_args_list[1].kwargs
        assert "system" in second_call_kwargs, (
            "System prompt must be included in the follow-up API call"
        )


# ---------------------------------------------------------------------------
# 3. Two sequential tool rounds
# ---------------------------------------------------------------------------

class TestTwoRoundToolUse:

    @patch("ai_generator.anthropic.Anthropic")
    def test_two_rounds_makes_three_api_calls(self, mock_anthropic_cls):
        client = MagicMock()
        mock_anthropic_cls.return_value = client
        client.messages.create.side_effect = [
            _tool_use_response(tool_id="tu_r1"),
            _tool_use_response(tool_id="tu_r2"),
            _text_response("Final answer"),
        ]

        tool_manager = MagicMock()
        tool_manager.execute_tool.return_value = "result"

        gen = _make_generator()
        result = gen.generate_response("complex question", tools=[{}], tool_manager=tool_manager)

        assert client.messages.create.call_count == 3, (
            f"Expected 3 API calls for 2-round tool use, got {client.messages.create.call_count}"
        )
        assert tool_manager.execute_tool.call_count == 2
        assert result == "Final answer"

    @patch("ai_generator.anthropic.Anthropic")
    def test_messages_grow_across_rounds(self, mock_anthropic_cls):
        client = MagicMock()
        mock_anthropic_cls.return_value = client

        r1 = _tool_use_response(tool_id="tu_r1", tool_input={"query": "round 1"})
        r2 = _tool_use_response(tool_id="tu_r2", tool_input={"query": "round 2"})
        client.messages.create.side_effect = [r1, r2, _text_response("Done")]

        tool_manager = MagicMock()
        tool_manager.execute_tool.side_effect = ["result_1", "result_2"]

        gen = _make_generator()
        gen.generate_response("question", tools=[{}], tool_manager=tool_manager)

        final_messages = client.messages.create.call_args_list[2].kwargs["messages"]
        assert len(final_messages) == 5, (
            f"Expected 5 messages (user + 2×assistant + 2×tool_result), got {len(final_messages)}"
        )
        # Check tool_result ids and content
        tool_result_r1 = final_messages[2]["content"][0]
        assert tool_result_r1["tool_use_id"] == "tu_r1"
        assert tool_result_r1["content"] == "result_1"

        tool_result_r2 = final_messages[4]["content"][0]
        assert tool_result_r2["tool_use_id"] == "tu_r2"
        assert tool_result_r2["content"] == "result_2"

    @patch("ai_generator.anthropic.Anthropic")
    def test_early_exit_when_round2_has_no_tool_use(self, mock_anthropic_cls):
        """When round 2's response has no tool_use, return it directly without an extra final call."""
        client = MagicMock()
        mock_anthropic_cls.return_value = client
        client.messages.create.side_effect = [
            _tool_use_response(tool_id="tu_r1"),
            _text_response("Answer from round 2"),
        ]

        tool_manager = MagicMock()
        tool_manager.execute_tool.return_value = "result"

        gen = _make_generator()
        result = gen.generate_response("question", tools=[{}], tool_manager=tool_manager)

        assert client.messages.create.call_count == 2, (
            "Should be 2 calls when round 2 returns end_turn (no extra final call)"
        )
        assert tool_manager.execute_tool.call_count == 1
        assert result == "Answer from round 2"
        # Round 2 call (call_args_list[1]) should include tools — it's the intermediate call
        round2_kwargs = client.messages.create.call_args_list[1].kwargs
        assert "tools" in round2_kwargs, "Intermediate (round 2) call must include tools"

    @patch("ai_generator.anthropic.Anthropic")
    def test_tool_error_returns_response_without_raising(self, mock_anthropic_cls):
        client = MagicMock()
        mock_anthropic_cls.return_value = client
        client.messages.create.side_effect = [
            _tool_use_response(tool_id="tu_r1"),
            _text_response("Graceful fallback"),
        ]

        tool_manager = MagicMock()
        tool_manager.execute_tool.side_effect = RuntimeError("search failed")

        gen = _make_generator()
        result = gen.generate_response("question", tools=[{}], tool_manager=tool_manager)

        assert isinstance(result, str) and len(result) > 0
        assert client.messages.create.call_count == 2


# ---------------------------------------------------------------------------
# 4. _handle_tool_execution unit tests
# ---------------------------------------------------------------------------

class TestHandleToolExecution:

    @patch("ai_generator.anthropic.Anthropic")
    def test_returns_tool_result_list(self, mock_anthropic_cls):
        gen = _make_generator()

        response = _tool_use_response(tool_name="search_course_content",
                                      tool_input={"query": "test"},
                                      tool_id="tu_abc")
        tool_manager = MagicMock()
        tool_manager.execute_tool.return_value = "some result"

        results = gen._handle_tool_execution(response, tool_manager)

        assert results == [{
            "type": "tool_result",
            "tool_use_id": "tu_abc",
            "content": "some result",
        }]

    @patch("ai_generator.anthropic.Anthropic")
    def test_handles_multiple_tool_use_blocks(self, mock_anthropic_cls):
        gen = _make_generator()

        block1 = MagicMock()
        block1.type = "tool_use"
        block1.name = "search_course_content"
        block1.input = {"query": "q1"}
        block1.id = "tu_1"

        block2 = MagicMock()
        block2.type = "tool_use"
        block2.name = "get_course_outline"
        block2.input = {"course_title": "Python 101"}
        block2.id = "tu_2"

        response = MagicMock()
        response.content = [block1, block2]

        tool_manager = MagicMock()
        tool_manager.execute_tool.side_effect = ["result_1", "result_2"]

        results = gen._handle_tool_execution(response, tool_manager)

        assert len(results) == 2
        assert results[0]["tool_use_id"] == "tu_1"
        assert results[1]["tool_use_id"] == "tu_2"

    @patch("ai_generator.anthropic.Anthropic")
    def test_returns_error_content_on_failure(self, mock_anthropic_cls):
        gen = _make_generator()

        response = _tool_use_response(tool_id="tu_fail")
        tool_manager = MagicMock()
        tool_manager.execute_tool.side_effect = Exception("db error")

        results = gen._handle_tool_execution(response, tool_manager)

        assert len(results) == 1
        assert results[0]["type"] == "tool_result"
        assert results[0]["tool_use_id"] == "tu_fail"
        assert "error" in results[0]["content"].lower() or "db error" in results[0]["content"]


# ---------------------------------------------------------------------------
# 5. Integration — validates real Anthropic API and model name
# ---------------------------------------------------------------------------

class TestAPIIntegration:
    """
    These tests make real calls to the Anthropic API.
    They will FAIL fast and clearly if:
      - ANTHROPIC_API_KEY is missing or invalid
      - ANTHROPIC_MODEL in config.py is not a recognised model ID
    """

    @pytest.fixture
    def real_generator(self):
        import os
        from dotenv import load_dotenv
        load_dotenv(os.path.join(os.path.dirname(__file__), "..", "..", ".env"))
        from config import config

        if not config.ANTHROPIC_API_KEY:
            pytest.skip("ANTHROPIC_API_KEY not set in .env")

        return AIGenerator(api_key=config.ANTHROPIC_API_KEY, model=config.ANTHROPIC_MODEL), config.ANTHROPIC_MODEL

    def test_model_name_is_accepted_by_api(self, real_generator):
        """
        Validates that ANTHROPIC_MODEL in config.py is a real, accessible model.
        FAIL HERE → the model name is wrong. Fix: update ANTHROPIC_MODEL in config.py.
        """
        gen, model_name = real_generator
        try:
            response = gen.generate_response("Reply with the single word: OK")
        except Exception as e:
            pytest.fail(
                f"Anthropic API rejected model '{model_name}'.\n"
                f"Error: {type(e).__name__}: {e}\n"
                "FIX: Update ANTHROPIC_MODEL in backend/config.py to a valid model ID "
                "(e.g. 'claude-sonnet-4-6')."
            )
        assert isinstance(response, str) and len(response) > 0

    def test_api_call_with_tools_does_not_error(self, real_generator):
        """
        Validates that the tool schema accepted by the Anthropic API.
        FAIL HERE → tool definition is malformed.
        """
        gen, model_name = real_generator

        from search_tools import CourseSearchTool, CourseOutlineTool
        from unittest.mock import MagicMock

        mock_store = MagicMock()
        tools = [
            CourseSearchTool(mock_store).get_tool_definition(),
            CourseOutlineTool(mock_store).get_tool_definition(),
        ]

        try:
            response = gen.generate_response(
                "What is 2 + 2? Answer directly without using any tools.",
                tools=tools,
                tool_manager=MagicMock(),
            )
        except Exception as e:
            pytest.fail(
                f"API call with tools failed for model '{model_name}'.\n"
                f"Error: {type(e).__name__}: {e}"
            )
        assert isinstance(response, str) and len(response) > 0

    def test_content_question_triggers_tool_use(self, real_generator):
        """
        Verifies Claude actually calls search_course_content for a course-specific question.
        FAIL HERE → system prompt or tool description not guiding Claude to use the tool.
        """
        import os
        from dotenv import load_dotenv
        load_dotenv(os.path.join(os.path.dirname(__file__), "..", "..", ".env"))
        from config import config
        from search_tools import CourseSearchTool, ToolManager
        from vector_store import VectorStore

        gen, model_name = real_generator

        chroma_path = os.path.join(os.path.dirname(__file__), "..", "chroma_db")
        if not os.path.exists(chroma_path):
            pytest.skip("chroma_db/ not found — start server first")

        vs = VectorStore(chroma_path=chroma_path, embedding_model="all-MiniLM-L6-v2")
        if vs.get_course_count() == 0:
            pytest.skip("Vector store empty — start server first to index docs")

        tool_manager = ToolManager()
        search_tool = CourseSearchTool(vs)
        tool_manager.register_tool(search_tool)

        tool_was_called = []
        original_execute = tool_manager.execute_tool

        def spy_execute(tool_name, **kwargs):
            tool_was_called.append(tool_name)
            return original_execute(tool_name, **kwargs)

        tool_manager.execute_tool = spy_execute

        course_titles = vs.get_existing_course_titles()
        question = f"What topics are covered in the lessons of {course_titles[0]}?"

        response = gen.generate_response(
            question,
            tools=tool_manager.get_tool_definitions(),
            tool_manager=tool_manager,
        )

        assert "search_course_content" in tool_was_called, (
            f"Claude did NOT call search_course_content for: '{question}'\n"
            f"Tools called: {tool_was_called}\n"
            f"Response: {response}\n"
            "FIX: Review the system prompt in ai_generator.py to ensure Claude is guided "
            "to use the search tool for course-specific questions."
        )
