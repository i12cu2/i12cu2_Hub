"""Dijkstra route planner over converter edges.

Translated/adapted from Filee.Core.Conversion.RoutePlanner. Given a source
format and a target format, find the cheapest chain of converter edges
(at most ``max_hops``), preferring lower-cost edges. ``direct_only`` edges
are only allowed as the single hop of a route.
"""
from __future__ import annotations

import heapq
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

from .errors import UnsupportedConversion
from .registry import ConversionEdge, registry


@dataclass
class RouteStep:
    source: str
    target: str
    cost: int

    def __str__(self) -> str:
        return f"{self.source}->{self.target}"


class RoutePlanner:
    """Finds conversion routes through registered converter edges."""

    def __init__(self, max_hops: int = 4):
        self.max_hops = max_hops

    def _normalize(self, fmt: str) -> str:
        f = registry.get(fmt)
        return f.id if f else fmt.lower().lstrip(".")

    def plan(self, source: str, target: str) -> List[RouteStep]:
        # Ensure converters (and their edges) are registered before planning.
        from .pipeline import _all_converters  # noqa: F401
        _all_converters()
        src, dst = self._normalize(source), self._normalize(target)
        if src == dst:
            return []

        # Dijkstra over (format, hops); edges carry a cost.
        best: Dict[Tuple[str, int], int] = {}
        # heap items: (total_cost, hops, format, path)
        heap: List[Tuple[int, int, str, Tuple[RouteStep, ...]]] = [(0, 0, src, ())]
        goal: Optional[Tuple[RouteStep, ...]] = None

        while heap:
            cost, hops, node, path = heapq.heappop(heap)
            if best.get((node, hops), 1 << 30) < cost:
                continue
            if node == dst:
                goal = path
                break
            if hops >= self.max_hops:
                continue
            for edge in registry.edges_from(node):
                # A direct_only edge may not be followed by any further hop.
                if edge.direct_only and hops + 1 < self.max_hops and edge.target != dst:
                    continue
                if edge.target in (s.target for s in path):  # avoid cycles
                    continue
                new_cost = cost + edge.cost
                key = (edge.target, hops + 1)
                if new_cost < best.get(key, 1 << 30):
                    best[key] = new_cost
                    new_path = path + (RouteStep(edge.source, edge.target, edge.cost),)
                    heapq.heappush(heap, (new_cost, hops + 1, edge.target, new_path))

        if goal is None:
            raise UnsupportedConversion(f"No route from '{source}' to '{target}'")
        return list(goal)

    def try_plan(self, source: str, target: str) -> Optional[List[RouteStep]]:
        try:
            return self.plan(source, target)
        except UnsupportedConversion:
            return None
