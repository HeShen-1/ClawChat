from dataclasses import dataclass, field
from typing import Any, Optional
from enum import Enum


class FinishReason(Enum):
    STOP = "stop"
    TOOL_CALLS = "tool_calls"
    LENGTH = "length"
    ERROR = "error"


@dataclass
class ToolDefinition:
    name: str
    description: str
    parameters: dict[str, Any]
    
    def to_openai_format(self) -> dict:
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": self.parameters
            }
        }


@dataclass
class ToolCall:
    id: str
    name: str
    arguments: dict[str, Any]
    
    @classmethod
    def from_openai(cls, data: dict) -> "ToolCall":
        import json
        return cls(
            id=data["id"],
            name=data["function"]["name"],
            arguments=json.loads(data["function"]["arguments"])
        )


@dataclass
class Message:
    role: str
    content: str
    tool_calls: list[ToolCall] = field(default_factory=list)
    tool_call_id: Optional[str] = None
    
    def to_dict(self) -> dict:
        result = {"role": self.role, "content": self.content}
        if self.tool_calls:
            result["tool_calls"] = [
                {"id": tc.id, "type": "function", "function": {
                    "name": tc.name,
                    "arguments": str(tc.arguments)
                }} for tc in self.tool_calls
            ]
        if self.tool_call_id:
            result["tool_call_id"] = self.tool_call_id
        return result


@dataclass
class LLMResponse:
    content: str
    tool_calls: list[ToolCall] = field(default_factory=list)
    finish_reason: FinishReason = FinishReason.STOP
    usage: Optional[dict] = None
    raw_response: Optional[dict] = None


__all__ = [
    "FinishReason",
    "ToolDefinition",
    "ToolCall",
    "Message",
    "LLMResponse",
]
