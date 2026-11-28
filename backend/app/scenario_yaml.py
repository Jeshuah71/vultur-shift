"""Bounded declarative YAML, with no object construction or alias expansion."""

import json
import re
from pathlib import Path

import yaml
from yaml.events import (
    AliasEvent,
    MappingEndEvent,
    MappingStartEvent,
    ScalarEvent,
    SequenceEndEvent,
    SequenceStartEvent,
)

from app.scenario_models import ScenarioDefinition

MAX_YAML_BYTES = 65536
MAX_YAML_NODES = 4096
MAX_YAML_DEPTH = 24


class ScenarioYamlError(ValueError):
    def __init__(self):
        super().__init__("invalid_yaml_scenario")


class ScenarioLoader(yaml.SafeLoader):
    """SafeLoader plus stricter keys, scalar rules and finite resource budgets."""

    yaml_implicit_resolvers = {
        key: [
            (tag, pattern)
            for tag, pattern in rules
            if tag not in {"tag:yaml.org,2002:bool", "tag:yaml.org,2002:timestamp"}
        ]
        for key, rules in yaml.SafeLoader.yaml_implicit_resolvers.items()
    }

    def construct_mapping(self, node, deep=False):
        mapping = {}
        for key_node, value_node in node.value:
            key = self.construct_object(key_node, deep=deep)
            if type(key) is not str or key in mapping:
                raise ScenarioYamlError()
            mapping[key] = self.construct_object(value_node, deep=deep)
        return mapping


ScenarioLoader.add_implicit_resolver(
    "tag:yaml.org,2002:bool", re.compile(r"^(?:true|false)$"), list("tf")
)


def _integer(loader, node):
    if not re.fullmatch(r"[-+]?(?:0|[1-9][0-9]*)", node.value):
        raise ScenarioYamlError()
    if len(node.value) > 21:
        raise ScenarioYamlError()
    return int(node.value)


ScenarioLoader.add_constructor("tag:yaml.org,2002:int", _integer)


def bounded_document(data: bytes):
    if type(data) is not bytes or not 1 <= len(data) <= MAX_YAML_BYTES:
        raise ScenarioYamlError()
    try:
        text = data.decode("utf-8")
        depth, nodes = 0, 0
        # Parse events before constructing a graph. Forbidding aliases prevents
        # exponential expansion; depth/node budgets bound ordinary nesting too.
        for event in yaml.parse(text, Loader=ScenarioLoader):
            if isinstance(event, AliasEvent) or getattr(event, "anchor", None):
                raise ScenarioYamlError()
            if getattr(event, "tag", None) is not None:
                raise ScenarioYamlError()
            if isinstance(event, (MappingStartEvent, SequenceStartEvent)):
                depth += 1
                nodes += 1
            elif isinstance(event, (MappingEndEvent, SequenceEndEvent)):
                depth -= 1
            elif isinstance(event, ScalarEvent):
                nodes += 1
            if depth > MAX_YAML_DEPTH or nodes > MAX_YAML_NODES:
                raise ScenarioYamlError()
        document = yaml.load(text, Loader=ScenarioLoader)
        if type(document) is not dict:
            raise ScenarioYamlError()
        # JSON conversion preserves primitive types and rejects NaN/infinities;
        # model_validate_json accepts UUID text but retains strict field types.
        return json.dumps(document, allow_nan=False)
    except (yaml.YAMLError, UnicodeError, ValueError, TypeError, OverflowError):
        raise ScenarioYamlError() from None


def load_yaml_scenario(data: bytes) -> ScenarioDefinition:
    try:
        return ScenarioDefinition.model_validate_json(bounded_document(data))
    except ValueError:
        raise ScenarioYamlError() from None


def read_bounded_file(path: Path, limit=MAX_YAML_BYTES) -> bytes:
    """A local CLI path is operator input, never accepted by HTTP or MCP tools."""
    try:
        with path.open("rb") as handle:
            data = handle.read(limit + 1)
        if not data or len(data) > limit:
            raise ScenarioYamlError()
        return data
    except OSError:
        raise ScenarioYamlError() from None


def dump_yaml_scenario(scenario: ScenarioDefinition) -> str:
    scenario = ScenarioDefinition.model_validate(scenario)
    text = yaml.safe_dump(
        scenario.model_dump(mode="json"), sort_keys=False, allow_unicode=True
    )
    # The exporter obeys the same accepted language and budgets as the loader.
    load_yaml_scenario(text.encode())
    return text
