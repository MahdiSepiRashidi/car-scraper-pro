from dataclasses import dataclass, field
from typing import Dict, Any, Optional

@dataclass
class EventActions:
    state_delta: Dict[str, Any] = field(default_factory=dict)

@dataclass
class Event:
    invocation_id: str
    author: str
    actions: EventActions
    timestamp: float
