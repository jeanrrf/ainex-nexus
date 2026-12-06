"""Allow-listed capability registry with recursive schema validation."""

from __future__ import annotations

import math
from collections.abc import Callable, Iterator
from typing import Any

from ..governance.models import CapabilityDefinition


class CapabilityUnavailableError(LookupError):
    pass


class InvalidParametersError(ValueError):
    pass


Handler = Callable[..., Any]


class CapabilityRegistry:
    def __init__(self) -> None:
        self._definitions: dict[str, CapabilityDefinition] = {}
        self._handlers: dict[str, Handler] = {}

    def register(self, definition: CapabilityDefinition, handler: Handler) -> None:
        if definition.id in self._definitions:
            raise ValueError(f"Capability already registered: {definition.id}")
        self._definitions[definition.id] = definition.model_copy(deep=True)
        self._handlers[definition.id] = handler

    def get(self, capability_id: str) -> CapabilityDefinition:
        try:
            return self._definitions[capability_id].model_copy(deep=True)
        except KeyError as exc:
            raise CapabilityUnavailableError(capability_id) from exc

    def handler(self, capability_id: str) -> Handler:
        self.get(capability_id)
        return self._handlers[capability_id]

    def list(self) -> tuple[CapabilityDefinition, ...]:
        return tuple(item.model_copy(deep=True) for item in self._definitions.values())

    def validate_request(
        self,
        capability_id: str,
        *,
        resource: str,
        operation: str,
        parameters: dict[str, Any],
    ) -> CapabilityDefinition:
        definition = self.get(capability_id)
        if not definition.enabled:
            raise CapabilityUnavailableError(f"Capability is disabled: {capability_id}")
        if resource not in definition.resources:
            raise InvalidParametersError(f"Resource is not allowed: {resource}")
        if operation not in definition.operations:
            raise InvalidParametersError(f"Operation is not allowed: {operation}")
        self.validate_parameters(capability_id, parameters)
        return definition

    def validate_parameters(
        self, capability_id: str, parameters: dict[str, Any]
    ) -> None:
        definition = self.get(capability_id)
        _validate_schema(
            definition.input_schema,
            parameters,
            path="$",
            error_type=InvalidParametersError,
        )

    def validate_output(self, capability_id: str, value: Any) -> None:
        definition = self.get(capability_id)
        _validate_schema(
            definition.output_schema, value, path="$", error_type=InvalidParametersError
        )

    def __iter__(self) -> Iterator[CapabilityDefinition]:
        return iter(self._definitions.values())


def _validate_schema(
    schema: dict[str, Any], value: Any, *, path: str, error_type: type[ValueError]
) -> None:
    expected = schema.get("type")
    if isinstance(expected, list):
        if not any(_matches_type(item, value) for item in expected):
            raise error_type(f"{path} must be one of {expected}")
        expected = None
    type_ok = {
        "object": isinstance(value, dict),
        "array": isinstance(value, list),
        "string": isinstance(value, str),
        "number": isinstance(value, (int, float))
        and not isinstance(value, bool)
        and math.isfinite(value),
        "integer": isinstance(value, int) and not isinstance(value, bool),
        "boolean": isinstance(value, bool),
        "null": value is None,
    }
    if expected is not None and not type_ok.get(expected, False):
        raise error_type(f"{path} must be {expected}")
    if "enum" in schema and value not in schema["enum"]:
        raise error_type(f"{path} must be one of {schema['enum']}")
    if isinstance(value, str):
        if "minLength" in schema and len(value) < schema["minLength"]:
            raise error_type(f"{path} is shorter than minLength")
        if "maxLength" in schema and len(value) > schema["maxLength"]:
            raise error_type(f"{path} is longer than maxLength")
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        if "minimum" in schema and value < schema["minimum"]:
            raise error_type(f"{path} is below minimum")
        if "maximum" in schema and value > schema["maximum"]:
            raise error_type(f"{path} is above maximum")
    if isinstance(value, dict):
        properties = schema.get("properties", {})
        missing = [name for name in schema.get("required", []) if name not in value]
        if missing:
            raise error_type(f"{path} missing required fields: {', '.join(missing)}")
        if schema.get("additionalProperties") is False:
            unknown = [name for name in value if name not in properties]
            if unknown:
                raise error_type(f"{path} has unknown fields: {', '.join(unknown)}")
        for name, child in value.items():
            if name in properties:
                _validate_schema(
                    properties[name],
                    child,
                    path=f"{path}.{name}",
                    error_type=error_type,
                )
    if isinstance(value, list):
        if "minItems" in schema and len(value) < schema["minItems"]:
            raise error_type(f"{path} has fewer than minItems")
        if "maxItems" in schema and len(value) > schema["maxItems"]:
            raise error_type(f"{path} has more than maxItems")
        if "items" in schema:
            for index, item in enumerate(value):
                _validate_schema(
                    schema["items"],
                    item,
                    path=f"{path}[{index}]",
                    error_type=error_type,
                )


def _matches_type(expected: str, value: Any) -> bool:
    if expected == "object":
        return isinstance(value, dict)
    if expected == "array":
        return isinstance(value, list)
    if expected == "string":
        return isinstance(value, str)
    if expected == "number":
        return (
            isinstance(value, (int, float))
            and not isinstance(value, bool)
            and math.isfinite(value)
        )
    if expected == "integer":
        return isinstance(value, int) and not isinstance(value, bool)
    if expected == "boolean":
        return isinstance(value, bool)
    return expected == "null" and value is None
