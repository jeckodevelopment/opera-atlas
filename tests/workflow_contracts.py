"""Inspect actual catalog module invocations in workflow contract tests.

Expand only executable profile calls, preserving their indentation and order;
this avoids requiring the production YAML to duplicate the shared plan.
"""
import re
from scripts.catalog_finalize import commands_for


def expand_catalog_commands(workflow: str) -> str:
    def expand(match):
        indent, profile = match.groups()
        return "\n".join(
            indent + "python -m " + " ".join(command)
            for command in commands_for(profile)
        )

    return re.sub(
        r"(?m)^( +)python -m scripts\.catalog_finalize --profile ([a-z-]+)$",
        expand, workflow,
    )
