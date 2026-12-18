# %% [markdown]
# # Dimensions Of The Original And The Twin V1
#
# Reuse and reproduction study, experiment `dimensions_original_v1`, plan-item under a recorded decision. The Source & Geometry page compares the reconstructed twin with the figures NASA publishes; the project team asked that it compare like with like. This notebook scores every published reference dimension of one target on NASA's original model and on the twin, with the release gate's own measurement (`dtlib.dimensions`) and the same members, and sets each beside its published figure and whether its source defines the same span. It writes `reports/original_vs_twin.csv`, `reports/extremes.csv`, `reports/extra.json`, two figures with their sidecars, the card's ECC snapshots and `reports/run_summary.json`.

# %% [markdown]
# ## Contents
#
# - [1. Setup & Provenance](#1-setup--provenance)
# - [2. Parameters](#2-parameters)
# - [3. Device & Inputs](#3-device--inputs)
# - [4. The Twin Measured](#4-the-twin-measured)
# - [5. The Original Measured](#5-the-original-measured)
# - [6. Comparison Table](#6-comparison-table)
# - [7. Figures](#7-figures)
# - [8. Summary](#8-summary)

# %% [markdown]
# ## 1. Setup & Provenance
#
# ### 1.1 Imports & Environment
#
# The pinned kernel, the release gate's measurement and the run harness. Everything opens USD layers, CSV, JSON and YAML on the host inside a one-slice grant whose card's ECC state is recorded at start and end.

# %%
# imports
import csv  # the page's sealed scale table
import json  # records
import os  # attempt binding and target
import platform  # runtime identity
import subprocess  # ECC snapshots
import time  # phase clocks
from pathlib import Path  # paths

import matplotlib.pyplot as plt  # figures, shown inline and written to disk
import numpy as np  # box arithmetic
import pandas as pd  # the comparison table
import psutil  # host memory per phase
import yaml  # reference and subtree configs
from pxr import Usd, UsdGeom  # stages and world bounds

import dtlib  # package root
from dtlib import allocation, config, dimensions, report, run  # harness and the release gate's measurement
from dtlib.scene import NON_GEOMETRY_SCOPES  # the scopes the release gate leaves out of every component

NOTEBOOK_STARTED = time.perf_counter()
EXPERIMENT = "dimensions_original_v1"
STUDY = "reuse_reproduction"
TEAM_ROOT = Path(dtlib.__file__).resolve().parents[2]
TARGET = os.environ.get("DT_TARGET", "jwst")
GRANTED = allocation.detect()
report.defined("ENV", experiment=EXPERIMENT, study=STUDY, target=TARGET, python=platform.python_version(), pandas=pd.__version__, numpy=np.__version__, usd=".".join(map(str, Usd.GetVersion())), team_root=TEAM_ROOT, allocation=GRANTED.source, devices=len(GRANTED.device_uuids))

# %% [markdown]
# ### 1.2 Attempt
#
# Bind the allocated attempt and record the code identity.

# %%
# bind the attempt
ATTEMPT_ROOT = Path(os.environ["DT_ATTEMPT_ROOT"])
ATTEMPT = json.loads((ATTEMPT_ROOT / "attempt.json").read_text(encoding="utf-8"))
if ATTEMPT["experiment"] != EXPERIMENT:
    raise ValueError(f"attempt {ATTEMPT['attempt_id']} was allocated for {ATTEMPT['experiment']}, not {EXPERIMENT}")
WORKSPACE = ATTEMPT_ROOT / "outputs"
WORKSPACE.mkdir(parents=True, exist_ok=True)
GIT = run.git_identity(TEAM_ROOT)
report.defined("ATTEMPT", attempt=ATTEMPT["attempt_id"], job=os.environ.get("SLURM_JOB_ID", "absent"), code_commit=GIT["commit"][:12], worktree=GIT["state"])

# %% [markdown]
# ## 2. Parameters
#
# The common pipeline layer, the target layer, the release gate's experiment layer for its tolerance, then this experiment's layer; every knob is overridable as `DT_<NAME>`.

# %%
# resolve and freeze the configuration
LAYERS = [TEAM_ROOT / "config" / "common" / "pipeline.yaml", TEAM_ROOT / "config" / "targets" / TARGET / "target.yaml", TEAM_ROOT / "config" / "experiments" / "release_regate_v1.yaml", TEAM_ROOT / "config" / "experiments" / f"{EXPERIMENT}.yaml"]
K = config.Registry(EXPERIMENT, LAYERS)
PKG_PATH = config.path_resolver(TEAM_ROOT)
RUN_MODE = K.run_mode
SEED = K("SEED", 50, int, note="the project seed; nothing in this measurement draws at random")
ORIGINALS = {t: Path(K(f"DIMS_ORIGINAL_{t.upper()}", "")) for t in ("jwst", "roman")}
TWINS = {t: Path(K(f"DIMS_TWIN_{t.upper()}", "")) for t in ("jwst", "roman")}
ORIGINAL_GROUPS = {t: K(f"DIMS_ORIGINAL_OBSERVATORY_{t.upper()}", "") for t in ("jwst", "roman")}
RECORDS = {t: K(f"DIMS_RECORD_{t.upper()}", "") for t in ("jwst", "roman")}
MEMBRANE_SCOPES = {t: [s for s in K(f"DIMS_MEMBRANE_SCOPES_{t.upper()}", "").split(",") if s] for t in ("jwst", "roman")}
SOURCE_ATTRIBUTES = tuple(a for a in K("DIMS_SOURCE_ATTRIBUTES", "component:sourcePath,segment:sourcePath").split(",") if a)
NOT_STATED = K("DIMS_NOT_STATED", "not stated by the source")
ROUND_M = K("DIMS_ROUND_M", 4, int, units="decimal places of a metre")
EQUAL_M = K("DIMS_EQUAL_M", 0.0005, float, units="m", note="half a millimetre: a difference below it reads as equal to the millimetre")
SCALE_TOLERANCE_FRACTION = K("SCALE_TOLERANCE_FRACTION", 0.05, float, units="fraction")
REFERENCE_DIMENSIONS = K("REFERENCE_DIMENSIONS", f"config/targets/{TARGET}/reference_dimensions.yaml", PKG_PATH)
SUBTREE_SPEC = K("SUBTREE_SPEC", f"config/targets/{TARGET}/subtree_spec.yaml", PKG_PATH)
TEST_REFERENCES = K("DIMS_TEST_REFERENCES", 2, int, units="references", note="how many references a test run scores, the first in the file")
CONFIG_HASH = K.freeze()
RUN = run.Run.open(EXPERIMENT, WORKSPACE / "runs", CONFIG_HASH, run_mode=RUN_MODE, subdirs=("reports", "figures"), resolved_config_yaml=K.to_yaml())
ORIGINAL, TWIN, ORIGINAL_GROUP, RECORD = ORIGINALS[TARGET], TWINS[TARGET], ORIGINAL_GROUPS[TARGET], RECORDS[TARGET]
report.defined("PARAMS", run_mode=RUN_MODE, seed=SEED, target=TARGET, original=ORIGINAL, twin=TWIN, original_group=ORIGINAL_GROUP, record=RECORD or "none", tolerance=SCALE_TOLERANCE_FRACTION, source_attributes=",".join(SOURCE_ATTRIBUTES), config_hash=CONFIG_HASH[:12], run_dir=RUN.root)

# %% [markdown]
# ## 3. Device & Inputs
#
# ### 3.1 Device & Memory Integrity
#
# Assert the grant, then read the granted card's ECC state; a run whose uncorrected count rises is not a record.

# %%
# assert the grant and snapshot ECC
ECC_QUERY = "uuid,name,memory.total,ecc.mode.current,ecc.errors.corrected.volatile.total,ecc.errors.uncorrected.volatile.total,remapped_rows.uncorrectable,remapped_rows.pending,remapped_rows.failure"
PHASES = []


def ecc_snapshot() -> list[str]:
    """The granted card's ECC row as nvidia-smi reports it inside the grant."""
    return subprocess.run(["nvidia-smi", f"--query-gpu={ECC_QUERY}", "--format=csv,noheader"], capture_output=True, text=True, check=True).stdout.strip().splitlines()


def phase(name: str, started: float) -> None:
    """One compute sample at the end of a phase: wall seconds, host memory and the card's used memory."""
    used = subprocess.run(["nvidia-smi", "--query-gpu=memory.used", "--format=csv,noheader,nounits"], capture_output=True, text=True, check=False).stdout.strip().splitlines()
    PHASES.append({"phase": name, "wall_s": round(time.perf_counter() - started, 2), "host_rss_gib": round(psutil.Process().memory_info().rss / 2**30, 3), "cpu_percent": psutil.cpu_percent(interval=None), "card_used_mib": float(used[0]) if used else float("nan")})
    print(f"[phase] {PHASES[-1]}", flush=True)


if len(GRANTED.device_uuids) != 1:
    raise RuntimeError(f"this record runs on one granted card; detected {len(GRANTED.device_uuids)} devices from {GRANTED.source}")
ECC_START = ecc_snapshot()
RUN.write_json(RUN.dir("reports") / "ecc_start.json", {"query": ECC_QUERY, "rows": ECC_START}, role="report")
print(f"[device] detected={len(GRANTED.device_uuids)} expected=1 uuid={GRANTED.device_uuids[0]} ecc_start={ECC_START}", flush=True)

# %% [markdown]
# ### 3.2 Inputs
#
# Digest the two stages' root files and both configs, so the record names the bytes it measured.

# %%
# digest the inputs
stage = report.start("INPUTS", original=ORIGINAL, twin=TWIN, references=REFERENCE_DIMENSIONS, subtree=SUBTREE_SPEC)
t0 = time.perf_counter()
INPUTS = {name: {"path": str(path), "bytes": path.stat().st_size, "sha256": run.sha256_file(path)} for name, path in (("original", ORIGINAL), ("twin_root", TWIN), ("reference_dimensions", REFERENCE_DIMENSIONS), ("subtree_spec", SUBTREE_SPEC))}
for name, entry in INPUTS.items():
    stage.step(input=name, bytes=entry["bytes"], sha256=entry["sha256"][:16])
REFS_ALL = yaml.safe_load(REFERENCE_DIMENSIONS.read_text(encoding="utf-8"))["references"]
REFS = dict(list(REFS_ALL.items())[:TEST_REFERENCES]) if RUN_MODE == "test" else REFS_ALL
SPEC = yaml.safe_load(SUBTREE_SPEC.read_text(encoding="utf-8"))["components"]
RUN.write_json(RUN.dir("reports") / "inputs.json", INPUTS, role="report")
stage.done(references=len(REFS), of=len(REFS_ALL), components=len(SPEC))
phase("inputs", t0)

# %% [markdown]
# ## 4. The Twin Measured
#
# Score every reference on the twin exactly as the release gate does: the same component roots, the same excluded scopes, the same tolerance.

# %%
# measure the twin
stage = report.start("TWIN", stage=TWIN, references=len(REFS))
t0 = time.perf_counter()
TWIN_STAGE = Usd.Stage.Open(str(TWIN), Usd.Stage.LoadAll)
ROOTS = {"observatory": "/World", "whole_observatory": "/World", "primary_mirror_segments": "/World/PrimaryMirror", **{name: rule["prim"] for name, rule in SPEC.items()}}
TWIN_ROWS, TWIN_SEGMENTS = dimensions.measure_all(TWIN_STAGE, REFS, roots=ROOTS, tolerance=SCALE_TOLERANCE_FRACTION, exclude_names=NON_GEOMETRY_SCOPES)
for row in TWIN_ROWS:
    stage.step(reference=row["reference"], members=row["members"], measured_m=round(row["measured_m"], ROUND_M) if np.isfinite(row["measured_m"]) else "bracket", low_m=round(row["measured_low_m"], ROUND_M), high_m=round(row["measured_high_m"], ROUND_M))
stage.done(rows=len(TWIN_ROWS))
phase("twin", t0)

# %% [markdown]
# ## 5. The Original Measured
#
# ### 5.1 Members By Source Path
#
# The original has no component roots, so each component's members are the original prims its twin members name in their source-path attributes; the observatory rows read NASA's observatory group whole.

# %%
# find each component's members on the original
stage = report.start("MEMBERS", original=ORIGINAL, group=ORIGINAL_GROUP, attributes=",".join(SOURCE_ATTRIBUTES))
t0 = time.perf_counter()
ORIGINAL_STAGE = Usd.Stage.Open(str(ORIGINAL), Usd.Stage.LoadAll)


def source_paths(prim: Usd.Prim) -> list[str]:
    """Original prim paths a twin member was built from, read from the member and its descendants in order."""
    found = []
    for p in Usd.PrimRange(prim):
        for name in SOURCE_ATTRIBUTES:
            attr = p.GetAttribute(name)
            if attr and attr.HasAuthoredValue() and attr.Get() not in found:
                found.append(attr.Get())
    return found


MEMBER_MAP, MEMBER_ROWS = {}, []
for component in sorted({str(spec["component"]) for spec in REFS.values()}):
    twin_members = dimensions.component_members(TWIN_STAGE, component, ROOTS, exclude_names=NON_GEOMETRY_SCOPES)
    if component in ("observatory", "whole_observatory"):
        group = ORIGINAL_STAGE.GetPrimAtPath(ORIGINAL_GROUP)
        MEMBER_MAP[component] = [group] if group and group.IsValid() else []
        paths = [ORIGINAL_GROUP]
    else:
        paths = [path for member in twin_members for path in source_paths(member)]
        MEMBER_MAP[component] = [ORIGINAL_STAGE.GetPrimAtPath(p) for p in paths if ORIGINAL_STAGE.GetPrimAtPath(p).IsValid()]
    MEMBER_ROWS.append({"component": component, "twin_members": len(twin_members), "source_paths": len(paths), "original_members": len(MEMBER_MAP[component])})
    stage.step(**MEMBER_ROWS[-1])
MEMBERS = pd.DataFrame(MEMBER_ROWS)
RUN.write_text(RUN.dir("reports") / "members.csv", MEMBERS.to_csv(index=False), role="table")
stage.done(components=len(MEMBERS), unresolved=int((MEMBERS["original_members"] == 0).sum()))
phase("members", t0)
display(MEMBERS)

# %% [markdown]
# ### 5.2 Scored With The Same Code
#
# Score the original with `dimensions.measure_all` on those members, the same function and tolerance the twin was scored with.

# %%
# measure the original
stage = report.start("ORIGINAL", stage=ORIGINAL, references=len(REFS))
t0 = time.perf_counter()
ORIGINAL_ROWS, _ = dimensions.measure_all(ORIGINAL_STAGE, REFS, roots={}, tolerance=SCALE_TOLERANCE_FRACTION, member_map=MEMBER_MAP)
for row in ORIGINAL_ROWS:
    stage.step(reference=row["reference"], members=row["members"], measured_m=round(row["measured_m"], ROUND_M) if np.isfinite(row["measured_m"]) else "bracket", low_m=round(row["measured_low_m"], ROUND_M), high_m=round(row["measured_high_m"], ROUND_M))
stage.done(rows=len(ORIGINAL_ROWS))
phase("original", t0)

# %% [markdown]
# ### 5.3 Where Each Span Ends
#
# For every single-extent row, name the member at each end of the measured axis on both stages, so the span the number covers is read off the geometry and not inferred.

# %%
# name the members at each end of every measured span
stage = report.start("EXTREMES", rows=len(TWIN_ROWS))
t0 = time.perf_counter()
AXES = {"X": 0, "Y": 1, "Z": 2}
EXTREME_ROWS = []
for which, stage_obj, rows, members_of in (("twin", TWIN_STAGE, TWIN_ROWS, lambda c: dimensions.component_members(TWIN_STAGE, c, ROOTS, exclude_names=NON_GEOMETRY_SCOPES)), ("original", ORIGINAL_STAGE, ORIGINAL_ROWS, lambda c: MEMBER_MAP.get(c, []))):
    cache = UsdGeom.BBoxCache(Usd.TimeCode.Default(), [UsdGeom.Tokens.default_])
    for row in rows:
        if row["measure"] == "bracket" or row["axis"] not in AXES:
            continue
        component = str(REFS[row["reference"]]["component"])
        members = members_of(component)
        if component in ("observatory", "whole_observatory") and which == "original":
            members = [child for child in members[0].GetChildren() if child.IsActive()] if members else []
        boxes = [(m, dimensions.union_box([m], cache)) for m in members]
        boxes = [(m, b) for m, b in boxes if b is not None]
        if not boxes:
            continue
        axis = AXES[row["axis"]]
        low_member, low_box = min(boxes, key=lambda mb: mb[1][0][axis])
        high_member, high_box = max(boxes, key=lambda mb: mb[1][1][axis])
        EXTREME_ROWS.append({"stage": which, "reference": row["reference"], "axis": row["axis"], "low_member": low_member.GetPath().pathString, "low_m": round(float(low_box[0][axis]), ROUND_M), "high_member": high_member.GetPath().pathString, "high_m": round(float(high_box[1][axis]), ROUND_M)})
        stage.step(**EXTREME_ROWS[-1])
EXTREMES = pd.DataFrame(EXTREME_ROWS)
RUN.write_text(RUN.dir("reports") / "extremes.csv", EXTREMES.to_csv(index=False), role="table")
stage.done(rows=len(EXTREMES))
phase("extremes", t0)

# %% [markdown]
# ## 6. Comparison Table
#
# ### 6.1 Both Values, Their Difference And The Published Figure
#
# One row per reference: the original's value, the twin's, the twin minus the original, the published figure with its source line, whether the source defines the span measured, the twin against the published figure, and whether the twin rows reproduce the page's sealed scale table.

# %%
# build the comparison table
stage = report.start("TABLE", references=len(TWIN_ROWS), record=RECORD or "none")
t0 = time.perf_counter()
RECORDED = {r["reference"]: r for r in csv.DictReader(open(RECORD, encoding="utf-8"))} if RECORD else {}


def metres(value: float) -> float | None:
    """A length kept to the configured decimal places, None where nothing was measured."""
    return None if value is None or not np.isfinite(value) else round(float(value), ROUND_M)


TABLE_ROWS = []
for twin_row, original_row in zip(TWIN_ROWS, ORIGINAL_ROWS, strict=True):
    ref = REFS[twin_row["reference"]]
    bracket = twin_row["measure"] == "bracket"
    defines = str(ref["published_state"]) != NOT_STATED
    twin_value, original_value = (None, None) if bracket else (metres(twin_row["measured_m"]), metres(original_row["measured_m"]))
    against = None if bracket or twin_value is None else round((twin_row["measured_m"] / float(ref["value"]) - 1.0) * 100.0, 2)
    if not defines:
        verdict = "not comparable: the source does not define the span"
    elif bracket:
        verdict = "bracket: the published figure lies between the low and high member" if twin_row["measured_low_m"] <= float(ref["value"]) <= twin_row["measured_high_m"] else "bracket: the published figure lies outside the members"
    else:
        verdict = "within the tolerance" if abs(against) <= SCALE_TOLERANCE_FRACTION * 100.0 else "outside the tolerance"
    recorded = RECORDED.get(twin_row["reference"])
    TABLE_ROWS.append({
        "reference": twin_row["reference"], "component": ref["component"], "measure": twin_row["measure"], "axis": twin_row["axis"],
        "original_m": original_value, "original_low_m": metres(original_row["measured_low_m"]), "original_high_m": metres(original_row["measured_high_m"]), "original_members": original_row["members"],
        "twin_m": twin_value, "twin_low_m": metres(twin_row["measured_low_m"]), "twin_high_m": metres(twin_row["measured_high_m"]), "twin_members": twin_row["members"],
        "twin_minus_original_m": None if twin_value is None or original_value is None else round(twin_value - original_value, ROUND_M),
        "published_m": float(ref["value"]), "published_state": str(ref["published_state"]), "source_quote": str(ref["source_quote"]), "source_url": str(ref["source_url"]),
        "source_defines_span": defines, "twin_vs_published_pct": against, "verdict": verdict, "gate_within_tolerance": bool(twin_row["within_tolerance"]), "deviation_recorded": bool(twin_row["deviation_explained"]),
        "record_twin_matches": None if recorded is None else bool(abs(float(recorded["measured_low_m"]) - twin_row["measured_low_m"]) < 1e-6 and abs(float(recorded["measured_high_m"]) - twin_row["measured_high_m"]) < 1e-6),
    })
    stage.step(reference=twin_row["reference"], original_m=original_value, twin_m=twin_value, difference_m=TABLE_ROWS[-1]["twin_minus_original_m"], published_m=float(ref["value"]), defines=defines, verdict=verdict, record_matches=TABLE_ROWS[-1]["record_twin_matches"])
TABLE = pd.DataFrame(TABLE_ROWS)
RUN.write_text(RUN.dir("reports") / "original_vs_twin.csv", TABLE.to_csv(index=False), role="table")
stage.done(rows=len(TABLE), equal_to_the_millimetre=int((TABLE["twin_minus_original_m"].abs() < EQUAL_M).sum()), not_comparable=int((~TABLE["source_defines_span"]).sum()), record_matches=int(TABLE["record_twin_matches"].fillna(False).sum()))
phase("table", t0)
display(TABLE[["reference", "original_m", "twin_m", "twin_minus_original_m", "published_m", "source_defines_span", "twin_vs_published_pct", "verdict", "record_twin_matches"]])

# %% [markdown]
# ### 6.2 Whole Sets Beside The Rows
#
# Read the full sunshield membrane set on both stages where the target has one, and the original file's whole extent including anything outside the observatory group.

# %%
# measure the full membrane set and the whole original file
stage = report.start("EXTRA", membrane_scopes=",".join(MEMBRANE_SCOPES[TARGET]) or "none")
t0 = time.perf_counter()
CACHE_TWIN = UsdGeom.BBoxCache(Usd.TimeCode.Default(), [UsdGeom.Tokens.default_])
CACHE_ORIGINAL = UsdGeom.BBoxCache(Usd.TimeCode.Default(), [UsdGeom.Tokens.default_])


def span(box) -> list[float | None]:
    """The X, Y and Z extent of a box, None where it is empty."""
    return [None, None, None] if box is None else [metres(v) for v in (box[1] - box[0])]


SHEETS_TWIN = [m for scope in MEMBRANE_SCOPES[TARGET] if TWIN_STAGE.GetPrimAtPath(scope).IsValid() for m in TWIN_STAGE.GetPrimAtPath(scope).GetChildren() if m.IsActive()]
SHEETS_ORIGINAL = [ORIGINAL_STAGE.GetPrimAtPath(p) for m in SHEETS_TWIN for p in source_paths(m) if ORIGINAL_STAGE.GetPrimAtPath(p).IsValid()]
WHOLE_FILE = dimensions.union_box(list(ORIGINAL_STAGE.GetPseudoRoot().GetChildren()), CACHE_ORIGINAL)
GROUP_PRIM = ORIGINAL_STAGE.GetPrimAtPath(ORIGINAL_GROUP)
GROUP_BOX = dimensions.union_box([GROUP_PRIM], CACHE_ORIGINAL) if GROUP_PRIM and GROUP_PRIM.IsValid() else None
EXTRA = {
    "full_membrane_set": {"twin_members": len(SHEETS_TWIN), "original_members": len(SHEETS_ORIGINAL), "twin_span_m": span(dimensions.union_box(SHEETS_TWIN, CACHE_TWIN)) if SHEETS_TWIN else None, "original_span_m": span(dimensions.union_box(SHEETS_ORIGINAL, CACHE_ORIGINAL)) if SHEETS_ORIGINAL else None},
    "original_file_whole": {"root_prims": [p.GetPath().pathString for p in ORIGINAL_STAGE.GetPseudoRoot().GetChildren()], "span_m": span(WHOLE_FILE)},
    "original_group": {"path": ORIGINAL_GROUP, "span_m": span(GROUP_BOX), "children_outside_group": [p.GetPath().pathString for p in ORIGINAL_STAGE.Traverse() if p.GetParent() and p.GetParent().GetPath().pathString == str(Path(ORIGINAL_GROUP).parent) and p.GetPath().pathString != ORIGINAL_GROUP]},
    "tolerance": SCALE_TOLERANCE_FRACTION, "record": RECORD or None, "not_stated_state": NOT_STATED,
}
RUN.write_json(RUN.dir("reports") / "extra.json", EXTRA, role="report")
stage.done(**{key: value for key, value in (("membrane_twin_span_m", EXTRA["full_membrane_set"]["twin_span_m"]), ("membrane_original_span_m", EXTRA["full_membrane_set"]["original_span_m"]), ("file_span_m", EXTRA["original_file_whole"]["span_m"]), ("group_span_m", EXTRA["original_group"]["span_m"]))})
phase("extra", t0)

# %% [markdown]
# ## 7. Figures
#
# ### 7.1 Original, Twin And Published
#
# Each single-extent reference as three bars, the original, the twin and the published figure, with a reference the source does not define drawn hatched; the sidecar holds every number drawn.

# %%
# draw the comparison
stage = report.start("FIGURE", rows=int(TABLE["twin_m"].notna().sum()))
SINGLE = TABLE[TABLE["twin_m"].notna()].reset_index(drop=True)
fig, ax = plt.subplots(figsize=(12, 0.9 * max(3, len(SINGLE)) + 1.5), facecolor="#121212")
ax.set_facecolor("#121212")
y = np.arange(len(SINGLE))
ax.barh(y - 0.27, SINGLE["original_m"], height=0.26, color="#4d9fdc", label="NASA original")
ax.barh(y, SINGLE["twin_m"], height=0.26, color="#76b900", label="reconstructed twin")
for i, row in SINGLE.iterrows():
    ax.barh(i + 0.27, row["published_m"], height=0.26, color="#c9a44c", hatch=None if row["source_defines_span"] else "//", edgecolor="#121212", label="published" if i == 0 else None)
    ax.text(max(row["published_m"], row["twin_m"]) * 1.01, i, f"twin - original {row['twin_minus_original_m']:+.4f} m; {row['verdict']}", va="center", color="#e8e8e8", fontsize=9)
ax.set_yticks(y, SINGLE["reference"], color="#e8e8e8")
ax.tick_params(colors="#e8e8e8")
ax.set_xlabel("metres", color="#e8e8e8")
ax.set_title(f"{TARGET.upper()}: NASA original against the twin, measured the same way (hatched: the source defines no span)", color="#f0f0f0")
ax.legend(facecolor="#1f1f1f", labelcolor="#e8e8e8", loc="lower right")
ax.set_xlim(0, float(max(SINGLE[["original_m", "twin_m", "published_m"]].max())) * 1.9)
fig.tight_layout()
FIGURE = RUN.dir("figures") / f"original_vs_twin_{TARGET}.png"
fig.savefig(FIGURE, dpi=150, facecolor=fig.get_facecolor())
RUN.register(FIGURE, role="figure")
RUN.write_json(FIGURE.with_suffix(".sidecar.json"), {"figure": FIGURE.name, "table": "reports/original_vs_twin.csv", "rows": SINGLE[["reference", "original_m", "twin_m", "twin_minus_original_m", "published_m", "source_defines_span", "verdict"]].to_dict(orient="records")}, role="report")
plt.show()
stage.done(figure=FIGURE)

# %% [markdown]
# ## 8. Summary
#
# ### 8.1 Compute By Phase
#
# Wall time, host memory and the card's used memory at the end of each phase on one chart.

# %%
# plot compute by phase
stage = report.start("COMPUTE", phases=len(PHASES))
COMPUTE = pd.DataFrame(PHASES)
RUN.write_text(RUN.dir("reports") / "compute_by_phase.csv", COMPUTE.to_csv(index=False), role="table")
stage.step(table=RUN.dir("reports") / "compute_by_phase.csv", rows=len(COMPUTE))
fig, axes = plt.subplots(1, 3, figsize=(14, 3.5), facecolor="#121212")
for axis, column, label in zip(axes, ("wall_s", "host_rss_gib", "card_used_mib"), ("wall seconds", "host memory GiB", "card memory used MiB"), strict=True):
    axis.set_facecolor("#121212")
    axis.bar(COMPUTE["phase"], COMPUTE[column], color="#76b900")
    axis.set_title(label, color="#f0f0f0")
    axis.tick_params(colors="#e8e8e8", labelrotation=30)
    stage.step(panel=label, largest=float(COMPUTE[column].max()))
fig.tight_layout()
COMPUTE_FIGURE = RUN.dir("figures") / "compute_by_phase.png"
fig.savefig(COMPUTE_FIGURE, dpi=120, facecolor=fig.get_facecolor())
RUN.register(COMPUTE_FIGURE, role="figure")
RUN.write_json(COMPUTE_FIGURE.with_suffix(".sidecar.json"), {"figure": COMPUTE_FIGURE.name, "phases": PHASES}, role="report")
plt.show()
stage.done(phases=len(PHASES), wall_s=round(float(COMPUTE['wall_s'].sum()), 1), peak_host_rss_gib=float(COMPUTE['host_rss_gib'].max()), figure=COMPUTE_FIGURE)

# %% [markdown]
# ### 8.2 Record
#
# The card's ECC state at the end, the run summary and the paths a reader opens.

# %%
# close the record
stage = report.start("RECORD", attempt=ATTEMPT["attempt_id"], run=RUN.root)
ECC_END = ecc_snapshot()
RUN.write_json(RUN.dir("reports") / "ecc_end.json", {"query": ECC_QUERY, "rows": ECC_END}, role="report")
stage.step(ecc_start=ECC_START, ecc_end=ECC_END, clean=ECC_START == ECC_END)
SUMMARY = {**RUN.identity(), "attempt": ATTEMPT["attempt_id"], "target": TARGET, "run_mode": RUN_MODE, "job": os.environ.get("SLURM_JOB_ID"), "code_commit": GIT["commit"], "inputs": INPUTS,
           "rows": len(TABLE), "equal_to_the_millimetre": int((TABLE["twin_minus_original_m"].abs() < EQUAL_M).sum()), "single_extent_rows": int(TABLE["twin_m"].notna().sum()),
           "not_comparable": TABLE.loc[~TABLE["source_defines_span"], "reference"].tolist(), "record_twin_matches": TABLE["record_twin_matches"].tolist(), "ecc_start": ECC_START, "ecc_end": ECC_END,
           "ecc_clean": ECC_START == ECC_END, "elapsed_s": round(time.perf_counter() - NOTEBOOK_STARTED, 1), "tables": ["reports/original_vs_twin.csv", "reports/extremes.csv", "reports/members.csv", "reports/extra.json"]}
SUMMARY_PATH = RUN.write_json(RUN.dir("reports") / "run_summary.json", SUMMARY, role="report")
stage.step(summary=SUMMARY_PATH, tables=",".join(SUMMARY["tables"]))
for row in TABLE_ROWS:
    stage.step(reference=row["reference"], original_m=row["original_m"], twin_m=row["twin_m"], difference_m=row["twin_minus_original_m"], published_m=row["published_m"], verdict=row["verdict"])
stage.done(elapsed_s=SUMMARY["elapsed_s"])
print(f"[summary] target={TARGET} rows={SUMMARY['rows']} equal_to_the_millimetre={SUMMARY['equal_to_the_millimetre']} of {SUMMARY['single_extent_rows']} single-extent rows; not_comparable={SUMMARY['not_comparable']}; record_twin_matches={SUMMARY['record_twin_matches']}; ecc_start={ECC_START} ecc_end={ECC_END} clean={SUMMARY['ecc_clean']}; elapsed_s={SUMMARY['elapsed_s']}; summary={SUMMARY_PATH}", flush=True)
