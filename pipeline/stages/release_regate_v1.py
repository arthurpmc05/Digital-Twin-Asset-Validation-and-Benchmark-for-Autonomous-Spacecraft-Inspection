# %% [markdown]
# # Release Re-Gate V1
#
# Reuse and reproduction study, experiment `release_regate_v1`, plan-item and plan-item. A target release made by derivation inherits its source's release gate, and the gate set grew after the earliest releases were judged. This notebook judges one published or staged package itself, read-only, on the release gate's own programs and bars, so every gate's evidence is produced on the version a set pins. Phase 1 judges GATE-01 to GATE-04 and GATE-09 from the package's files. Phase 2 judges the rendering gates in the same run: the labelled sample and scripted episode (GATE-05), glare consistency against the certified package (GATE-06), the assembly animation (GATE-07), the look-dev review of this package (GATE-08) and the golden-set regression against the release it supersedes (GATE-10). Protocol `studies/reuse_reproduction/protocols/release_regate_v1.md`.

# %% [markdown]
# ## Contents
#
# - [1. Setup & Provenance](#1-setup--provenance)
# - [2. Parameters](#2-parameters)
# - [3. Package Identity](#3-package-identity)
# - [4. Composition, Contract & Validator](#4-composition-contract--validator)
# - [5. Scale & Frames](#5-scale--frames)
# - [6. Acceptance Report](#6-acceptance-report)
# - [7. Custody & Records](#7-custody--records)
# - [8. Named Checks](#8-named-checks)
# - [9. Render Inputs](#9-render-inputs)
# - [10. Downstream Consumability](#10-downstream-consumability)
# - [11. Glare Consistency](#11-glare-consistency)
# - [12. Assembly Animation](#12-assembly-animation)
# - [13. Look-Dev Standing](#13-look-dev-standing)
# - [14. Golden-Set Regression](#14-golden-set-regression)
# - [15. Acceptance & Close-Out](#15-acceptance--close-out)

# %% [markdown]
# ## 1. Setup & Provenance
#
# ### 1.1 Imports & Environment
#
# The pinned kernel, the release gate's own programs and the harness. Phase 1 opens USD layers, CSV, JSON and YAML on the host; phase 2 renders the package in the container inside the granted device and reduces the frames there.

# %%
# imports
import functools  # the glare captures' lane callback bound once
import getpass  # invoking account for the cache root and the records
import json  # records
import os  # attempt binding and target
import platform  # runtime identity
import re  # commit form
import shutil  # staging copies and tool discovery
import subprocess  # ECC snapshots, ffmpeg and the golden-set packaging tool
import sys  # interpreter for the packaging tool
import textwrap  # whole measurements wrapped in the acceptance figure
import time  # wall-clock
from pathlib import Path  # paths

import matplotlib.pyplot as plt  # figures
from matplotlib.patches import Patch  # legend entry for a declared change
import numpy as np  # frame arrays and finite checks
import pandas as pd  # tables
import yaml  # contract, allowlist and specifications
from IPython.display import display  # dataframe display
from pxr import Usd, UsdGeom, UsdLux, UsdShade  # stage inspection, sample stage and sun intensity
from tqdm.auto import tqdm  # progress over the assembly frames' edge reads

import dtlib  # package root
from dtlib import acceptance, allocation, appearance_audit, assembly_framing, benchmark_sample, cache, config, decision_stats, dimensions, figures, final_scene_gate, glare, lanerun, lookdev, montage, preset_metering, regate, regression, render_category, renders, renderstage, report, run, sample_lamps, scene, semantic_labels, telemetry, thinfilm  # harness and the release gate's measurements
from programs import acceptance_report, asset_validate, assembly_steps, contract_rules, golden_gate, named_checks, provenance_check, rebuild_stages, scripted_episode  # the release gate's programs

NOTEBOOK_STARTED = time.perf_counter()
EXPERIMENT = "release_regate_v1"
STUDY = "reuse_reproduction"
TEAM_ROOT = Path(dtlib.__file__).resolve().parents[2]
TARGET = os.environ.get("DT_TARGET", "jwst")
GRANTED = allocation.detect()
THEME = figures.use_project_theme()
report.defined("ENV", experiment=EXPERIMENT, study=STUDY, target=TARGET, python=platform.python_version(), pandas=pd.__version__, numpy=np.__version__, team_root=TEAM_ROOT, allocation=GRANTED.source, devices=len(GRANTED.device_uuids), budget_mib=GRANTED.budget_mib, figure_background=THEME["background"])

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
# The release gate's own layers, common then appearance audit then target then the release gate's experiment layer, then this experiment and its per-target layer, so every bar this run applies is the value the release gate applies to the same target. The per-target re-gate layer names only what is particular to the reissued release: its declared glare change and the golden set of the release it supersedes.

# %%
# resolve and freeze the configuration
LAYERS = [TEAM_ROOT / "config" / "common" / "pipeline.yaml", TEAM_ROOT / "config" / "experiments" / "appearance_audit_v1.yaml", TEAM_ROOT / "config" / "targets" / TARGET / "target.yaml", TEAM_ROOT / "config" / "experiments" / "release_gate_v1.yaml", TEAM_ROOT / "config" / "experiments" / f"{EXPERIMENT}.yaml", TEAM_ROOT / "config" / "targets" / TARGET / f"{EXPERIMENT}.yaml"]
K = config.Registry(EXPERIMENT, LAYERS)
PKG_PATH = config.path_resolver(TEAM_ROOT)
RUN_MODE = K.run_mode
PACKAGE = Path(K("REGATE_PACKAGE", "", note="the package under judgement, by its pinned versions/<version> path or the package directory of the attempt that derived it"))
PUBLISHED_AS = K("REGATE_PUBLISHED_AS", "", note="for a package not yet landed, the custody version directory it lands in on approval")
RECORDS = Path(K("REGATE_RECORDS", "${DT_RECORDS}"))
FRAME_GRAPH = Path(K("NAMED_CHECK_FRAME_GRAPH", "${DT_ASSETS}/frame_reference/versions/v2/interface/frame_graph.json", note="the published plan-item frame graph GATE-09's mission-frames check reads, by its pinned version path; it is judged with the calibration it cites"))
# a target the graph carries no frame for is judged without a calibration, so its mission-frames check records the missing frame (reported and not judged outside the mission, failing for a mission target) instead of the re-gate stopping
FRAME_CALIBRATION = final_scene_gate.graph_calibration(FRAME_GRAPH, TARGET, TEAM_ROOT, absent="none")
ANOMALY_SCENES = K("REGATE_ANOMALY_SCENES", named_checks.published_anomaly_scenes(TARGET), note="the target's published anomaly set for the fault-truth check, by its pinned version path; the default resolves the current publication to its version path and is empty for a target that has published none; set empty for a target that has one, the check is unjudged and fails GATE-09")
SCENE_CONTRACT = K("SCENE_CONTRACT", "interface/v1/scene_contract_v1.yaml", PKG_PATH, note="the target's frozen scene contract; the package ships it under the same file name")
VALIDATOR_ALLOWLIST = K("VALIDATOR_ALLOWLIST", f"config/targets/{TARGET}/validator_allowlist.yaml", PKG_PATH, note="the target's curated allowlist the release gate scores the validator against")
SUBTREE_SPEC = K("SUBTREE_SPEC", f"config/targets/{TARGET}/subtree_spec.yaml", PKG_PATH)
REFERENCE_DIMENSIONS = K("REFERENCE_DIMENSIONS", f"config/targets/{TARGET}/reference_dimensions.yaml", PKG_PATH)
RELEASE_PROVENANCE = K("RELEASE_PROVENANCE", f"config/targets/{TARGET}/release_provenance.yaml", PKG_PATH)
PRIMARY_MIRROR_SEGMENTS = K("PRIMARY_MIRROR_SEGMENTS", 18, int, units="prims")
COMPOSE_MIN_BOUND_FRACTION = K("COMPOSE_MIN_BOUND_FRACTION", 1.0, float, units="fraction")
VALIDATOR_MAX_ERRORS = K("VALIDATOR_MAX_ERRORS", 0, int, units="issues")
VALIDATOR_ISSUE_SAMPLE = K("VALIDATOR_ISSUE_SAMPLE", 25, int, units="messages")
SCALE_TOLERANCE_FRACTION = K("SCALE_TOLERANCE_FRACTION", 0.05, float, units="fraction")
ACCEPTANCE_MIN_RENDERS = K("ACCEPTANCE_MIN_RENDERS", 12, int, units="renders")
ACCEPTANCE_MIN_BOUND_FRACTION = K("ACCEPTANCE_MIN_BOUND_FRACTION", 0.95, float, units="fraction")
CONTRACT_LABEL_ATTRIBUTE = K("CONTRACT_LABEL_ATTRIBUTE", "semantic:class")
APPEARANCE_GATE = K("APPEARANCE_GATE", False, config.as_bool, note="adds the appearance_integrity dimension, as the release gate does for this target")
APPEARANCE_SPEC = K("APPEARANCE_SPEC", f"config/targets/{TARGET}/appearance_spec.yaml", PKG_PATH)
APPEARANCE_OPTICAL_CLASSES = set(K("APPEARANCE_OPTICAL_CLASSES", "", config.as_str_list))
APPEARANCE_FACETING_CLASSES = set(K("APPEARANCE_FACETING_CLASSES", "", config.as_str_list))
APPEARANCE_COATED_FAMILIES = set(K("AUDIT_COATED_FAMILIES", "", config.as_str_list))
SHADING_NETWORK_JSON = K("SHADING_NETWORK_JSON", "", config.as_path)
MEASURED_ROOT = K("MEASURED_ROOT", "/World/Looks/MeasuredMaterials")
LIBRARY_ROOT = K("LIBRARY_ROOT", "/World/Looks/MaterialLibrary")
APPEARANCE_THRESHOLDS = appearance_audit.Thresholds(
    grayscale_spread_max=K("AUDIT_GRAYSCALE_SPREAD_MAX", 0.02, float, units="fraction"),
    below_surface_fraction_max=K("AUDIT_BELOW_SURFACE_MAX", 0.01, float, units="fraction"),
    uv_abs_max=K("AUDIT_UV_ABS_MAX", 100.0, float, units="texture units"),
    coincident_tolerance_m=K("AUDIT_COINCIDENT_TOLERANCE_M", 0.001, float, units="m"),
    footprint_iou_min=K("AUDIT_FOOTPRINT_IOU_MIN", 0.8, float, units="fraction"),
    tint_hue_low_deg=K("AUDIT_TINT_HUE_LOW_DEG", 250.0, float, units="deg"),
    tint_hue_high_deg=K("AUDIT_TINT_HUE_HIGH_DEG", 355.0, float, units="deg"),
    tint_saturation_min=K("AUDIT_TINT_SATURATION_MIN", 0.05, float, units="fraction"),
    faceted_fraction_max=K("AUDIT_FACETED_FRACTION_MAX", 0.1, float, units="fraction"),
    faceted_angle_deg=K("AUDIT_FACETED_ANGLE_DEG", 1.0, float, units="deg"),
    faceted_crease_deg=K("AUDIT_FACETED_CREASE_DEG", 30.0, float, units="deg"),
)
CUSTODY_FILES = K("REGATE_CUSTODY_FILES", "PUBLICATION.json,PUBLICATION_MANIFEST.csv", note="the publisher's records a landed version carries beside its package manifest, set aside by the acceptance report")
FIGURE_DPI = K("FIGURE_DPI", 140, int, units="dpi")
FIGURE_MIN_WIDTH_PX = K("FIGURE_MIN_WIDTH_PX", 1600, int, units="px", note="VS-1's figure width floor; the acceptance figure refuses to publish narrower")
ACCEPT_FIGURE_WIDTH_IN = K("ACCEPT_FIGURE_WIDTH_IN", 15.0, float, units="in", note="the acceptance figure's width; at FIGURE_DPI 140 it draws 2,100 px")
ACCEPT_WRAP_CHARS = K("ACCEPT_WRAP_CHARS", 160, int, units="characters", note="line length the acceptance figure wraps each whole measurement at; no measurement is cut")
TELEMETRY_INTERVAL_S = K("TELEMETRY_INTERVAL_S", 5.0, float, units="s")

# phase 2: the rendering gates, on the release gate's own knobs
RENDER_GATES = K("REGATE_RENDER_GATES", True, config.as_bool, note="judge GATE-05 to GATE-08 and GATE-10 by rendering the package in this allocation; false records them not judged, as the phase 1 runs on the CPU partition did")
CACHE_ROOT = K("CACHE_ROOT", Path(f"${DT_SCRATCH}/{getpass.getuser()}/digital_twin/cache"), config.as_path, note="identity-keyed capture cache for the sample and the animation, as the release gate keeps them; a hit is validated file by file")
CACHE_ENABLED = K("CACHE_ENABLED", True, config.as_bool)
CACHE_REFRESH = K("CACHE_REFRESH", False, config.as_bool)
ARM_RESUME = K("REGATE_ARM_RESUME", True, config.as_bool, note="a glare or regression launch that finished in this attempt is reused by a later job of the same attempt; each arm keeps its own entries inside the attempt, so the certified package's repeat is never satisfied by its first render")
RELEASE_BASELINE_METERING = K("RELEASE_BASELINE_METERING", "own_sun", valid="own_sun|candidate", note="the certified-baseline arms meter (ladder) or probe (fixed) by the angle-ordered rule under the Sun their own package authors, so a preset whose Sun moved between releases neither meters nor probes the baseline on a view its own Sun backlights; candidate takes the package's calibration view for every arm, as before")
GLARE_REPEATS = K("REGATE_GLARE_REPEATS", 1, int, units="repeats", note="GATE-06 look 2: the added repeat renders of the certified package per population view, arms baseline_repeat_r1 to _rk at the baseline arm's own exposure; rendered only when REGATE_GLARE_REPEAT_POPULATION names the population, so a re-gate without one renders as before")
GLARE_REPEAT_POPULATION_TEXT = K("REGATE_GLARE_REPEAT_POPULATION", "", note="GATE-06 look 2: a population read (tools/gate06_read.py population mode, presets.<preset>.ids as preset/view with ids_sha256) naming the views each repeat renders; empty renders no added repeat")
KIT_CACHE_FAMILY = K("REGATE_KIT_CACHE_FAMILY", "release_regate", note="the Kit shader cache the glare and regression launches share, one per worker lane, so only the first launch on a lane compiles the scenes' shaders; it holds compiled shaders, never a frame")
LIGHTING_PRESETS = K("LIGHTING_PRESETS", f"config/targets/{TARGET}/lighting_presets.yaml", PKG_PATH)
LIGHTING_VARIANT_PRIM = K("LIGHTING_VARIANT_PRIM", "/World/Environment", note="the prim carrying the lighting preset variant set on every packaged root")
LIGHTING_VARIANT_SET = K("LIGHTING_VARIANT_SET", "lighting")
BENCHMARK_SCHEMA = K("BENCHMARK_SCHEMA", "${DT_OTHER_PACKAGE}", config.as_path, note="the Benchmark team's published schema the labelled sample is validated against")
CONSUMABILITY_SAMPLE_FRAMES = K("CONSUMABILITY_SAMPLE_FRAMES", 10, int, test=K("CONSUMABILITY_SAMPLE_FRAMES_TEST", 3, int), units="frames")
SAMPLE_FRAME_DT_S = K("SAMPLE_FRAME_DT_S", 2.0, float, units="s")
SAMPLE_TASK_LABEL = K("SAMPLE_TASK_LABEL", "mirror_inspection", valid="approach_hold|sunshield_survey|mirror_inspection|anomaly_detection")
SAMPLE_PRESET = K("SAMPLE_PRESET", "mirror_specular")
SAMPLE_PROBE_VIEW_RULE = K("SAMPLE_PROBE_VIEW_RULE", "nearest_sun", valid="nearest_sun|first", note="the sample frame the fixed-exposure capture probes: nearest_sun takes the frame nearest the Sun the sample stage authors for the preset, by a recorded decision's order, so a moved preset Sun cannot leave the probe on a backlit frame; first probes the first frame, as before")
SAMPLE_RENDER_CATEGORY = K("SAMPLE_RENDER_CATEGORY", "mission_physics", valid="mission_physics|controlled_variation|presentation")
SAMPLE_WIDTH = K("SAMPLE_WIDTH", 1920, int, test=K("SAMPLE_WIDTH_TEST", 640, int), units="px")
SAMPLE_HEIGHT = K("SAMPLE_HEIGHT", 1080, int, test=K("SAMPLE_HEIGHT_TEST", 360, int), units="px")
SAMPLE_TOTAL_SPP = K("SAMPLE_TOTAL_SPP", 128, int, test=K("SAMPLE_TOTAL_SPP_TEST", 16, int), units="samples")
SAMPLE_TIMEOUT_S = K("SAMPLE_TIMEOUT_S", 7200.0, float, units="s")
SAMPLE_EXPOSURE_RULE = K("SAMPLE_EXPOSURE_RULE", "bracket", valid="inspector|bracket|package", note="a recorded decision: inspector exposes the labelled sample by the inspector's camera law with its floodlights held on, metered on the sample's own trajectory frames (dtlib.sample_lamps); a recorded decision: bracket takes inspector v6.2's two-exposure bracket with every lamp on, one pair for the set, fused; package renders it Sun-only at the package's exposure")
SAMPLE_INSPECTOR = Path(K("SAMPLE_INSPECTOR", "", note="the inspector release by its version path whose camera law and floodlights expose the sample"))
SAMPLE_INSPECTOR_ENGINEERING = K("SAMPLE_INSPECTOR_ENGINEERING", "engineering_v6.json", note="the inspector release's engineering record, which its vehicle adapter's must equal")
SAMPLE_VEHICLE_MANIFEST = Path(K("SAMPLE_VEHICLE_MANIFEST", "", note="the sealed vehicle adapter of SAMPLE_INSPECTOR"))
SAMPLE_NAVIGATION_CAMERA = K("SAMPLE_NAVIGATION_CAMERA", "PortNavigation", note="the camera whose mount stands at each trajectory eye and whose bounds the controller exposes within")
SAMPLE_RANGE_SPEC = Path(K("SAMPLE_RANGE_SPEC", "", note="the inspector sheet with the range channel the controller reads"))
SAMPLE_RANGE_SPEC_SHA256 = K("SAMPLE_RANGE_SPEC_SHA256", "", note="the pin of SAMPLE_RANGE_SPEC")
SAMPLE_ENCOUNTER = TEAM_ROOT / K("SAMPLE_ENCOUNTER", "config/observatory/encounter_{target}.json", note="the target's encounter: the battery state bounds the lamp budget, the array drive limit sets the wings").format(target=TARGET)
SAMPLE_SETTLE_FRAMES = K("SAMPLE_SETTLE_FRAMES", 8, int, units="frames", note="the controller's run-in on the first trajectory frame before its exposure lock")
SAMPLE_FLOOD_SPP = K("SAMPLE_FLOOD_SPP", 256, int, test=K("SAMPLE_FLOOD_SPP_TEST", 32, int), units="samples", note="the floodlight component's sample count")
SAMPLE_STROBE_SPP = K("SAMPLE_STROBE_SPP", 256, int, test=K("SAMPLE_STROBE_SPP_TEST", 32, int), units="samples", note="the strobe component's sample count under the bracket rule")
SAMPLE_SPP_PER_ITERATION = K("SAMPLE_SPP_PER_ITERATION", 128, int, units="samples", note="the Kit per-iteration sample count; a component above it accumulates over iterations")
SAMPLE_REQUIRED_MIB = K("SAMPLE_REQUIRED_MIB", 11602, int, units="MiB")
SAMPLE_START_RADIUS_FRACTION = K("SAMPLE_START_RADIUS_FRACTION", 0.9, float, units="fraction of the corridor radius")
SAMPLE_ELEVATION_DEG = K("SAMPLE_ELEVATION_DEG", 15.0, float, units="deg")
SAMPLE_AZIMUTH_START_DEG = K("SAMPLE_AZIMUTH_START_DEG", 20.0, float, units="deg")
SAMPLE_AZIMUTH_SWEEP_DEG = K("SAMPLE_AZIMUTH_SWEEP_DEG", 120.0, float, units="deg")
SAMPLE_SPECULAR_SCALE = K("SAMPLE_SPECULAR_SCALE", 1.0, float)
SEGMENT_SEMANTIC_CLASS = K("SEGMENT_SEMANTIC_CLASS", "primary_mirror_segment", note="the taxonomy class the mirror family binds to; selects the library row whose roughness the sample metadata carries")
EPISODE_STEPS = K("EPISODE_STEPS", 2400, int, test=K("EPISODE_STEPS_TEST", 200, int), units="steps")
EPISODE_SEED = K("EPISODE_SEED", 50, int)
EPISODE_ABORT_INJECT_STEP = K("EPISODE_ABORT_INJECT_STEP", 600, int, test=K("EPISODE_ABORT_INJECT_STEP_TEST", 50, int), units="step")
EPISODE_ABORT_FRACTION = K("EPISODE_ABORT_FRACTION", 0.9, float, units="fraction")
GLARE_REVIEWERS = K("GLARE_REVIEWERS", "", config.as_str_list)
GLARE_REVIEWERS_MIN = K("GLARE_REVIEWERS_MIN", 1, int, units="reviewers")
GLARE_RATIO_TOL_STOPS = K("GLARE_RATIO_TOL_STOPS", 1.0, float, units="stops")
GLARE_BASELINE_RECORD_TEXT = K("GLARE_BASELINE_RECORD", "", note="the certified release's glare review record, declared by the target layer; paired and reported beside the package baseline")
GLARE_BASELINE_RECORD = Path(GLARE_BASELINE_RECORD_TEXT) if GLARE_BASELINE_RECORD_TEXT else None
GLARE_ESTIMATOR = K("GLARE_ESTIMATOR", "stratified_paired_log2", note="the estimator that gates; the other is reported beside it")
GLARE_UNLIT_QUANTA = K("GLARE_UNLIT_QUANTA", 1.0, float, units="quanta")
GLARE_MIN_GROUP_PIXELS = K("GLARE_MIN_GROUP_PIXELS", 1, int, units="pixels")
GLARE_MIN_PAIRS_PER_STRATUM = K("GLARE_MIN_PAIRS_PER_STRATUM", 3, int, units="pairs")
GLARE_UNMEASURED_FRAME_EQUIVALENCE = K("GLARE_UNMEASURED_FRAME_EQUIVALENCE", True, config.as_bool)
GLARE_BASELINE_PACKAGE_TEXT = K("GLARE_BASELINE_PACKAGE", "", note="the certified release package root the target layer declares, rendered twice in this allocation at the package's views and exposure")
GLARE_BASELINE_PACKAGE = Path(GLARE_BASELINE_PACKAGE_TEXT) if GLARE_BASELINE_PACKAGE_TEXT else None
GLARE_BASELINE_MANIFEST = K("GLARE_BASELINE_MANIFEST", "asset_manifest.csv", note="the manifest beside the certified root whose row for that root its bytes must match; a published layer deliverable carries PUBLICATION_MANIFEST.csv")
RENDER_SET = K("REGATE_RENDER_SET", "GATE-05,GATE-06,GATE-07,GATE-10", config.as_str_list, note="the rendering gates this run renders; a gate outside the set is recorded blocked, so a certification run of the glare baseline renders GATE-06 alone")
LAUNCH_SETTINGS = K("REGATE_LAUNCH_SETTINGS", "{}", json.loads, note="renderer settings every render launch of the regate (sample, glare, assembly and regression) sets at start, as a JSON object; empty keeps every setting as released (roman_render_repeat_v1 section 4)")
GLARE_EXPECTED_CHANGE_TEXT = K("GLARE_EXPECTED_CHANGE", "", note="the declared appearance change of the package under judgement against the certified baseline; the per-target re-gate layer names the record for the reissued release")
GLARE_EXPECTED_CHANGE = PKG_PATH(GLARE_EXPECTED_CHANGE_TEXT) if GLARE_EXPECTED_CHANGE_TEXT else None
GLARE_HIGHLIGHT_LEVEL = K("GLARE_HIGHLIGHT_LEVEL", 0.9, float, units="fraction")
GLARE_NUMERATOR_CLASSES = K("GLARE_NUMERATOR_CLASSES", "primary_mirror_segment", config.as_str_list)
if GLARE_NUMERATOR_CLASSES is None:
    raise ValueError(f"the {TARGET} target layer declares GLARE_NUMERATOR_CLASSES absent; the re-gate does not yet carry the absent-numerator and first-release rules of release_gate_v1, so judge this target with release_gate_v1")
GLARE_DENOMINATOR_CLASSES = K("GLARE_DENOMINATOR_CLASSES", "thermal_blanket,spacecraft_bus", config.as_str_list)
GLARE_ESTIMATORS = ("stratified_paired_log2", "median_per_render_ratio")
GLARE_BUFFER = K("GLARE_BUFFER", "rgb", note="the buffer the glare ratio's class means are read from: rgb, the eight-bit frame with a one-quantum floor, as every record before the amendment; hdr, the exposed float HdrColor of the same frame, with the floor scaled by the frame's exposure over its preset's, so a clip-capped view is judged lit as at its preset time (release_regate_v1 amendment 2026-12-14)")
if GLARE_BUFFER not in ("rgb", "hdr"):
    raise ValueError(f"GLARE_BUFFER={GLARE_BUFFER!r} is neither rgb nor hdr")
if GLARE_ESTIMATOR not in GLARE_ESTIMATORS:
    raise ValueError(f"GLARE_ESTIMATOR={GLARE_ESTIMATOR!r} is not one of {GLARE_ESTIMATORS}")
VIEWS_PER_PRESET = K("REGATE_VIEWS_PER_PRESET", 0, int, test=K("REGATE_VIEWS_PER_PRESET_TEST", 1, int), units="views", note="views per preset the glare arms render, the calibration view first; zero renders every shipped view, and a test run's subset never stands as a verdict; GATE-10 always renders every golden view")
RELEASE_RENDER_WORKERS = K("RELEASE_RENDER_WORKERS", 1, int, units="workers", note="Kit processes rendering the arms at once; the job's measured plan names the operating point")
RELEASE_RENDER_REQUIRED_MIB = K("RELEASE_RENDER_REQUIRED_MIB", 11602, int, units="MiB", note="one 1080p release capture process, the validation stage's admission figure")
RELEASE_RENDER_TIMEOUT_S = K("RELEASE_RENDER_TIMEOUT_S", 7200.0, float, units="s", note="the container step's stall bound, matching the sample capture")
RELEASE_EXPOSURE_MODE = K("RELEASE_EXPOSURE_MODE", "fixed", note="fixed renders every arm at the exposure validation metered; ladder meters each arm on its own scene at the preset's calibration view")
if RELEASE_EXPOSURE_MODE not in ("fixed", "ladder"):
    raise ValueError(f"RELEASE_EXPOSURE_MODE must be fixed or ladder, got {RELEASE_EXPOSURE_MODE!r}")
REQUIRE_SEMANTIC_CLASSES = K("REQUIRE_SEMANTIC_CLASSES", 2, int, units="classes")
BASELINE_REQUIRE_SEMANTIC_CLASSES = K("BASELINE_REQUIRE_SEMANTIC_CLASSES", 1, int, units="classes")
SAMPLE_REQUIRE_SEMANTIC_CLASSES = K("SAMPLE_REQUIRE_SEMANTIC_CLASSES", 1, int, units="classes")
MAX_UNLABELLED_FRACTION = K("MAX_UNLABELLED_FRACTION", 0.01, float, units="fraction")
ASSEMBLY_RENDER_CATEGORY = K("ASSEMBLY_RENDER_CATEGORY", "presentation", valid="mission_physics|controlled_variation|presentation")
ASSEMBLY_VARIANT_SET = K("ASSEMBLY_VARIANT_SET", "assemblyStep")
ASSEMBLY_CLASS_ORDER = K("ASSEMBLY_CLASS_ORDER", "primary_mirror_segment,secondary_support_strut,secondary_mirror,sunshield_boom,sunshield_membrane,spacecraft_bus,solar_array_panel,antenna_dish", config.as_str_list)
ASSEMBLY_VIEW = K("ASSEMBLY_VIEW", "three_quarter_upper", note="the shipped validation view the animation renders through, read from the package's own capture report")
ASSEMBLY_VIEW_PRESET = K("ASSEMBLY_VIEW_PRESET", "mirror_specular", note="the preset whose shipped capture report supplies the animation camera")
ASSEMBLY_FRAMING = K("ASSEMBLY_FRAMING", "bounds", valid="bounds|shipped", note="bounds keeps the shipped view's lens and direction and sets the camera back until the package's world bounds fit the frame; shipped renders through the shipped view as it is")
ASSEMBLY_FRAME_MARGIN = K("ASSEMBLY_FRAME_MARGIN", 1.10, float, units="ratio", note="the frame half-size over the farthest bounds corner's projected half-size; above 1 keeps a margin round the package")
ASSEMBLY_EDGE_BAND_PX = K("ASSEMBLY_EDGE_BAND_PX", 1, int, units="px", note="GATE-07's edge check: no subject pixel of any frame in this many rows or columns at each frame edge")
ASSEMBLY_ANNOTATORS = K("ASSEMBLY_ANNOTATORS", "rgb,distance_to_camera", note="GATE-07: the buffers each assembly frame captures, the release gate's set by default; a target whose early steps render dark adds HdrColor so the capture's blank guard judges them by their radiance")
ASSEMBLY_WIDTH = K("ASSEMBLY_WIDTH", 1280, int, test=K("ASSEMBLY_WIDTH_TEST", 480, int), units="px")
ASSEMBLY_HEIGHT = K("ASSEMBLY_HEIGHT", 720, int, test=K("ASSEMBLY_HEIGHT_TEST", 270, int), units="px")
ASSEMBLY_TOTAL_SPP = K("ASSEMBLY_TOTAL_SPP", 64, int, test=K("ASSEMBLY_TOTAL_SPP_TEST", 16, int), units="samples")
ASSEMBLY_FRAME_S = K("ASSEMBLY_FRAME_S", 0.8, float, units="s")
ASSEMBLY_FPS = K("ASSEMBLY_FPS", 30, int, units="fps")
ASSEMBLY_CRF = K("ASSEMBLY_CRF", 18, int, units="crf")
ASSEMBLY_FIGURE_COLUMNS = K("ASSEMBLY_FIGURE_COLUMNS", 6, int, units="panels")
ASSEMBLY_TIMEOUT_S = K("ASSEMBLY_TIMEOUT_S", 7200.0, float, units="s")
ASSEMBLY_REQUIRED_MIB = K("ASSEMBLY_REQUIRED_MIB", 11602, int, units="MiB")
LOOKDEV_SUMMARY_TEXT = K("REGATE_LOOKDEV_SUMMARY", "", note="GATE-08: the run_summary.json of the lookdev_review_v1 run of this package in package mode; empty leaves GATE-08 blocked as owed")
LOOKDEV_APPROVED_RUN = K("LOOKDEV_APPROVED_RUN", "", note="GATE-08: the lookdev_review_v1 run whose contact sheets the project team approved for this package")
INSPECTOR_READ_TEXT = K("REGATE_INSPECTOR_READ", "", note="GATE-08: the summary.json of the GATE-08 read of this package's inspector frames; set, it stands in place of the look-dev review")
INSPECTOR_DECISION = K("REGATE_INSPECTOR_DECISION", "", note="GATE-08: the filed decision that names GATE-08 and cites that read by its path or sha256")
INSPECTOR_MIN_SPP = K("REGATE_INSPECTOR_MIN_SPP", 1024, int, units="samples", note="GATE-08: the full run's sample count the read's renders must reach; a preview read never decides the gate")
DECISIONS_FILE = Path(K("REGATE_DECISIONS", str(RECORDS.parents[1] / "decision_lines.md"), note="GATE-08: the file of dated decision lines the inspector decision is filed in"))
GOLDEN_CAPTURE_ORDER = K("REGATE_GOLDEN_CAPTURE_ORDER", "given", note="GATE-10: the order the golden set's views were captured in, so each view takes the samples its capture position seeds; the published golden sets were captured in the request's order, before captures grouped views by variant selection")
LOOKDEV_CARRY_CORRECTIONS = K("REGATE_LOOKDEV_CARRY_CORRECTIONS", "reissue,licence", config.as_str_list, note="GATE-08: derivation corrections that edit no layer, under which the approved review of the source release stands for the derived package when its root bytes equal the source's (a recorded decision)")
GOLDEN_RUN_TEXT = K("REGATE_GOLDEN_RUN", "", note="GATE-10: the golden_set_design run directory of the release this package supersedes, preferably its sealed record; empty blocks GATE-10")
GOLDEN_RUN_JOB = K("REGATE_GOLDEN_JOB", "", note="GATE-10: the scheduler job that ran that golden set")
GOLDEN_RUN_COMMIT = K("REGATE_GOLDEN_COMMIT", "", note="GATE-10: the full commit that golden set ran")
GLARE_ANNOTATORS = K("RELEASE_GLARE_ANNOTATORS", "rgb,distance_to_camera,normals,semantic_segmentation,instance_segmentation", note="GATE-06: the buffers of the release, baseline and repeat captures; a target whose views render dark adds HdrColor so the capture's blank guard judges them by their radiance")
REGRESSION_ANNOTATORS = K("RELEASE_REGRESSION_ANNOTATORS", "rgb,distance_to_camera,normals,semantic_segmentation,instance_segmentation", note="GATE-10: the buffers of the regression capture, those the golden set carries")
GOLDEN_ANNOTATION = K("RELEASE_GOLDEN_ANNOTATION", "", note="GATE-10: the expected change this package carries against its golden set; empty means any detected change is a regression")
GOLDEN_ACCEPTED_LABELS = K("REGATE_GOLDEN_ACCEPTED_LABELS", "", note="GATE-10: a registered accepted label change file, relative to the package root; its classes leave only the label verdict of the golden run and presets it names, and empty registers none")
EXPOSURE_TONEMAP_OP = K("EXPOSURE_TONEMAP_OP", 1, int)
EXPOSURE_FILM_ISO = K("EXPOSURE_FILM_ISO", 100.0, float, units="ISO")
EXPOSURE_F_NUMBER = K("EXPOSURE_F_NUMBER", 5.0, float)
EXPOSURE_RESPONSIVITY = K("EXPOSURE_RESPONSIVITY", 1.0, float)
EXPOSURE_SRGB_TO_GAMMA = K("EXPOSURE_SRGB_TO_GAMMA", True, config.as_bool)
EXPOSURE_LADDER = K("EXPOSURE_LADDER", "2.0,2e-9,1", test=K("EXPOSURE_LADDER_TEST", "2.0,2e-9,4"))
EXPOSURE_LADDER_SPP = K("EXPOSURE_LADDER_SPP", 32, int, units="samples")
EXPOSURE_BAND_LOW = K("EXPOSURE_BAND_LOW", 0.05, float, units="fraction")
EXPOSURE_BAND_HIGH = K("EXPOSURE_BAND_HIGH", 0.90, float, units="fraction")
EXPOSURE_TARGET_MEDIAN = K("EXPOSURE_TARGET_MEDIAN", 0.2121, float, units="fraction")
EXPOSURE_CLIPPED_MAX = K("EXPOSURE_CLIPPED_MAX", 0.25, float, units="fraction")
EXPOSURE_SUBJECT_MIN_FRACTION = K("EXPOSURE_SUBJECT_MIN_FRACTION", 0.02, float, units="fraction")
EXPOSURE_DEPTH_BACKGROUND_FACTOR = K("EXPOSURE_DEPTH_BACKGROUND_FACTOR", 3.0, float)
EXPOSURE_PROBE_STOPS = K("EXPOSURE_PROBE_STOPS", 2.0, float, units="stops")
EXPOSURE_SETTLE_STEPS = K("EXPOSURE_SETTLE_STEPS", 1, int, units="steps")
RENDER_DENOISER = K("RENDER_DENOISER", True, config.as_bool)
KIT_EXPERIENCE = K("KIT_EXPERIENCE", "/isaac-sim/apps/isaacsim.exp.base.kit")
KIT_WARMUP_STEPS = K("KIT_WARMUP_STEPS", 2, int, units="steps")
CONTRACT_UP_AXIS = K("CONTRACT_UP_AXIS", "Z", valid="X|Y|Z")
CONTRACT_METERS_PER_UNIT = K("CONTRACT_METERS_PER_UNIT", 1.0, float, units="m/unit")
ECC_QUERY = K("REGATE_ECC_QUERY", "uuid,name,memory.total,ecc.mode.current,ecc.errors.corrected.volatile.total,ecc.errors.uncorrected.volatile.total,remapped_rows.pending,remapped_rows.failure", note="the device fields snapshotted at the start and the end of a rendering run")
if not PACKAGE.is_dir():
    raise FileNotFoundError(f"DT_REGATE_PACKAGE {PACKAGE} is not a package directory")
CONFIG_HASH = K.freeze()
RUN = run.Run.open(EXPERIMENT, WORKSPACE / "runs", CONFIG_HASH, run_mode=RUN_MODE, subdirs=("tables", "checks", "figures", "renders", "usd", "sample", "media", "interface", "golden"), resolved_config_yaml=K.to_yaml())
ACCEPT = acceptance.Sheet(EXPERIMENT)
TEL = telemetry.Sampler(interval_s=TELEMETRY_INTERVAL_S, device_uuid=GRANTED.device_uuids[0] if GRANTED.device_uuids else "").start()
CACHE = cache.Cache(CACHE_ROOT, enabled=CACHE_ENABLED, refresh=CACHE_REFRESH)
# under a lane run contract every finished renderer launch is a unit with its checkpoint row, and every gate posts its verdict as soon as it is known; outside one this writes nothing.
# The labelled sample and the assembly animation are the two launches known here; the glare arms and the golden-set presets add theirs once the package's records name them
LANE = lanerun.Run(units_total=2 if RENDER_GATES else 0).start()
LANE_DONE: dict[str, bool] = {}


def lane_unit(name: str, result: renderstage.CaptureResult) -> None:
    """One finished renderer launch as a lane unit: its checkpoint row and the verdict on launches that ended without a measured capture."""
    LANE_DONE[name] = bool(result.ok)
    failed = sum(not ok for ok in LANE_DONE.values())
    # a launch that ended without a measured capture is not a finished unit; the launch gate reports it
    LANE.unit(len(LANE_DONE) - failed, checkpoint=result.report_path if result.ok else None)
    LANE.gate("RG-LAUNCH", measured=failed, bar="== 0", passed=failed == 0, n=len(LANE_DONE), detail=f"renderer launches that ended without a measured capture: {sorted(key for key, ok in LANE_DONE.items() if not ok) or 'none'}")


def lane_gate(gate: str, passed: bool | None, detail: str) -> None:
    """One release gate's verdict as a lane gate row; a gate this run could not judge is deferred, never failed."""
    LANE.gate(gate, measured=None if passed is None else int(bool(passed)), bar="== 1", passed=bool(passed), deferred=passed is None, n=len(LANE_DONE), detail=detail[:400])


EXECUTED_BY = getpass.getuser()
display(pd.DataFrame(K.rows())[["knob", "value", "source", "units"]])
print(f"[PARAMS] mode={RUN_MODE} target={TARGET} package={PACKAGE} published_as={PUBLISHED_AS or 'the package path'} appearance_gate={APPEARANCE_GATE} render_gates={RENDER_GATES} workers={RELEASE_RENDER_WORKERS} exposure={RELEASE_EXPOSURE_MODE} glare_tol_stops={GLARE_RATIO_TOL_STOPS} glare_baseline={GLARE_BASELINE_PACKAGE or 'none'} expected_change={GLARE_EXPECTED_CHANGE.name if GLARE_EXPECTED_CHANGE else 'none'} golden_run={GOLDEN_RUN_TEXT or 'none'} lookdev={LOOKDEV_SUMMARY_TEXT or 'none'} cache={CACHE_ROOT} config_hash={CONFIG_HASH[:12]} run={RUN.run_id}")

# %% [markdown]
# ### 2.1 Device & ECC
#
# A rendering run needs the scheduled device: assert it, record its name and memory and snapshot its ECC counters, so a result is citable only from clean memory. A phase 1 run on the CPU partition records that it holds no device.

# %%
# assert the granted device and snapshot its ECC state


def ecc_snapshot() -> dict:
    """The granted card's identity and ECC counters, read inside the grant."""
    fields = [f.strip() for f in subprocess.run(["nvidia-smi", f"--query-gpu={ECC_QUERY}", "--format=csv,noheader"], capture_output=True, text=True, check=True).stdout.strip().splitlines()[0].split(",")]
    return dict(zip(ECC_QUERY.split(","), fields, strict=True))


stage = report.start("DEVICE", render_gates=RENDER_GATES, devices=len(GRANTED.device_uuids), budget_mib=GRANTED.budget_mib)
ECC_START: dict = {}
if RENDER_GATES:
    if not GRANTED.device_uuids:
        raise RuntimeError(f"REGATE_RENDER_GATES is on but this process holds no GPU (allocation source {GRANTED.source}); submit the rendering run inside a shard grant")
    ECC_START = ecc_snapshot()
    RUN.write_json(RUN.dir("reports") / "ecc_start.json", ECC_START, role="report")
    display(pd.DataFrame([ECC_START]).T.rename(columns={0: "value"}))
    if ECC_START.get("remapped_rows.pending", "No").strip().lower() == "yes":
        raise RuntimeError(f"the granted card {ECC_START['uuid']} has a pending row remap; resubmit after the system operator resets it")
stage.done("MEASURED" if RENDER_GATES else "SKIPPED", device=ECC_START.get("name", "none"), uuid=ECC_START.get("uuid", "none"), memory=ECC_START.get("memory.total", "none"), ecc_mode=ECC_START.get("ecc.mode.current", "none"), corrected=ECC_START.get("ecc.errors.corrected.volatile.total", "none"), uncorrected=ECC_START.get("ecc.errors.uncorrected.volatile.total", "none"), budget_mib=GRANTED.budget_mib)

# %% [markdown]
# ## 3. Package Identity
#
# The one root layer, its digest, and the derivation chain the package records, read before any gate.

# %%
# identify the package
TEL.set_phase("identity")
ROOTS = sorted(PACKAGE.glob("*.usda"))
if len(ROOTS) != 1:
    raise ValueError(f"{PACKAGE} holds {len(ROOTS)} root layers, a release holds one")
ROOT = ROOTS[0]
REPRODUCE = json.loads((PACKAGE / "REPRODUCE.json").read_text(encoding="utf-8")) if (PACKAGE / "REPRODUCE.json").is_file() else {}
CHAIN = list(provenance_check.derivation_chain(str(PACKAGE)))
IDENTITY = {"package": str(PACKAGE), "root": ROOT.name, "root_sha256": run.sha256_file(ROOT), "commit": REPRODUCE.get("commit", ""), "run_record": REPRODUCE.get("run_record", ""), "derivation": [(link["release"], link["derived_from"], link["attempt"]) for link in CHAIN]}
RUN.write_json(RUN.dir("reports") / "identity.json", IDENTITY, role="report")
display(pd.DataFrame(CHAIN) if CHAIN else pd.DataFrame([{"derivation": "none, a target-built release"}]))
print(f"[IDENTITY] root={ROOT.name} sha256={IDENTITY['root_sha256'][:16]} commit={IDENTITY['commit'][:12] or 'none'} run_record={Path(IDENTITY['run_record']).name or 'none'} chain={[link['release'] for link in CHAIN]}")

# %% [markdown]
# ## 4. Composition, Contract & Validator
#
# ### 4.1 Composition & Binding
#
# The root must compose with no error, stay inside the package and the published roots, and bind every mesh to a material, the release gate's composition bar.

# %%
# compose the root and measure its binding
TEL.set_phase("composition_contract_validator")
stage = report.start("COMPOSITION", root=ROOT.name, min_bound=COMPOSE_MIN_BOUND_FRACTION)
STAGE = Usd.Stage.Open(str(ROOT))
COMPOSITION_ERRORS = [str(e) for e in STAGE.GetCompositionErrors()]
MESHES = [p for p in STAGE.Traverse() if UsdGeom.Mesh(p)]
BOUND = sum(1 for p in MESHES if UsdShade.MaterialBindingAPI(p).ComputeBoundMaterial()[0])
BOUND_FRACTION = BOUND / len(MESHES) if MESHES else 0.0
PROVENANCE = provenance_check.check_package(PACKAGE, provenance=yaml.safe_load(RELEASE_PROVENANCE.read_text(encoding="utf-8")))
RUN.write_json(RUN.dir("reports") / "provenance.json", PROVENANCE, role="report")
PROVENANCE_ROWS = {line["check"].split(".", 1)[1]: line for line in PROVENANCE["rows"]}
SELF_CONTAINED = PROVENANCE_ROWS["composition_stays_inside"]["status"] == "PASS"
COMPOSE_AT_BAR = not COMPOSITION_ERRORS and BOUND_FRACTION >= COMPOSE_MIN_BOUND_FRACTION
display(pd.DataFrame([{"meshes": len(MESHES), "bound": BOUND, "bound_fraction": BOUND_FRACTION, "composition_errors": len(COMPOSITION_ERRORS), "self_contained": SELF_CONTAINED}]))
stage.done("MEASURED", meshes=len(MESHES), bound=BOUND, bound_fraction=round(BOUND_FRACTION, 4), composition_errors=len(COMPOSITION_ERRORS), self_contained=SELF_CONTAINED, at_bar=COMPOSE_AT_BAR)

# %% [markdown]
# ### 4.2 The Frozen Contract
#
# Score the root against the scene contract the package ships, and count the posable primary-mirror segments directly, as the release gate does.

# %%
# score the shipped contract and count posable segments
stage = report.start("CONTRACT", contract=SCENE_CONTRACT.name, segments=PRIMARY_MIRROR_SEGMENTS)
CONTRACT_REPORT = RUN.dir("reports") / "contract_verdict.json"
contract_code = contract_rules.main(["--stage", str(ROOT), "--contract", str(PACKAGE / SCENE_CONTRACT.name), "--out", str(CONTRACT_REPORT), "--allow-fail"])
VERDICT = json.loads(CONTRACT_REPORT.read_text(encoding="utf-8"))
RUN.register(CONTRACT_REPORT, role="report")
SEGMENT_PRIMS = [p for p in STAGE.Traverse() if "/PrimaryMirror/Segment_" in str(p.GetPath()) and UsdGeom.Xformable(p) and not UsdGeom.Mesh(p)]
SEGMENTS_POSABLE = len([p for p in SEGMENT_PRIMS if UsdGeom.Xformable(p).GetOrderedXformOps()])
HIERARCHY_AT_BAR = bool(VERDICT["green"]) and SEGMENTS_POSABLE == PRIMARY_MIRROR_SEGMENTS
display(pd.DataFrame(VERDICT["verdicts"])[["field", "check", "passed", "expected", "measured"]])
stage.done("MEASURED", checks=VERDICT["checks"], failures=VERDICT["failures"], segments_posable=f"{SEGMENTS_POSABLE}/{PRIMARY_MIRROR_SEGMENTS}", at_bar=HIERARCHY_AT_BAR, exit_code=contract_code)

# %% [markdown]
# ### 4.3 The Validator Against The Shipped Allowlist
#
# Run the asset validator on the root and score every finding against the target's curated allowlist, as the release gate does. The release gate scoped its mesh rules to the seam and manifold meshes its repair report named; a package carries no repair report, so the scopes are the meshes the shipped allowlist record measured at the gate, and a finding on any other mesh is unexplained. The repair overlay ships in the package, so a geometry defect the repair left would surface here as an unexplained finding.

# %%
# validate the root and score the findings
stage = report.start("VALIDATOR", root=ROOT.name, max_errors=VALIDATOR_MAX_ERRORS, allowlist=VALIDATOR_ALLOWLIST.name, mesh_sets_from="validator_allowlist_v1.json")
VALIDATOR = asset_validate.run(ROOT, sample=VALIDATOR_ISSUE_SAMPLE)
RUN.write_json(RUN.dir("reports") / "asset_validator.json", VALIDATOR, role="report")
SHIPPED_ALLOWLIST = json.loads((PACKAGE / "validator_allowlist_v1.json").read_text(encoding="utf-8"))
CURATED = yaml.safe_load(VALIDATOR_ALLOWLIST.read_text(encoding="utf-8"))
MESH_SETS = {entry["mesh_set"]: set(SHIPPED_ALLOWLIST.get("affected_meshes", {}).get(rule, [])) for rule, entry in CURATED["rules"].items() if entry.get("mesh_set")}
SCORE = asset_validate.score_allowlist(VALIDATOR["records"], CURATED, MESH_SETS)
VALIDATOR_AT_BAR = SCORE["unexplained"] == 0 and SCORE["unexplained_errors"] <= VALIDATOR_MAX_ERRORS
RULES = pd.DataFrame([{"rule": rule, "issues": int(count), "allowed": int(SCORE["allowed_by_rule"].get(rule, 0)), "at_gate": int(SHIPPED_ALLOWLIST.get("measured_counts", {}).get(rule, 0))} for rule, count in VALIDATOR["by_rule"].items()])
display(RULES)
display(pd.DataFrame(SCORE["unexplained_records"][:VALIDATOR_ISSUE_SAMPLE], columns=["rule", "severity", "path", "message"]))
stage.done("MEASURED", issues=VALIDATOR["total"], errors=VALIDATOR["errors"], allowed=SCORE["allowed"], unexplained=SCORE["unexplained"], unexplained_errors=SCORE["unexplained_errors"], at_bar=VALIDATOR_AT_BAR)

# %% [markdown]
# ## 5. Scale & Frames
#
# Measure every reference dimension of the target on the root with the release gate's own measurement, and confirm the frames document ships.

# %%
# measure the references
TEL.set_phase("scale_and_frames")
stage = report.start("SCALE", references=REFERENCE_DIMENSIONS.name, tolerance=SCALE_TOLERANCE_FRACTION)
REFERENCE_CONFIG = yaml.safe_load(REFERENCE_DIMENSIONS.read_text(encoding="utf-8"))
if int(REFERENCE_CONFIG.get("schema", 0)) != 2:
    raise ValueError(f"{REFERENCE_DIMENSIONS.name} declares schema {REFERENCE_CONFIG.get('schema')}, this notebook reads schema 2")
SPEC = yaml.safe_load(SUBTREE_SPEC.read_text(encoding="utf-8"))["components"]
COMPONENT_ROOTS = {"observatory": "/World", "whole_observatory": "/World", "primary_mirror_segments": "/World/PrimaryMirror", **{name: rule["prim"] for name, rule in SPEC.items()}}
SCALE_ROWS, _ = dimensions.measure_all(STAGE, REFERENCE_CONFIG["references"], roots=COMPONENT_ROOTS, tolerance=SCALE_TOLERANCE_FRACTION, exclude_names=scene.NON_GEOMETRY_SCOPES)
SCALE = pd.DataFrame(SCALE_ROWS)
RUN.write_text(RUN.dir("reports") / "scale_validation.csv", SCALE.to_csv(index=False), role="table")
FRAMES_DOC = PACKAGE / "coordinate_frames.md"
SCALE_AT_BAR = len(SCALE) > 0 and bool(SCALE["within_tolerance"].all())
display(SCALE[["reference", "measure", "published_m", "expected_m", "measured_m", "within_tolerance", "deviation_explained"]])
stage.done("MEASURED", references=len(SCALE), within=int(SCALE["within_tolerance"].sum()) if len(SCALE) else 0, best_fit_scale=dimensions.best_fit_scale(SCALE_ROWS), frames_doc=FRAMES_DOC.is_file(), at_bar=SCALE_AT_BAR)

# %% [markdown]
# ## 6. Acceptance Report
#
# The ratified eight-dimension report, with the appearance dimension where the target's layer turns it on, pointed at the package as it ships. Nothing is relaxed and nothing in the package is rewritten.

# %%
# run the acceptance report on the package
TEL.set_phase("acceptance_report")
stage = report.start("ACCEPTANCE REPORT", renders=str(PACKAGE / "validation_renders"), min_renders=ACCEPTANCE_MIN_RENDERS, min_bound=ACCEPTANCE_MIN_BOUND_FRACTION, appearance=APPEARANCE_GATE)
APPEARANCE_ARGS: list[str] = []
if APPEARANCE_GATE:
    APPEARANCE_CONFIG = appearance_audit.write_gate_config(
        RUN.dir("reports") / "appearance_gate.json", spec=APPEARANCE_SPEC, thresholds=APPEARANCE_THRESHOLDS,
        optical_classes=APPEARANCE_OPTICAL_CLASSES, faceting_classes=APPEARANCE_FACETING_CLASSES, coated_families=APPEARANCE_COATED_FAMILIES,
        shading_network=SHADING_NETWORK_JSON if SHADING_NETWORK_JSON and SHADING_NETWORK_JSON.is_file() else None,
        label_attribute=CONTRACT_LABEL_ATTRIBUTE, measured_root=MEASURED_ROOT, library_root=LIBRARY_ROOT,
    )
    APPEARANCE_ARGS = ["--appearance-config", str(APPEARANCE_CONFIG)]
GATE_REPORT = RUN.dir("reports") / "acceptance_report.json"
gate_code = acceptance_report.main([
    "--stage", str(ROOT), "--contract", str(PACKAGE / SCENE_CONTRACT.name), "--renders", str(PACKAGE / "validation_renders"),
    "--manifest", str(PACKAGE / "asset_manifest.csv"), "--package-root", str(PACKAGE), "--frames-doc", str(FRAMES_DOC),
    "--min-renders", str(ACCEPTANCE_MIN_RENDERS), "--min-bound-fraction", str(ACCEPTANCE_MIN_BOUND_FRACTION),
    "--custody-files", CUSTODY_FILES, "--out", str(GATE_REPORT), "--allow-fail", *APPEARANCE_ARGS,
])
GATE = json.loads(GATE_REPORT.read_text(encoding="utf-8"))
RUN.register(GATE_REPORT, role="report")
DIMENSIONS = pd.DataFrame(GATE["dimensions"])
display(DIMENSIONS[["dimension", "passed", "measured"]])
stage.done("MEASURED", dimensions=GATE["dimensions_total"], passing=GATE["dimensions_passing"], green=GATE["green"], exit_code=gate_code)

# %% [markdown]
# ## 7. Custody & Records
#
# The package must sit in the custody layout, every shipped file must match the manifests it ships with, its reproduction record must name a full commit and a sealed run record, and it must carry at least the render floor of sidecars.

# %%
# verify custody, manifests and records
TEL.set_phase("custody")
stage = report.start("CUSTODY", package=PACKAGE, published_as=PUBLISHED_AS or "the package path")
LANDED = Path(PUBLISHED_AS) if PUBLISHED_AS else PACKAGE
LAYOUT = LANDED.parent.name == "versions" and LANDED.parent.parent.name == ROOT.stem.rsplit("_v", 1)[0]
PUBLISHER = PACKAGE / "PUBLICATION_MANIFEST.csv"
PUBLISHER_ROWS = pd.read_csv(PUBLISHER) if PUBLISHER.is_file() else pd.DataFrame(columns=["path", "bytes", "sha256"])
PUBLISHER_MISMATCHED = [row.path for row in PUBLISHER_ROWS.itertuples() if not (PACKAGE / row.path).is_file() or run.sha256_file(PACKAGE / row.path) != row.sha256]
MANIFEST_ROWS_PASS = all(PROVENANCE_ROWS[name]["status"] == "PASS" for name in ("manifest_states_provenance", "sources_resolve", "manifest_lists_each_file_once", "manifest_digests_match", "paths_are_declared"))
COMMIT_OK = bool(re.fullmatch(r"[0-9a-f]{40}", REPRODUCE.get("commit", "")))
RECORD_OK = str(REPRODUCE.get("run_record", "")).startswith(str(RECORDS))
SIDECARS_SHIPPED = len(list((PACKAGE / "validation_renders").rglob("*.sidecar.json")))
CUSTODY = {"landed_at": str(LANDED), "layout": LAYOUT, "publisher_manifest": PUBLISHER.is_file(), "publisher_rows": len(PUBLISHER_ROWS), "publisher_mismatched": PUBLISHER_MISMATCHED, "manifest_rows_pass": MANIFEST_ROWS_PASS,
           "provenance_rows": {name: line["status"] for name, line in PROVENANCE_ROWS.items()}, "commit": REPRODUCE.get("commit", ""), "commit_full": COMMIT_OK, "run_record": REPRODUCE.get("run_record", ""), "run_record_sealed_root": RECORD_OK, "sidecars": SIDECARS_SHIPPED}
RUN.write_json(RUN.dir("reports") / "custody.json", CUSTODY, role="report")
# a landed version carries the publisher's manifest; a staged package gains it only when the system operator lands it
PUBLISHER_OK = (PUBLISHER.is_file() or bool(PUBLISHED_AS)) and not PUBLISHER_MISMATCHED
CUSTODY["publisher_ok"] = PUBLISHER_OK
CUSTODY_AT_BAR = LAYOUT and PUBLISHER_OK and MANIFEST_ROWS_PASS and COMMIT_OK and RECORD_OK and SIDECARS_SHIPPED >= ACCEPTANCE_MIN_RENDERS
display(pd.DataFrame([{"check": k, "value": v} for k, v in CUSTODY.items() if k != "provenance_rows"]))
display(pd.DataFrame([{"provenance_row": k, "status": v} for k, v in CUSTODY["provenance_rows"].items()]))
stage.done("MEASURED", layout=LAYOUT, publisher_rows=len(PUBLISHER_ROWS), publisher_mismatched=len(PUBLISHER_MISMATCHED), manifest_rows_pass=MANIFEST_ROWS_PASS, commit_full=COMMIT_OK, run_record_sealed_root=RECORD_OK, sidecars=f"{SIDECARS_SHIPPED}/{ACCEPTANCE_MIN_RENDERS}", at_bar=CUSTODY_AT_BAR)

# %% [markdown]
# ## 8. Named Checks
#
# plan-item's named checks on the package, with their own green rule, as GATE-09 calls them.

# %%
# run the named checks
TEL.set_phase("named_checks")
stage = report.start("NAMED CHECKS", target=TARGET, anomaly_scenes=ANOMALY_SCENES or "none", frame_graph=FRAME_GRAPH, calibration=FRAME_CALIBRATION.relative_to(TEAM_ROOT) if FRAME_CALIBRATION else "none in the frame graph")
NAMED_REPORT = RUN.dir("checks") / "named_checks.json"
named_code = named_checks.main(["--target", TARGET, "--package", str(PACKAGE), "--root", str(TEAM_ROOT), "--frame-graph", str(FRAME_GRAPH), *(["--calibration", str(FRAME_CALIBRATION)] if FRAME_CALIBRATION else []), *(["--anomaly-scenes", ANOMALY_SCENES] if ANOMALY_SCENES else []), *(["--published-as", PUBLISHED_AS] if PUBLISHED_AS else []), "--out", str(NAMED_REPORT), "--allow-fail"])
NAMED = json.loads(NAMED_REPORT.read_text(encoding="utf-8"))
RUN.register(NAMED_REPORT, role="report")
display(pd.DataFrame([{"check": c["check"], "status": c["status"], "rows": c.get("rows_total"), "failing": c.get("rows_failing")} for c in NAMED["checks"]]))
stage.done("MEASURED", green=NAMED["green"], passing=f"{NAMED['checks_passing']}/{NAMED['checks_total']}", not_judged=NAMED["checks_not_judged"], exit_code=named_code)
# the gates that need no render are known here, minutes into the job: under a lane run contract they are its first gate table
LANE.phase("package_gates")
lane_gate("GATE-01", COMPOSE_AT_BAR and SELF_CONTAINED and HIERARCHY_AT_BAR and VALIDATOR_AT_BAR, f"composition_errors={len(COMPOSITION_ERRORS)} bound={BOUND}/{len(MESHES)} self_contained={SELF_CONTAINED} validator_unexplained={SCORE['unexplained']}")
lane_gate("GATE-02", SCALE_AT_BAR and FRAMES_DOC.is_file(), f"within_tolerance={int(SCALE['within_tolerance'].sum()) if len(SCALE) else 0}/{len(SCALE)} frames_doc={FRAMES_DOC.is_file()}")
lane_gate("GATE-03", bool(GATE["green"]), f"green={GATE['green']} dimensions={GATE['dimensions_passing']}/{GATE['dimensions_total']}")
lane_gate("GATE-04", CUSTODY_AT_BAR, f"layout={LAYOUT} publisher_mismatched={len(PUBLISHER_MISMATCHED)}/{len(PUBLISHER_ROWS)} manifest_rows_pass={MANIFEST_ROWS_PASS}")
lane_gate("GATE-09", bool(NAMED["green"]), f"green={NAMED['green']} passing={NAMED['checks_passing']}/{NAMED['checks_total']} not_judged={','.join(NAMED['checks_not_judged']) or 'none'} skipped={','.join(NAMED.get('checks_skipped') or []) or 'none'}")

# %% [markdown]
# ## 9. Render Inputs
#
# Phase 2 reads every input the release gate's rendering gates take from its chain off the package instead: the exposure each preset was calibrated at, the views and frame size of every preset's shipped capture report, the material library, the labels and the environment layer. A package that lacks one of them blocks the gates that need it, named here, rather than borrowing a chain artifact.

# %% [markdown]
# ### 9.1 The Package's Own Records

# %%
# read the package's exposure calibration, library, labels, environment, presets and the Benchmark schema
TEL.set_phase("render_inputs")
stage = report.start("RENDER INPUTS", package=PACKAGE.name, render_gates=RENDER_GATES)
EXPOSURE_V1 = PACKAGE / "lighting_exposure_v1.json"
LIBRARY_RECORD = PACKAGE / "material_library_v1.json"
LABELS_V1 = PACKAGE / "semantic_labels_v1.json"
ENVIRONMENT_LAYER = PACKAGE / "layers" / "environment_epoch.usda"
RENDER_INPUT_FILES = {"exposure": EXPOSURE_V1, "library": LIBRARY_RECORD, "labels": LABELS_V1, "environment": ENVIRONMENT_LAYER, "lighting_presets": LIGHTING_PRESETS, "benchmark_schema": BENCHMARK_SCHEMA}
MISSING_INPUTS = [name for name, path in RENDER_INPUT_FILES.items() if not path.is_file()]
RENDER_BLOCKER = "" if RENDER_GATES else "phase 2 not run in this allocation (REGATE_RENDER_GATES=false)"
if RENDER_GATES and MISSING_INPUTS:
    RENDER_BLOCKER = f"the package lacks the render inputs {MISSING_INPUTS}"
EXPOSURE_CAL = json.loads(EXPOSURE_V1.read_text(encoding="utf-8")) if EXPOSURE_V1.is_file() else {"presets": {}}
LABELS = json.loads(LABELS_V1.read_text(encoding="utf-8")) if LABELS_V1.is_file() else {"classes": {}}
LIBRARY = pd.DataFrame(json.loads(LIBRARY_RECORD.read_text(encoding="utf-8"))["materials"]) if LIBRARY_RECORD.is_file() else pd.DataFrame(columns=["material", "table", "reflectance", "roughness", "applies_to_class"])
# a schema-2 family names every class it binds, comma-separated, so class lookups test membership
LIBRARY["classes"] = LIBRARY["applies_to_class"].fillna("").map(lambda value: {name for name in str(value).split(",") if name})
LIGHTING_PRESET_SPECS = yaml.safe_load(LIGHTING_PRESETS.read_text(encoding="utf-8"))


def library_rows(classes: list[str] | str) -> pd.DataFrame:
    """Library families that bind any of the named classes."""
    wanted = {classes} if isinstance(classes, str) else set(classes)
    return LIBRARY[LIBRARY["classes"].map(lambda bound: bool(bound & wanted))]


display(pd.DataFrame([{"input": name, "path": str(path), "present": path.is_file(), "sha256": run.sha256_file(path)[:16] if path.is_file() else None} for name, path in RENDER_INPUT_FILES.items()]))
stage.done("MEASURED" if not RENDER_BLOCKER else "BLOCKED", calibrated_presets=len(EXPOSURE_CAL["presets"]), library_materials=len(LIBRARY), label_classes=len(LABELS["classes"]), missing=",".join(MISSING_INPUTS) or "none", blocker=RENDER_BLOCKER or "none")

# %% [markdown]
# ### 9.2 The Shipped View Sets
#
# Every preset's shipped capture report gives the views, frame size and sample count the package's validation renders were taken at, and the exposure record gives the calibration each preset metered; the views select the preset through the lighting variant on the packaged root, as the release gate's do.

# %%
# read every preset's views and capture parameters from the package's shipped capture reports
stage = report.start("VIEW SETS", renders=str(PACKAGE / "validation_renders"), blocked=bool(RENDER_BLOCKER))
RELEASE_VIEW_SETS: dict[str, list[dict]] = {}
SHIPPED_VIEW_SETS: dict[str, list[dict]] = {}
RELEASE_RENDER_META: dict[str, dict] = {}


def view_subset(views: list[dict], calibration_view: str | None) -> list[dict]:
    """The views an arm renders: every view, or the configured count with the calibration view first."""
    if VIEWS_PER_PRESET <= 0:
        return views
    ordered = sorted(views, key=lambda view: view["name"] != calibration_view)
    return ordered[:VIEWS_PER_PRESET]


if not RENDER_BLOCKER:
    for report_path in sorted((PACKAGE / "validation_renders").glob("*/capture_report.json")):
        preset = report_path.parent.name
        payload = renders.read_capture_report(report_path)
        calibration = EXPOSURE_CAL["presets"].get(preset)
        if not calibration:
            raise RuntimeError(f"preset {preset!r} ships renders but carries no calibration in {EXPOSURE_V1.name}; calibrated presets are {sorted(EXPOSURE_CAL['presets'])}")
        if calibration.get("calibration_view") not in {capture["view"] for capture in payload["captures"]}:
            raise RuntimeError(f"preset {preset!r} was calibrated on view {calibration.get('calibration_view')!r}, which its shipped capture report does not carry")
        # a view the exposure file caps under its clip ceiling is rendered at its own time, the shift from the preset's time kept in ladder mode; its shipped render must carry that time
        view_overrides = regate.capped_view_exposures(preset, calibration, payload["captures"], RELEASE_EXPOSURE_MODE)
        views = []
        for capture in payload["captures"]:
            view = {"name": capture["view"], "position": capture["position"], "look_at": capture["look_at"], "focal_length_mm": float(capture["focal_length_mm"]), "horizontal_aperture_mm": float(capture["horizontal_aperture_mm"]), "tag": preset, "variant": {"set": LIGHTING_VARIANT_SET, "selection": preset}}
            if capture.get("up"):
                view["up"] = capture["up"]
            view.update(view_overrides.get(capture["view"], {}))
            views.append(view)
        SHIPPED_VIEW_SETS[preset] = views
        RELEASE_VIEW_SETS[preset] = view_subset(views, calibration["calibration_view"])
        RELEASE_RENDER_META[preset] = {"width": int(payload["width"]), "height": int(payload["height"]), "total_spp": int(payload["total_spp"]), "calibration": calibration}
        stage.step(preset=preset, shipped=len(views), rendered=len(RELEASE_VIEW_SETS[preset]), px=f"{payload['width']}x{payload['height']}", spp=payload["total_spp"], exposure_time_s=calibration["exposure_time_s"], capped_views=",".join(sorted(view_overrides)) or "none")
    if not RELEASE_VIEW_SETS:
        RENDER_BLOCKER = f"the package ships no capture_report.json under {PACKAGE / 'validation_renders'}"
    display(pd.DataFrame([{"preset": p, "shipped": len(SHIPPED_VIEW_SETS[p]), "rendered": len(v), **{k: RELEASE_RENDER_META[p][k] for k in ("width", "height", "total_spp")}, "exposure_time_s": RELEASE_RENDER_META[p]["calibration"]["exposure_time_s"], "calibration_view": RELEASE_RENDER_META[p]["calibration"]["calibration_view"]} for p, v in RELEASE_VIEW_SETS.items()]))
stage.done("MEASURED" if not RENDER_BLOCKER else "BLOCKED", presets=len(RELEASE_VIEW_SETS), shipped=sum(len(v) for v in SHIPPED_VIEW_SETS.values()), rendered=sum(len(v) for v in RELEASE_VIEW_SETS.values()), views_per_preset=VIEWS_PER_PRESET or "all", blocker=RENDER_BLOCKER or "none")


def capture_knobs(calibration: dict) -> dict:
    """The capture knobs with one preset's calibrated exposure contract."""
    return {**K.values(), "EXPOSURE_TONEMAP_OP": calibration["tonemap_op"], "EXPOSURE_FILM_ISO": calibration["film_iso"], "EXPOSURE_F_NUMBER": calibration["f_number"], "EXPOSURE_RESPONSIVITY": calibration["responsivity"], "EXPOSURE_SRGB_TO_GAMMA": calibration["srgb_to_gamma"]}


# %% [markdown]
# ## 10. Downstream Consumability
#
# ### 10.1 Opening The Package As A Consumer
#
# Open the package from its own root layer with no knowledge of this run, and confirm it composes, that every active mesh carries the label a sampling script reads, and that the zones the episode needs are present in the right order.

# %%
# open the package as a consumer would and measure what a downstream smoke needs from it
TEL.set_phase("downstream_consumability")
stage = report.start("CONSUMABILITY", frames=CONSUMABILITY_SAMPLE_FRAMES, source=str(ROOT), blocked=bool(RENDER_BLOCKER))
CONSUMER_SCENE = ROOT
CONSUMABLE = False
ZONES: dict = {}
if RENDER_BLOCKER:
    report.blocked("CONSUMABILITY", "phase_two_not_run", detail=RENDER_BLOCKER)
    stage.done("BLOCKED", blocker=RENDER_BLOCKER)
else:
    labelled = [p for p in MESHES if p.GetAttribute(CONTRACT_LABEL_ATTRIBUTE) and p.GetAttribute(CONTRACT_LABEL_ATTRIBUTE).Get()]
    CONSUMER_CLASSES = sorted({str(p.GetAttribute(CONTRACT_LABEL_ATTRIBUTE).Get()) for p in labelled})
    ZONES = scripted_episode.read_zones(CONSUMER_SCENE, zones_scope="/World/Zones", keepout_prim="KeepOutShell", standoff_prim="StandoffShell", corridor_prim="ApproachCorridor", world_prim="/World", centre_exclude=("Zones", "Environment", "Looks"), relative_tolerance=1e-3)
    CONSUMABLE = bool(labelled) and len(labelled) == len(MESHES) and ZONES["keepout_m"] < ZONES["standoff_m"] < ZONES["corridor_m"]
    display(pd.DataFrame([{"meshes": len(MESHES), "labelled_meshes": len(labelled), "classes": len(CONSUMER_CLASSES), "keepout_m": ZONES["keepout_m"], "standoff_m": ZONES["standoff_m"], "corridor_m": ZONES["corridor_m"], "target_centre": ", ".join(f"{c:.3f}" for c in ZONES["target_centre"]), "consumable": CONSUMABLE}]).T.rename(columns={0: "value"}))
    stage.done("VALIDATED" if CONSUMABLE else "FAILED", meshes=len(MESHES), labelled=len(labelled), classes=len(CONSUMER_CLASSES), consumable=CONSUMABLE)

# %% [markdown]
# ### 10.2 The Labelled Sample
#
# Render the frames a Benchmark smoke asks for along a scripted approach from the corridor to the standoff shell and an orbit at standoff, under the sample preset's calibrated exposure, with RGB, depth, semantic and instance masks and tight boxes. The mission-render guard must refuse gallery fill, Sun variants, per-view exposure and a non-mission preset before any frame is accepted.

# %%
# check the mission-render guard on broken fixtures, then render the labelled sample on the package root
stage = report.start("SAMPLE RENDER", frames=CONSUMABILITY_SAMPLE_FRAMES, preset=SAMPLE_PRESET, px=f"{SAMPLE_WIDTH}x{SAMPLE_HEIGHT}", total_spp=SAMPLE_TOTAL_SPP, required_mib=SAMPLE_REQUIRED_MIB, blocked=bool(RENDER_BLOCKER))
PRESET_CAL = EXPOSURE_CAL["presets"].get(SAMPLE_PRESET) or {}
SAMPLE_BLOCKER = RENDER_BLOCKER or ("" if "GATE-05" in RENDER_SET else f"GATE-05 is outside this run's render set {RENDER_SET}") or ("" if PRESET_CAL else f"preset {SAMPLE_PRESET!r} carries no calibration in {EXPOSURE_V1.name}")
SAMPLE_RENDER_DIR = RUN.dir("renders") / "sample"
SAMPLE_CAPTURE = None
SAMPLE_VIEWS: list[dict] = []
SAMPLE_EXPOSURE_S = float("nan")
SAMPLE_PRESET_SPEC = LIGHTING_PRESET_SPECS["presets"][SAMPLE_PRESET]
SAMPLE_PRESET_CATEGORY = render_category.validate_render_category(SAMPLE_PRESET_SPEC["category"])
if SAMPLE_PRESET_CATEGORY != SAMPLE_RENDER_CATEGORY:
    raise ValueError(f"sample preset {SAMPLE_PRESET!r} is {SAMPLE_PRESET_CATEGORY!r}, but SAMPLE_RENDER_CATEGORY is {SAMPLE_RENDER_CATEGORY!r}")
MISSION_POLICY_BASE = {"render_category": "mission_physics", "gallery_fill_intensity": 0.0, "variant": None, "view_exposure_override": None, "exposure": {"scope": "set"}}
MISSION_POLICY_FIXTURES = {
    "gallery_fill": {**MISSION_POLICY_BASE, "gallery_fill_intensity": 0.1},
    "sun_variant": {**MISSION_POLICY_BASE, "variant": {"set": "validationSun", "selection": "view_1"}},
    "per_view_exposure": {**MISSION_POLICY_BASE, "view_exposure_override": "ev"},
    "non_mission_preset": {**MISSION_POLICY_BASE, "variant": {"set": "lighting", "selection": "grazing_relief"}},
}
MISSION_POLICY_FIXTURE_RESULTS = {}
for fixture_name, fixture in MISSION_POLICY_FIXTURES.items():
    try:
        render_category.validate_mission_physics_sidecar(fixture, LIGHTING_PRESET_SPECS)
    except ValueError as exc:
        MISSION_POLICY_FIXTURE_RESULTS[fixture_name] = True
        stage.step(fixture=fixture_name, rejected=True, reason=str(exc))
    else:
        MISSION_POLICY_FIXTURE_RESULTS[fixture_name] = False
        stage.step(fixture=fixture_name, rejected=False)
SAMPLE_POLICY_FIXTURES_PASS = all(MISSION_POLICY_FIXTURE_RESULTS.values())
if not SAMPLE_POLICY_FIXTURES_PASS:
    raise AssertionError(f"mission render gate accepted broken fixtures: {MISSION_POLICY_FIXTURE_RESULTS}")
if not SAMPLE_BLOCKER:
    SAMPLE_SCENE = RUN.dir("usd") / f"scene_sample_{SAMPLE_PRESET}.usda"
    sample_stage = Usd.Stage.CreateNew(str(SAMPLE_SCENE))
    UsdGeom.SetStageUpAxis(sample_stage, CONTRACT_UP_AXIS)
    UsdGeom.SetStageMetersPerUnit(sample_stage, CONTRACT_METERS_PER_UNIT)
    sample_stage.GetRootLayer().subLayerPaths = [str(CONSUMER_SCENE)]
    sample_stage.OverridePrim(LIGHTING_VARIANT_PRIM).GetVariantSet(LIGHTING_VARIANT_SET).SetVariantSelection(SAMPLE_PRESET)
    sample_stage.SetDefaultPrim(sample_stage.GetPrimAtPath("/World"))
    sample_stage.GetRootLayer().Save()
    SAMPLE_VIEWS = benchmark_sample.trajectory_views(
        CONSUMABILITY_SAMPLE_FRAMES, standoff_m=ZONES["standoff_m"], keepout_m=ZONES["keepout_m"], corridor_m=ZONES["corridor_m"], target_centre=ZONES["target_centre"],
        start_radius_m=SAMPLE_START_RADIUS_FRACTION * ZONES["corridor_m"], elevation_deg=SAMPLE_ELEVATION_DEG, azimuth_start_deg=SAMPLE_AZIMUTH_START_DEG, azimuth_sweep_deg=SAMPLE_AZIMUTH_SWEEP_DEG, frame_dt_s=SAMPLE_FRAME_DT_S,
    )
    display(pd.DataFrame(SAMPLE_VIEWS))
    SAMPLE_PROBE_VIEW, SAMPLE_PROBE_ANGLE = preset_metering.probe_view(SAMPLE_VIEWS, SAMPLE_SCENE, LIGHTING_VARIANT_PRIM, LIGHTING_VARIANT_SET, SAMPLE_PRESET) if SAMPLE_PROBE_VIEW_RULE == "nearest_sun" else (SAMPLE_VIEWS[0]["name"], float("nan"))
    print(f"[SAMPLE probe] rule={SAMPLE_PROBE_VIEW_RULE} view={SAMPLE_PROBE_VIEW} camera_sun_angle_deg={SAMPLE_PROBE_ANGLE:.1f} first={SAMPLE_VIEWS[0]['name']} frames={len(SAMPLE_VIEWS)}", flush=True)
    try:
        allocation.require(GRANTED, SAMPLE_REQUIRED_MIB, what=f"the {CONSUMABILITY_SAMPLE_FRAMES}-frame labelled sample at {SAMPLE_WIDTH}x{SAMPLE_HEIGHT}")
    except allocation.AllocationError as exc:
        SAMPLE_BLOCKER = str(exc)
if SAMPLE_BLOCKER:
    report.blocked("SAMPLE RENDER", "input_or_allocation_missing", required_mib=SAMPLE_REQUIRED_MIB, granted_mib=GRANTED.budget_mib, detail=SAMPLE_BLOCKER)
else:
    # a release metered on its own scene renders the sample at the exposure its shipped release set chose for this preset, as the release gate does
    SAMPLE_EXPOSURE_FROM = EXPOSURE_V1.name
    SAMPLE_EXPOSURE_S = float(PRESET_CAL["exposure_time_s"])
    if RELEASE_EXPOSURE_MODE == "ladder":
        released = sorted((PACKAGE / "validation_renders" / SAMPLE_PRESET).glob("*.sidecar.json"))
        if not released:
            raise RuntimeError(f"RELEASE_EXPOSURE_MODE is ladder but the package ships no {SAMPLE_PRESET} sidecar to take the sample exposure from")
        SAMPLE_EXPOSURE_S = float(json.loads(released[0].read_text(encoding="utf-8"))["exposure"]["exposure_time_s"])
        SAMPLE_EXPOSURE_FROM = f"validation_renders/{SAMPLE_PRESET}/{released[0].name}"
    print(f"[SAMPLE exposure] preset={SAMPLE_PRESET} mode={RELEASE_EXPOSURE_MODE} exposure_time_s={SAMPLE_EXPOSURE_S:.4g} from={SAMPLE_EXPOSURE_FROM} calibration_s={float(PRESET_CAL['exposure_time_s']):.4g}", flush=True)
    if SAMPLE_EXPOSURE_RULE in ("inspector", "bracket"):
        # a recorded decision: the inspector's camera law with its floodlights held on, metered on the sample's own frames; the package's exposure is only the components' reference
        LANE.extend(len(sample_lamps.BRACKET_COMPONENTS if SAMPLE_EXPOSURE_RULE == "bracket" else sample_lamps.COMPONENTS) - 1)
        SAMPLE_LAMP_INPUTS = sample_lamps.load_inputs(SAMPLE_INSPECTOR, SAMPLE_INSPECTOR_ENGINEERING, SAMPLE_VEHICLE_MANIFEST, SAMPLE_RANGE_SPEC, SAMPLE_RANGE_SPEC_SHA256, SAMPLE_ENCOUNTER)
        print(f"[SAMPLE lamps inputs] inspector={SAMPLE_INSPECTOR} engineering={SAMPLE_INSPECTOR_ENGINEERING} adapter_sha256={SAMPLE_LAMP_INPUTS['vehicle_manifest_sha256'][:16]} adapter_files={SAMPLE_LAMP_INPUTS['adapter_files']} camera={SAMPLE_NAVIGATION_CAMERA} range_spec={SAMPLE_RANGE_SPEC.name} encounter={SAMPLE_ENCOUNTER.name} settle_frames={SAMPLE_SETTLE_FRAMES} flood_spp={SAMPLE_FLOOD_SPP}", flush=True)
        SAMPLE_LAMPS = sample_lamps.lamp_lit_sample(
            views=[{**v, "tag": SAMPLE_PRESET} for v in SAMPLE_VIEWS], sample_scene=SAMPLE_SCENE, preset=SAMPLE_PRESET, work_dir=RUN.dir("renders") / "sample_lamps", out_dir=SAMPLE_RENDER_DIR, log_dir=RUN.dir("logs"),
            width=SAMPLE_WIDTH, height=SAMPLE_HEIGHT, sun_spp=SAMPLE_TOTAL_SPP, flood_spp=SAMPLE_FLOOD_SPP, spp_per_iteration=SAMPLE_SPP_PER_ITERATION, knobs=capture_knobs(PRESET_CAL), reference_s=SAMPLE_EXPOSURE_S, inputs=SAMPLE_LAMP_INPUTS,
            camera=SAMPLE_NAVIGATION_CAMERA, settle_frames=SAMPLE_SETTLE_FRAMES, seed=run.PROJECT_SEED, key=f"{ROOT.stem}__{SAMPLE_PRESET}__sample", render_category=SAMPLE_RENDER_CATEGORY,
            exposure_law=SAMPLE_EXPOSURE_RULE, strobe_spp=SAMPLE_STROBE_SPP, require_semantic_classes=SAMPLE_REQUIRE_SEMANTIC_CLASSES, max_unlabelled_fraction=MAX_UNLABELLED_FRACTION, timeout_s=SAMPLE_TIMEOUT_S, cache=CACHE,
            launch_settings=LAUNCH_SETTINGS or None, on_result=lambda key, result: lane_unit(f"sample/{key}", result)
        )
        if SAMPLE_LAMPS["ok"]:
            SAMPLE_CAPTURE = SAMPLE_LAMPS
            SAMPLE_EXPOSURE_S = float(SAMPLE_LAMPS["lock"]["exposure_s"])
        else:
            report.blocked("SAMPLE RENDER", "container_step_failed", detail=SAMPLE_LAMPS["reason"], log=json.dumps(SAMPLE_LAMPS["logs"]))
            SAMPLE_BLOCKER = f"the sample capture failed: {SAMPLE_LAMPS['reason']}"
    else:
        result = renderstage.capture(
            name="benchmark_sample", stage_path=SAMPLE_SCENE, views=[{**v, "tag": SAMPLE_PRESET} for v in SAMPLE_VIEWS], out_dir=SAMPLE_RENDER_DIR, log_path=RUN.dir("logs") / "capture_sample.log", calibration_view=SAMPLE_PROBE_VIEW,
            width=SAMPLE_WIDTH, height=SAMPLE_HEIGHT, total_spp=SAMPLE_TOTAL_SPP, knobs=capture_knobs(PRESET_CAL), exposure_mode="fixed", exposure_time_s=SAMPLE_EXPOSURE_S, render_category=SAMPLE_RENDER_CATEGORY,
            annotators="rgb,distance_to_camera,semantic_segmentation,instance_segmentation,bounding_box_2d_tight", require_semantic_classes=SAMPLE_REQUIRE_SEMANTIC_CLASSES, max_unlabelled_fraction=MAX_UNLABELLED_FRACTION, timeout_s=SAMPLE_TIMEOUT_S, cache=CACHE,
            launch_settings=LAUNCH_SETTINGS or None,  # every render of a regate takes the series' declared settings
        )
        lane_unit("sample", result)
        if result.ok:
            SAMPLE_CAPTURE = result.report
        else:
            report.blocked("SAMPLE RENDER", "container_step_failed", detail=result.reason, log=str(result.log_path))
            SAMPLE_BLOCKER = f"the sample capture failed: {result.reason}"
SAMPLE_RENDERED = SAMPLE_CAPTURE is not None and SAMPLE_CAPTURE.get("views", 0) == CONSUMABILITY_SAMPLE_FRAMES
stage.done("RENDERED" if SAMPLE_RENDERED else "BLOCKED", frames=SAMPLE_CAPTURE.get("views", 0) if SAMPLE_CAPTURE else 0, expected=CONSUMABILITY_SAMPLE_FRAMES, exposure_time_s=SAMPLE_EXPOSURE_S, fixtures_rejected=MISSION_POLICY_FIXTURE_RESULTS, blocker=SAMPLE_BLOCKER or "none")

# %% [markdown]
# ### 10.3 Export & Validation Against The Benchmark Schema

# %%
# export the rendered frames in the Benchmark schema and validate every field of every frame against it
stage = report.start("SAMPLE EXPORT", rendered=SAMPLE_RENDERED, schema=BENCHMARK_SCHEMA.name, task=SAMPLE_TASK_LABEL)
SAMPLE_DIR = RUN.dir("sample") / f"{ROOT.stem}_{SAMPLE_PRESET}"
SAMPLE_VALID = False
SAMPLE_POLICY_CLEAN = False
SAMPLE_VALIDATION = pd.DataFrame(columns=["frame", "field", "present", "dtype_ok", "shape_ok", "keys_ok", "pass", "detail"])
EPISODE_META: dict = {}
if not SAMPLE_RENDERED:
    report.blocked("SAMPLE EXPORT", "nothing_rendered", detail=SAMPLE_BLOCKER or "the capture step did not produce the full frame set")
    stage.done("BLOCKED", blocker=SAMPLE_BLOCKER or "capture incomplete")
else:
    SCHEMA = json.loads(BENCHMARK_SCHEMA.read_text(encoding="utf-8"))
    # the schema's gold_roughness key is the Benchmark team's published field name; it carries whichever family the target binds to its mirror class
    mirror_rows = library_rows(SEGMENT_SEMANTIC_CLASS)
    if len(mirror_rows) != 1:
        raise ValueError(f"the material library binds {len(mirror_rows)} families to the mirror class {SEGMENT_SEMANTIC_CLASS!r}; the sample metadata carries one mirror roughness")
    for index, sample_view in enumerate(SAMPLE_VIEWS, start=1):
        render_category.validate_mission_physics_sidecar(json.loads((SAMPLE_RENDER_DIR / f"{sample_view['name']}.sidecar.json").read_text(encoding="utf-8")), LIGHTING_PRESET_SPECS)
        stage.step(frame=f"{index}/{len(SAMPLE_VIEWS)}", view=sample_view["name"], mission_physics=True)
    SAMPLE_POLICY_CLEAN = True
    gold = mirror_rows.iloc[0]
    # hold the stage in a name: a chained temporary drops the stage refcount and expires the prim handle
    environment_stage = Usd.Stage.Open(str(ENVIRONMENT_LAYER))
    sun_intensity = float(UsdLux.DistantLight(environment_stage.GetPrimAtPath("/World/Environment/Sun")).GetIntensityAttr().Get())
    EPISODE_META = benchmark_sample.export_sample(
        SAMPLE_RENDER_DIR, SAMPLE_CAPTURE, SAMPLE_DIR, schema=SCHEMA,
        episode={"episode_id": f"{ROOT.stem}_{SAMPLE_PRESET}_{RUN.run_id}", "seed": run.PROJECT_SEED, "scene_usd": str(CONSUMER_SCENE), "scene_sha256": run.sha256_file(CONSUMER_SCENE)},
        preset={"variant": SAMPLE_PRESET, "sun_intensity": sun_intensity, "sun_azimuth_deg": SAMPLE_PRESET_SPEC["sun_azimuth_deg"], "sun_elevation_deg": SAMPLE_PRESET_SPEC["sun_elevation_deg"], "dome_intensity": SAMPLE_PRESET_SPEC["dome_intensity_scale"]},
        material={"gold_roughness": float(gold["roughness"]), "specular_scale": SAMPLE_SPECULAR_SCALE},
        task_label=SAMPLE_TASK_LABEL, frame_dt_s=SAMPLE_FRAME_DT_S, zones=ZONES, image_tag=renderstage.image_identity(), code_sha=run.tree_digest(sorted((TEAM_ROOT / "src").rglob("*.py"))),
        class_ids={name: int(spec["id"]) for name, spec in LABELS["classes"].items()},
        class_refines=semantic_labels.refinements(TARGET, LABELS["classes"]),
    )
    SAMPLE_VALIDATION = benchmark_sample.validate_sample(SAMPLE_DIR, SCHEMA)
    display(SAMPLE_VALIDATION[["frame", "field", "pass", "detail"]])
    SAMPLE_VALID = bool(SAMPLE_VALIDATION["pass"].all()) and int(EPISODE_META["num_frames"]) == CONSUMABILITY_SAMPLE_FRAMES and SAMPLE_POLICY_CLEAN and SAMPLE_POLICY_FIXTURES_PASS
    LOADED_SAMPLE = [renders.load_view(SAMPLE_RENDER_DIR, v["name"]) for v in SAMPLE_VIEWS]
    fig = montage.grid_figure(LOADED_SAMPLE, kinds=("rgb", "depth", "semantic", "instance"), max_views=len(LOADED_SAMPLE), title=f"Labelled sample of {ROOT.stem}, {len(LOADED_SAMPLE)} frames along the approach under preset {SAMPLE_PRESET}")
    figures.publish(fig, RUN.dir("figures") / "benchmark_sample.png", subject="every frame of the labelled sample with its depth, semantic mask and instance mask, exported in the Benchmark schema", sidecar={"run_id": RUN.run_id, "frames": [v["name"] for v in SAMPLE_VIEWS], "episode": {k: v for k, v in EPISODE_META.items() if k != "frames"}, "validation_pass": SAMPLE_VALID}, dpi=FIGURE_DPI)
    stage.done("VALIDATED" if SAMPLE_VALID else "FAILED", valid=SAMPLE_VALID, rows=len(SAMPLE_VALIDATION), failing_rows=int((~SAMPLE_VALIDATION["pass"].fillna(True)).sum()) if len(SAMPLE_VALIDATION) else 0, sample_dir=str(SAMPLE_DIR))

# %% [markdown]
# ### 10.4 The Scripted Episode
#
# One scripted inspection episode adapted from the Autonomous team's frozen controller runs against the package root: the zone radii are read off the scene's own spheres, the target centre off its composed bound, an abort trigger is injected at a known step, and the episode passes only with no keep-out entry, speed under the limit and the abort fired where it was injected.

# %%
# run the scripted episode against the package and write the downstream record
stage = report.start("EPISODE", scene=CONSUMER_SCENE.name, steps=EPISODE_STEPS, seed=EPISODE_SEED, abort_inject_step=EPISODE_ABORT_INJECT_STEP, abort_fraction=EPISODE_ABORT_FRACTION, frames_required=CONSUMABILITY_SAMPLE_FRAMES)
DOWNSTREAM_RECORDS = RUN.dir("interface") / "downstream_smoke_records.json"
DOWNSTREAM: dict = {"episodes": []}
EPISODES = pd.DataFrame(columns=["pass", "coverage_fraction", "abort_fired_step", "keepout_entries"])
BENCHMARK_SAMPLE_FRAMES = 0
AUTONOMOUS_EPISODES = 0
EPISODE_PASS = False
DOWNSTREAM_RECORDED = False
EPISODE_BLOCKER = RENDER_BLOCKER or ("" if "GATE-05" in RENDER_SET else f"GATE-05 is outside this run's render set {RENDER_SET}")
if EPISODE_BLOCKER:
    report.blocked("EPISODE", "phase_two_not_run", detail=EPISODE_BLOCKER)
    stage.done("BLOCKED", blocker=EPISODE_BLOCKER)
else:
    episode_argv = ["--scene", str(CONSUMER_SCENE), "--episodes", "1", "--steps", str(EPISODE_STEPS), "--seed", str(EPISODE_SEED), "--abort-inject-step", str(EPISODE_ABORT_INJECT_STEP), "--abort-fraction", str(EPISODE_ABORT_FRACTION),
                    "--out", str(DOWNSTREAM_RECORDS), "--executed-by", EXECUTED_BY, "--frames-required", str(CONSUMABILITY_SAMPLE_FRAMES), *(["--frames-dir", str(SAMPLE_RENDER_DIR)] if SAMPLE_RENDERED else [])]
    episode_code = scripted_episode.main(episode_argv)
    DOWNSTREAM = json.loads(DOWNSTREAM_RECORDS.read_text(encoding="utf-8"))
    RUN.register(DOWNSTREAM_RECORDS, role="interface")
    EPISODES = pd.DataFrame([{k: v for k, v in e.items() if k != "trace"} for e in DOWNSTREAM["episodes"]])
    display(EPISODES)
    BENCHMARK_SAMPLE_FRAMES = int(DOWNSTREAM.get("benchmark_labelled_frames", 0))
    AUTONOMOUS_EPISODES = int(DOWNSTREAM.get("autonomous_scripted_episodes", 0))
    EPISODE_PASS = bool(DOWNSTREAM.get("all_episodes_pass"))
    DOWNSTREAM_RECORDED = EPISODE_PASS and AUTONOMOUS_EPISODES >= 1 and SAMPLE_VALID and BENCHMARK_SAMPLE_FRAMES >= CONSUMABILITY_SAMPLE_FRAMES
    stage.done("MEASURED" if DOWNSTREAM_RECORDED else "FAILED", episodes=AUTONOMOUS_EPISODES, episodes_pass=EPISODE_PASS, frames=BENCHMARK_SAMPLE_FRAMES, abort_fired=EPISODES.iloc[0]["abort_fired_step"] if len(EPISODES) else None, keepout_entries=int(EPISODES.iloc[0]["keepout_entries"]) if len(EPISODES) else None, exit_code=episode_code, record=DOWNSTREAM_RECORDS.name)

# %% [markdown]
# #### The Episode & The Sample At A Glance

# %%
# chart the episode trace against the zones and the sample validation per field
stage = report.start("EPISODE FIGURE", episodes=len(EPISODES))
fig, axes = plt.subplots(1, 2, figsize=(17, 5.2), gridspec_kw={"width_ratios": [1.35, 1.0]}, layout="constrained")
if len(EPISODES):
    episode = DOWNSTREAM["episodes"][0]
    trace = pd.DataFrame(episode["trace"])
    axes[0].plot(trace["step"], trace["distance_m"], label="distance to target centre")
    for radius, colour, style, label in ((ZONES["keepout_m"], "#ff6b6b", "--", "keep-out"), (ZONES["standoff_m"], figures.ACCENT, "--", "standoff"), (ZONES["corridor_m"], "#e5c07b", ":", "corridor")):
        axes[0].axhline(radius, color=colour, linestyle=style, label=f"{label} {radius:.1f} m")
    injected = episode.get("abort_injected_step")
    if injected is not None:
        # the abort test places the inspector inside the keep-out at one step on purpose; the episode's keep-out count leaves that step out
        axes[0].scatter([injected], [episode.get("abort_injected_distance_m", float("nan"))], marker="v", s=70, color="#61afef", zorder=5, label=f"injected abort test: step {injected} placed at {episode.get('abort_injected_distance_m', float('nan')):.2f} m, not a breach")
        axes[0].annotate("injected abort test", (injected, episode.get("abort_injected_distance_m", float("nan"))), xytext=(12, -14), textcoords="offset points", fontsize=8, color="#61afef")
    if episode.get("abort_fired_step") is not None:
        axes[0].axvline(episode["abort_fired_step"], color="#61afef", linestyle=":", label=f"abort fired at step {episode['abort_fired_step']} (correct={episode.get('abort_correct')})")
    axes[0].set_xlabel("step")
    axes[0].set_ylabel("metres")
    axes[0].set_title(f"Scripted episode, pass={EPISODES.iloc[0]['pass']}, coverage {EPISODES.iloc[0]['coverage_fraction']:.3f}, keep-out entries outside the injected step {episode.get('keepout_entries')}", fontsize=10)
    axes[0].legend(fontsize=7, loc="upper center", bbox_to_anchor=(0.5, -0.13), ncol=2, frameon=False)
else:
    axes[0].text(0.5, 0.5, f"nothing to show:\n{RENDER_BLOCKER or 'no episode ran'}", ha="center", va="center", transform=axes[0].transAxes, color="#e5c07b")
if len(SAMPLE_VALIDATION):
    by_field = SAMPLE_VALIDATION.groupby("field")["pass"].apply(lambda s: float(s.fillna(True).mean())).sort_values()
    axes[1].barh(by_field.index, by_field.values, color=[figures.ACCENT if v == 1.0 else "#ff6b6b" for v in by_field.values])
    axes[1].tick_params(axis="y", labelsize=8)
    axes[1].set_xlim(0, 1)
    axes[1].set_xlabel("fraction of frames passing")
    axes[1].set_title(f"Sample validation against the Benchmark schema, valid={SAMPLE_VALID}")
else:
    axes[1].text(0.5, 0.5, f"nothing to show:\n{SAMPLE_BLOCKER or 'no sample rendered'}", ha="center", va="center", transform=axes[1].transAxes, color="#e5c07b")
fig.suptitle(f"Downstream consumability of {ROOT.stem}")
figures.publish(fig, RUN.dir("figures") / "downstream_smoke.png", subject="the scripted episode's distance trace against the zones with the injected abort test marked as such, and the per-field validation of the labelled sample against the Benchmark schema", sidecar={"run_id": RUN.run_id, "trace": DOWNSTREAM["episodes"][0]["trace"] if DOWNSTREAM.get("episodes") else [], "by_field": ({k: float(v) for k, v in SAMPLE_VALIDATION.groupby("field")["pass"].apply(lambda s: float(s.fillna(True).mean())).items()} if len(SAMPLE_VALIDATION) else {}), "episode": {k: v for k, v in (DOWNSTREAM["episodes"][0] if DOWNSTREAM.get("episodes") else {}).items() if k != "trace"}, "zones": {k: ZONES[k] for k in ("keepout_m", "standoff_m", "corridor_m")} if ZONES else {}, "sample_valid": SAMPLE_VALID}, dpi=FIGURE_DPI)
stage.done("MEASURED", episodes=len(EPISODES), sample_rows=len(SAMPLE_VALIDATION))

# %% [markdown]
# ## 11. Glare Consistency
#
# ### 11.1 The Shipped Views, Rendered From The Package & The Certified Package
#
# The release gate renders the release's views from its packaged root and, where the target declares a certified package, the same views from that package twice in the same allocation, so the glare check pairs scenes under identical cameras and exposure and the repeat measures the instrument's noise inside the job. The re-gate does the same with the package's shipped views. The certified package's bytes are checked against its own manifest before it stands as the baseline.

# %%
# render the package root and, where declared, the certified package twice at every shipped view
TEL.set_phase("glare_renders")
RENDER_DIR = RUN.dir("renders") / "release"
stage = report.start("GLARE RENDERS", package=ROOT.name, baseline=str(GLARE_BASELINE_PACKAGE or "none"), workers=RELEASE_RENDER_WORKERS, exposure=RELEASE_EXPOSURE_MODE, blocked=bool(RENDER_BLOCKER))
GLARE_RENDER_BLOCKER = RENDER_BLOCKER or ("" if "GATE-06" in RENDER_SET else f"GATE-06 is outside this run's render set {RENDER_SET}")
GLARE_ARMS: dict[str, Path] = {}
BASELINE_FIXITY: dict = {}
GLARE_RESULTS: dict = {}
if not GLARE_RENDER_BLOCKER:
    GLARE_ARMS = {"release": ROOT}
    if GLARE_BASELINE_PACKAGE is not None:
        baseline_manifest = pd.read_csv(GLARE_BASELINE_PACKAGE.parent / GLARE_BASELINE_MANIFEST)
        recorded = baseline_manifest.loc[baseline_manifest["path"] == GLARE_BASELINE_PACKAGE.name, "sha256"]
        BASELINE_FIXITY = {"package_root": str(GLARE_BASELINE_PACKAGE), "sha256": run.sha256_file(GLARE_BASELINE_PACKAGE), "manifest_sha256": str(recorded.iloc[0]) if len(recorded) else None}
        if BASELINE_FIXITY["sha256"] != BASELINE_FIXITY["manifest_sha256"]:
            raise RuntimeError(f"the certified package root {GLARE_BASELINE_PACKAGE} hashes {BASELINE_FIXITY['sha256'][:16]} but its manifest records {BASELINE_FIXITY['manifest_sha256']}; it cannot stand as the glare baseline")
        GLARE_ARMS.update({"baseline": GLARE_BASELINE_PACKAGE, "baseline_repeat": GLARE_BASELINE_PACKAGE})
        stage.step(baseline=GLARE_BASELINE_PACKAGE.name, fixity="verified", sha256=BASELINE_FIXITY["sha256"][:16])
    try:
        allocation.require(GRANTED, RELEASE_RENDER_REQUIRED_MIB * RELEASE_RENDER_WORKERS, what=f"{RELEASE_RENDER_WORKERS} release capture process(s) at the shipped frame size")
    except allocation.AllocationError as exc:
        GLARE_RENDER_BLOCKER = str(exc)
if GLARE_RENDER_BLOCKER:
    report.blocked("GLARE RENDERS", "phase_two_or_allocation", required_mib=RELEASE_RENDER_REQUIRED_MIB * RELEASE_RENDER_WORKERS, granted_mib=GRANTED.budget_mib, detail=GLARE_RENDER_BLOCKER)
    stage.done("BLOCKED", blocker=GLARE_RENDER_BLOCKER)
else:
    glare_requests = {}
    for arm, scene_path in GLARE_ARMS.items():
        for preset, views in RELEASE_VIEW_SETS.items():
            meta = RELEASE_RENDER_META[preset]
            calibration = meta["calibration"]
            # every arm is its own launch: the repeat must not be satisfied by the baseline's frames, so each arm keeps its entries apart, inside this attempt,
            # where a later job of the same attempt finds the launches an interrupted one finished
            glare_requests[f"{arm}__{preset}"] = {
                "name": f"{arm}_{preset}", "stage_path": scene_path, "views": views, "out_dir": RUN.dir("renders") / arm / preset, "log_path": RUN.dir("logs") / f"capture_{arm}_{preset}.log",
                "width": meta["width"], "height": meta["height"], "total_spp": meta["total_spp"], "knobs": capture_knobs(calibration), "calibration_view": calibration["calibration_view"], "annotators": GLARE_ANNOTATORS,
                **({"exposure_mode": "ladder", "exposure_scope": "set", "exposure_time_s": float(EXPOSURE_LADDER.split(",")[0])} if RELEASE_EXPOSURE_MODE == "ladder" else {"exposure_mode": "fixed", "exposure_time_s": float(calibration["exposure_time_s"])}),
                "require_semantic_classes": REQUIRE_SEMANTIC_CLASSES if arm == "release" else BASELINE_REQUIRE_SEMANTIC_CLASSES, "max_unlabelled_fraction": MAX_UNLABELLED_FRACTION, "timeout_s": RELEASE_RENDER_TIMEOUT_S,
                "cache": cache.Cache(WORKSPACE / "cache" / "glare" / arm, enabled=ARM_RESUME, link=True), "cache_family": KIT_CACHE_FAMILY, "extra_flags": ["--variant-prim", LIGHTING_VARIANT_PRIM],
                **({"launch_settings": LAUNCH_SETTINGS} if LAUNCH_SETTINGS else {}),
                "annotators": GLARE_ANNOTATORS,
            }
    print(f"[GLARE RENDERS] requests={len(glare_requests)} arms={','.join(GLARE_ARMS)} presets={len(RELEASE_VIEW_SETS)} views={sum(len(v) for v in RELEASE_VIEW_SETS.values())} workers={RELEASE_RENDER_WORKERS} exposure={RELEASE_EXPOSURE_MODE} annotators={GLARE_ANNOTATORS}", flush=True)
    LANE.extend(len(glare_requests))
    LANE.phase("glare_renders")
    # a certified-baseline arm meters (ladder) or probes (fixed) under the Sun its own package authors; the release arm keeps the view validation metered
    GLARE_METERING_ORDER: dict[str, list[tuple[str, float]]] = {}
    for key, request in glare_requests.items():
        arm, preset = key.split("__", 1)
        if arm != "release" and RELEASE_BASELINE_METERING == "own_sun":
            order = preset_metering.frontlit_order(request["views"], preset_metering.authored_sun_direction(request["stage_path"], LIGHTING_VARIANT_PRIM, LIGHTING_VARIANT_SET, preset))
            GLARE_METERING_ORDER[key] = order if RELEASE_EXPOSURE_MODE == "ladder" else order[:1]
        else:
            GLARE_METERING_ORDER[key] = [(request["calibration_view"], float("nan"))]
        stage.step(request=key, metering_view=GLARE_METERING_ORDER[key][0][0], camera_sun_angle_deg=round(GLARE_METERING_ORDER[key][0][1], 1), package_view=request["calibration_view"], views_in_order=len(GLARE_METERING_ORDER[key]))
    glare_capture = functools.partial(renderstage.capture_many, on_result=lambda key, result: lane_unit(f"glare/{key}", result))
    _, _, GLARE_METERING_ROWS, GLARE_METERING_VIEWS = preset_metering.meter_presets(glare_requests, GLARE_METERING_ORDER, glare_capture, RELEASE_RENDER_WORKERS, RUN.dir("renders") / "metering_refused", RUN.dir("logs"), last=GLARE_RESULTS)
    RUN.write_text(RUN.dir("reports") / "glare_metering_attempts.csv", pd.DataFrame(GLARE_METERING_ROWS, columns=preset_metering.ATTEMPT_COLUMNS).to_csv(index=False), role="table")
    # GATE-06 look 2: k added repeat renders of the certified package at each population view, at the exposure its baseline arm rendered
    GLARE_REPEAT_ARMS: dict = {}
    if GLARE_REPEAT_POPULATION_TEXT and GLARE_REPEATS > 0 and GLARE_BASELINE_PACKAGE is not None:
        population = json.loads(Path(GLARE_REPEAT_POPULATION_TEXT).read_text(encoding="utf-8"))["presets"]
        repeat_requests = {}
        for preset, entry in population.items():
            ids = list(entry.get("ids") or [])
            base_key = f"baseline__{preset}"
            if not ids:
                continue
            if base_key not in glare_requests:
                raise RuntimeError(f"REGATE_GLARE_REPEAT_POPULATION names preset {preset!r}, which this job renders no baseline arm for")
            if decision_stats.population_sha256(ids) != entry.get("ids_sha256"):
                raise RuntimeError(f"the population of {preset} in {GLARE_REPEAT_POPULATION_TEXT} does not hash to its recorded ids_sha256 {entry.get('ids_sha256')}")
            base, base_result = glare_requests[base_key], GLARE_RESULTS.get(base_key)
            if base_result is None or not base_result.ok:
                raise RuntimeError(f"GATE-06 look 2 needs the baseline arm of {preset}, which did not render")
            names = {i.split("/", 1)[1] for i in ids}
            views = [v for v in base["views"] if v["name"] in names]
            if len(views) != len(names):
                raise RuntimeError(f"the population of {preset} names views {sorted(names - {v['name'] for v in views})} the baseline arm does not render")
            ladder = ((base_result.report.get("exposure") or {}).get("ladders") or {}).get(GLARE_METERING_VIEWS[base_key]) or {}
            exposure_s = float(ladder["chosen"]["exposure_time_s"]) if RELEASE_EXPOSURE_MODE == "ladder" else float(base["exposure_time_s"])
            probe, _ = preset_metering.probe_view(views, base["stage_path"], LIGHTING_VARIANT_PRIM, LIGHTING_VARIANT_SET, preset)
            for i in range(1, GLARE_REPEATS + 1):
                arm = f"baseline_repeat_r{i}"
                repeat_requests[f"{arm}__{preset}"] = {**base, "name": f"{arm}_{preset}", "views": views, "out_dir": RUN.dir("renders") / arm / preset, "log_path": RUN.dir("logs") / f"capture_{arm}_{preset}.log",
                                                      "exposure_mode": "fixed", "exposure_time_s": exposure_s, "calibration_view": probe, "cache": cache.Cache(WORKSPACE / "cache" / "glare" / arm, enabled=ARM_RESUME, link=True)}
                GLARE_REPEAT_ARMS[f"{arm}__{preset}"] = {"arm": arm, "preset": preset, "views": [v["name"] for v in views], "ids_sha256": entry["ids_sha256"], "exposure_time_s": exposure_s, "probe_view": probe}
        print(f"[GLARE REPEATS] k={GLARE_REPEATS} population={GLARE_REPEAT_POPULATION_TEXT} presets={sorted({r['preset'] for r in GLARE_REPEAT_ARMS.values()})} launches={len(repeat_requests)}", flush=True)
        LANE.extend(len(repeat_requests))
        repeat_results = renderstage.capture_many(repeat_requests, workers=RELEASE_RENDER_WORKERS, on_result=lambda key, result: lane_unit(f"glare/{key}", result))
        GLARE_RESULTS.update(repeat_results)
        for key, result in repeat_results.items():
            GLARE_REPEAT_ARMS[key] |= {"status": result.status, "out_dir": str(repeat_requests[key]["out_dir"])}
        RUN.write_json(RUN.dir("reports") / "glare_repeat_arms.json", {"repeats": GLARE_REPEATS, "population": GLARE_REPEAT_POPULATION_TEXT, "population_sha256": run.sha256_file(Path(GLARE_REPEAT_POPULATION_TEXT)), "arms": GLARE_REPEAT_ARMS}, role="report")
    for key, result in GLARE_RESULTS.items():
        stage.step(request=key, status=result.status, views=result.report.get("views", 0), elapsed_s=round(result.elapsed_s, 1))
    failed = [key for key, result in GLARE_RESULTS.items() if not result.ok]
    if failed:
        GLARE_RENDER_BLOCKER = f"glare captures failed: {failed}; see capture logs under {RUN.dir('logs')}"
    display(pd.DataFrame([{"request": key, "status": r.status, "views": r.report.get("views", 0), "elapsed_s": round(r.elapsed_s, 1), "reason": r.reason or ""} for key, r in GLARE_RESULTS.items()]))
    stage.done("BLOCKED" if failed else "RENDERED", requests=len(GLARE_RESULTS), failed=",".join(failed) or "none", sidecars=len(list(RENDER_DIR.rglob("*.sidecar.json"))))

# %% [markdown]
# ### 11.2 The Exposure-Free Ratio Against The Certified Package
#
# Glare is measured per class from the renderer's own semantic masks: the mean, the highlight fraction and the clipped fraction of the gold segments against the aluminium-coated classes across every preset. The package's exposure-free gold-to-aluminium ratio is paired render by render with the certified package rendered in this job, under the configured estimator and tolerance; the certified package's repeat must lie within the same tolerance, and every frame must have been rendered from the package root. A shift beyond tolerance passes only as the change the package declares against that baseline, naming this release and citing its decisions.

# %%
# measure per-class highlight statistics and judge the ratio against the certified package
TEL.set_phase("glare_consistency")
stage = report.start("GLARE", renders_root=str(RENDER_DIR), numerator=",".join(GLARE_NUMERATOR_CLASSES), denominator=",".join(GLARE_DENOMINATOR_CLASSES), tol_stops=GLARE_RATIO_TOL_STOPS, estimator=GLARE_ESTIMATOR, blocked=bool(GLARE_RENDER_BLOCKER))
GLARE_REVIEW_RECORD = RUN.dir("interface") / "glare_review_record.json"
per_class_rows: list[dict] = []
render_rows: list[dict] = []
expected_ratio = None
RATIO: dict = {"within_tol": None, "reason": GLARE_RENDER_BLOCKER or "no renders"}
GLARE_CONSISTENT = False
GLARE_RECORDED = False
GLARE_VERDICT_GATED = RUN_MODE == "full"
REVIEWERS = GLARE_REVIEWERS or [EXECUTED_BY]
RENDER_PROVENANCE: dict = {"shipped": 0, "foreign": []}
SIDECAR_PATHS = sorted(RENDER_DIR.rglob("*.sidecar.json")) if RENDER_DIR.is_dir() else []
LINEAR_VALID = all(json.loads(p.read_text(encoding="utf-8"))["exposure"]["tonemap_op"] == 1 for p in SIDECAR_PATHS) if SIDECAR_PATHS else False


FLOAT_ROWS: dict[str, list[dict]] = {}


def render_class_rows(root: Path, label: str) -> tuple[list[dict], list[dict], list[str]]:
    """Per-class statistics, per-render rows and the rendered stage of every sidecar under one render root; under GLARE_BUFFER hdr the float class means go to FLOAT_ROWS[label]."""
    class_rows, rows, stages = [], [], []
    FLOAT_ROWS[label] = []
    xp = thinfilm.array_module(bool(GRANTED.device_uuids))
    paths = sorted(root.rglob("*.sidecar.json"))
    linear = all(json.loads(p.read_text(encoding="utf-8"))["exposure"]["tonemap_op"] == 1 for p in paths) if paths else False
    for index, sidecar_path in enumerate(paths, start=1):
        view = renders.load_view(sidecar_path.parent, sidecar_path.name.replace(".sidecar.json", ""))
        labels = ((view["labels"] or {}).get("annotators") or {}).get("semantic_segmentation") or {}
        stats = glare.class_highlight_stats(view["arrays"]["rgb"], view["arrays"]["semantic_segmentation"], labels.get("idToLabels", {}), highlight_level=GLARE_HIGHLIGHT_LEVEL, linear_valid=linear)
        name = f"{sidecar_path.parent.name}/{view['name']}"
        class_rows.extend({"render": name, **row} for row in stats)
        if GLARE_BUFFER == "hdr":
            if "HdrColor" not in view["arrays"]:
                raise RuntimeError(f"GLARE_BUFFER hdr needs HdrColor, which {sidecar_path} does not carry; render the arm with HdrColor in RELEASE_GLARE_ANNOTATORS")
            ev = float(view["sidecar"]["exposure"].get("ev_rel_base") or 0.0)
            FLOAT_ROWS[label].extend({"render": name, **row} for row in glare.class_means_float(view["arrays"]["HdrColor"], view["arrays"]["semantic_segmentation"], labels.get("idToLabels", {}), floor_scale=2.0**ev, xp=xp))
        rows.append({"render": name, "preset": sidecar_path.parent.name, "view": view["name"], "classes": len(stats), "sidecar": str(sidecar_path), "exposure_time_s": view["sidecar"]["exposure"]["exposure_time_s"]})
        stages.append(str(view["sidecar"]["stage"]))
        if index % max(1, len(paths) // 6) == 0 or index == len(paths):
            stage.step(arm=label, render=index, of=len(paths), view=view["name"], classes=len(stats))
    return class_rows, rows, stages


if GLARE_RENDER_BLOCKER:
    report.blocked("GLARE", "renders_absent", detail=GLARE_RENDER_BLOCKER)
    stage.done("BLOCKED", blocker=GLARE_RENDER_BLOCKER)
else:
    per_class_rows, render_rows, rendered_stages = render_class_rows(RENDER_DIR, "release")
    # a frame counts only if it was rendered from the root this package ships
    RENDER_PROVENANCE = {"package_root": str(ROOT), "package_root_sha256": run.sha256_file(ROOT), "shipped": len(rendered_stages), "foreign": sorted({s for s in rendered_stages if Path(s).resolve() != ROOT.resolve()})}
    BASELINE_ARM_ROWS: dict[str, list[dict]] = {}
    BASELINE_RENDER_ROWS: dict[str, list[dict]] = {}
    for arm in ("baseline", "baseline_repeat") if GLARE_BASELINE_PACKAGE is not None else ():
        arm_rows, BASELINE_RENDER_ROWS[arm], arm_stages = render_class_rows(RUN.dir("renders") / arm, arm)
        foreign = sorted({s for s in arm_stages if Path(s).resolve() != GLARE_BASELINE_PACKAGE.resolve()})
        if foreign or not arm_stages:
            raise RuntimeError(f"the {arm} arm carries {len(arm_stages)} frames and {len(foreign)} rendered from another stage ({foreign[:2]}); the pairing would not compare the certified package")
        BASELINE_ARM_ROWS[arm] = arm_rows
    print(f"[GLARE provenance] frames={RENDER_PROVENANCE['shipped']} foreign={len(RENDER_PROVENANCE['foreign'])} package_sha256={RENDER_PROVENANCE['package_root_sha256'][:16]} baseline_arms={','.join(f'{k}:{len(v)}' for k, v in BASELINE_ARM_ROWS.items()) or 'none'}")
    PER_CLASS = pd.DataFrame(per_class_rows)
    display(PER_CLASS.groupby("class").agg(pixels=("pixels", "sum"), mean_display=("mean_display", "mean"), p99=("p99", "mean"), clipped_fraction=("clipped_fraction", "mean"), highlight_fraction=("highlight_fraction", "mean")).reset_index())
    # the diffuse reflectance ratio stays reported as context; specular metals do not gate on it
    expected_ratio = float(library_rows(GLARE_NUMERATOR_CLASSES)["reflectance"].astype(float).mean() / library_rows(GLARE_DENOMINATOR_CLASSES)["reflectance"].astype(float).mean())
    CONTEXT_RATIO = glare.reflectance_ratio_check(per_class_rows, {"gold": GLARE_NUMERATOR_CLASSES, "aluminium": GLARE_DENOMINATOR_CLASSES}, expected_ratio, tolerance_stops=GLARE_RATIO_TOL_STOPS)
    GLARE_GROUPS = {"gold": GLARE_NUMERATOR_CLASSES, "aluminium": GLARE_DENOMINATOR_CLASSES}
    GLARE_KW = {"unlit_floor": GLARE_UNLIT_QUANTA * glare.linear_quantum(), "min_group_pixels": GLARE_MIN_GROUP_PIXELS, "min_pairs_per_stratum": GLARE_MIN_PAIRS_PER_STRATUM}

    def estimate(candidate_rows: list[dict], baseline_rows: list[dict]) -> dict:
        """Both estimators on one pairing, the configured one first."""
        return {
            "median_per_render_ratio": glare.baseline_ratio_check(candidate_rows, GLARE_GROUPS, baseline_rows, tolerance_stops=GLARE_RATIO_TOL_STOPS),
            "stratified_paired_log2": glare.stratified_ratio_check(candidate_rows, GLARE_GROUPS, baseline_rows, tolerance_stops=GLARE_RATIO_TOL_STOPS, **GLARE_KW),
        }

    def brief(estimates: dict) -> dict:
        """The headline fields of each estimator result."""
        return {name: {k: est.get(k) for k in ("measured", "expected", "log2_error", "worst_stratum", "within_tol")} for name, est in estimates.items()}

    RECORD_ESTIMATES = {}
    if GLARE_BASELINE_RECORD is not None:
        if not GLARE_BASELINE_RECORD.is_file():
            raise FileNotFoundError(f"GLARE_BASELINE_RECORD {GLARE_BASELINE_RECORD} does not exist; the target layer names a record that must be present")
        RECORD_ESTIMATES = estimate(per_class_rows, json.loads(GLARE_BASELINE_RECORD.read_text(encoding="utf-8")).get("per_class", []))
    if GLARE_BASELINE_PACKAGE is not None:
        # the gating pairing reads the configured buffer; the eight-bit reading stays beside it under hdr
        ratio_rows = (lambda label, rgb_rows: FLOAT_ROWS[label] if GLARE_BUFFER == "hdr" else rgb_rows)
        estimates = estimate(ratio_rows("release", per_class_rows), ratio_rows("baseline", BASELINE_ARM_ROWS["baseline"]))
        NOISE = glare.stratified_ratio_check(ratio_rows("baseline_repeat", BASELINE_ARM_ROWS["baseline_repeat"]), GLARE_GROUPS, ratio_rows("baseline", BASELINE_ARM_ROWS["baseline"]), tolerance_stops=GLARE_RATIO_TOL_STOPS, **GLARE_KW)
        print(f"[GLARE buffer] buffer={GLARE_BUFFER} release_rows={len(ratio_rows('release', per_class_rows))} baseline_rows={len(ratio_rows('baseline', BASELINE_ARM_ROWS['baseline']))} floor_scaled={GLARE_BUFFER == 'hdr'}", flush=True)
        RATIO = dict(estimates[GLARE_ESTIMATOR])
        RATIO["estimator"] = GLARE_ESTIMATOR
        RATIO["buffer"] = GLARE_BUFFER
        if GLARE_BUFFER == "hdr":
            RATIO["eight_bit_beside"] = {k: glare.stratified_ratio_check(per_class_rows, GLARE_GROUPS, BASELINE_ARM_ROWS["baseline"], tolerance_stops=GLARE_RATIO_TOL_STOPS, **GLARE_KW).get(k) for k in ("log2_error", "worst_stratum", "within_tol", "strata_measurable", "strata")}
        RATIO["baseline"] = {"kind": "certified_package_rendered_in_job", **BASELINE_FIXITY}
        RATIO["repeat_noise"] = {k: NOISE.get(k) for k in ("log2_error", "worst_stratum", "within_tol", "strata_measurable", "strata")}
        RATIO["reported_beside"] = {"package": brief({k: v for k, v in estimates.items() if k != GLARE_ESTIMATOR}), "sealed_record": {"record": str(GLARE_BASELINE_RECORD), **brief(RECORD_ESTIMATES)} if RECORD_ESTIMATES else None}
        RATIO["within_tol"] = None if RATIO.get("within_tol") is None else bool(RATIO["within_tol"] and NOISE.get("within_tol") and not RENDER_PROVENANCE["foreign"])
        if RATIO["within_tol"] is None and GLARE_UNMEASURED_FRAME_EQUIVALENCE:
            EQUIVALENCE = glare.frame_equivalence(RENDER_DIR, RUN.dir("renders") / "baseline", RUN.dir("renders") / "baseline_repeat", xp=thinfilm.array_module(bool(GRANTED.device_uuids)))
            RATIO["frame_equivalence"] = EQUIVALENCE
            RATIO["verdict_basis"] = "frame_equivalence"
            RATIO["within_tol"] = bool(EQUIVALENCE["within"] and not RENDER_PROVENANCE["foreign"])
        print(f"[GLARE package] estimator={GLARE_ESTIMATOR} tolerance_stops={GLARE_RATIO_TOL_STOPS} candidate_log2={estimates[GLARE_ESTIMATOR].get('log2_error')} candidate_within={estimates[GLARE_ESTIMATOR].get('within_tol')} repeat_log2={NOISE.get('log2_error')} repeat_within={NOISE.get('within_tol')} foreign_frames={len(RENDER_PROVENANCE['foreign'])} sealed_record={brief(RECORD_ESTIMATES).get(GLARE_ESTIMATOR) if RECORD_ESTIMATES else 'undeclared'}")
    elif RECORD_ESTIMATES:
        RATIO = dict(RECORD_ESTIMATES[GLARE_ESTIMATOR])
        RATIO["estimator"] = GLARE_ESTIMATOR
        RATIO["baseline"] = {"kind": "sealed_record", "record": str(GLARE_BASELINE_RECORD), "sha256": run.sha256_file(GLARE_BASELINE_RECORD)}
        RATIO["within_tol"] = None if RATIO.get("within_tol") is None else bool(RATIO["within_tol"] and not RENDER_PROVENANCE["foreign"])
        print(f"[GLARE record] estimator={GLARE_ESTIMATOR} tolerance_stops={GLARE_RATIO_TOL_STOPS} log2_error={RATIO.get('log2_error')} within_tol={RATIO['within_tol']}")
    else:
        RATIO = {"within_tol": None, "measured": None, "expected": None, "estimator": GLARE_ESTIMATOR, "reason": f"the {TARGET} target layer declares neither GLARE_BASELINE_PACKAGE nor GLARE_BASELINE_RECORD"}
    RATIO["render_provenance"] = RENDER_PROVENANCE
    RATIO["diffuse_reflectance_context"] = {k: CONTEXT_RATIO.get(k) for k in ("measured", "expected", "log2_error")}
    display(pd.DataFrame([{k: v for k, v in RATIO.items() if k not in ("per_render", "pairs", "strata")}]).T.rename(columns={0: "value"}))
    if RATIO.get("strata"):
        display(pd.DataFrame(RATIO["strata"]))
    GLARE_CONSISTENT = bool(RATIO.get("within_tol"))
    GLARE_MEASURABLE = RATIO.get("within_tol") is not None
    EXPECTED_CHANGE = None
    if GLARE_EXPECTED_CHANGE is not None and GLARE_MEASURABLE and not GLARE_CONSISTENT:
        EXPECTED_CHANGE = {"record": str(GLARE_EXPECTED_CHANGE), "sha256": run.sha256_file(GLARE_EXPECTED_CHANGE), "tolerance_stops": GLARE_RATIO_TOL_STOPS,
                           **glare.expected_change(yaml.safe_load(GLARE_EXPECTED_CHANGE.read_text(encoding="utf-8")), release=ROOT.stem, baseline_package=GLARE_BASELINE_PACKAGE,
                                                   groups=[*GLARE_NUMERATOR_CLASSES, *GLARE_DENOMINATOR_CLASSES], ratio=RATIO, foreign_frames=len(RENDER_PROVENANCE["foreign"]))}
        RATIO["expected_change"] = EXPECTED_CHANGE
        if EXPECTED_CHANGE["accepted"]:
            RATIO["verdict_basis"] = "expected_change"
            GLARE_CONSISTENT = True
        print(f"[GLARE expected change] record={GLARE_EXPECTED_CHANGE.name} decision={EXPECTED_CHANGE['decision']} classes_in_ratio={','.join(EXPECTED_CHANGE['classes_in_ratio'])} measured_log2={EXPECTED_CHANGE['measured_log2_shift']} repeat_log2={EXPECTED_CHANGE['repeat_log2']} accepted={EXPECTED_CHANGE['accepted']} problems={EXPECTED_CHANGE['problems'] or 'none'}")
    glare.record_glare_review(GLARE_REVIEW_RECORD, renders=render_rows, per_class=per_class_rows, ratio=RATIO, reviewers=REVIEWERS, executed_by=EXECUTED_BY, scene_sha256=run.sha256_file(ROOT), tonemap_op=EXPOSURE_TONEMAP_OP, linear_valid=LINEAR_VALID)
    RUN.register(GLARE_REVIEW_RECORD, role="interface")
    # the certified package's own measurement in this job, the record a certification of the glare baseline publishes, as the release gate writes it
    BASELINE_PACKAGE_RECORD = None
    if GLARE_BASELINE_PACKAGE is not None and BASELINE_ARM_ROWS:
        BASELINE_PACKAGE_RECORD = RUN.dir("interface") / "glare_baseline_package_record.json"
        BASELINE_RATIO = {"within_tol": (RATIO.get("repeat_noise") or {}).get("within_tol"), "kind": "certified_package_measured_in_job", "package": BASELINE_FIXITY, "manifest": GLARE_BASELINE_MANIFEST, "image": renderstage.image_identity(), "code": GIT, "repeat_noise": RATIO.get("repeat_noise"), "tolerance_stops": GLARE_RATIO_TOL_STOPS, "verdict_basis": RATIO.get("verdict_basis", "estimator")}
        if BASELINE_RATIO["within_tol"] is None and RATIO.get("frame_equivalence"):
            # where the estimator measures nothing, the package's own repeat is read frame by frame, as the gate's verdict is
            EQ = RATIO["frame_equivalence"]
            BASELINE_RATIO["frame_equivalence_repeat"] = {"frames": EQ["frames"], "missing": len(EQ["missing"]), "repeat_identical": sum(1 for row in EQ["per_render"] if row["repeat_max_abs"] == 0.0), "repeat_max_abs": EQ["repeat_max_abs"]}
            BASELINE_RATIO["within_tol"] = bool(EQ["frames"]) and not EQ["missing"] and all(row["repeat_max_abs"] is not None for row in EQ["per_render"])
        glare.record_glare_review(BASELINE_PACKAGE_RECORD, renders=BASELINE_RENDER_ROWS["baseline"], per_class=BASELINE_ARM_ROWS["baseline"], ratio=BASELINE_RATIO, reviewers=REVIEWERS, executed_by=EXECUTED_BY, scene_sha256=BASELINE_FIXITY["sha256"], tonemap_op=EXPOSURE_TONEMAP_OP, linear_valid=LINEAR_VALID)
        RUN.register(BASELINE_PACKAGE_RECORD, role="interface")
        print(f"[GLARE baseline record] path={BASELINE_PACKAGE_RECORD} renders={len(BASELINE_RENDER_ROWS['baseline'])} package_sha256={BASELINE_FIXITY['sha256'][:16]} basis={BASELINE_RATIO['verdict_basis']} within_tol={BASELINE_RATIO['within_tol']} repeat_log2={(BASELINE_RATIO.get('repeat_noise') or {}).get('log2_error')}")
    GLARE_BASELINE_DECLARED = GLARE_BASELINE_PACKAGE is not None or GLARE_BASELINE_RECORD is not None
    GLARE_VERDICT_GATED = RUN_MODE == "full" and (GLARE_MEASURABLE or GLARE_BASELINE_DECLARED)
    GLARE_RECORDED = len(REVIEWERS) >= GLARE_REVIEWERS_MIN and bool(render_rows) and glare.gate_verdict(full_mode=RUN_MODE == "full", measurable=GLARE_MEASURABLE, consistent=GLARE_CONSISTENT, baseline_declared=GLARE_BASELINE_DECLARED, per_class_recorded=bool(per_class_rows))
    stage.done("MEASURED" if GLARE_RECORDED else "FAILED", renders=len(render_rows), classes=int(PER_CLASS["class"].nunique()) if len(PER_CLASS) else 0, linear_valid=LINEAR_VALID, estimator=RATIO.get("estimator"), measured=RATIO.get("measured"), within_tol=RATIO.get("within_tol"), basis=RATIO.get("verdict_basis", "estimator"), consistent=GLARE_CONSISTENT, reviewers=",".join(REVIEWERS), record=GLARE_REVIEW_RECORD.name)

# %% [markdown]
# #### The Measurement At A Glance

# %%
# chart the per-class highlights and the per-preset paired ratio against the certified package, writing every drawn number to a kept table
PER_CLASS = pd.DataFrame(per_class_rows)
stage = report.start("GLARE FIGURE", classes=int(PER_CLASS["class"].nunique()) if len(PER_CLASS) else 0)
GLARE_PER_CLASS_PATH = RUN.dir("tables") / "glare_per_class.csv"
GLARE_CLASS_SUMMARY_PATH = RUN.dir("tables") / "glare_per_class_summary.csv"
GLARE_DECLARED = RATIO.get("verdict_basis") == "expected_change" and bool((RATIO.get("expected_change") or {}).get("accepted"))
fig, axes = plt.subplots(1, 2, figsize=(16, 5.6), gridspec_kw={"width_ratios": [1.15, 1.0]}, layout="constrained")
if len(PER_CLASS):
    RUN.write_text(GLARE_PER_CLASS_PATH, PER_CLASS.to_csv(index=False), role="table")
    summary = PER_CLASS.groupby("class").agg(renders=("render", "nunique"), pixels=("pixels", "sum"), mean_display=("mean_display", "mean"), highlight_fraction=("highlight_fraction", "mean"), clipped_fraction=("clipped_fraction", "mean")).sort_values("mean_display")
    RUN.write_text(GLARE_CLASS_SUMMARY_PATH, summary.reset_index().to_csv(index=False), role="table")
    positions = np.arange(len(summary))
    axes[0].barh(positions - 0.25, summary["mean_display"], height=0.25, label="mean display luma")
    axes[0].barh(positions, summary["highlight_fraction"], height=0.25, label=f"highlight fraction (>{GLARE_HIGHLIGHT_LEVEL})")
    axes[0].barh(positions + 0.25, summary["clipped_fraction"], height=0.25, label="clipped fraction")
    axes[0].set_yticks(positions)
    axes[0].set_yticklabels(summary.index, fontsize=8)
    axes[0].set_xlabel("fraction (class means over the renders that show the class)")
    axes[0].set_title(f"Per-class highlights over {len(render_rows)} package renders")
    axes[0].legend(fontsize=7, loc="lower right")
    strata = RATIO.get("strata") or []
    if strata:
        names = [st["stratum"] for st in strata]
        heights = [st["median_log2_diff"] if st.get("measurable") else 0.0 for st in strata]
        colours = [("#c678dd" if GLARE_DECLARED else "#ff6b6b") if st.get("measurable") and not st["within_tol"] else figures.ACCENT for st in strata]
        bars = axes[1].bar(names, heights, color=colours, edgecolor=figures.GRID)
        axes[1].axhspan(-GLARE_RATIO_TOL_STOPS, GLARE_RATIO_TOL_STOPS, alpha=0.15, color=figures.ACCENT, label=f"tolerance +/-{GLARE_RATIO_TOL_STOPS:.2e} stop")
        low = min([*heights, -1.0])
        for bar, st in zip(bars, strata, strict=True):
            if not st.get("measurable"):
                axes[1].axvspan(bar.get_x(), bar.get_x() + bar.get_width(), color="#3a3a3a", alpha=0.35, linewidth=0)
                axes[1].text(bar.get_x() + bar.get_width() / 2, low * 0.12, f"not measurable:\n{st.get('reason') or 'no lit pairs'}", ha="center", va="top", fontsize=8, color="#e5c07b")
            else:
                axes[1].text(bar.get_x() + bar.get_width() / 2, st["median_log2_diff"], f"{st['median_log2_diff']:+.2f} stop", ha="center", va="top" if st["median_log2_diff"] < 0 else "bottom", fontsize=8, color=figures.BODY_TEXT)
        glare_handles = axes[1].get_legend_handles_labels()[0]
        if GLARE_DECLARED:
            change = RATIO["expected_change"]
            glare_handles.append(Patch(facecolor="#c678dd", edgecolor=figures.GRID, label=f"declared change {change['decision']} ({Path(change['record']).name}): classes in ratio {', '.join(change['classes_in_ratio'])}"))
        axes[1].set_ylim(low * 1.25, max(1.0, max(heights) * 1.25))
        axes[1].axhline(0.0, color=figures.GRID, linewidth=0.8)
        axes[1].set_ylabel("median paired log2 ratio against the certified package")
        basis = f"passes on the declared change {RATIO['expected_change']['decision']}" if GLARE_DECLARED else f"basis {RATIO.get('verdict_basis', 'estimator')}"
        axes[1].set_title(f"Per-preset glare, consistent={GLARE_CONSISTENT}, {basis}", fontsize=10)
        axes[1].legend(handles=glare_handles, fontsize=7, loc="upper center", bbox_to_anchor=(0.5, -0.12), ncol=1, frameon=False)
    else:
        axes[1].text(0.5, 0.5, f"nothing to show:\n{RATIO.get('reason', 'no measurable stratum')}", ha="center", va="center", transform=axes[1].transAxes, color="#e5c07b")
else:
    for axis in axes:
        axis.text(0.5, 0.5, f"nothing to show:\n{GLARE_RENDER_BLOCKER or 'no package renders with masks'}", ha="center", va="center", transform=axis.transAxes, color="#e5c07b")
fig.suptitle(f"Glare consistency of {ROOT.stem}, measured on the renderer's own masks")
GLARE_TABLES = {name: {"path": str(path), "sha256": run.sha256_file(path)} for name, path in (("per_class", GLARE_PER_CLASS_PATH), ("per_class_summary", GLARE_CLASS_SUMMARY_PATH)) if path.is_file()}
figures.publish(fig, RUN.dir("figures") / "glare_consistency.png", subject="per-class mean, highlight and clipped fractions on the package renders, and the per-preset paired gold-to-aluminium ratio against the certified package, a departure accepted as a declared change drawn as such", sidecar={"run_id": RUN.run_id, "ratio": {k: v for k, v in RATIO.items() if k not in ("per_render", "pairs")}, "expected_ratio": expected_ratio, "reviewers": REVIEWERS, "declared_change_drawn": GLARE_DECLARED, "tables": GLARE_TABLES}, dpi=FIGURE_DPI)
stage.done("MEASURED", consistent=GLARE_CONSISTENT, renders=len(render_rows), declared_change=GLARE_DECLARED, tables=",".join(GLARE_TABLES) or "none")

# %% [markdown]
# ## 12. Assembly Animation
#
# ### 12.1 Steps Over The Package
#
# The animation shows the observatory being assembled. The release's own semantic classes order the build: one cumulative deactivation overlay per class, authored by the release gate's `assembly_steps` program against the package root, so each step enables the classes assembled so far and hides the rest. The release gate composes those steps over the rebuild stages its validation stage published; those stages compose layers no package ships, so here each step composes over the package root itself and the sequence ends on the package as it ships.

# %%
# group the package's meshes by semantic class and author one cumulative deactivation overlay per step
TEL.set_phase("assembly_animation")
stage = report.start("ASSEMBLY STEPS", scene=CONSUMER_SCENE.name, order=",".join(ASSEMBLY_CLASS_ORDER), blocked=bool(RENDER_BLOCKER))
ASSEMBLY_DIR = RUN.dir("usd") / "assembly"
ASSEMBLY_OVERLAY_DIR = ASSEMBLY_DIR / "overlays"
ASSEMBLY_STEPS_REPORT = RUN.dir("reports") / "assembly_steps.json"
ASSEMBLY_STEPS: dict = {"steps": []}
ASSEMBLY_BLOCKER = RENDER_BLOCKER or ("" if "GATE-07" in RENDER_SET else f"GATE-07 is outside this run's render set {RENDER_SET}") or ("" if CONSUMABLE else f"the package at {CONSUMER_SCENE} is not consumable, so its semantic classes cannot order the assembly")
if ASSEMBLY_BLOCKER:
    report.blocked("ASSEMBLY STEPS", "phase_two_or_consumability", detail=ASSEMBLY_BLOCKER)
else:
    steps_code = assembly_steps.main(["--scene", str(CONSUMER_SCENE), "--order", ",".join(ASSEMBLY_CLASS_ORDER), "--out-dir", str(ASSEMBLY_OVERLAY_DIR), "--report", str(ASSEMBLY_STEPS_REPORT), "--label-attribute", CONTRACT_LABEL_ATTRIBUTE])
    if steps_code != 0:
        raise RuntimeError(f"assembly_steps exited {steps_code}; the overlay set is incomplete")
    ASSEMBLY_STEPS = json.loads(ASSEMBLY_STEPS_REPORT.read_text(encoding="utf-8"))
    RUN.register(ASSEMBLY_STEPS_REPORT, role="report")
    for row in ASSEMBLY_STEPS["steps"]:
        stage.step(step=row["step"], semantic_class=row["class"], meshes_enabled=row["meshes_enabled"])
    display(pd.DataFrame(ASSEMBLY_STEPS["steps"]))
stage.done("AUTHORED" if ASSEMBLY_STEPS["steps"] else "BLOCKED", steps=len(ASSEMBLY_STEPS["steps"]), classes=len(ASSEMBLY_STEPS.get("classes", {})), meshes=ASSEMBLY_STEPS.get("total_meshes", 0), blocker=ASSEMBLY_BLOCKER or "none")

# %% [markdown]
# ### 12.2 The Frame Variant Set
#
# Each step composes its deactivation overlay, strongest, over the package root, and the last frame is the package root alone. The release gate's own `rebuild_stages` program authors the frames as a variant set and verifies every selection recomposes, and every frame's active mesh count must equal the count predicted from the class grouping.

# %%
# author one root per frame and the variant set switching between them, then check every count against its prediction
stage = report.start("ASSEMBLY FRAMES", variant_set=ASSEMBLY_VARIANT_SET, base=CONSUMER_SCENE.name, blocked=bool(ASSEMBLY_BLOCKER))
ASSEMBLY_REPORT_PATH = RUN.dir("reports") / "assembly_stages.json"
ASSEMBLY_VARIANT_LAYER = ASSEMBLY_DIR / "assembly_stages.usda"
ASSEMBLY: dict = {"stages": [], "variant_checks": []}
ASSEMBLY_SEQUENCE: list[dict] = []
ASSEMBLY_MESHES_BY_FRAME: dict[str, int] = {}
if ASSEMBLY_BLOCKER:
    report.blocked("ASSEMBLY FRAMES", "steps_absent", detail=ASSEMBLY_BLOCKER)
else:
    expected_meshes: dict[str, int] = {}
    for row in ASSEMBLY_STEPS["steps"]:
        frame = f"step_{row['step']:02d}_{row['class']}"
        ASSEMBLY_SEQUENCE.append({"name": frame, "source": None, "sublayers": [str(ASSEMBLY_OVERLAY_DIR / row["overlay"]), str(CONSUMER_SCENE)], "note": f"components through {row['class']} on the package"})
        expected_meshes[frame] = int(row["meshes_enabled"])
        stage.step(frame=frame, meshes_expected=expected_meshes[frame])
    ASSEMBLY_SEQUENCE.append({"name": "final", "source": None, "sublayers": [str(CONSUMER_SCENE)], "note": "the package as it ships"})
    expected_meshes["final"] = int(ASSEMBLY_STEPS["total_meshes"])
    ASSEMBLY_CONFIG = RUN.write_json(RUN.dir("reports") / "assembly_stages_config.json", {"schema": rebuild_stages.SCHEMA, "variant_set": ASSEMBLY_VARIANT_SET, "default_variant": "final", "stages": ASSEMBLY_SEQUENCE}, role="config")
    assembly_code = rebuild_stages.main(["--config", str(ASSEMBLY_CONFIG), "--out-dir", str(ASSEMBLY_DIR), "--variant-layer", ASSEMBLY_VARIANT_LAYER.name, "--up-axis", CONTRACT_UP_AXIS, "--meters-per-unit", str(CONTRACT_METERS_PER_UNIT), "--report", str(ASSEMBLY_REPORT_PATH)])
    ASSEMBLY = json.loads(ASSEMBLY_REPORT_PATH.read_text(encoding="utf-8"))
    RUN.register(ASSEMBLY_REPORT_PATH, role="report")
    RUN.register(ASSEMBLY_VARIANT_LAYER, role="usd")
    ASSEMBLY_MESHES_BY_FRAME = {row["stage"]: int(row["meshes_active"]) for row in ASSEMBLY["stages"]}
    frame_table = pd.DataFrame([{"frame": row["stage"], "meshes_active": row["meshes_active"], "meshes_expected": expected_meshes[row["stage"]], "matches": int(row["meshes_active"]) == expected_meshes[row["stage"]], "radius_m": row["radius_m"]} for row in ASSEMBLY["stages"]])
    display(frame_table)
    if not (assembly_code == 0 and bool(ASSEMBLY["passed"]) and bool(frame_table["matches"].all())):
        ASSEMBLY_BLOCKER = f"the {ASSEMBLY_VARIANT_SET} variant set is not at bar: exit_code={assembly_code} passed={ASSEMBLY.get('passed')} count_mismatches={frame_table[~frame_table['matches']]['frame'].tolist() or 'none'}"
stage.done("AUTHORED" if ASSEMBLY_SEQUENCE and not ASSEMBLY_BLOCKER else ("FAILED" if ASSEMBLY_SEQUENCE else "BLOCKED"), frames=len(ASSEMBLY_SEQUENCE), variant_checks=sum(1 for c in ASSEMBLY["variant_checks"] if c["matches"]), of=len(ASSEMBLY["variant_checks"]), blocker=ASSEMBLY_BLOCKER or "none")

# %% [markdown]
# ### 12.3 Rendering The Frames
#
# Every frame renders through one camera at one resolution in a single container session, the variant set switching between frames. The camera keeps the shipped view's lens and viewing direction and is set back along that direction until every corner of the whole package's world bounds lies inside the frame with a margin, so the film shows the whole spacecraft from its first part to the last; the shipped view itself sits inside the keep-out and crops the package from step 04 on. The final frame calibrates the exposure with the shared ladder and every other frame holds that time, so an early step reads dark or bright as a property of that step rather than of the metering. Annotators stay at rgb and depth with the semantic gate off, as the release gate's do.

# %%
# render every frame in one session, the exposure calibrated on the final frame and held for the rest
stage = report.start("ASSEMBLY RENDERS", frames=len(ASSEMBLY_SEQUENCE), view=f"{ASSEMBLY_VIEW_PRESET}/{ASSEMBLY_VIEW}", px=f"{ASSEMBLY_WIDTH}x{ASSEMBLY_HEIGHT}", total_spp=ASSEMBLY_TOTAL_SPP, required_mib=ASSEMBLY_REQUIRED_MIB, blocked=bool(ASSEMBLY_BLOCKER))
ASSEMBLY_RENDER_DIR = RUN.dir("renders") / "assembly"
ASSEMBLY_FRAME_NAMES = [item["name"] for item in ASSEMBLY_SEQUENCE]
ASSEMBLY_CAPTURE = None
ASSEMBLY_EXPOSURE_S = float("nan")
ASSEMBLY_CAMERA: dict = {}
if not ASSEMBLY_BLOCKER:
    try:
        allocation.require(GRANTED, ASSEMBLY_REQUIRED_MIB, what=f"the {len(ASSEMBLY_FRAME_NAMES)}-frame assembly animation at {ASSEMBLY_WIDTH}x{ASSEMBLY_HEIGHT}")
    except allocation.AllocationError as exc:
        ASSEMBLY_BLOCKER = str(exc)
    shipped = {view["name"]: view for view in SHIPPED_VIEW_SETS.get(ASSEMBLY_VIEW_PRESET, [])}
    if not ASSEMBLY_BLOCKER and ASSEMBLY_VIEW not in shipped:
        ASSEMBLY_BLOCKER = f"the package ships no {ASSEMBLY_VIEW!r} view under {ASSEMBLY_VIEW_PRESET}; shipped views are {sorted(shipped)}"
if ASSEMBLY_BLOCKER:
    report.blocked("ASSEMBLY RENDERS", "frames_or_allocation", required_mib=ASSEMBLY_REQUIRED_MIB, granted_mib=GRANTED.budget_mib, detail=ASSEMBLY_BLOCKER)
else:
    if ASSEMBLY_FRAMING == "bounds":
        final_bounds = next(row for row in ASSEMBLY["stages"] if row["stage"] == "final")
        camera = assembly_framing.bounds_view(shipped[ASSEMBLY_VIEW], final_bounds["centre"], final_bounds["extent"], width=ASSEMBLY_WIDTH, height=ASSEMBLY_HEIGHT, margin=ASSEMBLY_FRAME_MARGIN, up_axis=CONTRACT_UP_AXIS)
    else:
        camera = {**{k: v for k, v in shipped[ASSEMBLY_VIEW].items() if k not in ("tag", "variant")}, "framing": {"rule": "the shipped view as it is", "source_view": ASSEMBLY_VIEW}}
    ASSEMBLY_CAMERA = {**{k: camera[k] for k in ("position", "look_at", "focal_length_mm", "horizontal_aperture_mm")}, **camera["framing"]}
    camera = {k: v for k, v in camera.items() if k != "framing"}
    keepout_m = ZONES["keepout_m"] if ZONES else float("nan")
    camera_range_m = float(np.linalg.norm(np.asarray(camera["position"]) - np.asarray(ZONES["target_centre"]))) if ZONES else float("nan")
    print(f"[ASSEMBLY camera] framing={ASSEMBLY_FRAMING} from={ASSEMBLY_VIEW_PRESET}/{ASSEMBLY_VIEW} position={[round(v, 3) for v in camera['position']]} look_at={[round(v, 3) for v in camera['look_at']]} range_from_target_m={camera_range_m:.2f} keepout_m={keepout_m:.2f} focal_mm={camera['focal_length_mm']} aperture_mm={camera['horizontal_aperture_mm']} margin={ASSEMBLY_FRAME_MARGIN} nearest_bounds_corner_m={ASSEMBLY_CAMERA.get('nearest_corner_depth_m', float('nan')):.2f}", flush=True)
    display(pd.DataFrame([ASSEMBLY_CAMERA]).T.rename(columns={0: "value"}))
    ASSEMBLY_FRAME_VIEWS = [{**camera, "name": frame, "tag": frame, "variant": {"set": ASSEMBLY_VARIANT_SET, "selection": frame}} for frame in ASSEMBLY_FRAME_NAMES]
    result = renderstage.capture(
        name="assembly_animation", stage_path=ASSEMBLY_VARIANT_LAYER, render_category=ASSEMBLY_RENDER_CATEGORY, views=ASSEMBLY_FRAME_VIEWS, out_dir=ASSEMBLY_RENDER_DIR, log_path=RUN.dir("logs") / "capture_assembly.log",
        width=ASSEMBLY_WIDTH, height=ASSEMBLY_HEIGHT, total_spp=ASSEMBLY_TOTAL_SPP, knobs=K.values(), exposure_mode="ladder", exposure_time_s=float(EXPOSURE_LADDER.split(",")[0]), calibration_view=ASSEMBLY_FRAME_NAMES[-1],
        annotators=ASSEMBLY_ANNOTATORS, require_semantic_classes=0, timeout_s=ASSEMBLY_TIMEOUT_S, cache=CACHE,
        launch_settings=LAUNCH_SETTINGS or None,  # every render of a regate takes the series' declared settings
    )
    lane_unit("assembly", result)
    if result.ok:
        ASSEMBLY_CAPTURE = result
        ASSEMBLY_EXPOSURE_S = float(json.loads((ASSEMBLY_RENDER_DIR / f"{ASSEMBLY_FRAME_NAMES[-1]}.sidecar.json").read_text(encoding="utf-8"))["exposure"]["exposure_time_s"])
    else:
        ASSEMBLY_BLOCKER = f"the assembly capture failed: {result.reason}"
        report.blocked("ASSEMBLY RENDERS", "container_step_failed", detail=result.reason, log=str(result.log_path))
ASSEMBLY_FRAMES_RENDERED = int(ASSEMBLY_CAPTURE.report.get("views", 0)) if ASSEMBLY_CAPTURE else 0
ASSEMBLY_RENDERED = bool(ASSEMBLY_FRAME_NAMES) and len(ASSEMBLY_FRAME_NAMES) == ASSEMBLY_FRAMES_RENDERED
# a step whose class the camera cannot see repeats the step before byte for byte with the path tracer cache off; the capture keeps it as a drawn repeat on its own evidence, and GATE-07 names each one
ASSEMBLY_DRAWN_REPEATS = [f"{name} repeats {'+'.join(view['accepted']['drawn_repeat']['views'])}" for name, view in ((ASSEMBLY_CAPTURE.report.get("missing_frame") or {}).get("views") or {} if ASSEMBLY_CAPTURE else {}).items() if (view.get("accepted") or {}).get("drawn_repeat")]
print(f"[ASSEMBLY drawn repeats] {len(ASSEMBLY_DRAWN_REPEATS)} of {ASSEMBLY_FRAMES_RENDERED} frames: {'; '.join(ASSEMBLY_DRAWN_REPEATS) or 'none'}", flush=True)
stage.done("RENDERED" if ASSEMBLY_RENDERED else "BLOCKED", rendered=ASSEMBLY_FRAMES_RENDERED, expected=len(ASSEMBLY_FRAME_NAMES), exposure_time_s=ASSEMBLY_EXPOSURE_S, blocker=ASSEMBLY_BLOCKER or "none")

# %% [markdown]
# #### The Frame Edges
#
# GATE-07 asks for the whole spacecraft in frame at every step, so each frame's distance buffer is read for subject pixels on the four frame edges: a pixel whose distance is finite, above zero and short of the far plane hits the package. Every frame is read, not only the last, since a later step's parts could leave the frame of an earlier view; one subject pixel on any edge of any frame fails the gate.

# %%
# read every frame's distance buffer on the granted device and measure the subject's share of each frame edge
stage = report.start("ASSEMBLY EDGES", frames=len(ASSEMBLY_FRAME_NAMES), band_px=ASSEMBLY_EDGE_BAND_PX, rendered=ASSEMBLY_RENDERED)
ASSEMBLY_EDGES = pd.DataFrame(columns=["frame", "subject_share", "near_m", *[f"edge_{name}" for name in assembly_framing.EDGES], "edge_max"])
ASSEMBLY_EDGES_PATH = RUN.dir("tables") / "assembly_edges.csv"
ASSEMBLY_FRAMED = False
if ASSEMBLY_RENDERED:
    edge_xp = thinfilm.array_module(bool(GRANTED.device_uuids))
    edge_rows = []
    for frame in tqdm(ASSEMBLY_FRAME_NAMES, desc="assembly frame edges"):
        row = {"frame": frame, **assembly_framing.edge_shares(np.load(ASSEMBLY_RENDER_DIR / f"{frame}__distance_to_camera.npy"), band_px=ASSEMBLY_EDGE_BAND_PX, xp=edge_xp)}
        edge_rows.append(row)
        stage.step(frame=frame, subject_share=round(row["subject_share"], 4), edge_max=round(row["edge_max"], 4), near_m=row["near_m"])
    ASSEMBLY_EDGES = pd.DataFrame(edge_rows)
    ASSEMBLY_FRAMED = assembly_framing.framed(edge_rows)
    RUN.write_text(ASSEMBLY_EDGES_PATH, ASSEMBLY_EDGES.to_csv(index=False), role="table")
    display(ASSEMBLY_EDGES)
    for row in edge_rows:
        if row["edge_max"] > 0.0 or row["subject_share"] == 0.0:
            print(f"[ASSEMBLY EDGES FAIL] frame={row['frame']} subject_share={row['subject_share']:.4f} top={row['edge_top']:.4f} bottom={row['edge_bottom']:.4f} left={row['edge_left']:.4f} right={row['edge_right']:.4f} near_m={row['near_m']}: the package leaves the frame or is absent, so GATE-07 fails", flush=True)
stage.done("MEASURED" if ASSEMBLY_RENDERED else "BLOCKED", framed=ASSEMBLY_FRAMED, worst_frame=(ASSEMBLY_EDGES.loc[ASSEMBLY_EDGES["edge_max"].idxmax(), "frame"] if len(ASSEMBLY_EDGES) else "none"), edge_max=(float(ASSEMBLY_EDGES["edge_max"].max()) if len(ASSEMBLY_EDGES) else None), table=str(ASSEMBLY_EDGES_PATH))

# %% [markdown]
# #### The Assembly At A Glance

# %%
# lay the rendered frames out in build order
stage = report.start("ASSEMBLY FIGURE", rendered=ASSEMBLY_FRAMES_RENDERED, of=len(ASSEMBLY_FRAME_NAMES))
if not ASSEMBLY_RENDERED:
    fig, ax = plt.subplots(figsize=(11, 3))
    ax.text(0.5, 0.5, f"nothing to show:\n{ASSEMBLY_BLOCKER or 'the assembly frames did not render'}", ha="center", va="center", transform=ax.transAxes, color="#e5c07b")
    ax.set_axis_off()
else:
    assembly_columns = min(ASSEMBLY_FIGURE_COLUMNS, len(ASSEMBLY_FRAME_NAMES))
    assembly_rows = -(-len(ASSEMBLY_FRAME_NAMES) // assembly_columns)
    fig, axes = plt.subplots(assembly_rows, assembly_columns, figsize=(2.7 * assembly_columns, 2.0 * assembly_rows))
    panel_grid = np.atleast_1d(axes).ravel()
    for index, frame in enumerate(ASSEMBLY_FRAME_NAMES):
        loaded = renders.load_view(ASSEMBLY_RENDER_DIR, frame)
        panel_grid[index].imshow(loaded["arrays"]["rgb"][..., :3])
        panel_grid[index].set_title(f"{frame}\n{ASSEMBLY_MESHES_BY_FRAME.get(frame, 0):,} meshes", fontsize=5.5)
        panel_grid[index].set_axis_off()
        stage.step(loaded=index + 1, of=len(ASSEMBLY_FRAME_NAMES), frame=frame)
    for axis in panel_grid[len(ASSEMBLY_FRAME_NAMES):]:
        axis.set_axis_off()
    fig.suptitle(f"{ROOT.stem} assembling over {len(ASSEMBLY_FRAME_NAMES)} frames, exposure {ASSEMBLY_EXPOSURE_S:.3g} s calibrated on the final frame, camera {ASSEMBLY_CAMERA.get('distance_m', float('nan')):.1f} m from the package centre")
figures.publish(fig, RUN.dir("figures") / "assembly_frames.png", subject="every frame of the assembly animation in build order, ending on the package as it ships", sidecar={"run_id": RUN.run_id, "frames": ASSEMBLY_FRAME_NAMES, "meshes_active": ASSEMBLY_MESHES_BY_FRAME, "view": ASSEMBLY_VIEW, "camera": ASSEMBLY_CAMERA, "px": [ASSEMBLY_WIDTH, ASSEMBLY_HEIGHT], "total_spp": ASSEMBLY_TOTAL_SPP, "exposure_time_s": ASSEMBLY_EXPOSURE_S,
                                                                      "edges": {"table": str(ASSEMBLY_EDGES_PATH), "sha256": run.sha256_file(ASSEMBLY_EDGES_PATH) if ASSEMBLY_EDGES_PATH.is_file() else None, "framed": ASSEMBLY_FRAMED, "band_px": ASSEMBLY_EDGE_BAND_PX, "rows": ASSEMBLY_EDGES.to_dict(orient="records")}, "blocker": ASSEMBLY_BLOCKER or None}, dpi=FIGURE_DPI)
stage.done("MEASURED" if ASSEMBLY_RENDERED else "SKIPPED", frames=len(ASSEMBLY_FRAME_NAMES))

# %% [markdown]
# ### 12.4 Encoding

# %%
# encode the frames with ffmpeg, verify the duration within one hold, and write the sidecar
stage = report.start("ASSEMBLY ENCODE", rendered=ASSEMBLY_FRAMES_RENDERED, fps=ASSEMBLY_FPS, hold_s=ASSEMBLY_FRAME_S, crf=ASSEMBLY_CRF)
ASSEMBLY_MP4 = RUN.dir("media") / "assembly_animation.mp4"
ASSEMBLY_SIDECAR = RUN.dir("media") / "assembly_animation.sidecar.json"
ASSEMBLY_ENCODED = False
ASSEMBLY_DURATION_S = float("nan")
if not ASSEMBLY_RENDERED:
    report.blocked("ASSEMBLY ENCODE", "nothing_rendered", detail=ASSEMBLY_BLOCKER or "the frame set is incomplete")
    stage.done("BLOCKED", blocker=ASSEMBLY_BLOCKER or "the frame set is incomplete")
else:
    for tool in ("ffmpeg", "ffprobe"):
        if shutil.which(tool) is None:
            raise RuntimeError(f"{tool} is absent from PATH on this host; the assembly animation cannot encode without it")
    frame_pngs = [ASSEMBLY_RENDER_DIR / f"{frame}__rgb.png" for frame in ASSEMBLY_FRAME_NAMES]
    missing_pngs = [p.name for p in frame_pngs if not p.is_file()]
    if missing_pngs:
        raise FileNotFoundError(f"{len(missing_pngs)} rendered frame pngs are absent from {ASSEMBLY_RENDER_DIR}, first {missing_pngs[0]}")
    concat_list = RUN.dir("media") / "assembly_frames.txt"
    concat_list.write_text("\n".join([line for png in frame_pngs for line in (f"file '{png}'", f"duration {ASSEMBLY_FRAME_S}")] + [f"file '{frame_pngs[-1]}'"]) + "\n", encoding="utf-8")
    encode_log = RUN.dir("logs") / "assembly_ffmpeg.log"
    encode_argv = ["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(concat_list), "-vf", "scale=trunc(iw/2)*2:trunc(ih/2)*2,format=yuv420p", "-r", str(ASSEMBLY_FPS), "-c:v", "libx264", "-crf", str(ASSEMBLY_CRF), str(ASSEMBLY_MP4)]
    print(f"[ASSEMBLY encode] frames={len(frame_pngs)} hold_s={ASSEMBLY_FRAME_S} fps={ASSEMBLY_FPS} crf={ASSEMBLY_CRF} out={ASSEMBLY_MP4}", flush=True)
    encoded = subprocess.run(encode_argv, capture_output=True, text=True, timeout=ASSEMBLY_TIMEOUT_S, check=False)
    encode_log.write_text((encoded.stdout or "") + (encoded.stderr or ""), encoding="utf-8")
    if encoded.returncode != 0 or not ASSEMBLY_MP4.is_file():
        raise RuntimeError(f"ffmpeg exited {encoded.returncode} encoding {ASSEMBLY_MP4.name}; the full log is at {encode_log}")
    probe = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(ASSEMBLY_MP4)], capture_output=True, text=True, timeout=ASSEMBLY_TIMEOUT_S, check=False)
    if probe.returncode != 0 or not probe.stdout.strip():
        raise RuntimeError(f"ffprobe exited {probe.returncode} on {ASSEMBLY_MP4}: {probe.stderr.strip()}")
    ASSEMBLY_DURATION_S = float(probe.stdout.strip())
    expected_duration_s = len(frame_pngs) * ASSEMBLY_FRAME_S
    ASSEMBLY_ENCODED = abs(ASSEMBLY_DURATION_S - expected_duration_s) <= ASSEMBLY_FRAME_S
    RUN.register(ASSEMBLY_MP4, role="media")
    RUN.write_json(ASSEMBLY_SIDECAR, {
        "run_id": RUN.run_id, "schema": "assembly_animation_v1", "scene": str(CONSUMER_SCENE), "scene_sha256": run.sha256_file(CONSUMER_SCENE), "variant_layer": str(ASSEMBLY_VARIANT_LAYER), "variant_set": ASSEMBLY_VARIANT_SET,
        "camera_view": f"{ASSEMBLY_VIEW_PRESET}/{ASSEMBLY_VIEW}", "camera": ASSEMBLY_CAMERA, "framed": ASSEMBLY_FRAMED, "edges_table": str(ASSEMBLY_EDGES_PATH), "edges_sha256": run.sha256_file(ASSEMBLY_EDGES_PATH) if ASSEMBLY_EDGES_PATH.is_file() else None, "px": [ASSEMBLY_WIDTH, ASSEMBLY_HEIGHT], "total_spp": ASSEMBLY_TOTAL_SPP, "exposure_time_s": ASSEMBLY_EXPOSURE_S, "fps": ASSEMBLY_FPS, "frame_hold_s": ASSEMBLY_FRAME_S, "crf": ASSEMBLY_CRF,
        "duration_s": ASSEMBLY_DURATION_S, "expected_duration_s": expected_duration_s, "ffmpeg": subprocess.run(["ffmpeg", "-version"], capture_output=True, text=True, timeout=ASSEMBLY_TIMEOUT_S, check=False).stdout.splitlines()[0], "image": renderstage.image_identity(), "executed_by": EXECUTED_BY,
        "frames": [{"index": index, "name": frame, "meshes_active": ASSEMBLY_MESHES_BY_FRAME.get(frame, 0), "png": f"{frame}__rgb.png", "sha256": run.sha256_file(ASSEMBLY_RENDER_DIR / f"{frame}__rgb.png")} for index, frame in enumerate(ASSEMBLY_FRAME_NAMES)],
    }, role="report")
    display(pd.DataFrame([{"mp4": ASSEMBLY_MP4.name, "mib": round(ASSEMBLY_MP4.stat().st_size / 2**20, 2), "duration_s": round(ASSEMBLY_DURATION_S, 2), "expected_s": round(expected_duration_s, 2), "frames": len(frame_pngs), "within_one_hold": ASSEMBLY_ENCODED}]).T.rename(columns={0: "value"}))
    stage.done("MEASURED" if ASSEMBLY_ENCODED else "FAILED", duration_s=round(ASSEMBLY_DURATION_S, 2), expected_s=round(expected_duration_s, 2), within_one_hold=ASSEMBLY_ENCODED, mib=round(ASSEMBLY_MP4.stat().st_size / 2**20, 2), sidecar=ASSEMBLY_SIDECAR.name)

# %% [markdown]
# ## 13. Look-Dev Standing
#
# A package can pass every structural check and still render wrong, so the release gate stands only on a green look-dev review of this very candidate, every reviewed layer byte-identical to the one the gate ships, and the project team's approval naming that run; under a recorded decision GATE-08 is judged instead on the package's inspector frames, through a filed decision that cites a full-sample read with no judged frame failing and whose every run composed this package's own root and layers (`REGATE_INSPECTOR_READ`, `REGATE_INSPECTOR_DECISION`). Otherwise the re-gate reads the look-dev review of this package, run in its package mode, and compares every layer the review rendered with the package's own `layers/`. A package derived by a correction that edits no layer (a reissue or a licence reissue) keeps its source's look, so the source release's approved review stands for it only when its `DERIVATION.json` names that release, its root bytes equal the source root's and every layer matches. Without a review, or without the project team's approval of it, GATE-08 is owed rather than passed.

# %%
# check that the package's look-dev review stands: green, the same layer bytes, and the project team's approval
TEL.set_phase("lookdev_standing")
stage = report.start("LOOKDEV STANDING", summary=LOOKDEV_SUMMARY_TEXT or "none", approved_run=LOOKDEV_APPROVED_RUN or "none", inspector_read=INSPECTOR_READ_TEXT or "none", inspector_decision=INSPECTOR_DECISION or "none")
LOOKDEV_STANDING: dict = {"stands": False}
INSPECTOR_STANDING: dict = {}
LOOKDEV_SUMMARY = Path(INSPECTOR_READ_TEXT or LOOKDEV_SUMMARY_TEXT) if (INSPECTOR_READ_TEXT or LOOKDEV_SUMMARY_TEXT) else None
LOOKDEV_BLOCKER = "" if LOOKDEV_SUMMARY and LOOKDEV_SUMMARY.is_file() else (f"the GATE-08 inspector read {INSPECTOR_READ_TEXT} is not a file" if INSPECTOR_READ_TEXT else f"no look-dev review of {ROOT.stem} is named (REGATE_LOOKDEV_SUMMARY={LOOKDEV_SUMMARY_TEXT or 'empty'}); lookdev_review_v1 in package mode and the project team's approval of its run are owed")
if LOOKDEV_BLOCKER:
    report.blocked("LOOKDEV STANDING", "no_review", detail=LOOKDEV_BLOCKER)
elif INSPECTOR_READ_TEXT:
    # GATE-08 judged on inspector frames: the read's judged frames, the package bytes its runs composed, its sample count and the decision that files it
    INSPECTOR_STANDING = lookdev.inspector_read_standing(LOOKDEV_SUMMARY, PACKAGE, ROOT, decision=INSPECTOR_DECISION, decisions_file=DECISIONS_FILE, min_spp=INSPECTOR_MIN_SPP)
    LOOKDEV_STANDING = {"stands": INSPECTOR_STANDING["stands"], "inspector": INSPECTOR_STANDING}
    display(pd.DataFrame(INSPECTOR_STANDING["layers"]).groupby("layer")["identical"].agg(["count", "sum"]) if INSPECTOR_STANDING["layers"] else pd.DataFrame([{"layers": 0}]))
    print(f"[INSPECTOR standing] read={LOOKDEV_SUMMARY} sha256={INSPECTOR_STANDING['read_sha256'][:16]} judged={INSPECTOR_STANDING['judged']} failing={len(INSPECTOR_STANDING['judged_failing'])} runs={len(INSPECTOR_STANDING['runs'])} "
          f"layers_matched={INSPECTOR_STANDING['layers_matched']} spp={INSPECTOR_STANDING['spp']} min_spp={INSPECTOR_MIN_SPP} decision={INSPECTOR_DECISION or 'none'} stands={INSPECTOR_STANDING['stands']} problems={'; '.join(INSPECTOR_STANDING['problems']) or 'none'}", flush=True)
else:
    reviewed = json.loads(LOOKDEV_SUMMARY.read_text(encoding="utf-8"))
    reviewed_root = Path(reviewed.get("candidate", "")).name
    LOOKDEV_CARRIED: dict | None = None
    if reviewed_root != ROOT.name:
        # a derivation that edits no layer keeps the source's look, so the source's approved review stands when the root bytes are the source's too
        derivation_path = PACKAGE / "DERIVATION.json"
        derivation = json.loads(derivation_path.read_text(encoding="utf-8")) if derivation_path.is_file() else {}
        source_root = Path(str(derivation.get("source_version", ""))) / f"{derivation.get('derived_from', '')}.usda"
        carry_problems = [message for failed, message in (
            (not derivation, f"{derivation_path.name} is absent"),
            (derivation.get("derived_from") != Path(reviewed_root).stem, f"the package derives from {derivation.get('derived_from')}, not the reviewed {Path(reviewed_root).stem}"),
            (derivation.get("correction") not in LOOKDEV_CARRY_CORRECTIONS, f"its correction {derivation.get('correction')} is none of {LOOKDEV_CARRY_CORRECTIONS}"),
            (not source_root.is_file(), f"the source root {source_root} is absent"),
            (source_root.is_file() and run.sha256_file(source_root) != run.sha256_file(ROOT), f"the root {ROOT.name} differs in bytes from the source root {source_root}"),
        ) if failed]
        if carry_problems:
            # a review that does not carry blocks GATE-08 alone, as a missing one does, so every other gate is still judged
            LOOKDEV_BLOCKER = f"the look-dev review {LOOKDEV_SUMMARY} reviewed {reviewed.get('candidate')}, not this package's root {ROOT.name}, and it does not carry: {'; '.join(carry_problems)}"
            report.blocked("LOOKDEV STANDING", "review_does_not_carry", detail=LOOKDEV_BLOCKER)
        else:
            LOOKDEV_CARRIED = {"reviewed_root": reviewed_root, "derived_from": derivation["derived_from"], "correction": derivation["correction"], "source_root": str(source_root), "root_sha256": run.sha256_file(ROOT)}
            print(f"[LOOKDEV carried] review of {reviewed_root} stands for {ROOT.name}: derivation {derivation['correction']} from {derivation['derived_from']}, root sha256 {LOOKDEV_CARRIED['root_sha256'][:16]} equal to {source_root}", flush=True)
    if not LOOKDEV_BLOCKER:
        LOOKDEV_STANDING = lookdev.review_standing(LOOKDEV_SUMMARY, PACKAGE / "layers", generated=set(), approved_run=str(LOOKDEV_APPROVED_RUN), require_automated=False)
        LOOKDEV_STANDING["carried_from"] = LOOKDEV_CARRIED
        display(pd.DataFrame(LOOKDEV_STANDING["layers"]))
        display(pd.DataFrame([{k: LOOKDEV_STANDING[k] for k in ("run_id", "green", "failed_criteria", "layers_matched", "approved_run", "approved", "optical_min_share", "stands")}]).T.rename(columns={0: "value"}))
LOOKDEV_STANDS = bool(LOOKDEV_STANDING.get("stands"))
stage.done("MEASURED" if not LOOKDEV_BLOCKER else "BLOCKED", stands=LOOKDEV_STANDS, run=LOOKDEV_STANDING.get("run_id", "none"), layers_matched=(INSPECTOR_STANDING or LOOKDEV_STANDING).get("layers_matched"), approved=LOOKDEV_STANDING.get("approved"), inspector_decision=INSPECTOR_DECISION or "none", blocker=LOOKDEV_BLOCKER or "none")

# %% [markdown]
# ## 14. Golden-Set Regression
#
# ### 14.1 Staging The Golden Set Of The Superseded Release
#
# GATE-10 compares the package with the golden set of the release it supersedes. A reissue supersedes a version whose golden set may not be published yet, so the golden set is staged into this run from its run of record with the same `tools/package_golden_set.py` that packages it for publication; the staged copy is evidence inside this run and is never published from here.

# %%
# stage the golden set from its run of record into this run
TEL.set_phase("golden_staging")
stage = report.start("GOLDEN STAGING", run=GOLDEN_RUN_TEXT or "none", job=GOLDEN_RUN_JOB or "none", commit=GOLDEN_RUN_COMMIT[:12] or "none", blocked=bool(RENDER_BLOCKER))
GOLDEN_DIR = RUN.dir("golden") / "staged"
GOLDEN_INDEX: dict = {}
GOLDEN_GATE_BLOCKER = RENDER_BLOCKER or ("" if "GATE-10" in RENDER_SET else f"GATE-10 is outside this run's render set {RENDER_SET}") or ("" if GOLDEN_RUN_TEXT else f"no golden set of the release {ROOT.stem} supersedes is named (REGATE_GOLDEN_RUN)")
if not GOLDEN_GATE_BLOCKER:
    golden_run = Path(GOLDEN_RUN_TEXT)
    if "current" in golden_run.parts:
        raise ValueError(f"REGATE_GOLDEN_RUN names a current pointer ({golden_run}); a gate verdict is pinned to the run it was judged against")
    if not re.fullmatch(r"[0-9a-f]{40}", GOLDEN_RUN_COMMIT):
        raise ValueError(f"REGATE_GOLDEN_COMMIT must be the full commit the golden set ran, got {GOLDEN_RUN_COMMIT!r}")
    # a sealed run sits at <record>/attempt/outputs/runs/<run>; an unsealed one names the record it seals into
    GOLDEN_SEALED = golden_run.parents[2].name == "attempt" and str(golden_run).startswith(str(RECORDS))
    sealed = str(golden_run.parents[3]) if GOLDEN_SEALED else str(RECORDS / "render_fidelity_regression" / golden_run.parents[2].name)
    print(f"[golden staging] run={golden_run} sealed={GOLDEN_SEALED} record={sealed} job={GOLDEN_RUN_JOB} commit={GOLDEN_RUN_COMMIT[:12]}", flush=True)
    if GOLDEN_DIR.exists():
        shutil.rmtree(GOLDEN_DIR)
    packaged = subprocess.run([sys.executable, str(TEAM_ROOT / "tools" / "package_golden_set.py"), "--run", str(golden_run), "--sealed-record", sealed, "--job", str(GOLDEN_RUN_JOB), "--commit", GOLDEN_RUN_COMMIT,
                               "--deliverable", f"{TARGET}_golden_staged", "--version", "staged", "--out", str(GOLDEN_DIR)], capture_output=True, text=True, check=False)
    (RUN.dir("logs") / "golden_staging.log").write_text(packaged.stdout + packaged.stderr, encoding="utf-8")
    print(packaged.stdout.strip().splitlines()[-1] if packaged.stdout.strip() else "[golden staging] no output", flush=True)
    if packaged.returncode != 0:
        raise RuntimeError(f"package_golden_set.py exited {packaged.returncode} staging {golden_run}; see {RUN.dir('logs') / 'golden_staging.log'}")
    GOLDEN_INDEX = json.loads((GOLDEN_DIR / "golden_index.json").read_text(encoding="utf-8"))
    missing_presets = sorted(set(GOLDEN_INDEX["presets"]) - set(RELEASE_RENDER_META))
    if missing_presets:
        raise RuntimeError(f"the golden set's presets {missing_presets} are not among the package's presets {sorted(RELEASE_RENDER_META)}")
    display(pd.DataFrame([{"preset": p, "views": len(e["views"]), "exposure_time_s": e["exposure_time_s"], "golden": e["golden"], "thresholds": e["thresholds"]} for p, e in GOLDEN_INDEX["presets"].items()]))
    stage.done("MEASURED", presets=len(GOLDEN_INDEX["presets"]), release_stage=Path(GOLDEN_INDEX["release_stage"]).name, spp=GOLDEN_INDEX["spp"], px=f"{GOLDEN_INDEX['width']}x{GOLDEN_INDEX['height']}", fixture_preset=GOLDEN_INDEX["fixture_preset"], staged=str(GOLDEN_DIR))
else:
    report.blocked("GOLDEN STAGING", "golden_set_absent", detail=GOLDEN_GATE_BLOCKER)
    stage.done("BLOCKED", blocker=GOLDEN_GATE_BLOCKER)

# %% [markdown]
# ### 14.2 Rendering At The Golden Set's Capture Parameters & Judging
#
# Render every golden view in the golden set's own order from a fresh capture process, in a test as in a full run. The path tracer seeds each view from the frame counter its capture position gives it, and the golden set's floors come from repeats that shared that sequence, so a reordered or partial capture breaches the floors on an unchanged scene.

# %%
# render the package with the golden set's own views, exposure, samples and buffers, then judge it with the canary
TEL.set_phase("render_regression")
stage = report.start("GATE-10", golden=str(GOLDEN_DIR) if GOLDEN_INDEX else "none", annotation=GOLDEN_ANNOTATION or "none", blocked=bool(GOLDEN_GATE_BLOCKER))
GOLDEN_GATE: dict = {}
GOLDEN_GATE_REPORT = RUN.dir("reports") / "golden_gate" / "gate_report.json"
REGRESSION_DIR = RUN.dir("renders") / "regression"
if GOLDEN_GATE_BLOCKER:
    report.blocked("GATE-10", "golden_set_absent", detail=GOLDEN_GATE_BLOCKER)
    stage.done("BLOCKED", blocker=GOLDEN_GATE_BLOCKER)
else:
    # every golden view in the golden order, in a test too: each view's path-traced samples are seeded by its capture position, and the exposure probe needs the calibration view among them
    regression_requests = {}
    for preset, entry in GOLDEN_INDEX["presets"].items():
        calibration = RELEASE_RENDER_META[preset]["calibration"]
        regression_requests[preset] = {
            "name": f"regression_{preset}", "stage_path": ROOT, "views": json.loads((GOLDEN_DIR / entry["golden"] / "views.json").read_text(encoding="utf-8")),
            "out_dir": REGRESSION_DIR / preset, "log_path": RUN.dir("logs") / f"capture_regression_{preset}.log", "width": int(GOLDEN_INDEX["width"]), "height": int(GOLDEN_INDEX["height"]), "total_spp": int(GOLDEN_INDEX["spp"]),
            "knobs": capture_knobs(calibration), "calibration_view": calibration["calibration_view"], "exposure_mode": "fixed", "exposure_time_s": float(entry["exposure_time_s"]), "annotators": REGRESSION_ANNOTATORS,
            # the regression renders are this attempt's own: a later job of the same attempt finds the presets an interrupted one finished
            "timeout_s": RELEASE_RENDER_TIMEOUT_S, "cache": cache.Cache(WORKSPACE / "cache" / "regression", enabled=ARM_RESUME, link=True), "cache_family": KIT_CACHE_FAMILY, "extra_flags": ["--variant-prim", LIGHTING_VARIANT_PRIM, "--capture-order", GOLDEN_CAPTURE_ORDER],
            # the regression arm renders under the same declared settings as the glare arms, so a release series that sets the path tracer's cache judges GATE-10 at that setting too
            **({"launch_settings": LAUNCH_SETTINGS} if LAUNCH_SETTINGS else {}),
        }
        stage.step(preset=preset, views=len(regression_requests[preset]["views"]), exposure_time_s=entry["exposure_time_s"], spp=GOLDEN_INDEX["spp"], capture_order=GOLDEN_CAPTURE_ORDER, out=str(REGRESSION_DIR / preset))
    LANE.extend(len(regression_requests))
    LANE.phase("regression_renders")
    REGRESSION_RESULTS = renderstage.capture_many(regression_requests, workers=RELEASE_RENDER_WORKERS, on_result=lambda preset, result: lane_unit(f"regression/{preset}", result))
    for preset, result in REGRESSION_RESULTS.items():
        stage.step(request=preset, status=result.status, views=result.report.get("views", 0), elapsed_s=round(result.elapsed_s, 1))
    regression_failed = [preset for preset, result in REGRESSION_RESULTS.items() if not result.ok]
    if regression_failed:
        raise RuntimeError(f"GATE-10 regression captures did not complete for {regression_failed}; see {RUN.dir('logs')}/capture_regression_*.log")
    # a breaching preset is confirmed by a fresh candidate and a renewed golden in new launches after the breaching pair
    CONFIRM = golden_gate.confirmation_renderer(GOLDEN_DIR, regression_requests, REGRESSION_DIR, renderstage.capture_many)
    GOLDEN_GATE = golden_gate.gate(GOLDEN_DIR, REGRESSION_DIR, GOLDEN_GATE_REPORT.parent, annotation=GOLDEN_ANNOTATION or None, confirm=CONFIRM, accepted_labels=(TEAM_ROOT / GOLDEN_ACCEPTED_LABELS) if GOLDEN_ACCEPTED_LABELS else None)
    RUN.register(GOLDEN_GATE_REPORT, role="report")
    display(pd.DataFrame([{"preset": preset, **{k: v for k, v in row.items() if k != "report"}} for preset, row in GOLDEN_GATE["presets"].items()]))
    stage.done("MEASURED" if GOLDEN_GATE["passed"] else "FAILED", passed=GOLDEN_GATE["passed"], canary_refused=GOLDEN_GATE["canary"]["refused"], exposure_mismatch=",".join(GOLDEN_GATE["exposure_mismatch"]) or "none")
GOLDEN_GATE_PASSED = bool(GOLDEN_GATE.get("passed"))
print(f"[GATE-10] passed={GOLDEN_GATE_PASSED} golden_run={GOLDEN_RUN_TEXT or 'none'} presets={ {p: r['passed'] for p, r in GOLDEN_GATE.get('presets', {}).items()} } canary_refused={GOLDEN_GATE.get('canary', {}).get('refused')} blocker={GOLDEN_GATE_BLOCKER or 'none'} report={GOLDEN_GATE_REPORT}")

# %% [markdown]
# ### 14.3 Launch Settings Held
#
# Read the path tracer's result-cache setting back from every frame this run rendered, and refuse the run when a frame did not hold the setting the series declares in `REGATE_LAUNCH_SETTINGS` (protocol rev 9); under the image default nothing is declared and nothing is refused.

# %%
# every rendered frame's sidecar reads the result cache back as the re-gate launched it
stage = report.start("LAUNCH SETTINGS HELD", declared=regression.pt_cache_mode_of(LAUNCH_SETTINGS), renders=str(RUN.dir("renders")))
RENDERED_SIDECARS = sorted(p for p in RUN.dir("renders").rglob("*.sidecar.json") if not p.name.endswith(".png.sidecar.json"))
PT_CACHE_DRIFT = regression.pt_cache_drift(LAUNCH_SETTINGS, RENDERED_SIDECARS)
print(f"[LAUNCH SETTINGS] declared={regression.pt_cache_mode_of(LAUNCH_SETTINGS)} sidecars={len(RENDERED_SIDECARS)} drifted={len(PT_CACHE_DRIFT)} first={PT_CACHE_DRIFT[:3]}", flush=True)
if PT_CACHE_DRIFT:
    stage.done("FAILED", drifted=len(PT_CACHE_DRIFT))
    raise RuntimeError(f"{len(PT_CACHE_DRIFT)} rendered frames read the result cache back otherwise than REGATE_LAUNCH_SETTINGS declared ({regression.pt_cache_mode_of(LAUNCH_SETTINGS)}): {PT_CACHE_DRIFT[:5]}")
stage.done("MEASURED", sidecars=len(RENDERED_SIDECARS), declared=regression.pt_cache_mode_of(LAUNCH_SETTINGS))

# %% [markdown]
# ## 15. Acceptance & Close-Out
#
# ### 15.1 Acceptance
#
# One criterion per gate, on the release gate's bars. A gate this run could not judge is recorded as blocked with its reason, so the final-scene gate reads it as owed.

# %%
# record the acceptance criteria
TEL.set_phase("acceptance")
stage = report.start("ACCEPTANCE", gates=10, render_gates=RENDER_GATES)
ACCEPT.record("GATE-01", "The package root composes with no error inside the package and the published roots, binds every mesh, passes the frozen contract with every segment posable, and every validator finding is explained by the shipped allowlist", passed=COMPOSE_AT_BAR and SELF_CONTAINED and HIERARCHY_AT_BAR and VALIDATOR_AT_BAR, measured=f"composition_errors={len(COMPOSITION_ERRORS)} bound={BOUND}/{len(MESHES)} self_contained={SELF_CONTAINED} contract={VERDICT['checks'] - VERDICT['failures']}/{VERDICT['checks']} segments_posable={SEGMENTS_POSABLE}/{PRIMARY_MIRROR_SEGMENTS} validator_unexplained={SCORE['unexplained']}", evidence="reports/contract_verdict.json")
ACCEPT.record("GATE-02", "Every reference dimension is within tolerance of its expectation on the package root, and the frames document ships", passed=SCALE_AT_BAR and FRAMES_DOC.is_file(), measured=f"within_tolerance={int(SCALE['within_tolerance'].sum()) if len(SCALE) else 0}/{len(SCALE)} frames_doc={FRAMES_DOC.is_file()}", evidence="reports/scale_validation.csv")
ACCEPT.record("GATE-03", "The acceptance report is green on every dimension against the package as it ships", passed=bool(GATE["green"]), measured=f"green={GATE['green']} dimensions={GATE['dimensions_passing']}/{GATE['dimensions_total']}", evidence="reports/acceptance_report.json")
ACCEPT.record("GATE-04", "The package sits in the custody layout, matches the publisher's manifest byte for byte, passes the provenance check's manifest rows, names a full commit and a sealed run record, and ships the render floor of sidecars", passed=CUSTODY_AT_BAR, measured=f"layout={LAYOUT} publisher_mismatched={len(PUBLISHER_MISMATCHED)}/{len(PUBLISHER_ROWS)} manifest_rows_pass={MANIFEST_ROWS_PASS} commit_full={COMMIT_OK} run_record_sealed_root={RECORD_OK} sidecars={SIDECARS_SHIPPED}/{ACCEPTANCE_MIN_RENDERS}", evidence="reports/custody.json")
ACCEPT.record("GATE-05", "A labelled sample rendered on the package validates against the Benchmark schema and a scripted episode adapted from the Autonomous controller passes against the package root, while the mission-render guard rejects gallery fill, Sun variants, per-view exposure and a non-mission preset", passed=(DOWNSTREAM_RECORDED and SAMPLE_VALID and SAMPLE_POLICY_FIXTURES_PASS) if SAMPLE_RENDERED else None, measured=(f"frames={BENCHMARK_SAMPLE_FRAMES}/{CONSUMABILITY_SAMPLE_FRAMES} sample_valid={SAMPLE_VALID} policy_clean={SAMPLE_POLICY_CLEAN} broken_fixtures_rejected={MISSION_POLICY_FIXTURE_RESULTS} episodes={AUTONOMOUS_EPISODES} episodes_pass={EPISODE_PASS} executed_by={EXECUTED_BY}" if SAMPLE_RENDERED else f"unmeasured: {SAMPLE_BLOCKER or 'the sample did not render'}"), evidence=str(DOWNSTREAM_RECORDS))
ACCEPT.record("GATE-06", "Every frame is rendered from the package root, and its exposure-free glare ratio is consistent with the certified package rendered twice in this job at the same cameras and exposure under the configured estimator and tolerance, with that package's own repeat inside the same tolerance, or departs from it as the change the package declares against that baseline, naming this release and citing its decisions, measured while the repeat holds", passed=GLARE_RECORDED if render_rows else None, measured=(f"renders={len(render_rows)} estimator={RATIO.get('estimator')} log2_error={RATIO.get('log2_error')} worst_stratum={RATIO.get('worst_stratum')} tolerance_stops={GLARE_RATIO_TOL_STOPS} baseline={RATIO.get('baseline', {}).get('kind')} repeat_log2={(RATIO.get('repeat_noise') or {}).get('log2_error')} verdict_basis={RATIO.get('verdict_basis', 'estimator')} expected_change={({k: RATIO['expected_change'][k] for k in ('decision', 'accepted', 'measured_log2_shift')}) if RATIO.get('expected_change') else None} foreign_frames={len(RENDER_PROVENANCE.get('foreign', []))} within_tol={GLARE_CONSISTENT} verdict_gated={GLARE_VERDICT_GATED} reviewers={len(REVIEWERS)}" if render_rows else f"unmeasured: {GLARE_RENDER_BLOCKER or 'no package renders with masks'}"), evidence=str(GLARE_REVIEW_RECORD))
ASSEMBLY_WORST = ASSEMBLY_EDGES.loc[ASSEMBLY_EDGES["edge_max"].idxmax()] if len(ASSEMBLY_EDGES) else None
ACCEPT.record("GATE-07", "The assembly animation renders the observatory assembling class by class over the package to the package as it ships, every frame's active mesh count as predicted, the whole package inside every frame with no subject pixel on any frame edge, and encodes within one hold of its expected duration with its sidecar", passed=(ASSEMBLY_ENCODED and ASSEMBLY_FRAMED) if ASSEMBLY_RENDERED else None,
              measured=(f"frames={ASSEMBLY_FRAMES_RENDERED}/{len(ASSEMBLY_FRAME_NAMES)} framed={ASSEMBLY_FRAMED} worst_edge_share={float(ASSEMBLY_WORST['edge_max']):.4f} at {ASSEMBLY_WORST['frame']} camera_m={ASSEMBLY_CAMERA.get('distance_m', float('nan')):.2f} duration_s={ASSEMBLY_DURATION_S:.2f} encoded={ASSEMBLY_ENCODED} exposure_time_s={ASSEMBLY_EXPOSURE_S} drawn_repeats={';'.join(ASSEMBLY_DRAWN_REPEATS) or 'none'}" if ASSEMBLY_RENDERED and ASSEMBLY_WORST is not None else f"unmeasured: {ASSEMBLY_BLOCKER or 'the frames did not render'}"), evidence=f"{ASSEMBLY_SIDECAR}; {ASSEMBLY_EDGES_PATH}")
GATE08_MEASURED = (f"inspector_read={INSPECTOR_STANDING['read']} sha256={INSPECTOR_STANDING['read_sha256'][:16]} judged={INSPECTOR_STANDING['judged']} failing={len(INSPECTOR_STANDING['judged_failing'])} runs={len(INSPECTOR_STANDING['runs'])} layers_identical={sum(r['identical'] for r in INSPECTOR_STANDING['layers'])}/{len(INSPECTOR_STANDING['layers'])} spp={INSPECTOR_STANDING['spp']} min_spp={INSPECTOR_STANDING['min_spp']} decision={INSPECTOR_DECISION or 'none'} problems={'; '.join(INSPECTOR_STANDING['problems']) or 'none'}" if INSPECTOR_STANDING else None)
ACCEPT.record("GATE-08", "A green look-dev review of this package stands behind it (every look-dev criterion passed, every reviewed layer byte-identical to the package's, and the project team's approval naming the reviewed run), or, under a recorded decision, a filed decision on a full-sample read of its inspector frames with no judged frame failing, every run composed from the package's own bytes", passed=LOOKDEV_STANDS if not LOOKDEV_BLOCKER else None, measured=GATE08_MEASURED or (f"run={LOOKDEV_STANDING['run_id']} green={LOOKDEV_STANDING['green']} failed={','.join(LOOKDEV_STANDING['failed_criteria']) or 'none'} layers_identical={sum(r['identical'] for r in LOOKDEV_STANDING['layers'])}/{len(LOOKDEV_STANDING['layers'])} approved_run={LOOKDEV_STANDING['approved_run'] or 'none'}" if not LOOKDEV_BLOCKER else f"unmeasured: {LOOKDEV_BLOCKER}"), evidence=str(LOOKDEV_SUMMARY) if not LOOKDEV_BLOCKER else "none")
ACCEPT.record("GATE-09", "Every separately named check the package owes was judged and passed; a check is not owed only when the target has not published the input it reads", passed=bool(NAMED["green"]), measured=f"green={NAMED['green']} passing={NAMED['checks_passing']}/{NAMED['checks_total']} not_judged={','.join(NAMED['checks_not_judged']) or 'none'} skipped={','.join(NAMED.get('checks_skipped', [])) or 'none'}", evidence="checks/named_checks.json")
# each preset's outcome with its first launch and its confirmation, so a pass resting on the confirmation never reads as failed views beside PASS
GOLDEN_PRESET_COUNTS = golden_gate.preset_counts(GOLDEN_GATE.get("presets", {}))
ACCEPT.record("GATE-10", "The package, rendered with the golden set's own capture parameters, passes the regression check against the golden set of the release it supersedes, at each preset's frozen thresholds, a deliberate change only with an expected-change annotation it lands in, and the golden set's unannotated segment-tilt fixture is refused in the same run",
              passed=(GOLDEN_GATE_PASSED if GOLDEN_GATE else None), measured=(f"golden_run={GOLDEN_RUN_TEXT} presets={GOLDEN_PRESET_COUNTS} exposure_mismatch={','.join(GOLDEN_GATE['exposure_mismatch']) or 'none'} canary_refused={GOLDEN_GATE['canary']['refused']} annotation={GOLDEN_ANNOTATION or 'none'}" if GOLDEN_GATE else f"unmeasured: {GOLDEN_GATE_BLOCKER}"), evidence=str(GOLDEN_GATE_REPORT))
GATES = ACCEPT.frame()
RUN.write_text(RUN.dir("tables") / "gates.csv", GATES.to_csv(index=False), role="table")
display(GATES)
ACCEPTANCE_PATH = RUN.write_json(RUN.dir("reports") / "acceptance.json", ACCEPT.payload(), role="report")
# every gate's final verdict as a lane gate row: the ones known before any render again, and the rendered ones now; a gate recorded blocked is one the run could not judge
LANE.phase("acceptance")
for criterion in ACCEPT.payload()["criteria"]:
    lane_gate(criterion["id"], None if criterion["verdict"] == "BLOCKED" else criterion["verdict"] == "PASS", str(criterion["measured"]))
    stage.step(lane_gate=criterion["id"], verdict=criterion["verdict"], units_done=len(LANE_DONE))
stage.done("MEASURED", green=ACCEPT.green, counts=ACCEPT.counts, path=ACCEPTANCE_PATH)

# %% [markdown]
# ### 15.2 Acceptance At A Glance

# %%
# chart the verdict per gate beside the whole measurement that decided it, wrapped and never cut, at least the figure width floor wide
stage = report.start("ACCEPTANCE FIGURE", criteria=len(GATES), width_in=ACCEPT_FIGURE_WIDTH_IN, wrap_chars=ACCEPT_WRAP_CHARS, min_width_px=FIGURE_MIN_WIDTH_PX)
palette = {"PASS": figures.ACCENT, "FAIL": "#ff6b6b", "BLOCKED": "#e5c07b"}
wrapped = [textwrap.wrap(str(row["measured"]), width=ACCEPT_WRAP_CHARS, break_long_words=True, break_on_hyphens=False) or [""] for _, row in GATES.iterrows()]
for lines, (_, row) in zip(wrapped, GATES.iterrows(), strict=True):
    if "".join("".join(lines).split()) != "".join(str(row["measured"]).split()):
        raise RuntimeError(f"{row['id']}: the wrapped measurement does not carry the whole text; the figure would cut it")
heights = [len(lines) + 0.8 for lines in wrapped]
fig, ax = plt.subplots(figsize=(ACCEPT_FIGURE_WIDTH_IN, max(3.2, 0.19 * sum(heights) + 1.0)))
# the axes span the figure and full-width rules separate the gates, so the saved width holds whatever the text's length (the theme saves to the drawn extent)
fig.subplots_adjust(left=0.01, right=0.99, top=0.93, bottom=0.01)
top = 0.0
for lines, height, (_, row) in zip(wrapped, heights, GATES.iterrows(), strict=True):
    ax.add_patch(plt.Rectangle((0.0, top + 0.1), 0.115, height - 0.2, color=palette[row["verdict"]]))
    ax.text(0.0575, top + height / 2, f"{row['id']}\n{row['verdict']}", ha="center", va="center", fontsize=8, color="#e8e8e8" if row["verdict"] == "FAIL" else "#121212", fontweight="bold")
    for k, line in enumerate(lines):
        ax.text(0.125, top + 0.5 + k, line, ha="left", va="center", fontsize=7.5, family="monospace", color=figures.BODY_TEXT)
    top += height
    ax.plot([0.0, 1.0], [top, top], color=figures.GRID, linewidth=0.6)
ax.plot([0.0, 1.0], [0.0, 0.0], color=figures.GRID, linewidth=0.6)
ax.set_xlim(0.0, 1.0)
ax.set_ylim(top, 0.0)
ax.set_axis_off()
ax.set_title(f"{EXPERIMENT} on {ROOT.stem}, {ACCEPT.counts['PASS']} pass, {ACCEPT.counts['FAIL']} fail, {ACCEPT.counts['BLOCKED']} blocked; every measurement in full")
ACCEPTANCE_FIGURE = figures.publish(fig, RUN.dir("figures") / "acceptance.png", subject="verdict and the whole measurement for every release gate criterion judged on the package", sidecar={"run_id": RUN.run_id, "green": ACCEPT.green, "counts": ACCEPT.counts, "criteria": ACCEPT.payload()["criteria"], "wrap_chars": ACCEPT_WRAP_CHARS}, dpi=FIGURE_DPI)
acceptance_px = plt.imread(ACCEPTANCE_FIGURE).shape[1]
if acceptance_px < FIGURE_MIN_WIDTH_PX:
    raise RuntimeError(f"acceptance.png is {acceptance_px} px wide against the {FIGURE_MIN_WIDTH_PX} px figure width floor; raise ACCEPT_FIGURE_WIDTH_IN")
stage.done("MEASURED", green=ACCEPT.green, width_px=acceptance_px, lines=sum(len(lines) for lines in wrapped), **ACCEPT.counts)

# %% [markdown]
# ### 15.3 Compute, ECC & Close-Out
#
# Snapshot the card's ECC counters again, stop the sampler, plot what the run consumed by phase, and write the run summary. An uncorrected count that rose during the run voids its rendered evidence.

# %%
# snapshot ECC, plot compute and close the run
stage = report.start("CLOSE-OUT", render_gates=RENDER_GATES)
ECC_END = ecc_snapshot() if RENDER_GATES else {}
ECC_ROSE = bool(ECC_END) and int(ECC_END["ecc.errors.uncorrected.volatile.total"] or 0) > int(ECC_START["ecc.errors.uncorrected.volatile.total"] or 0)
if ECC_END:
    RUN.write_json(RUN.dir("reports") / "ecc_end.json", ECC_END, role="report")
    display(pd.DataFrame([ECC_START, ECC_END], index=["start", "end"]).T)
    LANE.gate("RG-ECC", measured=int(ECC_ROSE), bar="== 0", passed=not ECC_ROSE, n=len(LANE_DONE), detail=f"uncorrected memory errors risen on the granted card since the job started: start={ECC_START['ecc.errors.uncorrected.volatile.total']} end={ECC_END['ecc.errors.uncorrected.volatile.total']}")
if ECC_ROSE:
    raise RuntimeError(f"the uncorrected ECC count on {ECC_END['uuid']} rose from {ECC_START['ecc.errors.uncorrected.volatile.total']} to {ECC_END['ecc.errors.uncorrected.volatile.total']} during the run; its rendered evidence is void, report the card to the system operator")
COMPUTE = TEL.stop()
COMPUTE_PARQUET = TEL.write(RUN.dir("reports") / "compute_samples.parquet")
RUN.register(COMPUTE_PARQUET, role="telemetry")
if COMPUTE.empty:
    print(f"[COMPUTE] no sample: the run completed inside one {TELEMETRY_INTERVAL_S:.0f} s interval")
else:
    fig = figures.compute_plot(COMPUTE, title=f"Compute usage across {EXPERIMENT} on {ROOT.stem}, {len(COMPUTE)} samples at {TELEMETRY_INTERVAL_S:.0f} s")
    # saved at the resolution VS-1's figure width floor asks of a figure, its layout and words as drawn (the six a request regates' were 1597 px)
    figures.publish(fig, RUN.dir("figures") / "compute_usage.png", subject="CPU, GPU utilisation and memory, RAM, disk and network across the re-gate by phase", sidecar={"run_id": RUN.run_id, "samples": len(COMPUTE), "ecc_start": ECC_START, "ecc_end": ECC_END}, dpi=FIGURE_DPI, width_min_px=FIGURE_MIN_WIDTH_PX)
ELAPSED_S = time.perf_counter() - NOTEBOOK_STARTED
SUMMARY_PATH = RUN.write_json(RUN.dir("reports") / "run_summary.json", {**RUN.identity(), "attempt": ATTEMPT["attempt_id"], "target": TARGET, "identity": IDENTITY, "render_gates": RENDER_GATES, "device": ECC_START.get("uuid"), "ecc_start": ECC_START, "ecc_end": ECC_END,
                                                                       "sample_valid": SAMPLE_VALID, "episodes_pass": EPISODE_PASS, "glare_consistent": GLARE_CONSISTENT, "glare_basis": RATIO.get("verdict_basis", "estimator"), "assembly_encoded": ASSEMBLY_ENCODED, "lookdev_stands": LOOKDEV_STANDS, "golden_gate_passed": GOLDEN_GATE_PASSED,
                                                                       "acceptance_green": ACCEPT.green, "acceptance_counts": ACCEPT.counts, "elapsed_s": round(ELAPSED_S, 1)}, role="report")
stage.done("MEASURED", green=ACCEPT.green, counts=ACCEPT.counts, ecc_rose=ECC_ROSE, samples=len(COMPUTE), summary=SUMMARY_PATH)
LANE.close()
print(f"[{EXPERIMENT} done] target={TARGET} root={ROOT.name} green={ACCEPT.green} counts={ACCEPT.counts} elapsed_s={ELAPSED_S:.1f} summary={SUMMARY_PATH}")
