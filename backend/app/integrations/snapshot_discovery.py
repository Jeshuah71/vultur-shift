"""Bounded read-only capture of selected environment-defaul feature states."""

from typing import Literal

import httpx
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from app.config import Settings
from app.integrations.feature_models import UpstreamFeatureState
from app.integrations.flagsmith import _get_json
from app.snapshot_models import FeatureSnapshot, SnapshotValue
from app.state_generator import MAX_FLAG_ID, BooleanStateSpace

MAX_CAPTURE_PAGES = 10
MAX_FEATURES_PER_PAGE = 100
MAX_SCANNED_FEATURES = 1000

class SnapshotDiscoveryError(Exception):
    """Fixed errors without upstream bodies or original configuration values."""

    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


class _CapturePage(BaseModel):
    model_config = ConfigDict(
        strict=True,
        extra="ignore",
        hide_input_in_errors=True,
    )

    count: int = Field(ge=0, le=MAX_SCANNED_FEATURES)
    results: list[dict] = Field(max_length=MAX_FEATURES_PER_PAGE)
    next: str | None = Field(
        default=None,
        min_length=1,
        exclude=True,
        repr=False,
    )


class _CaptureState(UpstreamFeatureState):
    id: int = Field(gt=0, le=MAX_FLAG_ID)

    # Require explicit scope information for recovery data.
    # Missing information must not silently become "no override".
    identity: int | None
    feature_segment: int | None


class _CaptureFeature(BaseModel):
    model_config = ConfigDict(
        strict=True,
        extra="ignore",
        hide_input_in_errors=True,
    )

    id: int = Field(gt=0, le=MAX_FLAG_ID)
    project: int = Field(gt=0, le=MAX_FLAG_ID)
    feature_type: Literal["STANDARD", "MULTIVARIATE"] = Field(alias="type")
    environment_feature_state: _CaptureState | None = Field(repr=False)


def read_snapshot_features(
    settings: Settings,
    project_id: int,
    environment_id: int,
    feature_ids: tuple[int, ...],
    *,
    transport: httpx.BaseTransport | None = None,
) -> tuple[FeatureSnapshot, ...]:
    """Capture selected defaults without modifying or authorizing anything."""

    for identifier in (project_id, environment_id):
        if type(identifier) is not int or not 1 <= identifier <= MAX_FLAG_ID:
            raise SnapshotDiscoveryError("invalid_snapshot_selection")

    try:
        # Reuse F05's bounded, unique, positive selected-ID contract.
        selected = BooleanStateSpace(feature_ids).flag_ids
    except ValueError:
        raise SnapshotDiscoveryError("invalid_snapshot_selection") from None

    if not selected:
        raise SnapshotDiscoveryError("invalid_snapshot_selection")

    wanted = set(selected)
    seen: set[int] = set()
    captured: dict[int, FeatureSnapshot] = {}

    value_kinds = {
        str: "string",
        int: "integer",
        bool: "boolean",
        type(None): "null",
    }

    for page_number in range(1, MAX_CAPTURE_PAGES + 1):
        payload = _get_json(
            settings,
            f"/api/v1/projects/{project_id}/features/",
            params={"environment": environment_id, "page": page_number},
            transport=transport,
        )

        try:
            page = _CapturePage.model_validate(payload)
        except ValidationError:
            raise SnapshotDiscoveryError("invalid_snapshot_response") from None

        if len(page.results) > page.count:
            raise SnapshotDiscoveryError("invalid_snapshot_response")
        if not page.results and page.next is not None:
            raise SnapshotDiscoveryError("invalid_snapshot_response")

        for item in page.results:
            identifier = item.get("id")
            if (
                type(identifier) is not int
                or not 1 <= identifier <= MAX_FLAG_ID
                or type(item.get("project")) is not int
                or item["project"] != project_id
                or identifier in seen
            ):
                raise SnapshotDiscoveryError("invalid_snapshot_response")

            seen.add(identifier)
            if len(seen) > MAX_SCANNED_FEATURES:
                raise SnapshotDiscoveryError("snapshot_scan_limit_exceeded")

            if identifier not in wanted:
                continue

            try:
                feature = _CaptureFeature.model_validate(item)
            except ValidationError:
                raise SnapshotDiscoveryError("incomplete_snapshot_state") from None

            if feature.feature_type != "STANDARD":
                raise SnapshotDiscoveryError("unsupported_snapshot_capability")

            state = feature.environment_feature_state
            if state is None:
                raise SnapshotDiscoveryError("incomplete_snapshot_state")
            if (
                state.environment != environment_id
                or state.identity is not None
                or state.feature_segment is not None
            ):
                raise SnapshotDiscoveryError("snapshot_scope_mismatch")

            try:
                captured[identifier] = FeatureSnapshot(
                    feature_id=identifier,
                    feature_state_id=state.id,
                    enabled=state.enabled,
                    remote_value=SnapshotValue(
                        kind=value_kinds[type(state.feature_state_value)],
                        value=state.feature_state_value,
                    ),
                )
            except (KeyError, ValidationError):
                raise SnapshotDiscoveryError("unsupported_snapshot_value") from None

        if wanted.issubset(captured):
            # Stable selected-ID ordering, independent of upstream result order.
            return tuple(captured[identifier] for identifier in selected)

        if page.next is None:
            raise SnapshotDiscoveryError("selected_features_not_found")

        # Never follow upstream URLs. Request only the next numbered page
        # using the same verified endpoint and explicit environment selector.

    raise SnapshotDiscoveryError("snapshot_scan_limit_exceeded")

