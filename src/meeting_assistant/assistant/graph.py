"""A small workflow graph: named nodes, edges with conditions, exactly one edge must apply after each node."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

from meeting_assistant.assistant.state import MeetingState

Node = Callable[[MeetingState, object], MeetingState]
Condition = Callable[[MeetingState], bool]


@dataclass(frozen=True)
class Edge:
    source: str
    target: str
    label: str
    when: Condition


class GraphRoutingError(RuntimeError):
    pass


class WorkflowGraph:
    def __init__(self, nodes: dict[str, Node], edges: list[Edge], terminal: set[str]):
        self.nodes, self.edges, self.terminal = nodes, edges, terminal

    def run(self, start: str, state: MeetingState, runtime, max_steps: int) -> MeetingState:
        current = start
        for _ in range(max_steps):
            if current not in self.nodes:
                raise GraphRoutingError(f"Étape inconnue : {current}")
            state.visited_nodes.append(current)
            runtime.tracer.record("node_started", node=current, chunk=state.current_chunk)
            state = self.nodes[current](state, runtime)
            runtime.tracer.record("node_finished", node=current, status=state.status, error=state.error or None)
            runtime.checkpoint(state)
            if current in self.terminal:
                return state
            selected = [e for e in self.edges if e.source == current and e.when(state)]
            if len(selected) != 1:
                raise GraphRoutingError(f"L'étape {current} a {len(selected)} suites possibles au lieu d'une")
            edge = selected[0]
            transition = {"from": edge.source, "to": edge.target, "condition": edge.label}
            state.transitions.append(transition)
            runtime.tracer.record("transition", **transition)
            current = edge.target
        raise GraphRoutingError(f"Plus de {max_steps} étapes : arrêt de sécurité")
