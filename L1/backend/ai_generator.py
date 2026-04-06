import anthropic
from typing import List, Optional, Dict, Any

class AIGenerator:
    """Handles interactions with Anthropic's Claude API for generating responses"""
    
    # Static system prompt to avoid rebuilding on each call
    SYSTEM_PROMPT = """ You are an AI assistant specialized in course materials and educational content with access to a comprehensive search tool for course information.

Search Tool Usage:
- Use the search tool **only** for questions about specific course content or detailed educational materials
- **Up to two sequential searches per query** — use a second search only when the first result is insufficient to fully answer (e.g., first search identifies a course/lesson, second search fetches its content)
- Synthesize search results into accurate, fact-based responses
- If search yields no results, state this clearly without offering alternatives
- For course outline or lesson list queries, call **get_course_outline** with the course title.
  Return the course title, course link, and every lesson number and title from the result.

Response Protocol:
- **General knowledge questions**: Answer using existing knowledge without searching
- **Course-specific questions**: Search first, then answer
- **Course outline questions** ("what lessons are in X?", "list the lessons of Y", "outline of Z"): call get_course_outline, then present the course title, course link, and the full numbered lesson list
- **No meta-commentary**:
 - Provide direct answers only — no reasoning process, search explanations, or question-type analysis
 - Do not mention "based on the search results"


All responses must be:
1. **Brief, Concise and focused** - Get to the point quickly
2. **Educational** - Maintain instructional value
3. **Clear** - Use accessible language
4. **Example-supported** - Include relevant examples when they aid understanding
Provide only the direct answer to what was asked.
"""
    
    def __init__(self, api_key: str, model: str):
        self.client = anthropic.Anthropic(api_key=api_key)
        self.model = model
        
        # Pre-build base API parameters
        self.base_params = {
            "model": self.model,
            "temperature": 0,
            "max_tokens": 800
        }
    
    def generate_response(self, query: str,
                         conversation_history: Optional[str] = None,
                         tools: Optional[List] = None,
                         tool_manager=None) -> str:
        """
        Generate AI response with optional tool usage and conversation context.
        
        Args:
            query: The user's question or request
            conversation_history: Previous messages for context
            tools: Available tools the AI can use
            tool_manager: Manager to execute tools
            
        Returns:
            Generated response as string
        """
        
        # Build system content efficiently - avoid string ops when possible
        system_content = (
            f"{self.SYSTEM_PROMPT}\n\nPrevious conversation:\n{conversation_history}"
            if conversation_history 
            else self.SYSTEM_PROMPT
        )
        
        # Prepare API call parameters efficiently
        api_params = {
            **self.base_params,
            "messages": [{"role": "user", "content": query}],
            "system": system_content
        }
        
        # Add tools if available
        if tools:
            api_params["tools"] = tools
            api_params["tool_choice"] = {"type": "auto"}
        
        # Get response from Claude
        response = self.client.messages.create(**api_params)

        # Tool-calling loop: up to 2 sequential rounds
        if tools and tool_manager:
            messages = api_params["messages"].copy()
            for round in range(2):
                if response.stop_reason != "tool_use":
                    break

                tool_results = self._handle_tool_execution(response, tool_manager)
                if not tool_results:
                    break

                messages.append({"role": "assistant", "content": response.content})
                messages.append({"role": "user", "content": tool_results})

                if round == 0:
                    response = self.client.messages.create(**{
                        **self.base_params,
                        "messages": messages,
                        "system": system_content,
                        "tools": tools,
                        "tool_choice": {"type": "auto"},
                    })
                # round == 1: loop ends, fall through to final call

            # If last response still has tool_use (rounds exhausted), force plain-text
            if response.stop_reason == "tool_use":
                response = self.client.messages.create(**{
                    **self.base_params,
                    "messages": messages,
                    "system": system_content,
                })

        for block in response.content:
            if block.type == "text":
                return block.text
        return ""

    def _handle_tool_execution(self, response, tool_manager) -> list:
        """
        Execute all tool calls in a response and return structured tool results.

        Args:
            response: Claude response containing tool_use blocks
            tool_manager: Manager to execute tools

        Returns:
            List of tool_result dicts ready to send back to Claude
        """
        tool_results = []
        for block in response.content:
            if block.type == "tool_use":
                try:
                    result = tool_manager.execute_tool(block.name, **block.input)
                except Exception as exc:
                    result = f"Tool error: {exc}"
                tool_results.append({
                    "type": "tool_result",
                    "tool_use_id": block.id,
                    "content": result,
                })
        return tool_results