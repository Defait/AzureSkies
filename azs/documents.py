"""Reading one YAML document and checking it against its schema."""

import ipaddress
import json
import re
from dataclasses import dataclass
from pathlib import Path

import yaml
from jsonschema import Draft202012Validator, FormatChecker

FRAMEWORK_ROOT = Path(__file__).resolve().parent.parent


@dataclass(frozen=True, order=True)
class Issue:
    file: str
    field: str
    message: str

    def __str__(self):
        return ": ".join(part for part in (self.file, self.field, self.message) if part)


class _StrictLoader(yaml.SafeLoader):
    """Rejects a repeated key, where plain YAML loading would keep the last one."""

    def construct_mapping(self, node, deep=False):
        seen = set()
        for key_node, _ in node.value:
            if key_node.tag == "tag:yaml.org,2002:merge":
                continue
            key = self.construct_object(key_node, deep=True)
            if not isinstance(key, str):
                raise yaml.constructor.ConstructorError(None, None, f"key {key!r} is not text", key_node.start_mark)
            if key in seen:
                raise yaml.constructor.ConstructorError(None, None, f"key {key!r} appears twice", key_node.start_mark)
            seen.add(key)
        return super().construct_mapping(node, deep=deep)


# Resource IDs are matched without regard to case, as Azure treats them. They are
# formats rather than schema patterns because editors cannot express that.
_IN_GROUP = r"/subscriptions/[^/]+/resourceGroups/[^/]+/providers/"
_RESOURCE_IDS = {
    "azure-management-group-id": (
        r"/providers/Microsoft\.Management/managementGroups/[^/]+",
        "a management group resource ID",
    ),
    "azure-resource-group-id": (r"/subscriptions/[^/]+/resourceGroups/[^/]+", "a resource group resource ID"),
    "azure-vnet-id": (_IN_GROUP + r"Microsoft\.Network/virtualNetworks/[^/]+", "a virtual network resource ID"),
    "azure-private-dns-zone-id": (
        _IN_GROUP + r"Microsoft\.Network/privateDnsZones/[^/]+",
        "a private DNS zone resource ID",
    ),
    "azure-log-analytics-id": (
        _IN_GROUP + r"Microsoft\.OperationalInsights/workspaces/[^/]+",
        "a Log Analytics workspace resource ID",
    ),
}
_FORMAT_NAMES = {name: description for name, (_, description) in _RESOURCE_IDS.items()}
_FORMAT_NAMES["ipv4"] = "an IPv4 address"
_FORMAT_NAMES["ipv4-network"] = "an IPv4 address range such as 10.20.0.0/24, with no host bits set"

_FORMATS = FormatChecker()


def _resource_id_checker(pattern):
    compiled = re.compile(pattern, re.IGNORECASE)
    return lambda value: not isinstance(value, str) or compiled.fullmatch(value) is not None


for _name, (_pattern, _) in _RESOURCE_IDS.items():
    _FORMATS.checks(_name)(_resource_id_checker(_pattern))


@_FORMATS.checks("ipv4-network")
def _is_ipv4_network(value):
    if not isinstance(value, str):
        return True
    if not re.fullmatch(r"[0-9.]+/[0-9]{1,2}", value):
        return False
    try:
        ipaddress.IPv4Network(value)
    except ValueError:
        return False
    return True


def field_path(parts):
    """['a', 'b', 0, 'c.d'] -> a.b[0]["c.d"]"""
    out = ""
    for part in parts:
        if isinstance(part, int):
            out += f"[{part}]"
        elif "." in part:
            out += f'["{part}"]'
        else:
            out += f".{part}" if out else part
    return out


def _schema_problems(data, schema):
    validator = Draft202012Validator(schema, format_checker=_FORMATS)
    for error in validator.iter_errors(data):
        path = list(error.absolute_path)
        if error.validator == "required":
            for name in error.validator_value:
                if name not in error.instance:
                    yield path + [name], "is required"
        elif error.validator == "additionalProperties" and error.validator_value is False:
            for name in error.instance:
                if name not in error.schema.get("properties", {}):
                    yield path + [name], "unknown field"
        elif error.validator == "format":
            expected = _FORMAT_NAMES.get(error.validator_value, error.validator_value)
            yield path, f"{error.instance!r} is not {expected}"
        elif error.validator == "pattern":
            expected = error.schema.get("description", error.validator_value)
            yield path, f"{error.instance!r} is not valid. Expected: {expected}"
        elif error.validator in ("minProperties", "maxProperties") and "description" in error.schema:
            yield path, error.schema["description"]
        else:
            yield path, error.message


def read(path, label, schema_name):
    """Return (document, issues). The document is None unless it passed its schema."""
    try:
        text = path.read_text(encoding="utf-8-sig")  # Windows tools often add a BOM
        data = yaml.load(text, Loader=_StrictLoader)
    except FileNotFoundError:
        return None, [Issue(label, "", "file not found")]
    except UnicodeDecodeError:
        return None, [Issue(label, "", "file is not UTF-8")]
    except yaml.MarkedYAMLError as error:
        line = f"line {error.problem_mark.line + 1}: " if error.problem_mark else ""
        return None, [Issue(label, "", f"not valid YAML: {line}{error.problem}")]
    except yaml.YAMLError as error:
        return None, [Issue(label, "", f"not valid YAML: {error}")]

    if not isinstance(data, dict):
        return None, [Issue(label, "", "must hold keys and values")]

    schema = json.loads((FRAMEWORK_ROOT / "schemas" / f"{schema_name}.schema.json").read_text(encoding="utf-8"))
    issues = sorted({Issue(label, field_path(where), message) for where, message in _schema_problems(data, schema)})
    return (None if issues else data), issues
