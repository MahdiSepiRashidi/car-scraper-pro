"""
Redis-backed session service for multi-worker deployments.

The ADK's InMemorySessionService stores sessions in process memory,
which doesn't work with multiple gunicorn workers. This implementation
uses Redis to share sessions across all workers.
"""
import json
import logging
from typing import Dict, Any, Optional
from dataclasses import dataclass, field

from django.core.cache import cache

logger = logging.getLogger(__name__)

SESSION_TTL = 3600  # 1 hour session expiry


@dataclass
class Session:
    """Simple session object compatible with ADK patterns."""
    session_id: str
    app_name: str
    user_id: str
    state: Dict[str, Any] = field(default_factory=dict)


class RedisSessionService:
    """
    Redis-backed session service using Django's cache framework.

    This replaces InMemorySessionService for production use with
    multiple gunicorn workers. Uses the same Redis that Celery uses.
    """

    def __init__(self, prefix: str = "agent_session"):
        self.prefix = prefix

    def _make_key(self, app_name: str, user_id: str, session_id: str) -> str:
        """Generate Redis key for session."""
        return f"{self.prefix}:{app_name}:{user_id}:{session_id}"

    async def get_session(
        self,
        app_name: str,
        user_id: str,
        session_id: str
    ) -> Optional[Session]:
        """Retrieve session from Redis."""
        key = self._make_key(app_name, user_id, session_id)
        data = cache.get(key)

        if data is None:
            logger.debug(f"Session not found: {key}")
            return None

        try:
            state = json.loads(data) if isinstance(data, str) else data
            session = Session(
                session_id=session_id,
                app_name=app_name,
                user_id=user_id,
                state=state
            )
            logger.debug(f"Retrieved session: {key}, state={state}")
            return session
        except (json.JSONDecodeError, TypeError) as e:
            logger.error(f"Failed to parse session data: {e}")
            return None

    async def create_session(
        self,
        app_name: str,
        user_id: str,
        session_id: str,
        state: Optional[Dict[str, Any]] = None
    ) -> Session:
        """Create new session in Redis."""
        key = self._make_key(app_name, user_id, session_id)
        state = state or {}

        cache.set(key, json.dumps(state), timeout=SESSION_TTL)
        logger.info(f"Created session: {key}")

        return Session(
            session_id=session_id,
            app_name=app_name,
            user_id=user_id,
            state=state
        )

    async def update_session_state(
        self,
        session: Session,
        state_updates: Dict[str, Any]
    ) -> Session:
        """Update session state in Redis."""
        key = self._make_key(session.app_name, session.user_id, session.session_id)

        # Merge state updates
        new_state = {**session.state, **state_updates}

        cache.set(key, json.dumps(new_state), timeout=SESSION_TTL)
        logger.debug(f"Updated session: {key}, updates={state_updates}")

        session.state = new_state
        return session

    async def append_event(self, session: Session, event: Any) -> None:
        """
        Process event and update session state.

        Compatible with ADK's Event/EventActions pattern.
        """
        if hasattr(event, 'actions') and hasattr(event.actions, 'state_delta'):
            state_delta = event.actions.state_delta
            if state_delta:
                await self.update_session_state(session, state_delta)

    async def delete_session(
        self,
        app_name: str,
        user_id: str,
        session_id: str
    ) -> bool:
        """Delete session from Redis."""
        key = self._make_key(app_name, user_id, session_id)
        cache.delete(key)
        logger.info(f"Deleted session: {key}")
        return True
