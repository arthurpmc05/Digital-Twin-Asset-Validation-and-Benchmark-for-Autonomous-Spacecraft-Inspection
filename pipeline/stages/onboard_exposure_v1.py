# %% [markdown]
# # Onboard Exposure V1
#
# Render fidelity regression study, experiment `onboard_exposure_v1`, plan-item. Recorded encounter poses of the sealed observatory run were path traced through every inspector v3 RGB camera as separate Sun, floodlight and strobe components (`tools/onboard_exposure_v1` views, batch jobs of this attempt). This notebook composes each camera's frame at any exposure and choice of lights, runs the onboard controller (`src/observatory/inspector_onboard.py`) in closed loop on each pose from the camera's own previous frame and the range channel's noisy reading, and scores the delivered frames against the fixed evaluation exposure of request and the cameras' declared exposure. The conditions, measures and acceptance were fixed before evaluation in `studies/render_fidelity_regression/protocols/onboard_exposure_v1.md`.

# %% [markdown]
# ## Contents
#
# - [1. Setup & Provenance](#1-setup--provenance)
# - [2. Parameters](#2-parameters)
# - [3. Inputs & Bounds](#3-inputs--bounds)
# - [4. Views & Composition](#4-views--composition)
# - [5. Closed Loop](#5-closed-loop)
# - [6. Scoring](#6-scoring)
# - [7. Replay & Cost](#7-replay--cost)
# - [8. Acceptance & Close-Out](#8-acceptance--close-out)

# %% [markdown]
# ## 1. Setup & Provenance
#
# ### 1.1 Imports & Environment
#
# The pinned kernel, the package harness, the onboard controller and its offline evaluator.

# %%
# imports
import hashlib  # file digests
import json  # records and ledgers
import os  # environment knobs and attempt binding
import platform  # runtime identity
import subprocess  # the replay and the frame audit
import sys  # interpreter identity
import time  # wall-clock
from dataclasses import asdict, replace  # bounds and states as records, and a bound with the shared pulse
from pathlib import Path  # every path in this run

import matplotlib.pyplot as plt  # figures
import numpy as np  # host arrays and intervals
import pandas as pd  # tables
import yaml  # the inspector sheet and the production settings
from IPython.display import display  # dataframe display
from pxr import Usd  # lamp power from the composed vehicle

import dtlib  # package root
from dtlib import acceptance, allocation, config, figures, perf, report, run, telemetry  # harness
from dtlib.sensor_model import range_model  # the range channel's sheet parameters
from observatory import inspector_onboard as onboard  # the controller under test
from observatory import onboard_evaluation as evaluation  # composition, encoding and the range sample
from observatory.lamp_planner import power_budget  # the battery's lamp budget

try:
    import cupy as cp  # device arrays for composition, encoding and metering
except ImportError:
    cp = None

NOTEBOOK_STARTED = time.perf_counter()
EXPERIMENT = "onboard_exposure_v1"
STUDY = "render_fidelity_regression"
TEAM_ROOT = Path(dtlib.__file__).resolve().parents[2]
report.defined("ENV", experiment=EXPERIMENT, study=STUDY, python=platform.python_version(), executable=sys.executable, numpy=np.__version__, pandas=pd.__version__, cupy=(cp.__version__ if cp else "absent"), team_root=TEAM_ROOT)

# %% [markdown]
# ### 1.2 Allocation
#
# Composition, encoding and metering run on the granted device; the controller's histograms are integers, so the replay on the host reproduces them.

# %%
# read the granted allocation and pin the array module to the granted device
GRANTED = allocation.detect()
display(pd.DataFrame([{"job_id": GRANTED.job_id or "absent", "source": GRANTED.source, "shards": GRANTED.shards, "budget_mib": GRANTED.budget_mib, "cpus": GRANTED.cpus, "device_uuid": (GRANTED.device_uuids[0] if GRANTED.device_uuids else "absent")}]).T.rename(columns={0: "value"}))
if not (GRANTED.in_allocation and GRANTED.device_uuids):
    raise RuntimeError(f"no granted device (in_allocation={GRANTED.in_allocation}); run inside a shard grant")
if cp is None:
    raise RuntimeError("cupy is absent from this kernel; the per-pixel work of this run belongs on the granted device")
xp = cp
ECC_FIELDS = "uuid,ecc.mode.current,ecc.errors.corrected.volatile.total,ecc.errors.uncorrected.volatile.total,remapped_rows.uncorrectable,remapped_rows.pending,remapped_rows.failure"
ECC_START = subprocess.run(["nvidia-smi", f"--query-gpu={ECC_FIELDS}", "--format=csv,noheader"], capture_output=True, text=True, check=True).stdout.strip()
report.defined("ALLOC", in_allocation=GRANTED.in_allocation, budget_mib=GRANTED.budget_mib, device=GRANTED.device_uuids[0], array_module=xp.__name__, ecc_start=ECC_START)

# %% [markdown]
# ### 1.3 Attempt Binding & Seed
#
# The run binds to the attempt whose batch jobs rendered the views and seeds every library from the project seed.

# %%
# bind the run to its allocated attempt
ATTEMPT_ROOT = Path(os.environ["DT_ATTEMPT_ROOT"])
ATTEMPT = json.loads((ATTEMPT_ROOT / "attempt.json").read_text(encoding="utf-8"))
if ATTEMPT["experiment"] != EXPERIMENT:
    raise ValueError(f"attempt {ATTEMPT['attempt_id']} was allocated for {ATTEMPT['experiment']}, not {EXPERIMENT}")
WORKSPACE = ATTEMPT_ROOT / "outputs"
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
# Every input and tunable, frozen before anything is composed. The controller's own knobs (`OBS_ONBOARD_*`, `OBS_LAMP_DARK_*`) are read where the vehicle reads them and recorded with every ledger row.

# %%
# resolve and freeze the configuration
K = config.Registry(EXPERIMENT, [TEAM_ROOT / "config" / "common" / "pipeline.yaml", TEAM_ROOT / "config" / "experiments" / f"{EXPERIMENT}.yaml"])
RUN_MODE = K.run_mode
VIEWS_DIR = Path(K("OE_VIEWS_DIR", str(WORKSPACE / "views")))
VERIFY_DIR = Path(K("OE_VERIFY_DIR", str(WORKSPACE / "verify"), note="direct renders of tables/verify_plan.csv by tools/onboard_exposure_views.py OE_VERIFY_PLAN; acceptance is judged on them (a project decision of Nov 3)"))
INSPECTOR = Path(K("OE_INSPECTOR", "${DT_ASSETS}/inspector_microsat/versions/v3"))
# the v3 design extends the earlier design, which carries the floodlight requirement's blur law
DESIGN_V3 = INSPECTOR / "design" / "inspector_design_v3.json"
DESIGN_V2 = Path(json.loads(DESIGN_V3.read_text())["extends"]["design"])
SETTINGS = TEAM_ROOT / K("OE_PRODUCTION_SETTINGS", "config/render/production_settings_v1.yaml")
REFERENCE_S = K("OE_REFERENCE_EXPOSURE_S", 0.001953125, float, units="s", note="the views' render exposure at the launch f-number, tools/onboard_exposure_views.py OE_REFERENCE_EXPOSURE_S")
LAUNCH_F = K("EXPOSURE_F_NUMBER", 5.0, float)
SETTLE_FRAMES = K("OE_SETTLE_FRAMES", 8, int, units="frames", test=3, note="frames the controller runs on each static pose before its delivered frame is scored")
NOT_BLACK_MAX = K("OE_NOT_BLACK_MAX_ZERO_SHARE", 0.5, float, units="fraction", note="a frame shows the spacecraft not black on most of its pixels below this zero share (tools/frame_audit.py DT_AUDIT_NOT_BLACK_MAX_ZERO_SHARE)")
IN_SIGHT_MIN = K("OE_IN_SIGHT_MIN_SHARE", 0.005, float, units="fraction", note="spacecraft share of the frame at or above which the spacecraft is in sight")
COMPOSE_TOL = K("OE_COMPOSE_TOLERANCE_X255", 1.0, float, units="eight-bit levels", note="mean absolute difference over the spacecraft within which the composed all-lights frame equals the direct render")
CI_Z = K("OE_CI_Z", 1.959964, float, note="the normal quantile of a 95 percent Wilson interval")
INSPECTOR_PRIM = K("OE_INSPECTOR_PRIM", "/World/Inspector")
TEST_POSES = K("OE_TEST_POSES_PER_TARGET", 2, int)
FIGURE_DPI = K("OE_FIGURE_DPI", 150, int, units="dpi")
CONFIG_HASH = K.freeze()
RUN = run.Run.open(EXPERIMENT, WORKSPACE / "runs", CONFIG_HASH, run_mode=RUN_MODE, subdirs=("figures", "tables", "measured", "audit", "reports"), resolved_config_yaml=K.to_yaml())
ACCEPT = acceptance.Sheet(EXPERIMENT)
CONTROLLER_KNOBS = {name: os.environ.get(name, "default") for name in sorted(n for n in os.environ if n.startswith(("OBS_ONBOARD_", "OBS_LAMP_")))}
print(f"[CONFIG] config_hash={CONFIG_HASH[:16]} run={RUN.run_id} tables={RUN.dir('tables')}")
print(f"[PARAMS] mode={RUN_MODE} views={VIEWS_DIR} verify={VERIFY_DIR} settle_frames={SETTLE_FRAMES} reference_s={REFERENCE_S} launch_f={LAUNCH_F} not_black_max={NOT_BLACK_MAX} in_sight_min={IN_SIGHT_MIN} compose_tol={COMPOSE_TOL} controller_knobs={CONTROLLER_KNOBS or 'defaults'} run={RUN.run_id}")

# %% [markdown]
# ## 3. Inputs & Bounds
#
# ### 3.1 Rendered Views
#
# Every shard's pose selection and launch record; every launch must have rendered.

# %%
# read the shards' pose selection, every launch's capture report and the jobs' memory-integrity snapshots
SAMPLER.set_phase("inputs")
selections = sorted(VIEWS_DIR.glob("selection_*of*.json"), key=lambda path: path.stat().st_mtime)
# every shard lists every pose and composes only its own; a later rerun of a pose supersedes its earlier composition
merged = {}
for path in selections:
    for pose in json.loads(path.read_text())["poses"]:
        if "composed" in pose or pose["pose"] not in merged:
            merged[pose["pose"]] = {**pose, "selection_file": path.name}
SELECTION = {**json.loads(selections[-1].read_text()), "poses": sorted(merged.values(), key=lambda pose: (pose["target"], pose["pose"]))}
launch_rows = []
stage = report.start("LAUNCHES", poses=len(SELECTION["poses"]), views_dir=VIEWS_DIR)
for pose in report.track(stage, SELECTION["poses"], total=len(SELECTION["poses"])):
    report_path = VIEWS_DIR / pose["target"].lower() / pose["pose"] / "renders" / "capture_report.json"
    capture = json.loads(report_path.read_text()) if report_path.is_file() else {}
    launch_rows.append({"pose": pose["pose"], "target": pose["target"], "status": capture.get("status", "absent"), "ok": capture.get("status") == "MEASURED", "views": capture.get("views", 0), "elapsed_s": capture.get("elapsed_s"), "report": str(report_path)})
LAUNCHES = pd.DataFrame(launch_rows)
stage.done("MEASURED", launches=len(LAUNCHES), ok=int(LAUNCHES["ok"].sum()))
ecc_rows = []
for path in sorted((ATTEMPT_ROOT / "logs").glob("ecc_*_*of*_*.csv")):
    frame_ = pd.read_csv(path, skipinitialspace=True)
    ecc_rows.append({"file": path.name, **{c: frame_.iloc[0][c] for c in frame_.columns if "errors" in c or "remapped" in c}})
SHARD_ECC = pd.DataFrame(ecc_rows)
POSES = pd.DataFrame(SELECTION["poses"])
POSES = POSES[POSES["pose"].isin(set(LAUNCHES.loc[LAUNCHES["ok"], "pose"]))].reset_index(drop=True)
if RUN_MODE == "test":
    POSES = POSES.groupby("target", group_keys=False).head(TEST_POSES).reset_index(drop=True)
RUN.write_text(RUN.dir("tables") / "launches.csv", LAUNCHES.to_csv(index=False), role="table")
RUN.write_text(RUN.dir("tables") / "ecc_snapshots.csv", SHARD_ECC.to_csv(index=False), role="table")
display(LAUNCHES.groupby("target", as_index=False).agg(launches=("pose", "count"), ok=("ok", "sum"), seconds=("elapsed_s", "sum")))
display(SHARD_ECC)
display(POSES[["pose", "target", "phase", "area", "sensor", "in_field", "held", "slewing", "recorded_range_m", "battery_fraction"]])
print(f"[VIEWS] selections={len(selections)} launches={len(LAUNCHES)} ok={int(LAUNCHES['ok'].sum())} poses={len(POSES)} rule={SELECTION['rule']}")
if RUN_MODE == "full" and not bool(LAUNCHES["ok"].all()):
    raise RuntimeError(f"launches not measured: {LAUNCHES.loc[~LAUNCHES['ok'], ['pose', 'status']].to_dict(orient='records')}")

# %% [markdown]
# ### 3.2 Camera Bounds
#
# Each camera's exposure range comes from the published inspector v3 records: the reference sensor's exposure range, the blur law (half a pixel of image motion at the survey rate, the telephoto's exposure rule), the declared exposure and the strobe pulse.

# %%
# derive every camera's bounds from the published records
ENGINEERING_PATH, SPEC_PATH = INSPECTOR / "engineering_v3.json", INSPECTOR / "inspector_spec_v1_2.yaml"
ENGINEERING = json.loads(ENGINEERING_PATH.read_text())
DESIGN = json.loads(DESIGN_V2.read_text())
SPEC = yaml.safe_load(SPEC_PATH.read_text())
CAMERAS = ["PortNavigation", "StarboardNavigation", "PortTelephoto", "StarboardTelephoto"]
BOUNDS = {c: onboard.camera_bounds(ENGINEERING, DESIGN, c, engineering_path=str(ENGINEERING_PATH), design_path=str(DESIGN_V2), spec_path=str(SPEC_PATH)) for c in CAMERAS}
PULSE_S = next(b.pulse_s for b in BOUNDS.values() if b.pulse_s)
# one strobe fires per frame for every camera; a navigation camera integrates the same pulse
BOUNDS = {c: replace(b, pulse_s=PULSE_S) for c, b in BOUNDS.items()}
RANGE_MODEL = range_model(SPEC)
SETTINGS_DOC = yaml.safe_load(SETTINGS.read_text())
FIXED_S = {t.upper() if t == "jwst" else t.capitalize(): float(v["exposure_time_s"]) for t, v in SETTINGS_DOC["evaluation_lighting"]["targets"].items()}
INPUTS = pd.DataFrame([{"file": str(p), "sha256": hashlib.sha256(p.read_bytes()).hexdigest()} for p in (ENGINEERING_PATH, SPEC_PATH, DESIGN_V2, SETTINGS)])
RUN.write_text(RUN.dir("tables") / "inputs.csv", INPUTS.to_csv(index=False), role="table")
display(pd.DataFrame([{**{k: v for k, v in asdict(b).items() if k != "basis"}, **{f"basis_{k}": v for k, v in b.basis.items()}} for b in BOUNDS.values()]))
print(f"[BOUNDS] pulse_s={PULSE_S:.6f} range_model={ {k: v for k, v in RANGE_MODEL.items() if k != 'bases'} } fixed_exposure_s={FIXED_S}")

# %% [markdown]
# ### 3.3 Lamp Power
#
# The floodlights' and strobe heads' electrical power from the composed vehicle, and each pose's lamp budget from its recorded battery charge.

# %%
# read lamp power from a composed pose and each pose's budget
first_base = Usd.Stage.Open(POSES["composed"].iloc[0]["base"])
flood_w = sum(float(first_base.GetPrimAtPath(row["light"]).GetAttribute("inspector:electricalPowerW").Get()) for row in POSES["composed"].iloc[0]["floods"].values())
strobe_each_w = float(ENGINEERING["payload_v3"]["selection"]["spot"]["average_w"])
POWER_W = {"flood": flood_w, "strobe": strobe_each_w * len(POSES["composed"].iloc[0]["strobes"])}
POSES["budget_w"] = [power_budget(float(b) if b is not None else float("nan"), POWER_W["strobe"], flood_w / 4.0, 4)["budget_w"] for b in POSES["battery_fraction"]]
display(POSES[["pose", "battery_fraction", "budget_w"]])
print(f"[POWER] flood_w={flood_w:.1f} strobe_w={POWER_W['strobe']:.2f} budgets={sorted(set(POSES['budget_w'].round(3)))}")

# %% [markdown]
# ## 4. Views & Composition
#
# ### 4.1 Readback
#
# Each pose's components, spacecraft mask (labelled target, finite depth, not the inspector) and the navigation boresight's first return, on the device.

# %%
# read one pose's components and truth onto the device
LUMA = xp.asarray(np.array([0.2126, 0.7152, 0.0722], dtype=np.float32))


def render_dir(pose_row) -> Path:
    """The render folder of one pose."""
    return VIEWS_DIR / pose_row["target"].lower() / pose_row["pose"] / "renders"


def load_pose(pose_row) -> dict:
    """Every camera's components, mask, labels and render cost for one pose."""
    folder = render_dir(pose_row)
    out = {}
    for camera in CAMERAS:
        stem = f"{pose_row['pose']}__{camera}"
        comps, cost = {}, {}
        # all_r1.. are repeated all-lights renders of the same launch, the composition check's repeat floor
        repeats = sorted(p.name.split("__")[2] for p in folder.glob(f"{stem}__all_r*__HdrColor.npy"))
        for component in ("sun", "flood", "strobe", "all", *repeats):
            path = folder / f"{stem}__{component}__HdrColor.npy"
            if path.is_file():
                comps[component] = xp.asarray(np.load(path)[..., :3].astype(np.float32))
                side = json.loads((folder / f"{stem}__{component}.sidecar.json").read_text())
                cost[component] = {"render_s": float(side["timing"]["render_s"]), "spp": int(side["accumulation"]["effective_spp"]), "renderer": side["renderer"], "denoiser": side.get("denoiser")}
        mask, semantic, depth, labels = spacecraft_mask(folder, stem)
        out[camera] = {"components": comps, "mask": xp.asarray(mask), "semantic": semantic, "depth": depth, "labels": labels["semantic_segmentation"]["idToLabels"], "cost": cost, "stem": stem}
    return out


def spacecraft_mask(folder: Path, stem: str) -> tuple:
    """The labelled target with finite depth that is not the inspector, from the view's Sun render, with its truth buffers."""
    labels = json.loads((folder / f"{stem}__sun.labels.json").read_text())["annotators"]
    semantic = np.load(folder / f"{stem}__sun__semantic_segmentation.npy")
    depth = np.load(folder / f"{stem}__sun__distance_to_camera.npy").astype(np.float64)
    background = [int(i) for i, e in labels["semantic_segmentation"]["idToLabels"].items() if e.get("class") in ("BACKGROUND", "UNLABELLED")] or [-1]
    own = [int(i) for i, p in labels["instance_segmentation"]["idToLabels"].items() if str(p).startswith(INSPECTOR_PRIM)] or [-1]
    instance = np.load(folder / f"{stem}__sun__instance_segmentation.npy")
    return ~np.isin(semantic, background) & np.isfinite(depth) & (depth > 0) & ~np.isin(instance, own), semantic, depth, labels


report.defined("READBACK", functions="render_dir,load_pose,spacecraft_mask", cameras=len(CAMERAS), views_dir=VIEWS_DIR, array_module=xp.__name__)
probe = load_pose(POSES.iloc[0])
print(f"[READBACK probe] pose={POSES.iloc[0]['pose']} cameras={list(probe)} components={ {c: sorted(v['components']) for c, v in probe.items()} } spacecraft_share={ {c: round(float(v['mask'].mean()), 4) for c, v in probe.items()} }")
del probe

# %% [markdown]
# ### 4.2 Composition Check
#
# On the poses rendered with all lights at once, the sum of the three components, encoded, against the direct render's own encoded frame and its encoded `HdrColor`.

# %%
# compare the composed all-lights frame with the direct render
SAMPLER.set_phase("composition")
check_rows = []
direct = [r for _, r in POSES.iterrows() if (render_dir(r) / f"{r['pose']}__{CAMERAS[0]}__all__HdrColor.npy").is_file()]
stage = report.start("COMPOSITION", poses=len(direct), cameras=len(CAMERAS), tolerance=COMPOSE_TOL)
for pose_row in report.track(stage, direct, total=len(direct)):
    views = load_pose(pose_row)
    for camera, v in views.items():
        c = v["components"]
        composed = evaluation.srgb_encode(c["sun"] + c["flood"] + c["strobe"], xp).astype(xp.float32)
        hdr_direct = evaluation.srgb_encode(c["all"], xp).astype(xp.float32)
        rgb_direct = xp.asarray(np.load(render_dir(pose_row) / f"{v['stem']}__all__rgb.npy")[..., :3].astype(np.float32))
        m = v["mask"]
        any_m = bool(m.any())
        # the repeat floor: the same all-lights view rendered again in the same launch, against the direct render
        repeat = next((k for k in sorted(c) if k.startswith("all_r")), None)
        rgb_repeat = xp.asarray(np.load(render_dir(pose_row) / f"{v['stem']}__{repeat}__rgb.npy")[..., :3].astype(np.float32)) if repeat else None
        floor = {"repeat": repeat, "denoiser": v["cost"]["all"]["denoiser"],
                 "repeat_vs_direct_rgb_x255": float(xp.abs(rgb_repeat - rgb_direct)[m].mean()) if repeat and any_m else float("nan"),
                 "repeat_minus_direct_rgb_signed_x255": float((rgb_repeat - rgb_direct)[m].mean()) if repeat and any_m else float("nan"),
                 "repeat_vs_direct_hdr_x255": float(xp.abs(evaluation.srgb_encode(c[repeat], xp).astype(xp.float32) - hdr_direct)[m].mean()) if repeat and any_m else float("nan"),
                 "repeat_byte_identical": bool(xp.array_equal(c[repeat], c["all"])) if repeat else None}
        # linear light over the spacecraft: the sum of the components against the all-lights render, which the denoiser need not preserve
        linear = float((c["sun"] + c["flood"] + c["strobe"])[m].sum() / c["all"][m].sum()) if any_m else float("nan")
        check_rows.append({"pose": pose_row["pose"], "camera": camera, "spacecraft_px": int(m.sum()), **floor, "composed_over_direct_linear": linear,
                           "composed_vs_direct_hdr_x255": float(xp.abs(composed - hdr_direct)[m].mean()) if any_m else float("nan"),
                           "composed_vs_direct_rgb_x255": float(xp.abs(composed - rgb_direct)[m].mean()) if any_m else float("nan"),
                           "composed_minus_direct_rgb_signed_x255": float((composed - rgb_direct)[m].mean()) if any_m else float("nan"),
                           "direct_hdr_vs_rgb_x255": float(xp.abs(hdr_direct - rgb_direct)[m].mean()) if any_m else float("nan"),
                           "zero_share_composed": float((composed.max(axis=-1) == 0)[m].mean()) if any_m else float("nan"), "zero_share_direct": float((rgb_direct.max(axis=-1) == 0)[m].mean()) if any_m else float("nan")})
    stage.step(pose=pose_row["pose"], worst=max(r["composed_vs_direct_rgb_x255"] for r in check_rows if r["pose"] == pose_row["pose"]))
COMPOSITION = pd.DataFrame(check_rows)
stage.done("MEASURED", rows=len(COMPOSITION), worst_x255=float(COMPOSITION["composed_vs_direct_rgb_x255"].max()) if len(COMPOSITION) else float("nan"),
           repeat_floor_worst_x255=float(COMPOSITION["repeat_vs_direct_rgb_x255"].max()) if len(COMPOSITION) else float("nan"), repeats_byte_identical=int(COMPOSITION["repeat_byte_identical"].fillna(False).astype(bool).sum()),
           denoiser=sorted(set(map(str, COMPOSITION["denoiser"]))) if len(COMPOSITION) else [])
RUN.write_text(RUN.dir("tables") / "composition.csv", COMPOSITION.to_csv(index=False), role="table")
display(COMPOSITION)

# %% [markdown]
# ## 5. Closed Loop
#
# ### 5.1 The Controller On Every Pose
#
# From the declared exposure with the lights off, every camera's frame is composed at the controller's exposure and lights, encoded, saved as delivered, metered and stepped; the range channel samples the navigation boresight's first return with its noise and dropout once per frame. Only the delivered frames, the range channel's measured part, the bounds and the budget reach the controller, and they are what the run saves. The same pose's two baselines are composed from the same components: the fixed evaluation exposure of request (each target preset's calibrated exposure at the launch f-number, Sun only) and each camera's declared exposure (Sun only). Two decomposition arms, reported and never judged, separate the controller's exposure from its lights on the same components: the fixed evaluation exposure with the lights the controller left on (`fixed_287_lights`), and the controller's settled exposure with its lights off (`onboard_sun`). Every condition's delivered frame is written beside the view's labels and depth for the frame audit.

# %%
# run the controller in closed loop on every pose, compose the baselines and decomposition arms, and write the audit folders
SAMPLER.set_phase("closed_loop")
MEASURED = RUN.dir("measured")
AUDIT = RUN.dir("audit")
LEDGER_PATH = MEASURED.parent / "ledger.jsonl"
CONDITIONS = ("onboard", "fixed_287", "declared", "fixed_287_lights", "onboard_sun")
DECOMPOSITION = ("fixed_287_lights", "onboard_sun")
ledger_lines, pose_records, loop_rows, delivered, clip_rows = [], [], [], {}, []
stage = report.start("CLOSED LOOP", poses=len(POSES), frames=SETTLE_FRAMES, cameras=len(CAMERAS))
for _, pose_row in report.track(stage, list(POSES.iterrows()), total=len(POSES)):
    views = load_pose(pose_row)
    nav = views["PortNavigation"]
    states = {c: onboard.CameraState(c, BOUNDS[c].declared_s) for c in CAMERAS}
    lights: list[str] = []
    folder = MEASURED / pose_row["pose"]
    folder.mkdir(parents=True, exist_ok=True)
    frames_of = {c: [] for c in CAMERAS}
    readings_text = []
    last = {}
    for k in range(SETTLE_FRAMES):
        stats = {}
        for camera in CAMERAS:
            frame = evaluation.srgb_encode(evaluation.compose(views[camera]["components"], states[camera].exposure_s, BOUNDS[camera], set(lights), REFERENCE_S, LAUNCH_F, xp), xp)
            name = f"{camera}_f{k:02d}.npy"
            np.save(folder / name, cp.asnumpy(frame))
            frames_of[camera].append(f"{pose_row['pose']}/{name}")
            stats[camera] = onboard.meter(frame, xp)
            last[camera] = frame
            delivered[(pose_row["pose"], camera)] = {"exposure_s": states[camera].exposure_s, "lights": list(lights)}
        seed = int(hashlib.sha256(f"{run.PROJECT_SEED}:{pose_row['pose']}:{k}".encode()).hexdigest()[:8], 16)
        sample = evaluation.range_reading(nav["depth"], nav["semantic"], nav["labels"], RANGE_MODEL, seed)
        measured = evaluation.controller_input(sample)
        readings_text.append(json.dumps(measured, sort_keys=True))
        before = {c: s.exposure_s for c, s in states.items()}
        states, lights, records = onboard.vehicle_step(states, stats, measured, BOUNDS, float(pose_row["budget_w"]), POWER_W)
        ledger_lines += [onboard.ledger_line({"pose": pose_row["pose"], **record}) for record in records]
        loop_rows += [{"pose": pose_row["pose"], "target": pose_row["target"], "frame": k, "camera": c, "exposure_s": before[c], "next_exposure_s": states[c].exposure_s, "lights": ",".join(lights),
                       "range_available": sample["available"], "range_m": sample.get("range_m"), "true_m": sample.get("true_m"), "surface": sample["surface"], "window_black": onboard.shares(stats[c])["black"]} for c in CAMERAS]
    (folder / "readings.jsonl").write_text("\n".join(readings_text) + "\n")
    pose_records.append({"pose": pose_row["pose"], "bounds": {c: asdict(b) for c, b in BOUNDS.items()}, "budget_w": float(pose_row["budget_w"]) if np.isfinite(pose_row["budget_w"]) else None, "power_w": POWER_W, "frames": frames_of, "readings": f"{pose_row['pose']}/readings.jsonl"})
    true_m, _, _ = evaluation.boresight_return(nav["depth"], nav["semantic"], nav["labels"])
    for camera in CAMERAS:
        sun = views[camera]["components"]["sun"]
        settled = delivered[(pose_row["pose"], camera)]
        # the camera exposure whose launch f-number equivalent is the fixed evaluation exposure
        fixed_camera_s = FIXED_S[pose_row["target"]] * (BOUNDS[camera].f_number / LAUNCH_F) ** 2
        frames_ = {"onboard": last[camera], "fixed_287": evaluation.srgb_encode(sun * (FIXED_S[pose_row["target"]] / REFERENCE_S), xp),
                   "declared": evaluation.srgb_encode(sun * onboard.signal_gain(evaluation.equivalent_s(BOUNDS[camera].declared_s, BOUNDS[camera].f_number, LAUNCH_F), REFERENCE_S, "sun"), xp),
                   "fixed_287_lights": evaluation.srgb_encode(evaluation.compose(views[camera]["components"], fixed_camera_s, BOUNDS[camera], set(settled["lights"]), REFERENCE_S, LAUNCH_F, xp), xp),
                   "onboard_sun": evaluation.srgb_encode(evaluation.compose(views[camera]["components"], settled["exposure_s"], BOUNDS[camera], set(), REFERENCE_S, LAUNCH_F, xp), xp)}
        if not settled["lights"] and not bool(xp.array_equal(frames_["fixed_287_lights"], frames_["fixed_287"])):
            raise RuntimeError(f"{pose_row['pose']}/{camera}: the fixed exposure composed with no lights differs from the fixed baseline")
        m = views[camera]["mask"]
        stem = views[camera]["stem"]
        for condition, frame in frames_.items():
            target_dir = AUDIT / condition
            target_dir.mkdir(parents=True, exist_ok=True)
            np.save(target_dir / f"{stem}__rgb.npy", cp.asnumpy(frame))
            for suffix in ("__semantic_segmentation.npy", "__distance_to_camera.npy", "__instance_segmentation.npy", ".labels.json"):
                link = target_dir / f"{stem}{suffix}"
                if not link.exists():
                    os.link(render_dir(pose_row) / f"{stem}__sun{suffix}", link)
            clip_rows.append({"pose": pose_row["pose"], "camera": camera, "condition": condition, "clipped_share": float((frame.max(axis=-1) == 255)[m].mean()) if bool(m.any()) else float("nan"), "boresight_true_m": true_m})
    stage.step(pose=pose_row["pose"], lights=lights, exposures={c: f"{s.exposure_s:.3g}" for c, s in states.items()})
RUN.write_json(MEASURED / "poses.json", {"schema": "onboard-exposure-measured-v1", "poses": pose_records}, role="report")
LEDGER_PATH.write_text("\n".join(ledger_lines) + "\n")
RUN.register(LEDGER_PATH, role="report")
LOOP = pd.DataFrame(loop_rows)
CLIP = pd.DataFrame(clip_rows)
RUN.write_text(RUN.dir("tables") / "closed_loop.csv", LOOP.to_csv(index=False), role="table")
stage.done("MEASURED", poses=len(pose_records), ledger_lines=len(ledger_lines), ledger_sha256=hashlib.sha256(LEDGER_PATH.read_bytes()).hexdigest()[:16])
display(LOOP.groupby(["target", "camera"], as_index=False).agg(final_exposure_median_s=("next_exposure_s", "median"), lit_steps=("lights", lambda s: int((s != "").sum())), no_return=("range_available", lambda s: int((s == "no return").sum()))))

# %% [markdown]
# ### 5.2 Direct Verification Plan
#
# The denoiser does not preserve a sum of separately rendered lights, so the delivered frame is rendered again directly: each camera at its settled exposure as the equivalent time at the launch f-number, with the lights the controller left on and each strobe head scaled to the share of its pulse that exposure integrates. Acceptance is judged on those renders; the composed frames are what the controller saw.

# %%
# write the plan the views tool renders directly, and read back the renders already made for it
def plan_row(pose_id: str, camera: str, d: dict) -> dict:
    """One delivered frame's settled exposure at the launch f-number, its lights and its strobe's integrated share."""
    b = BOUNDS[camera]
    t_eq = evaluation.equivalent_s(d["exposure_s"], b.f_number, LAUNCH_F)
    pulse_eq = evaluation.equivalent_s(evaluation.onboard_pulse_s(b), b.f_number, LAUNCH_F)
    strobe = "strobe" in d["lights"]
    return {"pose": pose_id, "target": POSES.set_index("pose").loc[pose_id, "target"], "camera": camera, "exposure_s": d["exposure_s"], "f_number": b.f_number, "render_exposure_s": t_eq,
            "lights": ",".join(d["lights"]), "flood": "flood" in d["lights"], "strobe": strobe, "strobe_scale": min(t_eq, pulse_eq) / t_eq if strobe else 0.0}


print(f"[VERIFY before] delivered_views={len(delivered)} launch_f={LAUNCH_F} pulse_s={PULSE_S:.6f}")
VERIFY_PLAN = pd.DataFrame([plan_row(pose_id, camera, d) for (pose_id, camera), d in sorted(delivered.items())])
RUN.write_text(RUN.dir("tables") / "verify_plan.csv", VERIFY_PLAN.to_csv(index=False), role="table")


def verify_path(pose_id: str, target: str, camera: str) -> Path:
    """The direct render of one planned view."""
    return VERIFY_DIR / target.lower() / pose_id / "renders" / f"{pose_id}__{camera}__verify__HdrColor.npy"


VERIFY_PLAN["rendered"] = [verify_path(r.pose, r.target, r.camera).is_file() for r in VERIFY_PLAN.itertuples()]
VERIFIED = bool(VERIFY_PLAN["rendered"].all())
print(f"[VERIFY plan] rows={len(VERIFY_PLAN)} lit_flood={int(VERIFY_PLAN['flood'].sum())} lit_strobe={int(VERIFY_PLAN['strobe'].sum())} strobe_scale_range=[{VERIFY_PLAN.loc[VERIFY_PLAN['strobe'], 'strobe_scale'].min() if VERIFY_PLAN['strobe'].any() else float('nan'):.3g}, {VERIFY_PLAN.loc[VERIFY_PLAN['strobe'], 'strobe_scale'].max() if VERIFY_PLAN['strobe'].any() else float('nan'):.3g}] rendered={int(VERIFY_PLAN['rendered'].sum())} verify_dir={VERIFY_DIR} complete={VERIFIED} plan={RUN.dir('tables') / 'verify_plan.csv'}")
if VERIFY_PLAN["rendered"].any() and not VERIFIED:
    raise RuntimeError(f"{int((~VERIFY_PLAN['rendered']).sum())} planned views have no direct render under {VERIFY_DIR}: render the whole plan before scoring on it")
display(VERIFY_PLAN.groupby(["target", "camera"], as_index=False).agg(views=("pose", "count"), flood=("flood", "sum"), strobe=("strobe", "sum"), render_exposure_median_s=("render_exposure_s", "median")))

# %% [markdown]
# ### 5.3 Direct Frames Against Composed Frames
#
# When every planned view has its direct render, each is encoded as the composed frames are and joins the audit as the condition `onboard_direct`; beside it, the composed frame's decoded light over the spacecraft against the direct frame's, on pixels clipped in neither.

# %%
# write the direct frames into the audit and compare them with the composed frames the controller saw
DECODE = xp.asarray(np.array([onboard.srgb_to_linear(code) for code in range(256)], dtype=np.float32))
verify_rows = []
if VERIFIED:
    stage = report.start("DIRECT FRAMES", views=len(VERIFY_PLAN), verify_dir=VERIFY_DIR)
    target_dir = AUDIT / "onboard_direct"
    target_dir.mkdir(parents=True, exist_ok=True)
    pose_index = POSES.set_index("pose")
    for r in report.track(stage, list(VERIFY_PLAN.itertuples()), total=len(VERIFY_PLAN)):
        pose_row = pose_index.loc[r.pose].copy()
        pose_row["pose"] = r.pose
        stem = f"{r.pose}__{r.camera}"
        direct_frame = evaluation.srgb_encode(xp.asarray(np.load(verify_path(r.pose, r.target, r.camera))[..., :3].astype(np.float32)), xp)
        np.save(target_dir / f"{stem}__rgb.npy", cp.asnumpy(direct_frame))
        for suffix in ("__semantic_segmentation.npy", "__distance_to_camera.npy", "__instance_segmentation.npy", ".labels.json"):
            link = target_dir / f"{stem}{suffix}"
            if not link.exists():
                os.link(render_dir(pose_row) / f"{stem}__sun{suffix}", link)
        composed = xp.asarray(np.load(AUDIT / "onboard" / f"{stem}__rgb.npy"))
        mask = xp.asarray(spacecraft_mask(render_dir(pose_row), stem)[0])
        both = mask & (composed.max(axis=-1) < 255) & (direct_frame.max(axis=-1) < 255)
        lin_c, lin_d = DECODE[composed.astype(xp.int32)], DECODE[direct_frame.astype(xp.int32)]
        any_m = bool(mask.any())
        verify_rows.append({"pose": r.pose, "camera": r.camera, "lights": r.lights, "render_exposure_s": r.render_exposure_s, "strobe_scale": r.strobe_scale, "spacecraft_px": int(mask.sum()),
                            "composed_over_direct_linear": float(lin_c[both].sum() / lin_d[both].sum()) if bool(both.any()) and float(lin_d[both].sum()) > 0 else float("nan"),
                            "composed_vs_direct_x255": float(xp.abs(composed.astype(xp.float32) - direct_frame.astype(xp.float32))[mask].mean()) if any_m else float("nan"),
                            "composed_minus_direct_x255": float((composed.astype(xp.float32) - direct_frame.astype(xp.float32))[mask].mean()) if any_m else float("nan")})
        clip_rows.append({"pose": r.pose, "camera": r.camera, "condition": "onboard_direct", "clipped_share": float((direct_frame.max(axis=-1) == 255)[mask].mean()) if any_m else float("nan"),
                          "boresight_true_m": CLIP.loc[(CLIP["pose"] == r.pose) & (CLIP["camera"] == r.camera) & (CLIP["condition"] == "onboard"), "boresight_true_m"].iloc[0]})
        stage.step(view=stem, ratio=verify_rows[-1]["composed_over_direct_linear"])
    CONDITIONS = (*CONDITIONS, "onboard_direct")
    CLIP = pd.DataFrame(clip_rows)
    stage.done("MEASURED", views=len(verify_rows), ratio_min=float(np.nanmin([v["composed_over_direct_linear"] for v in verify_rows])), ratio_max=float(np.nanmax([v["composed_over_direct_linear"] for v in verify_rows])))
else:
    print(f"[DIRECT FRAMES] absent: render {RUN.dir('tables') / 'verify_plan.csv'} with tools/onboard_exposure_views.py OE_VERIFY_PLAN into {VERIFY_DIR}, then rerun; OE-05 is judged on those frames and stays unmet until then")
VERIFY_CMP = pd.DataFrame(verify_rows, columns=["pose", "camera", "lights", "render_exposure_s", "strobe_scale", "spacecraft_px", "composed_over_direct_linear", "composed_vs_direct_x255", "composed_minus_direct_x255"])
RUN.write_text(RUN.dir("tables") / "verify_vs_composed.csv", VERIFY_CMP.to_csv(index=False), role="table")
display(VERIFY_CMP.describe() if len(VERIFY_CMP) else VERIFY_CMP)

# %% [markdown]
# ## 6. Scoring
#
# ### 6.1 Delivered Frames Through The Frame Audit
#
# `tools/frame_audit.py`, the done-when instrument, reads every condition's delivered frames on the device.

# %%
# run the frame audit on every condition
SAMPLER.set_phase("scoring")
audit_out = RUN.dir("tables") / "frame_audit"
command = [sys.executable, str(TEAM_ROOT / "tools" / "frame_audit.py"), *[a for c in CONDITIONS for a in ("--folder", str(AUDIT / c))], "--out", str(audit_out)]
print(f"[AUDIT before] command={' '.join(command)}")
completed = subprocess.run(command, capture_output=True, text=True, check=False, env={**os.environ, "DT_AUDIT_NOT_BLACK_MAX_ZERO_SHARE": str(NOT_BLACK_MAX), "DT_AUDIT_EXCLUDE_PRIM": INSPECTOR_PRIM, "PYTHONPATH": str(TEAM_ROOT / "src")})
print(completed.stdout[-3000:])
if completed.returncode != 0:
    raise RuntimeError(f"frame audit failed: {completed.stderr[-3000:]}")
AUDITED = pd.read_csv(audit_out / "delivered.csv")
AUDITED["condition"] = AUDITED["folder"].map(lambda f: Path(f).name)
AUDITED["pose"] = AUDITED["stem"].str.split("__").str[0]
AUDITED["camera"] = AUDITED["stem"].str.split("__").str[1]
AUDITED = AUDITED.merge(CLIP, on=["pose", "camera", "condition"], how="left")
display(AUDITED.groupby("condition", as_index=False).agg(frames=("stem", "count"), not_black=("not_black", "sum"), zero_share_median=("delivered_zero_share", "median"), clipped_share_median=("clipped_share", "median")))
print(f"[AUDIT] rows={len(AUDITED)} not_black_by_condition={AUDITED.groupby('condition')['not_black'].sum().to_dict()}")

# %% [markdown]
# ### 6.2 Population & Shares
#
# The population is every pose and camera whose spacecraft covers at least the in-sight share and whose navigation boresight's true first return is within the controller's reach; truth defines it and never reaches the controller. Each condition's share of it not black carries its Wilson interval.

# %%
# score each condition on the in-sight, in-range population
reach = onboard.knob("OBS_ONBOARD_RANGE_M", 100.0)
AUDITED["target"] = AUDITED["pose"].map(POSES.set_index("pose")["target"])
AUDITED["in_sight"] = AUDITED["subject_fraction"] >= IN_SIGHT_MIN
AUDITED["in_range"] = AUDITED["boresight_true_m"].notna() & (AUDITED["boresight_true_m"] <= reach)
AUDITED["population"] = AUDITED["in_sight"] & AUDITED["in_range"]
AUDITED["exposure_s"] = [delivered[(p, c)]["exposure_s"] if cond in ("onboard", "onboard_direct", "onboard_sun") else (BOUNDS[c].declared_s if cond == "declared" else np.nan) for p, c, cond in zip(AUDITED["pose"], AUDITED["camera"], AUDITED["condition"], strict=True)]
AUDITED["lights"] = [",".join(delivered[(p, c)]["lights"]) if cond in ("onboard", "onboard_direct", "fixed_287_lights") else "" for p, c, cond in zip(AUDITED["pose"], AUDITED["camera"], AUDITED["condition"], strict=True)]


def wilson(k: int, n: int) -> tuple[float, float]:
    """The Wilson score interval of k successes in n."""
    if n == 0:
        return float("nan"), float("nan")
    p, z = k / n, CI_Z
    centre, half = (p + z * z / (2 * n)) / (1 + z * z / n), z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return float(centre - half), float(centre + half)


def share_row(condition: str, target: str) -> dict:
    """One condition's not-black share of the population for one target or both, with its Wilson interval."""
    part = pop[(pop["condition"] == condition) & ((pop["target"] == target) if target != "both" else True)]
    k, n = int(part["not_black"].sum()), len(part)
    lo, hi = wilson(k, n)
    return {"condition": condition, "target": target, "frames": n, "not_black": k, "share": k / n if n else float("nan"), "ci_low": lo, "ci_high": hi,
            "zero_share_median": float(part["delivered_zero_share"].median()), "clipped_share_median": float(part["clipped_share"].median()), "mean_code_median": float(part["delivered_mean_x255"].median())}


pop = AUDITED[AUDITED["population"]]
SHARES = pd.DataFrame([share_row(condition, target) for condition in CONDITIONS for target in (*sorted(pop["target"].unique()), "both")])
RUN.write_text(RUN.dir("tables") / "frames.csv", AUDITED.to_csv(index=False), role="table")
RUN.write_text(RUN.dir("tables") / "shares.csv", SHARES.to_csv(index=False), role="table")
display(SHARES)
print(f"[SHARES] population={int((pop['condition'] == 'onboard').sum())} of {int((AUDITED['condition'] == 'onboard').sum())} views reach_m={reach} " + " ".join(f"{r.condition}/{r.target}={r.not_black}/{r.frames}" for r in SHARES.itertuples()))

# %% [markdown]
# ### 6.3 Frames That Stay Black
#
# The onboard frames in the population still black, with the exposure, lights and range reading the controller ended on.

# %%
# list the onboard frames that stay black and why
final = LOOP[LOOP["frame"] == SETTLE_FRAMES - 1][["pose", "camera", "next_exposure_s", "range_available", "true_m", "surface"]]
STILL_BLACK = pop[(pop["condition"] == "onboard") & ~pop["not_black"]].merge(final, on=["pose", "camera"], how="left")
STILL_BLACK["ceiling_s"] = STILL_BLACK["camera"].map({c: b.maximum_s for c, b in BOUNDS.items()})
RUN.write_text(RUN.dir("tables") / "still_black.csv", STILL_BLACK.to_csv(index=False), role="table")
display(STILL_BLACK[["pose", "camera", "delivered_zero_share", "exposure_s", "ceiling_s", "lights", "range_available", "boresight_true_m", "surface"]])
display(pop.groupby("condition", as_index=False).agg(clipped_median=("clipped_share", "median"), clipped_p90=("clipped_share", lambda s: float(s.quantile(0.9)))))
print(f"[FAILURES] onboard frames in the population still black={len(STILL_BLACK)} at_ceiling={int((STILL_BLACK['exposure_s'] >= STILL_BLACK['ceiling_s'] * (1 - 1e-9)).sum())}")

# %% [markdown]
# ### 6.4 Empty Space
#
# Every ledger step whose range reading put no target within reach must leave the declared exposure and the lights off.

# %%
# check every step with no target within reach
LEDGER = pd.DataFrame([json.loads(line) for line in ledger_lines])
cam_rows = LEDGER[LEDGER["kind"] == "camera"]
empty = cam_rows[~cam_rows["in_range"].astype(bool)]
declared_of = {c: b.declared_s for c, b in BOUNDS.items()}
EMPTY_OK = bool(((empty["next_exposure_s"] == empty["camera"].map(declared_of)) & ~empty["next_lights_on"].astype(bool)).all())
EMPTY = empty.groupby(["range_available"], as_index=False).agg(steps=("frame", "count"), poses=("pose", "nunique"))
display(EMPTY)
print(f"[EMPTY] steps_without_target={len(empty)} no_return_steps={int((empty['range_available'] == 'no return').sum())} dropout_steps={int((empty['range_available'] == 'dropout').sum())} all_declared_and_dark={EMPTY_OK}")

# %% [markdown]
# ### 6.5 Exposure & Lights Separated
#
# The onboard arm changes exposure and lights together, while both baselines are Sun only. Each condition's not-black share is split by whether the controller lit the view, and the two decomposition arms give, on the views it lit, the share the fixed exposure reaches with the controller's lights and the share the controller's exposure reaches without them. These rows are reported and never judged; acceptance reads the onboard direct renders alone.

# %%
# split every condition's not-black share by whether the controller lit the view, with Wilson intervals
lit_of = {key: bool(value["lights"]) for key, value in delivered.items()}
pop_lit = pop.assign(controller_lit=[lit_of[(p, c)] for p, c in zip(pop["pose"], pop["camera"], strict=True)])
decomposition_rows = []
stage = report.start("DECOMPOSE", conditions=len(CONDITIONS), population=int((pop_lit["condition"] == "onboard").sum()))
for condition in report.track(stage, CONDITIONS, total=len(CONDITIONS)):
    for lit_state, part in ((True, pop_lit[pop_lit["controller_lit"]]), (False, pop_lit[~pop_lit["controller_lit"]]), (None, pop_lit)):
        part = part[part["condition"] == condition]
        k, n = int(part["not_black"].sum()), len(part)
        lo, hi = wilson(k, n)
        decomposition_rows.append({"condition": condition, "decomposition_arm": condition in DECOMPOSITION, "views": {True: "controller lit", False: "controller unlit", None: "all"}[lit_state],
                                   "frames": n, "not_black": k, "share": k / n if n else float("nan"), "ci_low": lo, "ci_high": hi, "zero_share_median": float(part["delivered_zero_share"].median()) if n else float("nan")})
DECOMPOSITION_TABLE = pd.DataFrame(decomposition_rows)
RUN.write_text(RUN.dir("tables") / "decomposition.csv", DECOMPOSITION_TABLE.to_csv(index=False), role="table")
stage.done("MEASURED", rows=len(DECOMPOSITION_TABLE), table=RUN.dir("tables") / "decomposition.csv")
display(DECOMPOSITION_TABLE)
lit_rows = DECOMPOSITION_TABLE[DECOMPOSITION_TABLE["views"] == "controller lit"].set_index("condition")
unlit_rows = DECOMPOSITION_TABLE[DECOMPOSITION_TABLE["views"] == "controller unlit"].set_index("condition")
print(f"[DECOMPOSE] lit_views={int(lit_rows.loc['onboard', 'frames'])} unlit_views={int(unlit_rows.loc['onboard', 'frames'])} " + " ".join(f"{c}_lit={int(lit_rows.loc[c, 'not_black'])}/{int(lit_rows.loc[c, 'frames'])} {c}_unlit={int(unlit_rows.loc[c, 'not_black'])}/{int(unlit_rows.loc[c, 'frames'])}" for c in CONDITIONS))

# %% [markdown]
# ## 7. Replay & Cost
#
# ### 7.1 Offline Replay
#
# `tools/onboard_replay.py` re-runs the controller from the measured folder alone (delivered frames, range readings, bounds, budget), refusing any truth file, and its ledger is compared byte for byte.

# %%
# replay the controller from the saved frames alone
SAMPLER.set_phase("replay")
replay_out = RUN.dir("reports") / "replay_ledger.jsonl"
command = [sys.executable, str(TEAM_ROOT / "tools" / "onboard_replay.py"), "--measured", str(MEASURED), "--ledger", str(LEDGER_PATH), "--out", str(replay_out)]
print(f"[REPLAY before] command={' '.join(command)}")
completed = subprocess.run(command, capture_output=True, text=True, check=False, env={**os.environ, "PYTHONPATH": str(TEAM_ROOT / "src")})
print(completed.stdout[-2000:], completed.stderr[-2000:])
REPLAY = json.loads(replay_out.with_suffix(".json").read_text())
print(f"[REPLAY] byte_identical={REPLAY['byte_identical']} lines={REPLAY['lines']} sha256={REPLAY['sha256'][:16]}")

# %% [markdown]
# ### 7.2 Render Cost
#
# Seconds per view by component and camera from the capture sidecars, launch seconds per pose from the shard records, and each shard job's peak device memory from its process sampler.

# %%
# read the render cost of every view and launch
cost_rows = []
cost_folders = [render_dir(r) for _, r in POSES.iterrows()] + ([VERIFY_DIR / t.lower() / p / "renders" for p, t in VERIFY_PLAN[["pose", "target"]].drop_duplicates().itertuples(index=False)] if VERIFIED else [])
stage = report.start("COST", folders=len(cost_folders), verified=VERIFIED)
for folder in report.track(stage, cost_folders, total=len(cost_folders)):
    pose_row = {"pose": folder.parent.name, "target": POSES.set_index("pose").loc[folder.parent.name, "target"]}
    capture = json.loads((folder / "capture_report.json").read_text())
    firefly = "/rtx/pathtracing/fireflyFilter/enabled"
    firefly_off = capture["launch_settings_after_open"].get(firefly) is False and capture["kit"]["settings_readback"].get(firefly) is False
    for side in folder.glob("*.sidecar.json"):
        record = json.loads(side.read_text())
        _, camera, component = side.name[: -len(".sidecar.json")].split("__")
        cost_rows.append({"pose": pose_row["pose"], "target": pose_row["target"], "camera": camera, "component": component, "render_s": float(record["timing"]["render_s"]), "write_s": float(record["timing"].get("write_s", float("nan"))),
                          "spp": int(record["accumulation"]["effective_spp"]), "renderer": record["renderer"], "denoiser": str(record.get("denoiser")), "firefly_off": firefly_off, "launch_elapsed_s": float(capture["elapsed_s"])})
COST = pd.DataFrame(cost_rows)
stage.done("MEASURED", views=len(COST), folders=len(cost_folders))
vram_rows = []
for csv_path in sorted((ATTEMPT_ROOT / "logs").glob("process_vram_*of*_*.csv")):
    frame_ = pd.read_csv(csv_path)
    vram_rows.append({"log": csv_path.name, "samples": int(frame_["utc"].nunique()), "peak_job_mib": int(frame_.groupby("utc")["used_mib"].sum().max()) if len(frame_) else 0})
VRAM = pd.DataFrame(vram_rows)
COST_SUMMARY = COST.groupby(["camera", "component"], as_index=False).agg(views=("render_s", "count"), render_s_median=("render_s", "median"), render_s_p95=("render_s", lambda s: float(s.quantile(0.95))))
RUN.write_text(RUN.dir("tables") / "render_cost.csv", COST.to_csv(index=False), role="table")
RUN.write_text(RUN.dir("tables") / "render_vram.csv", VRAM.to_csv(index=False), role="table")
display(COST_SUMMARY)
display(VRAM)
launch_s = LAUNCHES.loc[LAUNCHES["ok"], "elapsed_s"].astype(float)
print(f"[COST] views={len(COST)} render_s_median={COST['render_s'].median():.2f} p95={COST['render_s'].quantile(0.95):.2f} launch_s_median={launch_s.median():.1f} peak_job_vram_mib={VRAM['peak_job_mib'].max() if len(VRAM) else 'none'} spp={sorted(COST['spp'].unique().tolist())} renderers={sorted(COST['renderer'].unique().tolist())}")

# %% [markdown]
# ### 7.3 Figures
#
# The share of in-range, in-sight frames not black per condition, and the first JWST and Roman pose of the population under each condition.

# %%
# draw the shares and a contact sheet
fig, axes = plt.subplots(1, 2, figsize=(15, 5))
for ax, metric in zip(axes, ("not_black", "delivered_zero_share"), strict=True):
    means = pop.groupby(["target", "condition"])[metric].mean().unstack()
    means.plot.bar(ax=ax)
    ax.set(title=f"{metric.replace('_', ' ')} over the in-range, in-sight views", ylabel="share")
fig.tight_layout()
FIG_SHARES = figures.publish(fig, RUN.dir("figures") / "onboard_shares.png", subject="share of in-range, in-sight inspector v3 views whose spacecraft is not black, and the median spacecraft zero share, per condition", sidecar={"shares": SHARES.to_dict(orient="records")}, dpi=FIGURE_DPI)
print(f"[FIGURES shares] path={FIG_SHARES} conditions={sorted(pop['condition'].unique())}")
sheet = pop[pop["condition"] == "onboard"].sort_values("delivered_zero_share", ascending=False).drop_duplicates("target").head(2)
SHEET_CONDITIONS = ("fixed_287", "declared", "onboard", *(("onboard_direct",) if VERIFIED else ()))
fig, axes = plt.subplots(len(sheet), len(SHEET_CONDITIONS), figsize=(5 * len(SHEET_CONDITIONS), 4 * max(1, len(sheet))), squeeze=False)
sheet_record = []
for i, row in enumerate(sheet.itertuples()):
    for j, condition in enumerate(SHEET_CONDITIONS):
        frame = np.load(AUDIT / condition / f"{row.pose}__{row.camera}__rgb.npy")
        part = AUDITED[(AUDITED["pose"] == row.pose) & (AUDITED["camera"] == row.camera) & (AUDITED["condition"] == condition)].iloc[0]
        axes[i, j].imshow(frame)
        axes[i, j].set(title=f"{row.pose} {row.camera} {condition}: zero {part['delivered_zero_share']:.2f}", xticks=[], yticks=[])
        sheet_record.append({"pose": row.pose, "camera": row.camera, "condition": condition, "zero_share": float(part["delivered_zero_share"])})
fig.tight_layout()
FIG_SHEET = figures.publish(fig, RUN.dir("figures") / "onboard_contact_sheet.png", subject="the darkest in-range onboard view of each target beside the fixed and declared exposures, and its direct render when verified", sidecar={"frames": sheet_record}, dpi=FIGURE_DPI)
print(f"[FIGURES] shares={FIG_SHARES} sheet={FIG_SHEET}")

# %% [markdown]
# ## 8. Acceptance & Close-Out
#
# ### 8.1 Acceptance
#
# OE-01 to OE-04 are run checks; OE-05 records the finding against the done-when bar on the direct renders, the project team's choice of Nov 3 once the denoiser was shown not to preserve a sum of lights.

# %%
# record the acceptance criteria
SAMPLER.set_phase("acceptance")
views_expected = len(POSES) * len(CAMERAS) * 3 + sum(1 for r in direct) * len(CAMERAS) + (len(VERIFY_PLAN) if VERIFIED else 0)
ACCEPT.record("OE-01", "Every view rendered path traced at 128 samples with the denoiser on and the firefly filter declared off", passed=len(COST) >= views_expected and bool((COST["renderer"] == "PathTracing").all()) and bool((COST["spp"] == 128).all()) and bool((COST["denoiser"] == "True").all()) and bool(COST["firefly_off"].all()), measured=f"views={len(COST)} expected={views_expected} renderers={sorted(COST['renderer'].unique())} spp={sorted(COST['spp'].unique().tolist())} firefly_off_all={bool(COST['firefly_off'].all())}", evidence="tables/render_cost.csv, views/<target>/<pose>/renders/kit_contract.json")
agree = AUDITED[AUDITED["population"] & AUDITED["condition"].isin(["onboard", "onboard_direct"])].pivot_table(index=["pose", "camera"], columns="condition", values="not_black", aggfunc="first") if VERIFIED else pd.DataFrame()
ACCEPT.record("OE-02", "Every population view's composed onboard frame, which the controller saw, has the not-black verdict of its direct render", passed=VERIFIED and len(agree) > 0 and bool((agree["onboard"] == agree["onboard_direct"]).all()), measured=(f"agree={int((agree['onboard'] == agree['onboard_direct']).sum())} of {len(agree)} composed_over_direct_linear=[{VERIFY_CMP['composed_over_direct_linear'].min():.3f}, {VERIFY_CMP['composed_over_direct_linear'].max():.3f}] all_lights_linear=[{COMPOSITION['composed_over_direct_linear'].min():.3f}, {COMPOSITION['composed_over_direct_linear'].max():.3f}]" if VERIFIED else "direct renders absent"), evidence="tables/verify_vs_composed.csv, tables/composition.csv, tables/frames.csv")
ACCEPT.record("OE-03", "No step without a target within reach brightens or lights", passed=EMPTY_OK and len(empty) > 0, measured=f"steps_without_target={len(empty)} no_return={int((empty['range_available'] == 'no return').sum())}", evidence="ledger.jsonl, tables/closed_loop.csv")
ACCEPT.record("OE-04", "The offline replay from saved frames alone writes a byte-identical ledger", passed=bool(REPLAY["byte_identical"]), measured=f"replay={REPLAY['sha256'][:16]} run={REPLAY['reference_sha256'][:16]}", evidence="reports/replay_ledger.json")
onboard_both = SHARES[(SHARES["condition"] == ("onboard_direct" if VERIFIED else "onboard")) & (SHARES["target"] == "both")].iloc[0]
ACCEPT.record("OE-05", "Every in-range, in-sight view shows the spacecraft not black on most of its pixels under the onboard controller, judged on its direct render (the amended done-when, a recorded decision)", passed=VERIFIED and bool(int(onboard_both["frames"]) > 0 and int(onboard_both["not_black"]) == int(onboard_both["frames"])), measured=f"{onboard_both['condition']} {int(onboard_both['not_black'])} of {int(onboard_both['frames'])}, Wilson [{onboard_both['ci_low']:.3f}, {onboard_both['ci_high']:.3f}]", evidence="tables/shares.csv, tables/frame_audit/delivered.csv")
display(ACCEPT.frame())
ACCEPTANCE_PATH = RUN.write_json(RUN.dir("reports") / "acceptance.json", ACCEPT.payload(), role="report")
print(f"[ACCEPTANCE] green={ACCEPT.green} counts={ACCEPT.counts} path={ACCEPTANCE_PATH}")

# %% [markdown]
# ### 8.2 Compute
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
# ### 8.3 Close-Out
#
# The headline readings, the device's memory integrity at the end, and the artifact paths a reviewer needs.

# %%
# close the run with the headline readings and artifact paths
ECC_END = subprocess.run(["nvidia-smi", f"--query-gpu={ECC_FIELDS}", "--format=csv,noheader"], capture_output=True, text=True, check=True).stdout.strip()
ELAPSED_S = time.perf_counter() - NOTEBOOK_STARTED
HEADLINE = {f"{r.condition}_{r.target}": {"not_black": int(r.not_black), "frames": int(r.frames), "share": r.share, "ci": [r.ci_low, r.ci_high], "zero_share_median": r.zero_share_median} for r in SHARES.itertuples()}
SUMMARY = {**RUN.identity(), "attempt": ATTEMPT["attempt_id"], "protocol_sha256": ATTEMPT["protocol_sha256"], "poses": len(POSES), "views": len(COST), "headline": HEADLINE, "still_black": len(STILL_BLACK), "empty_space_ok": EMPTY_OK,
           "replay_byte_identical": bool(REPLAY["byte_identical"]), "ledger_sha256": hashlib.sha256(LEDGER_PATH.read_bytes()).hexdigest(), "composition_worst_x255": float(COMPOSITION["composed_vs_direct_rgb_x255"].max()) if len(COMPOSITION) else None,
           "render_s_median": float(COST["render_s"].median()), "launch_s_median": float(launch_s.median()), "peak_job_vram_mib": int(VRAM["peak_job_mib"].max()) if len(VRAM) else None, "ecc_start": ECC_START, "ecc_end": ECC_END,
           "acceptance_green": ACCEPT.green, "acceptance_counts": ACCEPT.counts, "device_uuid": GRANTED.device_uuids[0], "elapsed_s": round(ELAPSED_S, 1)}
SUMMARY_PATH = RUN.write_json(RUN.dir("reports") / "run_summary.json", SUMMARY, role="report")
display(SHARES)
print(f"[ECC] start={ECC_START} end={ECC_END}")
print(f"[{EXPERIMENT} done] green={ACCEPT.green} poses={len(POSES)} views={len(COST)} ledger={LEDGER_PATH} measured={MEASURED} summary={SUMMARY_PATH} elapsed_s={ELAPSED_S:.1f}")
