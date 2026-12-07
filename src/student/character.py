"""Character: the explorer's immutable public identity."""
from src.api import CharacterDefinition


class Character:
    """Character(agent_id); exposes a read-only str agent_id property."""

    def __init__(self, agent_id: str) -> None:
        # An id must be a non-empty string so the runtime can refer to the explorer.
        if type(agent_id) is not str or not agent_id:
            raise ValueError("agent_id must be a non-empty string")
        self._agent_id = agent_id

    @property
    def agent_id(self) -> str:
        return self._agent_id