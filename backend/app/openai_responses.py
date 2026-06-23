"""Small OpenAI Responses API wrapper for the assistant orchestrator."""

from __future__ import annotations

from openai import OpenAI

from .ai_tools import list_tool_definitions
from .config import AppConfig, load_config
from .schemas import AIChatSettings


class OpenAIResponsesClient:
    def __init__(
        self,
        api_key: str,
        config: AppConfig | None = None,
        settings: AIChatSettings | None = None,
    ):
        self._client = OpenAI(api_key=api_key)
        self._config = config or load_config()
        self._settings = settings or AIChatSettings()

    def create_response(
        self,
        *,
        input_items,
        instructions: str,
        previous_response_id: str | None,
    ):
        return self._client.responses.create(
            model=self._config.assistant_model,
            instructions=instructions,
            input=input_items,
            previous_response_id=previous_response_id,
            tools=list_tool_definitions(),
            parallel_tool_calls=True,
            max_tool_calls=self._settings.max_tool_calls_per_turn,
            reasoning={
                "effort": self._settings.reasoning_effort,
                "summary": "concise",
            },
            store=True,
        )
