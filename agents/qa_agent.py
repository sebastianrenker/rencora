"""
agents/qa_agent.py — QAAgent, generalized from
actions/dev_agent.py::_classify_error/_parse_traceback/_is_rate_limit/
_has_error (part 5 "QA Agent" + part 8 "error detection/self-correction" +
part 13 refactoring plan #7).

The actual fix loop (_fix_files/_run_project/_build_project in
dev_agent.py, which makes LLM calls to repair files) is coding-project-
specific and deliberately stays in dev_agent.py - the piece extracted
here is the generic, reusable part: "what kind of error is this". Per the
architecture review this was already a good, reusable pattern, only
hard-bound to Python tracebacks/coding projects. QAAgent.diagnose() is
deliberately not limited to Python syntax, but recognizes generic error
categories (dependency, syntax, import, runtime) independent of the
calling action - e.g. also usable for a failed browser_control or
web_search step in the PlanningEngine context (part 8), not only for
dev_agent.py.

dev_agent.py stays almost unchanged and still calls these functions
under their old names (_classify_error = QAAgent().diagnose, etc.) -
no behavior change, only the origin of the logic.
"""

from __future__ import annotations

import re
from pathlib import Path


class QAAgent:
    """diagnose() is the generalized form of dev_agent.py::_classify_error
    (no longer limited to Python tracebacks, see the module docstring)."""

    @staticmethod
    def is_rate_limit(error: Exception) -> bool:
        msg = str(error).lower()
        return "429" in msg or "quota" in msg or "resource_exhausted" in msg

    @staticmethod
    def parse_traceback(output: str, project_files: list[str]) -> tuple[str | None, int | None]:
        pattern = re.compile(r'File ["\']([^"\']+\.py)["\'],\s+line\s+(\d+)', re.IGNORECASE)
        matches = pattern.findall(output)

        for raw_path, line_str in reversed(matches):
            raw_name = Path(raw_path).name
            for pf in project_files:
                if Path(pf).name == raw_name or pf == raw_path or raw_path.endswith(pf):
                    return pf, int(line_str)

        return None, None

    @staticmethod
    def diagnose(output: str) -> str:
        """Generalized error classification (formerly _classify_error).
        Purely text-based pattern matching, independent of whether output
        comes from a Python traceback, a failed tool output, or another
        action error."""
        low = output.lower()

        if any(x in low for x in ("no module named", "modulenotfounderror", "importerror")):
            return "dependency_error"

        if "syntaxerror" in low or "invalid syntax" in low:
            return "syntax_error"

        if "cannot import" in low or "importerror" in low:
            return "import_error"

        if any(x in low for x in (
            "traceback", "exception", "error:", "nameerror", "typeerror",
            "attributeerror", "valueerror", "keyerror", "indexerror",
            "zerodivisionerror", "filenotfounderror", "permissionerror",
        )):
            return "runtime_error"

        return "none"

    def has_error(self, output: str, run_command: str) -> bool:
        low = output.lower()

        if "timed out" in low:
            return False
        if not output.strip():
            return False

        return self.diagnose(output) != "none"
