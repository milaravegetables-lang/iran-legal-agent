"""Small strict JSON-schema subset used for every tool boundary."""
from __future__ import annotations

import re
from datetime import date
from typing import Any
from urllib.parse import urlparse

from .errors import ValidationError


def _matches_type(value: Any, expected: str) -> bool:
    if expected == "null":
        return value is None
    if expected == "boolean":
        return isinstance(value, bool)
    if expected == "integer":
        return isinstance(value, int) and not isinstance(value, bool)
    if expected == "number":
        return isinstance(value, (int, float)) and not isinstance(value, bool)
    if expected == "string":
        return isinstance(value, str)
    if expected == "array":
        return isinstance(value, list)
    if expected == "object":
        return isinstance(value, dict)
    return False


def validate_json_schema(value: Any, schema: dict[str, Any], path: str = "$") -> None:
    expected = schema.get("type")
    accepted = expected if isinstance(expected, list) else [expected]
    if expected is not None and not any(_matches_type(value, kind) for kind in accepted):
        raise ValidationError("TOOL_SCHEMA_INVALID", f"{path} has an invalid type")
    if value is None:
        return
    if "const" in schema and value != schema["const"]:
        raise ValidationError("TOOL_SCHEMA_INVALID", f"{path} does not match the required constant")
    if "enum" in schema and value not in schema["enum"]:
        raise ValidationError("TOOL_SCHEMA_INVALID", f"{path} is not an allowed value")
    if isinstance(value, dict):
        properties = schema.get("properties", {})
        required = schema.get("required", [])
        missing = [name for name in required if name not in value]
        if missing:
            raise ValidationError("TOOL_SCHEMA_INVALID", f"{path} is missing required fields", {"fields": missing})
        if schema.get("additionalProperties") is False:
            extras = sorted(set(value) - set(properties))
            if extras:
                raise ValidationError("TOOL_SCHEMA_INVALID", f"{path} contains undeclared fields", {"fields": extras})
        for name, item in value.items():
            if name in properties:
                validate_json_schema(item, properties[name], f"{path}.{name}")
        return
    if isinstance(value, list):
        minimum = schema.get("minItems")
        maximum = schema.get("maxItems")
        if minimum is not None and len(value) < minimum:
            raise ValidationError("TOOL_SCHEMA_INVALID", f"{path} has too few items")
        if maximum is not None and len(value) > maximum:
            raise ValidationError("TOOL_SCHEMA_INVALID", f"{path} has too many items")
        if schema.get("uniqueItems") and len({repr(item) for item in value}) != len(value):
            raise ValidationError("TOOL_SCHEMA_INVALID", f"{path} must contain unique items")
        item_schema = schema.get("items")
        if item_schema:
            for index, item in enumerate(value):
                validate_json_schema(item, item_schema, f"{path}[{index}]")
        return
    if isinstance(value, str):
        if len(value) < schema.get("minLength", 0):
            raise ValidationError("TOOL_SCHEMA_INVALID", f"{path} is too short")
        maximum = schema.get("maxLength")
        if maximum is not None and len(value) > maximum:
            raise ValidationError("TOOL_SCHEMA_INVALID", f"{path} is too long")
        pattern = schema.get("pattern")
        if pattern and re.search(pattern, value) is None:
            raise ValidationError("TOOL_SCHEMA_INVALID", f"{path} has an invalid format")
        if schema.get("format") == "date":
            try:
                date.fromisoformat(value)
            except ValueError as exc:
                raise ValidationError("TOOL_SCHEMA_INVALID", f"{path} must be an ISO date") from exc
        if schema.get("format") == "uri":
            parsed = urlparse(value)
            if parsed.scheme not in {"https"} or not parsed.hostname:
                raise ValidationError("TOOL_SCHEMA_INVALID", f"{path} must be an HTTPS URI")
        return
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        if "minimum" in schema and value < schema["minimum"]:
            raise ValidationError("TOOL_SCHEMA_INVALID", f"{path} is below the minimum")
        if "maximum" in schema and value > schema["maximum"]:
            raise ValidationError("TOOL_SCHEMA_INVALID", f"{path} exceeds the maximum")


def strict_object(properties: dict[str, dict[str, Any]], required: list[str] | None = None) -> dict[str, Any]:
    return {
        "type": "object",
        "properties": properties,
        "required": list(properties) if required is None else required,
        "additionalProperties": False,
    }
