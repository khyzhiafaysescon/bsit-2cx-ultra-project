"""Enemy: initial static-blocker data (no combat logic needed)."""
from src.api import EnemyDefinition, Position


class Enemy:
    """Expose read-only identity, position, and nonnegative encounter penalty."""

    def __init__(self, enemy_id: str, position: Position, encounter_penalty: int) -> None:
        if type(enemy_id) is not str or not enemy_id:
            raise ValueError("enemy_id must be a non-empty string")
        if type(position) is not Position:
            raise ValueError("position must be a Position")
        if (not isinstance(encounter_penalty, int) or isinstance(encounter_penalty, bool)
                or encounter_penalty < 0):
            raise ValueError("encounter_penalty must be a nonnegative integer")
        self._enemy_id = enemy_id
        self._position = position
        self._encounter_penalty = encounter_penalty

    @property
    def enemy_id(self) -> str:
        return self._enemy_id

    @property
    def position(self) -> Position:
        return self._position

    @property
    def encounter_penalty(self) -> int:
        return self._encounter_penalty