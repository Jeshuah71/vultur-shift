"""Bounded passive JSON/Markdown release plans; never execute changes."""

import json
from typing import Literal

from app.experiment_models import evidence_fingerprint
from app.release_planning import MAX_PLAN_BYTES, ReleasePath
from app.safety_models import EnvironmentScope


def render_release_plan(
    path: ReleasePath,
    format: Literal["json", "markdown"] = "json",
    *,
    environment: EnvironmentScope | None = None,
) -> str:
    path = ReleasePath.model_validate(path)
    scope = None
    if environment is not None:
        scope = EnvironmentScope.model_validate(
            environment.model_dump(warnings="error")
        )
        if (
            evidence_fingerprint(scope.model_dump(mode="json"))
            != path.scope_fingerprint
        ):
            raise ValueError("Export environment does not match recorded scope")
    if format == "json":
        result = json.dumps(
            {
                "plan": path.model_dump(mode="json"),
                "environment": scope.model_dump(mode="json") if scope else None,
                "environment_resolved": scope is not None,
            },
            sort_keys=True,
            indent=2,
            ensure_ascii=True,
            allow_nan=False,
        )
    elif format == "markdown":
        cohort = path.cohort.model_dump_json() if path.cohort else "unavailable"
        lines = [
            "# Vultur Shift release plan",
            "",
            f"Status: **{path.status}**",
            "",
            f"Plan: `{path.plan_id}`",
            f"Target registration: `{path.target_id}`",
            f"Recorded environment scope fingerprint: `{path.scope_fingerprint}`",
            f"Cohort: `{cohort}`",
            f"Initial configuration: `{path.initial_state_id}`",
            f"Target configuration: `{path.target_state_id}`",
            "",
            f"Fresh validation experiment: `{path.validation_experiment_id}`",
            "",
            "This is a passive evidence export. "
            "It does not authorize or execute configuration changes.",
            "",
            "## Ordered changes",
            "",
            "| Step | Flag | Expected | Desired | Evidence |",
            "|---|---|---|---|---|",
        ]
        for index, step in enumerate(path.steps, 1):
            lines.append(
                f"| {index} | {step.flag_id} | {str(step.previous_value).lower()} | "
                f"{str(step.new_value).lower()} | "
                f"{', '.join(str(i) for i in step.evidence_ids)} |"
            )
        if not path.steps:
            lines.extend(["", "No ordered changes are available in this result."])
        lines.extend(["", "## Environment", ""])
        if scope:
            lines.extend(
                [
                    f"Instance: `{scope.instance_id}`",
                    f"Instance URL: `{scope.instance_url}`",
                    f"Project: `{scope.project_id}`",
                    f"Environment: `{scope.environment_id}`",
                ]
            )
        else:
            lines.append(
                "Exact environment is unresolved; "
                "operator resolution is required before any use."
            )
        lines.extend(
            [
                "",
                "## Evidence",
                "",
                *[f"- `{identifier}`" for identifier in path.evidence_ids],
            ]
        )
        for heading, values in (
            ("Assumptions", path.assumptions),
            ("Limitations", path.limitations),
            ("Prerequisites", path.prerequisites),
            ("Recovery", path.recovery_considerations),
        ):
            lines.extend(["", f"## {heading}", "", *[f"- {value}" for value in values]])
        result = "\n".join(lines) + "\n"
    else:
        raise ValueError("Unsupported release export format")
    if len(result.encode("utf-8")) > MAX_PLAN_BYTES:
        raise ValueError("Release export exceeds byte budget")
    return result
