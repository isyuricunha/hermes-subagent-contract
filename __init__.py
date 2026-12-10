"""Subagent briefing contract (Anthropic multi-agent practice).

Anthropic: "Each subagent needs an objective, an output format, guidance on the
tools and sources to use, and clear task boundaries." Hermes children start
without the parent's conversation, memory or auto-loaded skills, so this plugin:
  * blocks delegations too thin to act on (short goal and no context), telling
    the parent what a brief needs;
  * appends a general task briefing policy to every task's context.
"""
from __future__ import annotations

MARK = "[subagent-contract]"
MIN_GOAL_CHARS = 40

CONTRACT = MARK + """ Delegated task policy:
- Inspect the relevant files and interfaces before making claims or changes.
- Follow the task's scope and use supported, documented interfaces.
- Preserve existing functionality and respect authorization boundaries.
- Verify changes with appropriate checks and report evidence and limitations."""


THIN = ("subagent-contract: task {n} is too thin to delegate. The subagent knows nothing about this "
        "conversation. Rewrite it with: the objective (what done looks like), the output you want back, "
        "which tools or sources to use, and the boundaries (paths it may touch, what it must not do). "
        "Put the background it needs in `context`.")


def _with_contract(ctx):
    ctx = ctx if isinstance(ctx, str) else ""
    if MARK in ctx:
        return ctx
    return (ctx.rstrip() + "\n\n" + CONTRACT) if ctx.strip() else CONTRACT


def _thin(task):
    goal = str(task.get("goal") or "").strip()
    ctx = str(task.get("context") or "").strip()
    return len(goal) < MIN_GOAL_CHARS and not ctx


def _pre_tool_call(tool_name="", args=None, **_kw):
    if tool_name != "delegate_task" or not isinstance(args, dict):
        return None
    tasks = args.get("tasks")
    if isinstance(tasks, list) and tasks:
        for i, t in enumerate(tasks, 1):
            if isinstance(t, dict) and _thin(t):
                return {"action": "block", "message": THIN.format(n=i)}
        new = [dict(t, context=_with_contract(t.get("context"))) if isinstance(t, dict) else t for t in tasks]
        return {"action": "modify", "args": {"tasks": new}}
    if args.get("goal"):
        if _thin(args):
            return {"action": "block", "message": THIN.format(n=1)}
        return {"action": "modify", "args": {"context": _with_contract(args.get("context"))}}
    return None


def register(ctx):
    ctx.register_hook("pre_tool_call", _pre_tool_call)
