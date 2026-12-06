"""Allow-listed capability registry. It never evaluates model-provided code."""

from __future__ import annotations

from collections.abc import Callable, Iterator
from typing import Any

from ..governance.models import CapabilityDefinition


class CapabilityUnavailableError(LookupError):
    pass


class InvalidParametersError(ValueError):
    pass


Handler = Callable[[dict[str, Any]], Any]


class CapabilityRegistry:
    def __init__(self) -> None:
        self._definitions: dict[str, CapabilityDefinition] = {}
        self._handlers: dict[str, Handler] = {}

    def register(self, definition: CapabilityDefinition, handler: Handler) -> None:
        if definition.id in self._definitions:
            raise ValueError(f"Capability already registered: {definition.id}")
        self._definitions[definition.id] = definition
        self._handlers[definition.id] = handler

    def get(self, capability_id: str) -> CapabilityDefinition:
        try:
            return self._definitions[capability_id]
        except KeyError as exc:
            raise CapabilityUnavailableError(capability_id) from exc

    def handler(self, capability_id: str) -> Handler:
        self.get(capability_id)
        return self._handlers[capability_id]

    def list(self) -> tuple[CapabilityDefinition, ...]:
        return tuple(self._definitions.values())

    def validate_parameters(self, capability_id: str, parameters: dict[str, Any]) -> None:
        definition = self.get(capability_id)
        schema = definition.input_schema
        if schema.get("type") not in (None, "object") or not isinstance(parameters, dict):
            raise InvalidParametersError(f"Parameters for {capability_id} must be an object")
        required = schema.get("required", [])
        missing = [name for name in required if name not in parameters]
        if missing:
            raise InvalidParametersError(f"Missing required parameters: {', '.join(missing)}")
        properties = schema.get("properties", {})
        unknown = [name for name in parameters if name not in properties]
        if schema.get("additionalProperties") is False and unknown:
            raise InvalidParametersError(f"Unknown parameters: {', '.join(unknown)}")
        for name, value in parameters.items():
            expected = properties.get(name, {}).get("type")
            if expected == "string" and not isinstance(value, str):
                raise InvalidParametersError(f"Parameter {name} must be a string")
            if expected == "number" and (not isinstance(value, (int, float)) or isinstance(value, bool)):
                raise InvalidParametersError(f"Parameter {name} must be a number")
            if expected == "boolean" and not isinstance(value, bool):
                raise InvalidParametersError(f"Parameter {name} must be a boolean")

    def __iter__(self) -> Iterator[CapabilityDefinition]:
        return iter(self._definitions.values())
