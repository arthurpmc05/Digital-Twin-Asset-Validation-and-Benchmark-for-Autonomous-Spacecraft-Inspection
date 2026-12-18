# %% [markdown]
# # Damage Detection V2
#
# Inspector physics study, experiment `damage_detection_v2`, plan-item, plan-item and plan-item. The redesigned v3 inspector carries the thermal zoom thermal_zoom_sweep_v1 selected and flies to one fixed range from every mapped damage site; the published v2 inspector flies the same poses. Each site renders healthy and damaged with an identical camera, the fault pack's own rules decide whether the damage is visible in the visible band and whether it is confirmed in the thermal band, and the keep-or-drop target counts both. The sites, ranges, pose rule, conditions, scoring and target were fixed before rendering in `studies/inspector_physics/protocols/damage_detection_v2.md`.

# %% [markdown]
# ## Contents
#
# - [1. Setup & Provenance](#1-setup--provenance)
# - [2. Parameters](#2-parameters)
# - [3. Truth, Poses & Candidates](#3-truth-poses--candidates)
# - [4. Rendering](#4-rendering)
# - [5. Frames & Pairs](#5-frames--pairs)
# - [6. LWIR Channel](#6-lwir-channel)
# - [7. Counts & Target](#7-counts--target)
# - [8. Figures](#8-figures)
# - [9. Acceptance & Close-Out](#9-acceptance--close-out)

# %% [markdown]
# ## 1. Setup & Provenance
#
# ### 1.1 Imports & Environment
#
# The pinned kernel, the package harness, the capture library, the fault pack's observability and LWIR modules, and the inspector pose and exposure modules.

# %%
# imports
import dataclasses  # the zoom lens on the pack's LWIR camera configuration
import hashlib  # file digests
import json  # records and sidecars
import math  # angles
import os  # environment knobs and attempt binding
import platform  # runtime identity
import subprocess  # the aim candidate writer and the ECC query
import sys  # interpreter identity
import time  # wall-clock
from collections.abc import Callable  # the find draw loops' progress hooks
from pathlib import Path  # every path in this run

import numpy as np  # host arrays
import pandas as pd  # tables
import warp as wp  # NVIDIA Warp ray casting for the lines of sight
import yaml  # the contract and the inspector sheet
from IPython.display import display  # dataframe display
from pxr import Gf, Usd, UsdGeom  # composed stages, rotations and bounds

import dtlib  # package root
from dtlib import acceptance, allocation, cache, config, figures, lampfixture, lanerun, lwir_scene, perf, renderstage, report, run, telemetry  # harness
from observatory import (
    damage_figures,  # the experiment's figures, drawn from the run's own tables and frames
    damage_poses,  # truth check and site poses
    inspector_exposure,  # capture modes
)
from observatory import inspector_payload_v3 as payload  # the vehicle-sheet stage
from observatory import thermal_zoom_figures as tzf  # the wide-against-zoom thermal windows
from programs import anomaly_visibility  # the fault pack's observability rule
from dtlib import sealed_captures  # launches read from a sealed record after checking every file (protocol section 13)
from dtlib import lwir_sensor  # the LWIR chain's seeded noise the thermal find draws through
from dtlib import damage_find, decision_stats, sensor_model  # the final set's host ring, pose reference, paired launches, noise-only find, controls and detection target (protocol sections 11, 14, 15 and 16)
from dtlib import damage_exposure  # the lit views' exposure provenance and the exposure offset scoped by preset and distance

try:
    import cupy as cp  # device arrays for the pair measurements
except ImportError:
    cp = None

NOTEBOOK_STARTED = time.perf_counter()
EXPERIMENT = "damage_detection_v2"
STUDY = "inspector_physics"
TEAM_ROOT = Path(dtlib.__file__).resolve().parents[2]
# every figure is drawn on the project ground, which figures.publish refuses to miss, whatever cells ran before it
THEME = figures.use_project_theme()
report.defined("ENV", theme_background=THEME["background"], experiment=EXPERIMENT, study=STUDY, python=platform.python_version(), executable=sys.executable, numpy=np.__version__, pandas=pd.__version__, cupy=(cp.__version__ if cp else "absent"), warp=wp.config.version, team_root=TEAM_ROOT)

# %% [markdown]
# ### 1.2 Allocation & Memory Integrity
#
# The captures run as container steps inside this allocation and every pair measurement runs on the same granted device. The card's ECC state is read now and again at the close-out; a rise in its uncorrected count would void the run.

# %%
# read the granted allocation and the card's ECC state
GRANTED = allocation.detect()
display(pd.DataFrame([{"job_id": GRANTED.job_id or "absent", "source": GRANTED.source, "shards": GRANTED.shards, "budget_mib": GRANTED.budget_mib, "cpus": GRANTED.cpus, "device_uuid": (GRANTED.device_uuids[0] if GRANTED.device_uuids else "absent")}]).T.rename(columns={0: "value"}))
if not (GRANTED.in_allocation and GRANTED.device_uuids):
    raise RuntimeError(f"no granted device (in_allocation={GRANTED.in_allocation}); run inside a shard grant")
if cp is None:
    raise RuntimeError("cupy is absent from this kernel; the pair measurements of this run belong on the granted device")
ECC_FIELDS = ("uuid", "ecc.mode.current", "ecc.errors.corrected.volatile.total", "ecc.errors.uncorrected.volatile.total", "remapped_rows.uncorrectable", "remapped_rows.pending", "remapped_rows.failure")


def ecc_snapshot(label: str) -> dict:
    """The granted card's ECC mode, volatile error counts and row-remap state, read from nvidia-smi inside the grant."""
    out = subprocess.run(["nvidia-smi", f"--query-gpu={','.join(ECC_FIELDS)}", "--format=csv,noheader"], capture_output=True, text=True, check=True).stdout.strip().splitlines()
    rows = [dict(zip(ECC_FIELDS, [v.strip() for v in line.split(",")], strict=True)) for line in out]
    mine = [r for r in rows if r["uuid"] == GRANTED.device_uuids[0]]
    if len(mine) != 1:
        raise RuntimeError(f"ECC query saw {[r['uuid'] for r in rows]}, not the granted card {GRANTED.device_uuids[0]}")
    return {"label": label, "utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), **mine[0]}


ECC_START = ecc_snapshot("start")
display(pd.DataFrame([ECC_START]))
if ECC_START["remapped_rows.pending"] not in ("No", "[N/A]"):
    raise RuntimeError(f"the granted card has a pending row remap ({ECC_START}); a card reset is needed before a run of record")
report.defined("ALLOC", in_allocation=GRANTED.in_allocation, budget_mib=GRANTED.budget_mib, device=GRANTED.device_uuids[0], ecc_mode=ECC_START["ecc.mode.current"], uncorrected=ECC_START["ecc.errors.uncorrected.volatile.total"])

# %% [markdown]
# ### 1.3 Attempt Binding & Seed
#
# The run binds to the attempt allocated for this experiment and seeds every library from the project seed.

# %%
# bind the run to its allocated attempt
ATTEMPT_ROOT = Path(os.environ["DT_ATTEMPT_ROOT"])
ATTEMPT = json.loads((ATTEMPT_ROOT / "attempt.json").read_text(encoding="utf-8"))
if ATTEMPT["experiment"] != EXPERIMENT:
    raise ValueError(f"attempt {ATTEMPT['attempt_id']} was allocated for {ATTEMPT['experiment']}, not {EXPERIMENT}")
WORKSPACE = ATTEMPT_ROOT / "outputs"
WORKSPACE.mkdir(parents=True, exist_ok=True)
SEEDED = run.seed_everything()
cp.random.seed(run.PROJECT_SEED)
GIT = run.git_identity(TEAM_ROOT)
report.defined("ATTEMPT", attempt=ATTEMPT["attempt_id"], protocol_sha256=ATTEMPT["protocol_sha256"][:16], seed=run.PROJECT_SEED, code_commit=GIT["commit"][:12], worktree=GIT["state"])

# %% [markdown]
# ### 1.4 Telemetry
#
# Compute sampling starts here and runs to the close-out cell.

# %%
# start the compute sampler bound to the granted device
SAMPLER = telemetry.Sampler(interval_s=float(os.environ.get("DT_TELEMETRY_INTERVAL_S", "5")), device_uuid=GRANTED.device_uuids[0]).start()
SAMPLER.set_phase("setup")
print(f"[TELEMETRY start] interval_s={SAMPLER.interval_s} device={SAMPLER.device_uuid} phase=setup")

# %% [markdown]
# ## 2. Parameters
#
# Every input and tunable, frozen before anything renders.

# %%
# resolve and freeze the configuration
BASE_LAYERS = [TEAM_ROOT / "config" / "common" / "pipeline.yaml", TEAM_ROOT / "config" / "experiments" / f"{EXPERIMENT}.yaml"]
PROFILE_NOTE = "a named profile layered over the experiment from config/experiments/damage_detection_v2_profiles/<name>.yaml; empty runs the experiment layer alone"
PROFILE = config.Registry(EXPERIMENT, BASE_LAYERS)("DD_PROFILE", "", note=PROFILE_NOTE)
PROFILE_LAYER = TEAM_ROOT / "config" / "experiments" / f"{EXPERIMENT}_profiles" / f"{PROFILE}.yaml" if PROFILE else None
if PROFILE_LAYER is not None and not PROFILE_LAYER.is_file():
    raise FileNotFoundError(f"DD_PROFILE names {PROFILE!r}, and {PROFILE_LAYER} does not exist")
K = config.Registry(EXPERIMENT, [*BASE_LAYERS, *([PROFILE_LAYER] if PROFILE_LAYER else [])])
K("DD_PROFILE", "", note=PROFILE_NOTE)
print(f"[PARAMS profile] profile={PROFILE or 'none'} layers={[p.name for p in K.config_paths]}")
RUN_MODE = K.run_mode
MISSION_SCENE = Path(K("DD_MISSION_SCENE", "${DT_ASSETS}/mission_scene/versions/v3/mission_scene_v3.usda"))
V2_ENGINEERING = Path(K("DD_V2_ENGINEERING", "${DT_ASSETS}/inspector_microsat/versions/v2/engineering.json"))
V2_DESIGN = Path(K("DD_V2_DESIGN", "${DT_ASSETS}/inspector_microsat/versions/v2/design/inspector_design_v2.json"))
V2_ASSET = Path(K("DD_V2_ASSET", "${DT_ASSETS}/inspector_microsat/versions/v2/inspector_microsat_v2.usd"))
V3_ENGINEERING_PATH = Path(K("DD_V3_ENGINEERING", "", note="the v3 vehicle's engineering record (protocol section 12)"))
V3_ASSET = Path(K("DD_V3_ASSET", "", note="the inspector asset whose /World/VeritasH the v3 candidate references (protocol section 12)"))
V3_SHEET = Path(K("DD_V3_SHEET", "", note="the spec sheet the thermal chain reads (protocol section 12)"))
LAUNCH_FILTER = [s for s in K("DD_LAUNCHES", "", note="launches this pass renders; a non-empty list makes it a capture-only pass that stops after the capture (protocol section 12)").split(",") if s]
POSES_REFERENCE = K("DD_POSES_REFERENCE", "", note="a poses.csv every computed pose must equal row for row (protocol section 12)")
THERMAL_REFERENCE = K("DD_THERMAL_REFERENCE", "", note="a tables folder whose lwir_verdicts.csv and zoom_verdicts.csv the recomputed thermal verdicts must equal (protocol section 12)")
V2_SOURCE = K("DD_V2_SOURCE", "", note="a sealed record's attempt root whose launches this run reads instead of rendering them (protocol section 13)")
V2_SOURCE_RUN = K("DD_V2_SOURCE_RUN", "", note="the run folder of that record whose renders are read (protocol section 13)")
V2_SOURCE_LAUNCHES = [s for s in K("DD_V2_SOURCE_LAUNCHES", "v2_damaged_site,v2_healthy_site,v2_damaged_survey,v2_healthy_survey", note="the launches read from the record (protocol section 13)").split(",") if s]
V2_SOURCE_PRIVATE_ROOT = K("DD_V2_SOURCE_PRIVATE_ROOT", "", note="the private attempt root the record's seal rewrote to its record path, reversed before each JSON file is checked (protocol section 13)")
SELECTION_PATH = Path(K("DD_SELECTION", ""))
FAULT_SCENE = Path(K("DD_FAULT_SCENE", "${DT_ASSETS}/jwst_anomaly_scenes/versions/v3/combined/combined_full"))
DAMAGE_LABELS = Path(K("DD_DAMAGE_LABELS", "${DT_ASSETS}/jwst_anomaly_scenes/versions/v3/labels/damage_labels.csv"))
PACK_REPRODUCE = Path(K("DD_PACK_REPRODUCE", "${DT_ASSETS}/jwst_anomaly_scenes/versions/v3/REPRODUCE.json"))
COMBINED_CONFIG = TEAM_ROOT / K("DD_PACK_COMBINED_CONFIG", "config/targets/jwst/anomaly_scene_combined_v1.yaml")
THERMAL_CONFIG = TEAM_ROOT / K("DD_THERMAL_CONFIG", "config/thermal/sunshield_thermal_v1.yaml")
CONTRACT_PATH = TEAM_ROOT / K("DD_CONTRACT", "interface/v2/label_zone_contract_v1.yaml")
SURVEY_POSES = Path(K("DD_SURVEY_POSES", ""))
SCENARIO = {"healthy": K("DD_SCENARIO_HEALTHY", "dd_healthy"), "damaged": K("DD_SCENARIO_DAMAGED", "dd_damaged")}
CONTROL_SIZE_M = K("DD_CONTROL_SIZE_M", 1e-5, float, units="m")
SWEEP_SELECTION = Path(K("DD_SWEEP_SELECTION", ""))
ZOOM_MOUNT = K("DD_ZOOM_MOUNT", "ZoomLWIR")
ZOOM_HALF_WIDTH_M = K("DD_ZOOM_WINDOW_HALF_WIDTH_M", 0.1, float, units="m")
ZOOM_WINDOW_SITES = [k for k in K("DD_ZOOM_WINDOW_SITES", "A0509,A0513,A0514,A0515,A0512,A0516,A0519").split(",") if k]
ZOOM_WINDOW_ROWS = K("DD_ZOOM_WINDOW_ROWS", 4, int, units="rows")
SHADOW_PRESET = K("DD_SHADOW_PRESET", "sunshield_backlit")
SHADOW_FAMILIES = K("DD_SHADOW_FAMILIES", "micrometeoroid_crater").split(",")
AZIMUTH_STEP_DEG = K("DD_AZIMUTH_STEP_DEG", 15.0, float, units="deg")
MIN_OFF_SPECULAR_DEG = K("DD_MIN_OFF_SPECULAR_DEG", 6.0, float, units="deg")
LOS_TOLERANCE_M = K("DD_LOS_TOLERANCE_M", 0.05, float, units="m")
LOS_IGNORE = tuple(c for c in K("DD_LOS_IGNORE", "approach_corridor,keep_out_shell,standoff_shell,mirror_survey_zone,sunshield_survey_zone,inspector_body").split(",") if c)
TARGET_GAIN = K("DD_TARGET_GAIN", 1, int, units="sites")
NAV_MOUNT = K("DD_NAV_MOUNT", "PortNavigation")
TELE_MOUNT = K("DD_TELE_MOUNT", "PortTelephoto")
LWIR_MOUNT = K("DD_LWIR_MOUNT", "LowerLWIR")
SUN_PRIM = K("DD_SUN_PRIM", "/World/Environment/Sun")
INSPECTOR_ROOT = K("DD_INSPECTOR_ROOT", "/World/Inspector")
RESOLUTION_SCALE = K("DD_RESOLUTION_SCALE", 1.0, float)
TOTAL_SPP = K("DD_TOTAL_SPP", 128, int, units="samples")
SPP_PER_ITERATION = K("DD_SPP_PER_ITERATION", 128, int, units="samples")
HDR_STEP_STOPS = K("DD_HDR_STEP_STOPS", 2.0, float, units="stops")
ANNOTATORS = K("DD_ANNOTATORS", "rgb,distance_to_camera,semantic_segmentation,instance_id_segmentation")
CAPTURE_WORKERS = K("DD_CAPTURE_WORKERS", 1, int, units="workers")
LAUNCH_CHUNK_VIEWS = K("DD_LAUNCH_CHUNK_VIEWS", 0, int, units="views", note="the most views one Kit launch renders; 0 renders every view of a candidate, state and distance in one launch. A positive count splits a launch into consecutive launches whose finished parts an interrupted run keeps; views, samples and exposures are unchanged")
REQUIRED_MIB = K("DD_REQUIRED_MIB", 9000, int, units="MiB")
CAPTURE_TIMEOUT_S = K("DD_CAPTURE_TIMEOUT_S", 14400.0, float, units="s")
LIT_EXPOSURE_SOURCE = K("DD_LIT_EXPOSURE_SOURCE", "", note="what a lamps-on or spots-on view names as its exposure's source: empty names none, and main's capture refuses the view under an rgb frame of record; controller names the capture setting the view takes")
FRAME_CLIPPED_MAX = K("DD_FRAME_CLIPPED_MAX", 0.02, float, units="share", note="clipped share above which the capture refuses an inspector-lit rgb frame, passed to this notebook's launches as --frame-clipped-max; 0.02 is main's guard, lifted only by the 21be74 reproduction profile")
EXPOSURE_OFFSET_STOPS = K("DD_EXPOSURE_OFFSET_STOPS", "", note="comma-separated preset:distance=stops entries moving the exposure of those site views alone; empty moves none")
CACHE_ENABLED = K("DD_CACHE_ENABLED", True, config.as_bool)
CROP_WIDTH_M = K("DD_CROP_WIDTH_M", 0.06, float, units="m")
SHADOW_CROP_WIDTH_M = K("DD_SHADOW_CROP_WIDTH_M", 0.03, float, units="m")
CROP_SIZE_MARGIN = K("DD_CROP_SIZE_MARGIN", 1.4, float, units="ratio")
FIELD_FAMILIES = [f.strip() for f in K("DD_FIELD_FAMILIES", "film_perforation,membrane_or_panel_tear,micrometeoroid_crater").split(",") if f.strip()]
POSE_OUTLINE_SAMPLES = K("DD_POSE_OUTLINE_SAMPLES", 60000, int, units="triangles")
SHEET_FOCAL_MM = K("DD_SHEET_FOCAL_MM", 35.0, float, units="mm")
SHEET_FILL = K("DD_SHEET_FILL", 1.15, float)
SHEET_AZIMUTH_DEG = K("DD_SHEET_AZIMUTH_DEG", 35.0, float, units="deg")
SHEET_ELEVATION_DEG = K("DD_SHEET_ELEVATION_DEG", 20.0, float, units="deg")
SHEET_FILL_FRACTION = K("DD_SHEET_FILL_FRACTION", 0.03, float, units="fraction")
SHEET_SUN_UP_DEG = K("DD_SHEET_SUN_UP_DEG", 25.0, float, units="deg")
SHEET_SUN_SIDE_DEG = K("DD_SHEET_SUN_SIDE_DEG", 20.0, float, units="deg")
FIGURE_DPI = K("DD_FIGURE_DPI", 150, int, units="dpi")
TEST_SITES = [s for s in K("DD_TEST_SITES", "A0503,A0510").split(",") if s]
EXPOSURE_TONEMAP_OP = K("EXPOSURE_TONEMAP_OP", 1, int)
EXPOSURE_FILM_ISO = K("EXPOSURE_FILM_ISO", 100.0, float, units="ISO")
EXPOSURE_F_NUMBER = K("EXPOSURE_F_NUMBER", 5.0, float)
EXPOSURE_RESPONSIVITY = K("EXPOSURE_RESPONSIVITY", 1.0, float)
EXPOSURE_SRGB_TO_GAMMA = K("EXPOSURE_SRGB_TO_GAMMA", True, config.as_bool)
EXPOSURE_LADDER = K("EXPOSURE_LADDER", "2.0,2e-9,1")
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
HR_RULE = K("DD_HR_RULE", True, config.as_bool, note="protocol section 11's host ring in force in every pair's scoring from the start (section 15)")
HR_FOOTPRINTS = dict(item.split(":", 1) for item in K("DD_HR_FOOTPRINTS", "micrometeoroid_crater:coating_loss,film_perforation:hole,membrane_or_panel_tear:opening", config.as_str_list, note="the combined.twin_host footprint each family's mask measures (section 11)"))
POSE_PASS = K("DD_POSE_PASS", False, config.as_bool, note="the first pass: compute the pose table, copy it into the attempt's inputs and stop (section 15)")
POSES_REFERENCE_NAME = K("DD_POSES_REFERENCE_NAME", "poses_reference.csv", note="the name of the pose reference copy in the attempt's inputs (section 15)")
POSES_PRIOR = K("DD_POSES_PRIOR", "", note="a prior run's poses.csv read beside the computed poses as a finding, never a refusal (section 15)")
DAMAGE_LABELS_PRIOR = K("DD_DAMAGE_LABELS_PRIOR", "", note="the prior release's label table each differing pose's site row is read from (section 15)")
THERMAL_PRIOR = K("DD_THERMAL_PRIOR", "", note="a prior run's tables folder whose thermal verdicts are read beside this run's per site, never required equal (section 15)")
SITE_LAUNCHES = K("DD_SITE_LAUNCHES", 1, int, units="launches", note="concurrent launches each vehicle's paired site views split into by site, each site's pairs whole in one launch; set to the measured capture worker count (sections 14 and 15)")
CONTROL2 = K("DD_CONTROL2", True, config.as_bool, note="render each vehicle's healthy site views again in a separate launch for control 2 (section 14)")
FIND_ALPHA = K("DD_FIND_ALPHA", 0.05, float, note="one-sided level of the noise-only find, its Holm families and DD-07 (sections 14 and 15)")
FIND_DRAWS = K("DD_FIND_DRAWS", 9, int, units="pairs", note="draw pairs whose median is a statistic (section 14)")
NULL_DRAWS = K("DD_NULL_DRAWS", 9999, int, units="draws", note="null medians per site and condition (section 14)")
PLANT_POWER = K("DD_PLANT_POWER", 0.90, float, note="share of 99 seeded threshold-size plants a window must find (section 14); the plant reading is not implemented, so the census reports it as not read")
FIND_EXPOSURE_SCALE = K("DD_FIND_EXPOSURE_SCALE", 1.0, float, note="exposure scale of sensor_model.expose on the linear frame; HdrColor is the exposed frame at display full scale 1, rgb being its sRGB encoding")
FIND_CHUNK = K("DD_FIND_CHUNK", 512, int, units="draw pairs", note="draw pairs per device batch; it bounds memory and changes no draw, each seeded on its own")
FIND_BLOCK = K("DD_FIND_BLOCK", 512, int, units="draws", note="draws taken from one generator, a divisor of DD_FIND_CHUNK: each block's seed derives from the project seed, the site's global id, vehicle, condition, preset, distance, render attempt, draw kind and block index (protocol section 16, a recorded decision); 1 seeds every draw on its own")
C1_BLOCK = K("DD_C1_BLOCK", 4, int, units="draws", note="control 1's draws taken from one generator, a divisor of DD_C1_CHUNK, smaller than the find's since each draw covers a frame's tested pixels")
PLANTS = K("DD_PLANTS", 99, int, units="plants", note="seeded plants per window (section 14)")
PLANT_MAX_MULTIPLE = K("DD_PLANT_MAX_MULTIPLE", 8, int, units="thresholds", note="the largest multiple of a window's threshold tried when a threshold-size plant is found less often than DD_PLANT_POWER")
READ_BACK_EXTRA = [p for p in K("DD_READ_BACK_EXTRA", "/rtx/rendermode;/rtx/pathtracing/aa/op;/rtx/pathtracing/aa/filterRadius", note="renderer settings every capture reads back per view beside its contract's, the render mode and the path tracer's pixel filter; separated by semicolons").split(";") if p]
C1_AA_SETTING = K("DD_C1_AA_SETTING", "/rtx/pathtracing/aa/filterRadius", note="the renderer's pixel-filter radius each view reads back, A6's anti-aliasing radius")
FIND_SCOPE = [tuple(item.split(":", 1)) for item in K("DD_FIND_SCOPE", "site:family", config.as_str_list, note="distance and preset role cells the find reads: section 6's target cells")]
FIND_CRITERION = K("DD_FIND_CRITERION", "Q2-B1", note="the registered criterion of the detection target (section 14)")
FIND_PROGRESS_S = K("DD_FIND_PROGRESS_S", 300.0, float, units="s", note="the longest a find draw loop runs between progress lines in the job's progress log, inside the launcher's stall window")
FIND_ON = K("DD_FIND", True, config.as_bool, note="section 7.3, the noise-only find with its controls and the detection target, runs; off for a reproduction of a record made before it, whose DD-07 is then the record's own")
RENDER_ATTEMPT = K("DD_RENDER_ATTEMPT", "1", note="render attempt that enters every draw's global id, so a re-render is a new draw (section 14)")
C1_EDGE_PX = K("DD_C1_EDGE_PX", 8, int, units="px", note="A6's edge band: the footprint's dilation before the anti-aliasing radius (healthy_twin_residual_v1 A6)")
C1_AA_PX = K("DD_C1_AA_PX", "", note="an anti-aliasing radius in px that stands for the read-back one in a declared test; empty reads each pair's views at DD_C1_AA_SETTING")
C1_A6_M = K("DD_C1_A6_M", 10000, int, note="A6's m, fixed at 10^4")
C1_A6_ALPHA = K("DD_C1_A6_ALPHA", 0.05, float, note="A6's level of the consumer's control")
C1_A6_CAP = K("DD_C1_A6_CAP", 0.141, float, units="sigma", note="A6's cap on a view's margin")
C1_DRAWS = K("DD_C1_DRAWS", 9999, int, units="draws", note="whole-frame noise draws of control 1's frame reading (section 16)")
C1_CHUNK = K("DD_C1_CHUNK", 16, int, units="draws", note="control 1 draws per device batch")
C1_NO_SITE_RING_PX = K("DD_C1_NO_SITE_RING_PX", 1970, int, units="px", note="the tile area of a view with no ring: A6's crater ring, whose margin such a view takes")
CONFIG_HASH = K.freeze()
RUN = run.Run.open(EXPERIMENT, WORKSPACE / "runs", CONFIG_HASH, run_mode=RUN_MODE, subdirs=("figures", "tables", "stages", "renders", "pairs", "crops", "logs"), resolved_config_yaml=K.to_yaml())
ACCEPT = acceptance.Sheet(EXPERIMENT)
VISIBILITY_KNOBS = {k: v for k, v in os.environ.items() if k.startswith("G1_12S_")}
print(f"[PARAMS] mode={RUN_MODE} spp={TOTAL_SPP} scale={RESOLUTION_SCALE} denoiser={RENDER_DENOISER} nav={NAV_MOUNT} tele={TELE_MOUNT} lwir={LWIR_MOUNT} target_gain={TARGET_GAIN} control_size_m={CONTROL_SIZE_M} config_hash={CONFIG_HASH[:12]} run={RUN.run_id}")
print(f"[PARAMS rule] measure_pair knobs overridden in this environment: {VISIBILITY_KNOBS or 'none, the rule runs at its published defaults'} workers={CAPTURE_WORKERS} required_mib={REQUIRED_MIB} cache={CACHE_ENABLED}")

# %% [markdown]
# ## 3. Truth, Poses & Candidates
#
# ### 3.1 Inputs
#
# Every input file is hashed before use: the scene, both inspector records, the payload selection, the fault pack's truth, label table, views, presets and release record, the contract and the recorded survey poses.

# %%
# hash every input
SAMPLER.set_phase("inputs")
missing = [name for name, path in (("DD_V3_ENGINEERING", V3_ENGINEERING_PATH), ("DD_V3_ASSET", V3_ASSET), ("DD_V3_SHEET", V3_SHEET)) if not str(path) or not path.is_file()]
if missing:
    raise FileNotFoundError(f"the v3 vehicle inputs are unset or absent: {missing}")
SURVEY_MANIFEST = SURVEY_POSES.with_name(SURVEY_POSES.stem + ".manifest.json")
HEALTHY_ROOT, DAMAGED_ROOT = FAULT_SCENE / "healthy_scene.usda", FAULT_SCENE / "anomaly_scene_labeled.usda"
INPUT_FILES = [MISSION_SCENE, V2_ENGINEERING, V2_DESIGN, V2_ASSET, V3_ENGINEERING_PATH, V3_ASSET, V3_SHEET, SELECTION_PATH, SWEEP_SELECTION, HEALTHY_ROOT, DAMAGED_ROOT, FAULT_SCENE / "anomaly_scene.usda", FAULT_SCENE / "truth" / "simulator_truth.json",
               FAULT_SCENE / "views.json", FAULT_SCENE / "lighting_presets.json", DAMAGE_LABELS, PACK_REPRODUCE, COMBINED_CONFIG, THERMAL_CONFIG, CONTRACT_PATH, SURVEY_POSES, SURVEY_MANIFEST]
hash_stage = report.start("INPUTS", files=len(INPUT_FILES))
INPUTS = pd.DataFrame([{"file": str(p), "bytes": p.stat().st_size, "sha256": hashlib.sha256(p.read_bytes()).hexdigest()} for p in report.track(hash_stage, INPUT_FILES, total=len(INPUT_FILES))])
RUN.write_text(RUN.dir("tables") / "inputs.csv", INPUTS.to_csv(index=False), role="table")
hash_stage.done("MEASURED", files=len(INPUTS), bytes=int(INPUTS["bytes"].sum()))
display(INPUTS)

# %% [markdown]
# ### 3.2 Truth Check
#
# Every drawn truth record of the flagship scene is checked against its row of the pack's label table: position, size, family and anomaly prim. Sites below the control size are the negative controls.

# %%
# load and check the truth, then mark the controls
TRUTH_DOC = json.loads((FAULT_SCENE / "truth" / "simulator_truth.json").read_text(encoding="utf-8"))
TRUTH, TRUTH_CHECK = damage_poses.load_truth(FAULT_SCENE, DAMAGE_LABELS, position_tol_m=1e-9, size_rtol=1e-9)
TRUTH_CHECK["control"] = TRUTH_CHECK["characteristic_size_m"] < CONTROL_SIZE_M
# protocol section 15: the detection target's units are read from this release before any frame renders and must be the population its criterion registers
POPULATION = damage_find.population(TRUTH_CHECK, CONTROL_SIZE_M)
POPULATION_CHECK = damage_find.population_against(POPULATION, FIND_CRITERION)
print(f"[POPULATION] criterion={FIND_CRITERION} units={POPULATION['count']} controls={POPULATION['controls']} ids_sha256={POPULATION['ids_sha256'][:16]} registered={POPULATION_CHECK['registered_units']} {POPULATION_CHECK['registered_ids_sha256'][:16]} matches={POPULATION_CHECK['matches']}")
if FIND_ON and not POPULATION_CHECK["matches"] and RUN_MODE == "full":
    raise RuntimeError(f"the release's population ({POPULATION['count']} units, {POPULATION['ids_sha256']}) is not the one {FIND_CRITERION} registers ({POPULATION_CHECK['registered_units']}, {POPULATION_CHECK['registered_ids_sha256']}); protocol section 15 amends the entry before any frame renders")
if RUN_MODE == "test":
    TRUTH_CHECK = TRUTH_CHECK[TRUTH_CHECK["anomaly_key"].isin(TEST_SITES)].reset_index(drop=True)
SITES = TRUTH_CHECK["anomaly_key"].tolist()
RUN.write_text(RUN.dir("tables") / "truth_check.csv", TRUTH_CHECK.to_csv(index=False), role="table")
display(TRUTH_CHECK[["anomaly_key", "family_class", "characteristic_size_m", "control", "position_offset_m", "size_ratio", "matches"]])
print(f"[TRUTH] sites={len(SITES)} families={TRUTH_CHECK['family_class'].value_counts().to_dict()} controls={TRUTH_CHECK.loc[TRUTH_CHECK['control'], 'anomaly_key'].tolist()} worst_offset_m={TRUTH_CHECK['position_offset_m'].max():.3e}")

# %% [markdown]
# #### 3.2.1 Host Surface Of Each Site
#
# Section 11's host surface, the host mesh with the re-mesh the release's `combined.twin_host` lists for the footprint the mask measures, is built now so every pair scores with the host ring from the start (section 15).

# %%
# build each site's host surface from the release's twin-host record
print(f"[HOST before] sites={len(SITES)} rule_on={HR_RULE} footprints={HR_FOOTPRINTS}")
HOST_TRUTH, host_rows = {}, []
host_stage = report.start("HOST SURFACES", sites=len(SITES))
for key in report.track(host_stage, SITES, total=len(SITES)):
    HOST_TRUTH[key], row = damage_find.host_truth(TRUTH[key], HR_FOOTPRINTS, rule_on=HR_RULE)
    host_rows.append(row)
host_stage.done("MEASURED", sites=len(host_rows))
HOST_SURFACE = pd.DataFrame(host_rows)
RUN.write_text(RUN.dir("tables") / "host_surface.csv", HOST_SURFACE.to_csv(index=False), role="table")
display(HOST_SURFACE)
MIN_BAND_PX = int(os.environ.get("G1_12S_CONTRAST_MIN_BAND_PX", "64"))
print(f"[HOST] sites={len(HOST_SURFACE)} footprints={HOST_SURFACE['footprint'].value_counts().to_dict()} rules={HOST_SURFACE['rule'].unique().tolist()} min_band_px={MIN_BAND_PX}")

# %% [markdown]
# ### 3.3 Distances
#
# The survey ring is the recorded JWST survey range about the survey poses' own target centre; the site range is the common range from every site thermal_zoom_sweep_v1 selected; the keep-out shell is the contract's, about the contract's centre.

# %%
# read the two spheres and the keep-out shell
CONTRACT = yaml.safe_load(CONTRACT_PATH.read_text(encoding="utf-8"))["zones"]
CONTRACT_CENTRE = np.asarray(CONTRACT["centre_m"], dtype=float)
KEEP_OUT_M = float(CONTRACT["entries"]["keep_out_shell"]["radius_m"])
STANDOFF_M = float(CONTRACT["entries"]["standoff_shell"]["radius_m"])
RECORDED = pd.read_csv(SURVEY_POSES)
SURVEY_CENTRE = np.asarray(json.loads(SURVEY_MANIFEST.read_text(encoding="utf-8"))["target_centre"], dtype=float)
SURVEY_M = float(RECORDED["range_m"].mean())
SWEEP = json.loads(SWEEP_SELECTION.read_text(encoding="utf-8"))
SITE_RANGE_M = float(SWEEP["selected"]["range_m"])
DISTANCES = {"survey": {"centre": SURVEY_CENTRE, "radius_m": SURVEY_M, "source": f"mean range of {len(RECORDED)} recorded survey poses, {SURVEY_POSES.name}"},
             "site": {"centre": CONTRACT_CENTRE, "radius_m": SITE_RANGE_M, "source": f"thermal_zoom_sweep_v1 selection, {SWEEP_SELECTION}"}}
display(pd.DataFrame([{"distance": k, "radius_m": v["radius_m"], "centre": np.round(v["centre"], 4).tolist(), "source": v["source"]} for k, v in DISTANCES.items()]))
print(f"[DISTANCES] survey_m={SURVEY_M:.3f} (recorded min {RECORDED['range_m'].min():.3f}, max {RECORDED['range_m'].max():.3f}) site_range_m={SITE_RANGE_M:g} sweep_lens={SWEEP['selected']['lens']} keep_out_m={KEEP_OUT_M:.3f}")

# %% [markdown]
# ### 3.4 Lines Of Sight & Poses
#
# On the survey ring each site's pose lies where the pack's declared survey line of sight crosses the sphere; at the site range it lies at that range from the site along the same line; both are tilted off specular if needed. Every segment to a site is cast against the healthy scene's visible surface on the device with NVIDIA Warp, and rotated about the outward normal until clear.

# %%
# build the line-of-sight mesh and place every pose
SAMPLER.set_phase("poses")
wp.init()
if not wp.is_cuda_available():
    raise RuntimeError(f"Warp sees no CUDA device in this grant (CUDA_VISIBLE_DEVICES={os.environ.get('CUDA_VISIBLE_DEVICES')})")
WARP_DEVICE = "cuda:0"
PACK_VIEWS = {v["name"]: v for v in json.loads((FAULT_SCENE / "views.json").read_text(encoding="utf-8"))}
PRESETS = json.loads((FAULT_SCENE / "lighting_presets.json").read_text(encoding="utf-8"))["family_presets"]
los_stage = report.start("LINES OF SIGHT", sites=len(SITES), distances=len(DISTANCES), device=wp.get_device(WARP_DEVICE).name)
healthy_stage = Usd.Stage.Open(str(HEALTHY_ROOT))
LOS_MESH, LOS_TRIS, LOS_OWNERS, LOS_CLASSES = damage_poses.warp_mesh(healthy_stage, "/World", (), LOS_IGNORE, WARP_DEVICE)
los_stage.step(triangles=len(LOS_TRIS), classes=len(LOS_CLASSES))
pose_rows = []
for key in report.track(los_stage, SITES, total=len(SITES)):
    for dist, sphere in DISTANCES.items():
        rule = {"min_off_specular_rad": math.radians(MIN_OFF_SPECULAR_DEG), "azimuth_step_rad": math.radians(AZIMUTH_STEP_DEG), "tolerance_m": LOS_TOLERANCE_M, "device": WARP_DEVICE}
        if dist == "site":
            pose = damage_poses.range_pose(LOS_MESH, LOS_OWNERS, LOS_CLASSES, TRUTH[key], PACK_VIEWS[f"{key}_survey"]["position"], SITE_RANGE_M, CONTRACT_CENTRE, KEEP_OUT_M, **rule)
            if not pose["feasible"]:
                raise RuntimeError(f"{key}: no feasible pose at the {SITE_RANGE_M:g} m site range ({pose['clear_candidates']} clear, {pose['outside_keep_out_candidates']} outside the keep-out shell of {pose['candidates']})")
            pose = {**pose, "clear": True, "candidates_tried": pose["candidates"]}
        else:
            pose = damage_poses.site_pose(LOS_MESH, LOS_OWNERS, LOS_CLASSES, TRUTH[key], PACK_VIEWS[f"{key}_survey"]["position"], sphere["centre"], sphere["radius_m"], CONTRACT_CENTRE, KEEP_OUT_M, **rule)
        pose_rows.append({"pose": f"{key}__{dist}", "distance": dist, **pose})
LOS = pd.DataFrame(pose_rows)
RUN.write_text(RUN.dir("stages") / "line_of_sight.csv", LOS.to_csv(index=False), role="table")
los_stage.done("MEASURED", poses=len(LOS), clear=int(LOS["clear"].sum()), tilted=int((LOS["tilt_applied_deg"] > 0).sum()), rotated=int((LOS["azimuth_deg"] != 0).sum()), keep_out_min_m=round(float(LOS["keep_out_distance_m"].min()), 3))
display(LOS[["pose", "family_class", "range_to_site_m", "angle_to_normal_deg", "tilt_applied_deg", "azimuth_deg", "clear", "first_hit_class", "keep_out_distance_m"]].round(3))

# %% [markdown]
# #### 3.4.1 Pose Layout
#
# The poses around JWST from above and from the side, coloured by family, each joined to its site, with the keep-out shell and the survey ring; site-range poses sit at the same range from their own site.

# %%
# draw the poses, their lines of sight and the shells in two projections
print(f"[POSE FIGURE before] poses={len(LOS)} outline_triangles={min(len(LOS_TRIS), POSE_OUTLINE_SAMPLES)} of {len(LOS_TRIS)}")
outline = LOS_TRIS[np.random.default_rng(run.PROJECT_SEED).choice(len(LOS_TRIS), size=min(len(LOS_TRIS), POSE_OUTLINE_SAMPLES), replace=False)].mean(axis=1)
fig, side = damage_figures.pose_layout(LOS, outline, CONTRACT_CENTRE, {"keep-out shell": (KEEP_OUT_M, "#eb5757"), "survey ring": (SURVEY_M, "#8a8a8a")}, near="site", near_label=f"site-range pose, {SITE_RANGE_M:g} m from its site")
FIGURE_POSES = figures.publish(fig, RUN.dir("figures") / "pose_layout.png", subject="every inspector pose on the survey ring and at the site range joined to its damage site, from above and from the side", sidecar={"poses": LOS.drop(columns=["direction"]).to_dict(orient="records"), "keep_out_m": KEEP_OUT_M, "site_range_m": SITE_RANGE_M, "survey_m": SURVEY_M, **side}, dpi=FIGURE_DPI)
print(f"[POSE FIGURE] {FIGURE_POSES}")

# %% [markdown]
# ### 3.5 View Combinations
#
# Every site renders under its family preset; mirror craters also render under the shadow preset. The pose table the aim candidates read carries one row per site and distance.

# %%
# list the site, distance and preset combinations and write the pose table
combo_rows = []
combo_stage = report.start("COMBINATIONS", sites=len(SITES))
for key in report.track(combo_stage, SITES, total=len(SITES)):
    family = TRUTH[key]["family_class"]
    presets = [PRESETS[key]] + ([SHADOW_PRESET] if family in SHADOW_FAMILIES and PRESETS[key] != SHADOW_PRESET else [])
    for preset in presets:
        combo_rows.extend({"anomaly_key": key, "family_class": family, "preset": preset, "preset_role": "family" if preset == PRESETS[key] else "shadow", "distance": dist, "pose": f"{key}__{dist}"} for dist in DISTANCES)
COMBOS = pd.DataFrame(combo_rows)
combo_stage.done("MEASURED", combinations=len(COMBOS))
pose_table = LOS.assign(target="jwst", preset=LOS["anomaly_key"].map(PRESETS))
pose_table[["x_m", "y_m", "z_m"]] = pd.DataFrame(pose_table["position"].tolist(), index=pose_table.index)
pose_table[["look_x_m", "look_y_m", "look_z_m"]] = pd.DataFrame(pose_table["look_at"].tolist(), index=pose_table.index)
POSE_CSV = RUN.dir("stages") / "poses.csv"
pose_table[["target", "preset", "pose", "x_m", "y_m", "z_m", "look_x_m", "look_y_m", "look_z_m", "distance", "anomaly_key", "range_to_site_m"]].to_csv(POSE_CSV, index=False)
RUN.register(POSE_CSV, role="table")
display(COMBOS.groupby(["distance", "family_class", "preset_role"], as_index=False).size())
print(f"[COMBOS] combinations={len(COMBOS)} per_distance={len(COMBOS) // len(DISTANCES)} poses={len(pose_table)} pose_csv={POSE_CSV}")

# %% [markdown]
# #### 3.5.1 Pose Reference
#
# Protocol section 15: the first pass copies its pose table into the attempt's inputs and stops before any other pass is filed; every later pass names that copy and refuses unless its poses equal it row for row. A prior run's poses are read beside as a finding that never refuses, each differing pose with its site's label row in this release and in the prior one.

# %%
# write the pose reference on the first pass, or check this pass's poses against it, and read a prior run's poses beside
pose_rows = pd.read_csv(POSE_CSV, dtype=str)
print(f"[POSES before] pass={'pose reference' if POSE_PASS else 'checked'} poses={len(pose_rows)} reference={POSES_REFERENCE or 'none'} prior={POSES_PRIOR or 'none'} mode={RUN_MODE}")
if POSE_PASS:
    # only a full pass writes the reference of record; a test pass writes its own copy beside it so the two never meet
    made = damage_find.copy_pose_reference(POSE_CSV, ATTEMPT_ROOT / "inputs", POSES_REFERENCE_NAME if RUN_MODE == "full" else f"{Path(POSES_REFERENCE_NAME).stem}_{RUN_MODE}{Path(POSES_REFERENCE_NAME).suffix}")
    (WORKSPACE / f"pose_reference_{os.environ.get('SLURM_JOB_ID', 'local')}.json").write_text(json.dumps({**made, "run_id": RUN.run_id, "run_mode": RUN_MODE, "poses": len(pose_rows)}, indent=2) + "\n", encoding="utf-8")
    print(f"[POSES reference written] path={made['path']} sha256={made['sha256'][:16]} bytes={made['bytes']} state={made['state']}")
    raise SystemExit(f"pose reference pass complete: {made['path']}")
POSES_REFERENCE_PATH = (Path(POSES_REFERENCE) if Path(POSES_REFERENCE).is_absolute() else ATTEMPT_ROOT / POSES_REFERENCE) if POSES_REFERENCE else None
if RUN_MODE == "full" and (POSES_REFERENCE_PATH is None or not POSES_REFERENCE_PATH.is_file()):
    raise RuntimeError(f"a full pass names the pose reference the first pass copied into the attempt's inputs (DD_POSES_REFERENCE={POSES_REFERENCE or 'empty'}); protocol section 15 files no other pass before it")
if POSES_REFERENCE_PATH is not None and not POSES_REFERENCE_PATH.is_file():
    print(f"[POSES reference] {POSES_REFERENCE_PATH} is not written yet; a {RUN_MODE} pass checks against it only once the full pose pass has run")
    POSES_REFERENCE_PATH = None
POSE_CHECK = damage_find.pose_mismatch(pose_rows, pd.read_csv(POSES_REFERENCE_PATH, dtype=str), whole=RUN_MODE == "full") if POSES_REFERENCE_PATH else None
if POSE_CHECK is not None:
    print(f"[POSES reference] reference={POSES_REFERENCE_PATH} sha256={run.sha256_file(POSES_REFERENCE_PATH)[:16]} poses={POSE_CHECK['poses']} absent={len(POSE_CHECK['absent'])} differ={len(POSE_CHECK['differ'])} extra={len(POSE_CHECK['extra'])} same_set={POSE_CHECK['same_set']} ok={POSE_CHECK['ok']}")
    if not POSE_CHECK["ok"]:
        raise RuntimeError(f"computed poses differ from {POSES_REFERENCE_PATH}: absent={POSE_CHECK['absent'][:5]} differ={POSE_CHECK['differ'][:5]} extra={POSE_CHECK['extra'][:5]}")
POSE_FINDINGS = pd.DataFrame()
if POSES_PRIOR:
    POSE_FINDINGS = damage_find.pose_findings(pose_rows, pd.read_csv(POSES_PRIOR, dtype=str), pd.read_csv(DAMAGE_LABELS), pd.read_csv(DAMAGE_LABELS_PRIOR or DAMAGE_LABELS), FAULT_SCENE.name)
    RUN.write_text(RUN.dir("tables") / "pose_findings.csv", POSE_FINDINGS.to_csv(index=False), role="table")
    display(POSE_FINDINGS.head(20))
print(f"[POSES] checked={POSE_CHECK is not None} prior_findings={len(POSE_FINDINGS)} states={POSE_FINDINGS['state'].value_counts().to_dict() if len(POSE_FINDINGS) else {}}")

# %% [markdown]
# ### 3.6 Aim Candidates
#
# Both candidates sublayer the published mission scene and add the healthy and damaged roots as scenario variants on `/World`. The v2 candidate puts its navigation camera on each site; the v3 candidate references the v3 build and puts its port telephoto on the same site. Both are verified on the composed stage.

# %%
# write both aim candidates and read their receipts
SAMPLER.set_phase("candidates")
CANDIDATES, RECEIPTS = {}, {}
aim_stage = report.start("AIM", candidates=2, poses=len(pose_table))
scenario_args = ["--scenario", f"{SCENARIO['healthy']}={HEALTHY_ROOT}", "--scenario", f"{SCENARIO['damaged']}={DAMAGED_ROOT}"]
specs = {"v2": ["--engineering", str(V2_ENGINEERING), "--camera-mount", NAV_MOUNT], "v3": ["--engineering", str(V3_ENGINEERING_PATH), "--camera-mount", TELE_MOUNT, "--inspector-asset", str(V3_ASSET)]}
for name, extra in report.track(aim_stage, list(specs.items()), total=len(specs)):
    CANDIDATES[name] = RUN.dir("stages") / f"mission_scene_v3_{name}_candidate.usda"
    receipt_path = RUN.dir("stages") / f"aim_{name}_receipt.json"
    command = [sys.executable, str(TEAM_ROOT / "tools" / "observatory" / "mission_scene_aim_candidate.py"), "--mission-scene", str(MISSION_SCENE), *scenario_args, *extra, "--poses", str(POSE_CSV), "--out", str(CANDIDATES[name]), "--receipt", str(receipt_path)]
    completed = subprocess.run(command, capture_output=True, text=True, env={**os.environ, "PYTHONPATH": str(TEAM_ROOT / "src")}, check=False)
    print(f"[AIM {name}] {completed.stdout.strip().splitlines()[-1] if completed.stdout else ''}")
    if completed.returncode != 0:
        raise RuntimeError(f"aim candidate {name} refused: {completed.stderr.strip()[-2000:]}")
    RECEIPTS[name] = json.loads(receipt_path.read_text(encoding="utf-8"))
    RUN.register(CANDIDATES[name], role="usd")
    RUN.register(receipt_path, role="report")
aim_stage.done("MEASURED", worst_error_deg={k: v["worst_error_deg"] for k, v in RECEIPTS.items()}, spots=len(RECEIPTS["v3"]["spot_lights"]), scenarios=sorted(RECEIPTS["v3"]["scenarios"]))
POSE_OF = {name: {r["pose"]: r for r in RECEIPTS[name]["records"]} for name in RECEIPTS}
display(pd.DataFrame([{"candidate": k, "pose": r["pose"], "camera_error_deg": r["camera"]["boresight_error_deg"], "lamp_error_max_deg": max(lamp["error_deg"] for lamp in r["lamps"]), "range_m": r["camera"]["range_m"]} for k, v in RECEIPTS.items() for r in v["records"]]).head(12))

# %% [markdown]
# ### 3.7 Exposures
#
# The navigation daylight and shadow settings come from the v2 camera record and floodlight requirement; the telephoto's strobe exposure is the selected pulse at its widest aperture, its daylight-equivalent exposure the navigation daylight's exposure value at that aperture, and the bracket spans the two in equal steps no wider than the declared spacing.

# %%
# derive every capture setting and its equivalent time at the launch f-number
ENG_V2 = json.loads(V2_ENGINEERING.read_text(encoding="utf-8"))
ENG_V3 = json.loads(V3_ENGINEERING_PATH.read_text(encoding="utf-8"))
SELECTION = json.loads(SELECTION_PATH.read_text(encoding="utf-8"))
V3_CAMERAS = {c["name"]: c for c in ENG_V3["payload_v3"]["cameras"]}
TELE, LWIR_CAMERA = V3_CAMERAS[TELE_MOUNT], V3_CAMERAS[LWIR_MOUNT]
SUN_SOURCE = lampfixture.light_source(MISSION_SCENE, SUN_PRIM)
SUN_LUX = float(SUN_SOURCE["attributes"]["inputs:intensity"]["value"])
MODES = inspector_exposure.capture_modes(ENG_V2["camera"], json.loads(V2_DESIGN.read_text(encoding="utf-8")), SUN_LUX, hdr_step_stops=HDR_STEP_STOPS)
tele_f = float(TELE["f_number"])
tele_strobe_s = float(SELECTION["spot"]["pulse_s"])
tele_day_s = inspector_exposure.equivalent_time(MODES["daylight"]["exposure_s"], MODES["daylight"]["f_number"], tele_f)
span = np.log2(tele_strobe_s / tele_day_s)
steps = max(1, int(np.ceil(span / HDR_STEP_STOPS)))
BRACKET = [tele_day_s * 2.0 ** (span * k / steps) for k in range(steps + 1)]
SETTINGS = {"nav_daylight": (MODES["daylight"]["exposure_s"], MODES["daylight"]["f_number"]), "nav_shadow": (MODES["shadow"]["exposure_s"], MODES["shadow"]["f_number"]), "tele_daylight": (tele_day_s, tele_f), "tele_strobe": (tele_strobe_s, tele_f), **{f"tele_bracket_{k}": (t, tele_f) for k, t in enumerate(BRACKET[:-1])}}
EXPOSURES = pd.DataFrame([{"setting": k, "exposure_s": t, "f_number": f, "ev": inspector_exposure.exposure_value(t, f, MODES["daylight"]["iso"]), "equivalent_s_at_launch": inspector_exposure.equivalent_time(t, f, EXPOSURE_F_NUMBER)} for k, (t, f) in SETTINGS.items()])
EQ = EXPOSURES.set_index("setting")["equivalent_s_at_launch"].to_dict()
# the source a lit view names for each setting when DD_LIT_EXPOSURE_SOURCE is controller
EXPOSURE_EVIDENCE = {"nav_daylight": f"controller setting nav_daylight: the v2 navigation camera's daylight mode from inspector_exposure.capture_modes on {V2_ENGINEERING.name} and {V2_DESIGN.name}",
                     "nav_shadow": f"controller setting nav_shadow: the v2 navigation camera's shadow mode from inspector_exposure.capture_modes on {V2_ENGINEERING.name} and {V2_DESIGN.name}",
                     "tele_daylight": f"controller setting tele_daylight: the navigation daylight exposure value at the telephoto's f/{tele_f:g}",
                     "tele_strobe": f"controller setting tele_strobe: the strobe pulse spot.pulse_s of {SELECTION_PATH.name} at the telephoto's f/{tele_f:g}"}
EXPOSURE_EVIDENCE.update({f"tele_bracket_{k}": f"controller setting tele_bracket_{k}: bracket frame {k} of {len(BRACKET) - 1} from the telephoto daylight equivalent toward the strobe pulse in steps of {span / steps:.3f} stops at f/{tele_f:g}" for k in range(len(BRACKET) - 1)})
EXPOSURE_EVIDENCE = {k: f"{v}, {SETTINGS[k][0]:.6g} s at f/{SETTINGS[k][1]:g}, {EQ[k]:.6g} s at the launch f-number" for k, v in EXPOSURE_EVIDENCE.items()}
RUN.write_text(RUN.dir("tables") / "exposures.csv", EXPOSURES.to_csv(index=False), role="table")
display(EXPOSURES)
print(f"[EXPOSURES] sun_lux={SUN_LUX:.1f} tele_f={tele_f} strobe_s={tele_strobe_s:.5f} tele_daylight_s={tele_day_s:.5f} bracket_stops={span:.3f} bracket_frames={len(BRACKET) - 1} step_stops={span / steps:.3f}")

# %% [markdown]
# ### 3.8 Views
#
# Protocol sections 14 and 15: each site's healthy and damaged views render next to each other in one launch, and a vehicle's sites at one distance are split by site across `DD_SITE_LAUNCHES` concurrent launches, each site's pairs whole within one launch. Each launch leads with a sunlit reference on its own optics, so the exposure probe reads a lit frame. Every site and preset renders the vehicle's conditions: A and B on v2; Z, C and the D bracket on v3. The scenario is each view's primary variant, so within a pair the scenario is the only difference. For control 2 each vehicle's healthy site views render again in their own launches. Under `DD_LIT_EXPOSURE_SOURCE` set to controller each lamps-on or spots-on view names the capture setting its exposure takes, and `DD_EXPOSURE_OFFSET_STOPS` moves the exposure of the site views of the presets and distances it names, and of no other view.

# %%
# lay out the views of every launch
WIDTH = int(round(ENG_V2["camera"]["resolution_pixels"][0] * RESOLUTION_SCALE))
HEIGHT = int(round(ENG_V2["camera"]["resolution_pixels"][1] * RESOLUTION_SCALE))
CLEARANCE_M = float(ENG_V2["camera"]["entrance_pupil_clearance_m"]["value"])
OPTICS = {"v2": {"focal_mm": ENG_V2["camera"]["focal_length_m"] * 1e3, "pitch_m": ENG_V2["camera"]["pixel_pitch_m"], "px": ENG_V2["camera"]["resolution_pixels"]},
          "v3": {"focal_mm": TELE["focal_length_m"] * 1e3, "pitch_m": TELE["pixel_pitch_m"], "px": TELE["resolution_pixels"]}}
for o in OPTICS.values():
    o.update({"aperture_h_mm": o["px"][0] * o["pitch_m"] * 1e3, "aperture_v_mm": o["px"][1] * o["pitch_m"] * 1e3, "ifov_rad": o["pitch_m"] / RESOLUTION_SCALE / (o["focal_mm"] * 1e-3)})
CONDITIONS = {"v2": {"A": ({"lamps": "off"}, "nav_daylight"), "B": ({"lamps": "on"}, "nav_shadow")},
              "v3": {"Z": ({"lamps": "off", "spots": "off"}, "tele_daylight"), "C": ({"lamps": "off", "spots": "on"}, "tele_strobe"), **{f"D{k}": ({"lamps": "off", "spots": "on"}, f"tele_bracket_{k}") for k in range(len(BRACKET) - 1)}}}
STATES = {"healthy": "h", "damaged": "d"}
toward_sun = np.asarray(json.loads(SURVEY_MANIFEST.read_text(encoding="utf-8"))["toward_sun"], dtype=float)


def auxiliaries(name: str, preset: str, pose: str, chosen: dict) -> list:
    """Auxiliary selections of one view after its scenario: target, lighting, pose, lamps and, on v3, the strobes."""
    aux = [{"prim": "/World", "set": "target", "selection": "jwst"}, {"prim": "/World/Environment", "set": "lighting", "selection": preset}, {"prim": INSPECTOR_ROOT, "set": "inspector_pose", "selection": pose}, {"prim": INSPECTOR_ROOT, "set": "lamps", "selection": chosen["lamps"]}]
    if name == "v3":
        aux.append({"prim": INSPECTOR_ROOT, "set": "spots", "selection": chosen["spots"]})
    return aux


def view_name(key: str, dist: str, preset: str, cond: str, state: str) -> str:
    """The name of one rendered view; the pair id is the name without its state."""
    return f"{key}__{dist}__{preset}__{cond}__{STATES[state]}"


def sunlit_reference(name: str, launch: str) -> dict:
    """The sunlit reference view a launch leads with, on the healthy scenario."""
    return {"name": f"{launch}__sunlit_reference", "position": (SURVEY_CENTRE + SURVEY_M * toward_sun).tolist(), "look_at": SURVEY_CENTRE.tolist(), "up": [1.0, 0.0, 0.0] if abs(toward_sun[2]) > 0.9 else [0.0, 0.0, 1.0],
            "exposure_time_s": EQ["nav_daylight"], "focal_length_mm": OPTICS["v2"]["focal_mm"], "horizontal_aperture_mm": OPTICS["v2"]["aperture_h_mm"], "vertical_aperture_mm": OPTICS["v2"]["aperture_v_mm"],
            "variant": {"set": "scenario", "selection": SCENARIO["healthy"]}, "auxiliary_variants": auxiliaries(name, "sunshield_backlit", RECEIPTS[name]["default_variant"], {"lamps": "off", "spots": "off"}), "require_semantic_classes": 1}


def pair_of(view: str) -> str:
    """The pair id of a view name, the name without its state."""
    return view.rsplit("__", 1)[0]


SITE_VIEWS = {}
OFFSETS = damage_exposure.parse_offsets(EXPOSURE_OFFSET_STOPS, COMBOS["preset"].unique(), DISTANCES)
print(f"[VIEWS exposure] lit_source={LIT_EXPOSURE_SOURCE or 'none'} frame_clipped_max={FRAME_CLIPPED_MAX} offsets={ {f'{p}:{d}': s for (p, d), s in OFFSETS.items()} or 'none'}")
views_stage = report.start("VIEWS", combinations=len(COMBOS), site_launches=SITE_LAUNCHES, control_2=CONTROL2)
for combo in report.track(views_stage, list(COMBOS.itertuples()), total=len(COMBOS)):
    for name in ("v2", "v3"):
        record = POSE_OF[name][combo.pose]
        eye = np.asarray(record["camera"]["eye"]) + CLEARANCE_M * np.asarray(record["camera"]["boresight"])
        stops = OFFSETS.get((combo.preset, combo.distance), 0.0)
        for cond, (chosen, setting) in CONDITIONS[name].items():
            measured = damage_exposure.exposure_measured(chosen, setting, EXPOSURE_EVIDENCE, LIT_EXPOSURE_SOURCE, stops)
            for state in STATES:
                view = {"name": view_name(combo.anomaly_key, combo.distance, combo.preset, cond, state), "position": eye.tolist(), "look_at": record["look_at"], "up": record["camera"]["up"], "exposure_time_s": damage_exposure.offset_time(EQ[setting], stops),
                        "focal_length_mm": OPTICS[name]["focal_mm"], "horizontal_aperture_mm": OPTICS[name]["aperture_h_mm"], "vertical_aperture_mm": OPTICS[name]["aperture_v_mm"],
                        "variant": {"set": "scenario", "selection": SCENARIO[state]}, "auxiliary_variants": auxiliaries(name, combo.preset, combo.pose, chosen), "require_semantic_classes": 1}
                if measured:
                    view["exposure_measured"] = dict(measured)
                SITE_VIEWS.setdefault((name, combo.distance, combo.anomaly_key), []).append(view)
VIEWS, VIEW_LAUNCH, SITE_SPLIT = {}, {}, []
state_tags = list(STATES.values())
for name in ("v2", "v3"):
    for dist in DISTANCES:
        counts = {key: len(v) for (n, d, key), v in SITE_VIEWS.items() if n == name and d == dist}
        for part, keys in enumerate(damage_find.split_sites(counts, SITE_LAUNCHES), start=1):
            launch = f"{name}_{dist}_{part}"
            paired = damage_find.paired_order([v for key in keys for v in SITE_VIEWS[(name, dist, key)]], pair_of, lambda v: v.rsplit("__", 1)[1], state_tags)
            VIEWS[launch] = [sunlit_reference(name, launch), *paired]
            SITE_SPLIT.extend({"launch": launch, "vehicle": name, "distance": dist, "anomaly_key": key, "views": counts[key]} for key in keys)
            if CONTROL2 and dist == "site":
                repeat = f"{name}_healthy_repeat_{dist}_{part}"
                VIEWS[repeat] = [sunlit_reference(name, repeat), *[v for v in paired if v["name"].endswith(f"__{STATES['healthy']}")]]
for launch, views in VIEWS.items():
    if "_healthy_repeat_" in launch:
        continue
    for v in views[1:]:
        VIEW_LAUNCH[v["name"]] = launch
    if not damage_find.pairs_adjacent([v["name"] for v in views[1:]], pair_of, len(STATES)):
        raise RuntimeError(f"{launch}: a pair's healthy and damaged views do not sit next to each other")
REPEAT_LAUNCH = {v["name"]: launch for launch, views in VIEWS.items() if "_healthy_repeat_" in launch for v in views[1:]}
RUN.write_text(RUN.dir("tables") / "site_launches.csv", pd.DataFrame(SITE_SPLIT).to_csv(index=False), role="table")
VIEW_PLAN = pd.DataFrame([{"launch": t, "view": v["name"], "exposure_time_s": v["exposure_time_s"], "focal_mm": v["focal_length_mm"], "scenario": v["variant"]["selection"], "selections": {a["set"]: a["selection"] for a in v["auxiliary_variants"]},
                           "exposure_measured_by": v.get("exposure_measured", {}).get("by", "")} for t, vs in VIEWS.items() for v in vs])
RUN.write_text(RUN.dir("tables") / "view_plan.csv", VIEW_PLAN.to_csv(index=False), role="table")
views_stage.done("MEASURED", views=len(VIEW_PLAN), launches=len(VIEWS), frame=f"{WIDTH}x{HEIGHT}")
display(VIEW_PLAN.groupby("launch", as_index=False).size())
print(f"[VIEWS] views={len(VIEW_PLAN)} clearance_m={CLEARANCE_M} optics={ {k: (v['focal_mm'], round(v['ifov_rad'] * 1e6, 2)) for k, v in OPTICS.items()} } conditions={ {k: list(v) for k, v in CONDITIONS.items()} }")

# %% [markdown]
# ### 3.9 Vehicle Sheet Stage
#
# One presentation stage carries v2 and v3 as an asset variant, the mission Sun cloned to come from over the camera's shoulder, and a dome fill of a declared share of the Sun; the vehicles' own lamps are off. Both render from one front three-quarter camera sized to the larger vehicle.

# %%
# author the vehicle-sheet stage and its camera
assets = {"v2": str(V2_ASSET), "v3": str(V3_ASSET)}
direction = np.array([math.sin(math.radians(SHEET_AZIMUTH_DEG)) * math.cos(math.radians(SHEET_ELEVATION_DEG)), math.cos(math.radians(SHEET_AZIMUTH_DEG)) * math.cos(math.radians(SHEET_ELEVATION_DEG)), math.sin(math.radians(SHEET_ELEVATION_DEG))])
right = np.cross(direction, [0.0, 0.0, 1.0])
right /= np.linalg.norm(right)
up_view = np.cross(right, direction)
sun_from = direction * math.cos(math.radians(SHEET_SUN_UP_DEG)) + up_view * math.sin(math.radians(SHEET_SUN_UP_DEG))
sun_from = sun_from * math.cos(math.radians(SHEET_SUN_SIDE_DEG)) + right * math.sin(math.radians(SHEET_SUN_SIDE_DEG))
dome_radiance = SHEET_FILL_FRACTION * SUN_LUX / math.pi
SHEET = payload.author_vehicle_sheet(RUN.dir("stages") / "vehicle_sheet.usda", assets, SUN_SOURCE, tuple(-sun_from / np.linalg.norm(sun_from)), dome_intensity=dome_radiance)
sheet_stage = Usd.Stage.Open(SHEET["path"])
bounds = {}
bounds_stage = report.start("SHEET BOUNDS", assets=len(assets))
for name in report.track(bounds_stage, list(assets), total=len(assets)):
    sheet_stage.GetPrimAtPath("/World/Inspector").GetVariantSet("asset").SetVariantSelection(name)
    box = UsdGeom.BBoxCache(Usd.TimeCode.Default(), [UsdGeom.Tokens.default_, UsdGeom.Tokens.render]).ComputeWorldBound(sheet_stage.GetPrimAtPath("/World/Inspector")).ComputeAlignedRange()
    bounds[name] = (np.asarray(box.GetMin()), np.asarray(box.GetMax()))
bounds_stage.done("MEASURED", extents_m={k: np.round(v[1] - v[0], 3).tolist() for k, v in bounds.items()})
lo, hi = np.min([b[0] for b in bounds.values()], axis=0), np.max([b[1] for b in bounds.values()], axis=0)
sheet_centre, sheet_radius = (lo + hi) / 2, float(np.linalg.norm(hi - lo) / 2)
sheet_aperture = (OPTICS["v3"]["aperture_h_mm"], OPTICS["v3"]["aperture_v_mm"])
sheet_distance = SHEET_FILL * sheet_radius / math.tan(math.atan(0.5 * sheet_aperture[1] / SHEET_FOCAL_MM))
SHEET_VIEWS = [{"name": f"sheet_{name}", "position": (sheet_centre + sheet_distance * direction).tolist(), "look_at": sheet_centre.tolist(), "up": [0.0, 0.0, 1.0], "exposure_time_s": EQ["nav_daylight"], "focal_length_mm": SHEET_FOCAL_MM,
                "horizontal_aperture_mm": sheet_aperture[0], "vertical_aperture_mm": sheet_aperture[1], "variant": {"set": "asset", "selection": name}, "require_semantic_classes": 1} for name in assets]
display(pd.DataFrame([{"asset": k, "min": np.round(v[0], 3).tolist(), "max": np.round(v[1], 3).tolist()} for k, v in bounds.items()]))
print(f"[SHEET] stage={SHEET['path']} radius_m={sheet_radius:.3f} distance_m={sheet_distance:.3f} focal_mm={SHEET_FOCAL_MM} dome_radiance={dome_radiance:.1f} hidden_lamps={ {k: len(v) for k, v in SHEET['hidden_vehicle_lights'].items()} }")

# %% [markdown]
# ## 4. Rendering
#
# ### 4.1 Admission & Requests
#
# The denoiser and the sample count are the release contract's, the state of the fault pack's own scored renders. Each launch holds whole sites of one vehicle at one distance, every pair's healthy and damaged views next to each other; control 2's healthy repeats are launches of their own, and the vehicle sheet is the last.

# %%
# assert the grant and build one capture request per launch
print(f"[REQUEST before] launches={len(VIEWS) + 1} workers={CAPTURE_WORKERS} required_mib={REQUIRED_MIB} granted_mib={GRANTED.budget_mib} cache={CACHE_ENABLED}")
# every view reads back the render mode and the pixel filter, control 1's anti-aliasing radius; the capture reads this list from its environment
held_extra = [p for p in os.environ.get("DT_CAPTURE_READ_BACK_EXTRA", "").split(";") if p]
os.environ["DT_CAPTURE_READ_BACK_EXTRA"] = ";".join(dict.fromkeys([*held_extra, *READ_BACK_EXTRA]))
print(f"[REQUEST read back] DT_CAPTURE_READ_BACK_EXTRA={os.environ['DT_CAPTURE_READ_BACK_EXTRA']}")
allocation.require(GRANTED, REQUIRED_MIB * CAPTURE_WORKERS, what=f"{CAPTURE_WORKERS} mission-scene captures at {WIDTH}x{HEIGHT}")
CACHE = cache.Cache(WORKSPACE / "cache", enabled=CACHE_ENABLED)
accumulate = ["--accumulate-total"] if TOTAL_SPP > SPP_PER_ITERATION else []
REQUESTS = {}
request_stage = report.start("REQUESTS", launches=len(VIEWS) + 1)
for launch, views in report.track(request_stage, list(VIEWS.items()), total=len(VIEWS)):
    REQUESTS[launch] = {"name": f"damage_detection_{launch}", "stage_path": CANDIDATES[launch.split("_")[0]], "views": views, "out_dir": RUN.dir("renders") / launch, "log_path": RUN.dir("logs") / f"capture_{launch}.log",
                        "width": WIDTH, "height": HEIGHT, "total_spp": TOTAL_SPP, "knobs": dict(K.values()), "exposure_mode": "fixed", "exposure_time_s": float(views[0]["exposure_time_s"]), "calibration_view": views[0]["name"],
                        "annotators": ANNOTATORS, "require_semantic_classes": 1, "timeout_s": CAPTURE_TIMEOUT_S, "cache": CACHE, "extra_flags": ["--no-fail-on-saturated", "--frame-clipped-max", repr(FRAME_CLIPPED_MAX), *accumulate]}
REQUESTS["vehicle_sheet"] = {"name": "damage_detection_vehicle_sheet", "stage_path": Path(SHEET["path"]), "views": SHEET_VIEWS, "out_dir": RUN.dir("renders") / "vehicle_sheet", "log_path": RUN.dir("logs") / "capture_vehicle_sheet.log",
                             "width": WIDTH, "height": HEIGHT, "total_spp": TOTAL_SPP, "knobs": dict(K.values()), "exposure_mode": "fixed", "exposure_time_s": float(SHEET_VIEWS[0]["exposure_time_s"]), "calibration_view": SHEET_VIEWS[0]["name"],
                             "annotators": ANNOTATORS, "require_semantic_classes": 1, "timeout_s": CAPTURE_TIMEOUT_S, "cache": CACHE, "extra_flags": ["--variant-prim", "/World/Inspector", "--no-fail-on-saturated", "--frame-clipped-max", repr(FRAME_CLIPPED_MAX), *accumulate]}
request_stage.done("MEASURED", launches=len(REQUESTS), views=sum(len(r["views"]) for r in REQUESTS.values()))
display(pd.DataFrame([{"launch": k, "views": len(r["views"]), "stage": Path(r["stage_path"]).name} for k, r in REQUESTS.items()]))
if LAUNCH_FILTER:
    unknown = sorted(set(LAUNCH_FILTER) - set(REQUESTS))
    if unknown:
        raise ValueError(f"DD_LAUNCHES names launches this run does not build: {unknown}; built: {sorted(REQUESTS)}")
    REQUESTS = {k: v for k, v in REQUESTS.items() if k in LAUNCH_FILTER}
    print(f"[REQUEST filter] capture-only pass: launches={sorted(REQUESTS)} views={sum(len(r['views']) for r in REQUESTS.values())}")

# %% [markdown]
# ### 4.2 Path-Traced Captures
#
# Read the launches protocol section 13 names from the sealed record once every file matches its capture's recorded sha256, and render the others as in-allocation container steps, as many at once as the measured worker count. With `DD_LAUNCH_CHUNK_VIEWS` set, each rendered launch renders as consecutive Kit launches of at most that many views, every part kept the moment it finishes, so a job that is interrupted resumes after its last finished part instead of rendering a whole launch again; the parts' files are then gathered into the launch's own folder, where every later cell reads them.

# %%
# render every launch, whole or in parts, and post each finished Kit launch as a unit of a lane run
SAMPLER.set_phase("capture")
PARTS = {launch: max(1, math.ceil(len(request["views"]) / LAUNCH_CHUNK_VIEWS)) if LAUNCH_CHUNK_VIEWS > 0 else 1 for launch, request in REQUESTS.items()}
# under a lane run contract every finished Kit launch is a unit with its checkpoint row; outside one this writes nothing
LANE = lanerun.Run(units_total=sum(PARTS.values())).start()
LANE_DONE: dict[str, bool] = {}


def lane_unit(name: str, result: renderstage.CaptureResult) -> None:
    """One finished Kit launch as a lane unit: its checkpoint row and the verdict on launches that ended without a measured capture."""
    LANE_DONE[name] = bool(result.ok)
    failed = sum(not ok for ok in LANE_DONE.values())
    # a launch that ended without a measured capture is not a finished unit; the launch gate reports it
    LANE.unit(len(LANE_DONE) - failed, checkpoint=result.report_path if result.ok else None)
    LANE.gate("DD-LAUNCH", measured=failed, bar="== 0", passed=failed == 0, n=len(LANE_DONE), detail=f"Kit launches that ended without a measured capture: {sorted(key for key, ok in LANE_DONE.items() if not ok) or 'none'}")


# the two checks decided before any render are the first gate rows of a lane run
LANE.gate("DD-02", measured=int(all(r["worst_error_deg"] <= r["tolerance_deg"] for r in RECEIPTS.values())), bar="== 1", passed=all(r["worst_error_deg"] <= r["tolerance_deg"] for r in RECEIPTS.values()), n=0, detail=f"worst aim error in degrees: { {k: r['worst_error_deg'] for k, r in RECEIPTS.items()} }")
LANE.gate("DD-06", measured=int(bool((LOS["keep_out_distance_m"] > KEEP_OUT_M).all()) and len(LOS) == len(SITES) * len(DISTANCES)), bar="== 1", passed=bool((LOS["keep_out_distance_m"] > KEEP_OUT_M).all()) and len(LOS) == len(SITES) * len(DISTANCES), n=0, detail=f"least distance to the keep-out shell {LOS['keep_out_distance_m'].min():.3f} m against {KEEP_OUT_M:.3f} m")
LANE.phase("capture")
print(f"[CAPTURE before] launches={len(REQUESTS)} kit_launches={sum(PARTS.values())} chunk_views={LAUNCH_CHUNK_VIEWS} workers={CAPTURE_WORKERS} parts={PARTS}", flush=True)
CAPTURE_STARTED = time.perf_counter()
# protocol section 13: the named launches are read from the sealed record, each file checked against its capture's recorded sha256, instead of rendered
SOURCED = {}
if V2_SOURCE:
    if not (V2_SOURCE_RUN and V2_SOURCE_PRIVATE_ROOT):
        raise ValueError("DD_V2_SOURCE needs DD_V2_SOURCE_RUN and DD_V2_SOURCE_PRIVATE_ROOT (protocol section 13)")
    sourced_launches = [t for t in V2_SOURCE_LAUNCHES if t in REQUESTS]
    source_stage = report.start("SOURCE", launches=len(sourced_launches), record=V2_SOURCE)
    for launch in report.track(source_stage, sourced_launches, total=len(sourced_launches)):
        print(f"[SOURCE before] launch={launch} record={V2_SOURCE} run={V2_SOURCE_RUN} out={REQUESTS[launch]['out_dir']}", flush=True)
        started = time.perf_counter()
        got = sealed_captures.source_launch(Path(V2_SOURCE), V2_SOURCE_RUN, launch, REQUESTS[launch]["views"], REQUESTS[launch]["out_dir"], V2_SOURCE_PRIVATE_ROOT)
        report_path = Path(REQUESTS[launch]["out_dir"]) / "capture_report.json"
        SOURCED[launch] = renderstage.CaptureResult("CACHED", Path(REQUESTS[launch]["out_dir"]), report_path, json.loads(report_path.read_text(encoding="utf-8")), got["cache_key"], time.perf_counter() - started,
                                                    reason=f"read from the sealed record {got['source']} (protocol section 13)")
        RUN.write_text(RUN.dir("tables") / f"sourced_captures_{launch}.csv", pd.DataFrame(got["rows"]).to_csv(index=False), role="table")
        print(f"[SOURCE after] launch={launch} files={got['files']} byte_exact={got['byte_exact']} rewrite_reversed={got['rewrite_reversed']} rewrites={got['rewrites']} views={got['views']} cache_key={got['cache_key'][:16]} seconds={time.perf_counter() - started:.1f}", flush=True)
    source_stage.done("MEASURED", launches=len(SOURCED))
    RUN.write_text(RUN.dir("tables") / "sourced_captures.csv", pd.DataFrame([{"launch": t, "source": r.reason, "cache_key": r.cache_key, "seconds": round(r.elapsed_s, 1)} for t, r in SOURCED.items()]).to_csv(index=False), role="table")
TO_RENDER = {t: r for t, r in REQUESTS.items() if t not in SOURCED}
if LAUNCH_CHUNK_VIEWS > 0:
    RENDERED = renderstage.capture_in_parts(TO_RENDER, workers=CAPTURE_WORKERS, part_views=LAUNCH_CHUNK_VIEWS, cache_family="damage_detection", on_result=lane_unit)
else:
    RENDERED = renderstage.capture_many(TO_RENDER, workers=CAPTURE_WORKERS, on_result=lane_unit)
RESULTS = {t: SOURCED[t] if t in SOURCED else RENDERED[t] for t in REQUESTS}
CAPTURE_ELAPSED_S = time.perf_counter() - CAPTURE_STARTED
LAUNCH = pd.DataFrame([{"launch": t, "status": r.status, "views": r.report.get("views", 0), "seconds": round(r.elapsed_s, 1), "cache_key": r.cache_key[:16], "kit_launches": PARTS[t]} for t, r in RESULTS.items()])
RUN.write_text(RUN.dir("tables") / "launches.csv", LAUNCH.to_csv(index=False), role="table")
display(LAUNCH)
print(f"[CAPTURE] launches={len(RESULTS)} ok={sum(r.ok for r in RESULTS.values())} elapsed_s={CAPTURE_ELAPSED_S:.1f}")
failed = {t: r.reason for t, r in RESULTS.items() if not r.ok}
if failed:
    raise RuntimeError(f"captures did not complete: {failed}")

# %% [markdown]
# ### 4.3 Capture-Only Pass
#
# A pass with a launch filter renders its launches into the attempt's capture cache and stops here; the run of record is the pass with no filter, in which every launch is a cache hit.

# %%
# record a capture-only pass and stop, or go on to the frames
CAPTURE_ONLY_MARKER = WORKSPACE / f"capture_only_{os.environ.get('SLURM_JOB_ID', 'local')}.json"
if LAUNCH_FILTER:
    CAPTURE_ONLY_MARKER.write_text(json.dumps({"launches": LAUNCH.to_dict(orient="records"), "elapsed_s": CAPTURE_ELAPSED_S, "run_mode": RUN_MODE, "run_id": RUN.run_id}, indent=2) + "\n", encoding="utf-8")
    print(f"[CAPTURE ONLY] launches={LAUNCH['launch'].tolist()} keys={LAUNCH['cache_key'].tolist()} elapsed_s={CAPTURE_ELAPSED_S:.1f} marker={CAPTURE_ONLY_MARKER}")
    raise SystemExit(f"capture-only pass complete: {LAUNCH['launch'].tolist()}")
print(f"[CAPTURE ONLY] none: every launch rendered or hit in this pass, launches={len(LAUNCH)}")

# %% [markdown]
# ## 5. Frames & Pairs
#
# ### 5.1 Frame Records
#
# Every frame's sidecar is checked against its declaration: renderer, samples, pose and every variant selection.

# %%
# check every frame's sidecar against its declared view
SAMPLER.set_phase("readback")
frame_rows = []
frame_stage = report.start("FRAMES", views=sum(len(r["views"]) for r in REQUESTS.values()))
for launch, request in REQUESTS.items():
    for view in report.track(frame_stage, request["views"], total=len(request["views"])):
        side = json.loads((RESULTS[launch].out_dir / f"{view['name']}.sidecar.json").read_text(encoding="utf-8"))
        aux = {a["prim"] + ":" + a["set"]: a["selection"] for a in side.get("auxiliary_variants", [])}
        frame_rows.append({"launch": launch, "view": view["name"], "renderer": side["renderer"], "effective_spp": int(side["accumulation"]["effective_spp"]), "exposure_time_s": float(side["exposure"]["exposure_time_s"]),
                           "pose_ok": bool(np.allclose(side.get("position"), view["position"], atol=1e-6) and np.allclose(side.get("look_at"), view["look_at"], atol=1e-6)),
                           "variants_ok": side.get("variant") == view.get("variant") and aux == {a["prim"] + ":" + a["set"]: a["selection"] for a in view.get("auxiliary_variants", [])}, "render_s": float(side["timing"]["render_s"]),
                           "frame_clipped_fraction": float(side["rgb_stats"]["frame_clipped_fraction"]), "frame_clipped_max": (side.get("frame_clip") or {}).get("frame_clipped_max"), "exposure_source": (side.get("inspector_lighting") or {}).get("exposure_source", "")})
    frame_stage.step(launch=launch, frames=sum(1 for r in frame_rows if r["launch"] == launch))
FRAMES = pd.DataFrame(frame_rows)
RUN.write_text(RUN.dir("tables") / "frames.csv", FRAMES.to_csv(index=False), role="table")
frame_stage.done("MEASURED", frames=len(FRAMES), path_traced=int((FRAMES["renderer"] == "PathTracing").sum()), spp=sorted(FRAMES["effective_spp"].unique().tolist()), pose_ok=int(FRAMES["pose_ok"].sum()), variants_ok=int(FRAMES["variants_ok"].sum()))
display(FRAMES.groupby("launch", as_index=False).agg(frames=("view", "count"), render_s=("render_s", "sum"), render_s_mean=("render_s", "mean")))

# %% [markdown]
# ### 5.2 Matched Pairs
#
# Each healthy and damaged frame of one site, distance, preset and condition share a pair folder (links to the two frames' buffers), and the fault pack's rule measures the damage in it on the device. Section 11's host ring is in force from the start (section 15): a pair whose Section 5 ring holds fewer than `G1_12S_CONTRAST_MIN_BAND_PX` pixels while its mask holds a pixel is measured again with the site's host surface, and that verdict stands; Section 5's verdict is written beside every pair.

# %%
# measure every matched pair with the fault pack's observability rule, the host ring in force from the start
SAMPLER.set_phase("pairs")
FIELDS = ("status", "observable_positive", "damage_pixels", "contrast_pixels", "contrast_fraction", "contrast_fraction_required", "projected_footprint_px", "pixel_footprint_m", "geometric_range_m", "projected_center_px", "rgb_mae_damage", "contrast_threshold", "mask")
pair_rows, s5_rows, both_rows, PAIRS = [], [], [], {}
pair_stage = report.start("PAIRS", combinations=len(COMBOS), device=GRANTED.device_uuids[0], host_ring=HR_RULE, min_band_px=MIN_BAND_PX)
for combo in report.track(pair_stage, list(COMBOS.itertuples()), total=len(COMBOS)):
    for name in ("v2", "v3"):
        for cond in CONDITIONS[name]:
            pair_id = f"{combo.anomaly_key}__{combo.distance}__{combo.preset}__{cond}"
            root = RUN.dir("pairs") / pair_id
            root.mkdir(parents=True, exist_ok=True)
            pair = {"id": pair_id}
            for state in STATES:
                view = view_name(combo.anomaly_key, combo.distance, combo.preset, cond, state)
                source = RESULTS[VIEW_LAUNCH[view]].out_dir
                for file in [*source.glob(f"{view}.*"), *source.glob(f"{view}__*")]:
                    link = root / file.name
                    if not link.exists():
                        link.symlink_to(file)
                pair[f"{state}_view"] = view
            scored = damage_find.score_pair(root, pair, TRUTH[combo.anomaly_key], HOST_TRUTH[combo.anomaly_key], MIN_BAND_PX if HR_RULE else 0)
            s5, final = scored["section5"], scored["amended"]
            PAIRS[pair_id] = {**pair, "root": root, "vehicle": name, "condition": cond, "anomaly_key": combo.anomaly_key, "decided_by": scored["decided_by"]}
            keys = {"anomaly_key": combo.anomaly_key, "family_class": combo.family_class, "distance": combo.distance, "preset": combo.preset, "preset_role": combo.preset_role, "vehicle": name, "condition": cond, "pair": pair_id}
            pair_rows.append({**keys, **{k: final[k] for k in FIELDS}, "contrast_band_pixels": final["contrast_band_pixels"], "decided_by": scored["decided_by"]})
            s5_rows.append({**keys, **{k: s5[k] for k in FIELDS}, "contrast_band_pixels": s5["contrast_band_pixels"]})
            both_rows.append({**keys, "decided_by": scored["decided_by"], "status_s5": s5["status"], "status_amended": final["status"], "changed": final["status"] != s5["status"], "ring_px_s5": s5["contrast_band_pixels"],
                              "ring_px_host": final["contrast_band_pixels"] if scored["decided_by"] == "section 11" else None, "threshold_s5": s5["contrast_threshold"], "threshold_host": final["contrast_threshold"] if scored["decided_by"] == "section 11" else None,
                              "damage_pixels": s5["damage_pixels"], "contrast_pixels_s5": s5["contrast_pixels"], "contrast_pixels_host": final["contrast_pixels"] if scored["decided_by"] == "section 11" else None})
    cp.get_default_memory_pool().free_all_blocks()
controls_by_key = dict(zip(TRUTH_CHECK["anomaly_key"], TRUTH_CHECK["control"], strict=True))
VERDICTS = pd.DataFrame(pair_rows)
VERDICTS["control"] = VERDICTS["anomaly_key"].map(controls_by_key)
VERDICTS_S5 = pd.DataFrame(s5_rows)
VERDICTS_S5["control"] = VERDICTS_S5["anomaly_key"].map(controls_by_key)
VERDICTS_BOTH = pd.DataFrame(both_rows)
RUN.write_text(RUN.dir("tables") / "verdicts.csv", VERDICTS.to_csv(index=False), role="table")
RUN.write_text(RUN.dir("tables") / "verdicts_section5.csv", VERDICTS_S5.to_csv(index=False), role="table")
RUN.write_text(RUN.dir("tables") / "verdicts_both.csv", VERDICTS_BOTH.to_csv(index=False), role="table")
pair_stage.done("MEASURED", pairs=len(VERDICTS), statuses=VERDICTS["status"].value_counts().to_dict(), decided_by_section_11=int((VERDICTS["decided_by"] == "section 11").sum()), changed=int(VERDICTS_BOTH["changed"].sum()))
display(VERDICTS.pivot_table(index=["distance", "vehicle", "condition"], columns="status", values="pair", aggfunc="count", fill_value=0))
display(pd.crosstab([VERDICTS_BOTH["family_class"], VERDICTS_BOTH["decided_by"]], [VERDICTS_BOTH["status_s5"], VERDICTS_BOTH["status_amended"]]))

# %% [markdown]
# ### 5.3 Vehicle Bests
#
# D is visible when any of its bracket frames or C is. v2's best is visible in A or B; v3's best visible-band is visible in Z, C or D.

# %%
# fold the bracket into D and each vehicle's best
print(f"[BESTS before] verdict_rows={len(VERDICTS)} bracket_conditions={[c for c in CONDITIONS['v3'] if c.startswith('D')]}")
keys = ["anomaly_key", "family_class", "distance", "preset", "preset_role", "control"]
wide = VERDICTS.pivot_table(index=keys, columns="condition", values="observable_positive", aggfunc="max").reset_index()
bracket = [c for c in CONDITIONS["v3"] if c.startswith("D")] + ["C"]
wide["D"] = wide[bracket].any(axis=1)
wide["v2_best"] = wide[["A", "B"]].any(axis=1)
wide["v3_best"] = wide[["Z", "C", "D"]].any(axis=1)
SITE_MATRIX = wide
display(SITE_MATRIX[keys + ["A", "B", "Z", "C", "D", "v2_best", "v3_best"]])
print(f"[BESTS] rows={len(SITE_MATRIX)} v2_best={int(SITE_MATRIX['v2_best'].sum())} v3_best={int(SITE_MATRIX['v3_best'].sum())}")

# %% [markdown]
# ## 6. LWIR Channel
#
# ### 6.1 The Pack's LWIR Scene
#
# The fault pack's LWIR scene is rebuilt from its release record: the sealed CP3 thermal record, the boundary case it recorded and its rule of record, with the v3 inspector sheet's LWIR camera. The thermal zoom is the same camera core behind the long lens the sheet's `sensors.thermal_zoom` names, focused at the site range.

# %%
# rebuild the pack's LWIR scene with the v3 LWIR camera
SAMPLER.set_phase("lwir")
LWIR_RECORD = json.loads(PACK_REPRODUCE.read_text(encoding="utf-8"))["lwir"]
CP3_ROOT = Path(LWIR_RECORD["cp3_record"]) / "attempt"
case_doc = {"case": LWIR_RECORD["boundary_case"], "boundaries": LWIR_RECORD["boundaries"], "bracket_sha256": hashlib.sha256((CP3_ROOT / "outputs" / "tables" / "bracket.csv").read_bytes()).hexdigest()}
boundaries = lwir_scene.recorded_boundaries(case_doc, CP3_ROOT, THERMAL_CONFIG)
print(f"[LWIR before] cp3={CP3_ROOT} rule={LWIR_RECORD['rule_of_record']} case={LWIR_RECORD['boundary_case']} sheet={V3_SHEET.name} detect_sigma={lwir_scene.DETECT_SIGMA}")
LWIR = lwir_scene.LwirScene(FAULT_SCENE, TRUTH_DOC, CP3_ROOT, THERMAL_CONFIG, V3_SHEET, COMBINED_CONFIG, LWIR_RECORD["rule_of_record"], run_mode=RUN_MODE, boundaries=boundaries)
print(f"[LWIR] camera={LWIR.cfg.width}x{LWIR.cfg.height} focal_m={LWIR.cfg.focal_length_m} pitch_m={LWIR.cfg.pixel_pitch_m} netd_k={LWIR.cfg.netd_f1_k} hot_spots={len(LWIR.spots)} states={list(LWIR.states)}")
if not (math.isclose(LWIR.cfg.focal_length_m, LWIR_CAMERA["focal_length_m"]) and math.isclose(LWIR.cfg.pixel_pitch_m, LWIR_CAMERA["pixel_pitch_m"])):
    raise RuntimeError(f"the sheet's LWIR camera ({LWIR.cfg.focal_length_m}, {LWIR.cfg.pixel_pitch_m}) is not the v3 mount's ({LWIR_CAMERA['focal_length_m']}, {LWIR_CAMERA['pixel_pitch_m']})")
WIDE_CFG = LWIR.cfg
ZOOM_CAMERA = V3_CAMERAS[ZOOM_MOUNT]
ZOOM_SENSOR = yaml.safe_load(V3_SHEET.read_text(encoding="utf-8"))["sensors"]["thermal_zoom"]
zl = ZOOM_SENSOR["lens"]
ZOOM_CFG = dataclasses.replace(WIDE_CFG, lens=zl["selected"], focal_length_m=float(zl["focal_length_m"]), f_number=float(zl["f_number"]), transmission=float(zl["transmission"]), mtf_nyquist=float(zl["mtf_nyquist_on_axis"]), focus_distance_m=float(ZOOM_SENSOR["focus"]["focus_distance_m"]))
ZOOM_IDENTITY = {"sheet_lens": zl["selected"], "sweep_lens": SWEEP["selected"]["lens"], "sheet_focus_m": ZOOM_CFG.focus_distance_m, "site_range_m": SITE_RANGE_M, "camera_focal_m": ZOOM_CAMERA["focal_length_m"], "sheet_focal_m": ZOOM_CFG.focal_length_m, "camera_focus_m": ZOOM_CAMERA["focus_distance_m"]}
ZOOM_OK = ZOOM_IDENTITY["sheet_lens"] == ZOOM_IDENTITY["sweep_lens"] and math.isclose(ZOOM_CFG.focus_distance_m, SITE_RANGE_M) and math.isclose(ZOOM_CAMERA["focal_length_m"], ZOOM_CFG.focal_length_m) and math.isclose(float(ZOOM_CAMERA["focus_distance_m"]), SITE_RANGE_M)
print(f"[ZOOM] mount={ZOOM_MOUNT} identity={ZOOM_IDENTITY} ok={ZOOM_OK}")
if not ZOOM_OK:
    raise RuntimeError(f"the v3 package's thermal zoom is not the swept lens at the site range: {ZOOM_IDENTITY}")

# %% [markdown]
# ### 6.2 LWIR Verdicts
#
# Each thermal camera looks from its own mount along its own boresight at each v3 pose: L the wide LWIR camera, T the zoom along its toed-in axis. The mounts' world places come from the pose the v3 candidate verified, checked against the telephoto eye it recorded. Each site's apparent-temperature window is kept for both.

# %%
# render and judge every site's wide and zoom thermal pairs at both distances
lwir_rows, zoom_rows, LWIR_RENDERED = [], [], {}
lwir_stage = report.start("LWIR VERDICTS", poses=len(LOS))
for row in report.track(lwir_stage, list(LOS.itertuples()), total=len(LOS)):
    record = POSE_OF["v3"][row.pose]
    rotation = Gf.Rotation(Gf.Quatd(record["orient_wxyz"][0], Gf.Vec3d(*record["orient_wxyz"][1:])))
    to_world = lambda v, r=rotation, p=np.asarray(record["position"]): p + np.asarray(r.TransformDir(Gf.Vec3d(*map(float, v))))  # noqa: E731
    tele_eye = to_world(TELE["position_body_m"])
    if float(np.linalg.norm(tele_eye - np.asarray(record["camera"]["eye"]))) > 1e-3:
        raise RuntimeError(f"{row.pose}: the body pose does not reproduce the recorded telephoto eye ({tele_eye} against {record['camera']['eye']})")
    for camera, cfg_used, rows_out, tag in ((LWIR_CAMERA, WIDE_CFG, lwir_rows, "lwir"), (ZOOM_CAMERA, ZOOM_CFG, zoom_rows, "zoom")):
        LWIR.cfg = cfg_used
        eye = to_world(camera["position_body_m"])
        axis = np.asarray(rotation.TransformDir(Gf.Vec3d(*map(float, camera["optical_axis_body"]))))
        up = np.asarray(rotation.TransformDir(Gf.Vec3d(*map(float, camera["up_body"]))))
        range_m = float(np.linalg.norm(np.asarray(row.look_at) - eye))
        look_at = eye + axis * range_m
        cfg = LWIR.cfg
        block = LWIR.site_block(row.anomaly_key, eye, look_at, up, cfg.width, cfg.height, cfg.focal_length_m, cfg.pixel_pitch_m, range_m, cfg.defocus_blur_px(range_m), LWIR.settings["psf_radius_px"])
        rendered = {s: LWIR.rendered(s, eye, look_at, up, [block]) for s in ("healthy", "combined")}
        frames = {s: LWIR.sensor_frames(s, eye, look_at, up, range_m, [block], rendered=rendered[s]) for s in ("healthy", "combined")}
        verdict = LWIR.verdict(frames, block)
        if row.distance in {d for d, _ in FIND_SCOPE}:
            # the noise-only find redraws the camera chain from the rendered radiance, so the rendered scene is kept for the scope's distances
            window_mask, annulus_mask = LWIR.noise_masks(frames, block)
            LWIR_RENDERED[(row.anomaly_key, row.distance, tag)] = {"cfg": cfg, "range_m": range_m, "window": window_mask, "annulus": annulus_mask,
                                                                  **{state: {"radiance": rendered[src][0], "clean": np.asarray(frames[src]["clean"]["apparent_k"])} for state, src in (("healthy", "healthy"), ("damaged", "combined"))}}
        healthy_k = np.asarray(frames["healthy"]["clean"]["apparent_k"]).reshape(cfg.height, cfg.width)
        combined_k = np.asarray(frames["combined"]["clean"]["apparent_k"]).reshape(cfg.height, cfg.width)
        np.savez_compressed(RUN.dir("pairs") / f"{row.pose}__{tag}.npz", healthy=healthy_k, combined=combined_k)
        keep = max(int(math.ceil(block["radius_px"])) + 6, int(math.ceil(ZOOM_HALF_WIDTH_M / block["pixel_m"])))
        r0, c0 = max(0, int(round(block["row"])) - keep), max(0, int(round(block["col"])) - keep)
        r1, c1 = min(cfg.height, int(round(block["row"])) + keep + 1), min(cfg.width, int(round(block["col"])) + keep + 1)
        window_file = f"{row.pose}__{tag}__window.npz"
        np.savez_compressed(RUN.dir("pairs") / window_file, healthy=healthy_k[r0:r1, c0:c1], combined=combined_k[r0:r1, c0:c1], centre_px=np.array([block["row"] - r0, block["col"] - c0]), pixel_m=block["pixel_m"])
        threshold = verdict["threshold_k"]
        rows_out.append({"anomaly_key": row.anomaly_key, "family_class": row.family_class, "distance": row.distance, "range_m": range_m, "lens": cfg.lens, "focal_length_m": cfg.focal_length_m, "window_file": window_file,
                         "margin": verdict["contrast_k"] / threshold if threshold and np.isfinite(threshold) and threshold > 0 else math.nan,
                         **{k: verdict[k] for k in ("in_frame", "footprint_px", "pixel_footprint_m", "contrast_k", "threshold_k", "measured_noise_k", "status", "observable")}})
LWIR.cfg = WIDE_CFG
LWIR_VERDICTS = pd.DataFrame(lwir_rows)
ZOOM_VERDICTS = pd.DataFrame(zoom_rows)
RUN.write_text(RUN.dir("tables") / "zoom_verdicts.csv", ZOOM_VERDICTS.to_csv(index=False), role="table")
RUN.write_text(RUN.dir("tables") / "lwir_verdicts.csv", LWIR_VERDICTS.to_csv(index=False), role="table")
if THERMAL_REFERENCE and RUN_MODE == "full":
    thermal_same = {name: pd.read_csv(RUN.dir("tables") / f"{name}.csv").equals(pd.read_csv(Path(THERMAL_REFERENCE) / f"{name}.csv")) for name in ("lwir_verdicts", "zoom_verdicts")}
    print(f"[THERMAL reference] reference={THERMAL_REFERENCE} same={thermal_same}")
    if not all(thermal_same.values()):
        raise RuntimeError(f"recomputed thermal verdicts differ from {THERMAL_REFERENCE}: {thermal_same}")
# protocol section 15: a prior run's thermal verdicts are read beside this run's per site, every difference listed, never required equal
if THERMAL_PRIOR:
    for name, frame in (("lwir_verdicts", LWIR_VERDICTS), ("zoom_verdicts", ZOOM_VERDICTS)):
        beside = damage_find.thermal_beside(frame, pd.read_csv(Path(THERMAL_PRIOR) / f"{name}.csv"))
        RUN.write_text(RUN.dir("tables") / f"{name}_beside_prior.csv", beside.to_csv(index=False), role="table")
        print(f"[THERMAL prior] table={name} prior={THERMAL_PRIOR} sites={len(beside)} differing={int((beside['fields_differing'] != '').sum())} states={beside['state'].value_counts().to_dict()}")
lwir_stage.done("MEASURED", verdicts=len(LWIR_VERDICTS), observable_L=int(LWIR_VERDICTS["observable"].sum()), observable_T=int(ZOOM_VERDICTS["observable"].sum()), statuses_T=ZOOM_VERDICTS["status"].value_counts().to_dict())
display(LWIR_VERDICTS.round(4))
display(ZOOM_VERDICTS.round(4))

# %% [markdown]
# ## 7. Counts & Target
#
# ### 7.1 Counts
#
# Non-control sites each condition and each vehicle's best finds, per distance, family and preset role.

# %%
# count found sites per distance, family, preset role and condition
lwir_map = LWIR_VERDICTS.set_index(["anomaly_key", "distance"])["observable"]
SITE_MATRIX["L"] = [bool(lwir_map.get((k, d), False)) for k, d in zip(SITE_MATRIX["anomaly_key"], SITE_MATRIX["distance"], strict=True)]
zoom_map = ZOOM_VERDICTS.set_index(["anomaly_key", "distance"])["observable"]
SITE_MATRIX["T"] = [bool(zoom_map.get((k, d), False)) for k, d in zip(SITE_MATRIX["anomaly_key"], SITE_MATRIX["distance"], strict=True)]
SITE_MATRIX["v3_visible_best"] = SITE_MATRIX[["Z", "C", "D"]].any(axis=1)
SITE_MATRIX["v3_best"] = SITE_MATRIX[["Z", "C", "D", "L", "T"]].any(axis=1)
scored = SITE_MATRIX[~SITE_MATRIX["control"]]
count_rows = []
count_groups = list(scored.groupby(["distance", "family_class", "preset_role"]))
count_stage = report.start("COUNTS", groups=len(count_groups), scored_rows=len(scored))
for (dist, family, role), group in report.track(count_stage, count_groups, total=len(count_groups)):
    count_rows.append({"distance": dist, "family_class": family, "preset_role": role, "sites": len(group), **{c: int(group[c].sum()) for c in ("A", "B", "Z", "C", "D", "L", "T", "v2_best", "v3_visible_best", "v3_best")}})
COUNTS = pd.DataFrame(count_rows)
count_stage.done("MEASURED", rows=len(COUNTS))
RUN.write_text(RUN.dir("tables") / "counts.csv", COUNTS.to_csv(index=False), role="table")
RUN.write_text(RUN.dir("tables") / "site_matrix.csv", SITE_MATRIX.to_csv(index=False), role="table")
display(COUNTS)
print(f"[COUNTS] rows={len(COUNTS)} site_family={COUNTS[(COUNTS['distance'] == 'site') & (COUNTS['preset_role'] == 'family')][['family_class', 'sites', 'v2_best', 'v3_visible_best', 'L', 'T', 'v3_best']].to_dict(orient='records')}")

# %% [markdown]
# ### 7.2 Pre-Registered Target
#
# At the site range under the family preset, v3's best over the visible and thermal conditions must find at least the smaller of the family's site count and v2's best plus the declared gain, in every family; the visible-band best is reported beside it.

# %%
# judge the pre-registered target per family
part = COUNTS[(COUNTS["distance"] == "site") & (COUNTS["preset_role"] == "family")].copy()
part["required"] = np.minimum(part["sites"], part["v2_best"] + TARGET_GAIN)
part["met"] = part["v3_best"] >= part["required"]
TARGET = part[["family_class", "sites", "v2_best", "v3_visible_best", "L", "T", "v3_best", "required", "met"]].reset_index(drop=True)
TARGET_MET = bool(TARGET["met"].all()) and len(TARGET) == TRUTH_CHECK.loc[~TRUTH_CHECK["control"], "family_class"].nunique()
RUN.write_text(RUN.dir("tables") / "target.csv", TARGET.to_csv(index=False), role="table")
display(TARGET)
print(f"[TARGET] met={TARGET_MET} gain={TARGET_GAIN} families={TARGET.to_dict(orient='records')} recommendation={'keep v3' if TARGET_MET else 'drop or redesign v3 again'}")

# %% [markdown]
# ### 7.3 Noise-Only Find
#
# Protocol section 14 decides a find by a registered test: a site is found when its statistic rejects a null of the camera's own noise. The statistic is Section 5's rule with Section 11's host ring read as a number, the count of mask pixels whose change passes the ring's threshold. Its null is the site's healthy frame drawn twice through the sheet's camera chain (`dtlib.sensor_model.expose`); the damaged statistic is the median over `DD_FIND_DRAWS` pairs of a damaged and a healthy draw, and the null the same median over healthy pairs, `DD_NULL_DRAWS` times. The find reads section 6's target cells (`DD_FIND_SCOPE`).
#
# #### 7.3.1 Site Windows
#
# Each scored pair's window is its final mask and the ring drawn on the host its verdict was read with, cropped from both frames' linear buffers. The ring's pixel count and the noise-free count must equal the verdict's own, or the run stops.

# %%
# the names the acceptance and the close-out read from section 7.3, as they stand when the find is off
THERMAL_FIND_READ, THERMAL_FIND_NOTE = False, "the noise-only find is off (DD_FIND, a recorded decision)"
DD07, DD07_PASS, C1_COUNTS, C2_PASS, TARGET_TABLE, DECISION_PATH = pd.DataFrame(columns=["found", "p"]), None, {}, None, None, None
blockers = [] if FIND_ON else ["the noise-only find is off (DD_FIND, a recorded decision)"]
print(f"[FIND defaults] thermal_read={THERMAL_FIND_READ} dd07_reads={len(DD07)} dd07_pass={DD07_PASS} control_1={C1_COUNTS} control_2={C2_PASS} decision={DECISION_PATH} blockers={blockers}")


def draw_progress(stage: str, unit: str) -> Callable[[int, int], None]:
    """A draw loop's progress hook: a stage line in the progress log once DD_FIND_PROGRESS_S has passed since the last, so a live loop never reads as a stall."""
    last = [time.perf_counter()]

    def tick(done: int, total: int) -> None:
        if time.perf_counter() - last[0] >= FIND_PROGRESS_S:
            report.emit(f"[{stage} draws] unit={unit} done={done:,} of={total:,}")
            last[0] = time.perf_counter()
    return tick


print(f"[FIND progress] draw loops write a stage line at most every {FIND_PROGRESS_S:.0f} s to {report.PROGRESS_LOG or 'the cell output only'}")


print(f"[FIND switch] on={FIND_ON} scope={FIND_SCOPE} criterion={FIND_CRITERION} progress_s={FIND_PROGRESS_S}")

# %%
# read every in-scope pair's site window and check it against its verdict
if FIND_ON:
    SAMPLER.set_phase("find")
    SHEET_DOC = yaml.safe_load(V3_SHEET.read_text(encoding="utf-8"))
    CAMERA_NOISE = {"v2": damage_find.camera_noise(SHEET_DOC, "camera"), "v3": damage_find.camera_noise(SHEET_DOC, "telephoto")}
    FIND_RULE = {"quantile": float(os.environ.get("G1_12S_CONTRAST_QUANTILE", "0.99")), "change_min": float(os.environ.get("G1_12S_RGB_CHANGE_MIN", str(1 / 255))), "min_band_px": MIN_BAND_PX}
    RING_PX = {"band": int(os.environ.get("G1_12S_CONTRAST_BAND_PX", "24")), "gap": int(os.environ.get("G1_12S_CONTRAST_GAP_PX", "2"))}
    FIND_PAIRS = VERDICTS[[(d, r) in FIND_SCOPE for d, r in zip(VERDICTS["distance"], VERDICTS["preset_role"], strict=True)]].reset_index(drop=True)
    print(f"[FIND windows before] pairs={len(FIND_PAIRS)} scope={FIND_SCOPE} rule={FIND_RULE} ring_px={RING_PX} noise_v2={ {k: CAMERA_NOISE['v2'][k] for k in ('saturation_capacity_e', 'temporal_dark_noise_e', 'adc_bits')} } noise_v3={ {k: CAMERA_NOISE['v3'][k] for k in ('saturation_capacity_e', 'temporal_dark_noise_e', 'adc_bits')} }")
    WINDOWS, window_rows = {}, []
    window_stage = report.start("FIND WINDOWS", pairs=len(FIND_PAIRS), device=GRANTED.device_uuids[0])
    for row in report.track(window_stage, list(FIND_PAIRS.itertuples()), total=len(FIND_PAIRS)):
        info = PAIRS[row.pair]
        truth = HOST_TRUTH[row.anomaly_key] if info["decided_by"] == "section 11" else TRUTH[row.anomaly_key]
        w = damage_find.ring_window(info["root"], info, truth, band_px=RING_PX["band"], gap_px=RING_PX["gap"], xp=cp)
        noise_free = int(damage_find.ring_count(w["healthy_rgb"][None], w["damaged_rgb"][None], w["mask"], w["band"], **FIND_RULE)[0]) if w["window"] is not None else 0
        if w["window"] is not None and "healthy_linear" not in w:
            raise RuntimeError(f"{row.pair}: no HdrColor buffer; the find draws on the linear frame (DD_ANNOTATORS must carry HdrColor)")
        agree = w["band_pixels"] == int(row.contrast_band_pixels) and noise_free == int(row.contrast_pixels) and w["mask_pixels"] == int(row.damage_pixels)
        window_rows.append({"pair": row.pair, "mask_pixels": w["mask_pixels"], "band_pixels": w["band_pixels"], "verdict_band_pixels": int(row.contrast_band_pixels), "noise_free_count": noise_free, "verdict_contrast_pixels": int(row.contrast_pixels), "window": w["window"], "agrees": agree})
        if not agree:
            raise RuntimeError(f"{row.pair}: the window does not reproduce its verdict: {window_rows[-1]}")
        WINDOWS[row.pair] = w
    FIND_WINDOWS = pd.DataFrame(window_rows)
    RUN.write_text(RUN.dir("tables") / "find_windows.csv", FIND_WINDOWS.to_csv(index=False), role="table")
    window_stage.done("MEASURED", pairs=len(FIND_WINDOWS), with_window=int(FIND_WINDOWS["window"].notna().sum()), ring_under_floor=int((FIND_WINDOWS["band_pixels"] < MIN_BAND_PX).sum()))
    display(FIND_WINDOWS.head(12))
else:
    print("[FIND off] section 7.3 skipped: DD_FIND is off, the configuration of a record made before the noise-only find")

# %% [markdown]
# #### 7.3.2 Draws & Condition p
#
# Every draw is seeded from the project seed and the site's global id over site, vehicle, condition, preset, distance, render attempt, state and draw. A window with no mask pixel, or a ring under the floor, reads zero exactly and draws nothing. Each pair's crops, statistic and null draws are kept in `crops/`, and a pair already drawn under the same settings is read back instead of drawn again.

# %%
# draw each in-scope pair's statistic and null on the device and read its condition p
if FIND_ON:
    FIND_SETTINGS = {"find_draws": FIND_DRAWS, "null_draws": NULL_DRAWS, "exposure_scale": FIND_EXPOSURE_SCALE, "rule": FIND_RULE, "render_attempt": RENDER_ATTEMPT, "seed": run.PROJECT_SEED, "block": FIND_BLOCK, "chunk": FIND_CHUNK if FIND_BLOCK > 1 else None}
    FIND_DRAWN, find_rows = {}, []
    draw_stage = report.start("FIND DRAWS", pairs=len(FIND_PAIRS), find_draws=FIND_DRAWS, null_draws=NULL_DRAWS, chunk=FIND_CHUNK, block=FIND_BLOCK)
    for row in report.track(draw_stage, list(FIND_PAIRS.itertuples()), total=len(FIND_PAIRS)):
        gid = int(TRUTH[row.anomaly_key]["global_anomaly_id"])
        parts = (row.anomaly_key, row.vehicle, row.condition, row.preset, row.distance, RENDER_ATTEMPT)
        store = RUN.dir("crops") / f"{row.pair}__find.npz"
        started = time.perf_counter()
        if store.exists() and json.loads(str(np.load(store)["settings"])) == FIND_SETTINGS:
            held = np.load(store)
            got = {"observed": float(held["observed"]), "damaged": held["damaged"], "null": held["null"], "null_pairs": held["null_pairs"], "drawn": bool(held["drawn"]), "reason": str(held["reason"]) or None}
            state = "read back"
        else:
            got = damage_find.condition_draws(WINDOWS[row.pair], CAMERA_NOISE[row.vehicle], rule=FIND_RULE, exposure_scale=FIND_EXPOSURE_SCALE, find_draws=FIND_DRAWS, null_draws=NULL_DRAWS,
                                              seed_of=lambda kind, i, g=gid, p=parts: damage_find.draw_seed(run.PROJECT_SEED, g, p, kind, i), chunk=FIND_CHUNK, block=FIND_BLOCK,
                                              progress=draw_progress("FIND DRAWS", row.pair))
            w = WINDOWS[row.pair]
            crops = {k: cp.asnumpy(w[k]) for k in ("mask", "band", "healthy_linear", "damaged_linear") if k in w}
            temporary = store.with_name(f".{store.stem}.{os.getpid()}.tmp.npz")
            np.savez_compressed(temporary, settings=json.dumps(FIND_SETTINGS), observed=got["observed"], damaged=got["damaged"], null=got["null"], null_pairs=got["null_pairs"], drawn=got["drawn"], reason=got["reason"] or "", **crops)
            os.replace(temporary, store)
            state = "drawn" if got["drawn"] else "zero"
        FIND_DRAWN[row.pair] = got
        find_rows.append({"pair": row.pair, "anomaly_key": row.anomaly_key, "family_class": row.family_class, "distance": row.distance, "preset_role": row.preset_role, "vehicle": row.vehicle, "condition": row.condition, "control": bool(row.control),
                          "observed": got["observed"], "null_median": float(np.median(got["null"])), "null_p95": float(np.quantile(got["null"], 0.95)), "p_condition": decision_stats.noise_null_p(got["null"], got["observed"]),
                          "drawn": got["drawn"], "reason": got["reason"], "state": state, "seconds": round(time.perf_counter() - started, 2)})
        print(f"[FIND {row.pair}] vehicle={row.vehicle} observed={got['observed']:g} null_median={find_rows[-1]['null_median']:g} p={find_rows[-1]['p_condition']:.5f} state={state} seconds={find_rows[-1]['seconds']}", flush=True)
    FIND_CONDITIONS = pd.DataFrame(find_rows)
    RUN.write_text(RUN.dir("tables") / "find_conditions.csv", FIND_CONDITIONS.to_csv(index=False), role="table")
    draw_stage.done("MEASURED", pairs=len(FIND_CONDITIONS), drawn=int(FIND_CONDITIONS["drawn"].sum()), seconds=round(float(FIND_CONDITIONS["seconds"].sum()), 1))
    display(FIND_CONDITIONS.groupby(["vehicle", "condition"]).agg(pairs=("pair", "count"), drawn=("drawn", "sum"), p_min=("p_condition", "min")).reset_index())
else:
    print("[FIND off] section 7.3 skipped: DD_FIND is off, the configuration of a record made before the noise-only find")

# %% [markdown]
# #### 7.3.3 The Thermal Conditions
#
# L and T are read as a number on two noisy frames through the LWIR chain's own seeded noise (`dtlib.lwir_sensor`): the peak change over the site window over the quadrature sum of the two frames' standard deviations on the sourced annulus, each frame's noisy minus its clean apparent temperature. Each frame starts from the camera's steady state, so draws are independent, and the draws take the block form of the visible band. The rows join v3's conditions in every scope cell of the site.

# %%
# draw each in-scope site's wide and zoom thermal statistic and null, and add them to v3's conditions
if FIND_ON:
    thermal_rows, THERMAL_DRAWN = [], {}
    cells = sorted({(r.distance, r.preset_role, r.anomaly_key, r.family_class, bool(r.control)) for r in FIND_CONDITIONS.itertuples() if r.vehicle == "v3"})
    sites = sorted({(d, k) for d, _, k, _, _ in cells})
    thermal_stage = report.start("FIND THERMAL", sites=len(sites), conditions=2, find_draws=FIND_DRAWS, null_draws=NULL_DRAWS, block=FIND_BLOCK)
    for dist, key in report.track(thermal_stage, sites, total=len(sites)):
        gid = int(TRUTH[key]["global_anomaly_id"])
        for tag, cond in (("lwir", "L"), ("zoom", "T")):
            held = LWIR_RENDERED[(key, dist, tag)]
            started = time.perf_counter()
            THERMAL_DRAWN[(key, dist, cond)] = damage_find.lwir_condition_draws(
                lambda seed, c=held["cfg"]: lwir_sensor.LwirSensor(c, settings={**LWIR.settings, "seed": seed}), held["healthy"], held["damaged"], held["range_m"], held["window"], held["annulus"],
                find_draws=FIND_DRAWS, null_draws=NULL_DRAWS, seed_of=lambda kind, i, g=gid, p=(key, "v3", cond, "thermal", dist, RENDER_ATTEMPT): damage_find.draw_seed(run.PROJECT_SEED, g, p, kind, i), chunk=FIND_CHUNK, block=FIND_BLOCK,
                progress=draw_progress("FIND THERMAL", f"{key}:{dist}:{cond}"))
            got = THERMAL_DRAWN[(key, dist, cond)]
            print(f"[FIND thermal {key} {dist} {cond}] observed={got['observed']:.4f} null_median={float(np.median(got['null'])):.4f} p={decision_stats.noise_null_p(got['null'], got['observed']):.5f} drawn={got['drawn']} seconds={time.perf_counter() - started:.1f}", flush=True)
    for dist, role, key, family, control in cells:
        for cond in ("L", "T"):
            got = THERMAL_DRAWN[(key, dist, cond)]
            pair = f"{key}__{dist}__thermal__{cond}__{role}"
            FIND_DRAWN[pair] = got
            thermal_rows.append({"pair": pair, "anomaly_key": key, "family_class": family, "distance": dist, "preset_role": role, "vehicle": "v3", "condition": cond, "control": control, "observed": got["observed"],
                                 "null_median": float(np.median(got["null"])), "null_p95": float(np.quantile(got["null"], 0.95)), "p_condition": decision_stats.noise_null_p(got["null"], got["observed"]), "drawn": got["drawn"], "reason": got["reason"], "state": "drawn", "seconds": None})
    FIND_CONDITIONS = pd.concat([FIND_CONDITIONS, pd.DataFrame(thermal_rows)], ignore_index=True)
    RUN.write_text(RUN.dir("tables") / "find_conditions.csv", FIND_CONDITIONS.to_csv(index=False), role="table")
    THERMAL_FIND_READ = True
    THERMAL_FIND_NOTE = "L and T read with the quadrature-sum noise"
    thermal_stage.done("MEASURED", rows=len(thermal_rows), drawn=sum(r["drawn"] for r in thermal_rows))
    display(pd.DataFrame(thermal_rows).head(12))
else:
    print("[FIND off] section 7.3 skipped: DD_FIND is off, the configuration of a record made before the noise-only find")

# %% [markdown]
# #### 7.3.4 Vehicle Best, Holm & Census
#
# A vehicle's statistic at a site is its smallest condition p, read against the same smallest p over the null draws of every condition at once. Holm's step-down runs over each family's non-control sites for each vehicle at `DD_FIND_ALPHA`. Beside each site: its p, Holm level, the per-frame detection probability (the share of the damaged draws whose own smallest p, against the single-pair null draws, passes that level) with its Clopper-Pearson bounds, and the render floor, which is reported as not read with its reason. The planted fault follows in its own step.

# %%
# combine each site's conditions into its vehicle's best, run Holm per family and vehicle, and write the census
if FIND_ON:
    census_rows = []
    groups = list(FIND_CONDITIONS.groupby(["distance", "preset_role", "anomaly_key", "vehicle"]))
    best_stage = report.start("FIND BEST", sites=len(groups))
    for (dist, role, key, vehicle), group in report.track(best_stage, groups, total=len(groups)):
        pairs = group.set_index("condition")["pair"].to_dict()
        best = damage_find.min_p({c: FIND_DRAWN[p]["observed"] for c, p in pairs.items()}, {c: FIND_DRAWN[p]["null"] for c, p in pairs.items()})
        census_rows.append({"distance": dist, "preset_role": role, "anomaly_key": key, "vehicle": vehicle, "family_class": group["family_class"].iloc[0], "control": bool(group["control"].iloc[0]), "conditions": ";".join(sorted(pairs)),
                            "p": best["p"], "best_condition": best["best_condition"], "smallest_condition_p": best["statistic"]})
    CENSUS = pd.DataFrame(census_rows)
    holm_parts = []
    for (dist, role, family, vehicle), group in CENSUS[~CENSUS["control"]].groupby(["distance", "preset_role", "family_class", "vehicle"]):
        holm_parts.append(damage_find.holm_found(dict(zip(group["anomaly_key"], group["p"], strict=True)), FIND_ALPHA).rename(columns={"unit": "anomaly_key"}).assign(distance=dist, preset_role=role, vehicle=vehicle))
    HOLM = pd.concat(holm_parts, ignore_index=True) if holm_parts else pd.DataFrame(columns=["anomaly_key", "p_holm", "holm_level", "found", "distance", "preset_role", "vehicle"])
    CENSUS = CENSUS.merge(HOLM[["anomaly_key", "distance", "preset_role", "vehicle", "p_holm", "holm_level", "found"]], on=["anomaly_key", "distance", "preset_role", "vehicle"], how="left")
    probabilities = []
    for row in CENSUS.itertuples():
        if row.control:
            probabilities.append({})
            continue
        pairs = FIND_CONDITIONS[(FIND_CONDITIONS["anomaly_key"] == row.anomaly_key) & (FIND_CONDITIONS["vehicle"] == row.vehicle) & (FIND_CONDITIONS["distance"] == row.distance) & (FIND_CONDITIONS["preset_role"] == row.preset_role)].set_index("condition")["pair"].to_dict()
        probabilities.append(damage_find.frame_probability({c: FIND_DRAWN[p]["damaged"] for c, p in pairs.items()}, {c: FIND_DRAWN[p]["null_pairs"] for c, p in pairs.items()}, float(row.holm_level), design="one_look"))
    CENSUS["frame_probability"] = [p.get("probability") for p in probabilities]
    CENSUS["frame_probability_lower"] = [p.get("lower") for p in probabilities]
    CENSUS["frame_probability_upper"] = [p.get("upper") for p in probabilities]
    CENSUS["render_floor"] = "not read"
    CENSUS["render_floor_reason"] = "the unit of a site's change against the ladder's floor is not defined and no sealed residual_stage_ladder table exists; a census row, not a bar"
    CENSUS["thermal"] = "read" if THERMAL_FIND_READ else "unread"
    RUN.write_text(RUN.dir("tables") / "find_census.csv", CENSUS.to_csv(index=False), role="table")
    best_stage.done("MEASURED", sites=len(CENSUS), found={v: int(CENSUS[(CENSUS["vehicle"] == v) & ~CENSUS["control"]]["found"].fillna(False).sum()) for v in ("v2", "v3")})
    display(CENSUS)
else:
    print("[FIND off] section 7.3 skipped: DD_FIND is off, the configuration of a record made before the noise-only find")

# %% [markdown]
# #### 7.3.4.1 Planted Fault
#
# At each visible-band window the healthy linear frame carries the window's own threshold as a change on the site's own mask, the smallest registered damage contrast the rule calls visible there, before the noise draws. Each of `DD_PLANTS` seeded plants is read as the damaged frame is, against the window's null, at the site's Holm level; where fewer than `DD_PLANT_POWER` are found, the smallest multiple of the threshold found at that rate is the window's resolution. A thermal window has no damage mask, so the plant does not apply there.

# %%
# plant each window's threshold on its site's mask and read the share found, and the resolution where it falls short
if FIND_ON:
    plant_rows = []
    levels = CENSUS.set_index(["anomaly_key", "vehicle", "distance", "preset_role"])["holm_level"].to_dict()
    visible = FIND_CONDITIONS[~FIND_CONDITIONS["control"] & ~FIND_CONDITIONS["condition"].isin(["L", "T"])]
    plant_stage = report.start("PLANTED FAULT", windows=len(visible), plants=PLANTS, power=PLANT_POWER, max_multiple=PLANT_MAX_MULTIPLE)
    for row in report.track(plant_stage, list(visible.itertuples()), total=len(visible)):
        threshold = VERDICTS.set_index("pair").loc[row.pair, "contrast_threshold"]
        gid = int(TRUTH[row.anomaly_key]["global_anomaly_id"])
        preset = VERDICTS.set_index("pair").loc[row.pair, "preset"]
        got = damage_find.plant_power(WINDOWS[row.pair], CAMERA_NOISE[row.vehicle], float(threshold) if pd.notna(threshold) else None, FIND_DRAWN[row.pair]["null"], float(levels[(row.anomaly_key, row.vehicle, row.distance, row.preset_role)]),
                                      rule=FIND_RULE, exposure_scale=FIND_EXPOSURE_SCALE, find_draws=FIND_DRAWS, plants=PLANTS, power=PLANT_POWER, max_multiple=PLANT_MAX_MULTIPLE,
                                      seed_of=lambda kind, i, g=gid, p=(row.anomaly_key, row.vehicle, row.condition, preset, row.distance, RENDER_ATTEMPT): damage_find.draw_seed(run.PROJECT_SEED, g, p, kind, i), chunk=FIND_CHUNK, block=FIND_BLOCK,
                                          progress=draw_progress("PLANTED FAULT", row.pair))
        plant_rows.append({"pair": row.pair, "anomaly_key": row.anomaly_key, "vehicle": row.vehicle, "distance": row.distance, "preset_role": row.preset_role, "condition": row.condition, "applies": got["applies"], "reason": got["reason"],
                           "threshold": got.get("threshold"), "level": got.get("level"), "rate_at_threshold": got.get("rate_at_threshold"), "resolution_multiple": got["resolution_multiple"], "rates": json.dumps(got["rates"])})
    PLANT_TABLE = pd.DataFrame(plant_rows, columns=["pair", "anomaly_key", "vehicle", "distance", "preset_role", "condition", "applies", "reason", "threshold", "level", "rate_at_threshold", "resolution_multiple", "rates"])
    RUN.write_text(RUN.dir("tables") / "find_plants.csv", PLANT_TABLE.to_csv(index=False), role="table")


    def plant_summary(group: pd.DataFrame) -> str:
        """One census cell: each window's share found at its threshold and its resolution, or why the plant does not apply."""
        return ";".join(f"{r.condition}:{r.rate_at_threshold:.2f}@1x,res={r.resolution_multiple or 'beyond ' + str(PLANT_MAX_MULTIPLE)}x" if r.applies else f"{r.condition}:{r.reason}" for r in group.itertuples())


    summaries = {key: plant_summary(g) for key, g in PLANT_TABLE.groupby(["anomaly_key", "vehicle", "distance", "preset_role"])}
    CENSUS["plant"] = [summaries.get((r.anomaly_key, r.vehicle, r.distance, r.preset_role), "control" if r.control else "no visible window") for r in CENSUS.itertuples()]
    CENSUS["plant_thermal"] = ["not applicable: a thermal window has no damage mask" if r.vehicle == "v3" else "" for r in CENSUS.itertuples()]
    RUN.write_text(RUN.dir("tables") / "find_census.csv", CENSUS.to_csv(index=False), role="table")
    plant_stage.done("MEASURED", windows=len(PLANT_TABLE), applied=int(PLANT_TABLE["applies"].sum()), at_power=int((PLANT_TABLE["rate_at_threshold"].fillna(0) >= PLANT_POWER).sum()))
    display(PLANT_TABLE.head(20))
else:
    print("[FIND off] section 7.3 skipped: DD_FIND is off, the configuration of a record made before the noise-only find")

# %% [markdown]
# #### 7.3.5 DD-07, The Negative Controls
#
# Protocol section 15 reads DD-07 by Section 14's statistic and null: Holm's step-down over every control read, each control by v2 and by v3, at `DD_FIND_ALPHA`. It passes when none is found.

# %%
# run Holm over every negative-control read
if FIND_ON:
    control_reads = CENSUS[CENSUS["control"]]
    DD07 = damage_find.holm_found({f"{r.anomaly_key}:{r.vehicle}:{r.distance}:{r.preset_role}": r.p for r in control_reads.itertuples()}, FIND_ALPHA)
    DD07_PASS = bool(len(DD07)) and not bool(DD07["found"].any())
    RUN.write_text(RUN.dir("tables") / "dd07_controls.csv", DD07.to_csv(index=False), role="table")
    display(DD07)
    print(f"[DD-07] reads={len(DD07)} found={int(DD07['found'].sum()) if len(DD07) else 0} pass={DD07_PASS} smallest_p={float(DD07['p'].min()) if len(DD07) else None} thermal={'read' if THERMAL_FIND_READ else 'unread'}")
else:
    print("[FIND off] section 7.3 skipped: DD_FIND is off, the configuration of a record made before the noise-only find")

# %% [markdown]
# #### 7.3.6 Control 1, Each Pair Outside Its Footprint
#
# Every in-scope pair is compared outside its damage footprint, its ring and A6's edge band (the footprint dilated by 8 px plus the anti-aliasing radius each view's sidecar reads back). Byte identical there is a pass with no test. A pair that differs is read tile by tile against A6's margin for its view; a tile beyond it puts the pair in another renderer state, and the pair is invalid and rendered again. A pair within the margin is read with the frame as its unit (section 16): its largest tile |z| against the same largest |z| over whole-frame camera-noise draws of its healthy view, with Holm across those pairs.

# %%
# compare each pair outside its footprint, read the margin of the pairs that differ, and the frame reading of those within it
if FIND_ON:
    SAMPLER.set_phase("control_1")
    C1_ROWS = []
    c1_stage = report.start("CONTROL 1", pairs=len(FIND_PAIRS), aa_px=C1_AA_PX or "unread")
    for row in report.track(c1_stage, list(FIND_PAIRS.itertuples()), total=len(FIND_PAIRS)):
        info = PAIRS[row.pair]
        side = json.loads((info["root"] / f"{info['healthy_view']}.sidecar.json").read_text(encoding="utf-8"))
        side_d = json.loads((info["root"] / f"{info['damaged_view']}.sidecar.json").read_text(encoding="utf-8"))
        aa = float(C1_AA_PX) if C1_AA_PX else damage_find.aa_radius([side, side_d], C1_AA_SETTING)
        entry = {"pair": row.pair, "vehicle": row.vehicle, "anomaly_key": row.anomaly_key, "aa_px": aa, "aa_source": "DD_C1_AA_PX" if C1_AA_PX else C1_AA_SETTING}
        if aa is None:
            C1_ROWS.append({**entry, "state": "blocked", "reason": f"a view read back no {C1_AA_SETTING}"})
            continue
        mask = cp.asarray(np.load(info["root"] / f"{row.pair}__damage_mask.npy"))
        rgb_h = cp.asarray(np.load(info["root"] / side["buffers"]["rgb"]["path"]))
        rgb_d = cp.asarray(np.load(info["root"] / side_d["buffers"]["rgb"]["path"]))
        excluded = damage_find.excluded_region(mask.shape, mask, json.loads(row.projected_center_px) if isinstance(row.projected_center_px, str) else row.projected_center_px, float(row.projected_footprint_px), ring_px=RING_PX["band"], edge_px=C1_EDGE_PX, aa_px=aa)
        same = damage_find.outside_identical(rgb_h, rgb_d, excluded)
        entry.update({"outside_pixels": same["outside_pixels"], "differing_pixels": same["differing_pixels"]})
        if same["identical"]:
            C1_ROWS.append({**entry, "state": "identical"})
            continue
        ring = int(row.contrast_band_pixels) if int(row.damage_pixels) else 0
        margin = damage_find.a6_margin(ring or None, m=C1_A6_M, alpha=C1_A6_ALPHA, cap=C1_A6_CAP)
        tile_side = max(1, int(round(math.sqrt(ring or C1_NO_SITE_RING_PX))))
        keep = ~excluded
        grid = damage_find.tiles(mask.shape, keep, tile_side)
        lin_h = cp.asarray(np.load(info["root"] / side["buffers"]["HdrColor"]["path"]))[..., :3].astype(cp.float64)
        lin_d = cp.asarray(np.load(info["root"] / side_d["buffers"]["HdrColor"]["path"]))[..., :3].astype(cp.float64)
        disp_h, disp_d = damage_find.noise_free_display(lin_h, CAMERA_NOISE[row.vehicle], FIND_EXPOSURE_SCALE), damage_find.noise_free_display(lin_d, CAMERA_NOISE[row.vehicle], FIND_EXPOSURE_SCALE)
        bias = damage_find.tile_bias(disp_h, disp_d, keep, damage_find.camera_sigma(disp_h.astype(cp.float64), CAMERA_NOISE[row.vehicle]), grid)
        entry.update({"margin_sigma": margin, "tile_px": tile_side, "tiles": len(grid), "largest_tile_bias": float(np.abs(bias).max()) if len(bias) else 0.0})
        if len(bias) and float(np.abs(bias).max()) > margin:
            C1_ROWS.append({**entry, "state": "invalid", "tiles_beyond_margin": int((np.abs(bias) > margin).sum())})
            continue
        gid = int(TRUTH[row.anomaly_key]["global_anomaly_id"])
        differing = cp.any(rgb_h[..., :3] != rgb_d[..., :3], axis=-1) & keep
        tested = damage_find.tiles(mask.shape, differing, tile_side)
        frame = damage_find.control1_frame(lin_h, lin_d, keep, tested, CAMERA_NOISE[row.vehicle], exposure_scale=FIND_EXPOSURE_SCALE, draws=C1_DRAWS,
                                           seed_of=lambda kind, i, g=gid, p=(row.anomaly_key, row.vehicle, row.condition, row.preset, row.distance, RENDER_ATTEMPT): damage_find.draw_seed(run.PROJECT_SEED, g, p, kind, i), chunk=C1_CHUNK, block=C1_BLOCK,
                                               progress=draw_progress("CONTROL 1", row.pair))
        C1_ROWS.append({**entry, "state": "within margin", "tested_tiles": frame["tiles"], "frame_statistic": frame["observed"], "p": frame["p"]})
        cp.get_default_memory_pool().free_all_blocks()
    CONTROL_1 = pd.DataFrame(C1_ROWS)
    read = CONTROL_1[CONTROL_1["state"] == "within margin"] if len(CONTROL_1) else CONTROL_1
    C1_HOLM = damage_find.holm_found(dict(zip(read["pair"], read["p"], strict=True)), FIND_ALPHA) if len(read) else pd.DataFrame(columns=["unit", "p", "p_holm", "holm_level", "found"])
    CONTROL_1 = CONTROL_1.merge(C1_HOLM.rename(columns={"unit": "pair"})[["pair", "p_holm", "found"]], on="pair", how="left")
    C1_COUNTS = CONTROL_1["state"].value_counts().to_dict() if len(CONTROL_1) else {}
    C1_FLAGGED = int(CONTROL_1["found"].fillna(False).sum()) if len(CONTROL_1) else 0
    C1_PASS = None if C1_COUNTS.get("blocked") else (C1_COUNTS.get("invalid", 0) == 0 and C1_FLAGGED == 0)
    RUN.write_text(RUN.dir("tables") / "control_1.csv", CONTROL_1.to_csv(index=False), role="table")
    c1_stage.done("MEASURED", states=C1_COUNTS, flagged=C1_FLAGGED, passed=C1_PASS)
    display(CONTROL_1.head(20))
else:
    print("[FIND off] section 7.3 skipped: DD_FIND is off, the configuration of a record made before the noise-only find")

# %% [markdown]
# #### 7.3.7 Control 2, Healthy Against Itself
#
# Each vehicle's healthy site views rendered in a second launch are compared with the first at every site window on the encoded frames. Byte identical is a pass with no test; every window that differs is read by the site statistic, the second healthy frame in the damaged frame's place, with Holm across them all, and each must read not found.

# %%
# compare the two healthy launches at every in-scope window and read the windows that differ
if FIND_ON:
    c2_rows = []
    c2_stage = report.start("CONTROL 2", pairs=len(FIND_PAIRS), rendered=CONTROL2)
    for row in report.track(c2_stage, list(FIND_PAIRS.itertuples()), total=len(FIND_PAIRS)):
        info = PAIRS[row.pair]
        repeat = REPEAT_LAUNCH.get(info["healthy_view"])
        if repeat is None:
            c2_rows.append({"pair": row.pair, "state": "not rendered"})
            continue
        root_b = RESULTS[repeat].out_dir
        side_a = json.loads((info["root"] / f"{info['healthy_view']}.sidecar.json").read_text(encoding="utf-8"))
        side_b = json.loads((root_b / f"{info['healthy_view']}.sidecar.json").read_text(encoding="utf-8"))
        rgb_a = np.load(info["root"] / side_a["buffers"]["rgb"]["path"])
        rgb_b = np.load(root_b / side_b["buffers"]["rgb"]["path"])
        w = WINDOWS[row.pair]
        if damage_find.window_identical(rgb_a, rgb_b, w["window"]):
            c2_rows.append({"pair": row.pair, "state": "identical", "window": w["window"]})
            continue
        if w["window"] is None:
            c2_rows.append({"pair": row.pair, "state": "differs, no window", "window": None, "p": 1.0})
            continue
        r0, r1, c0, c1 = w["window"]
        repeat_linear = cp.asarray(np.load(root_b / side_b["buffers"]["HdrColor"]["path"])[r0:r1, c0:c1, :3]).astype(cp.float64)
        gid = int(TRUTH[row.anomaly_key]["global_anomaly_id"])
        got = damage_find.condition_draws({**w, "damaged_linear": repeat_linear}, CAMERA_NOISE[row.vehicle], rule=FIND_RULE, exposure_scale=FIND_EXPOSURE_SCALE, find_draws=FIND_DRAWS, null_draws=NULL_DRAWS,
                                          seed_of=lambda kind, i, g=gid, p=(row.anomaly_key, row.vehicle, row.condition, row.preset, row.distance, RENDER_ATTEMPT, "control_2"): damage_find.draw_seed(run.PROJECT_SEED, g, p, kind, i), chunk=FIND_CHUNK, block=FIND_BLOCK,
                                          progress=draw_progress("CONTROL 2", row.pair))
        c2_rows.append({"pair": row.pair, "state": "differs", "window": w["window"], "observed": got["observed"], "p": decision_stats.noise_null_p(got["null"], got["observed"])})
    CONTROL_2 = pd.DataFrame(c2_rows)
    differs = CONTROL_2[CONTROL_2["state"].str.startswith("differs")] if len(CONTROL_2) else CONTROL_2
    C2_HOLM = damage_find.holm_found(dict(zip(differs["pair"], differs["p"], strict=True)), FIND_ALPHA) if len(differs) else pd.DataFrame(columns=["unit", "p", "p_holm", "holm_level", "found"])
    CONTROL_2 = CONTROL_2.merge(C2_HOLM.rename(columns={"unit": "pair"})[["pair", "p_holm", "found"]], on="pair", how="left")
    C2_PASS = None if (CONTROL_2["state"] == "not rendered").any() else not bool(CONTROL_2["found"].fillna(False).any())
    RUN.write_text(RUN.dir("tables") / "control_2.csv", CONTROL_2.to_csv(index=False), role="table")
    c2_stage.done("MEASURED", states=CONTROL_2["state"].value_counts().to_dict(), passed=C2_PASS)
    display(CONTROL_2.head(20))
else:
    print("[FIND off] section 7.3 skipped: DD_FIND is off, the configuration of a record made before the noise-only find")

# %% [markdown]
# #### 7.3.8 Detection Target
#
# Q2-B1, one pooled claim: v3's best finds more of the release's non-control sites than v2's best, by the exact one-sided McNemar test that `dtlib.decision_stats.decide` reads as a sign flip over one row per site. It is decided once, only when the find reads every condition, DD-07 passes, control 1 leaves no pair invalid or flagged and control 2 passes; otherwise the per-site table is written and the reason printed. Each family's count with its exact interval is reported beside it as exploratory.

# %%
# write the per-site table, decide Q2-B1 when every precondition holds, and report the families
if FIND_ON:
    target_cell = CENSUS[(CENSUS["distance"] == "site") & (CENSUS["preset_role"] == "family") & ~CENSUS["control"]]
    SITE_FOUND = target_cell.pivot_table(index=["anomaly_key", "family_class"], columns="vehicle", values="found", aggfunc="max").reset_index().rename(columns={"v2": "found_v2", "v3": "found_v3"})
    TARGET_TABLE = damage_find.mcnemar_table(POPULATION["units"] if RUN_MODE == "full" else sorted(SITE_FOUND["anomaly_key"]), dict(zip(SITE_FOUND["anomaly_key"], SITE_FOUND["found_v2"].fillna(False), strict=True)), dict(zip(SITE_FOUND["anomaly_key"], SITE_FOUND["found_v3"].fillna(False), strict=True)))
    TARGET_TABLE_PATH = RUN.dir("tables") / "q2_b1_sites.csv"
    RUN.write_text(TARGET_TABLE_PATH, TARGET_TABLE.to_csv(index=False), role="table")
    FAMILIES = damage_find.family_intervals(SITE_FOUND.fillna(False), design="one_look")
    RUN.write_text(RUN.dir("tables") / "find_families.csv", FAMILIES.to_csv(index=False), role="table")
    blockers = [why for ok, why in ((THERMAL_FIND_READ, THERMAL_FIND_NOTE), (DD07_PASS, "DD-07 did not pass"), (C1_PASS, f"control 1 {C1_COUNTS}"), (C2_PASS, "control 2 did not pass"), (RUN_MODE == "full", f"run mode {RUN_MODE}")) if not ok]
    DECISION_PATH = None
    if not blockers:
        DECISION = decision_stats.decide(FIND_CRITERION, TARGET_TABLE_PATH, 1)
        DECISION_PATH = decision_stats.write_decision(DECISION)
        print(f"[Q2-B1] reading={DECISION.reading} p={DECISION.p:.5f} estimate={DECISION.estimate:.4f} lower={DECISION.lower:.4f} upper={DECISION.upper:.4f} decision={DECISION_PATH}")
    display(FAMILIES)
    print(f"[TARGET find] discordant={damage_find.discordant(TARGET_TABLE)} decided={DECISION_PATH is not None} blockers={blockers or 'none'} table={TARGET_TABLE_PATH}")
else:
    print("[FIND off] section 7.3 skipped: DD_FIND is off, the configuration of a record made before the noise-only find")

# %% [markdown]
# ## 8. Figures
#
# Every figure is drawn by `observatory.damage_figures` from this run's own tables, pair frames and renders, so the report redraws the same pictures from the same bytes. Each image states its display gain; a gain multiplies the captured 8-bit codes and never changes a verdict.
#
# ### 8.1 Detection Matrix
#
# Every site against each camera and lighting state at both distances, coloured by the rule's verdict, grouped by family and ordered by size; the bottom row reads how many of the non-control sites each column finds.

# %%
# draw the detection matrix from this run's tables
SAMPLER.set_phase("figures")
FIG_RUN = RUN.dir("tables").parent
FIG_TABLES = damage_figures.load_tables(FIG_RUN)
print(f"[MATRIX before] run={FIG_RUN} sites={FIG_TABLES['site_matrix']['anomaly_key'].nunique()} distances={list(DISTANCES)} bracket={bracket}")
MATRIX_COLUMNS = [*damage_figures.COLUMNS, ("T", "v3 thermal\nzoom")]
fig, side = damage_figures.detection_matrix(FIG_TABLES, {d: DISTANCES[d]["radius_m"] for d in DISTANCES}, bracket, columns=MATRIX_COLUMNS, thermal={"L": "lwir_verdicts", "T": "zoom_verdicts"},
                                             titles={"survey": f"survey: inspector on the {SURVEY_M:.1f} m sphere", "site": f"site range: inspector {SITE_RANGE_M:g} m from each site"}, footprint_gate=False)
FIGURE_MATRIX = figures.publish(fig, RUN.dir("figures") / "detection_matrix.png", subject="every damage site against each camera and lighting state at the survey ring and the site range, by the fault pack's observability and LWIR rules", sidecar={**side, "counts": COUNTS.to_dict(orient="records"), "target": TARGET.to_dict(orient="records")}, dpi=FIGURE_DPI)
print(f"[MATRIX] {FIGURE_MATRIX} cells={len(side['cells'])} visible={sum(c['status'] == 'visible' for c in side['cells'])}")

# %% [markdown]
# ### 8.2 Sites To Show
#
# Per family the largest site, and the smallest perforation v3's visible band finds when it differs, each at the site range under its family preset.

# %%
# choose the sites of the side-by-side crops by rule
family_sites = SITE_MATRIX[(SITE_MATRIX["distance"] == "site") & (SITE_MATRIX["preset_role"] == "family") & ~SITE_MATRIX["control"]].merge(TRUTH_CHECK[["anomaly_key", "characteristic_size_m"]], on="anomaly_key")
print(f"[CROP SITES before] candidates={len(family_sites)} families={sorted(family_sites['family_class'].unique())}")
choices = []
site_groups = list(family_sites.groupby("family_class"))
crop_site_stage = report.start("CROP SITES", families=len(site_groups))
for family, group in report.track(crop_site_stage, site_groups, total=len(site_groups)):
    group = group.sort_values("characteristic_size_m")
    choices.append({"family_class": family, "role": "largest", "anomaly_key": group.iloc[-1]["anomaly_key"], "size_mm": float(group.iloc[-1]["characteristic_size_m"]) * 1e3})
    resolved = group[group["v3_visible_best"]]
    if family == "film_perforation" and len(resolved) and resolved.iloc[0]["anomaly_key"] != group.iloc[-1]["anomaly_key"]:
        choices.append({"family_class": family, "role": "smallest v3 finds", "anomaly_key": resolved.iloc[0]["anomaly_key"], "size_mm": float(resolved.iloc[0]["characteristic_size_m"]) * 1e3})
CROP_SITES = pd.DataFrame(choices)
crop_site_stage.done("MEASURED", rows=len(CROP_SITES))
display(CROP_SITES.round(3))
print(f"[CROP SITES] rows={len(CROP_SITES)} keys={CROP_SITES['anomaly_key'].tolist()}")

# %% [markdown]
# #### 8.2.1 Same Damage, Same Distance
#
# One row per chosen site: v2's best frame and v3's best frame of the same patch of surface, the dashed circle at the damage's true size and the solid outline on its labelled pixels, then where each frame changed from healthy to damaged on one shared scale.

# %%
# draw the side-by-side crops
print(f"[SITE CROPS before] rows={len(CROP_SITES)} crop_width_m={CROP_WIDTH_M} distance=site")
fig, side = damage_figures.site_crops(FIG_RUN, FIG_TABLES, CROP_SITES["anomaly_key"].tolist(), CROP_WIDTH_M, CROP_SIZE_MARGIN, distance="site")
CROPS = pd.DataFrame(side["crops"])
FIGURE_CROPS = figures.publish(fig, RUN.dir("figures") / "site_crops.png", subject="the same damage at the same site range through v2's best and v3's best, at equal physical width with the true outline and the change map", sidecar={**side, "sites": CROP_SITES.to_dict(orient="records")}, dpi=FIGURE_DPI)
display(CROPS.round(3))
print(f"[SITE CROPS] {FIGURE_CROPS} panels={len(CROPS)}")

# %% [markdown]
# ### 8.3 Where The Zoom Looks
#
# The v2 frame at the site range with the whole v3 telephoto field drawn on it, beside v3's best frame of the same site with a magnified patch, so the scale of the zoom is plain. The site is the largest one v3 finds in the first family of `DD_FIELD_FAMILIES` that has one.

# %%
# draw the telephoto field inside the navigation frame
found = family_sites[family_sites["v3_visible_best"]]
print(f"[FIELD before] found_by_v3={len(found)} family_order={FIELD_FAMILIES}")
if found.empty and RUN_MODE == "test":
    # DD_TEST_SITES hold no v3 find (21be74 found none of A0503 or A0510), so test mode's structural pass draws the field on its largest family site
    found = family_sites
    print(f"[FIELD test] no v3 find among the test sites {sorted(family_sites['anomaly_key'])}; test mode draws the largest family site instead")
if found.empty:
    raise RuntimeError("v3's visible band finds no non-control site at the site range, so the field-scale figure has no site to show")
found = found.assign(order=found["family_class"].map({f: i for i, f in enumerate(FIELD_FAMILIES)}).fillna(len(FIELD_FAMILIES))).sort_values(["order", "characteristic_size_m"], ascending=[True, False])
FIELD_KEY = found.iloc[0]["anomaly_key"]
fig, side = damage_figures.field_scale(FIG_RUN, FIG_TABLES, FIELD_KEY, CROP_WIDTH_M, {k: v["focal_mm"] for k, v in OPTICS.items()}, distance="site")
FIGURE_FIELD = figures.publish(fig, RUN.dir("figures") / "field_scale.png", subject="the v3 telephoto field drawn inside the v2 navigation frame at the site range, beside the telephoto frame", sidecar=side, dpi=FIGURE_DPI)
print(f"[FIELD] {FIGURE_FIELD} site={FIELD_KEY} range_m={side['range_m']:.2f} telephoto_area_fraction_of_nav={side['box_area_fraction']:.4f}")

# %% [markdown]
# ### 8.4 Light Where It Is Needed
#
# The largest crater under the shadow preset, where the sunshield shades the mirror: the zoom without its own light, the zoom with its strobes, v2 with its floods and v2 dark, all at one display gain, with the captured codes along the row through the site.

# %%
# draw the shadowed crater four ways with its profile
shadow_sites = SITE_MATRIX[(SITE_MATRIX["preset_role"] == "shadow") & (SITE_MATRIX["distance"] == "site") & ~SITE_MATRIX["control"]].merge(TRUTH_CHECK[["anomaly_key", "characteristic_size_m"]], on="anomaly_key").sort_values("characteristic_size_m", ascending=False)
print(f"[SHADOW CRATER before] shadow_sites={shadow_sites['anomaly_key'].tolist()} preset={SHADOW_PRESET} width_m={SHADOW_CROP_WIDTH_M}")
if shadow_sites.empty:
    raise RuntimeError(f"no non-control site was rendered under the shadow preset {SHADOW_PRESET}, so the shadow figure has nothing to show")
SHADOW_KEY = shadow_sites.iloc[0]["anomaly_key"]
fig, side = damage_figures.shadow_crater(FIG_RUN, FIG_TABLES, SHADOW_KEY, SHADOW_PRESET, SHADOW_CROP_WIDTH_M, distance="site")
FIGURE_SHADOW = figures.publish(fig, RUN.dir("figures") / "shadow_crater.png", subject="one mirror crater in the sunshield's shadow at the site range through the zoom without and with strobes and v2 with and without floods", sidecar=side, dpi=FIGURE_DPI)
display(pd.DataFrame(side["panels"]).round(3))
print(f"[SHADOW CRATER] {FIGURE_SHADOW} site={SHADOW_KEY} display_gain={side['display_gain']}")

# %% [markdown]
# ### 8.4.1 Wide Lens Against Zoom
#
# The listed perforations and tear through v3's wide LWIR camera and through the thermal zoom at the site range, damaged apparent temperature and change from healthy, over the same physical half-width.

# %%
# draw the wide thermal lens beside the zoom for the listed sites
w_rows = []
listed = [k for k in ZOOM_WINDOW_SITES if k in set(ZOOM_VERDICTS["anomaly_key"])]
window_stage = report.start("WINDOW FIGURES", sites=len(listed), rows_per_figure=ZOOM_WINDOW_ROWS)
for key in report.track(window_stage, listed, total=len(listed)):
    pick = {name: frame[(frame["anomaly_key"] == key) & (frame["distance"] == "site")].iloc[0] for name, frame in (("wide", LWIR_VERDICTS), ("zoom", ZOOM_VERDICTS))}
    w_rows.append({"anomaly_key": key, "family_class": TRUTH[key]["family_class"], "characteristic_size_m": float(TRUTH[key]["characteristic_size_m"]),
                   **{name: {"file": r["window_file"], "lens": r["lens"], "focal_length_m": float(r["focal_length_m"]), "range_m": SITE_RANGE_M, "margin": float(r["margin"]), "observable": bool(r["observable"])} for name, r in pick.items()}})
FIGURE_WINDOWS = []
for n in range(0, len(w_rows), ZOOM_WINDOW_ROWS):
    fig, side = tzf.thermal_windows(RUN.dir("pairs"), w_rows[n:n + ZOOM_WINDOW_ROWS], ZOOM_HALF_WIDTH_M)
    FIGURE_WINDOWS.append(figures.publish(fig, RUN.dir("figures") / f"thermal_windows_{n // ZOOM_WINDOW_ROWS + 1}.png", subject="the wide LWIR camera beside the thermal zoom at the site range for the listed sites", sidecar=side, dpi=FIGURE_DPI))
print(f"[WINDOW FIGURES] {FIGURE_WINDOWS} sites={listed}")
window_stage.done(figures=len(FIGURE_WINDOWS))

# %% [markdown]
# ### 8.5 Vehicle Sheet
#
# v2 and v3 from the same camera, whole and around the payload deck, each new part numbered at its recorded mount projected through the rendered camera, with a legend of what each part does and its key number.

# %%
# draw the vehicle sheet with numbered mounts and the legend
standoff_median = float(LOS[LOS["distance"] == "site"]["range_to_site_m"].median())
lwir_gsd_mm = LWIR_CAMERA["pixel_pitch_m"] / LWIR_CAMERA["focal_length_m"] * standoff_median * 1e3
spot_positions = [s["position_body_m"] for s in ENG_V3["payload_v3"]["spots"]]
CALLOUTS = [{"number": 1, "label": "Telephoto pair", "points": [V3_CAMERAS["PortTelephoto"]["position_body_m"], V3_CAMERAS["StarboardTelephoto"]["position_body_m"]], "text": f"{OPTICS['v3']['focal_mm']:.0f} mm zoom, {OPTICS['v3']['ifov_rad'] * standoff_median * 1e3:.2f} mm per pixel at {standoff_median:.0f} m"},
            {"number": 2, "label": "LWIR pair", "points": [V3_CAMERAS["UpperLWIR"]["position_body_m"], V3_CAMERAS["LowerLWIR"]["position_body_m"]], "text": f"thermal {LWIR_CAMERA['resolution_pixels'][0]} by {LWIR_CAMERA['resolution_pixels'][1]}, {lwir_gsd_mm:.0f} mm per pixel at {standoff_median:.0f} m"},
            {"number": 3, "label": "Strobe heads", "points": spot_positions, "text": f"{len(spot_positions)} heads, {SELECTION['spot']['pulse_s'] * 1e3:.1f} ms pulse synchronised to the zoom exposure"},
            {"number": 4, "label": "Navigation pair", "points": [V3_CAMERAS["PortNavigation"]["position_body_m"], V3_CAMERAS["StarboardNavigation"]["position_body_m"]], "text": f"kept from v2: {OPTICS['v2']['focal_mm']:.0f} mm wide field, {OPTICS['v2']['ifov_rad'] * standoff_median * 1e3:.1f} mm per pixel at {standoff_median:.0f} m", "new": False},
            {"number": 5, "label": "Thermal zoom", "points": [ZOOM_CAMERA["position_body_m"]], "text": f"{ZOOM_CFG.focal_length_m * 1e3:.1f} mm thermal lens, {ZOOM_CFG.pixel_pitch_m / ZOOM_CFG.focal_length_m * standoff_median * 1e3:.1f} mm per pixel at {standoff_median:.0f} m, focused there"}]
print(f"[SHEET FIGURE before] assets={list(assets)} callouts={[c['label'] for c in CALLOUTS]} mounts={sum(len(c['points']) for c in CALLOUTS)} standoff_median_m={standoff_median:.2f}")
fig, side = damage_figures.vehicle_sheet(RESULTS["vehicle_sheet"].out_dir, CALLOUTS)
FIGURE_SHEET = figures.publish(fig, RUN.dir("figures") / "vehicle_sheet.png", subject="v2 and v3 from the same front three-quarter camera, whole and around the payload deck, with the new parts numbered at their recorded mounts", sidecar={**side, "camera": SHEET_VIEWS[0], "presentation_lighting": {"sun_from": sun_from.round(4).tolist(), "dome_radiance": dome_radiance, "fill_fraction": SHEET_FILL_FRACTION}}, dpi=FIGURE_DPI)
print(f"[SHEET FIGURE] {FIGURE_SHEET} detail_window_px={side['detail_window_px']}")

# %% [markdown]
# ## 9. Acceptance & Close-Out
#
# ### 9.1 Acceptance
#
# The run is accepted when every frame rendered as declared, the aim held, every pair has a verdict, every site is in frame or recorded occluded, the poses respect the keep-out shell, no control is visible, every site has an LWIR verdict, both sheet renders exist and the card's memory stayed clean. The detection counts and the target are findings.

# %%
# record the acceptance criteria
SAMPLER.set_phase("acceptance")
ECC_END = ecc_snapshot("end")
ECC = pd.DataFrame([ECC_START, ECC_END])
RUN.write_text(RUN.dir("tables") / "ecc.csv", ECC.to_csv(index=False), role="table")
uncorrected_rise = int(ECC_END["ecc.errors.uncorrected.volatile.total"]) - int(ECC_START["ecc.errors.uncorrected.volatile.total"]) if ECC_START["ecc.errors.uncorrected.volatile.total"].isdigit() and ECC_END["ecc.errors.uncorrected.volatile.total"].isdigit() else None
expected_pairs = sum(len(CONDITIONS[n]) for n in CONDITIONS) * len(COMBOS)
in_frame_or_occluded = bool((VERDICTS["status"] != "out_of_frame").all())
sheet_frames = FRAMES[FRAMES["launch"] == "vehicle_sheet"]
ACCEPT.record("DD-01", "Every frame rendered path traced at the declared samples, every declared view present", passed=bool((FRAMES["renderer"] == "PathTracing").all() and (FRAMES["effective_spp"] == TOTAL_SPP).all()) and len(FRAMES) == sum(len(r["views"]) for r in REQUESTS.values()), measured=f"frames={len(FRAMES)} spp={sorted(FRAMES['effective_spp'].unique().tolist())}", evidence="tables/frames.csv")
ACCEPT.record("DD-02", "Both aim candidates hold the camera aim within tolerance at every pose", passed=all(r["worst_error_deg"] <= r["tolerance_deg"] for r in RECEIPTS.values()), measured=f"worst={ {k: r['worst_error_deg'] for k, r in RECEIPTS.items()} }", evidence="stages/aim_*_receipt.json")
ACCEPT.record("DD-03", "Every frame matches its declared pose and variant selections", passed=bool(FRAMES["pose_ok"].all() and FRAMES["variants_ok"].all()), measured=f"pose_ok={int(FRAMES['pose_ok'].sum())} variants_ok={int(FRAMES['variants_ok'].sum())} of {len(FRAMES)}", evidence="tables/frames.csv")
ACCEPT.record("DD-04", "Every pair of every site, distance, preset and visible-band condition has a verdict", passed=len(VERDICTS) == expected_pairs and bool(VERDICTS["status"].notna().all()), measured=f"pairs={len(VERDICTS)} expected={expected_pairs}", evidence="tables/verdicts.csv")
ACCEPT.record("DD-05", "Every site is in frame for every camera, or recorded occluded with ray evidence", passed=in_frame_or_occluded and bool(LWIR_VERDICTS["in_frame"].all()) and bool(ZOOM_VERDICTS["in_frame"].all()), measured=f"out_of_frame={int((VERDICTS['status'] == 'out_of_frame').sum())} occluded={int((VERDICTS['status'] == 'occluded').sum())} lwir_in_frame={int(LWIR_VERDICTS['in_frame'].sum())} of {len(LWIR_VERDICTS)}", evidence="tables/verdicts.csv, tables/lwir_verdicts.csv")
ACCEPT.record("DD-06", "Every pose lies outside the keep-out shell and carries its line-of-sight record", passed=bool((LOS["keep_out_distance_m"] > KEEP_OUT_M).all()) and len(LOS) == len(SITES) * len(DISTANCES), measured=f"keep_out_min_m={LOS['keep_out_distance_m'].min():.3f} keep_out_m={KEEP_OUT_M:.3f} clear={int(LOS['clear'].sum())} of {len(LOS)}", evidence="stages/line_of_sight.csv")
if FIND_ON:
    ACCEPT.record("DD-07", "Holm's step-down over every negative-control read, each control by v2 and by v3, finds none at DD_FIND_ALPHA (protocol section 15)", passed=DD07_PASS if THERMAL_FIND_READ else None, measured=f"reads={len(DD07)} found={int(DD07['found'].sum()) if len(DD07) else 0} smallest_p={float(DD07['p'].min()) if len(DD07) else None} alpha={FIND_ALPHA} thermal={'read' if THERMAL_FIND_READ else THERMAL_FIND_NOTE} section5_visible_controls={int(VERDICTS.loc[VERDICTS['control'], 'observable_positive'].sum())}", evidence="tables/dd07_controls.csv, tables/find_census.csv")
else:
    ACCEPT.record("DD-07", "No negative control is visible in any condition, distance or preset", passed=not bool(VERDICTS.loc[VERDICTS["control"], "observable_positive"].any()) and not bool(SITE_MATRIX.loc[SITE_MATRIX["control"], ["L", "T"]].any().any()), measured=f"control_pairs={int(VERDICTS['control'].sum())} visible={int(VERDICTS.loc[VERDICTS['control'], 'observable_positive'].sum())} find=off", evidence="tables/verdicts.csv")
ACCEPT.record("DD-08", "Every non-control site has a wide and a zoom thermal verdict at both distances", passed=len(LWIR_VERDICTS) == len(LOS) == len(ZOOM_VERDICTS) and bool(LWIR_VERDICTS["status"].notna().all()) and bool(ZOOM_VERDICTS["status"].notna().all()), measured=f"lwir={len(LWIR_VERDICTS)} poses={len(LOS)} statuses={LWIR_VERDICTS['status'].value_counts().to_dict()}", evidence="tables/lwir_verdicts.csv")
ACCEPT.record("DD-09", "Both vehicle-sheet renders are path traced at the declared samples", passed=len(sheet_frames) == len(assets) and bool((sheet_frames["renderer"] == "PathTracing").all() and (sheet_frames["effective_spp"] == TOTAL_SPP).all()), measured=f"sheet_frames={len(sheet_frames)}", evidence="tables/frames.csv")
ACCEPT.record("DD-10", "The granted card's uncorrected ECC count did not rise during the run", passed=uncorrected_rise == 0, measured=f"start={ECC_START['ecc.errors.uncorrected.volatile.total']} end={ECC_END['ecc.errors.uncorrected.volatile.total']} corrected_end={ECC_END['ecc.errors.corrected.volatile.total']} mode={ECC_END['ecc.mode.current']}", evidence="tables/ecc.csv")
site_zoom = ZOOM_VERDICTS[ZOOM_VERDICTS["distance"] == "site"]
ACCEPT.record("DD-11", "The thermal zoom is the swept lens focused at the site range and every site lies in its frame at every site-range pose", passed=ZOOM_OK and len(site_zoom) == len(SITES) and bool(site_zoom["in_frame"].all()), measured=f"identity={ZOOM_IDENTITY} in_frame={int(site_zoom['in_frame'].sum())} of {len(SITES)}", evidence="tables/zoom_verdicts.csv")
display(ACCEPT.frame())
ACCEPTANCE_PATH = RUN.write_json(RUN.dir("reports") / "acceptance.json", ACCEPT.payload(), role="report")
# every criterion's verdict as a gate row of a lane run; one recorded blocked is one the run could not judge
LANE.phase("acceptance")
lane_stage = report.start("LANE GATES", criteria=len(ACCEPT.payload()["criteria"]), units_done=len(LANE_DONE))
for criterion in report.track(lane_stage, ACCEPT.payload()["criteria"], total=len(ACCEPT.payload()["criteria"])):
    LANE.gate(criterion["id"], measured=None if criterion["verdict"] == "BLOCKED" else int(criterion["verdict"] == "PASS"), bar="== 1", passed=criterion["verdict"] == "PASS", deferred=criterion["verdict"] == "BLOCKED", n=len(LANE_DONE), detail=str(criterion["measured"])[:400])
lane_stage.done("MEASURED", posted=len(ACCEPT.payload()["criteria"]))
print(f"[ACCEPTANCE] green={ACCEPT.green} counts={ACCEPT.counts} target_met={TARGET_MET} path={ACCEPTANCE_PATH}")

# %% [markdown]
# ### 9.2 Compute
#
# Compute across the phases, from the sampler.

# %%
# stop the sampler and plot compute across the phases
SAMPLES = SAMPLER.stop()
SAMPLER.write(RUN.dir("reports") / "telemetry.parquet")
PHASES = perf.phase_table(SAMPLES)
display(PHASES)
FIGURE_COMPUTE = figures.publish(figures.compute_plot(SAMPLES, title=f"Compute across {EXPERIMENT} phases"), RUN.dir("figures") / "compute_usage.png", subject="processor, device, device memory, host memory, disk and network across every phase", sidecar={"phases": PHASES.to_dict(orient="records")}, dpi=FIGURE_DPI)
print(f"[TELEMETRY] samples={len(SAMPLES)} phases={len(PHASES)} peak_gpu_mib={SAMPLER.peak_gpu_mib():,.0f} figure={FIGURE_COMPUTE}")

# %% [markdown]
# ### 9.3 Close-Out
#
# The headline counts, the target verdict, the card's ECC state and the artifact paths a reviewer needs.

# %%
# close the run with the headline counts and artifact paths
ELAPSED_S = time.perf_counter() - NOTEBOOK_STARTED
HEADLINE = {f"{r.distance}_{r.preset_role}_{r.family_class}_{c}": int(getattr(r, c)) for r in COUNTS.itertuples() for c in ("sites", "v2_best", "v3_visible_best", "L", "T", "v3_best")}
SUMMARY = {**RUN.identity(), "attempt": ATTEMPT["attempt_id"], "protocol_sha256": ATTEMPT["protocol_sha256"], "candidates": {k: str(v) for k, v in CANDIDATES.items()}, "frames": len(FRAMES), "pairs": len(VERDICTS), "headline": HEADLINE, "target": TARGET.to_dict(orient="records"), "target_met": TARGET_MET,
           "recommendation": "keep v3" if TARGET_MET else "drop or redesign v3 again", "site_range_m": SITE_RANGE_M, "zoom": ZOOM_IDENTITY, "acceptance_green": ACCEPT.green, "acceptance_counts": ACCEPT.counts, "capture_elapsed_s": round(CAPTURE_ELAPSED_S, 1), "ecc": {"start": ECC_START, "end": ECC_END}, "device_uuid": GRANTED.device_uuids[0], "elapsed_s": round(ELAPSED_S, 1),
           "find": ({"criterion": FIND_CRITERION, "population": POPULATION_CHECK, "discordant": damage_find.discordant(TARGET_TABLE), "decision": str(DECISION_PATH) if DECISION_PATH else None, "blockers": blockers, "dd07_pass": DD07_PASS, "control_1": C1_COUNTS, "control_2_pass": C2_PASS, "thermal_read": THERMAL_FIND_READ} if FIND_ON else {"off": True, "decision": "a recorded decision", "blockers": blockers})}
SUMMARY_PATH = RUN.write_json(RUN.dir("reports") / "run_summary.json", SUMMARY, role="report")
LANE.close()
display(pd.DataFrame([HEADLINE]).T.rename(columns={0: "value"}))
display(ECC)
print(f"[{EXPERIMENT} done] green={ACCEPT.green} target_met={TARGET_MET} frames={len(FRAMES)} pairs={len(VERDICTS)} elapsed_s={ELAPSED_S:.1f} summary={SUMMARY_PATH} figures={[FIGURE_MATRIX, FIGURE_CROPS, FIGURE_FIELD, FIGURE_SHADOW, *FIGURE_WINDOWS, FIGURE_SHEET]}")
