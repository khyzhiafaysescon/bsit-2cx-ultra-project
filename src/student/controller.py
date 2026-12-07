
from src.api import Position, WorldAction, WorldActionType, WorldSnapshot

# (row change, column change) for each cardinal move.
_MOVES = (("MOVE_NORTH", -1, 0), ("MOVE_SOUTH", 1, 0), ("MOVE_WEST", 0, -1), ("MOVE_EAST", 0, 1))
# The guide shows 5 points lost per extra cost unit; used to judge detours.
_POINTS_PER_COST = 5


def _action(name, target_id=None):
    kind = getattr(WorldActionType, name)
    return WorldAction(kind, target_id=target_id)  # target_id is keyword-only


class AgentController:
    """A new controller is constructed for each run; arrival still needs EXIT."""

    def __init__(self) -> None:
        pass  # decisions come from each fresh snapshot; no memory is needed

    def _route(self, terrain, start, goal, enemies, blocked=None):
        """Cheapest route start->goal as a list of (cell, enemy_or_None) steps."""
        blocked = set(blocked or ())
        dist = {start: 0}
        prev = {}
        heap = [(0, start)]  # plain list; the cheapest entry is picked with min()
        while heap:
            cost, cell = min(heap)
            heap.remove((cost, cell))
            if cell == goal:
                break
            if cost > dist.get(cell, cost):
                continue
            for _, dr, dc in _MOVES:
                nxt = (cell[0] + dr, cell[1] + dc)
                if not terrain.is_traversable(Position(*nxt)):
                    continue
                if nxt in blocked:
                    continue
                enemy = enemies.get(nxt)
                step = 1 if enemy is None else 2 + enemy.encounter_penalty
                if cost + step < dist.get(nxt, float("inf")):
                    dist[nxt] = cost + step
                    prev[nxt] = cell
                    heap.append((cost + step, nxt))
        if goal not in dist:
            return None, None
        path, cell = [], goal
        while cell != start:
            path.append(cell)
            cell = prev[cell]
        path.reverse()
        return path, dist[goal]

    def choose_action(self, state: WorldSnapshot, agent_id: str) -> WorldAction:
        level = state.level
        terrain = level.terrain
        here = (state.agent_position.row, state.agent_position.column)
        exit_cell = (level.exit.row, level.exit.column)

        collected = set(state.collected_artifact_ids)
        defeated = set(state.defeated_enemy_ids)
        enemies = {(e.position.row, e.position.column): e
                   for e in level.enemies if e.enemy_id not in defeated}
        patrol_ids = {patrol.enemy_id for patrol in level.patrols}
        enemies = {cell: enemy for cell, enemy in enemies.items()
                   if enemy.enemy_id not in patrol_ids}
        blocked = set()
        for observation in state.enemy_observations:
            if (observation.enemy_id not in defeated
                    and observation.position is not None):
                cell = (observation.position.row, observation.position.column)
                if observation.enemy_id in patrol_ids:
                    blocked.add(cell)
                    patrol = next((item for item in level.patrols
                                   if item.enemy_id == observation.enemy_id), None)
                    if patrol is not None and observation.phase is not None:
                        next_phase = (observation.phase + 1) % patrol.period
                        next_position = patrol.positions[next_phase]
                        blocked.add((next_position.row, next_position.column))
                if observation.enemy_id in defeated:
                    enemies.pop(cell, None)

        # Collect every artifact on the current tile, regardless of its value.
        for art in level.artifacts:
            if (art.artifact_id not in collected
                    and (art.position.row, art.position.column) == here):
                return _action("COLLECT", art.artifact_id)

        uncollected = [art for art in level.artifacts
                       if art.artifact_id not in collected]

        # Visit every remaining artifact before considering EXIT.
        target = exit_cell if not uncollected else None
        target_cost = float("inf")
        for art in uncollected:
            cell = (art.position.row, art.position.column)
            _, route_cost = self._route(terrain, here, cell, enemies, blocked)
            if route_cost is not None and route_cost < target_cost:
                target = cell
                target_cost = route_cost

        if target is None:
            if all(art.artifact_id in collected for art in level.artifacts):
                if here == exit_cell:
                    return _action("EXIT")
                target = exit_cell
            else:
                return _action("WAIT")

        if here == exit_cell and not uncollected:
            return _action("EXIT")

        path, _ = self._route(terrain, here, target, enemies, blocked)
        if not path:
            return _action("WAIT")
        nxt = path[0]
        enemy = enemies.get(nxt)
        if enemy is not None:
            return _action("ENGAGE", enemy.enemy_id)
        for name, dr, dc in _MOVES:
            if (here[0] + dr, here[1] + dc) == nxt:
                return _action(name)

        # No route or cardinal move was available; leave patrol timing to WAIT.
        return _action("WAIT")