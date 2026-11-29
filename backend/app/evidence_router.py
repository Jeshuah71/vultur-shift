"""Bounded artifact discovery and explicit integration readiness; no execution."""

from contextlib import closing
from importlib.metadata import PackageNotFoundError, version
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Query, Request

from app.experiment_manifests import IntelligenceError
from app.experiment_router import _lab
from app.intelligence_router import _error

router = APIRouter(prefix="/api/evidence", tags=["Evidence discovery"])
ArtifactKind = Literal[
    "replay", "minimization", "release_plan", "remote_config", "consistency"
]


@router.get("/readiness")
def readiness():
    try:
        installed = version("flagsmith")
    except PackageNotFoundError:
        installed = None
    return {
        "execution_mode": "controlled",
        "live_writes_authorized": False,
        "live_cas": "not_verified_unsupported_in_inspected_standard_update_path",
        "automatic_restart_rebinding": False,
        "python_sdk_installed_version": installed,
        "sdk_identity_remote_evaluation": "may_persist_identity_traits_not_read_only",
        "sdk_live_verification": "not_performed",
        "segment_and_multivariate_live_verification": "not_performed",
    }


@router.get("/artifacts")
def artifacts(
    request: Request,
    kind: ArtifactKind,
    limit: int = Query(default=20, ge=1, le=50),
    after: UUID | None = None,
):
    lab = _lab(request)
    if after is not None and after.int == 0:
        return _error(ValueError())
    try:
        with closing(lab.snapshots._connect()) as db:
            rows = db.execute(
                "SELECT record_id FROM intelligence_artifacts_v1 WHERE kind=? "
                "AND record_id>? ORDER BY record_id LIMIT ?",
                (kind, str(after) if after else "", limit + 1),
            ).fetchall()
        # Index contains IDs only, never private enrollment, declarations or data.
        identifiers = [str(UUID(row[0])) for row in rows[:limit]]
        return {
            "kind": kind,
            "identifiers": identifiers,
            "next_after": identifiers[-1] if len(rows) > limit else None,
        }
    except Exception:
        _error(IntelligenceError("intelligence_unavailable"))
