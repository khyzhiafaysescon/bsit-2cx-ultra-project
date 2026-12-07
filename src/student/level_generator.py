"""Build a canonical level using the injected terrain generator."""
from collections import deque
from random import Random

from src.api import (
    ArtifactDefinition, CharacterDefinition, EnemyDefinition, GenerationFailure,
    LevelDefinition, LevelSpecification, Position, Terrain, TerrainGeneratorContract,
    TerrainTopology,
)
from src.student.artifact import Artifact
from src.student.character import Character
from src.student.enemy import Enemy
from src.api import to_artifact_definition, to_character_definition, to_enemy_definition


class LevelGenerator:
    """Use the supplied TerrainGeneratorContract; do not instantiate a replacement."""

    def __init__(self, terrain_generator: TerrainGeneratorContract) -> None:
        if not callable(getattr(terrain_generator, "generate_terrain", None)):
            raise ValueError("terrain_generator must provide generate_terrain")
        self._terrain_generator = terrain_generator

    @staticmethod
    def _open_cells(terrain: Terrain) -> list[tuple[int, int]]:
        return [
            (row, column)
            for row in range(terrain.rows)
            for column in range(terrain.columns)
            if terrain.terrain_rows[row][column] == "."
        ]

    @staticmethod
    def _distance(terrain: Terrain, start: tuple[int, int],
                  goal: tuple[int, int]) -> int | None:
        frontier = deque([start])
        distances = {start: 0}
        while frontier:
            row, column = frontier.popleft()
            if (row, column) == goal:
                return distances[(row, column)]
            for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                neighbor = (row + dr, column + dc)
                if terrain.is_traversable(Position(*neighbor)) and neighbor not in distances:
                    distances[neighbor] = distances[(row, column)] + 1
                    frontier.append(neighbor)
        return None

    def _alternate_path(self, terrain: Terrain,
                        start: tuple[int, int], exit: tuple[int, int]) -> bool:
        graph = {
            (row, column): [
                (row + dr, column + dc)
                for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1))
                if terrain.is_traversable(Position(row + dr, column + dc))
            ]
            for row in range(terrain.rows)
            for column in range(terrain.columns)
            if terrain.terrain_rows[row][column] == "."
        }
        if start not in graph or exit not in graph:
            return False
        paths = []
        pending = [(start, (start,))]
        while pending and len(paths) < 2:
            cell, path = pending.pop()
            if cell == exit:
                paths.append(path)
                continue
            for neighbor in graph[cell]:
                if neighbor not in path:
                    pending.append((neighbor, path + (neighbor,)))
        return len(paths) >= 2

    def generate_level(self, specification: LevelSpecification, seed: int) -> LevelDefinition:
        if type(specification) is not LevelSpecification:
            raise GenerationFailure("INVALID_SPECIFICATION")
        if type(seed) is not int or not 0 <= seed <= 2**31 - 1:
            raise GenerationFailure("INVALID_SEED")

        terrain = self._terrain_generator.generate_terrain(specification.terrain_spec, seed)
        if type(terrain) is not Terrain:
            raise GenerationFailure("INVALID_TERRAIN")

        rng = Random(seed)
        opens = self._open_cells(terrain)
        rng.shuffle(opens)
        if len(opens) < 2:
            raise GenerationFailure("INSUFFICIENT_OPEN_TILES")

        topology = specification.terrain_spec.topology
        endpoint_options = opens
        if topology in (TerrainTopology.STRAIGHT_PATH, TerrainTopology.BENT_PATH):
            endpoint_options = []
            for row, column in opens:
                degree = sum(
                    terrain.is_traversable(Position(row + dr, column + dc))
                    for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1))
                )
                if degree == 1:
                    endpoint_options.append((row, column))

        start = None
        exit_position = None
        rng.shuffle(endpoint_options)
        for start_candidate in endpoint_options:
            for exit_candidate in endpoint_options:
                if start_candidate == exit_candidate:
                    continue
                distance = self._distance(terrain, start_candidate, exit_candidate)
                if distance is None:
                    continue
                if not specification.min_route_moves <= distance <= specification.max_route_moves:
                    continue
                if specification.require_alternate_path and not self._alternate_path(
                        terrain, start_candidate, exit_candidate):
                    continue
                start, exit_position = start_candidate, exit_candidate
                break
            if start is not None:
                break
        if start is None:
            raise GenerationFailure("NO_VALID_ENDPOINTS")

        character = to_character_definition(Character(specification.agent_id))

        available = [
            cell for cell in opens
            if cell != start
            and (specification.allow_entities_on_endpoints
                 or cell != exit_position)
        ]
        rng.shuffle(available)

        enemies = []
        enemy_positions = []
        for index in range(specification.enemy_count):
            if not available:
                raise GenerationFailure("INSUFFICIENT_ENTITY_POSITIONS")
            position = available[0] if specification.allow_entity_overlap else available.pop()
            if not specification.allow_entities_on_endpoints and position == start:
                continue
            if position == start:
                continue
            enemy_positions.append(position)
            penalty = rng.randint(specification.enemy_penalty_min,
                                  specification.enemy_penalty_max)
            enemy = Enemy(
                f"enemy-{index}",
                Position(position[0], position[1]),
                penalty,
            )
            enemies.append(to_enemy_definition(enemy))
            if not specification.allow_entity_overlap:
                available = [cell for cell in available if cell != position]

        artifacts = []
        artifact_positions = set()
        for index in range(specification.artifact_count):
            eligible = available
            if not eligible:
                raise GenerationFailure("INSUFFICIENT_ENTITY_POSITIONS")
            position = eligible[0] if specification.allow_entity_overlap else eligible.pop()
            artifact_positions.add(position)
            value = rng.randint(specification.artifact_value_min,
                                specification.artifact_value_max)
            artifact = Artifact(
                f"artifact-{index}",
                Position(position[0], position[1]),
                value,
            )
            artifacts.append(to_artifact_definition(artifact))
            if not specification.allow_entity_overlap:
                available = [cell for cell in available if cell != position]

        level = LevelDefinition(
            level_id=specification.level_id,
            profile_id=specification.profile_id,
            seed=seed,
            terrain=terrain,
            start=Position(*start),
            exit=Position(*exit_position),
            character=character,
            artifacts=tuple(artifacts),
            enemies=tuple(enemies),
            patrols=(),
        )
        return level
