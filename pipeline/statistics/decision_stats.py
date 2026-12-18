"""Group 1's statistical decision standard: one entry point, decide(), reads a sampled criterion at one look from its per-unit table under the design, test, claim and bar its registration names, with exact p-values, bounds from the same test, the three readings, Holm's method and the sample a test needs, and read_of_record() accepts a reading only from a sealed record whose decision files and tables it recomputes, one implementation every Group 1 reading shares."""
from __future__ import annotations

import collections
import csv
import dataclasses
import datetime
import hashlib
import io
import itertools
import json
import math
import numbers
import os
import re
import stat
import types
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from fractions import Fraction
from pathlib import Path
from typing import Any

import numpy as np

__all__ = [
    "CLAIMS", "DESIGNS", "READINGS", "STATISTICS", "TABLE_COLUMNS", "TESTS", "Decision", "RecordReading", "decide", "decide_family", "holm", "knob", "margin_units",
    "min_permutation_units", "min_sign_flip_pairs", "population_sha256", "protocol_registration", "protocol_registries_root", "rate_power", "rate_sample_size", "read_of_record",
    "registered_entry", "registry_path", "resamples", "seed", "sign_flip_power", "test_mode", "three_valued_power", "write_decision", "zero_miss_units",
]

READINGS = ("supported", "contradicted", "not_resolved")
CLAIMS = ("below", "above", "difference")
TESTS = ("rate", "sign_flip", "permutation", "bootstrap", "null_draws", "margin_conjunction", "tile_overlap")
PACKAGE = Path(__file__).resolve().parents[2]
STANDARD_SEED = 50
STANDARD_RESAMPLES = 10000
STANDARD_MAX_EXACT = 2**16
# the designs a criterion registers before its run, as (looks, level spent at each look): one look at 0.05 with no extension, two looks at 0.025 each, or one look at 0.025 (A10 of photo_validation_matrix_v1)
DESIGNS = types.MappingProxyType({"one_look": (1, 0.05), "two_looks": (2, 0.025), "one_look_0025": (1, 0.025)})
# the only knob that may move each design's level, and only in a declared test
LEVEL_KNOBS = types.MappingProxyType({"one_look": "DT_STATS_ALPHA", "two_looks": "DT_STATS_LOOK_ALPHA", "one_look_0025": "DT_STATS_ONE_LOOK_0025_ALPHA"})
# settings refused outright outside a declared test, since each would move a level, the registration, the records or the decision log a reading is read against
TEST_ONLY_KNOBS = ("DT_STATS_ALPHA", "DT_STATS_LOOK_ALPHA", "DT_STATS_ONE_LOOK_0025_ALPHA", "DT_STATS_REGISTRY", "DT_STATS_PROTOCOL_REGISTRIES", "DT_RECORDS_RUNS", "DT_DECISION_LOG")
# the statistics a bootstrap criterion may register by name, so no caller hands in a function of its own
STATISTICS = types.MappingProxyType({
    "mean": lambda v: float(np.mean(v)),
    "median": lambda v: float(np.median(v)),
    "mean_abs": lambda v: float(np.mean(np.abs(v))),
})
# the registered statistics that cannot be negative whatever the sign of the values
NONNEGATIVE = ("mean_abs",)
# what each test's estimate is, recorded with every reading
STATISTIC_NAMES = types.MappingProxyType({"rate": "rate", "sign_flip": "mean paired difference", "permutation": "difference of means", "null_draws": "observed statistic against its own null draws",
                                           "margin_conjunction": "mean counted-view reading over its view's margin of the measurable unit farthest from zero",
                                           "tile_overlap": "summed intersection over summed union of the tiles"})
# the columns of each test's per-unit table, one row per independent unit; a bootstrap adds the cluster columns its registration names, outermost first
TABLE_COLUMNS = types.MappingProxyType({"rate": ("unit", "success"), "sign_flip": ("unit", "difference"), "permutation": ("unit", "arm", "value"), "bootstrap": ("unit", "value"),
                                         "null_draws": ("unit", "role", "value"), "margin_conjunction": ("unit", "member", "look", "value", "margin", "pixels", "near"),
                                         "tile_overlap": ("unit", "intersection", "union")})
# the cells a table may leave empty: a margin-conjunction cell's reading where the cell keeps no pixel, so it has no mean
OPTIONAL_CELLS = types.MappingProxyType({"margin_conjunction": ("value",)})
# the near cell of a margin-conjunction table naming the remainder, and the one naming no patch; any other names the patches within R of the member, separated by ;
REMAINDER, NO_PATCH = "remainder", "none"
# the roles of a null-draws table: the one observed statistic and the registered draws of its null
ROLES = ("observed", "null")
# a null-draws registration's generator: the package file and function that make one draw, and each draw's id naming the index its seeds come from
GENERATOR_FUNCTION = re.compile(r"((?:src|tools)/[A-Za-z0-9_/]+\.py):([A-Za-z_][A-Za-z0-9_]*)")
DRAW_ID = re.compile(r"d([0-9]+)")
# the arms of a permutation table, whose difference is the mean of a minus the mean of b
ARMS = ("a", "b")
# a decimal number as a table cell writes one, so nan, inf and every other spelling of a value is refused
NUMBER = re.compile(r"[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?")
# a criterion id that names its own folder of decision files
CRITERION_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*")
# where an attempt keeps one decision file per criterion and look, the schema each file carries and the name of each look's file
DECISIONS = "outputs/decisions"
DECISION_SCHEMA = "dt-decision-record-v2"
LOOK_FILE = re.compile(r"look_([1-9][0-9]*)\.json")
# the files decision_acceptance keeps beside a criterion's looks, its extension's request and filing, which carry no reading
DECISION_COMPANIONS = ("extension_request.json", "extension_filed.json")
# the prefix of a record path inside the sealed attempt, and the prefix a declared test gives a table that lies in no attempt
ATTEMPT_PREFIX = "attempt/"
OUTSIDE_PREFIX = "outside_attempt/"
# a registration's anchor fields, which its digest leaves out: the decision whose log line carries the digest, and the earlier registrations it amends
ANCHOR_FIELDS = ("registered", "supersedes")
# a protocol registry: one experiment's per-unit criteria under one registered prefix, inside its study at registrations/<experiment>.yaml, anchored as one registration
PROTOCOL_REGISTRY_SCHEMA = "dt-group1-protocol-registry-v1"
PROTOCOL_REGISTRY_GLOB = "*/registrations/*.yaml"
PROTOCOL_REGISTRY_FIELDS = ("schema", "prefix", "protocol", "experiment", "task_card", "owner", "reviewer", "registered", "criteria")
# a registered prefix starts as a criterion id does and ends on a separator, so no prefix runs into the id it heads
PREFIX = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*[._-]")
# a decision id and a decision log line as the log helper writes them, with the line's Pacific date and its text
DECISION_ID = re.compile(r"D-[A-Za-z0-9]+-[0-9]+")
DECISION_LINE = re.compile(r"- ([0-9]{4}-[0-9]{2}-[0-9]{2}) (D-[A-Za-z0-9]+-[0-9]+) (.*)")
# the sealer's record layout: its seal schema, the folder the attempt is copied into, its manifest's columns and the names of a study or record folder
SEAL_SCHEMA = "attempt_seal_v2"
SEAL_COPY = "attempt"
SEAL_COLUMNS = ("path", "type", "bytes", "sha256", "target")
RECORD_NAME = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_.-]*")
SHA256 = re.compile(r"[0-9a-f]{64}")
WHOLE = re.compile(r"[0-9]+")
# the draws a registration may raise above the standard, each with its knob, its standard value and the tests that draw it; the knob acts only in a declared test
DRAW_FIELDS = (("resamples", "DT_STATS_RESAMPLES", STANDARD_RESAMPLES, ("sign_flip", "permutation", "bootstrap", "margin_conjunction", "tile_overlap")),
               ("max_exact", "DT_STATS_MAX_EXACT", STANDARD_MAX_EXACT, ("sign_flip", "permutation", "margin_conjunction")))
# the draws a form registers itself, never taking the standard's by default: A6's enumeration limit and sign vectors, and A10's replicates
REQUIRED_DRAWS = types.MappingProxyType({"margin_conjunction": ("resamples", "max_exact"), "tile_overlap": ("resamples",)})
# the registered exception to the resample floor: section 9 of photo_validation_matrix_v1 draws 2,000 tile replicates, which A10 reads PV-08-R1 at
TILE_OVERLAP_MIN_RESAMPLES = 2000
# a look-2 population registered as a rule rather than a list (A7 of healthy_twin_residual_v1): look 1's members that read neither supported nor contradicted, named with their digest in look 1's decision file before any look-2 unit runs
LOOK2_RULE = "look1_not_resolved"
RESOLVED = ("supported", "contradicted")
# decision fields a file written before them lacks, read as null, so every earlier decision file reads unchanged
OPTIONAL_DECISION_FIELDS = ("next_look", "previous_look_sha256")


def knob(name: str, default: Any) -> Any:
    """Environment override with the inline default's type."""
    raw = os.environ.get(name)
    return default if raw is None else type(default)(raw)


def test_mode() -> bool:
    """Whether the run is a declared test (DT_RUN_MODE=test), the only place the registry, a level, the seed or a floor may move."""
    return os.environ.get("DT_RUN_MODE") == "test"


def _guard_environment() -> None:
    """Refuse every setting that would move a level or the registry outside a declared test."""
    if test_mode():
        return
    for name in TEST_ONLY_KNOBS:
        if name in os.environ:
            raise ValueError(f"{name} is honoured only in a declared test (DT_RUN_MODE=test); a level and the registry come from the registration, never the environment")


def seed() -> int:
    """The seed every resample draws from, the project seed 50 unless DT_SEED overrides it; a decision records it, and only the project seed's stands in a verdict."""
    return knob("DT_SEED", STANDARD_SEED)


def resamples() -> int:
    """The resamples a sizing simulation draws, DT_STATS_RESAMPLES, at least the standard's 10,000 outside a declared test; a decision draws what its registration names instead."""
    count = knob("DT_STATS_RESAMPLES", STANDARD_RESAMPLES)
    if count < 1:
        raise ValueError(f"DT_STATS_RESAMPLES={count} draws nothing; a resampled test needs at least one resample, and {STANDARD_RESAMPLES} outside a declared test")
    if not test_mode() and count < STANDARD_RESAMPLES:
        raise ValueError(f"DT_STATS_RESAMPLES={count} is under the floor of {STANDARD_RESAMPLES} resamples outside a declared test mode")
    return count


@dataclass(frozen=True)
class _Draws:
    """The seed, resample count and enumeration limit one computation draws under."""

    seed: int
    resamples: int
    max_exact: int


def _decision_draws(criterion: str, entry: Mapping[str, Any]) -> _Draws:
    """The draws decide() computes under: the resamples and enumeration limit the registration names, moved by DT_STATS_RESAMPLES and DT_STATS_MAX_EXACT only in a declared test, from the seed DT_SEED names."""
    values = {}
    for field, name, _, _ in DRAW_FIELDS:
        value = knob(name, entry[field])
        if value < 1:
            raise ValueError(f"{name}={value} draws nothing; a resampled test needs at least one resample and enumerates at least one pattern")
        if value != entry[field] and not test_mode():
            raise ValueError(f"{name}={value} differs from the {entry[field]} {field} {criterion} registers; outside a declared test a decision draws what its registration names")
        values[field] = value
    return _Draws(seed(), values["resamples"], values["max_exact"])


def _record_draws(criterion: str, entry: Mapping[str, Any]) -> _Draws:
    """The draws a sealed decision is recomputed under: the project seed and the resamples and enumeration limit its registration names, whatever the reader's environment holds."""
    return _Draws(STANDARD_SEED, entry["resamples"], entry["max_exact"])


def _level(design: str) -> float:
    """The level spent at each look of a design, moved only by its own knob in a declared test."""
    _guard_environment()
    if design not in DESIGNS:
        raise ValueError(f"a design is one_look or two_looks, got {design!r}")
    a = knob(LEVEL_KNOBS[design], DESIGNS[design][1])
    if not (math.isfinite(a) and 0.0 < a < 0.5):
        raise ValueError(f"{LEVEL_KNOBS[design]}={a} is no one-sided level; a level lies strictly between 0 and 0.5")
    return a


def _records_runs() -> Path:
    """The records root the sealer seals into, DT_RECORDS_RUNS moving it only in a declared test."""
    _guard_environment()
    return Path(knob("DT_RECORDS_RUNS", "${DT_RECORDS}")).resolve()


def _decision_log_path() -> Path:
    """The file of dated decision lines that registrations stand on, kept beside the registry, DT_DECISION_LOG moving it only in a declared test."""
    _guard_environment()
    return Path(knob("DT_DECISION_LOG", str(PACKAGE / "research" / "decision_lines.md")))


def registry_path() -> Path:
    """The file that registers each sampled criterion, Group 1's questions file version 2; DT_STATS_REGISTRY moves it only in a declared test."""
    _guard_environment()
    moved = os.environ.get("DT_STATS_REGISTRY")
    return Path(moved) if moved else PACKAGE / "research" / "group1_questions_v2.yaml"


def protocol_registries_root() -> Path:
    """The folder whose studies hold protocol registries, each at <study>/registrations/<experiment>.yaml; DT_STATS_PROTOCOL_REGISTRIES moves it only in a declared test."""
    _guard_environment()
    moved = os.environ.get("DT_STATS_PROTOCOL_REGISTRIES")
    return Path(moved) if moved else PACKAGE / "research" / "studies"


def _yaml_file(path: Path, what: str, name: str | None = None) -> Any:
    """A YAML file's contents, refused by its name when the file is absent or is no UTF-8 YAML."""
    import yaml

    if not path.is_file():
        raise ValueError(f"no {what} at {path}")
    try:
        return yaml.safe_load(path.read_bytes().decode("utf-8"))
    except (UnicodeDecodeError, yaml.YAMLError) as error:
        raise ValueError(f"the {what} {name or path} does not parse as UTF-8 YAML: {error}") from error


def _text_field(value: Any) -> bool:
    """Whether a registry field is non-empty text with no surrounding space."""
    return isinstance(value, str) and bool(value) and value == value.strip()


@dataclass(frozen=True)
class _Registry:
    """A protocol registry as it stands: the prefix its criteria carry, its file, the path a decision records and its decision line names, and its contents."""

    prefix: str
    path: Path
    record: str
    data: Mapping[str, Any]


def _protocol_record(path: Path, root: Path) -> str:
    """A protocol registry's path as decisions record it and its decision line names it: inside the package, or under moved/ by its place in a root a declared test moved."""
    resolved = path.resolve()
    return resolved.relative_to(PACKAGE).as_posix() if resolved.is_relative_to(PACKAGE) else f"moved/{resolved.relative_to(root.resolve()).as_posix()}"


def _check_protocol_registry(prefix: str, version: Any, where: str, experiment: str, *, in_tree: bool = True) -> Mapping[str, Any]:
    """One registration of a protocol registry, as it stands or an earlier one it supersedes: its schema and fields, its prefix, its experiment the file's own name, its protocol a path of the package (and, for the registry as it stands, a file of the tree), and its criteria, each an id under the prefix listed once with no anchor of its own, since the registry is their registration; an earlier registration is not checked against the tree again, so a later rename leaves its records standing."""
    fields = set(version) if isinstance(version, Mapping) else set()
    if not isinstance(version, Mapping) or version.get("schema") != PROTOCOL_REGISTRY_SCHEMA or fields - {*PROTOCOL_REGISTRY_FIELDS, "supersedes"} or set(PROTOCOL_REGISTRY_FIELDS) - fields:
        raise ValueError(f"{where} is no {PROTOCOL_REGISTRY_SCHEMA} registry ({', '.join(PROTOCOL_REGISTRY_FIELDS)}, and supersedes when amended)")
    if version["prefix"] != prefix:
        raise ValueError(f"{where} registers the prefix {version['prefix']!r}, not {prefix}")
    if version["experiment"] != experiment:
        raise ValueError(f"{where} registers the experiment {version['experiment']!r}; a registry is the file of its experiment, registrations/{version['experiment']}.yaml")
    for field in ("task_card", "owner", "reviewer"):
        if not _text_field(version[field]):
            raise ValueError(f"{where} names no {field}, got {version[field]!r}")
    protocol = version["protocol"]
    if not _text_field(protocol) or protocol.startswith("/") or os.path.normpath(protocol) != protocol or protocol.split("/")[0] == ".." or (in_tree and not (PACKAGE / protocol).is_file()):
        raise ValueError(f"{where}'s protocol {protocol!r} is no file of the tree named by its path in the package")
    criteria = version["criteria"]
    if not isinstance(criteria, list) or not criteria or any(not isinstance(c, Mapping) for c in criteria):
        raise ValueError(f"{where} lists no criteria")
    ids = [c.get("id") for c in criteria]
    bad = [i for i in ids if not isinstance(i, str) or not CRITERION_ID.fullmatch(i) or not i.startswith(prefix) or i == prefix]
    if bad:
        raise ValueError(f"{where}: every criterion id carries the prefix {prefix} and is a criterion id, got {bad[:3]}")
    if len(set(ids)) != len(ids):
        raise ValueError(f"{where} lists a criterion twice; one id carries one registration")
    anchored = [c["id"] for c in criteria if set(c) & set(ANCHOR_FIELDS)]
    if anchored:
        raise ValueError(f"{where}: {anchored[:3]} carry anchors of their own; a registry's criteria are anchored by the registry's registered decision")
    designs: dict[str, set[str]] = {}
    for c in criteria:
        if c.get("family") is not None:
            designs.setdefault(str(c["family"]), set()).add(str(c.get("design")))
    mixed = sorted(family for family, held in designs.items() if len(held) > 1)
    if mixed:
        raise ValueError(f"{where}: the family {mixed[0]} registers the designs {sorted(designs[mixed[0]])}; a family registers one design, so the level its ranks divide is one")
    return version


def _protocol_registries() -> list[_Registry]:
    """Every protocol registry under the root, each read for its prefix alone: a file that does not parse, or a prefix that is no id start ending on . _ or -, or that begins another registry's, is refused by the registry's path and stops every read, since no id can be shown to lie outside a prefix that cannot be read, so an id is read from at most one registry; the rest of a registry is checked only when one of its criteria is read or it is fixed, so a draft registry whose prefix reads blocks no criterion outside it."""
    root = protocol_registries_root()
    found = []
    for path in sorted(root.glob(PROTOCOL_REGISTRY_GLOB)) if root.is_dir() else []:
        record = _protocol_record(path, root)
        data = _yaml_file(path, "protocol registry", record)
        prefix = data.get("prefix") if isinstance(data, Mapping) else None
        if not isinstance(prefix, str) or not PREFIX.fullmatch(prefix):
            raise ValueError(f"{record} names no prefix (an id start ending on . _ or -), got {prefix!r}")
        found.append(_Registry(prefix=prefix, path=path, record=record, data=data))
    for a, b in itertools.combinations(found, 2):
        if a.prefix.startswith(b.prefix) or b.prefix.startswith(a.prefix):
            raise ValueError(f"{a.record} and {b.record} register the prefixes {a.prefix} and {b.prefix}, one beginning the other; an id is read from one registry")
    return found


def _questions_file_ids() -> set[str]:
    """Every criterion id the questions file registers."""
    data = _yaml_file(registry_path(), "registry")
    questions = data.get("questions") if isinstance(data, dict) else None
    return {c.get("id") for q in questions or [] if isinstance(q, dict) for c in (q.get("criteria") or []) if isinstance(c, dict) and isinstance(c.get("id"), str)}


def _checked(registry: _Registry) -> _Registry:
    """A protocol registry checked whole as it stands, its prefix covering no criterion the questions file registers."""
    covered = sorted(i for i in _questions_file_ids() if i.startswith(registry.prefix))
    if covered:
        raise ValueError(f"{registry.record}'s prefix {registry.prefix} covers criteria the questions file registers ({covered[:3]}); one id carries one registration")
    return dataclasses.replace(registry, data=_check_protocol_registry(registry.prefix, registry.data, registry.record, registry.path.stem))


def _protocol_registry(criterion: str) -> _Registry | None:
    """The protocol registry whose prefix the criterion carries, checked whole, or None when no registry's prefix covers it."""
    held = next((r for r in _protocol_registries() if criterion.startswith(r.prefix)), None)
    return None if held is None else _checked(held)


def _listed(version: Mapping[str, Any], criterion: str) -> dict[str, Any] | None:
    """A criterion's entry in one registration of a protocol registry, None when that registration does not list it."""
    return next((dict(c) for c in version["criteria"] if c.get("id") == criterion), None)


def _check_bar(name: str, value: Any, derivation: Any) -> float:
    """A margin or smallest useful effect that is finite and positive and arrives with the text of its derivation."""
    if value is None or not isinstance(value, (int, float)) or isinstance(value, bool) or not math.isfinite(value) or value <= 0:
        raise ValueError(f"a {name} is a finite positive number, got {value!r}")
    if not isinstance(derivation, str) or not derivation.strip():
        raise ValueError(f"a {name} enters only with its derivation")
    return float(value)


GENERATOR_FIELDS = ("function", "seed_offsets", "draw_step", "seed_span", "data_seeds")


def _check_generator(criterion: str, generator: Any, *, in_tree: bool = True) -> dict[str, Any]:
    """A null-draws registration's generator: the package file and function that make one draw (a function the tree defines, unless an earlier registration is read), the offset each random stream takes from the project seed, the step between consecutive draws' seeds, the consecutive seeds one seeded call consumes, and the seeds, as offsets [low, high), the observed data took; draw d of stream k is made from the project seed plus offset k plus d times the step."""
    if not isinstance(generator, Mapping) or set(generator) != set(GENERATOR_FIELDS):
        raise ValueError(f"{criterion}: a null-draws test registers its generator ({', '.join(GENERATOR_FIELDS)}), got {generator!r}")
    named = GENERATOR_FUNCTION.fullmatch(generator["function"]) if isinstance(generator["function"], str) else None
    if named is None:
        raise ValueError(f"{criterion}: a generator names the package file and the function that make one draw as src/... or tools/...py:function, got {generator['function']!r}")
    path = PACKAGE / named.group(1)
    if in_tree and (not path.is_file() or not re.search(rf"^def {re.escape(named.group(2))}\(", path.read_text(encoding="utf-8"), re.M)):
        raise ValueError(f"{criterion}: {generator['function']} is no function the tree defines")
    def whole(value: Any, low: int) -> bool:
        return not isinstance(value, bool) and isinstance(value, int) and value >= low
    offsets, step, span, data = generator["seed_offsets"], generator["draw_step"], generator["seed_span"], generator["data_seeds"]
    if not isinstance(offsets, list) or not offsets or not all(whole(o, 0) for o in offsets) or len(set(offsets)) != len(offsets):
        raise ValueError(f"{criterion}: seed_offsets lists one distinct non-negative integer per random stream of a draw, got {offsets!r}")
    if not whole(span, 1) or not whole(step, 1) or step < span:
        raise ValueError(f"{criterion}: draw_step is at least seed_span, the consecutive seeds one seeded call consumes, so no draw reuses its neighbour's seeds; got step {step!r}, span {span!r}")
    if not isinstance(data, list) or len(data) != 2 or not all(whole(v, 0) for v in data) or not data[0] < data[1]:
        raise ValueError(f"{criterion}: data_seeds is [low, high), the seed offsets the observed data took, got {data!r}")
    return {"function": generator["function"], "seed_offsets": tuple(offsets), "draw_step": step, "seed_span": span, "data_seeds": tuple(data)}


def _check_seed_ranges(criterion: str, generator: Mapping[str, Any], draws: int) -> None:
    """The seeds N draws take in each stream, refused where two streams' ranges meet or one meets the seeds the observed data took, so no draw shares random numbers with another draw or with the data."""
    step, span = generator["draw_step"], generator["seed_span"]
    ranges = sorted([(o, o + (draws - 1) * step + span, f"stream at offset {o}") for o in generator["seed_offsets"]] + [(*generator["data_seeds"], "observed data")])
    for (lo_a, hi_a, a), (lo_b, hi_b, b) in itertools.pairwise(ranges):
        if lo_b < hi_a:
            raise ValueError(f"{criterion}: at {draws} draws the {a} takes seed offsets [{lo_a}, {hi_a}) and the {b} [{lo_b}, {hi_b}); they meet, so draws would share random numbers")


def _validated(criterion: str, entry: Mapping[str, Any], *, in_tree: bool = True) -> dict[str, Any]:
    """The fields decide() reads from one registered entry, each checked against what its test and claim need."""
    design, test, claim = entry.get("design"), entry.get("test"), entry.get("claim")
    if not isinstance(design, str) or design not in DESIGNS:
        raise ValueError(f"{criterion} registers no look design (one_look or two_looks), got {design!r}")
    if not isinstance(test, str) or test not in TESTS:
        raise ValueError(f"{criterion} registers no test ({', '.join(TESTS)}), got {test!r}")
    if not isinstance(claim, str) or claim not in CLAIMS:
        raise ValueError(f"{criterion}: a claim is below, above or difference, got {claim!r}")
    unit = entry.get("unit")
    if not isinstance(unit, str) or not unit.strip():
        raise ValueError(f"{criterion} registers no unit, the independent unit its sample counts")
    derivation, margin, effect, signed = entry.get("derivation"), entry.get("margin"), entry.get("smallest_effect"), entry.get("signed")
    if test == "null_draws":
        # the null is the registered draws themselves, so the claim names only the tail and no bar stands beside it
        if claim == "difference":
            raise ValueError(f"{criterion}: a null-draws test names its tail, above or below, never a difference")
        if margin is not None or effect is not None:
            raise ValueError(f"{criterion}: a null-draws test's null is its registered draws, so it states no margin and no smallest effect")
        if not isinstance(derivation, str) or not derivation.strip():
            raise ValueError(f"{criterion}: a null-draws test enters only with the derivation of its null")
        if signed not in (None, False):
            raise ValueError(f"{criterion}: a null-draws test is never signed; its claim names the tail")
        signed = False
        generator = _check_generator(criterion, entry.get("generator"), in_tree=in_tree)
    elif entry.get("generator") is not None:
        raise ValueError(f"{criterion}: only a null-draws test registers the generator of its draws")
    elif claim == "difference":
        if margin is not None:
            raise ValueError(f"{criterion}: a difference claim states its smallest useful effect, not a margin")
        effect = _check_bar("smallest useful effect", effect, derivation)
    else:
        if effect is not None:
            raise ValueError(f"{criterion}: a sufficiency claim states its margin, not a smallest useful effect")
        margin = _check_bar("margin", margin, derivation)
    if claim == "below" and test != "null_draws":
        if type(signed) is not bool:
            raise ValueError(f"{criterion}: a claim below its margin registers signed: true or false, got {signed!r}")
    elif signed is not None and signed is not False:
        raise ValueError(f"{criterion}: signed applies only to a claim below its margin; a claim above is a rate or a level and a difference is read from its lower bound")
    statistic = entry.get("statistic")
    if test == "bootstrap":
        if not isinstance(statistic, str) or statistic not in STATISTICS:
            raise ValueError(f"{criterion}: a bootstrap registers its statistic ({', '.join(STATISTICS)}), got {statistic!r}")
    elif statistic is not None:
        raise ValueError(f"{criterion}: only a bootstrap registers a statistic; the {test} test's statistic is fixed")
    clusters = entry.get("clusters")
    if test != "bootstrap" and clusters is not None:
        raise ValueError(f"{criterion}: only a bootstrap registers cluster columns; a {test} table carries {', '.join(TABLE_COLUMNS[test])}")
    if clusters is None:
        clusters = []
    if not isinstance(clusters, list) or any(not isinstance(c, str) or not c or c != c.strip() for c in clusters):
        raise ValueError(f"{criterion}: clusters lists the names of the table's cluster columns from the outermost, got {clusters!r}")
    if len(set(clusters)) != len(clusters) or set(clusters) & set(TABLE_COLUMNS["bootstrap"]):
        raise ValueError(f"{criterion}: each cluster column is named once and is neither unit nor value, got {clusters!r}")
    draws = {}
    for field, _, standard, takes in DRAW_FIELDS:
        value = entry.get(field)
        if value is not None and test not in takes:
            raise ValueError(f"{criterion}: a {test} test draws no {field}; only a {' or '.join(takes)} test registers it")
        if value is None and field in REQUIRED_DRAWS.get(test, ()):
            raise ValueError(f"{criterion}: a {test} test registers its own {field}, the count its protocol names, never the standard's by default")
        floor = TILE_OVERLAP_MIN_RESAMPLES if (test, field) == ("tile_overlap", "resamples") else standard
        if value is not None and (isinstance(value, bool) or not isinstance(value, int) or value < floor):
            raise ValueError(f"{criterion}: {field} is an integer of at least the standard's {floor}, got {value!r}")
        draws[field] = standard if value is None else value
    population = entry.get("population")
    if population is not None:
        looks = DESIGNS[design][0]
        if not isinstance(population, list) or len(population) != looks:
            raise ValueError(f"{criterion}: population lists one entry per look of {design} ({looks}), got {population!r}")
        parsed = []
        for index, item in enumerate(population):
            if isinstance(item, Mapping) and set(item) == {"rule"}:
                if item["rule"] != LOOK2_RULE or looks != 2 or index != 1 or test != "margin_conjunction":
                    raise ValueError(f"{criterion}: a population rule is {LOOK2_RULE}, look 2 of a two-look margin conjunction, read from look 1's decision file; got {item!r} at look {index + 1} of a {test} test under {design}")
                parsed.append((None, LOOK2_RULE))
                continue
            if not isinstance(item, Mapping) or set(item) != {"units", "ids_sha256"}:
                raise ValueError(f"{criterion}: each look's population names its units and ids_sha256, got {item!r}")
            units, digest = item["units"], item["ids_sha256"]
            if isinstance(units, bool) or not isinstance(units, int) or units < 1 or not isinstance(digest, str) or not SHA256.fullmatch(digest):
                raise ValueError(f"{criterion}: a population counts at least one unit and names the lowercase sha256 of its ids, got {item!r}")
            parsed.append((units, digest))
        if looks == 2 and parsed[1][1] != LOOK2_RULE and not parsed[1][0] > parsed[0][0]:
            raise ValueError(f"{criterion}: look 2's population is look 1's with the registered extension beside it, so it counts more than look 1's {parsed[0][0]} units")
        population = tuple(parsed)
        if test == "null_draws":
            _check_seed_ranges(criterion, generator, max(units for units, _ in population) - 1)
    if test == "rate":
        if claim == "difference":
            raise ValueError(f"{criterion}: a rate test reads a claim above or below its margin, never a difference")
        if signed:
            raise ValueError(f"{criterion}: a rate is never a signed gap")
        if not margin < 1.0:
            raise ValueError(f"{criterion}: a rate margin lies strictly between 0 and 1, got {margin}")
    sided = entry.get("sided")
    if sided is not None and (sided != "one" or test != "permutation" or claim != "below" or signed is not False):
        # a one-sided non-inferiority permutation (a recorded decision: GATE-10, FSG-final_scene_golden_gate, RG-02, RG-10): mean(a) less mean(b) below the margin, its null at the margin or above
        raise ValueError(f"{criterion}: sided: one registers a one-sided permutation of a claim below its margin with signed: false, got sided {sided!r} on a {test} {claim} claim, signed {signed!r}")
    if test == "permutation" and claim == "below" and not signed and sided != "one":
        raise ValueError(f"{criterion}: a difference of two arms can be negative; a claim below its margin registers signed: true, or sided: one for a one-sided non-inferiority claim")
    def whole(value: Any, low: int) -> bool:
        return not isinstance(value, bool) and isinstance(value, int) and value >= low
    min_pixels, seed_offset = entry.get("min_pixels"), entry.get("seed_offset")
    if test == "margin_conjunction":
        # A6: every measurable unit's mean bias lies within each counted view's margin on both sides, the registered margin being the cap no view's margin exceeds
        if claim != "below" or signed is not True:
            raise ValueError(f"{criterion}: a margin conjunction claims each unit's bias lies within its views' margins on both sides, so it registers claim below and signed: true")
        if not whole(min_pixels, 1):
            raise ValueError(f"{criterion}: a margin conjunction registers min_pixels, the kept pixels a view needs to count for a unit, got {min_pixels!r}")
    elif min_pixels is not None:
        raise ValueError(f"{criterion}: only a margin conjunction registers min_pixels")
    if test == "tile_overlap":
        # A10: one look at 0.025, the overlap at least its bar, the replicates seeded from the project seed plus the registered offset
        if design != "one_look_0025" or claim != "above":
            raise ValueError(f"{criterion}: a tile overlap is read at one look at 0.025 (one_look_0025) as a claim above its bar, got {design} and {claim}")
        if not margin < 1.0:
            raise ValueError(f"{criterion}: an overlap bar lies strictly between 0 and 1, got {margin}")
        if not whole(seed_offset, 0):
            raise ValueError(f"{criterion}: a tile overlap registers seed_offset, the offset its replicates' seed takes from the project seed, got {seed_offset!r}")
    elif seed_offset is not None:
        raise ValueError(f"{criterion}: only a tile overlap registers seed_offset")
    family = entry.get("family")
    if family is not None:
        if not isinstance(family, str) or not CRITERION_ID.fullmatch(family):
            raise ValueError(f"{criterion}: a family is named by an id of letters, digits, dot, dash and underscore, got {family!r}")
        # a recorded decision: Holm's step-down holds for any dependence among its members, so any one-look test with a valid p may join a family
        if test not in FAMILY_TESTS or design != "one_look":
            raise ValueError(f"{criterion}: a Holm family's members are one-look tests whose p is read whole before any member's level is set ({', '.join(FAMILY_TESTS)}); got {test} under {design}")
    return {"design": design, "test": test, "claim": claim, "margin": margin, "smallest_effect": effect, "derivation": derivation, "signed": bool(signed),
            "statistic": statistic, "unit": unit, "clusters": tuple(clusters), **draws, "population": population, **({"family": family} if family is not None else {}),
            **({"generator": generator} if test == "null_draws" else {}), **({"min_pixels": min_pixels} if test == "margin_conjunction" else {}),
            **({"seed_offset": seed_offset} if test == "tile_overlap" else {}), **({"sided": sided} if sided is not None else {})}


def _registry_record(path: Path) -> str:
    """The registry as a decision records it: its path inside the package, or the bare name of a registry a declared test moved outside it."""
    resolved = path.resolve()
    return resolved.relative_to(PACKAGE).as_posix() if resolved.is_relative_to(PACKAGE) else f"moved/{resolved.name}"


def _entry(criterion: str) -> tuple[dict[str, Any], str]:
    """A criterion's entry read by its id from the registry as it stands, with the registry's recorded path; a missing, unregistered or twice-registered criterion is refused."""
    import yaml

    if not isinstance(criterion, str) or not criterion.strip():
        raise ValueError(f"a criterion is named by its registered id, got {criterion!r}")
    path = registry_path()
    if not path.is_file():
        raise ValueError(f"no registry at {path}; a criterion's design, test, claim and bar are read from its registration, never chosen by the caller")
    data = yaml.safe_load(path.read_bytes().decode("utf-8"))
    questions = data.get("questions") if isinstance(data, dict) else None
    if not isinstance(questions, list):
        raise ValueError(f"{path} carries no questions list")
    found = [c for q in questions if isinstance(q, dict) for c in (q.get("criteria") or []) if isinstance(c, dict) and c.get("id") == criterion]
    registry = _protocol_registry(criterion)
    if registry is not None:
        if found:
            raise ValueError(f"{criterion} is registered in {path} and carries the prefix {registry.prefix} of {registry.record}; one id carries one registration")
        listed = _listed(registry.data, criterion)
        if listed is None:
            raise ValueError(f"{criterion!r} carries the prefix {registry.prefix}, and {registry.record} registers no such criterion")
        return listed, registry.record
    if not found:
        raise ValueError(f"{criterion!r} is not a registered criterion in {path}")
    if len(found) > 1:
        raise ValueError(f"{criterion} is registered {len(found)} times in {path}; one id carries one registration")
    return found[0], _registry_record(path)


def _registration_digest(version: Mapping[str, Any]) -> str:
    """The digest of one registration of a criterion, its entry without the anchor fields, so the decision line that fixes it can carry it."""
    plain = {key: value for key, value in version.items() if key not in ANCHOR_FIELDS}
    return hashlib.sha256(json.dumps(plain, sort_keys=True, separators=(",", ":"), ensure_ascii=False, default=str).encode("utf-8")).hexdigest()


def _registration(criterion: str, version: Mapping[str, Any] | None = None) -> tuple[dict[str, Any], str, str]:
    """A criterion's validated registration, the entry as it stands or an earlier registration it supersedes, with the registry's recorded path and the registration's digest."""
    held = _protocol_registry(criterion) if version is not None else None
    if held is not None:
        return _validated(criterion, version, in_tree=False), held.record, _registration_digest(version)
    entry, registry = _entry(criterion)
    chosen = entry if version is None else version
    return _validated(criterion, chosen, in_tree=version is None), registry, _registration_digest(chosen)


def population_sha256(ids: Sequence[str]) -> str:
    """The digest a registration names a look's unit population by: the sha256 of its unit ids, sorted, each followed by a newline."""
    if isinstance(ids, (str, bytes)) or not isinstance(ids, Sequence) or not all(isinstance(u, str) and u for u in ids) or len(set(ids)) != len(ids):
        raise ValueError("a population is a sequence of distinct non-empty unit ids")
    return hashlib.sha256("".join(f"{unit}\n" for unit in sorted(ids)).encode("utf-8")).hexdigest()


def registered_entry(criterion: str) -> dict[str, Any]:
    """The fields decide() reads for a criterion, validated, from its registration."""
    return _registration(criterion)[0]


def protocol_registration(prefix: str) -> dict[str, Any]:
    """A protocol registry as its decision line fixes it, before its run: every criterion validated as decide() reads it, with its margin or smallest effect and its unit population, so an entry still owing either blocks the anchor; and the path and digest (the registry without registered and supersedes) the line carries."""
    registry = next((r for r in _protocol_registries() if r.prefix == prefix), None)
    if registry is None:
        raise ValueError(f"{prefix!r} is the prefix of no protocol registry under {protocol_registries_root()}")
    registry = _checked(registry)
    families = collections.Counter(c.get("family") for c in registry.data["criteria"] if c.get("family") is not None)
    for entry in registry.data["criteria"]:
        held = _validated(entry["id"], entry)
        if held["population"] is None:
            raise ValueError(f"{entry['id']} in {registry.record} registers no unit population; a registry is fixed with every look's population named")
        if held["test"] == "null_draws":
            # the smallest add-one p is 1/(N + 1), so a member rejects at the family's first Holm step only when N + 1 exceeds the family's size over the design's level
            draws, members, level = held["population"][0][0] - 1, families.get(held.get("family"), 1), DESIGNS[held["design"]][1]
            # compared as exact rationals, so a smallest p equal to the first step's level, 1/140 at 0.05 over 7, is refused rather than accepted by rounding
            if not Fraction(1, draws + 1) < _rational_level(level) / members:
                raise ValueError(f"{entry['id']} in {registry.record} registers {draws} null draws; its smallest p, 1/{draws + 1}, cannot fall below {level}/{members}, so it could never be supported (at least {math.floor(members / _rational_level(level))} draws)")
        elif held["test"] == "sign_flip" and held.get("family") is not None:
            # an exactly enumerated sign-flip test's smallest p is 2^-n, so a member supports at its family's first Holm step only when 2^-n falls below the level over the family's size
            n, members, level = held["population"][0][0], families[held["family"]], DESIGNS[held["design"]][1]
            if 2**n <= held["max_exact"] and not Fraction(1, 2**n) < _rational_level(level) / members:
                need = next(k for k in itertools.count(n) if Fraction(1, 2**k) < _rational_level(level) / members)
                raise ValueError(f"{entry['id']} in {registry.record} registers {n} pairs in a family of {members}; its smallest exact p, 2^-{n}, cannot fall below {level}/{members}, so it could never be supported (at least {need} pairs)")
    return {"prefix": prefix, "registry": registry.record, "registration_sha256": _registration_digest(registry.data), "criteria": len(registry.data["criteria"]),
            "registered": registry.data["registered"]}


def _rational_level(a: float) -> Fraction:
    """A level as the exact rational of the decimal it was registered as, 0.05 as 1/20, for comparisons that must hold at an exact boundary."""
    return Fraction(repr(float(a)))


def _exact_p(p: Any) -> Fraction:
    """A p-value as an exact rational: a Fraction in [0, 1] as it is, any other p checked as _check_p checks it and taken at its exact value."""
    if isinstance(p, Fraction):
        if not 0 <= p <= 1:
            raise ValueError(f"a p-value is a finite number in [0, 1], got {p!r}")
        return p
    return Fraction(_check_p(p))


def _holm_adjusted(ps: Sequence[Fraction]) -> list[Fraction]:
    """Holm's step-down adjusted p-values in exact arithmetic, in the input order: ranked by p with ties kept in input order, rank r carrying the running maximum of (m - r + 1) p capped at 1; a member is rejected at a level exactly when its adjusted p is below it."""
    m = len(ps)
    adjusted: list[Fraction] = [Fraction(0)] * m
    running = Fraction(0)
    for rank, i in enumerate(sorted(range(m), key=lambda j: ps[j])):
        running = max(running, min(Fraction(1), (m - rank) * ps[i]))
        adjusted[i] = running
    return adjusted


def _check_p(p: Any) -> float:
    """A p-value that is a finite number in [0, 1], refused otherwise."""
    if isinstance(p, bool) or not isinstance(p, numbers.Real) or not math.isfinite(p) or not 0.0 <= p <= 1.0:
        raise ValueError(f"a p-value is a finite number in [0, 1], got {p!r}")
    return float(p)


def _rejects(p: float, a: float) -> bool:
    """Whether a p-value rejects its null at a level; a p outside [0, 1] or not finite is refused."""
    _check_p(p)
    if isinstance(a, bool) or not isinstance(a, numbers.Real) or not (math.isfinite(a) and 0.0 < a < 0.5):
        raise ValueError(f"a level lies strictly between 0 and 0.5, got {a!r}")
    return p < a


def _tail(stats: np.ndarray, observed: float, alternative: str) -> np.ndarray:
    """Which statistics are at least as extreme as the observed one in the claimed direction."""
    if alternative not in ("greater", "less"):
        raise ValueError(f"alternative is greater or less, got {alternative!r}")
    scale = max(1.0, abs(observed))
    tol = 1e-12 * scale
    return stats >= observed - tol if alternative == "greater" else stats <= observed + tol


def _edge(inside: Callable[[float], bool], lo: float, hi: float) -> tuple[float, float]:
    """The two adjacent points between which a monotone condition, true at lo and false at hi, turns false, by bisection to the last representable step."""
    if not inside(lo) or inside(hi):
        raise ValueError(f"the condition does not turn between {lo} and {hi}; the test cannot reach its level on this sample")
    while True:
        mid = lo + 0.5 * (hi - lo)
        if not lo < mid < hi:
            return lo, hi
        if inside(mid):
            lo = mid
        else:
            hi = mid


@dataclass(frozen=True)
class _Shift:
    """A resampling null whose every pattern's statistic moves linearly with a shift of the effect, so one draw tests every shifted null."""

    stat0: np.ndarray
    coef: np.ndarray
    observed: float
    exact: bool

    def p(self, delta: float, alternative: str) -> float:
        """The p-value of the null that the effect equals delta, against the given direction."""
        hits = _tail(self.stat0 - delta * self.coef, self.observed - delta, alternative)
        return float(hits.mean()) if self.exact else (1 + int(hits.sum())) / (1 + hits.size)

    def bounds(self, a: float, lo: float, hi: float) -> tuple[float, float]:
        """The one-sided bounds at level a each, the shifts where the greater test stops and the less test starts rejecting."""
        lower = _edge(lambda x: _rejects(self.p(x, "greater"), a), lo, hi)[1]
        upper = _edge(lambda x: not _rejects(self.p(x, "less"), a), lo, hi)[0]
        return lower, upper


def _sample(values: Any, what: str) -> np.ndarray:
    """A finite non-empty one-dimensional sample of real numbers, refused otherwise."""
    if isinstance(values, (str, bytes, Mapping)) or not isinstance(values, (Sequence, np.ndarray)):
        raise ValueError(f"{what} takes a sequence of numbers, got {type(values).__name__}")
    raw = np.asarray(values)
    if raw.dtype.kind not in "iuf":
        raise ValueError(f"{what} takes real numbers, got values of dtype {raw.dtype}")
    arr = raw.astype(float)
    if arr.ndim != 1 or arr.size == 0:
        raise ValueError(f"{what} takes a non-empty one-dimensional sample, got shape {arr.shape}")
    if not np.all(np.isfinite(arr)):
        raise ValueError(f"{what} refuses non-finite values (nan or inf)")
    return arr


def _binomial_sum(first: int, last: int, n: int, p: float) -> float:
    """The chance that a count binomial with n trials and rate p lies in first..last, summed as exact integers over the rate's own binary fraction and rounded once at the end, so it neither overflows nor cancels at any number of trials."""
    num, den = float(p).as_integer_ratio()
    rest = den - num
    if rest == 0:
        return 1.0 if last == n else 0.0
    term = math.comb(n, first) * num**first * rest ** (n - first)
    total = 0
    for k in range(first, last + 1):
        total += term
        if k < last:
            term = term * (n - k) * num // ((k + 1) * rest)
    return total / den**n


def _binomial_tail(successes: int, n: int, p: float) -> float:
    """P(X >= successes) for X binomial with n trials and rate p, as the exact sum of the upper terms, which stays finite at any number of trials."""
    if not 0 <= successes <= n:
        raise ValueError(f"successes {successes} outside 0..{n}")
    if not math.isfinite(p):
        raise ValueError(f"a rate is finite, got {p}")
    if successes == 0:
        return 1.0
    if p <= 0.0:
        return 0.0
    if p >= 1.0:
        return 1.0
    return _binomial_sum(successes, n, n, p)


def _binomial_lower(successes: int, n: int, p: float) -> float:
    """P(X <= successes) for X binomial with n trials and rate p, as the exact sum of the lower terms, never as one minus the upper tail, which cancels where the lower tail is small."""
    if not 0 <= successes <= n:
        raise ValueError(f"successes {successes} outside 0..{n}")
    if not math.isfinite(p):
        raise ValueError(f"a rate is finite, got {p}")
    if successes == n or p <= 0.0:
        return 1.0
    if p >= 1.0:
        return 0.0
    return _binomial_sum(0, successes, n, p)


def _binomial_p(successes: int, n: int, p0: float, *, alternative: str) -> float:
    """The exact one-sided binomial p-value against the rate p0: greater tests a rate above p0, less a rate below it."""
    if alternative == "greater":
        return _binomial_tail(successes, n, p0)
    if alternative == "less":
        return _binomial_lower(successes, n, p0)
    raise ValueError(f"alternative is greater or less, got {alternative!r}")


def _clopper_pearson(successes: int, n: int, a: float) -> tuple[float, float]:
    """The exact one-sided Clopper-Pearson bounds of a rate at level a each."""
    lower = 0.0 if successes == 0 else _edge(lambda r: _binomial_tail(successes, n, r) < a, 0.0, 1.0)[1]
    upper = 1.0 if successes == n else _edge(lambda r: _binomial_lower(successes, n, r) > a, 0.0, 1.0)[1]
    return lower, upper


def _claim_p(p_at: Callable[[float, str], float], entry: Mapping[str, Any]) -> float:
    """The p-value of the null a claim must reject: no effect for a difference, the margin for a sufficiency claim, both margins of a signed gap."""
    claim, m = entry["claim"], entry["margin"]
    if claim == "difference":
        return p_at(0.0, "greater")
    if claim == "above":
        return p_at(m, "greater")
    if entry["signed"]:
        return max(p_at(m, "less"), p_at(-m, "greater"))
    return p_at(m, "less")


def _zero_miss(rate: float, a: float) -> int:
    """The fewest independent successes with no miss whose exact p-value against the rate is below the level."""
    if isinstance(rate, bool) or not isinstance(rate, numbers.Real) or not 0.0 < rate < 1.0:
        raise ValueError(f"a rate bar lies strictly between 0 and 1, got {rate!r}")
    n = 1
    while rate**n >= a:
        n += 1
    return n


def _min_pairs(a: float) -> int:
    """The fewest pairs at which an exact one-sided sign-flip test can give a p-value below the level."""
    n = 1
    while 0.5**n >= a:
        n += 1
    return n


def _min_split(a: float) -> tuple[int, int]:
    """The smallest balanced split of units at which an exact one-sided permutation test can give a p-value below the level."""
    n = 2
    while 1.0 / math.comb(n, n // 2) >= a:
        n += 1
    return n // 2, n - n // 2


def _rate(data: Any, entry: Mapping[str, Any], a: float, draws: _Draws) -> dict[str, Any]:
    """An exact binomial test of (successes, n) against the margin, with exact Clopper-Pearson bounds."""
    if isinstance(data, (str, bytes, Mapping)) or not isinstance(data, Sequence) or len(data) != 2:
        raise ValueError(f"a rate test takes (successes, n), got {data!r}")
    for value in data:
        if isinstance(value, bool) or not isinstance(value, numbers.Integral):
            raise ValueError(f"a rate's successes and n are integers, got {value!r}")
    successes, n = int(data[0]), int(data[1])
    if n <= 0 or not 0 <= successes <= n:
        raise ValueError(f"a rate needs 0 <= successes <= n with n > 0, got {successes} of {n}")
    lower, upper = _clopper_pearson(successes, n, a)
    p = _claim_p(lambda x, alternative: _binomial_p(successes, n, x, alternative=alternative), entry)
    return {"estimate": successes / n, "lower": lower, "upper": upper, "p": p, "n": n, "exact": True, "draws": None, "levels": (), "arms": None}


def _sign_flip(data: Any, entry: Mapping[str, Any], a: float, draws: _Draws) -> dict[str, Any]:
    """The paired sign-flip test of the mean difference over the independent units, exact when the patterns fit and seeded Monte Carlo otherwise, with bounds from the same test inverted."""
    d = _sample(data, "a sign-flip test")
    n = d.size
    need = _min_pairs(a)
    if n < need:
        raise ValueError(f"{n} pairs cannot reach the level {a}; a sign-flip test needs at least {need}, so register the cell as an estimate")
    if entry["claim"] == "below" and not entry["signed"] and np.any(d < 0):
        raise ValueError("an unsigned gap cannot be negative; register signed: true for a gap that can be")
    if 2**n <= draws.max_exact:
        signs, exact = np.array(list(itertools.product((1.0, -1.0), repeat=n))), True
    else:
        signs, exact = np.random.default_rng(draws.seed).choice((1.0, -1.0), size=(draws.resamples, n)), False
    null = _Shift((signs * d).mean(axis=1), signs.mean(axis=1), float(d.mean()), exact)
    span = float(d.max() - d.min()) + 1.0
    lower, upper = null.bounds(a, float(d.min()) - span, float(d.max()) + span)
    if entry["claim"] == "below" and not entry["signed"]:
        # the mean of gaps that cannot be negative cannot be either, so the tie tolerance of the test never carries its lower bound under 0
        lower = max(lower, 0.0)
    return {"estimate": null.observed, "lower": lower, "upper": upper, "p": _claim_p(null.p, entry), "n": n, "exact": exact, "draws": int(signs.shape[0]),
            "levels": (), "arms": None}


def _permutation(data: Any, entry: Mapping[str, Any], a: float, draws: _Draws) -> dict[str, Any]:
    """The two-sample permutation test of mean(a) minus mean(b) over the independent units, exact over every split when it fits and seeded Monte Carlo otherwise, with bounds from the same test inverted."""
    if isinstance(data, (str, bytes, Mapping)) or not isinstance(data, Sequence) or len(data) != 2:
        raise ValueError("a permutation test takes (a, b), the units of each arm")
    x, y = _sample(data[0], "a permutation test's first arm"), _sample(data[1], "a permutation test's second arm")
    na, nb = x.size, y.size
    n = na + nb
    splits = math.comb(n, na)
    if not 1.0 / splits < a:
        raise ValueError(f"{na} against {nb} units cannot reach the level {a}; an exact permutation test needs more units, so register the cell as an estimate")
    pooled = np.concatenate([x, y])
    if splits <= draws.max_exact:
        first, exact = np.array(list(itertools.combinations(range(n), na))), True
    else:
        rng = np.random.default_rng(draws.seed)
        first, exact = np.array([rng.permutation(n)[:na] for _ in range(draws.resamples)]), False
    total = pooled.sum()
    s1 = pooled[first].sum(axis=1)
    k = (first < na).sum(axis=1)
    null = _Shift(s1 / na - (total - s1) / nb, k / na - (na - k) / nb, float(x.mean() - y.mean()), exact)
    span = float(pooled.max() - pooled.min()) + 1.0
    lower, upper = null.bounds(a, float(x.min() - y.max()) - span, float(x.max() - y.min()) + span)
    return {"estimate": null.observed, "lower": lower, "upper": upper, "p": _claim_p(null.p, entry), "n": n, "exact": exact, "draws": int(first.shape[0]),
            "levels": (), "arms": (na, nb)}


def _draw(groups: list, rng: np.random.Generator) -> np.ndarray:
    """One nested resample: each level's groups drawn with replacement, then the units of every drawn group."""
    picked = rng.integers(0, len(groups), size=len(groups))
    parts = []
    for j in picked:
        node = groups[j]
        parts.append(node[rng.integers(0, node.size, size=node.size)] if isinstance(node, np.ndarray) else _draw(node, rng))
    return np.concatenate(parts)


def _nest(index: np.ndarray, levels: list[np.ndarray]) -> list:
    """The units under index grouped by the outermost remaining level, recursively, leaves being arrays of unit positions."""
    labels = levels[0][index]
    groups = [index[labels == c] for c in dict.fromkeys(labels.tolist())]
    if len(levels) == 1:
        return groups
    return [_nest(g, levels[1:]) for g in groups]


def _label(value: Any, what: str) -> Any:
    """A unit id or cluster label, which is a string or an integer."""
    if isinstance(value, bool) or not isinstance(value, (str, numbers.Integral)):
        raise ValueError(f"{what} is a string or an integer, got {value!r}")
    return value if isinstance(value, str) else int(value)


def _rows(data: Any) -> tuple[np.ndarray, list[Any], list[np.ndarray]]:
    """The values, unit ids and cluster levels of bootstrap rows, each row {unit, value, clusters} with clusters listed from the outermost; repeated units, non-finite values, uneven or single-cluster levels and an inner cluster spanning two outer ones are refused."""
    if isinstance(data, (str, bytes, Mapping)) or not isinstance(data, Sequence):
        raise ValueError("a bootstrap takes rows, each a mapping of unit, value and optional clusters")
    if len(data) < 2:
        raise ValueError("a bootstrap needs at least two units")
    ids, values, paths = [], [], []
    for i, row in enumerate(data):
        if not isinstance(row, Mapping):
            raise ValueError(f"bootstrap row {i} is not a mapping of unit, value and clusters")
        extra = set(row) - {"unit", "value", "clusters"}
        if extra:
            raise ValueError(f"bootstrap row {i} carries unknown fields {sorted(map(str, extra))}")
        if "unit" not in row:
            raise ValueError(f"every row names its unit; row {i} does not")
        ids.append(_label(row["unit"], "a unit id"))
        value = row.get("value")
        if isinstance(value, bool) or not isinstance(value, numbers.Real) or not math.isfinite(value):
            raise ValueError(f"row {i} ({ids[-1]!r}) carries no finite value, got {value!r}")
        values.append(float(value))
        path = row.get("clusters", ())
        if isinstance(path, (str, bytes)) or not isinstance(path, Sequence):
            raise ValueError(f"row {i} lists its clusters from the outermost as a sequence, got {path!r}")
        paths.append(tuple(_label(c, "a cluster label") for c in path))
    if len(set(ids)) != len(ids):
        raise ValueError("unit ids repeat, so rows would stand in for units; pass one row per independent unit")
    depth = len(paths[0])
    if any(len(p) != depth for p in paths):
        raise ValueError("every unit names its cluster at every level")
    levels = []
    for j in range(depth):
        labels = [p[j] for p in paths]
        codes = {label: c for c, label in enumerate(dict.fromkeys(labels))}
        if len(codes) < 2:
            raise ValueError("a cluster level with a single cluster cannot be resampled; drop the level or add clusters")
        if j:
            parents: dict[Any, set[Any]] = {}
            for p in paths:
                parents.setdefault(p[j], set()).add(p[j - 1])
            spanning = {label: outer for label, outer in parents.items() if len(outer) > 1}
            if spanning:
                label, outer = next(iter(spanning.items()))
                raise ValueError(f"cluster {label!r} at level {j + 1} spans {len(outer)} clusters of the level outside it; label every cluster uniquely across the sample")
        levels.append(np.array([codes[label] for label in labels]))
    return np.array(values), ids, levels


def _bootstrap(data: Any, entry: Mapping[str, Any], a: float, draws: _Draws) -> dict[str, Any]:
    """The seeded percentile bootstrap of the registered statistic over the independent units, nested over the listed cluster levels, with its one-sided bounds and the add-one share of replicates on the null's side as its p-value."""
    values, ids, levels = _rows(data)
    outer = int(levels[0].max()) + 1 if levels else int(values.size)
    need = _min_pairs(a)
    if outer < need:
        what = "clusters at the outermost level" if levels else "units"
        raise ValueError(f"{outer} {what} cannot reach the level {a}; a bootstrap resamples at least {need}, the floor of an exact sign-flip test of the same mean, so register the cell as an estimate")
    name = entry["statistic"]
    if entry["claim"] == "below" and not entry["signed"] and name not in NONNEGATIVE and np.any(values < 0):
        raise ValueError(f"an unsigned gap cannot be negative; register signed: true, or a statistic that cannot be negative ({', '.join(NONNEGATIVE)})")
    statistic = STATISTICS[name]
    rng = np.random.default_rng(draws.seed)
    count = draws.resamples
    tree = _nest(np.arange(values.size), levels) if levels else None
    replicates = np.empty(count)
    for i in range(count):
        idx = _draw(tree, rng) if tree is not None else rng.integers(0, values.size, size=values.size)
        replicates[i] = statistic(values[idx])
    if not np.all(np.isfinite(replicates)):
        raise ValueError(f"the statistic {name} gave a non-finite replicate")
    ordered = np.sort(replicates)
    # the most replicates on the null's side that still reject, computed as the p-value is, so a bound and its p-value agree exactly
    k = int(np.count_nonzero((1 + np.arange(count + 1)) / (1 + count) < a)) - 1
    if k < 0:
        raise ValueError(f"{count} resamples cannot reach the level {a}, since the add-one p-value is never under 1 / {1 + count}")

    def p_at(delta: float, alternative: str) -> float:
        """The add-one share of replicates on the null's side of delta, never 0."""
        side = replicates <= delta if alternative == "greater" else replicates >= delta
        return (1 + int(np.count_nonzero(side))) / (1 + count)

    return {"estimate": statistic(values), "lower": float(ordered[k]), "upper": float(ordered[count - 1 - k]), "p": _claim_p(p_at, entry), "n": int(values.size),
            "exact": False, "draws": count, "levels": tuple(int(level.max()) + 1 for level in levels), "arms": None}


def _number(text: str, what: str) -> float:
    """A table cell that writes a finite decimal number, refused otherwise."""
    if not NUMBER.fullmatch(text):
        raise ValueError(f"{what} is a decimal number, got {text!r}; nan, inf and every other spelling are refused")
    value = float(text)
    if not math.isfinite(value):
        raise ValueError(f"{what} {text!r} is not finite")
    return value


def _parse_table(raw: bytes, entry: Mapping[str, Any], *, empty: bool = False) -> list[dict[str, str]]:
    """The rows of a per-unit table, one per independent unit with exactly its test's columns and no empty cell but where its test allows one, ordered by unit id so the reading follows from the rows and never from their order; empty admits a table with a header and no row."""
    test = entry["test"]
    columns = (*TABLE_COLUMNS[test], *entry["clusters"])
    try:
        lines = list(csv.reader(io.StringIO(raw.decode("utf-8"), newline=""), strict=True))
    except (UnicodeDecodeError, csv.Error) as error:
        raise ValueError(f"a {test} table is UTF-8 CSV: {error}") from error
    if not lines:
        raise ValueError(f"a {test} table carries a header of {', '.join(columns)}; the file is empty")
    header, body = lines[0], lines[1:]
    if len(set(header)) != len(header):
        raise ValueError(f"a {test} table names each column once, got {header}")
    missing, extra = [c for c in columns if c not in header], [c for c in header if c not in columns]
    if missing or extra:
        raise ValueError(f"a {test} table carries exactly the columns {', '.join(columns)}; missing {missing}, extra {extra}")
    if not body:
        if empty:
            return []
        raise ValueError(f"a {test} table carries one row per independent unit; it has none")
    rows = []
    optional = OPTIONAL_CELLS.get(test, ())
    for number, cells in enumerate(body, start=1):
        if len(cells) != len(header):
            raise ValueError(f"row {number} of the {test} table carries {len(cells)} cells against {len(header)} columns")
        if any((not cell and column not in optional) or cell != cell.strip() for column, cell in zip(header, cells)):
            raise ValueError(f"row {number} of the {test} table carries an empty cell or one with surrounding space: {cells}")
        rows.append(dict(zip(header, cells)))
    ids = [row["unit"] for row in rows]
    if len(set(ids)) != len(ids):
        repeated = sorted({u for u in ids if ids.count(u) > 1})
        raise ValueError(f"unit ids repeat ({repeated[:3]}), so rows would stand in for units; a table carries one row per independent unit")
    return sorted(rows, key=lambda row: row["unit"])


def _margin_cells(rows: Sequence[Mapping[str, str]], entry: Mapping[str, Any], look: int) -> dict[str, Any]:
    """A margin-conjunction table as A6 reads it: one cell per member (a prim, a host cell or the remainder) and view of the registered grid, with the look whose views it belongs to, its mean signed reading in camera sigma (empty exactly where it keeps no pixel), its view's margin (positive and never above the registered cap), its kept pixels, and the patches within R of its member (remainder, none, or patch ids separated by ;), the same on every view of the member."""
    cells, near = [], {}
    for row in rows:
        unit = row["unit"]
        if not WHOLE.fullmatch(row["look"]) or not 1 <= int(row["look"]) <= look:
            raise ValueError(f"cell {unit!r} belongs to look {row['look']!r}; a table read at look {look} carries the views of looks 1 to {look}")
        if not WHOLE.fullmatch(row["pixels"]):
            raise ValueError(f"cell {unit!r} keeps {row['pixels']!r} pixels; a pixel count is a whole number")
        pixels = int(row["pixels"])
        if (row["value"] == "") != (pixels == 0):
            raise ValueError(f"cell {unit!r} keeps {pixels} pixels with reading {row['value']!r}; a cell has a reading exactly where it keeps a pixel")
        margin = _number(row["margin"], f"cell {unit!r}'s margin")
        if not 0.0 < margin <= entry["margin"]:
            raise ValueError(f"cell {unit!r} reads against a margin of {margin}; a view's margin is positive and never above the registered {entry['margin']}")
        names = row["near"].split(";")
        if row["near"] not in (REMAINDER, NO_PATCH) and any(not CRITERION_ID.fullmatch(n) or n in (REMAINDER, NO_PATCH) for n in names):
            raise ValueError(f"cell {unit!r} names {row['near']!r} near its member; near is remainder, none, or the ids of the patches within R separated by ;")
        if near.setdefault(row["member"], row["near"]) != row["near"]:
            raise ValueError(f"member {row['member']!r} names {near[row['member']]!r} and {row['near']!r} near it; the patches within R of a member are fixed by the stage")
        cells.append((row["member"], int(row["look"]), None if pixels == 0 else _number(row["value"], f"cell {unit!r}'s reading"), margin, pixels))
    if not any(c[1] == look for c in cells):
        raise ValueError(f"the table carries no view of look {look}; look {look} reads its own views beside the earlier looks'")
    if sum(v == REMAINDER for v in near.values()) > 1:
        raise ValueError("more than one member is named the remainder; the remainder is one unit")
    return {"cells": cells, "near": near, "look": look}


def _tile_cells(rows: Sequence[Mapping[str, str]]) -> tuple[np.ndarray, np.ndarray]:
    """A tile-overlap table as A10 reads it: one row per tile of the comparison window, its intersection and union pixel counts, whole numbers with the intersection never above the union, and some union in the window."""
    inter, union = [], []
    for row in rows:
        if not WHOLE.fullmatch(row["intersection"]) or not WHOLE.fullmatch(row["union"]) or int(row["intersection"]) > int(row["union"]):
            raise ValueError(f"tile {row['unit']!r} counts {row['intersection']!r} and {row['union']!r}; a tile's intersection and union are pixel counts, the intersection never above the union")
        inter.append(int(row["intersection"]))
        union.append(int(row["union"]))
    if not sum(union):
        raise ValueError("no tile of the window holds a pixel either mask scores; the overlap is not defined")
    return np.asarray(inter, dtype=np.float64), np.asarray(union, dtype=np.float64)


def _table_data(rows: Sequence[Mapping[str, str]], entry: Mapping[str, Any], look: int = 1) -> Any:
    """A parsed table as its test reads it: (successes, n) for a rate, the paired differences for a sign flip, the values of arms a and b for a permutation, rows of unit, value and clusters for a bootstrap, the cells of looks 1 to look for a margin conjunction, and per-tile intersections and unions for a tile overlap."""
    test = entry["test"]
    if test == "margin_conjunction":
        return _margin_cells(rows, entry, look)
    if test == "tile_overlap":
        return _tile_cells(rows)
    if test == "rate":
        bad = next((row for row in rows if row["success"] not in ("0", "1")), None)
        if bad is not None:
            raise ValueError(f"unit {bad['unit']!r}: a rate table's success is 0 or 1, got {bad['success']!r}")
        return (sum(row["success"] == "1" for row in rows), len(rows))
    if test == "sign_flip":
        return [_number(row["difference"], f"unit {row['unit']!r}'s difference") for row in rows]
    if test == "null_draws":
        bad = next((row for row in rows if row["role"] not in ROLES), None)
        if bad is not None:
            raise ValueError(f"unit {bad['unit']!r}: a null-draws table's role is observed or null, got {bad['role']!r}")
        observed = [row for row in rows if row["role"] == "observed"]
        nulls = [_number(row["value"], f"draw {row['unit']!r}'s value") for row in rows if row["role"] == "null"]
        if len(observed) != 1 or not nulls:
            raise ValueError(f"a null-draws table carries one observed row and its null draws, got {len(observed)} observed and {len(nulls)} draws")
        if observed[0]["unit"] != "observed":
            raise ValueError(f"a null-draws table names its observed row observed, got {observed[0]['unit']!r}")
        # each draw is named by the index its registered seeds come from, so draws 0 to N-1 are exactly the ones the generator makes again
        index = [DRAW_ID.fullmatch(row["unit"]) for row in rows if row["role"] == "null"]
        if any(m is None for m in index) or sorted(int(m.group(1)) for m in index) != list(range(len(index))):
            raise ValueError(f"a null-draws table names its draws d0 to d{len(index) - 1}, the ids that tie each draw to its registered seeds; draws outside them have no registered seeds")
        return (_number(observed[0]["value"], f"the observed row {observed[0]['unit']!r}'s value"), nulls)
    if test == "permutation":
        bad = next((row for row in rows if row["arm"] not in ARMS), None)
        if bad is not None:
            raise ValueError(f"unit {bad['unit']!r}: a permutation table's arm is a or b, got {bad['arm']!r}")
        arms = [[_number(row["value"], f"unit {row['unit']!r}'s value") for row in rows if row["arm"] == arm] for arm in ARMS]
        if not all(arms):
            raise ValueError("a permutation table carries units of both arms, a and b")
        return tuple(arms)
    return [{"unit": row["unit"], "value": _number(row["value"], f"unit {row['unit']!r}'s value"), "clusters": [row[c] for c in entry["clusters"]]} for row in rows]


def _attempt_root() -> Path | None:
    """The attempt folder DT_ATTEMPT_ROOT names, resolved, or None when it is unset; a name that is no folder is refused."""
    raw = os.environ.get("DT_ATTEMPT_ROOT")
    if not raw:
        return None
    root = Path(raw).resolve()
    if not root.is_dir():
        raise ValueError(f"DT_ATTEMPT_ROOT={raw} is no folder")
    return root


def _locate(table: Any) -> tuple[Path, str]:
    """A table's file and the record path a decision names it by, attempt/ and its path inside the attempt root; a table outside that root is refused outside a declared test."""
    if isinstance(table, bool) or not isinstance(table, (str, os.PathLike)):
        raise ValueError(f"a decision reads its per-unit table from a file named by its path, got {type(table).__name__}")
    path = Path(table)
    if not path.is_file():
        raise ValueError(f"no table file at {path}")
    resolved = path.resolve()
    root = _attempt_root()
    if root is not None and resolved.is_relative_to(root):
        return resolved, ATTEMPT_PREFIX + resolved.relative_to(root).as_posix()
    if not test_mode():
        raise ValueError(f"the table {path} lies outside the attempt root DT_ATTEMPT_ROOT names ({root or 'unset'}); a decision reads a table its attempt holds, so its record can hold it too")
    return resolved, OUTSIDE_PREFIX + resolved.name


def _null_draws(data: Any, entry: Mapping[str, Any], a: float, draws: _Draws) -> dict[str, Any]:
    """An observed statistic ranked among its own registered null draws: the add-one p that a draw lies at or beyond the observed on the registered tail, exact under the draws' exchangeability; its estimate and both bounds are the observed statistic, since the uncertainty lives in p."""
    observed, nulls = data
    v = np.asarray(nulls, dtype=float)
    beyond = int((v >= observed).sum()) if entry["claim"] == "above" else int((v <= observed).sum())
    return {"estimate": float(observed), "lower": float(observed), "upper": float(observed), "p": (1 + beyond) / (v.size + 1), "p_exact": Fraction(1 + beyond, v.size + 1),
            "n": int(v.size), "exact": True, "draws": None, "levels": (), "arms": None}


def _flip_p(d: np.ndarray, draws: _Draws) -> tuple[float, bool]:
    """The one-sided sign-flip p that the mean of d exceeds 0, exact over every sign vector while they number at most the registered enumeration limit, else over the registered count of sign vectors seeded from the project seed with the observed one counted; drawn in blocks of DT_STATS_FLIP_BLOCK, which change neither count."""
    n = d.size
    observed = float(d.mean())
    block = knob("DT_STATS_FLIP_BLOCK", 65536)
    if block < 1:
        raise ValueError(f"DT_STATS_FLIP_BLOCK={block} holds no sign vector")
    hits = 0
    if 2**n <= draws.max_exact:
        bits = np.arange(n, dtype=np.int64)
        for start in range(0, 2**n, block):
            index = np.arange(start, min(2**n, start + block), dtype=np.int64)
            hits += int(_tail((((index[:, None] >> bits[None, :]) & 1) * 2.0 - 1.0) @ d / n, observed, "greater").sum())
        return hits / 2**n, True
    rng = np.random.default_rng(draws.seed)
    for start in range(0, draws.resamples, block):
        # uniform doubles rather than bounded integers, so the stream a block draws is the same however the blocks are cut
        signs = np.where(rng.random((min(block, draws.resamples - start), n)) < 0.5, 1.0, -1.0)
        hits += int(_tail(signs @ d / n, observed, "greater").sum())
    return (1 + hits) / (1 + draws.resamples), False


def _greater_p(d: np.ndarray, draws: _Draws) -> tuple[float, bool]:
    """A6's one-sided p that the mean of d exceeds 0: the larger of the sign-flip test's on the mean and the sign test's on the signs, which needs no symmetry and counts a zero against the claim; both give 2^-k when all k values are positive, and a sign test of 1 leaves the larger 1 whatever the sign flip gives."""
    n = d.size
    positive = int((d > 0).sum())
    if positive == n:
        return 0.5**n, True
    sign = _binomial_tail(positive, n, 0.5)
    if sign >= 1.0:
        return 1.0, True
    flip, exact = _flip_p(d, draws)
    return max(flip, sign), exact


def _margin_read(cells: Sequence[tuple], near: Mapping[str, str], through: int, keep: Mapping[str, dict], a: float, draws: _Draws, min_pixels: int) -> tuple[dict[str, dict], bool]:
    """Every member through look `through` as A6 reads it: its counted views (at least min_pixels kept), its readings scaled by their views' margins, measurable at the fewest counted views an exact sign-flip test needs to reach the level, both p-values, Holm's step-down across the measurable members this look reads, and its reading; a member in keep was resolved at an earlier look and is not read again."""
    held: dict[str, list] = collections.defaultdict(list)
    for member, look, value, margin, pixels in cells:
        if look <= through:
            held[member].append((value, margin, pixels))
    need = _min_pairs(a)
    rows, exact = {}, True
    for member in sorted(near):
        views = held.get(member, [])
        counted = [(v, b) for v, b, px in views if px >= min_pixels]
        # a member that reads beyond its view's margin at any pixel count but is not measurable needs closer views, and blocks a pass until it is judged
        beyond = any(px >= 1 and abs(v) >= b for v, b, px in views)
        z = np.array([v / b for v, b in counted], dtype=float)
        row = {"member": member, "near": near[member], "counted_views": len(counted), "measurable": len(counted) >= need, "beyond_margin_unjudged": False,
               "mean_sigma": float(np.mean([v for v, _ in counted])) if counted else None, "mean_over_margin": float(z.mean()) if counted else None,
               "spread_over_margin": float(z.std(ddof=1)) if len(counted) > 1 else None,
               "p_supported": None, "p_contradicted": None, "holm_rank": None, "holm_level": None, "read_at_look": None, "reading": "no_reading"}
        if member in keep:
            row = dict(keep[member])
        elif row["measurable"]:
            (up, e1), (lo, e2) = _greater_p(1.0 - z, draws), _greater_p(z + 1.0, draws)
            (over, e3), (under, e4) = _greater_p(z - 1.0, draws), _greater_p(-z - 1.0, draws)
            row.update(p_supported=max(up, lo), p_contradicted=min(1.0, 2.0 * min(over, under)), read_at_look=through)
            exact = exact and e1 and e2 and e3 and e4
        else:
            row["beyond_margin_unjudged"] = beyond
        rows[member] = row
    judged = sorted((r for m, r in rows.items() if r["measurable"] and m not in keep), key=lambda r: (r["p_contradicted"], r["member"]))
    # the one Holm, holm()'s, compared exactly: a member is contradicted when its adjusted p lies below the look's level
    adjusted, alpha = _holm_adjusted([_exact_p(r["p_contradicted"]) for r in judged]), _rational_level(a)
    for rank, (row, held) in enumerate(zip(judged, adjusted), start=1):
        row.update(holm_rank=rank, holm_level=a / (len(judged) - rank + 1),
                   reading="contradicted" if held < alpha else ("supported" if _exact_p(row["p_supported"]) < alpha else "not_resolved"))
    return rows, exact


def _margin_conjunction(data: Mapping[str, Any], entry: Mapping[str, Any], a: float, draws: _Draws) -> dict[str, Any]:
    """A6's scene reading at its look: each measurable member supported when both one-sided tests against its views' margins reject, with no adjustment since the scene is supported only when every one is; contradicted under Holm across the measurable members read at that look on twice the smaller p of lying beyond either margin; a member resolved at look 1 never read again; the scene contradicted when any member is, supported when every measurable member is, none awaits closer views and the floor holds (the remainder measurable and each patch with a measurable member near it), or exactly when every reading is 0 and one view counts; its p the largest supported p of its measurable members, 1 where the claim is blocked."""
    cells, near, look = data["cells"], data["near"], data["look"]
    keep: dict[str, dict] = {}
    exact = True
    for through in range(1, look + 1):
        rows, done = _margin_read(cells, near, through, keep, a, draws, entry["min_pixels"])
        exact = exact and done
        keep = {m: r for m, r in rows.items() if r["reading"] in ("supported", "contradicted")}
    measurable = [r for r in rows.values() if r["measurable"]]
    patches = {p for v in near.values() if v not in (REMAINDER, NO_PATCH) for p in v.split(";")}
    floor = any(r["near"] == REMAINDER for r in measurable) and all(any(p in r["near"].split(";") for r in measurable) for p in patches)
    if all(cell[2] == 0.0 for cell in cells if cell[2] is not None):
        # identical frames read 0 exactly on every member, so the scene is supported exactly with one counted view and needs no floor
        p = 0.0 if any(r["counted_views"] for r in rows.values()) else 1.0
    elif any(r["reading"] == "contradicted" for r in measurable) or not measurable or not floor or any(r["beyond_margin_unjudged"] for r in rows.values()):
        p = 1.0
    else:
        p = max(r["p_supported"] for r in measurable)
    contradicted, rejects = any(r["reading"] == "contradicted" for r in measurable), _exact_p(p) < _rational_level(a)
    reading = "contradicted" if contradicted else ("supported" if rejects else "not_resolved")
    farthest = max(measurable, key=lambda r: (abs(r["mean_over_margin"]), r["member"]), default=None)
    estimate = farthest["mean_over_margin"] if farthest else 0.0
    return {"estimate": estimate, "lower": estimate, "upper": estimate, "p": p, "n": len(measurable), "exact": exact, "draws": None if exact else draws.resamples, "levels": (),
            "arms": None, "reading": reading, "rejects": rejects, "members": tuple(rows[m] for m in sorted(rows))}


def _percentile_rank(ordered: np.ndarray, bar: float) -> float:
    """The level at which the replicates' linearly interpolated percentiles, as np.percentile reads them, reach the bar: 0 when the smallest is at or above it, 1 when the largest is under it."""
    if ordered[0] >= bar:
        return 0.0
    if ordered[-1] < bar:
        return 1.0
    j = int(np.searchsorted(ordered, bar, side="left"))
    return float(((j - 1) + (bar - ordered[j - 1]) / (ordered[j] - ordered[j - 1])) / (ordered.size - 1))


def _overlap_reading(lower: float, upper: float, bar: float) -> str:
    """A10's reading of an overlap's interval against its bar: supported when the lower percentile is at or above it, contradicted when the upper lies under it, not resolved otherwise."""
    return "supported" if lower >= bar else ("contradicted" if upper < bar else "not_resolved")


def _tile_overlap(data: tuple[np.ndarray, np.ndarray], entry: Mapping[str, Any], a: float, draws: _Draws) -> dict[str, Any]:
    """A10's tile bootstrap of an overlap: the statistic the summed intersection over the summed union of the tiles, never a mean of per-tile overlaps; each replicate draws as many tiles as the window holds with replacement, the replicates seeded from the project seed plus the registered offset; the bounds the replicates' percentiles at the level and its complement; supported when the lower bound is at or above the bar, contradicted when the upper lies under it; its p the level at which the percentiles reach the bar."""
    inter, union = data
    count, replicates = inter.size, draws.resamples
    picks = np.random.default_rng(draws.seed + entry["seed_offset"]).integers(0, count, size=(replicates, count))
    weights = np.bincount((picks + np.arange(replicates)[:, None] * count).ravel(), minlength=replicates * count).reshape(replicates, count).astype(np.float64)
    summed = weights @ union
    ratios = (weights @ inter) / np.where(summed > 0, summed, np.nan)
    ordered = np.sort(ratios[np.isfinite(ratios)])
    if ordered.size == 0:
        raise ValueError("no replicate drew a tile either mask scores; the overlap has no interval")
    lower, upper, bar = float(np.percentile(ordered, 100.0 * a)), float(np.percentile(ordered, 100.0 * (1.0 - a))), entry["margin"]
    reading = _overlap_reading(lower, upper, bar)
    return {"estimate": float(inter.sum() / union.sum()), "lower": lower, "upper": upper, "p": _percentile_rank(ordered, bar), "n": int(count), "exact": False, "draws": replicates,
            "levels": (), "arms": None, "reading": reading, "rejects": lower >= bar}


_RUNNERS = types.MappingProxyType({"rate": _rate, "sign_flip": _sign_flip, "permutation": _permutation, "bootstrap": _bootstrap, "null_draws": _null_draws,
                                   "margin_conjunction": _margin_conjunction, "tile_overlap": _tile_overlap})


def _reading(lower: float, upper: float, *, claim: str, derivation: str, margin: float | None = None, smallest_effect: float | None = None, signed: bool = False,
             one_sided: bool = False) -> str:
    """The standard's reading from one-sided bounds at the look's level: a sufficiency claim below its margin is supported when the bound lies inside the margin (both bounds within plus and minus it for a signed gap) and contradicted only when a bound lies wholly beyond it, a one-sided claim's lower bound free to lie under 0; a claim above its margin, mirrored; a difference claim is supported when its lower bound is above 0 and contradicted when its upper bound is under the smallest useful effect."""
    if claim not in CLAIMS:
        raise ValueError(f"a claim is below, above or difference, got {claim!r}")
    if not (math.isfinite(lower) and math.isfinite(upper)) or lower > upper:
        raise ValueError(f"bounds must be finite with lower <= upper, got {lower}, {upper}")
    if claim == "difference":
        if margin is not None:
            raise ValueError("a difference claim states its smallest useful effect, not a margin")
        effect = _check_bar("smallest useful effect", smallest_effect, derivation)
        if lower > 0:
            return "supported"
        return "contradicted" if upper < effect else "not_resolved"
    if smallest_effect is not None:
        raise ValueError("a sufficiency claim states its margin, not a smallest useful effect")
    m = _check_bar("margin", margin, derivation)
    if claim == "below":
        if not signed and not one_sided and lower < 0:
            raise ValueError("an unsigned gap cannot be negative; pass signed=True for a gap that can be")
        if signed:
            if -m < lower and upper < m:
                return "supported"
            return "contradicted" if lower >= m or upper <= -m else "not_resolved"
        if upper < m:
            return "supported"
        return "contradicted" if lower >= m else "not_resolved"
    if signed:
        raise ValueError("a claim above its margin is a rate or a level, never a signed gap")
    if lower > m:
        return "supported"
    return "contradicted" if upper <= m else "not_resolved"


@dataclass(frozen=True)
class Decision:
    """One criterion's reading at one look, with the registration, level, test, sample, bounds and per-unit table it was read from."""

    criterion: str
    design: str
    look: int
    level: float
    test: str
    statistic: str
    estimate: float
    lower: float
    upper: float
    p: float
    n: int
    unit: str
    claim: str
    margin: float | None
    smallest_effect: float | None
    derivation: str
    signed: bool
    reading: str
    test_mode: bool
    exact: bool
    draws: int | None
    seed: int
    levels: tuple[int, ...]
    arms: tuple[int, int] | None
    registry: str
    registration_sha256: str
    table: str
    table_sha256: str
    table_rows: int
    family: str | None = None
    family_rank: int | None = None
    unmeasurable: str | None = None
    next_look: dict[str, Any] | None = None
    previous_look_sha256: str | None = None

    def as_record(self) -> dict[str, Any]:
        """The decision as a plain mapping for a run record."""
        return dataclasses.asdict(self)


@dataclass(frozen=True)
class RecordReading:
    """The reading that stands for one criterion, from the sealed decision files of its looks, each recomputed from its sealed table and found identical, with the registration it stands under: its digest, the decision that fixed it and, when an amendment has since superseded it, that amendment's decision; test_mode marks a read made in a declared test, which is never a verdict."""

    criterion: str
    reading: str
    looks: tuple[Decision, ...]
    test_mode: bool
    registration_sha256: str
    registered: str
    superseded_by: str | None


def _statistic_name(entry: Mapping[str, Any]) -> str:
    """The name of the statistic a registered entry's test estimates."""
    return entry["statistic"] if entry["test"] == "bootstrap" else STATISTIC_NAMES[entry["test"]]


# why a registered family member enters its family's Holm at p = 1 (a recorded decision item 4): no table, or a draw table holding no draw
UNMEASURABLE = ("no table", "no draws")
# the tests a Holm family admits as members: each yields one valid p from its own table
FAMILY_TESTS = ("null_draws", "sign_flip", "permutation")


def _prepared(criterion: str, raw: bytes | None, look: Any, draws_for: Callable[[str, Mapping[str, Any]], _Draws], version: Mapping[str, Any] | None, *,
              member: bool = False, previous: tuple[Mapping[str, Any], str] | None = None, stamped: bool = False) -> dict[str, Any]:
    """One criterion's test computed at one look from the bytes of its per-unit table, under its registration as it stands or the earlier one given: its entry, registry, digest, draws, level, rows and the runner's result; a family member with no table, or whose draw table holds no draw, is unmeasurable at p = 1, so its family keeps its registered size and it is never rejected; a rule-registered look reads its population from the previous look's decision file and its sha256."""
    entry, registry, registration = _registration(criterion, version)
    draws = draws_for(criterion, entry)
    design = entry["design"]
    looks = DESIGNS[design][0]
    if type(look) is not int or not 1 <= look <= looks:
        raise ValueError(f"{criterion} registers {design}, which has {looks} look{'s' if looks > 1 else ''}; look {look!r} is refused")
    a = _level(design)
    if member and raw is None:
        rows, reason = [], UNMEASURABLE[0]
    elif member and entry["test"] == "null_draws":
        rows = _parse_table(raw, entry, empty=True)
        reason = None if any(row["role"] == "null" for row in rows) else UNMEASURABLE[1]
    else:
        rows, reason = _parse_table(raw, entry), None
    if reason is not None:
        out = {"estimate": None, "lower": None, "upper": None, "p": 1.0, "n": 0, "exact": True, "draws": None, "levels": (), "arms": None}
        return {"entry": entry, "registry": registry, "registration": registration, "draws": draws, "level": a, "rows": rows, "out": out, "p": 1.0, "p_exact": Fraction(1),
                "unmeasurable": reason}
    if entry["population"] is None:
        raise ValueError(f"{criterion} registers no unit population; each look reads exactly the units its registration names (population: units and ids_sha256 per look)")
    previous_sha = None
    if entry["population"][look - 1][1] == LOOK2_RULE:
        previous_sha = _rule_population(criterion, entry, registration, rows, previous, stamped)
    else:
        units, digest = entry["population"][look - 1]
        carried = population_sha256([row["unit"] for row in rows])
        if len(rows) != units or carried != digest:
            raise ValueError(f"look {look} of {criterion} registers {units} units with ids sha256 {digest[:16]}; the table carries {len(rows)} units with ids sha256 {carried[:16]}, "
                             "and a look reads exactly its registered population")
    out = _RUNNERS[entry["test"]](_table_data(rows, entry, look), entry, a, draws)
    return {"entry": entry, "registry": registry, "registration": registration, "draws": draws, "level": a, "rows": rows, "out": out, "p": _check_p(out["p"]),
            "p_exact": _exact_p(out.get("p_exact", out["p"])), "previous_look_sha256": previous_sha}


def _next_look(entry: Mapping[str, Any], look: int, out: Mapping[str, Any], reading: str) -> dict[str, Any] | None:
    """The population a rule-registered next look reads, written into this look's decision file: under look1_not_resolved, when the scene reads not resolved, every member this look read neither supported nor contradicted, with their count and digest; None otherwise."""
    population = entry["population"]
    if population is None or look >= len(population) or population[look][1] != LOOK2_RULE or reading != "not_resolved":
        return None
    members = sorted(row["member"] for row in out["members"] if row["reading"] not in RESOLVED)
    return {"rule": LOOK2_RULE, "members": members, "count": len(members), "members_sha256": population_sha256(members)}


def _rule_population(criterion: str, entry: Mapping[str, Any], registration: str, rows: Sequence[Mapping[str, str]], previous: tuple[Mapping[str, Any], str] | None, stamped: bool) -> str:
    """A rule-registered look 2 checked against look 1's decision file, returning that file's sha256: the file is look 1's decision of this criterion under this registration, not resolved, naming its unresolved members with their digest; the table's look-1 cells are look 1's registered population and its look-2 cells' members are exactly those unresolved members."""
    if previous is None:
        raise ValueError(f"look 2 of {criterion} registers its population as {LOOK2_RULE}, so it is read only beside look 1's decision file, which names the members it reads")
    held, sha = previous
    if not isinstance(held, Mapping) or held.get("schema") != DECISION_SCHEMA or held.get("criterion") != criterion or held.get("look") != 1:
        raise ValueError(f"the look-1 file given for {criterion} (sha256 {sha[:16]}) is no {DECISION_SCHEMA} decision of {criterion} at look 1")
    if held.get("registration_sha256") != registration:
        raise ValueError(f"look 1 of {criterion} ran under registration {str(held.get('registration_sha256'))[:16]}, not the {registration[:16]} look 2 reads under; one reading stands under one bar")
    if held.get("reading") != "not_resolved":
        raise ValueError(f"{criterion} was {held.get('reading')} at look 1; its extension runs only where look 1 was not resolved")
    if held.get("test_mode") is not False and not stamped:
        raise ValueError(f"look 1 of {criterion} was read in a declared test, so no look 2 outside one reads from it")
    named = held.get("next_look")
    members = named.get("members") if isinstance(named, Mapping) else None
    if (not isinstance(members, list) or named.get("rule") != LOOK2_RULE or named.get("count") != len(members) or members != sorted(set(members))
            or any(not isinstance(m, str) or not m for m in members) or named.get("members_sha256") != population_sha256(members)):
        raise ValueError(f"look 1's file of {criterion} names no {LOOK2_RULE} population (sorted distinct members, their count and members_sha256), got {named!r}")
    first = [row for row in rows if row["look"] == "1"]
    units, digest = entry["population"][0]
    carried = population_sha256([row["unit"] for row in first])
    if len(first) != units or carried != digest:
        raise ValueError(f"look 1 of {criterion} registers {units} units with ids sha256 {digest[:16]}; the look-2 table carries {len(first)} look-1 units with ids sha256 {carried[:16]}, "
                         "and look 2 carries look 1's population unchanged")
    extended = {row["member"] for row in rows if row["look"] == "2"}
    if extended != set(members):
        raise ValueError(f"look 2 of {criterion} reads the {len(members)} members look 1 left unresolved (sha256 {named['members_sha256'][:16]}); the table's look-2 cells name {len(extended)} members, "
                         f"{len(extended - set(members))} outside that set (first {sorted(extended - set(members))[:3]}) and {len(set(members) - extended)} of it missing (first {sorted(set(members) - extended)[:3]})")
    return sha


def _built(criterion: str, prep: Mapping[str, Any], raw: bytes | None, table: str | None, look: int, stamped: bool, level: float, reading: str, family: str | None = None,
           family_rank: int | None = None, next_look: dict[str, Any] | None = None) -> Decision:
    """The decision one prepared criterion records at the level it was read at, with its reading."""
    entry, out = prep["entry"], prep["out"]
    def number(value: Any) -> float | None:
        return None if value is None else float(value)
    return Decision(criterion=criterion, design=entry["design"], look=look, level=level, test=entry["test"], statistic=_statistic_name(entry), estimate=number(out["estimate"]),
                    lower=number(out["lower"]), upper=number(out["upper"]), p=prep["p"], n=int(out["n"]), unit=entry["unit"], claim=entry["claim"], margin=entry["margin"],
                    smallest_effect=entry["smallest_effect"], derivation=entry["derivation"], signed=entry["signed"], reading=reading, test_mode=stamped,
                    exact=out["exact"], draws=out["draws"], seed=prep["draws"].seed, levels=out["levels"], arms=out["arms"], registry=prep["registry"],
                    registration_sha256=prep["registration"], table=table or "", table_sha256=hashlib.sha256(raw).hexdigest() if raw is not None else "", table_rows=len(prep["rows"]),
                    family=family, family_rank=family_rank, unmeasurable=prep.get("unmeasurable"), next_look=next_look, previous_look_sha256=prep.get("previous_look_sha256"))


def _decision(criterion: str, raw: bytes, table: str, look: Any, draws_for: Callable[[str, Mapping[str, Any]], _Draws], stamped: bool,
              version: Mapping[str, Any] | None = None, previous: tuple[Mapping[str, Any], str] | None = None) -> tuple[Decision, list[dict[str, str]]]:
    """A criterion's decision at one look from the bytes of its per-unit table, under its registration as it stands or the earlier one given, with the draws draws_for gives it and the table's parsed rows; decide() and a record read both compute through it, and a member of a Holm family is read only with its family."""
    prep = _prepared(criterion, raw, look, draws_for, version, previous=previous, stamped=stamped)
    entry, out, p, a = prep["entry"], prep["out"], prep["p"], prep["level"]
    if entry.get("family") is not None:
        raise ValueError(f"{criterion} is a member of the Holm family {entry['family']}; its level comes from its rank in the family, so it is read only with the family (decide_family)")
    if entry["test"] == "null_draws":
        reading = "supported" if _rejects(p, a) else "not_resolved"
    elif "reading" in out:
        # a protocol's own form reads itself as its protocol registered it, and states whether its p rejects under that form's rule
        reading = out["reading"]
    else:
        reading = _reading(out["lower"], out["upper"], claim=entry["claim"], derivation=entry["derivation"], margin=entry["margin"], smallest_effect=entry["smallest_effect"],
                           signed=entry["signed"], one_sided=entry.get("sided") == "one")
    if out.get("rejects", _rejects(p, a)) != (reading == "supported"):
        raise ValueError(f"{criterion}: the bounds [{out['lower']}, {out['upper']}] and p={p} disagree at level {a}; the reading is not taken")
    return _built(criterion, prep, raw, table, look, stamped, a, reading, next_look=_next_look(entry, look, out, reading)), prep["rows"]


def _previous_file(criterion: str, look: Any, previous: str | os.PathLike | None) -> tuple[dict[str, Any], str] | None:
    """The previous look's decision file a rule-registered look reads its population from, as written with its sha256: the file given, else outputs/decisions/<criterion>/look_<look - 1>.json of the attempt DT_ATTEMPT_ROOT names; refused for a look whose population is a list."""
    entry = registered_entry(criterion)
    population = entry["population"]
    rule = type(look) is int and population is not None and 1 <= look <= len(population) and population[look - 1][1] == LOOK2_RULE
    if not rule:
        if previous is not None:
            raise ValueError(f"look {look!r} of {criterion} registers its population as a list, so it reads no previous look's file")
        return None
    if previous is None:
        root = _attempt_root()
        if root is None:
            raise ValueError(f"look {look} of {criterion} reads its population from look {look - 1}'s decision file; name it, or set DT_ATTEMPT_ROOT to the attempt that holds it")
        previous = root / DECISIONS / _check_id(criterion) / f"look_{look - 1}.json"
    path = Path(previous)
    if isinstance(previous, bool) or not path.is_file():
        raise ValueError(f"no look-{look - 1} decision file of {criterion} at {path}; look {look} reads its population from it")
    raw = path.read_bytes()
    try:
        held = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise ValueError(f"{path} is no decision file: {error}") from error
    return held, hashlib.sha256(raw).hexdigest()


def decide(criterion_id: str, table: str | os.PathLike, look: int, previous: str | os.PathLike | None = None) -> Decision:
    """The reading of a registered criterion at one look of its registered design, read from its per-unit table file (TABLE_COLUMNS, one row per independent unit) inside the attempt DT_ATTEMPT_ROOT names; the design, level, test, claim, bar and statistic come from its registration by id, the caller passing only the id, the table's path, the look and, for a look whose population is a registered rule, the previous look's decision file (by default the attempt's own)."""
    _guard_environment()
    path, record_path = _locate(table)
    return _decision(criterion_id, path.read_bytes(), record_path, look, _decision_draws, test_mode(), previous=_previous_file(criterion_id, look, previous))[0]


def margin_units(criterion_id: str, table: str | os.PathLike, look: int, previous: str | os.PathLike | None = None) -> tuple[dict[str, Any], ...]:
    """Every member of a margin-conjunction criterion's table at one look, computed as decide() reads the scene: its counted views, whether it is measurable, its mean reading in sigma and over its views' margins, the spread of the latter, both p-values, its Holm rank and level, the look that read it, whether it reads beyond a margin unjudged, and its reading, the listing A6 asks a run to report beside the scene's decision."""
    _guard_environment()
    path, _ = _locate(table)
    prep = _prepared(criterion_id, path.read_bytes(), look, _decision_draws, None, previous=_previous_file(criterion_id, look, previous), stamped=test_mode())
    if prep["entry"]["test"] != "margin_conjunction":
        raise ValueError(f"{criterion_id} registers a {prep['entry']['test']} test; only a margin conjunction lists its members")
    return prep["out"]["members"]


def _family_members(family: Any) -> list[str]:
    """The members of a registered Holm family, every criterion of the one protocol registry naming it, sorted by id; a family named by no registry or by two is refused."""
    if not isinstance(family, str) or not CRITERION_ID.fullmatch(family):
        raise ValueError(f"a family is named by its registered id, got {family!r}")
    def named(data: Any) -> bool:
        return isinstance(data, Mapping) and isinstance(data.get("criteria"), list) and any(isinstance(c, Mapping) and c.get("family") == family for c in data["criteria"])
    holding = [_checked(r) for r in _protocol_registries() if named(r.data)]
    holding = [(r, sorted(c["id"] for c in r.data["criteria"] if c.get("family") == family)) for r in holding]
    if len(holding) != 1:
        raise ValueError(f"the family {family} is registered by {len(holding)} protocol registries ({[r.record for r, _ in holding]}); a family lives in one registry")
    return holding[0][1]


def _family_decisions(family: str, members: Sequence[str], tables: Mapping[str, tuple[bytes, str] | None], look: int, draws_for: Callable[[str, Mapping[str, Any]], _Draws],
                      stamped: bool, versions: Mapping[str, Mapping[str, Any] | None] | None = None) -> dict[str, tuple[Decision, list[dict[str, str]]]]:
    """A Holm family's decisions from every member's table at once: each member's p computed by its own test, a member with no table or no draw unmeasurable at p = 1, ranked by p with ties broken by id, the member at rank r read at level/(m - r + 1), and no member rejected after the first that is not."""
    tables = {m: tables.get(m) or (None, None) for m in members}
    preps = {m: _prepared(m, tables[m][0], look, draws_for, (versions or {}).get(m), member=True) for m in members}
    wrong = sorted(m for m, prep in preps.items() if prep["entry"].get("family") != family)
    if wrong:
        raise ValueError(f"{wrong[:3]} are read as members of {family} under a registration that names another family")
    levels = {prep["level"] for prep in preps.values()}
    if len(levels) != 1:
        raise ValueError(f"the members of {family} read at levels {sorted(levels)}; one family spends one level")
    a, m = levels.pop(), len(members)
    # one Holm, holm()'s, in exact arithmetic on each member's exact p: a member at p equal to its step's level, 1/580 at 0.05 over 29, is not rejected
    order = sorted(members, key=lambda c: (preps[c]["p_exact"], c))
    adjusted, alpha = _holm_adjusted([preps[c]["p_exact"] for c in order]), _rational_level(a)
    out = {}
    for rank, (member, held) in enumerate(zip(order, adjusted), start=1):
        step = a / (m - rank + 1)
        prep, reading = preps[member], "supported" if held < alpha else "not_resolved"
        if prep["entry"]["test"] != "null_draws" and prep.get("unmeasurable") is None:
            prep = _at_step(prep, look, step)
            # Holm decides support; a member not supported reads contradicted only when its bounds at its own step level lie wholly beyond its bar
            if reading != "supported" and prep["at_step"] and _reading(prep["out"]["lower"], prep["out"]["upper"], claim=prep["entry"]["claim"], derivation=prep["entry"]["derivation"],
                                                                     margin=prep["entry"]["margin"], smallest_effect=prep["entry"]["smallest_effect"], signed=prep["entry"]["signed"],
                                                                     one_sided=prep["entry"].get("sided") == "one") == "contradicted":
                reading = "contradicted"
        out[member] = (_built(member, prep, tables[member][0], tables[member][1], look, stamped, step, reading, family, rank), prep["rows"])
    return out


def _at_step(prep: Mapping[str, Any], look: int, step: float) -> dict[str, Any]:
    """A sign-flip or permutation member's bounds recomputed at its Holm step level, its p unchanged since the p of a test at its bar does not depend on the level; a sample too small to reach that level keeps its design-level bounds and is marked so, and can then never read contradicted."""
    entry = prep["entry"]
    try:
        out = _RUNNERS[entry["test"]](_table_data(prep["rows"], entry, look), entry, step, prep["draws"])
    except ValueError:
        return {**prep, "at_step": False}
    return {**prep, "out": {**out, "p": prep["out"]["p"]}, "at_step": True}


def decide_family(family_id: str, tables: Mapping[str, str | os.PathLike], look: int) -> tuple[Decision, ...]:
    """The readings of a registered Holm family at one look, from its members' per-unit tables inside the attempt DT_ATTEMPT_ROOT names, by member id; each member's level comes from its rank in the whole registered family, so a member given no table enters unmeasurable at p = 1, a table for no member is refused, and no member is read alone."""
    _guard_environment()
    members = _family_members(family_id)
    if not isinstance(tables, Mapping) or set(tables) - set(members):
        named = set(tables) if isinstance(tables, Mapping) else set()
        raise ValueError(f"the family {family_id} is read whole from its members' tables, {members}; extra {sorted(named - set(members))}")
    located = {}
    for member in members:
        if member in tables:
            path, record_path = _locate(tables[member])
            located[member] = (path.read_bytes(), record_path)
    decisions = _family_decisions(family_id, members, located, look, _decision_draws, test_mode())
    return tuple(decisions[m][0] for m in members)


def _check_id(criterion: Any) -> str:
    """A criterion id that names its own folder of decision files, refused otherwise."""
    if not isinstance(criterion, str) or not CRITERION_ID.fullmatch(criterion):
        raise ValueError(f"a criterion id is letters, digits, dot, dash and underscore, starting with a letter or digit, got {criterion!r}")
    return criterion


def write_decision(decision: Decision) -> Path:
    """Write a decision into the attempt DT_ATTEMPT_ROOT names as outputs/decisions/<criterion>/look_<look>.json, the file its sealed record carries, refusing a look already written and a table that is no longer the one the decision read."""
    if not isinstance(decision, Decision):
        raise ValueError(f"write_decision takes the Decision decide() returned, got {type(decision).__name__}")
    root = _attempt_root()
    if root is None:
        raise ValueError("a decision file is written into the attempt DT_ATTEMPT_ROOT names, which is unset")
    criterion = _check_id(decision.criterion)
    if type(decision.look) is not int or decision.look < 1:
        raise ValueError(f"a decision's look is a positive integer, got {decision.look!r}")
    if decision.unmeasurable == UNMEASURABLE[0]:
        if decision.table != "" or decision.table_sha256 != "" or decision.family is None:
            raise ValueError(f"{criterion} is unmeasurable for want of a table, which only a family member with no table is")
    else:
        if not isinstance(decision.table, str) or not decision.table.startswith(ATTEMPT_PREFIX):
            raise ValueError(f"{criterion} was read from {decision.table!r}, a table in no attempt, so no record could hold it")
        table = root / decision.table[len(ATTEMPT_PREFIX):]
        if not table.is_file() or hashlib.sha256(table.read_bytes()).hexdigest() != decision.table_sha256:
            raise ValueError(f"{decision.table} in this attempt is not the table {criterion} was read from; its digest differs or the file is gone")
    folder = root / DECISIONS / criterion
    target = folder / f"look_{decision.look}.json"
    if target.exists():
        raise ValueError(f"look {decision.look} of {criterion} is already written at {target}; a look is spent once")
    folder.mkdir(parents=True, exist_ok=True)
    temporary = folder / f".{target.name}.{os.getpid()}.tmp"
    temporary.write_text(json.dumps({"schema": DECISION_SCHEMA, **decision.as_record()}, indent=2) + "\n", encoding="utf-8")
    os.replace(temporary, target)
    return target


def _record_roots(record_root: Any) -> list[Path]:
    """The record folders a read names, one or one per look, resolved and each named once."""
    if isinstance(record_root, (str, os.PathLike)):
        named = [record_root]
    elif isinstance(record_root, Sequence) and record_root and all(isinstance(r, (str, os.PathLike)) for r in record_root):
        named = list(record_root)
    else:
        raise ValueError(f"a record read names a sealed record's folder, or the folders of a criterion's looks, got {record_root!r}")
    roots = [Path(r).resolve() for r in named]
    if len(set(roots)) != len(roots):
        raise ValueError("a sealed record is named twice")
    return roots


def _owners() -> set[int]:
    """The accounts a sealed record's folders and files may belong to: root, the sealer, and in a declared test also the account running it."""
    return {0, os.getuid()} if test_mode() else {0}


def _held(path: Path, what: str, directory: bool) -> os.stat_result:
    """The status of a folder or file of a sealed record, refused unless it is what it should be, owned by the sealer, writable by no one else, and a file with one name."""
    try:
        st = os.lstat(path)
    except FileNotFoundError:
        raise ValueError(f"{what} {path} does not exist") from None
    kind = stat.S_ISDIR(st.st_mode) if directory else stat.S_ISREG(st.st_mode) and st.st_nlink == 1
    if not kind or st.st_uid not in _owners() or st.st_mode & 0o022:
        raise ValueError(f"{what} {path} is not a {'folder' if directory else 'regular file with one name'} owned by the sealer (root) and writable by no one else")
    return st


def _sealed_record(root: Path) -> tuple[dict[str, dict[str, str]], datetime.date]:
    """A sealed record read as the sealer leaves it: <records root>/<study>/<record> owned by root, its seal.json naming the record, its study, the attempt copy and the digest of its manifest, custody not red, the manifest in the sealer's columns listing every file and link the record holds with its size or target, and nothing else; returns the manifest rows by path and the Pacific date of the seal."""
    runs = _records_runs()
    if root.parent.parent != runs or not RECORD_NAME.fullmatch(root.name) or not RECORD_NAME.fullmatch(root.parent.name):
        raise ValueError(f"{root} is no record under the records root {runs}; a sealed record sits at <records root>/<study>/<record>")
    for folder, what in ((runs, "the records root"), (root.parent, "the study folder"), (root, "the record")):
        _held(folder, what, True)
    leaves = {}
    for leaf in ("seal.json", "manifest.csv"):
        if not (root / leaf).exists():
            raise ValueError(f"{root} carries no {leaf}, so it is no sealed record")
        _held(root / leaf, f"the record's {leaf}", False)
        leaves[leaf] = (root / leaf).read_bytes()
    try:
        seal = json.loads(leaves["seal.json"].decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise ValueError(f"{root}/seal.json does not parse: {error}") from error
    if not isinstance(seal, dict) or seal.get("schema") != SEAL_SCHEMA:
        raise ValueError(f"{root}/seal.json carries no {SEAL_SCHEMA} seal")
    if seal.get("attempt_id") != root.name or seal.get("study") != root.parent.name or seal.get("copy") != SEAL_COPY:
        raise ValueError(f"{root}/seal.json seals {seal.get('attempt_id')!r} of {seal.get('study')!r} into {seal.get('copy')!r}, not this record of {root.parent.name} into {SEAL_COPY}")
    if seal.get("custody") not in (None, "green") or seal.get("custody_red_gates"):
        raise ValueError(f"{root}/seal.json reads custody red, so the record answers nothing")
    if seal.get("manifest_sha256") != hashlib.sha256(leaves["manifest.csv"]).hexdigest():
        raise ValueError(f"{root}/seal.json names another manifest than the manifest.csv beside it")
    try:
        sealed = datetime.datetime.fromisoformat(str(seal.get("sealed_utc")))
    except ValueError as error:
        raise ValueError(f"{root}/seal.json carries no sealed_utc time: {error}") from error
    if sealed.tzinfo is None:
        raise ValueError(f"{root}/seal.json carries a sealed_utc time with no zone")
    import zoneinfo

    day = sealed.astimezone(zoneinfo.ZoneInfo(knob("AS_LOG_TZ", "America/Los_Angeles"))).date()
    lines = list(csv.reader(io.StringIO(leaves["manifest.csv"].decode("utf-8"), newline="")))
    header = lines[0] if lines else []
    lacking = [column for column in SEAL_COLUMNS if column not in header]
    if lacking:
        raise ValueError(f"{root}/manifest.csv lacks the sealer's columns {lacking}")
    listing: dict[str, dict[str, str]] = {}
    for number, values in enumerate(lines[1:], 2):
        if not values:
            continue
        if len(values) != len(header):
            raise ValueError(f"{root}/manifest.csv line {number} holds {len(values)} fields against {len(header)} columns")
        row = dict(zip(header, values))
        path = row["path"]
        if not path or path.startswith("/") or os.path.normpath(path) != path or path.split("/")[0] == ".." or path in ("manifest.csv", "seal.json") or path in listing:
            raise ValueError(f"{root}/manifest.csv line {number} names {path!r}, not a normalized path of the record listed once")
        if row["type"] == "file" and not (WHOLE.fullmatch(row["bytes"]) and SHA256.fullmatch(row["sha256"])):
            raise ValueError(f"{root}/manifest.csv line {number} lists {path} with no whole size and lowercase sha256")
        if row["type"] not in ("file", "symlink"):
            raise ValueError(f"{root}/manifest.csv line {number}: type {row['type']!r} is neither file nor symlink")
        listing[path] = row
    counts = {kind: sum(row["type"] == kind for row in listing.values()) for kind in ("file", "symlink")}
    if seal.get("files") != counts["file"] or seal.get("symlinks") != counts["symlink"]:
        raise ValueError(f"{root}/seal.json counts {seal.get('files')!r} files and {seal.get('symlinks')!r} links, its manifest {counts['file']} and {counts['symlink']}")
    present: dict[str, tuple[str, Any]] = {}
    for folder, folders, names in os.walk(root):
        for name in [*folders, *names]:
            path = Path(folder) / name
            rel = path.relative_to(root).as_posix()
            st = os.lstat(path)
            if stat.S_ISLNK(st.st_mode):
                present[rel] = ("symlink", os.readlink(path))
            elif stat.S_ISREG(st.st_mode) and rel not in ("manifest.csv", "seal.json"):
                present[rel] = ("file", st.st_size)
            elif not stat.S_ISDIR(st.st_mode) and not stat.S_ISREG(st.st_mode):
                present[rel] = ("other", None)
    extra, missing = sorted(set(present) - set(listing)), sorted(set(listing) - set(present))
    if extra or missing:
        raise ValueError(f"{root} and its manifest differ: {len(extra)} unlisted (first {extra[:3]}), {len(missing)} missing (first {missing[:3]})")
    for path, row in listing.items():
        kind, value = present[path]
        expected = (row["type"], row["target"] if row["type"] == "symlink" else int(row["bytes"]))
        if (kind, value) != expected:
            raise ValueError(f"{root}: {path} reads as a {kind} of {value!r}, its manifest lists a {expected[0]} of {expected[1]!r}")
    return listing, day


def _record_path(rel: Any) -> bool:
    """Whether a path names a file inside a sealed attempt, relative, under attempt/, with no empty, dot or parent component."""
    if not isinstance(rel, str) or not rel.startswith(ATTEMPT_PREFIX) or "\\" in rel:
        return False
    return all(part not in ("", ".", "..") for part in rel.split("/"))


def _sealed(root: Path, listing: Mapping[str, Mapping[str, str]], rel: str) -> bytes:
    """The bytes of a file the sealed record holds, refused unless its manifest lists it as a file, the sealer owns it and it has the listed size and digest."""
    if not _record_path(rel):
        raise ValueError(f"{rel!r} is no path inside a sealed attempt")
    row = listing.get(rel)
    if row is None:
        raise ValueError(f"the manifest of {root} does not list {rel}")
    if row.get("type", "file") != "file":
        raise ValueError(f"the manifest of {root} lists {rel} as a {row.get('type')}, not a file")
    path = root / rel
    if not path.resolve().is_relative_to(root):
        raise ValueError(f"{rel} is no file inside {root}")
    _held(path, f"the sealed file {rel} of", False)
    raw = path.read_bytes()
    if str(len(raw)) != row["bytes"] or hashlib.sha256(raw).hexdigest() != row["sha256"]:
        raise ValueError(f"{rel} in {root} differs from the size and digest its manifest lists; the sealed file was changed")
    return raw


def _decision_log() -> dict[str, tuple[datetime.date, str] | None]:
    """The decision log's lines by decision id, each with its date and text, None for an id written twice."""
    path = _decision_log_path()
    if not path.is_file():
        raise ValueError(f"no decision log at {path}; a registration stands only on a decision line that carries its digest")
    lines: dict[str, tuple[datetime.date, str] | None] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        match = DECISION_LINE.fullmatch(line.strip())
        if match is None:
            continue
        day, decision, text = match.groups()
        lines[decision] = None if decision in lines else (datetime.date.fromisoformat(day), text)
    return lines


def _anchor(criterion: str, version: Mapping[str, Any], digest: str, log: Mapping[str, tuple[datetime.date, str] | None], sealed: datetime.date | None) -> str:
    """The decision a registration stands on: the id its registered field names, resolving to one line of the decision log that names the criterion and carries the registration's digest, dated no later than the seal it is read for."""
    decision = version.get("registered")
    if not isinstance(decision, str) or not DECISION_ID.fullmatch(decision):
        raise ValueError(f"a registration of {criterion} names no decision id in registered, got {decision!r}; a bar stands only on a decision line that carries its digest")
    if decision not in log:
        raise ValueError(f"{decision}, the decision {criterion}'s registration names, does not resolve in the decision log")
    line = log[decision]
    if line is None:
        raise ValueError(f"{decision} is written twice in the decision log, so it fixes no registration")
    day, text = line
    if not re.search(rf"(?<![A-Za-z0-9_.-]){re.escape(criterion)}(?![A-Za-z0-9_-])", text) or digest not in text:
        raise ValueError(f"the decision line {decision} does not name {criterion} with its registration digest {digest}; the bar moved without a decision that fixes it")
    if sealed is not None and day > sealed:
        raise ValueError(f"{decision} is dated {day}, after the record was sealed on {sealed}; a bar is registered before the run it reads")
    return decision


def _bar(criterion: str, stored: Any, log: Mapping[str, tuple[datetime.date, str] | None], sealed: datetime.date) -> tuple[Mapping[str, Any] | None, str, str | None]:
    """The registration a sealed decision ran under, found by the digest it carries: the entry as it stands, or an earlier registration the entry supersedes by an amendment whose decision resolves; with the decision of that registration and, when it is superseded, of the amendment in force."""
    registry = _protocol_registry(criterion)
    if registry is not None:
        return _registry_bar(criterion, registry, stored, log, sealed)
    entry, _ = _entry(criterion)
    current = _registration_digest(entry)
    if stored == current:
        return None, _anchor(criterion, entry, current, log, sealed), None
    earlier = entry.get("supersedes") or []
    if not isinstance(earlier, list) or any(not isinstance(v, Mapping) or v.get("id") != criterion for v in earlier):
        raise ValueError(f"{criterion}: supersedes lists the earlier registrations of {criterion}, each its entry as it was registered")
    match = [v for v in earlier if _registration_digest(v) == stored]
    if not match:
        raise ValueError(f"the registration of {criterion} moved since its record ran ({str(stored)[:16]} then, {current[:16]} now) and no amendment in its entry supersedes "
                         "the registration the record ran under, so the record no longer stands")
    version = match[0]
    return version, _anchor(criterion, version, stored, log, sealed), _anchor(criterion, entry, current, log, None)


def _registry_bar(criterion: str, registry: _Registry, stored: Any, log: Mapping[str, tuple[datetime.date, str] | None],
                  sealed: datetime.date) -> tuple[Mapping[str, Any] | None, str, str | None]:
    """The registration a sealed decision of a protocol registry's criterion ran under: of the registry as it stands and the earlier registrations it supersedes, those that list the criterion at the digest the decision carries, the latest whose registered decision, a line naming the registry's path with its digest, is dated no later than the seal; with the criterion's entry when that registration is not the one in force, and the decision in force beside it."""
    current = registry.data
    earlier = current.get("supersedes") or []
    if not isinstance(earlier, list):
        raise ValueError(f"{registry.record}: supersedes lists the earlier registrations of the registry, each as it was registered")
    versions = [current, *(_check_protocol_registry(registry.prefix, v, f"an earlier registration in {registry.record}", registry.path.stem, in_tree=False) for v in earlier)]
    holding = [v for v in versions if (e := _listed(v, criterion)) is not None and _registration_digest(e) == stored]
    if not holding:
        now = _listed(current, criterion)
        raise ValueError(f"the registration of {criterion} in {registry.record} moved since its record ran ({str(stored)[:16]} then, {_registration_digest(now)[:16] if now else 'none'} now) "
                         "and no earlier registration the registry supersedes holds it, so the record no longer stands")
    standing, refused = [], []
    for version in holding:
        try:
            decision = _anchor(registry.record, version, _registration_digest(version), log, sealed)
        except ValueError as error:
            refused.append(error)
            continue
        standing.append((log[decision][0], version is current, version, decision))
    if not standing:
        raise refused[0]
    _, in_force, version, decision = max(standing, key=lambda s: (s[0], s[1]))
    if in_force:
        return None, decision, None
    return _listed(version, criterion), decision, _anchor(registry.record, current, _registration_digest(current), log, None)


def _stored_decision(root: Path, listing: Mapping[str, Mapping[str, str]], rel: str, criterion: str, look: int) -> dict[str, Any]:
    """A sealed decision file read as written: in its schema with exactly its fields, of this criterion and look, computed outside a declared test from the project seed."""
    try:
        stored = json.loads(_sealed(root, listing, rel).decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise ValueError(f"{rel} is no decision file: {error}") from error
    fields = [field.name for field in dataclasses.fields(Decision)]
    if not isinstance(stored, dict) or stored.get("schema") != DECISION_SCHEMA:
        raise ValueError(f"{rel} carries no {DECISION_SCHEMA} decision")
    carried = set(stored) - {"schema"} if isinstance(stored, dict) else set()
    if carried - set(fields) or set(fields) - set(OPTIONAL_DECISION_FIELDS) - carried:
        raise ValueError(f"{rel} carries fields out of its schema: {sorted(carried ^ set(fields))}")
    stored = {**dict.fromkeys(OPTIONAL_DECISION_FIELDS), **stored}
    if stored["criterion"] != criterion or type(stored["look"]) is not int or stored["look"] != look:
        raise ValueError(f"{rel} records {stored['criterion']!r} at look {stored['look']!r}, not {criterion} at look {look}")
    if stored["test_mode"] is not False:
        raise ValueError(f"{rel} was computed in a declared test, so it is never of record")
    if type(stored["seed"]) is not int or stored["seed"] != STANDARD_SEED:
        raise ValueError(f"{rel} was computed from seed {stored['seed']!r}; only the project seed {STANDARD_SEED} stands in a verdict")
    return stored


def _family_of(criterion: str) -> str | None:
    """The Holm family a protocol registry's criterion belongs to as the registry stands, None for a criterion in no family or in no registry."""
    registry = _protocol_registry(criterion)
    listed = _listed(registry.data, criterion) if registry is not None else None
    return listed.get("family") if listed else None


def _family_record(record_root: Any, criterion: str, family: str) -> RecordReading:
    """The reading that stands for a member of a Holm family: every member's one look read from the sealed records named, each file and table as its manifest lists it, each member under the registration it ran under, the family recomputed whole and every member's file identical to its recomputation."""
    members = _family_members(family)
    found: dict[str, tuple[Path, Mapping[str, Mapping[str, str]], str, datetime.date]] = {}
    for root in _record_roots(record_root):
        listing, sealed = _sealed_record(root)
        for member in members:
            folder = f"{ATTEMPT_PREFIX}{DECISIONS}/{member}/"
            listed = sorted(rel for rel in listing if rel.startswith(folder))
            if any(rel != f"{folder}look_1.json" for rel in listed):
                raise ValueError(f"{member} of the one-look family {family} carries {listed}; a family member spends one look, look_1.json")
            if listed:
                if member in found:
                    raise ValueError(f"{member} carries look 1 twice; a look is spent once")
                found[member] = (root, listing, listed[0], sealed)
    missing = [m for m in members if m not in found]
    if missing:
        raise ValueError(f"the family {family} is read whole, and the records read hold no decision of {missing}")
    log = _decision_log()
    stored, versions, bars, tables = {}, {}, {}, {}
    for member, (root, listing, rel, sealed) in found.items():
        stored[member] = _stored_decision(root, listing, rel, member, 1)
        versions[member], registered, superseded_by = _bar(member, stored[member]["registration_sha256"], log, sealed)
        bars[member] = (stored[member]["registration_sha256"], registered, superseded_by)
        table = stored[member]["table"]
        if stored[member]["unmeasurable"] == UNMEASURABLE[0] and table == "":
            # an unmeasurable member read with no table has none to list, and its recomputation from no table must give its file again
            tables[member] = None
            continue
        if not _record_path(table) or table not in listing:
            raise ValueError(f"{rel} names its table {table!r}, which the manifest of {root} does not list")
        if listing[table]["sha256"] != stored[member]["table_sha256"]:
            raise ValueError(f"the manifest of {root} lists another digest for {table} than {rel} read")
        tables[member] = (_sealed(root, listing, table), table)
    try:
        recomputed = _family_decisions(family, members, tables, 1, _record_draws, False, versions)
    except ValueError as error:
        raise ValueError(f"the family {family}'s sealed tables do not read under the registrations they ran under: {error}") from error
    fields = [field.name for field in dataclasses.fields(Decision)]
    for member in members:
        again = json.loads(json.dumps(recomputed[member][0].as_record()))
        differ = [name for name in fields if json.dumps(stored[member][name]) != json.dumps(again[name])]
        if differ:
            raise ValueError(f"{found[member][2]} differs from its family's recomputation in {differ}; a member's decision of record is the one its family's tables give")
    decision = recomputed[criterion][0]
    digest, registered, superseded_by = bars[criterion]
    return RecordReading(criterion=criterion, reading=decision.reading, looks=(decision,), test_mode=test_mode(), registration_sha256=digest, registered=registered,
                         superseded_by=superseded_by)


def _verified(root: Path, listing: Mapping[str, Mapping[str, str]], rel: str, criterion: str, look: int, sealed: datetime.date,
              log: Mapping[str, tuple[datetime.date, str] | None], previous: tuple[Mapping[str, Any], str] | None = None) -> tuple[Decision, dict[str, dict[str, str]], tuple[str, str, str | None]]:
    """A sealed decision file recomputed from its sealed table under the registration it ran under, its draws included, refused on any field that differs, with the table's rows by unit and the bar it stands under; a rule-registered look is recomputed beside the previous look's sealed file and the digest its manifest lists."""
    stored = _stored_decision(root, listing, rel, criterion, look)
    fields = [field.name for field in dataclasses.fields(Decision)]
    version, registered, superseded_by = _bar(criterion, stored["registration_sha256"], log, sealed)
    table = stored["table"]
    if not _record_path(table) or table not in listing:
        raise ValueError(f"{rel} names its table {table!r}, which the manifest of {root} does not list")
    if listing[table]["sha256"] != stored["table_sha256"]:
        raise ValueError(f"the manifest of {root} lists another digest for {table} than {rel} read")
    try:
        decision, rows = _decision(criterion, _sealed(root, listing, table), table, look, _record_draws, False, version, previous)
    except ValueError as error:
        raise ValueError(f"{rel}: its sealed table does not read under the registration it ran under: {error}") from error
    recomputed = json.loads(json.dumps(decision.as_record()))
    differ = [name for name in fields if json.dumps(stored[name]) != json.dumps(recomputed[name])]
    if "draws" in differ or "exact" in differ:
        raise ValueError(f"{rel} drew {stored['draws']!r} ({'exact' if stored['exact'] else 'sampled'}) where the registration of {criterion} gives {decision.draws} "
                         f"({'exact' if decision.exact else 'sampled'}); a decision of record draws the resamples and enumeration its registration names, differing in {differ}")
    if differ:
        raise ValueError(f"{rel} differs from its recomputation from {table} in {differ}; a decision of record is the one its table gives")
    return decision, {row["unit"]: row for row in rows}, (decision.registration_sha256, registered, superseded_by)


def read_of_record(record_root: str | os.PathLike | Sequence[str | os.PathLike], criterion_id: str) -> RecordReading:
    """The reading that stands for a criterion, read only from records the sealer sealed under the records root: each look's decision file and per-unit table listed in its record's manifest with its digest, recomputed under the registration it ran under, which a decision line fixed before the seal, the registration as it stands or one an amendment supersedes, and identical in every field; a look spent once, look 2 only after a look 1 not resolved, under the same registration, its table carrying look 1's rows unchanged with the extension's beside them."""
    _guard_environment()
    criterion = _check_id(criterion_id)
    family = _family_of(criterion)
    if family is not None:
        return _family_record(record_root, criterion, family)
    prefix = f"{ATTEMPT_PREFIX}{DECISIONS}/{criterion}/"
    held: dict[int, tuple[Path, Mapping[str, Mapping[str, str]], str, datetime.date]] = {}
    for root in _record_roots(record_root):
        listing, sealed = _sealed_record(root)
        listed = sorted(rel for rel in listing if rel.startswith(prefix))
        for rel in listed:
            if rel[len(prefix):] in DECISION_COMPANIONS:
                continue
            match = LOOK_FILE.fullmatch(rel[len(prefix):])
            if match is None:
                raise ValueError(f"{rel} is no look file; a decision folder holds look_<n>.json files and its extension's {' and '.join(DECISION_COMPANIONS)} only")
            look = int(match.group(1))
            if look in held:
                raise ValueError(f"{criterion} carries look {look} twice; a look is spent once")
            held[look] = (root, listing, rel, sealed)
    if not held:
        raise ValueError(f"no sealed decision of {criterion} in the records read")
    looks = sorted(held)
    if looks != list(range(1, len(looks) + 1)):
        raise ValueError(f"{criterion} carries looks {looks}; look 2 stands only after look 1")
    log = _decision_log()
    found: dict[int, tuple[Decision, dict[str, dict[str, str]], tuple[str, str, str | None]]] = {}
    for look in looks:
        root, listing, rel, sealed = held[look]
        previous = None
        if look > 1:
            # a rule-registered look reads its population from the previous look's file as sealed, by the digest its manifest lists
            r0, l0, rel0, _ = held[look - 1]
            previous = (_stored_decision(r0, l0, rel0, criterion, look - 1), l0[rel0]["sha256"])
        found[look] = _verified(root, listing, rel, criterion, look, sealed, log, previous)
    bars = {found[look][2] for look in looks}
    if len(bars) > 1:
        raise ValueError(f"the looks of {criterion} ran under different registrations ({sorted(b[0][:16] for b in bars)}); one reading stands under one bar")
    for look in looks[1:]:
        (earlier, before, _), (_, after, _) = found[look - 1], found[look]
        if earlier.reading != "not_resolved":
            raise ValueError(f"{criterion} was {earlier.reading} at look {look - 1}; its extension runs only where that look was not resolved")
        changed = sorted(unit for unit, row in before.items() if after.get(unit) != row)
        if changed:
            raise ValueError(f"the table of look {look} does not carry look {look - 1}'s rows unchanged (first {changed[:3]}); an extension adds units to the sample it extends")
        if len(after) <= len(before):
            raise ValueError(f"the table of look {look} adds no unit to look {look - 1}'s {len(before)}; an extension is a larger sample")
    decisions = tuple(found[look][0] for look in looks)
    digest, registered, superseded_by = next(iter(bars))
    return RecordReading(criterion=criterion, reading=decisions[-1].reading, looks=decisions, test_mode=test_mode(), registration_sha256=digest, registered=registered,
                         superseded_by=superseded_by)


def holm(p_values: Sequence[float | Fraction]) -> list[float]:
    """Holm's step-down adjusted p-values for a registered family of separate claims, in the input order, computed exactly as decide_family reads a family (a Fraction p taken exactly, a float at its exact value) and returned as floats."""
    return [float(v) for v in _holm_adjusted([_exact_p(v) for v in p_values])]


def noise_null_p(null: Any, observed: float, *, alternative: str = "greater") -> float:
    """The add-one p-value of an observed statistic against its seeded noise-only draws, (1 + the draws at least as extreme) over (draws + 1), never 0, with the tie tolerance every resampled test here uses."""
    draws = _sample(null, "a noise null")
    if isinstance(observed, bool) or not isinstance(observed, numbers.Real) or not math.isfinite(observed):
        raise ValueError(f"an observed statistic is a finite number, got {observed!r}")
    hits = _tail(draws, float(observed), alternative)
    return (1 + int(np.count_nonzero(hits))) / (1 + draws.size)


def zero_miss_units(rate: float, *, design: str) -> int:
    """The fewest independent successes with no miss whose exact p-value against the rate is below the level of a look of the design."""
    return _zero_miss(rate, _level(design))


def rate_interval(successes: int, n: int, *, design: str, against: float | None = None) -> dict[str, Any]:
    """A rate's estimate with its exact one-sided Clopper-Pearson bounds at the level of a look of the design, the interval decide() gives a rate test, and, against a stated rate, the exact p-value that the rate exceeds it and the reading the bounds imply: a design reading, since no registration stands behind the stated rate."""
    for name, value in (("successes", successes), ("n", n)):
        if isinstance(value, bool) or not isinstance(value, numbers.Integral):
            raise ValueError(f"a rate's {name} is an integer, got {value!r}")
    k, total = int(successes), _count(n, "n")
    if not 0 <= k <= total:
        raise ValueError(f"a rate needs 0 <= successes <= n, got {k} of {total}")
    a = _level(design)
    lower, upper = _clopper_pearson(k, total, a)
    out = {"design": design, "level": a, "successes": k, "n": total, "estimate": k / total, "lower": lower, "upper": upper}
    if against is None:
        return out
    _check_rates(k / total, against)
    p = _binomial_p(k, total, float(against), alternative="greater")
    # the stated rate enters the standard's own reading of a claim above it, so a design reading and decide() read one set of bounds the same way
    reading = _reading(lower, upper, claim="above", derivation="a stated rate of a design reading, not a registered bar", margin=float(against))
    if _rejects(p, a) != (reading == "supported"):
        raise ValueError(f"the bounds [{lower}, {upper}] and p={p} disagree at level {a} against {against}; the reading is not taken")
    return {**out, "against": float(against), "p": p, "reading": reading}


def min_sign_flip_pairs(*, design: str) -> int:
    """The fewest pairs at which an exact one-sided sign-flip test can give a p-value below the level of a look of the design."""
    return _min_pairs(_level(design))


def min_permutation_units(*, design: str) -> tuple[int, int]:
    """The smallest balanced split of units at which an exact one-sided permutation test can give a p-value below the level of a look of the design."""
    return _min_split(_level(design))


def _count(value: Any, what: str) -> int:
    """A positive integer count, refused otherwise."""
    if isinstance(value, bool) or not isinstance(value, numbers.Integral) or value < 1:
        raise ValueError(f"{what} is a positive integer, got {value!r}")
    return int(value)


def _rate_power(n: int, rate_true: float, rate_null: float, a: float) -> dict[str, Any]:
    """The power of the exact one-sided binomial test that the rate exceeds rate_null at level a."""
    critical = next((k for k in range(n + 1) if _binomial_tail(k, n, rate_null) < a), None)
    if critical is None:
        return {"n": n, "critical": None, "power": 0.0, "reachable": False}
    return {"n": n, "critical": critical, "power": _binomial_tail(critical, n, rate_true), "reachable": True}


def _check_rates(rate_true: Any, rate_null: Any) -> None:
    """A true rate in [0, 1] and a null rate strictly between 0 and 1, refused otherwise."""
    for name, value, closed in (("rate_true", rate_true, True), ("rate_null", rate_null, False)):
        if isinstance(value, bool) or not isinstance(value, numbers.Real) or not math.isfinite(value):
            raise ValueError(f"{name} is a finite rate, got {value!r}")
        if not (0.0 <= value <= 1.0 if closed else 0.0 < value < 1.0):
            raise ValueError(f"{name} lies in {'[0, 1]' if closed else '(0, 1)'}, got {value}")


def _power_level(design: str, level: Any) -> float:
    """The level a power is computed at: the design's look level, or a tighter one the caller names, such as a step of Holm's method; never looser than the design's."""
    a = _level(design)
    if level is None:
        return a
    if isinstance(level, bool) or not isinstance(level, numbers.Real) or not math.isfinite(level) or not 0.0 < level <= a:
        raise ValueError(f"a power's level lies in (0, {a}], the {design} level or tighter, got {level!r}")
    return float(level)


def rate_power(n: int, rate_true: float, rate_null: float, *, design: str, level: float | None = None) -> dict[str, Any]:
    """The power of the exact one-sided binomial test that the rate exceeds rate_null, at n units when the true rate is rate_true, at the level of a look of the design or a tighter level given."""
    _check_rates(rate_true, rate_null)
    return _rate_power(_count(n, "n"), float(rate_true), float(rate_null), _power_level(design, level))


def rate_sample_size(rate_true: float, rate_null: float, *, power: float, n_max: int, design: str, level: float | None = None) -> dict[str, Any]:
    """The smallest n up to n_max whose exact binomial test at the design's look level, or a tighter level given, has the stated power, and every n above it to n_max keeps it (the binomial sawtooth is stepped over)."""
    _check_rates(rate_true, rate_null)
    if isinstance(power, bool) or not isinstance(power, numbers.Real) or not 0.0 < power <= 1.0:
        raise ValueError(f"a power lies in (0, 1], got {power!r}")
    a = _power_level(design, level)
    table = [_rate_power(n, float(rate_true), float(rate_null), a) for n in range(1, _count(n_max, "n_max") + 1)]
    for i, row in enumerate(table):
        if all(r["power"] >= power for r in table[i:]):
            return {"n": row["n"], "power": row["power"], "critical": row["critical"], "n_max": n_max}
    return {"n": None, "power": max(r["power"] for r in table), "critical": None, "n_max": n_max}


def sign_flip_power(effect: float, spread: float, n: int, *, design: str, level: float | None = None) -> float:
    """The simulated power of the one-sided sign-flip test at n pairs whose differences are drawn normal with the stated mean and standard deviation, at the level of a look of the design or a tighter level given (a step of Holm's method), seeded, over DT_STATS_RESAMPLES simulations; exact enumeration up to DT_STATS_POWER_EXACT_PAIRS pairs, the normal limit of the sign-flip null beyond. It holds for continuous differences only: units that are each -1, 0 or +1 (a McNemar pair's discordance) are sized by three_valued_power."""
    for name, value in (("effect", effect), ("spread", spread)):
        if isinstance(value, bool) or not isinstance(value, numbers.Real) or not math.isfinite(value):
            raise ValueError(f"{name} is a finite number, got {value!r}")
    if spread < 0:
        raise ValueError(f"a spread is not negative, got {spread}")
    n = _count(n, "n")
    a = _power_level(design, level)
    if n < _min_pairs(a):
        return 0.0
    sims = resamples()
    rng = np.random.default_rng(seed())
    d = rng.normal(effect, spread, size=(sims, n))
    if n <= knob("DT_STATS_POWER_EXACT_PAIRS", 12):
        signs = np.array(list(itertools.product((1.0, -1.0), repeat=n)))
        hits = 0
        for row in d:
            stats = (signs * row).mean(axis=1)
            hits += float(_tail(stats, float(row.mean()), "greater").mean()) < a
        return hits / sims
    # the sign-flip null of the mean has variance sum(d^2)/n^2, and its standardised mean is near normal at this many pairs
    z = d.mean(axis=1) / (np.sqrt((d**2).sum(axis=1)) / n)
    p = 0.5 * np.array([math.erfc(v / math.sqrt(2.0)) for v in z])
    return float((p < a).mean())


def three_valued_power(p_plus: float, p_minus: float, n: int, *, design: str, level: float | None = None) -> dict[str, Any]:
    """The exact power of the one-sided sign-flip test at n independent units each +1 with probability p_plus, -1 with p_minus and 0 otherwise (a McNemar pair's discordance), at the level of a look of the design or a tighter level given: with b units at +1 and c at -1 the test's exact p is P(X >= b | X ~ Bin(b + c, 1/2)), since a 0 adds nothing to any sign pattern; each discordant count's smallest rejecting b is found by comparing that p with the level as exact rationals, and the power sums, over every discordant count, its binomial chance times the chance its +1 units reach that b, enumerated and never simulated."""
    for name, value in (("p_plus", p_plus), ("p_minus", p_minus)):
        if isinstance(value, bool) or not isinstance(value, numbers.Real) or not math.isfinite(value) or not 0.0 <= value <= 1.0:
            raise ValueError(f"{name} is a probability in [0, 1], got {value!r}")
    if p_plus + p_minus > 1.0:
        raise ValueError(f"p_plus and p_minus are the chances of +1 and -1 at one unit, so they sum to at most 1, got {p_plus} and {p_minus}")
    n = _count(n, "n")
    a = _power_level(design, level)
    alpha = _rational_level(a)
    critical: list[int | None] = []
    for d in range(n + 1):
        # the tail of Bin(d, 1/2) from b upward as an exact count over 2^d, built from the top so each discordant count costs d additions
        tail, lowest = 0, None
        for b in range(d, -1, -1):
            tail += math.comb(d, b)
            if Fraction(tail, 2**d) < alpha:
                lowest = b
            else:
                break
        critical.append(lowest)
    discordant = float(p_plus) + float(p_minus)
    power = 0.0
    if discordant > 0.0:
        share = float(p_plus) / discordant
        power = float(sum(_binomial_sum(d, d, n, discordant) * _binomial_tail(b, d, share) for d, b in enumerate(critical) if b is not None))
    # for each number of reversals c, the fewest +1 units that read supported: b rejects with c reversals exactly when b reaches its discordant count's smallest rejecting b
    smallest = []
    for c in range(n + 1):
        b = next((b for b in range(n - c + 1) if critical[b + c] is not None and b >= critical[b + c]), None)
        if b is not None:
            smallest.append((b, c))
    return {"n": n, "p_plus": float(p_plus), "p_minus": float(p_minus), "design": design, "level": a, "power": power, "critical": tuple(critical),
            "smallest_supported": tuple(smallest)}
