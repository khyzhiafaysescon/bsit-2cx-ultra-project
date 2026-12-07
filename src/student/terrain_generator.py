"""Generate canonical terrain deterministically from specification and seed."""
from random import Random

from src.api import GenerationFailure, Position, Terrain, TerrainGenerationSpec, TerrainTopology


class TerrainGenerator:
    """Keep state local; identical inputs must also agree across fresh instances."""

    def __init__(self) -> None:
        pass

    def _random(self, seed: int) -> Random:
        return Random(seed)

    @staticmethod
    def _grid(rows: int, columns: int, opens: set[tuple[int, int]]) -> Terrain:
        terrain_rows = tuple(
            "".join("." if (row, column) in opens else "#" for column in range(columns))
            for row in range(rows)
        )
        return Terrain(terrain_rows)

    def _grow(self, rows: int, columns: int, count: int, rng: Random,
              require_branch: bool = False) -> set[tuple[int, int]] | None:
        area = rows * columns
        if count < 0 or count > area:
            return None
        if count == 0:
            return set()

        starts = [(row, column) for row in range(rows) for column in range(columns)]
        rng.shuffle(starts)
        deltas = ((-1, 0), (1, 0), (0, -1), (0, 1))

        if require_branch:
            if rows * columns < 4:
                return None
            center_options = [
                (row, column) for row, column in starts
                if sum(0 <= row + dr < rows and 0 <= column + dc < columns
                       for dr, dc in deltas) >= 3
            ]
            if not center_options:
                return None
            center = center_options[0]
            row, column = center
            neighbors = [
                (row + dr, column + dc) for dr, dc in deltas
                if 0 <= row + dr < rows and 0 <= column + dc < columns
            ]
            rng.shuffle(neighbors)
            opens = {center, *neighbors[:3]}
            if len(opens) > count:
                return None
        else:
            opens = {starts[0]}

        while len(opens) < count:
            candidates = []
            for row, column in opens:
                for dr, dc in deltas:
                    candidate = (row + dr, column + dc)
                    if (0 <= candidate[0] < rows and 0 <= candidate[1] < columns
                            and candidate not in opens):
                        neighbors = sum(neighbor in opens for neighbor in (
                            (candidate[0] - 1, candidate[1]),
                            (candidate[0] + 1, candidate[1]),
                            (candidate[0], candidate[1] - 1),
                            (candidate[0], candidate[1] + 1),
                        ))
                        if neighbors == 1:
                            candidates.append(candidate)
            if not candidates:
                return None
            candidate = rng.choice(list(dict.fromkeys(candidates)))
            opens.add(candidate)
        return opens

    def _bent_path(self, rows: int, columns: int, count: int, rng: Random,
                   ) -> set[tuple[int, int]] | None:
        deltas = ((-1, 0), (1, 0), (0, -1), (0, 1))
        options = []
        for horizontal in range(2, count):
            vertical = count - horizontal + 1
            if vertical < 2:
                continue
            if horizontal <= columns and vertical <= rows:
                options.append(("east-south", horizontal, vertical))
            if vertical <= columns and horizontal <= rows:
                options.append(("south-east", horizontal, vertical))
        rng.shuffle(options)

        for kind, horizontal, vertical in options:
            for origin_row in range(rows):
                for origin_column in range(columns):
                    opens = set()
                    if kind == "east-south":
                        if origin_column + horizontal > columns or origin_row + vertical > rows:
                            continue
                        opens.update((origin_row, origin_column + offset)
                                     for offset in range(horizontal))
                        opens.update((origin_row + offset, origin_column + horizontal - 1)
                                     for offset in range(1, vertical))
                    else:
                        if origin_row + horizontal > rows or origin_column + vertical > columns:
                            continue
                        opens.update((origin_row + offset, origin_column)
                                     for offset in range(horizontal))
                        opens.update((origin_row + horizontal - 1, origin_column + offset)
                                     for offset in range(1, vertical))
                    if len(opens) == count:
                        return opens

        # Deterministic backtracking fallback for compact or unusual dimensions.
        for start_row in range(rows):
            for start_column in range(columns):
                path = [(start_row, start_column)]
                visited = {(start_row, start_column)}

                def search() -> list[tuple[int, int]] | None:
                    if len(path) == count:
                        return list(path)
                    row, column = path[-1]
                    neighbors = [(row + dr, column + dc) for dr, dc in deltas
                                 if 0 <= row + dr < rows and 0 <= column + dc < columns]
                    rng.shuffle(neighbors)
                    for neighbor in neighbors:
                        if neighbor not in visited:
                            visited.add(neighbor)
                            path.append(neighbor)
                            result = search()
                            if result is not None:
                                return result
                            path.pop()
                            visited.remove(neighbor)
                    return None

                found = search()
                if found is not None:
                    return set(found)
        return None

    def generate_terrain(self, specification: TerrainGenerationSpec, seed: int) -> Terrain:
        if type(specification) is not TerrainGenerationSpec:
            raise GenerationFailure("INVALID_SPECIFICATION")
        if type(seed) is not int or not 0 <= seed <= 2**31 - 1:
            raise GenerationFailure("INVALID_SEED")

        rng = self._random(seed)
        rows, columns = specification.rows, specification.columns
        count = rng.randint(specification.min_open_tiles, specification.max_open_tiles)
        opens = None

        if specification.topology is TerrainTopology.STRAIGHT_PATH:
            possible = []
            if columns >= count:
                possible.append(("horizontal", count))
            if rows >= count:
                possible.append(("vertical", count))
            if not possible:
                raise GenerationFailure("TOPOLOGY_MISMATCH")
            axis = possible[rng.randrange(len(possible))]
            if axis[0] == "horizontal":
                row = rng.randrange(rows)
                start = rng.randrange(columns - count + 1)
                opens = {(row, start + offset) for offset in range(count)}
            else:
                column = rng.randrange(columns)
                start = rng.randrange(rows - count + 1)
                opens = {(start + offset, column) for offset in range(count)}

        elif specification.topology is TerrainTopology.BENT_PATH:
            opens = self._bent_path(rows, columns, count, rng)

        elif specification.topology is TerrainTopology.BRANCHING_TREE:
            opens = self._grow(rows, columns, count, rng, require_branch=True)

        else:
            opens = self._grow(rows, columns, count, rng)

        if opens is None:
            raise GenerationFailure("NO_VALID_TERRAIN")
        return self._grid(rows, columns, opens)
