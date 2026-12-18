# %% [markdown]
# # Asset Validation V1
#
# Reuse and reproduction study, experiment `asset_validation_v1`, plan-item. This run validates one published release of a telescope's inspection scene with every rule the NVIDIA Asset Validator holds and with the project's own scene contract, scores every finding against the release's curated allowlist, and shows that the same rules reject a small stage authored with known defects. Twin Studio reads its tables to show the rule results of a release.

# %% [markdown]
# ## Contents
#
# - [1. Setup & Provenance](#1-setup--provenance)
# - [2. Parameters](#2-parameters)
# - [3. Subject](#3-subject)
# - [4. Predefined Rules](#4-predefined-rules)
# - [5. Custom Rules](#5-custom-rules)
# - [6. Rejected Fixture](#6-rejected-fixture)
# - [7. Validation Tables](#7-validation-tables)
# - [8. Figures](#8-figures)
# - [9. Acceptance & Close-Out](#9-acceptance--close-out)

# %% [markdown]
# ## 1. Setup & Provenance
#
# ### 1.1 Imports & Environment
#
# The pinned kernel, the package harness, the validation program the release checks use and the fixture program.

# %%
# imports
import json  # records
import os  # attempt binding
import platform  # runtime identity
import re  # published paths inside a finding's message
import sys  # interpreter identity
import time  # wall-clock
from pathlib import Path  # every path in this run

import matplotlib.pyplot as plt  # figures
import numpy as np  # host arrays for the figures
import pandas as pd  # host frames and display
import yaml  # the curated allowlist
from IPython.display import display  # dataframe display
from matplotlib.ticker import MaxNLocator  # whole-number ticks for counts
from pxr import Usd, UsdGeom, UsdShade  # the subject's own counts
from tqdm.auto import tqdm  # one progress bar over the fixture stages

import dtlib  # package root
from dtlib import acceptance, allocation, config, devicehealth, figures, perf, publication, report, run, telemetry  # harness
from dtlib import twin_catalog as tc  # asset index and target readers the evidence library uses
from programs import asset_validate, contract_rules, validation_fixture  # the validator, the scene contract and the fixture

NOTEBOOK_STARTED = time.perf_counter()
EXPERIMENT = "asset_validation_v1"
STUDY = "reuse_reproduction"
VALIDATION_SCHEMA = "asset-validation-v1"
TEAM_ROOT = Path(dtlib.__file__).resolve().parents[2]
report.defined("ENV", experiment=EXPERIMENT, study=STUDY, python=platform.python_version(), executable=sys.executable, pandas=pd.__version__, numpy=np.__version__, usd=".".join(str(part) for part in Usd.GetVersion()))

# %% [markdown]
# ### 1.2 Allocation
#
# The validation engine is a host library; the tables of its findings are joined and counted on the granted device, so the run reads the allocation it was given first.

# %%
# read the granted allocation
GRANTED = allocation.detect()
DEVICE_UUID = GRANTED.device_uuids[0] if GRANTED.device_uuids else ""
display(pd.DataFrame([{"job_id": GRANTED.job_id or "absent", "source": GRANTED.source, "shards": GRANTED.shards, "budget_mib": GRANTED.budget_mib, "cpus": GRANTED.cpus, "device_uuid": DEVICE_UUID or "absent"}]).T.rename(columns={0: "value"}))
report.defined("ALLOC", in_allocation=GRANTED.in_allocation, budget_mib=GRANTED.budget_mib, device=DEVICE_UUID or "absent")

# %% [markdown]
# ### 1.3 Attempt Binding & Seed
#
# The run binds to the attempt allocated for this experiment and seeds every library from the project seed. Nothing here is random; the seed is recorded so the run's identity is complete.

# %%
# bind the run to its allocated attempt
ATTEMPT_ROOT = Path(os.environ["DT_ATTEMPT_ROOT"])
ATTEMPT = json.loads((ATTEMPT_ROOT / "attempt.json").read_text(encoding="utf-8"))
if ATTEMPT["experiment"] != EXPERIMENT:
    raise ValueError(f"attempt {ATTEMPT['attempt_id']} was allocated for {ATTEMPT['experiment']}, not {EXPERIMENT}")
WORKSPACE = ATTEMPT_ROOT / "outputs"
WORKSPACE.mkdir(parents=True, exist_ok=True)
SEEDED = run.seed_everything()
GIT = run.git_identity(TEAM_ROOT)
report.defined("ATTEMPT", attempt=ATTEMPT["attempt_id"], protocol_sha256=ATTEMPT["protocol_sha256"][:16], seed=run.PROJECT_SEED, code_commit=GIT["commit"][:12], worktree=GIT["state"])

# %% [markdown]
# ## 2. Parameters
#
# Every input and tunable from the common layer, the telescope's own layer, which names its scene contract and its curated allowlist as the release checks read them, and this experiment's layer. The frames are cuDF on the granted device; a test run on a host without a device may name pandas for a structure check, and that choice is recorded in the resolved configuration.

# %%
# resolve and freeze the configuration
TARGET = os.environ.get("DT_TARGET", "jwst")
K = config.Registry(EXPERIMENT, [TEAM_ROOT / "config" / "common" / "pipeline.yaml", TEAM_ROOT / "config" / "targets" / TARGET / "target.yaml", TEAM_ROOT / "config" / "experiments" / f"{EXPERIMENT}.yaml"])
RUN_MODE = K.run_mode
PKG_PATH = config.path_resolver(TEAM_ROOT)
ASSETS_ROOT = Path(K("VALIDATION_ASSETS_ROOT", "${DT_ASSETS_ROOT}"))
GROUP = K("VALIDATION_GROUP", "digital_twin")
RAW_ROOT = Path(K("VALIDATION_RAW_ROOT", "${DT_RAW}"))
STORYLINE_PATH = TEAM_ROOT / K("VALIDATION_STORYLINE", "config/storyline_v1.yaml")
PACKAGE_KNOB = K("VALIDATION_PACKAGE", "", note="the release under validation by its pinned versions/<version> path; empty reads the telescope's current release from the asset index")
ALLOWLIST_PATH = K("VALIDATOR_ALLOWLIST", f"config/targets/{TARGET}/validator_allowlist.yaml", PKG_PATH, note="the telescope's curated allowlist, the one the release checks score the validator against")
SHIPPED_ALLOWLIST_FILE = K("VALIDATION_SHIPPED_ALLOWLIST", "validator_allowlist_v1.json")
SCENE_CONTRACT = K("SCENE_CONTRACT", "interface/v1/scene_contract_v1.yaml", PKG_PATH, note="the telescope's frozen scene contract; a release ships it under the same file name")
MAX_ERRORS = K("VALIDATION_MAX_ERRORS", 0, int, units="issues")
ISSUE_SAMPLE = K("VALIDATION_ISSUE_SAMPLE", 25, int, units="messages")
DISABLED_RULES = tuple(config.as_str_list(K("VALIDATION_DISABLED_RULES", "")))
FIXTURE_EXPECTED = dict(pair.split("=", 1) for pair in config.as_str_list(K("VALIDATION_FIXTURE_DEFECTS", "")))
FIXTURE_LIMIT = K("VALIDATION_FIXTURE_LIMIT", 0, int, test=K("VALIDATION_FIXTURE_LIMIT_TEST", 1, int, units="defects"), units="defects", note="seeded defects validated; zero validates every one")
ENGINE = K("VALIDATION_ENGINE", "cudf", valid="cudf|pandas")
FIGURE_DPI = K("VALIDATION_FIGURE_DPI", 150, int)
AXIS_HEADROOM = K("VALIDATION_FIGURE_AXIS_HEADROOM", 1.6, float, units="ratio", note="how far the count axis of a figure runs past its longest bar, so that the label written beside the bar fits")
TELEMETRY_INTERVAL_S = K("TELEMETRY_INTERVAL_S", 5.0, float, units="s")
CONFIG_HASH = K.freeze()
if ENGINE == "pandas" and RUN_MODE != "test":
    raise RuntimeError("VALIDATION_ENGINE=pandas is a structure check for test mode only; the run of record joins its tables on the granted device")
if ENGINE == "cudf" and not (GRANTED.in_allocation and DEVICE_UUID):
    raise RuntimeError(f"no granted device (in_allocation={GRANTED.in_allocation}); run inside a shard grant")
if not FIXTURE_EXPECTED:
    raise ValueError("VALIDATION_FIXTURE_DEFECTS names no seeded defect; the run must show that its rules reject a defective stage")
RUN = run.Run.open(EXPERIMENT, WORKSPACE / "runs", CONFIG_HASH, run_mode=RUN_MODE, subdirs=("figures", "tables", "validation", "fixture"), resolved_config_yaml=K.to_yaml())
ACCEPT = acceptance.Sheet(EXPERIMENT)
display(pd.DataFrame(K.rows())[["knob", "value", "source", "units"]])
print(f"[PARAMS] mode={RUN_MODE} target={TARGET} engine={ENGINE} max_errors={MAX_ERRORS} disabled_rules={list(DISABLED_RULES) or 'none'} fixture_defects={len(FIXTURE_EXPECTED)} fixture_limit={FIXTURE_LIMIT} config_hash={CONFIG_HASH[:12]} run={RUN.run_id}")

# %% [markdown]
# ### 2.1 Device, Engine & Telemetry
#
# The card's memory-integrity state is read at the start and again at close-out, the dataframe engine is loaded on the granted device, and compute sampling starts here.

# %%
# snapshot ECC, load the engine and start the compute sampler
ECC_START = devicehealth.ecc_snapshot(DEVICE_UUID) if DEVICE_UUID else {}
if ECC_START:
    RUN.write_json(RUN.dir("reports") / "ecc_start.json", ECC_START, role="report")
    if str(ECC_START.get("remap_pending", "No")).strip().lower() == "yes":
        raise RuntimeError(f"the granted card {ECC_START['uuid']} has a pending row remap; resubmit after the system operator resets it")
if ENGINE == "cudf":
    import cudf as xdf  # NVIDIA RAPIDS cuDF: joins and group-bys on the granted device

    ENGINE_VERSION = f"cudf {xdf.__version__}"
else:
    xdf = pd
    ENGINE_VERSION = f"pandas {pd.__version__}"
SAMPLER = telemetry.Sampler(interval_s=TELEMETRY_INTERVAL_S, device_uuid=DEVICE_UUID).start()
SAMPLER.set_phase("setup")
print(f"[DEVICE] uuid={ECC_START.get('uuid', 'none')} ecc_mode={ECC_START.get('mode', 'none')} corrected={ECC_START.get('corrected_volatile', 'none')} uncorrected={ECC_START.get('uncorrected_volatile', 'none')} remap_pending={ECC_START.get('remap_pending', 'none')}")
print(f"[ENGINE] {ENGINE_VERSION} telemetry_interval_s={TELEMETRY_INTERVAL_S}")

# %% [markdown]
# ### 2.2 Frame Helpers
#
# Findings move to the device as one frame per stage, and every table is counted there the same way.

# %%
# helpers that move finding rows to the device and count them per rule
ISSUE_COLUMNS = ["rule", "severity", "path", "location", "message"]
PUBLISHED_FILE = re.compile(re.escape(str(ASSETS_ROOT / GROUP)) + r"/([A-Za-z0-9_]+)/versions/([A-Za-z0-9_.]+)/")


def to_engine(rows: list[dict], columns: list[str]) -> object:
    """Host rows as one engine frame with text columns as strings."""
    clean = pd.DataFrame(rows, columns=columns).fillna("").astype(str)
    return clean if ENGINE == "pandas" else xdf.from_pandas(clean)


def host(frame: object) -> pd.DataFrame:
    """An engine frame on the host for display, plotting and writing."""
    return frame if isinstance(frame, pd.DataFrame) else frame.to_pandas()


def portable(record: dict, roots: dict[str, Path]) -> dict:
    """A finding with each named folder written as its role, a file of another published version as deliverable@version/file, a location kept only where it is a path inside the scene, and no absolute folder of the workstation."""
    out = dict(record)
    for role, root in roots.items():
        out["message"] = out["message"].replace(str(root), f"<{role}>")
    out["message"] = PUBLISHED_FILE.sub(r"\1@\2/", out["message"]).replace(str(RAW_ROOT), "<raw>")
    out["location"] = out["location"] if out["location"].startswith("/") and not any(out["location"].startswith(str(root)) for root in roots.values()) else ""
    return out


def count_by_rule(issues: object) -> pd.DataFrame:
    """Findings, failures, warnings, the parts they touch and how many the allowlist explains, per rule, counted on the device and returned in rule order."""
    if not len(issues):
        return pd.DataFrame(columns=["rule", "findings", "failures", "warnings", "parts", "explained", "unexplained"])
    work = issues.copy()
    work["failure"] = work["severity"].isin(["ERROR", "FAILURE"]).astype("int64")
    work["one"] = 1
    work["where"] = work["path"].where(work["path"] != "", work["location"])
    # a finding on the stage itself names no part and counts toward none
    work["where"] = work["where"].where(work["where"] != "", None)
    counted = work.groupby("rule").agg({"one": "sum", "failure": "sum", "explained": "sum", "where": "nunique"}).reset_index()
    counted = host(counted).rename(columns={"one": "findings", "failure": "failures", "where": "parts"}).sort_values("rule").reset_index(drop=True)
    counted["warnings"] = counted["findings"] - counted["failures"]
    counted["unexplained"] = counted["findings"] - counted["explained"]
    return counted[["rule", "findings", "failures", "warnings", "parts", "explained", "unexplained"]]


# nothing to show here: the helpers are definitions, and each table is displayed in the stage that builds it
report.defined("HELPERS", engine=ENGINE, to_engine="host rows to one engine frame", host="engine frame to the host", portable="a finding without a folder of the workstation", count_by_rule="per-rule counts on the device")

# %% [markdown]
# ## 3. Subject
#
# The release under validation is the telescope's current release in the asset index unless the package setting names another pinned version. Its own files give the scene root, the frozen scene contract and the allowlist it shipped with.

# %%
# resolve the release, its root, its contract and its allowlists
SAMPLER.set_phase("subject")
stage = report.start("SUBJECT", target=TARGET, assets_root=ASSETS_ROOT, group=GROUP)
STORY = tc.read_yaml(STORYLINE_PATH)
PINS = [tc.pin(row) for row in tc.current_rows(ASSETS_ROOT, GROUP)]
TARGET_ROWS = [row for row in tc.targets(TEAM_ROOT, PINS, STORY["scene_deliverable"], STORY["target_display_knob"], STORY.get("source_model"), RAW_ROOT) if row["target"] == TARGET]
if len(TARGET_ROWS) != 1:
    raise RuntimeError(f"target {TARGET!r} has no published {STORY['scene_deliverable']} under {ASSETS_ROOT / GROUP}")
TARGET_ROW = TARGET_ROWS[0]
PACKAGE = Path(PACKAGE_KNOB) if PACKAGE_KNOB else Path(TARGET_ROW["scene_pin_path"])
INDEX_ROW = next((row for row in tc.index_rows(ASSETS_ROOT, GROUP) if row["deliverable"] == TARGET_ROW["scene_deliverable"] and Path(row["path"]) == PACKAGE), None)
if INDEX_ROW is None:
    raise FileNotFoundError(f"{PACKAGE} is not a published version of {TARGET_ROW['scene_deliverable']} in the asset index")
stage.step(resolved="release", deliverable=INDEX_ROW["deliverable"], version=INDEX_ROW["version"], status=INDEX_ROW["status"])
ROOTS = sorted(PACKAGE.glob(f"{INDEX_ROW['deliverable']}_*.usd*"))
if len(ROOTS) != 1:
    raise FileNotFoundError(f"{PACKAGE} holds {len(ROOTS)} scene roots named {INDEX_ROW['deliverable']}_*.usd*; one is expected")
ROOT = ROOTS[0]
CONTRACT_PATH = PACKAGE / SCENE_CONTRACT.name
SHIPPED_PATH = PACKAGE / SHIPPED_ALLOWLIST_FILE
for needed in (CONTRACT_PATH, SHIPPED_PATH, ALLOWLIST_PATH):
    if not needed.is_file():
        raise FileNotFoundError(f"the validation of {INDEX_ROW['deliverable']}@{INDEX_ROW['version']} needs {needed}")
CURATED = yaml.safe_load(ALLOWLIST_PATH.read_text(encoding="utf-8"))
SHIPPED = json.loads(SHIPPED_PATH.read_text(encoding="utf-8"))
MESH_SETS = {entry["mesh_set"]: set(SHIPPED.get("affected_meshes", {}).get(rule, [])) for rule, entry in CURATED["rules"].items() if entry.get("mesh_set")}
stage.step(resolved="files", root=ROOT.name, contract=CONTRACT_PATH.name, shipped_allowlist=SHIPPED_PATH.name, curated_allowlist=ALLOWLIST_PATH.name, allowlist_rules=len(CURATED["rules"]), mesh_sets={name: len(members) for name, members in MESH_SETS.items()})
OPENED = Usd.Stage.Open(str(ROOT))
if OPENED is None:
    raise RuntimeError(f"the scene root {ROOT} did not open")
PRIMS = list(OPENED.Traverse())
SUBJECT = {"target": TARGET, "display_name": TARGET_ROW["display_name"], "deliverable": INDEX_ROW["deliverable"], "release": INDEX_ROW["version"], "status": INDEX_ROW["status"], "published_utc": INDEX_ROW["published_utc"], "manifest_sha256": INDEX_ROW["manifest_sha256"],
           "pin_path": str(PACKAGE), "root": ROOT.name, "root_sha256": publication.sha256_file(ROOT), "prims": len(PRIMS), "meshes": sum(1 for prim in PRIMS if prim.IsA(UsdGeom.Mesh)), "materials": sum(1 for prim in PRIMS if prim.IsA(UsdShade.Material)),
           "contract": CONTRACT_PATH.name, "contract_sha256": publication.sha256_file(CONTRACT_PATH), "shipped_allowlist": SHIPPED_PATH.name, "shipped_allowlist_sha256": publication.sha256_file(SHIPPED_PATH), "curated_allowlist": str(ALLOWLIST_PATH.relative_to(TEAM_ROOT)), "curated_allowlist_sha256": publication.sha256_file(ALLOWLIST_PATH)}
del OPENED, PRIMS
display(pd.DataFrame([SUBJECT]).T.rename(columns={0: "value"}))
stage.done(release=f"{SUBJECT['deliverable']}@{SUBJECT['release']}", prims=SUBJECT["prims"], meshes=SUBJECT["meshes"], materials=SUBJECT["materials"], root_sha256=SUBJECT["root_sha256"][:12])

# %% [markdown]
# ## 4. Predefined Rules
#
# ### 4.1 Rules Of The Engine
#
# Every rule the NVIDIA Asset Validator holds, with the category the engine files it under and its own description. A rule this run disables is listed as not run.

# %%
# list every rule of the engine
SAMPLER.set_phase("predefined_rules")
CATALOGUE = pd.DataFrame(asset_validate.rule_catalogue(DISABLED_RULES))
UNKNOWN_DISABLED = sorted(set(DISABLED_RULES) - set(CATALOGUE["rule"]))
if UNKNOWN_DISABLED:
    raise KeyError(f"VALIDATION_DISABLED_RULES names rules the engine does not hold: {UNKNOWN_DISABLED}")
display(CATALOGUE.groupby("category").agg(rules=("rule", "count"), enabled=("enabled", "sum")).reset_index())
print(f"[RULES] engine=usd_validation_nvidia {asset_validate.ENGINE_VERSION} rules={len(CATALOGUE)} enabled={int(CATALOGUE['enabled'].sum())} categories={CATALOGUE['category'].nunique()}")

# %% [markdown]
# ### 4.2 Findings On The Release
#
# Run every enabled rule on the scene root and score each finding against the curated allowlist as the release checks do: a finding is explained only when its rule, its severity and its mesh set or message match one entry.

# %%
# validate the scene root and score every finding against the allowlist
stage = report.start("VALIDATE", root=ROOT.name, rules=int(CATALOGUE["enabled"].sum()), max_errors=MAX_ERRORS, allowlist=ALLOWLIST_PATH.name)
VALIDATED = asset_validate.run(ROOT, disable_rules=DISABLED_RULES, sample=ISSUE_SAMPLE)
stage.step(done="engine", findings=VALIDATED["total"], failures=VALIDATED["errors"], warnings=VALIDATED["warnings"], rules_with_findings=len(VALIDATED["by_rule"]))
SCORE = asset_validate.score_allowlist(VALIDATED["records"], CURATED, MESH_SETS)
UNEXPLAINED_KEYS = {(r["rule"], r["severity"], r["path"], r["message"]) for r in SCORE["unexplained_records"]}
ISSUE_ROWS = [{**portable(record, {"release": PACKAGE}), "explained": (record["rule"], record["severity"], record["path"], record["message"]) not in UNEXPLAINED_KEYS} for record in VALIDATED["records"]]
ISSUES = to_engine(ISSUE_ROWS, ISSUE_COLUMNS)
ISSUES["explained"] = (xdf.Series if ENGINE == "cudf" else pd.Series)([int(row["explained"]) for row in ISSUE_ROWS], dtype="int64")
stage.step(done="score", explained=SCORE["allowed"], unexplained=SCORE["unexplained"], unexplained_failures=SCORE["unexplained_errors"])
COUNTED = count_by_rule(ISSUES)
REASONS = {rule: str(entry.get("plain") or "") for rule, entry in CURATED["rules"].items()}
RECORD_REASONS = {rule: str(entry.get("reason") or "") for rule, entry in CURATED["rules"].items()}
COUNT_COLUMNS = ("findings", "failures", "warnings", "parts", "explained", "unexplained")
RULES = CATALOGUE.merge(COUNTED, on="rule", how="left").fillna(dict.fromkeys(COUNT_COLUMNS, 0))
RULES = RULES.astype(dict.fromkeys(COUNT_COLUMNS, "int64"))
RULES["verdict"] = np.select([~RULES["enabled"], RULES["findings"] == 0, RULES["unexplained"] == 0], ["not run", "passed", "explained"], default="failed")
RULES["reason"] = [REASONS.get(rule, "") if verdict == "explained" else "" for rule, verdict in zip(RULES["rule"], RULES["verdict"], strict=True)]
RULES["reason_as_recorded"] = [RECORD_REASONS.get(rule, "") if verdict == "explained" else "" for rule, verdict in zip(RULES["rule"], RULES["verdict"], strict=True)]
UNWORDED = sorted(RULES.loc[(RULES["verdict"] == "explained") & (RULES["reason"] == ""), "rule"])
if UNWORDED:
    raise ValueError(f"{ALLOWLIST_PATH} explains findings of {UNWORDED} without the reader's sentence (plain) each entry owes")
RULES.insert(1, "kind", "predefined")
VALIDATOR_AT_BAR = SCORE["unexplained"] == 0 and SCORE["unexplained_errors"] <= MAX_ERRORS
display(RULES[RULES["findings"] > 0][["rule", "category", "findings", "failures", "warnings", "parts", "explained", "unexplained", "verdict"]])
display(pd.DataFrame([row for row in ISSUE_ROWS if not row["explained"]][:ISSUE_SAMPLE], columns=ISSUE_COLUMNS))
stage.done(findings=VALIDATED["total"], explained=SCORE["allowed"], unexplained=SCORE["unexplained"], rules_passed=int((RULES["verdict"] == "passed").sum()), rules_explained=int((RULES["verdict"] == "explained").sum()), rules_failed=int((RULES["verdict"] == "failed").sum()), at_bar=VALIDATOR_AT_BAR)

# %% [markdown]
# ## 5. Custom Rules
#
# The project's own rules are the fields of the frozen scene contract the release ships: stage metadata, the component hierarchy, labels, residual prims, zones and references. Each field is one rule with what it expected and what the scene showed.

# %%
# score the scene root against the contract it ships
SAMPLER.set_phase("custom_rules")
stage = report.start("CONTRACT", contract=CONTRACT_PATH.name, root=ROOT.name)
CONTRACT_REPORT = contract_rules.validate(ROOT, CONTRACT_PATH)
CUSTOM = pd.DataFrame([{"rule": f"{v.field}: {v.check}", "kind": "custom", "field": v.field, "check": v.check, "expected": v.expected, "measured": v.measured, "detail": v.detail, "verdict": "passed" if v.passed else "failed"} for v in CONTRACT_REPORT.verdicts])
stage.step(checks=len(CUSTOM), passed=int((CUSTOM["verdict"] == "passed").sum()), failed=int((CUSTOM["verdict"] == "failed").sum()))
display(CUSTOM[["field", "check", "expected", "measured", "verdict"]])
stage.done(green=CONTRACT_REPORT.green, checks=len(CUSTOM), failed=len(CONTRACT_REPORT.failed))

# %% [markdown]
# ## 6. Rejected Fixture
#
# A panel with a bound material is authored clean and once for each seeded defect. Each defective stage must be reported by the rule the settings name for its defect, with no allowlist to explain it, and the clean stage must not be reported by that rule. A rule that separates the two has shown that a passing release passed for a reason.

# %%
# author and validate the clean fixture and one stage per seeded defect
SAMPLER.set_phase("fixture")
UNKNOWN_DEFECTS = sorted(set(FIXTURE_EXPECTED) - set(validation_fixture.DEFECTS))
UNKNOWN_RULES = sorted(set(FIXTURE_EXPECTED.values()) - set(CATALOGUE["rule"]))
if UNKNOWN_DEFECTS or UNKNOWN_RULES:
    raise KeyError(f"VALIDATION_FIXTURE_DEFECTS names defects the fixture program does not author {UNKNOWN_DEFECTS} or rules the engine does not hold {UNKNOWN_RULES}")
DEFECTS = list(FIXTURE_EXPECTED)[:FIXTURE_LIMIT] if FIXTURE_LIMIT else list(FIXTURE_EXPECTED)
stage = report.start("FIXTURE", defects=len(DEFECTS), folder=RUN.dir("fixture"))
CLEAN_PATH = validation_fixture.build(RUN.dir("fixture") / "clean.usda")
RUN.register(CLEAN_PATH, role="fixture_stage")
CLEAN = asset_validate.run(CLEAN_PATH, disable_rules=DISABLED_RULES, sample=ISSUE_SAMPLE)
FIXTURE_ROOTS = {"fixture": RUN.dir("fixture")}
CLEAN_BY_RULE = count_by_rule(to_engine([{**portable(r, FIXTURE_ROOTS), "explained": 0} for r in CLEAN["records"]], [*ISSUE_COLUMNS, "explained"]).astype({"explained": "int64"}))
stage.step(stage="clean", findings=CLEAN["total"], rules_with_findings=len(CLEAN["by_rule"]))
FIXTURE_ROWS, FIXTURE_ISSUES = [], []
with tqdm(DEFECTS, desc="fixture stages", unit="stage") as bar:
    for defect in bar:
        expected = FIXTURE_EXPECTED[defect]
        path = validation_fixture.build(RUN.dir("fixture") / f"{defect}.usda", defect)
        RUN.register(path, role="fixture_stage")
        found = asset_validate.run(path, disable_rules=DISABLED_RULES, sample=ISSUE_SAMPLE)
        scored = asset_validate.score_allowlist(found["records"], {"rules": {}}, {})
        records = [portable(r, FIXTURE_ROOTS) for r in found["records"]]
        by_rule = count_by_rule(to_engine([{**r, "explained": 0} for r in records], [*ISSUE_COLUMNS, "explained"]).astype({"explained": "int64"}))
        reported = int(by_rule.loc[by_rule["rule"] == expected, "findings"].sum())
        on_clean = int(CLEAN_BY_RULE.loc[CLEAN_BY_RULE["rule"] == expected, "findings"].sum())
        FIXTURE_ROWS.append({"defect": defect, "what": (validation_fixture.DEFECTS[defect].__doc__ or "").strip(), "stage": path.name, "sha256": publication.sha256_file(path), "expected_rule": expected, "findings": found["total"], "failures": found["errors"],
                             "reported_by": ", ".join(by_rule["rule"]), "expected_rule_findings": reported, "expected_rule_findings_on_clean": on_clean, "unexplained": scored["unexplained"], "rejected": reported > 0 and on_clean == 0 and scored["unexplained"] > 0})
        FIXTURE_ISSUES.extend({"defect": defect, **record} for record in records)
        bar.set_postfix(defect=defect, findings=found["total"], rejected=FIXTURE_ROWS[-1]["rejected"])
        stage.step(stage=path.name, expected_rule=expected, findings=found["total"], expected_rule_findings=reported, on_clean=on_clean, rejected=FIXTURE_ROWS[-1]["rejected"])
FIXTURE = pd.DataFrame(FIXTURE_ROWS)
display(FIXTURE[["defect", "expected_rule", "findings", "failures", "reported_by", "expected_rule_findings", "expected_rule_findings_on_clean", "rejected"]])
stage.done(defects=len(FIXTURE), rejected=int(FIXTURE["rejected"].sum()), clean_findings=CLEAN["total"])

# %% [markdown]
# ## 7. Validation Tables
#
# Each table is written to a temporary file and replaced, with its row count and digest in the manifest; then each is read back and compared with its manifest row. The header names the release, the engine and the counts a reader needs first.

# %%
# write every table atomically with its digest, then reload and compare
SAMPLER.set_phase("tables")
VALIDATION_DIR = RUN.dir("validation")
ISSUES_HOST = host(ISSUES)
ISSUES_HOST["explained"] = ISSUES_HOST["explained"].astype(bool)
WRITTEN = {"rules": RULES, "custom_rules": CUSTOM, "issues": ISSUES_HOST[[*ISSUE_COLUMNS, "explained"]], "fixture": FIXTURE, "fixture_issues": pd.DataFrame(FIXTURE_ISSUES, columns=["defect", *ISSUE_COLUMNS])}
MANIFEST_ROWS = []
stage = report.start("WRITE", tables=len(WRITTEN), folder=VALIDATION_DIR)
for name, frame in WRITTEN.items():
    path = VALIDATION_DIR / f"{name}.csv"
    temporary = path.with_suffix(".csv.tmp")
    frame.to_csv(temporary, index=False)
    temporary.replace(path)
    RUN.register(path, role="validation_table")
    MANIFEST_ROWS.append({"table": name, "file": path.name, "rows": len(frame), "columns": len(frame.columns), "bytes": path.stat().st_size, "sha256": publication.sha256_file(path)})
    stage.step(table=name, rows=len(frame), bytes=path.stat().st_size, sha256=MANIFEST_ROWS[-1]["sha256"][:12])
VALIDATION_MANIFEST = pd.DataFrame(MANIFEST_ROWS)
MANIFEST_PATH = VALIDATION_DIR / "MANIFEST.csv"
VALIDATION_MANIFEST.to_csv(MANIFEST_PATH.with_suffix(".csv.tmp"), index=False)
MANIFEST_PATH.with_suffix(".csv.tmp").replace(MANIFEST_PATH)
RUN.register(MANIFEST_PATH, role="validation_manifest")
RELOAD = pd.DataFrame([{"table": row["table"], "rows_match": len(pd.read_csv(VALIDATION_DIR / row["file"])) == row["rows"], "digest_match": publication.sha256_file(VALIDATION_DIR / row["file"]) == row["sha256"]} for row in MANIFEST_ROWS])
RELOAD_OK = bool(RELOAD["rows_match"].all() and RELOAD["digest_match"].all())
HEADER = {"schema": VALIDATION_SCHEMA, "experiment": EXPERIMENT, "attempt": ATTEMPT["attempt_id"], "run_mode": RUN_MODE, "commit": GIT["commit"], "worktree": GIT["state"], "slurm_job_id": GRANTED.job_id or "", "engine": f"usd_validation_nvidia {asset_validate.ENGINE_VERSION}", "subject": SUBJECT,
          "counts": {"rules": len(RULES), "rules_run": int(RULES["enabled"].sum()), "rules_passed": int((RULES["verdict"] == "passed").sum()), "rules_explained": int((RULES["verdict"] == "explained").sum()), "rules_failed": int((RULES["verdict"] == "failed").sum()), "findings": VALIDATED["total"], "failures": VALIDATED["errors"], "warnings": VALIDATED["warnings"],
                     "explained": SCORE["allowed"], "unexplained": SCORE["unexplained"], "custom_rules": len(CUSTOM), "custom_rules_failed": int((CUSTOM["verdict"] == "failed").sum()), "fixture_defects": len(FIXTURE), "fixture_rejected": int(FIXTURE["rejected"].sum()), "fixture_clean_findings": CLEAN["total"]},
          "max_errors": MAX_ERRORS, "disabled_rules": list(DISABLED_RULES), "tables": {row["table"]: {"rows": row["rows"], "sha256": row["sha256"]} for row in MANIFEST_ROWS}}
HEADER_PATH = RUN.write_json(VALIDATION_DIR / "validation.json", HEADER, role="validation_header")
RUN.write_json(RUN.dir("reports") / "asset_validator.json", {**VALIDATED, "stage": ROOT.name, "samples": {}, "records": [portable(record, {"release": PACKAGE}) for record in VALIDATED["records"]]}, role="report")
display(VALIDATION_MANIFEST.merge(RELOAD, on="table"))
stage.done(tables=len(MANIFEST_ROWS), bytes=int(VALIDATION_MANIFEST["bytes"].sum()), reload_ok=RELOAD_OK, header=HEADER_PATH)

# %% [markdown]
# ## 8. Figures
#
# ### 8.1 Findings By Rule
#
# Every rule with a finding on the release: how many findings the allowlist explains and how many it does not, with the rule's verdict.

# %%
# draw the findings of the release by rule, explained and unexplained
SAMPLER.set_phase("figures")
figures.use_project_theme()
WITH_FINDINGS = RULES[RULES["findings"] > 0].sort_values("findings")
print(f"[FIGURE] drawing findings by rule rows={len(WITH_FINDINGS)} release={SUBJECT['deliverable']}@{SUBJECT['release']}", flush=True)
fig, axis = plt.subplots(figsize=(10, 0.5 * max(len(WITH_FINDINGS), 1) + 2.0))
axis.barh(WITH_FINDINGS["rule"], WITH_FINDINGS["explained"], color=figures.ACCENT, label="explained by the list of accepted findings")
axis.barh(WITH_FINDINGS["rule"], WITH_FINDINGS["unexplained"], left=WITH_FINDINGS["explained"], color=figures.SERIES_COLORS[2], label="unexplained")
for row in WITH_FINDINGS.itertuples():
    where = f"on {row.parts} part{'' if row.parts == 1 else 's'}" if row.parts else "on the scene itself"
    axis.annotate(f"{row.findings} finding{'' if row.findings == 1 else 's'} {where}, {row.verdict}", (row.findings, row.rule), xytext=(6, 0), textcoords="offset points", va="center", fontsize=8)
axis.set_xscale("symlog")
axis.set_xlim(0, float(WITH_FINDINGS["findings"].max()) * AXIS_HEADROOM if len(WITH_FINDINGS) else 1.0)
axis.set_xlabel("findings, logarithmic scale")
axis.set_title(f"{SUBJECT['display_name']} {SUBJECT['release']}: findings of the {int(RULES['enabled'].sum())} rules run")
axis.legend(fontsize=8)
fig.tight_layout()
FIGURE_RULES = figures.publish(fig, RUN.dir("figures") / "findings_by_rule.png", subject="findings of the release by rule, split into those the list of accepted findings explains and those it does not", sidecar={"release": f"{SUBJECT['deliverable']}@{SUBJECT['release']}", "rules": WITH_FINDINGS[["rule", "category", "findings", "failures", "warnings", "parts", "explained", "unexplained", "verdict"]].to_dict(orient="records"), "rules_run": int(RULES["enabled"].sum()), "rules_passed": int((RULES["verdict"] == "passed").sum())}, dpi=FIGURE_DPI)
print(f"[FIGURE] findings by rule rows={len(WITH_FINDINGS)} path={FIGURE_RULES}")

# %% [markdown]
# ### 8.2 Fixture Against Its Control
#
# For each seeded defect, the findings of the rule expected to report it on the defective stage beside the same rule's findings on the clean stage.

# %%
# draw each seeded defect's expected rule on the defective stage and on the clean one
print(f"[FIGURE] drawing the fixture against its control defects={len(FIXTURE)}", flush=True)
fig, axis = plt.subplots(figsize=(10, 0.5 * max(len(FIXTURE), 1) + 2.0))
POSITIONS = np.arange(len(FIXTURE))
axis.barh(POSITIONS + 0.2, FIXTURE["expected_rule_findings"], height=0.4, color=figures.ACCENT, label="defective scene")
axis.barh(POSITIONS - 0.2, FIXTURE["expected_rule_findings_on_clean"], height=0.4, color=figures.SERIES_COLORS[1], label="clean scene")
for position, row in zip(POSITIONS, FIXTURE.itertuples(), strict=True):
    axis.annotate("rejected" if row.rejected else "not rejected", (row.expected_rule_findings, position + 0.2), xytext=(6, 0), textcoords="offset points", va="center", fontsize=8)
    axis.annotate(f"{row.expected_rule_findings_on_clean} on the clean scene", (row.expected_rule_findings_on_clean, position - 0.2), xytext=(6, 0), textcoords="offset points", va="center", fontsize=8)
axis.set_xlim(0, float(FIXTURE["expected_rule_findings"].max()) * AXIS_HEADROOM if len(FIXTURE) else 1.0)
axis.set_yticks(POSITIONS)
axis.set_yticklabels([f"{row.defect.replace('_', ' ')}  [{row.expected_rule}]" for row in FIXTURE.itertuples()], fontsize=8)
axis.set_xlabel("findings of the expected rule")
axis.xaxis.set_major_locator(MaxNLocator(integer=True))
axis.set_title("Seeded defects: the expected rule on the defective and on the clean scene")
axis.legend(fontsize=8)
fig.tight_layout()
FIGURE_FIXTURE = figures.publish(fig, RUN.dir("figures") / "fixture_against_control.png", subject="findings of the rule expected to report each seeded defect, on the defective scene and on the clean one", sidecar={"fixture": FIXTURE.drop(columns=["what"]).to_dict(orient="records"), "clean_findings": CLEAN["total"]}, dpi=FIGURE_DPI)
print(f"[FIGURE] fixture against control defects={len(FIXTURE)} rejected={int(FIXTURE['rejected'].sum())} path={FIGURE_FIXTURE}")

# %% [markdown]
# ## 9. Acceptance & Close-Out
#
# ### 9.1 Acceptance
#
# The bars of the protocol, each with the table that decides it. The memory-integrity bar is recorded after the card is read again in the next cell.

# %%
# record the acceptance criteria that the tables decide
RAN = RULES[RULES["enabled"]]
ACCEPT.record("AV-01", "The release's scene root opens and every rule the engine holds ran on it", passed=SUBJECT["prims"] > 0 and len(RAN) == len(RULES) and len(RULES) > 0, measured=f"prims={SUBJECT['prims']} meshes={SUBJECT['meshes']} rules={len(RULES)} run={len(RAN)} disabled={list(DISABLED_RULES) or 'none'}", evidence="validation/rules.csv, validation/validation.json")
ACCEPT.record("AV-02", "Every finding of a predefined rule on the release is explained by the curated allowlist, with no unexplained failure beyond the configured count", passed=VALIDATOR_AT_BAR, measured=f"findings={VALIDATED['total']} failures={VALIDATED['errors']} explained={SCORE['allowed']} unexplained={SCORE['unexplained']} unexplained_failures={SCORE['unexplained_errors']} max_errors={MAX_ERRORS}", evidence="validation/issues.csv, validation/rules.csv")
ACCEPT.record("AV-03", "Every field of the scene contract the release ships passes on its scene root", passed=bool(CONTRACT_REPORT.green), measured=f"checks={len(CUSTOM)} failed={len(CONTRACT_REPORT.failed)}", evidence="validation/custom_rules.csv")
ACCEPT.record("AV-04", "Every seeded defect is reported by the rule named for it on its defective stage and not on the clean stage, and no allowlist explains it", passed=bool(len(FIXTURE)) and bool(FIXTURE["rejected"].all()), measured=f"defects={len(FIXTURE)} rejected={int(FIXTURE['rejected'].sum())} clean_stage_findings={CLEAN['total']}", evidence="validation/fixture.csv, validation/fixture_issues.csv")
ACCEPT.record("AV-05", "Every table reloads with the row count and digest its manifest row records", passed=RELOAD_OK, measured=f"tables={len(RELOAD)} all_match={RELOAD_OK}", evidence="validation/MANIFEST.csv")
display(ACCEPT.frame())
print(f"[ACCEPTANCE so far] counts={ACCEPT.counts}")

# %% [markdown]
# ### 9.2 Device & Compute
#
# The card's memory-integrity state at the end of the run beside its state at the start, and compute across the phases from the sampler.

# %%
# snapshot ECC again, stop the sampler and plot compute across the phases
ECC_END = devicehealth.ecc_snapshot(DEVICE_UUID) if DEVICE_UUID else {}
ECC_CLEAN = devicehealth.clean_between(ECC_START, ECC_END) if ECC_START else None
if ECC_END:
    RUN.write_json(RUN.dir("reports") / "ecc_end.json", ECC_END, role="report")
    display(pd.DataFrame([ECC_START, ECC_END], index=["start", "end"]).T)
ACCEPT.record("AV-06", "No uncorrected memory error and no uncorrectable row remap appeared on the granted card during the run", passed=ECC_CLEAN if ECC_START else None, measured=f"uncorrected_start={ECC_START.get('uncorrected_volatile', 'no device')} uncorrected_end={ECC_END.get('uncorrected_volatile', 'no device')} remap_pending_end={ECC_END.get('remap_pending', 'no device')}", evidence="reports/ecc_start.json, reports/ecc_end.json")
display(ACCEPT.frame())
ACCEPTANCE_PATH = RUN.write_json(RUN.dir("reports") / "acceptance.json", ACCEPT.payload(), role="report")
if ECC_CLEAN is False:
    raise RuntimeError(f"an uncorrected memory error or an uncorrectable row remap appeared on {ECC_END.get('uuid')} during the run; its tables are void, report the card to the system operator")
SAMPLES = SAMPLER.stop()
TELEMETRY_PATH = SAMPLER.write(RUN.dir("reports") / "telemetry.parquet")
PHASES = perf.phase_table(SAMPLES)
display(PHASES)
FIGURE_COMPUTE = figures.publish(figures.compute_plot(SAMPLES, title=f"Compute across {EXPERIMENT} phases"), RUN.dir("figures") / "compute_usage.png", subject="processor, device, device memory, host memory, disk and network across every phase", sidecar={"phases": PHASES.to_dict(orient="records"), "ecc_start": ECC_START, "ecc_end": ECC_END}, dpi=FIGURE_DPI)
print(f"[ACCEPTANCE] green={ACCEPT.green} counts={ACCEPT.counts} path={ACCEPTANCE_PATH}")
print(f"[TELEMETRY] samples={len(SAMPLES)} phases={len(PHASES)} peak_gpu_mib={SAMPLER.peak_gpu_mib():,.0f} ecc_clean={ECC_CLEAN} figure={FIGURE_COMPUTE}")

# %% [markdown]
# ### 9.3 Close-Out
#
# The headline counts and the artifact paths a reviewer needs; the validation folder is what the application reads.

# %%
# close the run with the headline counts and artifact paths
ELAPSED_S = time.perf_counter() - NOTEBOOK_STARTED
SUMMARY = {**RUN.identity(), "attempt": ATTEMPT["attempt_id"], "protocol_sha256": ATTEMPT["protocol_sha256"], "engine": ENGINE_VERSION, "validator": f"usd_validation_nvidia {asset_validate.ENGINE_VERSION}", "target": TARGET, "release": f"{SUBJECT['deliverable']}@{SUBJECT['release']}", **HEADER["counts"],
           "validation_dir": str(VALIDATION_DIR), "acceptance_green": ACCEPT.green, "acceptance_counts": ACCEPT.counts, "device_uuid": DEVICE_UUID, "ecc_clean": ECC_CLEAN, "elapsed_s": round(ELAPSED_S, 1)}
SUMMARY_PATH = RUN.write_json(RUN.dir("reports") / "run_summary.json", SUMMARY, role="report")
display(pd.DataFrame([{k: tc.text_of(v) for k, v in SUMMARY.items()}]).T.rename(columns={0: "value"}))
print(f"[{EXPERIMENT} done] green={ACCEPT.green} release={SUMMARY['release']} rules={SUMMARY['rules']} passed={SUMMARY['rules_passed']} explained={SUMMARY['rules_explained']} failed={SUMMARY['rules_failed']} findings={SUMMARY['findings']} unexplained={SUMMARY['unexplained']} custom_rules={SUMMARY['custom_rules']} fixture_rejected={SUMMARY['fixture_rejected']}/{SUMMARY['fixture_defects']} elapsed_s={ELAPSED_S:.1f} validation={VALIDATION_DIR} summary={SUMMARY_PATH}")
