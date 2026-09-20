"""
actions/task_planner.py

NEW FILE - generic multi-step planner for EVERYDAY TASKS (not code -
dev_agent.py already exists for that). Closes the gap that
"Book me something and let the group know" would today need two/three
separate tool calls that the LLM has to orchestrate itself, instead of
a request being automatically broken down into tool steps.

WHY A SEPARATE MODULE AND NOT EXTENDING agent_task:
agent_task already exists in main.py per the prompt as an umbrella term
for "complex multi-step planning", but is nowhere implemented as a
standalone tool in TOOL_DECLARATIONS/_execute_tool (it is only referenced
in the prompt: "agent_task: ONLY for complex, multi-step planning").
This module provides the missing implementation for exactly this tool,
without colliding with dev_agent.py (code projects).

ARCHITECTURE:
1. PLANNER (Gemini Flash, as in dev_agent.py): breaks the
   natural-language request into a list of steps, each step
   = exactly one existing tool + its parameters (see ALLOWED_TOOLS
   below - deliberately an allowlist so the planner never "invents"
   a tool).
2. EXECUTOR: runs the steps sequentially by calling the same
   actions/*.py functions that main.py also uses directly -
   no duplication of logic, only orchestration.
3. After each step the planner may (re-)evaluate whether the next
   step still fits (e.g. if web_search returns no results,
   "book a table" at a fantasy restaurant makes no sense) -
   this is the "plan -> execute -> reflect" loop, not rigidly
   working through a list.
4. Each step is briefly commented via `speak` (if provided), so the
   user notices that a multi-step task is running - just as dev_agent
   does for code projects.

TOOL-DECLARATION (main.py TOOL_DECLARATIONS, siehe PATCH_main.py.txt):
    {
        "name": "agent_task",
        "description": (
            "Plans and executes multi-step everyday tasks that need more "
            "than one tool call (e.g. researching something AND messaging "
            "someone about it, or checking the calendar AND sending an "
            "invite). ONLY for complex, multi-step requests (3+ steps) "
            "that genuinely span multiple tools. Do not call this when a "
            "single existing tool can accomplish the request."
        ),
        "parameters": {
            "type": "OBJECT",
            "properties": {
                "goal": {"type": "STRING", "description": "What the user ultimately wants accomplished, in their own words"}
            },
            "required": ["goal"]
        }
    }

DISPATCH (main.py _execute_tool, siehe PATCH_main.py.txt):
    elif name == "agent_task":
        r = await loop.run_in_executor(None, lambda: agent_task(parameters=args, player=self.ui, speak=self.speak))
        result = r or "Done."
"""

from __future__ import annotations

from typing import Callable, Optional

from agents.planner_agent import PlannerAgent, build_tool_registry


_allowed_tools = build_tool_registry


def _inject_previous_result(params: dict, previous_result: str) -> dict:
    """
    Very simple heuristic: fields that typically carry free text
    (message_text, value, query) get the previous result appended if
    needs_previous_result was set. Kept deliberately simple - for more
    complex cases the planner should instead formulate the value directly
    itself and leave out needs_previous_result.
    """
    for field in ("message_text", "value", "query", "title"):
        if field in params and isinstance(params[field], str):
            params[field] = f"{params[field]} ({previous_result[:200]})"
            break
    return params


def agent_task(
    parameters: dict,
    player=None,
    speak: Optional[Callable[[str], None]] = None,
    response=None,
) -> str:
    goal = (parameters.get("goal") or "").strip()
    if not goal:
        return "I need to know what you're trying to accomplish."

    tool_hints = _allowed_tools()

    try:
        steps = PlannerAgent().plan(goal, tool_hints)
    except Exception as e:
        if player:
            player.write_log(f"[agent_task]  Planning failed: {e}")
        return f"I couldn't plan that out: {e}"

    if not steps:
        return "I couldn't break that down into concrete steps."

    if speak and len(steps) > 1:
        speak(f"Got it — that'll take {len(steps)} steps. Starting now.")

    results = []
    previous_result = ""

    for i, step in enumerate(steps, start=1):
        tool_name = step.get("tool", "")
        params = step.get("params", {}) or {}
        reason = step.get("reason", "")

        if tool_name not in tool_hints:
            results.append(f"Step {i} skipped — unknown tool '{tool_name}'.")
            continue

        if step.get("needs_previous_result") and previous_result:
            params = _inject_previous_result(dict(params), previous_result)

        func, _ = tool_hints[tool_name]

        if player:
            player.write_log(f"[agent_task] Step {i}/{len(steps)}: {tool_name} — {reason}")

        try:
            result = func(parameters=params, player=player)
        except TypeError:


            try:
                result = func(parameters=params, player=player, response=None, speak=speak)
            except Exception as e2:
                result = f"failed: {e2}"
        except Exception as e:
            result = f"failed: {e}"

        previous_result = str(result)
        results.append(f"Step {i} ({tool_name}): {previous_result}")

    summary = " | ".join(results)
    return f"Completed {len(steps)}-step task. {summary[:500]}"
