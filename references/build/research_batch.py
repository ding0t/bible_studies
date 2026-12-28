#!/usr/bin/env python3
"""Run many reference lookups in one call, over shared connections, with a deadline.

Why this exists
---------------
A single exegesis step is a dozen lookups: the verse in three translations, the interlinear, the
cross-references, the variants, the TWOT roots, the study notes. Issued one MCP call at a time
that is a dozen round trips, and -- worse -- a dozen `connect()` calls. On the SMB-mounted
study-notes.db, opening the connection is a large share of the cost of a fast indexed query, so
the per-call overhead dominates the actual work.

This module runs the same lookups against **one connection per database per batch**, and returns
results keyed by the caller's own ids.

Three properties matter more than the speed
-------------------------------------------
1. **Partial success is a first-class outcome.** One unreachable source must never fail the
   batch. The failure this repo has already lived through is an agent treating an unavailable
   source as a reason to fall back on recalled verse text; a batch that fails whole would create
   exactly that pressure. Every request carries its own `status`.

2. **A deadline that can actually interrupt.** `budget_seconds` is enforced with a SQLite progress
   handler, so a query that is genuinely slow is abandoned and reported as `timed_out` rather than
   hanging the call. "Slow" must be distinguishable from "broken" -- conflating them is what
   produced a three-times-repeated claim that a healthy NAS was hung.

3. **No second implementation.** Each request goes through lookup.prepare and lookup.execute, as a
   single MCP tool call and the command line do, so a batch cannot answer differently.
"""
from __future__ import annotations

import json

from lookup import DEFAULT_BUDGET_SECONDS, REGISTRY, Connections, Deadline, execute, prepare, signature
from lookup import Spec  # noqa: F401  (tests register one)

MAX_REQUESTS = 100
_ENVELOPE = ("id", "tool", "name", "args", "arguments")


def _dedupe_key(tool: str, args: dict) -> str:
    return json.dumps([tool, args], sort_keys=True, default=str)


def run_batch(requests: list[dict], budget_seconds: float = DEFAULT_BUDGET_SECONDS) -> dict:
    """Run typed lookups over shared connections.

    Each request is {"id": str, "tool": str, "args": dict}. Returns
    {"results": {id: {...}}, "summary": {...}}, where each result carries a `status` of
    ok | error | unavailable | timed_out | skipped, and `ok` results carry `result`.

    Identical (tool, args) pairs are executed once and the answer shared, so a batch assembled by
    unioning several passages' needs does not pay twice for the overlap.
    """
    if not isinstance(requests, list):
        return {"error": "requests must be a list of {id, tool, args} objects"}
    if len(requests) > MAX_REQUESTS:
        return {"error": f"{len(requests)} requests exceeds the {MAX_REQUESTS} limit"}

    deadline = Deadline(budget_seconds)
    connections = Connections(deadline)
    results: dict[str, dict] = {}
    seen: dict[str, str] = {}  # dedupe key -> id that actually ran it

    try:
        for index, request in enumerate(requests):
            if not isinstance(request, dict):
                results[f"r{index}"] = {"status": "error",
                                        "error": "each request is an object: {id, tool, args}"}
                continue
            rid = str(request.get("id") or f"r{index}")
            tool = str(request.get("tool") or request.get("name")).split("__")[-1]
            args = request.get("args", request.get("arguments"))
            if args is None:  # arguments written beside the tool name instead of under args
                args = {k: v for k, v in request.items() if k not in _ENVELOPE}

            if rid in results:
                results[rid] = {"status": "error", "error": f"duplicate request id {rid!r}"}
                continue
            if tool not in REGISTRY:
                results[rid] = {"status": "error",
                                "error": f"unknown tool {tool!r}",
                                "known_tools": sorted(REGISTRY)}
                continue
            if not isinstance(args, dict):
                results[rid] = {"status": "error", "error": "args must be an object"}
                continue
            try:
                args = prepare(tool, args)
            except ValueError as e:
                results[rid] = {"status": "error", "tool": tool, "error": str(e)}
                continue

            key = _dedupe_key(tool, args)
            if key in seen:
                results[rid] = dict(results[seen[key]]) | {"deduped_from": seen[key]}
                continue
            if deadline.expired:
                results[rid] = {"status": "skipped",
                                "error": f"batch budget of {deadline.budget}s exhausted before "
                                         f"this request ran"}
                continue
            results[rid] = execute(tool, args, connections)
            if results[rid]["status"] == "ok":
                seen[key] = rid
    finally:
        connections.close()

    counts: dict[str, int] = {}
    for record in results.values():
        counts[record["status"]] = counts.get(record["status"], 0) + 1
    return {
        "results": results,
        "summary": {
            "requested": len(requests),
            "executed": len(seen),
            "deduped": sum(1 for r in results.values() if "deduped_from" in r),
            "by_status": counts,
            "elapsed_seconds": round(deadline.budget - deadline.remaining, 3),
            "budget_seconds": deadline.budget,
        },
    }


def known_tools() -> dict[str, str]:
    """Tool name -> which database it reads. For error messages and documentation."""
    return {name: spec.source for name, spec in sorted(REGISTRY.items())}



def described_tools() -> dict[str, str]:
    """Tool name -> the arguments it takes, the optional ones in brackets."""
    return {name: signature(name) for name in REGISTRY}
