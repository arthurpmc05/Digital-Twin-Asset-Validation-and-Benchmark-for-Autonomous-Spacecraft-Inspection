# %% [markdown]
# # Fidelity Compute Curve V1
#
# Render fidelity regression study, experiment `fidelity_compute_curve_v1`, plan-item. The lane run of record places three lanes at one setting each; this run sweeps samples per pixel, the denoiser and the frame resolution around that production point on the same retained views, and reads every point against the same path-traced reference with its cost. It also reads how each lane and sample count shows the authored damage of the pinned anomaly scenes. Protocol `studies/render_fidelity_regression/protocols/fidelity_compute_curve_v1.md`.

# %% [markdown]
# ## Contents
#
# - [1. Setup & Provenance](#1-setup--provenance)
# - [2. Parameters](#2-parameters)
# - [3. Points & Views](#3-points--views)
# - [4. Captures](#4-captures)
# - [5. Frames](#5-frames)
# - [6. Fidelity](#6-fidelity)
# - [7. Cost & Curve](#7-cost--curve)
# - [8. Damage Observability](#8-damage-observability)
# - [9. Figures](#9-figures)
# - [10. Acceptance & Close-Out](#10-acceptance--close-out)

# %% [markdown]
# ## 1. Setup & Provenance
#
# ### 1.1 Imports & Environment
#
# The pinned kernel, the package harness and the device array module. Captures and metrics are the lane experiment's own functions, so a point of this curve is rendered and measured exactly as a lane of the lane run is.

# %%
# imports
import json  # reports and records
import math  # Lambert radiance of the fixture targets
import os  # environment knobs and attempt binding
import platform  # runtime identity
import queue  # the pool of Kit shader cache lanes concurrent launches draw from
import sys  # interpreter identity
import time  # wall-clock for the run and each phase
from collections import Counter  # the rgb encodings the RTX captures recorded
from concurrent.futures import ThreadPoolExecutor, as_completed  # concurrent launches
from pathlib import Path  # every path in this run

import cupy as cp  # NVIDIA CuPy: device arrays for the per-pixel comparisons and the resampling
import matplotlib.pyplot as plt  # curve figures
import numpy as np  # buffers read from disk
import pandas as pd  # evidence tables
from cupyx.scipy import ndimage as cp_ndimage  # device Gaussian window and resampling
from IPython.display import display  # dataframe display
from tqdm.auto import tqdm  # one progress bar over the launches

import dtlib  # package root
from dtlib import (  # harness
    acceptance,
    allocation,
    cache,
    config,
    container,
    costmodel,
    devicehealth,
    figures,
    lanefixtures,
    lanemetrics,
    lanerun,
    lanes,
    materialvariant,
    perf,
    raster,
    regression,
    report,
    run,
    telemetry,
)

NOTEBOOK_STARTED = time.perf_counter()
EXPERIMENT = "fidelity_compute_curve_v1"
LANE_EXPERIMENT = "raster_tradeoff_v1"
STUDY = "render_fidelity_regression"
TEAM_ROOT = Path(dtlib.__file__).resolve().parents[2]
report.defined("ENV", experiment=EXPERIMENT, study=STUDY, python=platform.python_version(), executable=sys.executable, numpy=np.__version__, pandas=pd.__version__, cupy=cp.__version__, team_root=TEAM_ROOT)

# %% [markdown]
# ### 1.2 Allocation
#
# Every capture and every per-pixel comparison runs on the device granted here. A run with no device stops here.

# %%
# read the granted allocation and pin the array module to the granted device
GRANTED = allocation.detect()
display(pd.DataFrame([{"job_id": GRANTED.job_id or "absent", "source": GRANTED.source, "shards": GRANTED.shards, "slice_mib": GRANTED.slice_mib, "budget_mib": GRANTED.budget_mib, "cpus": GRANTED.cpus, "device_uuid": (GRANTED.device_uuids[0] if GRANTED.device_uuids else "absent")}]).T.rename(columns={0: "value"}))
if not (GRANTED.in_allocation and GRANTED.device_uuids):
    raise RuntimeError(f"{EXPERIMENT} needs a granted device: in_allocation={GRANTED.in_allocation} devices={len(GRANTED.device_uuids)}")
xp = cp
GAUSSIAN = cp_ndimage.gaussian_filter
DEVICE_UUID = GRANTED.device_uuids[0]
report.defined("ALLOC", in_allocation=GRANTED.in_allocation, budget_mib=GRANTED.budget_mib, device=DEVICE_UUID, array_module=xp.__name__)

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
GIT = run.git_identity(TEAM_ROOT)
report.defined("ATTEMPT", attempt=ATTEMPT["attempt_id"], protocol_sha256=ATTEMPT["protocol_sha256"][:16], seed=run.PROJECT_SEED, code_commit=GIT["commit"][:12], worktree=GIT["state"])

# %% [markdown]
# ### 1.4 Device Health & Telemetry
#
# The card's memory-integrity state is read at the start and again at close-out, and compute sampling starts here.

# %%
# snapshot ECC and start the compute sampler
print(f"[DEVICE] reading the memory-integrity state of {DEVICE_UUID} before any capture", flush=True)
ECC_START = devicehealth.ecc_snapshot(DEVICE_UUID)
if str(ECC_START.get("remap_pending", "No")).strip().lower() == "yes":
    raise RuntimeError(f"the granted card {ECC_START['uuid']} has a pending row remap; resubmit after the system operator resets it")
SAMPLER = telemetry.Sampler(interval_s=float(os.environ.get("DT_TELEMETRY_INTERVAL_S", "5")), device_uuid=DEVICE_UUID).start()
SAMPLER.set_phase("setup")
print(f"[DEVICE] uuid={ECC_START['uuid']} ecc_mode={ECC_START['mode']} corrected={ECC_START['corrected_volatile']} uncorrected={ECC_START['uncorrected_volatile']} remap_pending={ECC_START['remap_pending']} telemetry_interval_s={SAMPLER.interval_s}")

# %% [markdown]
# ## 2. Parameters
#
# The production point (frame, sample count, settle frames, annotators, exposure and Kit knobs) is read from the lane experiment's own layer, so the reference of this curve is the reference of the lane run. This experiment's layer adds only the sweep.

# %%
# resolve and freeze the configuration
K = config.Registry(EXPERIMENT, [TEAM_ROOT / "config" / "common" / "pipeline.yaml", TEAM_ROOT / "config" / "experiments" / f"{LANE_EXPERIMENT}.yaml", TEAM_ROOT / "config" / "experiments" / f"{EXPERIMENT}.yaml"])
RUN_MODE = K.run_mode
RELEASE_STAGE = K("CURVE_RELEASE_STAGE", "", config.as_path, note="the pinned inspection scene root rendered; set per target")
RENDERS_ROOT = K("CURVE_RENDERS_ROOT", "", config.as_path, note="the release's validation_renders folder, whose reports carry the retained views and exposures")
FIXTURE_CERTIFICATE = K("CURVE_FIXTURE_CERTIFICATE", "", str, note="lane_fixtures_v1 fixture_certificate.json of the same release; calibrates the rasterized lane's display gain")
FIXTURE_DIR = K("CURVE_FIXTURE_DIR", "", str, note="folder holding that run's fixture stage fixtures.usda and plan.json; empty reads the fixture folder beside the certificate's reports")
ANOMALY_RELEASE = K("CURVE_ANOMALY_RELEASE", "", str, note="the pinned anomaly scenes version folder; empty skips the damage sweep with FC-06 blocked")
CATALOGUE_PATH = K("CURVE_LANE_CATALOGUE", "config/lanes/raster_lanes_v1.yaml", config.as_path)
REFERENCE_ID = K("CURVE_REFERENCE_LANE", "pt_mdl")
SIDE_LANE_IDS = K("CURVE_LANES", "rt2,nvdiffrast_preview_normals", config.as_str_list)
PRESETS = K("CURVE_PRESETS", "mirror_specular,grazing_relief,sunshield_backlit", config.as_str_list, test=K("CURVE_PRESETS_TEST", "mirror_specular", config.as_str_list))
VIEW_COUNT = K("CURVE_VIEWS", 12, int, test=K("CURVE_VIEWS_TEST", 2, int), units="views")
SPP_LADDER = [int(v) for v in K("CURVE_SPP_LADDER", "4,16,64", config.as_str_list, test=K("CURVE_SPP_LADDER_TEST", "4,16", config.as_str_list), units="samples")]
SCALE_LADDER = [float(v) for v in K("CURVE_SCALE_LADDER", "0.5,0.75,1.0", config.as_str_list, test=K("CURVE_SCALE_LADDER_TEST", "0.5,1.0", config.as_str_list), units="fraction")]
RESAMPLE = K("CURVE_RESAMPLE", "bilinear", valid="bilinear|nearest")
REFERENCE_REPEATS = K("CURVE_REFERENCE_REPEATS", 2, int, units="launches")
RENDER_WORKERS = K("CURVE_RENDER_WORKERS", 1, int, units="workers")
REQUIRED_MIB = K("CURVE_REQUIRED_MIB", 11400, int, units="MiB")
DAMAGE = K("CURVE_DAMAGE", True, config.as_bool)
DAMAGE_SCENE = K("CURVE_DAMAGE_SCENE", "combined_full")
DAMAGE_VIEW_SUFFIX = K("CURVE_DAMAGE_VIEW_SUFFIX", "_diagnostic")
DAMAGE_SITES = K("CURVE_DAMAGE_SITES", 6, int, test=K("CURVE_DAMAGE_SITES_TEST", 1, int), units="sites")
DAMAGE_SWEEPS = K("CURVE_DAMAGE_SWEEPS", "reference,samples,lane", config.as_str_list, test=K("CURVE_DAMAGE_SWEEPS_TEST", "reference,lane", config.as_str_list), note="sweeps whose production-frame points render the damage site views")
DAMAGE_LANES = K("CURVE_DAMAGE_LANES", "", config.as_str_list, test=K("CURVE_DAMAGE_LANES_TEST", "nvdiffrast_preview_normals", config.as_str_list), note="side lanes that render the damage site views; empty means every side lane")
DAMAGE_SNR_MIN = K("CURVE_DAMAGE_SNR_MIN", 3.0, float, units="ratio")
STALL_WINDOW_S = K("CURVE_STALL_WINDOW_S", 900.0, float, units="s")
FIGURE_DPI = K("CURVE_FIGURE_DPI", 150, int)
VARIANT_PRIM = K("TRADEOFF_VARIANT_PRIM", "/World/Environment")
VARIANT_SET = K("TRADEOFF_VARIANT_SET", "lighting")
WIDTH = K("TRADEOFF_WIDTH", 1920, int, units="px")
HEIGHT = K("TRADEOFF_HEIGHT", 1080, int, units="px")
TOTAL_SPP = K("TRADEOFF_TOTAL_SPP", 128, int, units="samples")
SETTLE_FRAMES = K("TRADEOFF_SETTLE_FRAMES", 16, int, units="frames")
TEMPORAL_MODES = K("TRADEOFF_TEMPORAL_MODES", "RealTimePathTracing,RaytracedLighting", config.as_str_list)
ANNOTATORS = K("TRADEOFF_ANNOTATORS", "rgb,HdrColor,distance_to_camera,semantic_segmentation")
TILE_PX = K("TRADEOFF_TILE_PX", 16, int, units="px")
CLIPPING = tuple(float(v) for v in K("TRADEOFF_CLIPPING", "0.5,2000", config.as_str_list))
TIMEOUT_S = K("TRADEOFF_TIMEOUT_S", 7200.0, float, units="s")
GAIN_EDGE_WINDOW_PX = K("TRADEOFF_GAIN_EDGE_WINDOW_PX", 12, float, units="px")
RESUME = K("TRADEOFF_RESUME", True, config.as_bool)
LANE_WARMUP = K("TRADEOFF_LANE_WARMUP", True, config.as_bool)
EXPOSURE_KNOBS = {name: K(name, default, cast) for name, default, cast in (
    ("EXPOSURE_TONEMAP_OP", 1, int), ("EXPOSURE_FILM_ISO", 100.0, float), ("EXPOSURE_F_NUMBER", 5.0, float), ("EXPOSURE_RESPONSIVITY", 1.0, float), ("EXPOSURE_SRGB_TO_GAMMA", True, config.as_bool),
    ("EXPOSURE_LADDER", "2.0,2e-9,1", str), ("EXPOSURE_LADDER_SPP", 32, int), ("EXPOSURE_BAND_LOW", 0.05, float), ("EXPOSURE_BAND_HIGH", 0.90, float), ("EXPOSURE_TARGET_MEDIAN", 0.2121, float),
    ("EXPOSURE_CLIPPED_MAX", 0.25, float), ("EXPOSURE_SUBJECT_MIN_FRACTION", 0.02, float), ("EXPOSURE_DEPTH_BACKGROUND_FACTOR", 3.0, float), ("EXPOSURE_PROBE_STOPS", 2.0, float), ("EXPOSURE_SETTLE_STEPS", 1, int),
)}
RELEASED_DENOISER = K("RENDER_DENOISER", True, config.as_bool)
KIT_KNOBS = {"KIT_EXPERIENCE": K("KIT_EXPERIENCE", "/isaac-sim/apps/isaacsim.exp.base.kit"), "KIT_WARMUP_STEPS": K("KIT_WARMUP_STEPS", 2, int, units="steps")}
CONFIG_HASH = K.freeze()
for name, path in (("CURVE_RELEASE_STAGE", RELEASE_STAGE), ("CURVE_RENDERS_ROOT", RENDERS_ROOT)):
    if not str(path) or str(path) == "." or not path.exists():
        raise FileNotFoundError(f"DT_{name}={str(path)!r} does not exist; name the target's pinned scene root and its validation_renders folder")
# the fixture stage is read long after the captures, so a missing one is refused here, before any launch
FIXTURE_ROOT = (Path(FIXTURE_DIR) if FIXTURE_DIR else Path(FIXTURE_CERTIFICATE).parent.parent / "fixture") if FIXTURE_CERTIFICATE else None
if FIXTURE_ROOT is not None:
    absent = [str(FIXTURE_ROOT / name) for name in ("fixtures.usda", "plan.json") if not (FIXTURE_ROOT / name).is_file()]
    if not Path(FIXTURE_CERTIFICATE).is_file() or absent:
        raise FileNotFoundError(f"DT_CURVE_FIXTURE_CERTIFICATE={FIXTURE_CERTIFICATE!r} needs its run's fixture stage and plan: missing {absent or [FIXTURE_CERTIFICATE]}; name the folder that holds them in DT_CURVE_FIXTURE_DIR")
if RENDER_WORKERS < 1:
    raise ValueError(f"CURVE_RENDER_WORKERS must be positive, got {RENDER_WORKERS}")
if GRANTED.budget_mib < REQUIRED_MIB * RENDER_WORKERS:
    raise RuntimeError(f"budget {GRANTED.budget_mib} MiB is below the {REQUIRED_MIB} MiB each of {RENDER_WORKERS} concurrent launch(es) needs; resubmit with more slices or fewer workers")
RUN = run.Run.open(EXPERIMENT, Path(os.environ.get("DT_RUNS_ROOT", WORKSPACE / "runs")), CONFIG_HASH, run_mode=RUN_MODE, subdirs=("reports", "figures", "tables", "logs"), resolved_config_yaml=K.to_yaml())
ACCEPT = acceptance.Sheet(EXPERIMENT)
RELEASE_SHA = run.sha256_file(RELEASE_STAGE)
display(pd.DataFrame(K.rows())[["knob", "value", "source", "units"]])
print(f"[PARAMS] mode={RUN_MODE} release={RELEASE_STAGE} sha256={RELEASE_SHA[:16]} frame={WIDTH}x{HEIGHT} production_spp={TOTAL_SPP} spp_ladder={SPP_LADDER} scale_ladder={SCALE_LADDER} side_lanes={SIDE_LANE_IDS} presets={PRESETS} views_per_preset={VIEW_COUNT} workers={RENDER_WORKERS} damage={DAMAGE} config_hash={CONFIG_HASH[:12]} run={RUN.run_id}")

# %% [markdown]
# ## 3. Points & Views
#
# ### 3.1 Sweep Points
#
# Each sweep moves one knob from the production point: samples per pixel with the denoiser as released, the same counts and the production count with the denoiser off, the frame scale at the production count, and each side lane at each frame scale. The table carries no cross term it did not render.

# %%
# list the sweep points
CATALOGUE = lanes.load_catalogue(TEAM_ROOT / CATALOGUE_PATH if not CATALOGUE_PATH.is_absolute() else CATALOGUE_PATH)
REFERENCE_LANE = CATALOGUE[REFERENCE_ID]
if REFERENCE_LANE.role != "reference":
    raise ValueError(f"CURVE_REFERENCE_LANE {REFERENCE_ID} has role {REFERENCE_LANE.role}, not reference")
SIDE_LANES = lanes.select(CATALOGUE, SIDE_LANE_IDS)
if not all(0.0 < s <= 1.0 for s in SCALE_LADDER) or 1.0 not in SCALE_LADDER:
    raise ValueError(f"CURVE_SCALE_LADDER {SCALE_LADDER} must lie in (0, 1] and include the production frame 1.0")
if any(n >= TOTAL_SPP for n in SPP_LADDER):
    raise ValueError(f"CURVE_SPP_LADDER {SPP_LADDER} must stay below the production count {TOTAL_SPP}")


def frame_size(scale: float) -> tuple[int, int]:
    """The frame at one scale of the production frame, each side even."""
    return int(round(WIDTH * scale / 2)) * 2, int(round(HEIGHT * scale / 2)) * 2


def point(ident: str, lane: lanes.Lane, sweep: str, *, spp: int, scale: float, denoiser: bool) -> dict:
    """One measured setting."""
    width, height = frame_size(scale)
    return {"point": ident, "lane": lane.id, "backend": lane.backend, "mode": str(lane.mode), "sweep": sweep, "spp": spp, "scale": scale, "denoiser": denoiser, "width": width, "height": height}


POINTS = [point("reference", REFERENCE_LANE, "reference", spp=TOTAL_SPP, scale=1.0, denoiser=RELEASED_DENOISER)]
POINTS += [point(f"spp_{n:04d}", REFERENCE_LANE, "samples", spp=n, scale=1.0, denoiser=RELEASED_DENOISER) for n in SPP_LADDER]
POINTS += [point(f"spp_{n:04d}_denoiser_{'off' if RELEASED_DENOISER else 'on'}", REFERENCE_LANE, "denoiser", spp=n, scale=1.0, denoiser=not RELEASED_DENOISER) for n in [*SPP_LADDER, TOTAL_SPP]]
POINTS += [point(f"scale_{int(round(s * 100)):03d}", REFERENCE_LANE, "resolution", spp=TOTAL_SPP, scale=s, denoiser=RELEASED_DENOISER) for s in SCALE_LADDER if s != 1.0]
POINTS += [point(f"{lane.id}_scale_{int(round(s * 100)):03d}", lane, "lane", spp=TOTAL_SPP if lane.backend == "rtx" else 0, scale=s, denoiser=RELEASED_DENOISER) for lane in SIDE_LANES for s in SCALE_LADDER]
POINT = {p["point"]: p for p in POINTS}
POINT_TABLE = pd.DataFrame(POINTS)
POINT_TABLE.to_csv(RUN.dir("tables") / "points.csv", index=False)
display(POINT_TABLE)
print(f"[POINTS] points={len(POINTS)} by_sweep={POINT_TABLE['sweep'].value_counts().to_dict()} rtx_points={int((POINT_TABLE['backend'] == 'rtx').sum())}")

# %% [markdown]
# ### 3.2 Retained Views
#
# Each lighting preset's retained cameras and calibrated exposure come from the release's own validation report, the population of the lane run of record.

# %%
# read every preset's retained views and tag them with their lighting variant
VIEWS_BY_PRESET = {}
stage = report.start("VIEWS", presets=len(PRESETS), views_per_preset=VIEW_COUNT)
for preset in report.track(stage, PRESETS):
    report_path = RENDERS_ROOT / preset / "capture_report.json"
    VIEWS_BY_PRESET[preset] = [{**view, "name": f"{preset}__{view['name']}", "variant": {"set": VARIANT_SET, "selection": preset}} for view in raster.retained_views(report_path, count=VIEW_COUNT)]
    print(f"[VIEWS preset] preset={preset} views={len(VIEWS_BY_PRESET[preset])} exposure_s={VIEWS_BY_PRESET[preset][0]['exposure_time_s']} report={report_path} sha256={run.sha256_file(report_path)[:16]}")
ALL_VIEWS = [view for preset in PRESETS for view in VIEWS_BY_PRESET[preset]]
stage.done("MEASURED", views=len(ALL_VIEWS))
display(pd.DataFrame(ALL_VIEWS)[["name", "focal_length_mm", "exposure_time_s"]])

# %% [markdown]
# ### 3.3 Lighting Wrappers For The Rasterized Lane
#
# The rasterized lane reads a composed stage and cannot switch a variant between views, so each preset gets a wrapper that selects its lighting variant over the release, reopened and read back.

# %%
# author and verify one lighting wrapper per preset
from pxr import Usd  # noqa: E402 - the USD bindings, needed only from here


def lit_wrappers(scene: Path, folder: Path, presets: list[str]) -> dict[str, Path]:
    """One wrapper per lighting preset over a scene, each verified to hold its selection."""
    out = {}
    for preset in tqdm(presets, desc="lighting wrappers", unit="preset"):
        path = folder / preset / f"lit_{preset}.usda"
        materialvariant.author_wrapper(scene, path, selection=preset, variant_set=VARIANT_SET)
        wrapper = Usd.Stage.Open(str(path))
        held = wrapper.GetPrimAtPath(VARIANT_PRIM).GetVariantSets().GetVariantSet(VARIANT_SET).GetVariantSelection()
        if held != preset:
            raise RuntimeError(f"lighting wrapper {path} holds {held!r}, not {preset!r}")
        out[preset] = path
    return out


print(f"[LIT] authoring one wrapper per preset over {RELEASE_STAGE.name}: presets={PRESETS} variant_set={VARIANT_SET} prim={VARIANT_PRIM}", flush=True)
LIT = lit_wrappers(RELEASE_STAGE, WORKSPACE / "stages", PRESETS)
print(f"[LIT] wrappers={len(LIT)} presets={list(LIT)} folder={WORKSPACE / 'stages'} each reopened and read back on its selection")

# %% [markdown]
# ## 4. Captures
#
# ### 4.1 Launch Plan
#
# Every RTX point renders every preset's views in one launch, the real-time lane after its settle frames at each pose, and the reference renders twice in separate launches. Launches are independent, so `CURVE_RENDER_WORKERS` of them run at once, each RTX launch on its own Kit shader cache lane.

# %%
# list the launches and the shader cache lanes they render on
SAMPLER.set_phase("captures")


def views_for(lane: lanes.Lane, views: list[dict]) -> list[dict]:
    """The views as one lane renders them, with the settle frames when it accumulates."""
    return [{**v, "settle_frames": SETTLE_FRAMES if str(lane.mode) in TEMPORAL_MODES else 0} for v in views]


def rtx_knobs(denoiser: bool) -> dict:
    """The Kit and exposure knobs of one RTX launch."""
    return {**EXPOSURE_KNOBS, **KIT_KNOBS, "RENDER_DENOISER": denoiser}


def launch_spp(p: dict) -> int | None:
    """The samples one Kit iteration renders for a point: its own count below the production count, so one iteration is the whole frame; the launch default otherwise."""
    return int(p["spp"]) if p["mode"] == str(REFERENCE_LANE.mode) and 0 < p["spp"] < TOTAL_SPP else None


def kit_cache_cold(lane: lanes.Lane, cache_lane: int) -> bool:
    """True when the capture shader cache this lane's launch mounts on its cache lane holds nothing yet."""
    directory = container.OV_CACHE_ROOT / f"capture_suite_raster_{str(lane.mode).lower()}_lane{cache_lane}"
    return not directory.exists() or not any(directory.iterdir())


def launches_of(p: dict) -> list[dict]:
    """The launches of one point: one per repeat for an RTX lane, which renders every preset's views in a launch, and one per repeat and preset for the rasterized lane."""
    lane = CATALOGUE[p["lane"]]
    repeats = range(REFERENCE_REPEATS if p["sweep"] == "reference" else 1)
    if lane.backend == "rtx":
        return [{"point": p["point"], "repeat": repeat, "preset": "all", "lane": lane, "views": views_for(lane, ALL_VIEWS), "stage": RELEASE_STAGE, "work": WORKSPACE / "stages" / "release"} for repeat in repeats]
    return [{"point": p["point"], "repeat": repeat, "preset": preset, "lane": lane, "views": views_for(lane, VIEWS_BY_PRESET[preset]), "stage": LIT[preset], "work": WORKSPACE / "stages" / preset} for repeat in repeats for preset in PRESETS]


JOBS = [job for p in POINTS for job in launches_of(p)]
ACTIVE_WORKERS = min(RENDER_WORKERS, len(JOBS))
CACHE_LANES = list(range(ACTIVE_WORKERS))
RTX_MODES = {str(CATALOGUE[p["lane"]].mode): CATALOGUE[p["lane"]] for p in POINTS if p["backend"] == "rtx"}
display(pd.DataFrame([{"point": j["point"], "repeat": j["repeat"], "preset": j["preset"], "lane": j["lane"].id, "views": len(j["views"])} for j in JOBS]))
print(f"[LAUNCH PLAN] launches={len(JOBS)} workers_requested={RENDER_WORKERS} workers_effective={ACTIVE_WORKERS} cache_lanes={CACHE_LANES} rtx_modes={sorted(RTX_MODES)} required_mib={REQUIRED_MIB * ACTIVE_WORKERS} budget_mib={GRANTED.budget_mib}")
# under a lane run contract every finished launch is a unit with its checkpoint row and gate verdicts; outside one this writes nothing
LANE = lanerun.Run(units_total=len(JOBS)).start()

# %% [markdown]
# ### 4.2 Shader Cache Warm-Up
#
# Each cache lane a measured RTX launch can draw is warmed, per render mode, by one discarded single-view launch when its cache is cold, so no measured frame comes from a first-use compile.

# %%
# warm every cold shader cache lane the measured launches can draw
WARMUPS = [(lane, cache_lane) for lane in RTX_MODES.values() for cache_lane in CACHE_LANES if LANE_WARMUP and kit_cache_cold(lane, cache_lane)]
stage = report.start("CACHE LANE WARM-UP", warmups=len(WARMUPS), lanes=CACHE_LANES, modes=sorted(RTX_MODES))


def warm(lane: lanes.Lane, cache_lane: int) -> dict:
    """One discarded single-view launch that compiles a cache lane's shaders for a render mode."""
    result = raster.capture_lane(lane, release=RELEASE_STAGE, views=views_for(lane, ALL_VIEWS[:1]), out_dir=WORKSPACE / "captures" / "warmup" / f"lane{cache_lane}" / lane.id, work_dir=WORKSPACE / "stages" / "release", knobs=rtx_knobs(RELEASED_DENOISER), width=WIDTH, height=HEIGHT, total_spp=TOTAL_SPP, clipping=CLIPPING, annotators=ANNOTATORS, require_semantic_classes=2, timeout_s=TIMEOUT_S, cache=cache.Cache(WORKSPACE / "cache" / "warmup", enabled=False), repeat=0, resume=False, extra_flags=["--variant-prim", VARIANT_PRIM], cache_lane=cache_lane)
    if not result.ok:
        raise RuntimeError(f"warm-up of cache lane {cache_lane} for {lane.mode} failed: {result.reason} log={result.log_path}")
    return {"mode": str(lane.mode), "cache_lane": cache_lane, "launch_s": round(result.elapsed_s, 2)}


WARM_ROWS = []
LANE.phase("warmup")
if WARMUPS:
    with ThreadPoolExecutor(max_workers=ACTIVE_WORKERS, thread_name_prefix="warmup") as pool:
        for future in as_completed([pool.submit(warm, lane, cache_lane) for lane, cache_lane in WARMUPS]):
            WARM_ROWS.append(future.result())
            stage.step(warmed=len(WARM_ROWS), of=len(WARMUPS), last=WARM_ROWS[-1])
stage.done("MEASURED", warmed=len(WARM_ROWS), already_warm=len(RTX_MODES) * len(CACHE_LANES) - len(WARMUPS))

# %% [markdown]
# ### 4.3 Measured Launches
#
# The launches run on the worker pool; each takes a free cache lane for its duration and returns it, so no two concurrent launches write one Kit cache.

# %%
# capture every point, and the reference a second time, on the worker pool
SLOTS: queue.Queue = queue.Queue()
for cache_lane in CACHE_LANES:
    SLOTS.put(cache_lane)


def launch(index: int) -> tuple[int, int, bool, raster.ProbeResult]:
    """One launch on a free cache lane; the lane returns to the pool when the launch ends."""
    job = JOBS[index]
    p, lane = POINT[job["point"]], job["lane"]
    cache_lane = SLOTS.get()
    try:
        cold = lane.backend == "rtx" and kit_cache_cold(lane, cache_lane)
        out_dir = WORKSPACE / "captures" / job["point"] / f"repeat_{job['repeat']}" / job["preset"]
        result = raster.capture_lane(lane, release=job["stage"], views=job["views"], out_dir=out_dir, work_dir=job["work"], knobs=rtx_knobs(p["denoiser"]), width=p["width"], height=p["height"], total_spp=p["spp"] or TOTAL_SPP, clipping=CLIPPING, annotators=ANNOTATORS, require_semantic_classes=2, timeout_s=TIMEOUT_S, cache=cache.Cache(WORKSPACE / "cache" / job["point"] / f"repeat_{job['repeat']}", enabled=RESUME), repeat=job["repeat"], resume=RESUME, extra_flags=["--variant-prim", VARIANT_PRIM] if lane.backend == "rtx" else None, samples_per_pixel_per_frame=launch_spp(p), cache_lane=cache_lane)
        return index, cache_lane, cold, result
    finally:
        SLOTS.put(cache_lane)


def rendered_count_differs(point_id: str, result: raster.ProbeResult) -> bool:
    """True when a path-traced launch rendered a sample count other than the one its point declares."""
    if not result.ok or POINT[point_id]["mode"] != str(REFERENCE_LANE.mode):
        return False
    per_iteration = int((result.payload.get("kit") or {}).get("samples_per_iteration") or 0)
    return any(int(c["timing"]["iterations"]) * per_iteration != int(POINT[point_id]["spp"]) for c in result.payload.get("captures", []))


DONE: dict[int, tuple[int, bool, raster.ProbeResult]] = {}
SPP_DIFFERS: list[str] = []
LANE.phase("captures")
stage = report.start("CAPTURES", launches=len(JOBS), views=len(ALL_VIEWS), workers=ACTIVE_WORKERS)
CAPTURE_STARTED = time.perf_counter()
bar = tqdm(total=len(JOBS), desc="launches", unit="launch")
with ThreadPoolExecutor(max_workers=ACTIVE_WORKERS, thread_name_prefix="launch") as pool:
    for future in as_completed([pool.submit(launch, index) for index in range(len(JOBS))]):
        index, cache_lane, cold, result = future.result()
        DONE[index] = (cache_lane, cold, result)
        job = JOBS[index]
        bar.update(1)
        bar.set_postfix_str(f"{job['point']} r{job['repeat']} {result.status} ok={sum(r.ok for _, _, r in DONE.values())}/{len(DONE)}")
        print(f"[CAPTURE done] point={job['point']} repeat={job['repeat']} preset={job['preset']} cache_lane={cache_lane} status={result.status} launch_s={result.elapsed_s:,.1f} cold={cold} elapsed_s={time.perf_counter() - CAPTURE_STARTED:,.1f} reason={result.reason or 'none'}", flush=True)
        SPP_DIFFERS += [job["point"]] if rendered_count_differs(job["point"], result) else []
        NOT_MEASURED = sum(not r.ok for _, _, r in DONE.values())
        LANE.unit(len(DONE), checkpoint=result.report_path if result.ok else None)
        LANE.gate("FC-01", measured=NOT_MEASURED, bar="== 0", passed=NOT_MEASURED == 0, n=len(DONE), detail="launches that ended without a measured capture")
        LANE.gate("FC-SPP", measured=len(SPP_DIFFERS), bar="== 0", passed=not SPP_DIFFERS, n=len(DONE), detail=f"path-traced launches whose rendered sample count differs from the declared one: {sorted(set(SPP_DIFFERS)) or 'none'}")
bar.close()
ECC_MID = devicehealth.ecc_snapshot(DEVICE_UUID)
ECC_MID_CLEAN = devicehealth.clean_between(ECC_START, ECC_MID)
LANE.gate("FC-07", measured=int(not ECC_MID_CLEAN), bar="== 0", passed=ECC_MID_CLEAN, n=len(DONE), detail=f"uncorrected memory errors risen on the granted card since the job started: start={ECC_START['uncorrected_volatile']} now={ECC_MID['uncorrected_volatile']}")
CAPTURE_WALL_S = time.perf_counter() - CAPTURE_STARTED
CAPTURES: dict[tuple[str, int, str], raster.ProbeResult] = {}
LAUNCH_ROWS = []
for index, job in enumerate(JOBS):
    cache_lane, cold, result = DONE[index]
    CAPTURES[(job["point"], job["repeat"], job["preset"])] = result
    LAUNCH_ROWS.append({"point": job["point"], "repeat": job["repeat"], "preset": job["preset"], "lane": job["lane"].id, "status": result.status, "reason": result.reason, "launch_s": round(result.elapsed_s, 2), "cold_kit_cache": cold, "views": len(job["views"]), "workers": ACTIVE_WORKERS, "cache_lane": cache_lane})
LAUNCHES = pd.DataFrame(LAUNCH_ROWS)
LAUNCHES.to_csv(RUN.dir("tables") / "launches.csv", index=False)
stage.done("MEASURED" if LAUNCHES["status"].eq("MEASURED").all() else "FAILED", ok=int(LAUNCHES["status"].eq("MEASURED").sum()), failed=LAUNCHES.loc[~LAUNCHES["status"].eq("MEASURED"), "point"].tolist(), wall_s=round(CAPTURE_WALL_S, 1), summed_launch_s=round(float(LAUNCHES["launch_s"].sum()), 1))
display(LAUNCHES)
# a sample point is what it says only when the launch rendered that many samples: iterations times the count one Kit iteration held
SPP_ROWS = []
for (point_id, repeat, _), result in CAPTURES.items():
    if result.ok and POINT[point_id]["mode"] == str(REFERENCE_LANE.mode):
        per_iteration = int((result.payload.get("kit") or {}).get("samples_per_iteration") or 0)
        SPP_ROWS.append({"point": point_id, "repeat": repeat, "declared_spp": POINT[point_id]["spp"], "per_iteration": per_iteration, "rendered_spp": sorted({int(c["timing"]["iterations"]) * per_iteration for c in result.payload.get("captures", [])})})
RENDERED_SPP = pd.DataFrame(SPP_ROWS)
RENDERED_SPP.to_csv(RUN.dir("tables") / "rendered_samples.csv", index=False)
SPP_WRONG = [row for row in SPP_ROWS if row["rendered_spp"] != [row["declared_spp"]]]
print(f"[SAMPLES] path_traced_launches={len(SPP_ROWS)} rendered_as_declared={len(SPP_ROWS) - len(SPP_WRONG)} wrong={[(r['point'], r['declared_spp'], r['rendered_spp']) for r in SPP_WRONG] or 'none'}")
if SPP_WRONG:
    raise RuntimeError(f"{len(SPP_WRONG)} path-traced launch(es) rendered a sample count other than the point declares: {[(r['point'], r['declared_spp'], r['rendered_spp']) for r in SPP_WRONG]}")

# %% [markdown]
# ### 4.4 Display Gain On The Fixtures
#
# The rasterized lane delivers radiance, displayed under the gain the reference's own frame carries. That gain is measured as in the lane experiment: the reference renders the fixture stage of the certificate at each preset's exposure, and the ratio it shows on Lambert targets of known albedo multiplies each preset's model gain. A run with no rasterized side lane skips this.

# %%
# measure the reference's gain on the fixture targets at each preset's exposure
SAMPLER.set_phase("gain")
LANE.phase("gain")
RADIANCE_LANES = [lane for lane in SIDE_LANES if lane.backend != "rtx"]
GAINS: dict[str, float] = {}
GAIN_TABLE = pd.DataFrame()
if RADIANCE_LANES:
    if not FIXTURE_CERTIFICATE or not Path(FIXTURE_CERTIFICATE).is_file():
        raise FileNotFoundError(f"DT_CURVE_FIXTURE_CERTIFICATE={FIXTURE_CERTIFICATE!r} is not a file; the rasterized lane's display gain is calibrated on a lane_fixtures_v1 fixture stage of the same release")
    CERT_FILE = Path(FIXTURE_CERTIFICATE)
    CERT = json.loads(CERT_FILE.read_text(encoding="utf-8"))
    if CERT["release"]["sha256"] != RELEASE_SHA:
        raise ValueError(f"fixture certificate measured release sha256 {CERT['release']['sha256'][:16]}, this run renders {RELEASE_SHA[:16]}")
    if CERT["encoding"].get(CERT["reference"], {}).get("encoding") != "linear":
        raise ValueError(f"fixture certificate reads its reference {CERT['reference']} as {CERT['encoding'].get(CERT['reference'])}; the display gain assumes a linear frame")
    FIXTURE_STAGE, FIXTURE_PLAN_PATH = FIXTURE_ROOT / "fixtures.usda", FIXTURE_ROOT / "plan.json"
    for path in (CERT_FILE, FIXTURE_STAGE, FIXTURE_PLAN_PATH):
        RUN.register(path, role="input")
    FIXTURE_PLAN = json.loads(FIXTURE_PLAN_PATH.read_text(encoding="utf-8"))
    FIXTURE_SENSOR = lanefixtures.Sensor(**CERT["sensor"])
    GAIN_GROUP = min(FIXTURE_PLAN["groups"], key=lambda g: g["range_m"])
    MODEL_GAINS = {preset: lanefixtures.rtx_exposure_gain(VIEWS_BY_PRESET[preset][0]["exposure_time_s"], EXPOSURE_KNOBS["EXPOSURE_FILM_ISO"], EXPOSURE_KNOBS["EXPOSURE_F_NUMBER"], EXPOSURE_KNOBS["EXPOSURE_RESPONSIVITY"]) for preset in PRESETS}
    GAIN_VIEWS = [{**lanefixtures.views({"groups": [GAIN_GROUP]}, FIXTURE_SENSOR, VIEWS_BY_PRESET[preset][0]["exposure_time_s"])[0], "name": f"gain_{preset}", "settle_frames": 0} for preset in PRESETS]
    stage = report.start("DISPLAY GAIN", presets=len(PRESETS), certificate=CERT_FILE, certificate_sha256=run.sha256_file(CERT_FILE)[:16], fixture_stage=FIXTURE_STAGE, fixture_stage_sha256=run.sha256_file(FIXTURE_STAGE)[:16], certificate_ratio=CERT.get("reference_gain_ratio"))
    GAIN_RESULT = raster.capture_lane(REFERENCE_LANE, release=FIXTURE_STAGE, views=GAIN_VIEWS, out_dir=WORKSPACE / "captures" / "gain" / REFERENCE_ID, work_dir=WORKSPACE / "stages" / "fixture", knobs=rtx_knobs(RELEASED_DENOISER), width=FIXTURE_SENSOR.width, height=FIXTURE_SENSOR.height, total_spp=TOTAL_SPP, clipping=CLIPPING, annotators=ANNOTATORS, require_semantic_classes=2, timeout_s=TIMEOUT_S, cache=cache.Cache(WORKSPACE / "cache" / "gain", enabled=RESUME), repeat=0, resume=RESUME)
    if not GAIN_RESULT.ok:
        raise RuntimeError(f"the fixture gain launch failed: {GAIN_RESULT.status} {GAIN_RESULT.reason}")
    GAIN_ROWS = []
    for preset, view in report.track(stage, list(zip(PRESETS, GAIN_VIEWS, strict=True))):
        frame = raster.load_view(REFERENCE_LANE, GAIN_RESULT, view["name"], gain=MODEL_GAINS[preset])
        luma = np.clip(np.nan_to_num(np.asarray(frame["hdr"][..., :3], dtype=np.float64)), 0, None) @ np.asarray(regression.LUMA_WEIGHTS, dtype=np.float64)
        expected = {k: CERT["albedo"][k] * CERT["sun"]["irradiance_luma"] / math.pi * MODEL_GAINS[preset] for k in ("target", "backdrop")}
        measured = pd.DataFrame(lanefixtures.measure(luma, frame["distance"], GAIN_GROUP, FIXTURE_SENSOR, window_px=GAIN_EDGE_WINDOW_PX, expected_linear=expected))
        GAIN_ROWS.append({"preset": preset, "exposure_time_s": view["exposure_time_s"], "model_gain": MODEL_GAINS[preset], "target_ratio_median": float(measured["target_radiometric_ratio"].median()), "target_ratio_spread": float(measured["target_radiometric_ratio"].max() - measured["target_radiometric_ratio"].min())})
    GAIN_TABLE = pd.DataFrame(GAIN_ROWS)
    GAIN_TABLE["over_certificate_ratio"] = GAIN_TABLE["target_ratio_median"] / float(CERT["reference_gain_ratio"]) if CERT.get("reference_gain_ratio") else float("nan")
    GAINS = {row.preset: row.model_gain * row.target_ratio_median for row in GAIN_TABLE.itertuples()}
    GAIN_TABLE.to_csv(RUN.dir("tables") / "display_gain.csv", index=False)
    stage.done("MEASURED", presets=len(GAIN_ROWS), over_certificate=GAIN_TABLE.set_index("preset")["over_certificate_ratio"].round(5).to_dict())
    display(GAIN_TABLE)
print(f"[GAIN] radiance_lanes={[lane.id for lane in RADIANCE_LANES]} display_gains={ {k: f'{v:.4g}' for k, v in GAINS.items()} }")

# %% [markdown]
# ## 5. Frames
#
# ### 5.1 Load & Resample
#
# Every capture is read as the eight-bit display frame its lane delivers. A frame rendered below the production frame is brought to it on the device with the declared filter before any metric, because the consumer receives the production frame; labels are brought up by nearest neighbour so no class is invented.
#
# The rasterized lane's radiance is written in the encoding the RTX frames carry. Each RTX capture records that encoding as a verdict against its own HdrColor, and the capture program guards the verdict only for the renderer whose rgb and HdrColor are the same frame. The guarded captures decide the encoding; every verdict is kept in `tables/rgb_encoding.csv`, and a capture judged another way is shown below as an observation on its lane.

# %%
# load every point's frames and bring each to the production frame
SAMPLER.set_phase("frames")
LANE.phase("frames")
ENCODING_KEYS = ("encoding", "guarded", "mean_abs_to_srgb_of_hdr", "mean_abs_to_linear_hdr", "lit_pixels", "reason")
print(f"[ENCODING] reading the rgb encoding each RTX capture recorded against its own HdrColor: launches={sum(r.ok and POINT[p]['backend'] == 'rtx' for (p, _, _), r in CAPTURES.items())} keys={ENCODING_KEYS}", flush=True)
ENCODING_TABLE = pd.DataFrame(
    [{"point": point_id, "repeat": repeat, "view": capture["view"], **{key: (capture.get("rgb_encoding") or {}).get(key) for key in ENCODING_KEYS}} for (point_id, repeat, _), result in CAPTURES.items() if result.ok and POINT[point_id]["backend"] == "rtx" for capture in result.payload.get("captures", [])],
    columns=["point", "repeat", "view", *ENCODING_KEYS],
)
ENCODING_TABLE["encoding"] = ENCODING_TABLE["encoding"].fillna("unrecorded")
ENCODING_TABLE.to_csv(RUN.dir("tables") / "rgb_encoding.csv", index=False)
RTX_ENCODINGS = Counter(ENCODING_TABLE["encoding"])
# the capture program stands behind a verdict only where rgb and HdrColor are the same frame, so those captures decide the rasterized frames' encoding
GUARDED_ENCODINGS = Counter(ENCODING_TABLE.loc[ENCODING_TABLE["guarded"].fillna(False).astype(bool), "encoding"])
DETERMINED = sorted(e for e in GUARDED_ENCODINGS if e in lanemetrics.DISPLAY_ENCODINGS)
if RADIANCE_LANES and len(DETERMINED) != 1:
    raise RuntimeError(f"the guarded RTX captures record {dict(GUARDED_ENCODINGS)} (every RTX capture: {dict(RTX_ENCODINGS)}); the rasterized frames follow the one encoding they record")
DISPLAY_ENCODING = DETERMINED[0] if DETERMINED else "linear"
ENCODING_OTHER = ENCODING_TABLE[ENCODING_TABLE["encoding"].isin(lanemetrics.DISPLAY_ENCODINGS) & (ENCODING_TABLE["encoding"] != DISPLAY_ENCODING)]
display(ENCODING_OTHER if len(ENCODING_OTHER) else pd.DataFrame([{"captures_judged_another_encoding": 0, "raster_frames": DISPLAY_ENCODING}]))
print(f"[ENCODING] rtx_recorded={dict(RTX_ENCODINGS)} guarded_recorded={dict(GUARDED_ENCODINGS)} raster_frames={DISPLAY_ENCODING} judged_another_encoding={len(ENCODING_OTHER)} points={sorted(set(ENCODING_OTHER['point']))} table={RUN.dir('tables') / 'rgb_encoding.csv'}")


def to_production(array: np.ndarray | None, *, order: int) -> np.ndarray | None:
    """One buffer at the production frame: unchanged when it already is, otherwise resampled on the device."""
    if array is None or array.shape[:2] == (HEIGHT, WIDTH):
        return array
    factors = (HEIGHT / array.shape[0], WIDTH / array.shape[1], *([1] * (array.ndim - 2)))
    order = order if RESAMPLE == "bilinear" else 0
    device = xp.asarray(array, dtype=xp.float32 if order else array.dtype)
    out = cp_ndimage.zoom(device, factors, order=order, mode="nearest")
    out = out[:HEIGHT, :WIDTH]
    if order and array.dtype == np.uint8:
        out = xp.clip(xp.rint(out), 0, 255).astype(xp.uint8)
    return xp.asnumpy(out)


FRAMES: dict[tuple[str, int, str], dict] = {}
FRAME_DIR = WORKSPACE / "frames"
FRAME_DIR.mkdir(parents=True, exist_ok=True)
stage = report.start("FRAMES", launches=sum(r.ok for r in CAPTURES.values()), encoding=DISPLAY_ENCODING, resample=RESAMPLE)
for (point_id, repeat, preset), result in report.track(stage, [(k, r) for k, r in CAPTURES.items() if r.ok]):
    lane = CATALOGUE[POINT[point_id]["lane"]]
    for view in ALL_VIEWS if preset == "all" else VIEWS_BY_PRESET[preset]:
        view_preset = view["variant"]["selection"]
        frame = raster.load_view(lane, result, view["name"], gain=GAINS.get(view_preset, 1.0), encoding=DISPLAY_ENCODING)
        native = frame["rgba"].shape[:2]
        rgba = to_production(frame["rgba"], order=1)
        rgb_path = FRAME_DIR / f"{point_id}__r{repeat}__{view['name']}__rgb.npy"
        np.save(rgb_path, rgba)
        FRAMES[(point_id, repeat, view["name"])] = {"rgba": rgba, "distance": to_production(frame.get("distance"), order=0), "semantic": to_production(frame.get("semantic"), order=0), "class_names": frame.get("class_names") or {}, "renderer_s": frame.get("renderer_s"), "delivered_s": frame.get("delivered_s"), "settled": bool(frame.get("exposure_settle_steps") or 0), "native": native, "rgb_path": rgb_path, "preset": view_preset}
stage.done("MEASURED", frames=len(FRAMES), points=len({k[0] for k in FRAMES}), dir=FRAME_DIR)

# %% [markdown]
# ## 6. Fidelity
#
# ### 6.1 Reference Repeat Floor
#
# The reference against its own second launch, view by view, is the smallest distance the production sample count can resolve; every point is read beside it.

# %%
# measure the reference's repeat distance on every view
FLOOR_ROWS = []
stage = report.start("FLOOR", views=len(ALL_VIEWS), reference=REFERENCE_ID)
for view in report.track(stage, ALL_VIEWS, every=6):
    first, second = FRAMES.get(("reference", 0, view["name"])), FRAMES.get(("reference", 1, view["name"]))
    if first is None or second is None:
        continue
    metrics = lanemetrics.compare(first["rgba"], second["rgba"], xp=xp, gaussian=GAUSSIAN, tile=TILE_PX, reference_distance=first["distance"], lane_distance=second["distance"], reference_classes=first["semantic"], class_names=first["class_names"])
    FLOOR_ROWS.append({"view": view["name"], "preset": view["variant"]["selection"], "mapd_levels": metrics["mapd_levels"], "ssim": metrics["ssim"], "worst_tile_mad_levels": metrics["worst_tile_mad_levels"]})
FLOOR = pd.DataFrame(FLOOR_ROWS)
FLOOR.to_csv(RUN.dir("tables") / "floor.csv", index=False)
FLOOR_MAX = float(FLOOR["mapd_levels"].max()) if not FLOOR.empty else float("nan")
stage.done("MEASURED", rows=len(FLOOR), mapd_levels_max=FLOOR_MAX)
display(FLOOR[["mapd_levels", "ssim", "worst_tile_mad_levels"]].describe())

# %% [markdown]
# ### 6.2 Every Point Against The Reference
#
# Each point's frame against the reference's first repeat on every view: appearance distance, structural similarity, label agreement and depth difference where the lane writes them, and the timing of the frame.

# %%
# compare every point with the reference on every view
VIEW_ROWS = []
MEASURED_POINTS = [p for p in POINTS if p["point"] != "reference"]
stage = report.start("COMPARE", points=len(MEASURED_POINTS), views=len(ALL_VIEWS))
for p, view in report.track(stage, [(p, view) for p in MEASURED_POINTS for view in ALL_VIEWS], every=24):
    anchor, cand = FRAMES.get(("reference", 0, view["name"])), FRAMES.get((p["point"], 0, view["name"]))
    if anchor is None or cand is None:
        continue
    metrics = lanemetrics.compare(anchor["rgba"], cand["rgba"], xp=xp, gaussian=GAUSSIAN, tile=TILE_PX, reference_distance=anchor["distance"], lane_distance=cand["distance"], reference_classes=anchor["semantic"], class_names=anchor["class_names"], lane_classes=cand.get("semantic"), lane_class_names=cand.get("class_names") or None)
    VIEW_ROWS.append({"point": p["point"], "view": view["name"], "preset": view["variant"]["selection"], "renderer_s": cand["renderer_s"], "delivered_s": cand["delivered_s"], "exposure_settled": cand["settled"], **{k: v for k, v in metrics.items() if not k.startswith(("class_pixels", "class_mad"))}})
for view in ALL_VIEWS:
    frame = FRAMES.get(("reference", 0, view["name"]))
    if frame is not None:
        VIEW_ROWS.append({"point": "reference", "view": view["name"], "preset": view["variant"]["selection"], "renderer_s": frame["renderer_s"], "delivered_s": frame["delivered_s"], "exposure_settled": frame["settled"], "mapd_levels": 0.0, "ssim": 1.0})
CURVE_VIEWS = pd.DataFrame(VIEW_ROWS)
CURVE_VIEWS.to_csv(RUN.dir("tables") / "curve_views.csv", index=False)
stage.done("MEASURED", rows=len(CURVE_VIEWS), points=CURVE_VIEWS["point"].nunique())
display(CURVE_VIEWS.groupby("point")[["mapd_levels", "ssim"]].median().round(4))

# %% [markdown]
# ## 7. Cost & Curve
#
# ### 7.1 One Row Per Point
#
# Each point's distance (median and range over views) beside its delivered seconds per frame, launch seconds and peak process memory from its own capture reports, with card-hours per thousand frames on the cards this job holds and their cloud-equivalent dollars.

# %%
# tabulate fidelity and cost per point
SAMPLER.set_phase("curve")
LANE.phase("curve")
CARDS = GRANTED.shards / costmodel.shard_count()
try:
    PRICES = costmodel.cloud_prices()
except costmodel.CostError as problem:
    PRICES = {}
    print(f"[PRICES absent] {problem}")


def timed_median(rows: pd.DataFrame, column: str) -> float:
    """A timing column's median over the views not preceded by an exposure settle, whose accumulation the render timer misses."""
    values = pd.to_numeric(rows.loc[~rows["exposure_settled"].astype(bool), column], errors="coerce").dropna()
    return float(values.median()) if len(values) else float("nan")


CURVE_ROWS = []
for p in tqdm(POINTS, desc="curve rows", unit="point"):
    rows = CURVE_VIEWS[CURVE_VIEWS["point"] == p["point"]]
    launches = LAUNCHES[(LAUNCHES["point"] == p["point"]) & (LAUNCHES["repeat"] == 0)]
    peak = []
    for (point_id, repeat, _), result in CAPTURES.items():
        if point_id == p["point"] and repeat == 0 and result.ok:
            peak += [float((c.get("device_memory") or {}).get("process_mib") or 0.0) for c in result.payload.get("captures", [])]
            peak.append(float((result.payload.get("timing") or {}).get("peak_allocated_mib") or 0.0))
    delivered = timed_median(rows, "delivered_s") if rows["delivered_s"].notna().any() else timed_median(rows, "renderer_s")
    hours_per_thousand = delivered * 1000.0 / costmodel.SECONDS_PER_HOUR * CARDS if delivered == delivered else float("nan")
    CURVE_ROWS.append({
        **p, "target_scene": RELEASE_STAGE.name, "scene_root": str(RELEASE_STAGE), "views": int(rows["view"].nunique()), "mapd_levels_median": float(rows["mapd_levels"].median()), "mapd_levels_min": float(rows["mapd_levels"].min()), "mapd_levels_max": float(rows["mapd_levels"].max()),
        "ssim_median": float(rows["ssim"].median()), "label_agreement_min": float(rows["label_agreement"].min()) if "label_agreement" in rows and rows["label_agreement"].notna().any() else float("nan"), "within_floor": bool(rows["mapd_levels"].median() <= FLOOR_MAX) if FLOOR_MAX == FLOOR_MAX else False,
        "renderer_s_median": timed_median(rows, "renderer_s"), "delivered_s_median": delivered, "frames_per_second": 1.0 / delivered if delivered and delivered == delivered else float("nan"), "launch_s": float(launches["launch_s"].sum()), "cold_kit_cache": bool(launches["cold_kit_cache"].any()),
        "peak_process_mib": max(peak) if peak else float("nan"), "workers": ACTIVE_WORKERS, "cards": CARDS, "card_hours_per_1000_frames": hours_per_thousand, "cloud_equivalent_usd_per_1000_frames": costmodel.cloud_equivalent_usd(hours_per_thousand, PRICES) if PRICES and hours_per_thousand == hours_per_thousand else float("nan"),
    })
CURVE = pd.DataFrame(CURVE_ROWS)
CURVE.to_csv(RUN.dir("tables") / "curve.csv", index=False)
RUN.register(RUN.dir("tables") / "curve.csv", role="table")
display(CURVE[["point", "sweep", "spp", "scale", "denoiser", "mapd_levels_median", "mapd_levels_max", "ssim_median", "delivered_s_median", "frames_per_second", "peak_process_mib", "card_hours_per_1000_frames"]])
print(f"[CURVE] points={len(CURVE)} floor_mapd_levels_max={FLOOR_MAX:.6g} cards={CARDS:.4f} single_card_rate_usd_h={PRICES.get(costmodel.CLOUD_SINGLE_CARD, 'absent')} table={RUN.dir('tables') / 'curve.csv'}")

# %% [markdown]
# ### 7.2 Held-Out Prediction
#
# Each interior count of the sample sweep is predicted from its two measured neighbours by the cost model's own lookup, which never reaches outside the measured range, and compared with its measurement. The tolerance the application shows a prediction under is registered from this table by amendment.

# %%
# predict each interior sample count from its neighbours
SAMPLE_POINTS = CURVE[CURVE["sweep"].isin(["samples", "reference"])].sort_values("spp")
PREDICTION_ROWS = []
print(f"[PREDICTION] holding out each of {len(SAMPLE_POINTS)} sample counts in turn and reading it off its measured neighbours", flush=True)
for held in tqdm(list(SAMPLE_POINTS.itertuples()), desc="held-out counts", unit="point"):
    others = SAMPLE_POINTS[SAMPLE_POINTS["point"] != held.point][["lane", "spp", "mapd_levels_median", "delivered_s_median"]].to_dict(orient="records")
    try:
        estimate = costmodel.curve_lookup(others, {"lane": held.lane}, "spp", float(held.spp))
    except costmodel.CostError:
        continue
    PREDICTION_ROWS.append({"point": held.point, "spp": held.spp, "between": estimate.get("between"), "mapd_levels_measured": held.mapd_levels_median, "mapd_levels_predicted": estimate["mapd_levels_median"], "mapd_levels_error": estimate["mapd_levels_median"] - held.mapd_levels_median,
                            "delivered_s_measured": held.delivered_s_median, "delivered_s_predicted": estimate["delivered_s_median"], "delivered_s_relative_error": (estimate["delivered_s_median"] - held.delivered_s_median) / held.delivered_s_median if held.delivered_s_median else float("nan")})
PREDICTION = pd.DataFrame(PREDICTION_ROWS, columns=["point", "spp", "between", "mapd_levels_measured", "mapd_levels_predicted", "mapd_levels_error", "delivered_s_measured", "delivered_s_predicted", "delivered_s_relative_error"])
PREDICTION.to_csv(RUN.dir("tables") / "prediction.csv", index=False)
display(PREDICTION)
print(f"[PREDICTION] interior_points={len(PREDICTION)} sample_points={len(SAMPLE_POINTS)}")

# %% [markdown]
# ## 8. Damage Observability
#
# ### 8.1 Site Views
#
# The registered site views of the pinned anomaly scene, selected by rule: the views whose name ends with the configured suffix and whose published mask holds damage pixels, the first by anomaly key. Each is rendered at the mask's own frame with the scene's healthy and damaged roots, under the retained exposure of its lighting preset.

# %%
# select the damage site views and their published masks
SAMPLER.set_phase("damage")
DAMAGE_VIEWS: list[dict] = []
DAMAGE_REASON = ""
if not DAMAGE:
    DAMAGE_REASON = "CURVE_DAMAGE is off"
elif not ANOMALY_RELEASE:
    DAMAGE_REASON = "DT_CURVE_ANOMALY_RELEASE names no pinned anomaly scenes version for this target"
else:
    ANOMALY_ROOT = Path(ANOMALY_RELEASE)
    SCENE_ROOT = next((p for p in ANOMALY_ROOT.glob(f"*/{DAMAGE_SCENE}") if p.is_dir()), None)
    if SCENE_ROOT is None:
        raise FileNotFoundError(f"{ANOMALY_ROOT} holds no scene {DAMAGE_SCENE}")
    HEALTHY_STAGE, DAMAGED_STAGE = SCENE_ROOT / "healthy_scene.usda", SCENE_ROOT / "anomaly_scene.usda"
    SITE_VIEWS = {v["name"]: v for v in json.loads((SCENE_ROOT / "views.json").read_text(encoding="utf-8"))}
    MASK_ROWS = pd.read_csv(ANOMALY_ROOT / "labels" / "masks.csv")
    MASK_ROWS = MASK_ROWS[(MASK_ROWS["scene"] == DAMAGE_SCENE) & MASK_ROWS["view"].str.endswith(DAMAGE_VIEW_SUFFIX) & (MASK_ROWS["damage_pixels"] > 0)]
    # a site view is the view named for its own anomaly, under the lighting preset the scene assigns to that view
    MASK_ROWS = MASK_ROWS[MASK_ROWS.apply(lambda r: r["view"].startswith(str(r["anomaly_key"])) and r["view"] in SITE_VIEWS and SITE_VIEWS[r["view"]]["auxiliary_variants"][0]["selection"] == r["preset"], axis=1)]
    # one mask per site view, the first footprint by name, and the sites taken across damage families before a second site of any family
    FAMILIES = pd.read_csv(ANOMALY_ROOT / "labels" / "damage_labels.csv")
    FAMILIES = FAMILIES[FAMILIES["scene"] == DAMAGE_SCENE].drop_duplicates("anomaly_key").set_index("anomaly_key")["family_class"]
    MASK_ROWS = MASK_ROWS.sort_values(["anomaly_key", "footprint"]).drop_duplicates("view")
    MASK_ROWS = MASK_ROWS.assign(family=MASK_ROWS["anomaly_key"].map(FAMILIES).fillna("unlabelled"))
    MASK_ROWS = MASK_ROWS.assign(family_rank=MASK_ROWS.groupby("family").cumcount()).sort_values(["family_rank", "anomaly_key"]).head(DAMAGE_SITES)
    for row in tqdm(list(MASK_ROWS.itertuples()), desc="damage site views", unit="view"):
        source = SITE_VIEWS[row.view]
        exposure_report = RENDERS_ROOT / row.preset / "capture_report.json"
        if not exposure_report.is_file():
            continue
        exposure = raster.retained_views(exposure_report, count=1)[0]["exposure_time_s"]
        DAMAGE_VIEWS.append({"name": row.view, "position": source["position"], "look_at": source["look_at"], "focal_length_mm": float(source["focal_length_mm"]), "horizontal_aperture_mm": float(source["horizontal_aperture_mm"]), "exposure_time_s": exposure,
                             "variant": {"set": VARIANT_SET, "selection": row.preset}, "anomaly_key": row.anomaly_key, "family": row.family, "footprint": row.footprint, "mask": SCENE_ROOT.parent / row.file, "mask_sha256": row.sha256, "width": int(row.width), "height": int(row.height), "damage_pixels": int(row.damage_pixels)})
    if not DAMAGE_VIEWS:
        DAMAGE_REASON = f"no site view of {DAMAGE_SCENE} ending {DAMAGE_VIEW_SUFFIX} has a mask with damage pixels under a preset the release retains"
# the full pass renders every lane and sample point; the reduced pass keeps one launch pair per code path so it fits a declared test
DAMAGE_POINTS = [p for p in POINTS if p["scale"] == 1.0 and p["sweep"] in DAMAGE_SWEEPS and (p["sweep"] != "lane" or not DAMAGE_LANES or p["lane"] in DAMAGE_LANES)] if DAMAGE_VIEWS else []
display(pd.DataFrame([{k: v for k, v in view.items() if k not in ("position", "look_at", "variant")} for view in DAMAGE_VIEWS]) if DAMAGE_VIEWS else pd.DataFrame([{"damage_sweep": "skipped", "reason": DAMAGE_REASON}]))
print(f"[DAMAGE VIEWS] sites={len(DAMAGE_VIEWS)} points={[p['point'] for p in DAMAGE_POINTS]} reason={DAMAGE_REASON or 'none'}")

# %% [markdown]
# ### 8.2 Healthy & Damaged Captures
#
# Each lane and sample point renders the site views twice, on the healthy root and on the damaged root, at the mask's frame. The pair shares camera, lighting, exposure and settings, so their difference is the damage and the lane's own noise.

# %%
# capture the site views on the healthy and the damaged scene for every damage point
DAMAGE_CAPTURES: dict[tuple[str, str, str], raster.ProbeResult] = {}
if DAMAGE_VIEWS:
    DAMAGE_PRESETS = sorted({v["variant"]["selection"] for v in DAMAGE_VIEWS})
    STATES = {"healthy": HEALTHY_STAGE, "damaged": DAMAGED_STAGE}
    DAMAGE_LIT = {state: lit_wrappers(scene, WORKSPACE / "stages" / f"damage_{state}", DAMAGE_PRESETS) for state, scene in STATES.items()} if RADIANCE_LANES else {}
    DAMAGE_JOBS = []
    for p in DAMAGE_POINTS:
        lane = CATALOGUE[p["lane"]]
        for state, scene in STATES.items():
            if lane.backend == "rtx":
                DAMAGE_JOBS.append({"point": p["point"], "state": state, "preset": "all", "lane": lane, "views": views_for(lane, DAMAGE_VIEWS), "stage": scene, "work": WORKSPACE / "stages" / f"damage_{state}"})
            else:
                DAMAGE_JOBS += [{"point": p["point"], "state": state, "preset": preset, "lane": lane, "views": views_for(lane, [v for v in DAMAGE_VIEWS if v["variant"]["selection"] == preset]), "stage": DAMAGE_LIT[state][preset], "work": WORKSPACE / "stages" / f"damage_{state}" / preset} for preset in DAMAGE_PRESETS]
    SITE_WIDTH, SITE_HEIGHT = DAMAGE_VIEWS[0]["width"], DAMAGE_VIEWS[0]["height"]

    def damage_launch(index: int) -> tuple[int, raster.ProbeResult]:
        """One site-view launch on a free cache lane."""
        job = DAMAGE_JOBS[index]
        p = POINT[job["point"]]
        cache_lane = SLOTS.get()
        try:
            views = [{k: v for k, v in view.items() if k not in ("mask", "mask_sha256", "anomaly_key", "family", "footprint", "width", "height", "damage_pixels")} for view in job["views"]]
            result = raster.capture_lane(job["lane"], release=job["stage"], views=views, out_dir=WORKSPACE / "captures" / "damage" / job["point"] / job["state"] / job["preset"], work_dir=job["work"], knobs=rtx_knobs(p["denoiser"]), width=SITE_WIDTH, height=SITE_HEIGHT, total_spp=p["spp"] or TOTAL_SPP, clipping=CLIPPING, annotators=ANNOTATORS, require_semantic_classes=1, timeout_s=TIMEOUT_S, cache=cache.Cache(WORKSPACE / "cache" / "damage" / job["point"] / job["state"], enabled=RESUME), repeat=0, resume=RESUME, extra_flags=["--variant-prim", VARIANT_PRIM] if job["lane"].backend == "rtx" else None, samples_per_pixel_per_frame=launch_spp(p), cache_lane=cache_lane)
            return index, result
        finally:
            SLOTS.put(cache_lane)

    LANE.extend(len(DAMAGE_JOBS))
    LANE.phase("damage")
    stage = report.start("DAMAGE CAPTURES", launches=len(DAMAGE_JOBS), sites=len(DAMAGE_VIEWS), frame=f"{SITE_WIDTH}x{SITE_HEIGHT}", workers=ACTIVE_WORKERS)
    with ThreadPoolExecutor(max_workers=ACTIVE_WORKERS, thread_name_prefix="damage") as pool:
        for future in as_completed([pool.submit(damage_launch, index) for index in range(len(DAMAGE_JOBS))]):
            index, result = future.result()
            job = DAMAGE_JOBS[index]
            DAMAGE_CAPTURES[(job["point"], job["state"], job["preset"])] = result
            stage.step(point=job["point"], state=job["state"], preset=job["preset"], status=result.status, launch_s=round(result.elapsed_s, 1), done=len(DAMAGE_CAPTURES), of=len(DAMAGE_JOBS))
            SPP_DIFFERS += [f"damage/{job['point']}"] if rendered_count_differs(job["point"], result) else []
            DAMAGE_NOT_MEASURED = NOT_MEASURED + sum(not r.ok for r in DAMAGE_CAPTURES.values())
            LANE.unit(len(JOBS) + len(DAMAGE_CAPTURES), checkpoint=result.report_path if result.ok else None)
            LANE.gate("FC-01", measured=DAMAGE_NOT_MEASURED, bar="== 0", passed=DAMAGE_NOT_MEASURED == 0, n=len(JOBS) + len(DAMAGE_CAPTURES), detail="launches that ended without a measured capture")
            LANE.gate("FC-SPP", measured=len(SPP_DIFFERS), bar="== 0", passed=not SPP_DIFFERS, n=len(JOBS) + len(DAMAGE_CAPTURES), detail=f"path-traced launches whose rendered sample count differs from the declared one: {sorted(set(SPP_DIFFERS)) or 'none'}")
    stage.done("MEASURED" if all(r.ok for r in DAMAGE_CAPTURES.values()) else "FAILED", ok=sum(r.ok for r in DAMAGE_CAPTURES.values()), launches=len(DAMAGE_JOBS))
print(f"[DAMAGE CAPTURES] launches={len(DAMAGE_CAPTURES)} ok={sum(r.ok for r in DAMAGE_CAPTURES.values())}")

# %% [markdown]
# ### 8.3 Signal Against Noise
#
# The signal is the mean absolute difference between the damaged and the healthy frame inside the published damage mask; the noise is the same difference outside it. Damage counts as observable on a lane when the ratio reaches the registered floor.

# %%
# measure the damage signal and the noise per site view and point
DAMAGE_ROWS = []
if DAMAGE_VIEWS:
    stage = report.start("DAMAGE SNR", points=len(DAMAGE_POINTS), sites=len(DAMAGE_VIEWS), snr_min=DAMAGE_SNR_MIN)
    for p, view in report.track(stage, [(p, view) for p in DAMAGE_POINTS for view in DAMAGE_VIEWS], every=6):
        lane = CATALOGUE[p["lane"]]
        preset = view["variant"]["selection"]
        key = "all" if lane.backend == "rtx" else preset
        healthy, damaged = DAMAGE_CAPTURES.get((p["point"], "healthy", key)), DAMAGE_CAPTURES.get((p["point"], "damaged", key))
        if healthy is None or damaged is None or not (healthy.ok and damaged.ok):
            continue
        a = raster.load_view(lane, healthy, view["name"], gain=GAINS.get(preset, 1.0), encoding=DISPLAY_ENCODING)["rgba"]
        b = raster.load_view(lane, damaged, view["name"], gain=GAINS.get(preset, 1.0), encoding=DISPLAY_ENCODING)["rgba"]
        mask = xp.asarray(np.load(view["mask"]).astype(bool))
        if mask.shape != a.shape[:2]:
            raise ValueError(f"mask {view['mask'].name} is {mask.shape}, the site frame is {a.shape[:2]}")
        delta = xp.abs(xp.asarray(a[..., :3], dtype=xp.float32) - xp.asarray(b[..., :3], dtype=xp.float32)).mean(axis=-1)
        signal, noise = float(delta[mask].mean()), float(delta[~mask].mean())
        snr = signal / noise if noise > 0 else float("inf") if signal > 0 else 0.0
        # a frame with no lit pixel at all reads not observable like any other, and is named so it is never read as an intact surface
        healthy_black, damaged_black = (bool(float(xp.asarray(frame[..., :3]).max()) == 0.0) for frame in (a, b))
        DAMAGE_ROWS.append({"point": p["point"], "lane": p["lane"], "spp": p["spp"], "view": view["name"], "anomaly_key": view["anomaly_key"], "family": view["family"], "footprint": view["footprint"], "preset": preset, "damage_pixels": int(mask.sum()), "signal_levels": signal, "noise_levels": noise, "snr": snr, "observable": bool(snr >= DAMAGE_SNR_MIN), "mask_sha256": view["mask_sha256"], "healthy_black": healthy_black, "damaged_black": damaged_black})
    stage.done("MEASURED", rows=len(DAMAGE_ROWS), black_frames=sum(r["healthy_black"] or r["damaged_black"] for r in DAMAGE_ROWS))
DAMAGE_TABLE = pd.DataFrame(DAMAGE_ROWS, columns=["point", "lane", "spp", "view", "anomaly_key", "family", "footprint", "preset", "damage_pixels", "signal_levels", "noise_levels", "snr", "observable", "mask_sha256", "healthy_black", "damaged_black"])
DAMAGE_TABLE.to_csv(RUN.dir("tables") / "damage.csv", index=False)
display(DAMAGE_TABLE.pivot_table(index="view", columns="point", values="snr").round(2) if len(DAMAGE_TABLE) else pd.DataFrame([{"damage_sweep": "skipped", "reason": DAMAGE_REASON}]))
print(f"[DAMAGE] rows={len(DAMAGE_TABLE)} observable={int(DAMAGE_TABLE['observable'].sum()) if len(DAMAGE_TABLE) else 0} snr_min={DAMAGE_SNR_MIN} reason={DAMAGE_REASON or 'none'}")

# %% [markdown]
# ## 9. Figures
#
# ### 9.1 The Curve
#
# Distance from the reference against samples per pixel with the repeat floor, and every point's distance against its delivered seconds per frame: the fidelity a setting buys beside what it costs.

# %%
# draw the sample sweep and the fidelity against cost of every point
SAMPLER.set_phase("figures")
LANE.phase("figures")
figures.use_project_theme()
print(f"[FIGURE] drawing the sample sweep and fidelity against cost from {len(CURVE)} points, floor_mapd_levels_max={FLOOR_MAX:.6g}", flush=True)
fig, axes = plt.subplots(1, 2, figsize=(15, 5.5))
for sweep, label, style in (("samples", f"denoiser {'on' if RELEASED_DENOISER else 'off'} (released)", "o-"), ("denoiser", f"denoiser {'off' if RELEASED_DENOISER else 'on'}", "s--")):
    rows = CURVE[CURVE["sweep"] == sweep].sort_values("spp")
    if len(rows):
        axes[0].errorbar(rows["spp"], rows["mapd_levels_median"], yerr=[rows["mapd_levels_median"] - rows["mapd_levels_min"], rows["mapd_levels_max"] - rows["mapd_levels_median"]], fmt=style, capsize=3, label=label)
if FLOOR_MAX == FLOOR_MAX:
    axes[0].axhline(FLOOR_MAX, color="#9a9a9a", linestyle=":", label="reference repeat floor, worst view")
axes[0].set_xscale("log", base=2)
axes[0].set_xlabel("samples per pixel")
axes[0].set_ylabel("distance from the reference, 8-bit levels (median, range over views)")
axes[0].set_title("path tracer: distance against samples")
axes[0].legend()
for sweep, group in CURVE[CURVE["point"] != "reference"].groupby("sweep"):
    axes[1].scatter(group["delivered_s_median"], group["mapd_levels_median"], label=sweep, s=44)
    for row in group.itertuples():
        axes[1].annotate(row.point, (row.delivered_s_median, row.mapd_levels_median), fontsize=6, xytext=(3, 3), textcoords="offset points")
axes[1].set_xscale("log")
axes[1].set_xlabel("delivered seconds per frame, log scale")
axes[1].set_ylabel("median distance from the reference, 8-bit levels")
axes[1].set_title("every point: fidelity against cost")
axes[1].legend()
fig.tight_layout()
FIGURE_CURVE = figures.publish(fig, RUN.dir("figures") / "fidelity_compute_curve.png", subject="distance from the path-traced reference against samples per pixel with the repeat floor, and distance against delivered seconds per frame for every measured point", sidecar={"curve": CURVE.to_dict(orient="records"), "floor_mapd_levels_max": FLOOR_MAX, "release": {"path": str(RELEASE_STAGE), "sha256": RELEASE_SHA}}, dpi=FIGURE_DPI)
print(f"[FIGURE] curve points={len(CURVE)} path={FIGURE_CURVE}")

# %% [markdown]
# ### 9.2 Resolution & Damage
#
# Distance against frame scale for the path tracer and each side lane, and the damage signal-to-noise of each lane and sample count on the site views.

# %%
# draw the resolution sweep and the damage signal-to-noise
print(f"[FIGURE] drawing distance against frame scale for {1 + len(SIDE_LANES)} lanes and damage signal over noise from {len(DAMAGE_TABLE)} rows", flush=True)
fig, axes = plt.subplots(1, 2, figsize=(15, 5.5))
resolution = pd.concat([CURVE[CURVE["sweep"] == "resolution"], CURVE[CURVE["point"] == "reference"]]).sort_values("scale")
axes[0].plot(resolution["scale"], resolution["mapd_levels_median"], "o-", label=REFERENCE_ID)
for lane in SIDE_LANES:
    rows = CURVE[(CURVE["sweep"] == "lane") & (CURVE["lane"] == lane.id)].sort_values("scale")
    axes[0].plot(rows["scale"], rows["mapd_levels_median"], "s--", label=lane.id)
axes[0].set_xlabel("frame scale of the production frame")
axes[0].set_ylabel("median distance from the reference, 8-bit levels")
axes[0].set_title("distance against frame scale")
axes[0].legend()
if len(DAMAGE_TABLE):
    pivot = DAMAGE_TABLE.pivot_table(index="view", columns="point", values="snr")
    pivot.plot.bar(ax=axes[1], rot=30)
    axes[1].axhline(DAMAGE_SNR_MIN, color="#9a9a9a", linestyle=":")
    axes[1].set_yscale("log")
    axes[1].set_ylabel("damage signal over noise, log scale")
    axes[1].set_title("damage observability by lane and sample count")
else:
    axes[1].text(0.5, 0.5, f"damage sweep skipped: {DAMAGE_REASON}", ha="center", va="center", wrap=True, transform=axes[1].transAxes)
    axes[1].set_axis_off()
fig.tight_layout()
FIGURE_SWEEPS = figures.publish(fig, RUN.dir("figures") / "resolution_and_damage.png", subject="distance from the reference against frame scale for the path tracer and each side lane, and damage signal over noise by lane and sample count on the site views", sidecar={"resolution": resolution.to_dict(orient="records"), "damage": DAMAGE_TABLE.to_dict(orient="records"), "damage_reason": DAMAGE_REASON, "snr_min": DAMAGE_SNR_MIN}, dpi=FIGURE_DPI)
print(f"[FIGURE] resolution rows={len(resolution)} damage_rows={len(DAMAGE_TABLE)} path={FIGURE_SWEEPS}")

# %% [markdown]
# ## 10. Acceptance & Close-Out
#
# ### 10.1 Acceptance
#
# The seven bars of the protocol, each with the table that decides it.

# %%
# record the acceptance criteria
EXPECTED_FRAMES = sum((REFERENCE_REPEATS if p["sweep"] == "reference" else 1) * len(ALL_VIEWS) for p in POINTS)
SAMPLE_ORDER = CURVE[CURVE["sweep"].isin(["samples", "reference"])].sort_values("spp")
RISES = [(a.point, b.point, b.mapd_levels_median - a.mapd_levels_median) for a, b in zip(SAMPLE_ORDER.itertuples(), SAMPLE_ORDER.iloc[1:].itertuples(), strict=False) if b.mapd_levels_median - a.mapd_levels_median > (FLOOR_MAX if FLOOR_MAX == FLOOR_MAX else 0.0)]
COST_COMPLETE = bool(CURVE[["delivered_s_median", "launch_s", "peak_process_mib"]].notna().all().all())
DAMAGE_EXPECTED = len(DAMAGE_POINTS) * len(DAMAGE_VIEWS)
ACCEPT.record("FC-01", "Every declared point renders every view under every preset, both reference repeats are present and every frame is retained", passed=len(FRAMES) == EXPECTED_FRAMES and bool(LAUNCHES["status"].eq("MEASURED").all()) and len(FLOOR) == len(ALL_VIEWS), measured=f"frames={len(FRAMES)} expected={EXPECTED_FRAMES} launches_measured={int(LAUNCHES['status'].eq('MEASURED').sum())}/{len(LAUNCHES)} floor_views={len(FLOOR)}/{len(ALL_VIEWS)}", evidence="tables/launches.csv, outputs/frames")
ACCEPT.record("FC-02", "Every point's distance is reported per view beside the reference repeat floor", passed=CURVE_VIEWS["point"].nunique() == len(POINTS) and not FLOOR.empty, measured=f"points={CURVE_VIEWS['point'].nunique()}/{len(POINTS)} rows={len(CURVE_VIEWS)} floor_mapd_levels_max={FLOOR_MAX:.6g} within_floor={CURVE.loc[CURVE['within_floor'] & (CURVE['point'] != 'reference'), 'point'].tolist() or 'none'}", evidence="tables/curve_views.csv, tables/floor.csv")
ACCEPT.record("FC-03", "Every point carries its delivered seconds per frame, launch seconds and peak process memory, and the run its card-hours", passed=COST_COMPLETE and CARDS > 0, measured=f"cost_columns_complete={COST_COMPLETE} cards={CARDS:.4f} points={len(CURVE)}", evidence="tables/curve.csv")
ACCEPT.record("FC-04", "The sample sweep's median distance does not rise with the sample count by more than the repeat floor", passed=len(SAMPLE_ORDER) >= 3 and not RISES, measured=f"sample_points={len(SAMPLE_ORDER)} rises_beyond_floor={[(a, b, round(d, 4)) for a, b, d in RISES] or 'none'} floor={FLOOR_MAX:.6g}", evidence="tables/curve.csv")
ACCEPT.record("FC-05", "Every interior point's interpolated prediction is reported with its error", passed=len(PREDICTION) == max(len(SAMPLE_ORDER) - 2, 0) and len(PREDICTION) > 0, measured=f"interior_points={len(PREDICTION)} largest_distance_error_levels={float(PREDICTION['mapd_levels_error'].abs().max()) if len(PREDICTION) else 'none'} largest_time_relative_error={float(PREDICTION['delivered_s_relative_error'].abs().max()) if len(PREDICTION) else 'none'}", evidence="tables/prediction.csv")
ACCEPT.record("FC-06", "Every lane and sample point carries a damage signal-to-noise on every registered site view, with the verdict", passed=None if not DAMAGE_VIEWS else len(DAMAGE_TABLE) == DAMAGE_EXPECTED, measured=f"rows={len(DAMAGE_TABLE)} expected={DAMAGE_EXPECTED} observable={int(DAMAGE_TABLE['observable'].sum()) if len(DAMAGE_TABLE) else 0} reason={DAMAGE_REASON or 'none'}", evidence="tables/damage.csv")
ECC_END = devicehealth.ecc_snapshot(DEVICE_UUID)
ECC_CLEAN = devicehealth.clean_between(ECC_START, ECC_END)
LANE.gate("FC-07", measured=int(not ECC_CLEAN), bar="== 0", passed=ECC_CLEAN, n=LANE.done, detail=f"uncorrected memory errors risen on the granted card since the job started: start={ECC_START['uncorrected_volatile']} end={ECC_END['uncorrected_volatile']}")
ACCEPT.record("FC-07", "The card's uncorrected memory error count did not rise during the run", passed=ECC_CLEAN, measured=f"uncorrected_start={ECC_START['uncorrected_volatile']} uncorrected_end={ECC_END['uncorrected_volatile']} corrected_start={ECC_START['corrected_volatile']} corrected_end={ECC_END['corrected_volatile']} uuid={ECC_END['uuid']}", evidence="reports/ecc_start.json, reports/ecc_end.json")
RUN.write_json(RUN.dir("reports") / "ecc_start.json", ECC_START, role="report")
RUN.write_json(RUN.dir("reports") / "ecc_end.json", ECC_END, role="report")
display(ACCEPT.frame())
ACCEPTANCE_PATH = RUN.write_json(RUN.dir("reports") / "acceptance.json", ACCEPT.payload(), role="report")
print(f"[ACCEPTANCE] green={ACCEPT.green} counts={ACCEPT.counts} path={ACCEPTANCE_PATH}")

# %% [markdown]
# ### 10.2 Compute
#
# Processor, device, device memory, host memory, disk and network across the captures and the analysis.

# %%
# stop the sampler and plot compute across the phases
SAMPLES = SAMPLER.stop()
TELEMETRY_PATH = SAMPLER.write(RUN.dir("reports") / "telemetry.csv")
PHASES = perf.phase_table(SAMPLES)
display(PHASES)
FIGURE_COMPUTE = figures.publish(figures.compute_plot(SAMPLES, title=f"Compute across {EXPERIMENT} phases"), RUN.dir("figures") / "compute_usage.png", subject="processor, device, device memory, host memory, disk and network across every phase", sidecar={"phases": PHASES.to_dict(orient="records"), "ecc_start": ECC_START, "ecc_end": ECC_END}, dpi=FIGURE_DPI)
print(f"[TELEMETRY] samples={len(SAMPLES)} phases={len(PHASES)} peak_gpu_mib={SAMPLER.peak_gpu_mib():,.0f} ecc_clean={ECC_CLEAN} figure={FIGURE_COMPUTE}")

# %% [markdown]
# ### 10.3 Close-Out
#
# The points measured against the points declared, the floor, the sizing record and where every table, figure and capture lives.

# %%
# close the run with the headline values and artifact paths
ELAPSED_S = time.perf_counter() - NOTEBOOK_STARTED
SIZING = sorted((WORKSPACE / "reports").glob(f"sizing_{os.environ.get('SLURM_JOB_ID', '')}*.json"))
# the frames each temporal point's captures recorded they drew at a pose before the read, over its appearance and damage launches
SETTLE_RENDERED = {p["point"]: sorted({int((capture.get("timing") or {}).get("settle_frames") or 0) for (point, _, _), result in [*CAPTURES.items(), *DAMAGE_CAPTURES.items()] if point == p["point"] and result.ok for capture in result.payload.get("captures", [])}) for p in POINTS if str(CATALOGUE[p["lane"]].mode) in TEMPORAL_MODES}
SUMMARY = {**RUN.identity(), "settle_frames_asked": SETTLE_FRAMES, "settle_frames_rendered": SETTLE_RENDERED, "attempt": ATTEMPT["attempt_id"], "protocol_sha256": ATTEMPT["protocol_sha256"], "release": {"path": str(RELEASE_STAGE), "sha256": RELEASE_SHA}, "points": len(POINTS), "points_measured": int(CURVE["views"].gt(0).sum()), "views": len(ALL_VIEWS), "launches": len(LAUNCHES),
           "launches_measured": int(LAUNCHES["status"].eq("MEASURED").sum()), "lanes_expected": len(LAUNCHES), "lanes_measured": int(LAUNCHES["status"].eq("MEASURED").sum()), "controls_ok": bool(not FLOOR.empty and len(FLOOR) == len(ALL_VIEWS)), "reference_floor_mapd_levels_max": FLOOR_MAX, "workers": ACTIVE_WORKERS, "cards": CARDS, "capture_wall_s": round(CAPTURE_WALL_S, 1), "damage_rows": len(DAMAGE_TABLE), "damage_reason": DAMAGE_REASON,
           "acceptance_green": ACCEPT.green, "acceptance_counts": ACCEPT.counts, "sizing_record": str(SIZING[-1]) if SIZING else "absent", "device_uuid": DEVICE_UUID, "ecc_clean": ECC_CLEAN, "frames_dir": str(FRAME_DIR), "artifacts": len(RUN.artifacts), "elapsed_s": round(ELAPSED_S, 1)}
SUMMARY_PATH = RUN.write_json(RUN.dir("reports") / "run_summary.json", SUMMARY, role="report")
LANE.close()
display(pd.DataFrame([{k: str(v) for k, v in SUMMARY.items()}]).T.rename(columns={0: "value"}))
print(f"[{EXPERIMENT} done] green={ACCEPT.green} points={SUMMARY['points_measured']}/{SUMMARY['points']} launches={SUMMARY['launches_measured']}/{SUMMARY['launches']} floor={FLOOR_MAX:.6g} elapsed_s={ELAPSED_S:,.1f} curve={RUN.dir('tables') / 'curve.csv'} summary={SUMMARY_PATH}")
