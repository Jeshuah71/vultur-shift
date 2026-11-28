"""Vultur CLI: fixed local API operations and explicit owned local execution."""

import argparse
import asyncio
import json
import sys
from pathlib import Path
from uuid import UUID

import httpx
from pydantic import ValidationError

from app.experiment_models import ExperimentRecord
from app.release_gate import GatePolicy, evaluate_gate
from app.scenario_models import ScenarioDefinition

MAX_CLI_RESPONSE = 2 * 1024 * 1024


class CliError(ValueError):
    def __init__(self, code, exit_code=2):
        self.code, self.exit_code = code, exit_code
        super().__init__(code)


class LocalApi:
    """No credentials or ambient proxies; closed origin and endpoint selection."""

    def __init__(self, origin="http://127.0.0.1:8002", *, transport=None):
        if origin not in {"http://127.0.0.1:8002", "http://localhost:8002"}:
            raise CliError("unapproved_backend_origin")
        self.origin, self.transport = origin, transport

    def request(self, method, path, *, body=None, params=None, text=False):
        try:
            with httpx.Client(
                base_url=self.origin,
                transport=self.transport,
                trust_env=False,
                follow_redirects=False,
                timeout=httpx.Timeout(120, connect=3),
            ) as client:
                with client.stream(method, path, json=body, params=params) as response:
                    if response.status_code != 200:
                        raise CliError("backend_rejected_request", 4)
                    data = bytearray()
                    for chunk in response.iter_bytes():
                        if len(data) + len(chunk) > MAX_CLI_RESPONSE:
                            raise CliError("backend_response_too_large", 4)
                        data.extend(chunk)
            if text:
                return data.decode("utf-8")
            return json.loads(
                data,
                parse_constant=lambda _: (_ for _ in ()).throw(
                    ValueError("Nonfinite JSON")
                ),
            )
        except httpx.TimeoutException:
            # A POST timeout is NOT proof that no effects occurred. Do not retry.
            raise CliError("backend_timeout_outcome_unknown_check_history", 3) from None
        except httpx.HTTPError:
            raise CliError("backend_unavailable_check_local_server", 3) from None
        except (UnicodeError, ValueError) as error:
            if isinstance(error, CliError):
                raise
            raise CliError("invalid_backend_response", 4) from None


def parser():
    p = argparse.ArgumentParser(prog="vultur", description=__doc__)
    p.add_argument("--server", default="http://127.0.0.1:8002")
    sub = p.add_subparsers(dest="command", required=True)
    for name in ("connection", "projects", "capabilities"):
        sub.add_parser(name)
    for name in ("environments", "features", "compatibility"):
        q = sub.add_parser(name)
        q.add_argument("--project", type=int, required=True)
        if name != "environments":
            q.add_argument("--environment", type=int, required=True)
    for name in ("states", "graph", "pairwise", "constraints", "sequences"):
        sub.add_parser(name).add_argument("--input", type=Path, required=True)
    q = sub.add_parser("run")
    choice = q.add_mutually_exclusive_group(required=True)
    choice.add_argument(
        "--scenario", choices=("bank-schema-first", "bank-engine-first")
    )
    choice.add_argument("--file", type=Path)
    q = sub.add_parser("run-local")
    q.add_argument(
        "--scenario", choices=("bank-schema-first", "bank-engine-first"), required=True
    )
    q.add_argument("--directory", type=Path, required=True)
    q = sub.add_parser("history")
    q.add_argument("--limit", type=int, default=20)
    q.add_argument("--after", type=UUID)
    for name in (
        "result",
        "fingerprint",
        "replay",
        "validate-plan",
        "plan-result",
        "plan-risk",
        "export",
    ):
        q = sub.add_parser(name)
        q.add_argument("identifier", type=UUID)
        if name == "export":
            q.add_argument("--format", choices=("json", "markdown"), default="json")
    q = sub.add_parser("compare")
    q.add_argument("left", type=UUID)
    q.add_argument("right", type=UUID)
    q = sub.add_parser("coverage")
    q.add_argument("identifiers", type=UUID, nargs="+")
    q = sub.add_parser("release-plan")
    q.add_argument("--ids", type=UUID, nargs="+", required=True)
    q.add_argument("--initial", required=True)
    q.add_argument("--target", required=True)
    q = sub.add_parser("consistency")
    q.add_argument("--input", type=Path)
    q = sub.add_parser("yaml-check")
    q.add_argument("file", type=Path)
    q.add_argument("--registered", action="store_true")
    sub.add_parser("yaml-template").add_argument(
        "scenario", choices=("bank-schema-first", "bank-engine-first")
    )
    q = sub.add_parser("gate")
    q.add_argument("file", type=Path)
    q.add_argument("--policy", type=Path)
    return p


def _unique_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate JSON key")
        result[key] = value
    return result


def _json_file(path, limit=65536):
    from app.scenario_yaml import read_bounded_file

    try:
        return json.loads(
            read_bounded_file(path, limit),
            object_pairs_hook=_unique_keys,
            parse_constant=lambda _: (_ for _ in ()).throw(ValueError()),
        )
    except (ValueError, UnicodeError):
        raise CliError("invalid_json_input") from None


def _run(args, api):
    cmd = args.command
    if cmd == "run-local":
        from app.experiment_lab import ControlledExperimentLab

        lab = ControlledExperimentLab(args.directory)
        record = asyncio.run(lab.run(args.scenario))
        return record.model_dump(mode="json"), evaluate_gate(record).exit_code
    if cmd == "gate":
        policy = GatePolicy()
        if args.policy:
            policy = GatePolicy.model_validate_json(json.dumps(_json_file(args.policy)))
        record = ExperimentRecord.model_validate_json(
            json.dumps(_json_file(args.file, 262144))
        )
        result = evaluate_gate(record, policy)
        return result.model_dump(mode="json"), result.exit_code
    if cmd in {"yaml-check", "run"} and getattr(args, "file", None):
        from app.scenario_yaml import load_yaml_scenario, read_bounded_file

        scenario = load_yaml_scenario(read_bounded_file(args.file))
        if cmd == "yaml-check":
            if args.registered:
                return api.request(
                    "POST",
                    "/api/scenarios/validate",
                    body=scenario.model_dump(mode="json"),
                ), 0
            return {
                "scenario_id": scenario.scenario_id,
                "schema_valid": True,
                "registered_target_verified": False,
                "authorized": False,
            }, 0
        result = api.request(
            "POST", "/api/scenarios/run", body=scenario.model_dump(mode="json")
        )
        return result, evaluate_gate(
            ExperimentRecord.model_validate_json(json.dumps(result))
        ).exit_code
    if cmd == "yaml-template":
        from app.scenario_yaml import dump_yaml_scenario

        result = api.request("GET", f"/api/scenarios/templates/{args.scenario}")
        return dump_yaml_scenario(
            ScenarioDefinition.model_validate_json(json.dumps(result))
        ), 0
    if cmd in {"connection", "projects", "capabilities"}:
        path = (
            "/api/experiments/capabilities" if cmd == "capabilities" else f"/api/{cmd}"
        )
        return api.request("GET", path), 0
    if cmd in {"environments", "features", "compatibility"}:
        if args.project < 1 or getattr(args, "environment", 1) < 1:
            raise CliError("identifiers_must_be_positive")
        params = {"project_id": args.project}
        if hasattr(args, "environment"):
            params["environment_id"] = args.environment
        return api.request("GET", f"/api/{cmd}", params=params), 0
    if cmd in {"states", "graph", "pairwise", "constraints", "sequences"}:
        return api.request(
            "POST", f"/api/planning/{cmd}", body=_json_file(args.input)
        ), 0
    if cmd == "run":
        result = api.request(
            "POST", "/api/experiments", body={"scenario_id": args.scenario}
        )
        return result, evaluate_gate(
            ExperimentRecord.model_validate_json(json.dumps(result))
        ).exit_code
    if cmd == "history":
        if not 1 <= args.limit <= 50:
            raise CliError("invalid_history_limit")
        params = {"limit": args.limit}
        if args.after:
            params["after"] = str(args.after)
        return api.request("GET", "/api/experiments", params=params), 0
    if cmd in {"result", "fingerprint", "replay"}:
        suffix = "" if cmd == "result" else f"/{cmd}"
        result = api.request(
            "POST" if cmd == "replay" else "GET",
            f"/api/experiments/{args.identifier}{suffix}",
            body={} if cmd == "replay" else None,
        )
        code = 0
        if cmd == "replay":
            code = 0 if result.get("status") in {"reproduced", "matched_success"} else 3
        return result, code
    if cmd == "compare":
        result = api.request(
            "POST",
            "/api/experiments/compare",
            body={"left_id": str(args.left), "right_id": str(args.right)},
        )
        return result, 3 if result.get("status") == "incomparable" else 0
    if cmd == "coverage":
        if not 1 <= len(args.identifiers) <= 50:
            raise CliError("invalid_evidence_limit")
        return api.request(
            "POST",
            "/api/experiments/coverage",
            body={"experiment_ids": list(map(str, args.identifiers))},
        ), 0
    if cmd == "release-plan":
        if not 1 <= len(args.ids) <= 50:
            raise CliError("invalid_evidence_limit")
        result = api.request(
            "POST",
            "/api/experiments/release-plans",
            body={
                "experiment_ids": list(map(str, args.ids)),
                "initial_state_id": args.initial,
                "target_state_id": args.target,
            },
        )
        return result, 0 if result.get("status") != "unreachable" else 3
    if cmd in {"validate-plan", "plan-result", "plan-risk", "export"}:
        path = f"/api/experiments/release-plans/{args.identifier}"
        if cmd in {"plan-result", "plan-risk"}:
            return api.request("GET", path + ("/risk" if cmd == "plan-risk" else "")), 0
        if cmd == "export":
            return api.request(
                "GET", path + "/export", params={"format": args.format}, text=True
            ), 0
        result = api.request("POST", path + "/validate", body={})
        return result, 0 if result.get("status") == "validated" else 3
    if cmd == "consistency":
        result = api.request(
            "POST",
            "/api/consistency/experiments",
            body=_json_file(args.input) if args.input else {},
        )
        return result, 0 if (
            result.get("outcome") == "converged"
            and result.get("recovery") == "verified"
        ) else 3
    raise CliError("unsupported_command")


def main(argv=None, *, transport=None, stdout=None):
    output = stdout or sys.stdout
    args = parser().parse_args(argv)
    try:
        result, code = _run(args, LocalApi(args.server, transport=transport))
        print(
            result
            if isinstance(result, str)
            else json.dumps(result, sort_keys=True, allow_nan=False),
            file=output,
        )
        return code
    except CliError as error:
        print(
            json.dumps({"error": error.code, "exit_code": error.exit_code}), file=output
        )
        return error.exit_code
    except (ValueError, ValidationError, OSError):
        print('{"error":"invalid_local_input","exit_code":2}', file=output)
        return 2
    except Exception:
        print(
            '{"error":"operation_unavailable_check_setup","exit_code":4}', file=output
        )
        return 4


# No runtime settings or credentials are loaded during CLI import.

if __name__ == "__main__":
    raise SystemExit(main())
