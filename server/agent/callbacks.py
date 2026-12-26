from collections.abc import Callable
from dataclasses import dataclass


def ignore(*args) -> None:
    pass


@dataclass
class AgentCallbacks:
    on_token: Callable[[str], None] = ignore
    on_tool_call_start: Callable[[str, dict], None] = ignore
    on_tool_call_end: Callable[[str, str], None] = ignore
    on_complete: Callable[[str], None] = ignore
