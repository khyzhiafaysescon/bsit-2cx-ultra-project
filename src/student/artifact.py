"""Artifact: initial reward data (the runtime awards the points, not this class)."""
from src.api import ArtifactDefinition, Position


class Artifact:
    """Expose read-only canonical identity, position, and nonnegative value."""

    def __init__(self, artifact_id: str, position: Position, value: int) -> None:
        if type(artifact_id) is not str or not artifact_id:
            raise ValueError("artifact_id must be a non-empty string")
        if type(position) is not Position:
            raise ValueError("position must be a Position")
        # bool is a subclass of int, so reject it explicitly.
        if not isinstance(value, int) or isinstance(value, bool) or value < 0:
            raise ValueError("value must be a nonnegative integer")
        self._artifact_id = artifact_id
        self._position = position
        self._value = value

    @property
    def artifact_id(self) -> str:
        return self._artifact_id

    @property
    def position(self) -> Position:
        return self._position

    @property
    def value(self) -> int:
        return self._value