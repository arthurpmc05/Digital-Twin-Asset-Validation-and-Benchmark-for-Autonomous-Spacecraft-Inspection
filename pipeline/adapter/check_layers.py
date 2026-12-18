"""Check each published target layer against the required keys and the absent-optics rule of the adapter schema."""
from __future__ import annotations

import sys
from pathlib import Path

import yaml

HERE = Path(__file__).resolve().parent
SCHEMA = HERE / "target_adapter_schema_v1_3.yaml"
LAYERS = ("target_webb", "target_roman", "example_target_swift")


def value(knob: object) -> object:
    """A key's value, whether the layer writes it bare or with its note."""
    return knob.get("value") if isinstance(knob, dict) else knob


def main() -> int:
    schema = yaml.safe_load(SCHEMA.read_text(encoding="utf-8"))
    required = [key for section in schema["sections"].values() for key in section.get("required", [])]
    absent = schema["optics_absent"]
    failures = 0
    print(f"schema {schema['schema']}: {len(schema['sections'])} sections, {len(required)} required keys")
    for name in LAYERS:
        layer = yaml.safe_load((HERE / name / "target.yaml").read_text(encoding="utf-8"))
        knobs = layer["knobs"]
        problems = [f"missing {key}" for key in required if key not in knobs]
        reason = value(knobs.get(absent["declared_by"]))
        nulls = [key for key in required if key in knobs and value(knobs[key]) is None]
        if reason:
            problems += [f"{key} must be null with optics declared absent" for key in absent["nullable"] if value(knobs.get(key)) is not None]
            problems += [f"{key} must be 0 with optics declared absent" for key in absent["zero"] if value(knobs.get(key)) != 0]
            problems += [f"{key} is null and is not a nullable key" for key in nulls if key not in absent["nullable"]]
        else:
            problems += [f"{key} is null with no reason declared" for key in nulls]
        if layer.get("layer") != "target" or not layer.get("target"):
            problems.append("the layer does not name itself as a target")
        failures += len(problems)
        state = "optics declared absent" if reason else "optics present"
        print(f"{'ok  ' if not problems else 'FAIL'} {name}: target {layer.get('target')}, {len(knobs)} keys, {state}" + ("" if not problems else "; " + "; ".join(problems)))
    print(f"selfcheck layers: failures={failures}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
