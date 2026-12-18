"""Final-scene gate judgements that read records only: whether a gate run is fresh for its series, which release a pinned deliverable was built on, and whether render evidence was captured under the locked production settings."""

from __future__ import annotations

import csv
import hashlib
import json
import math
import os
import re
import subprocess
from collections import Counter
from pathlib import Path
from typing import Any

import yaml

# a version id, a point release read as itself: v6.1 is v6.1, never v6
VERSION_ID = r"v[0-9][0-9a-z_]*(?:\.[0-9][0-9a-z_]*)*"
# a published version path names its deliverable and version id, as in ${DT_ASSETS}/<deliverable>/versions/<version>/
VERSION_REF = re.compile(rb"/digital_twin/([a-z0-9_]+)/versions/(" + VERSION_ID.encode() + rb")")
# a staged package is named <deliverable>_<version> by the derived-release tool
STAGED_NAME = re.compile(r"^(?P<deliverable>[a-z0-9_]+?)_(?P<version>" + VERSION_ID + r")$")
# the layer files whose composition a package loads
USD_SUFFIXES = (".usda", ".usd", ".usdc")
# the read-back keys a capture report carries for each production setting (kit.settings_readback of capture_report_v2)
TONEMAP_READBACK = {
    "tonemap_op": "/rtx/post/tonemap/op",
    "film_iso": "/rtx/post/tonemap/filmIso",
    "f_number": "/rtx/post/tonemap/fNumber",
    "responsivity": "/rtx/post/tonemap/responsivity",
    "srgb_to_gamma": "/rtx/post/tonemap/enableSrgbToGamma",
    "histogram": "/rtx/post/histogram/enabled",
}
DENOISER_READBACK = "/rtx/pathtracing/optixDenoiser/enabled"
MODE_READBACK = "/rtx/rendermode"
MULTI_GPU_READBACK = "/renderer/multiGpu/enabled"


def sha256_file(path: Path) -> str:
    """Digest of one file, read in blocks."""
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def settings_expectations(manifest: dict[str, Any]) -> dict[str, Any]:
    """The read-back values and capture-report fields a capture must show to have rendered under a production_render_settings_v1 manifest."""
    if manifest.get("schema") != "production_render_settings_v1":
        raise ValueError(f"settings manifest schema {manifest.get('schema')!r} is not production_render_settings_v1")
    r = manifest["renderer"]
    readback: dict[str, Any] = {MODE_READBACK: r["mode"], DENOISER_READBACK: r.get("denoiser") == "optix", MULTI_GPU_READBACK: bool(r.get("multi_gpu", False))}
    filt = r.get("firefly_filter") or {}
    if filt.get("setting"):
        readback[filt["setting"]] = filt["value"]
    for key, setting in TONEMAP_READBACK.items():
        if key in (r.get("tone_mapping") or {}):
            readback[setting] = r["tone_mapping"][key]
    fields = {k: r[k] for k in ("width", "height", "total_spp") if k in r}
    return {"status": manifest.get("status"), "readback": readback, "fields": fields}


def judge_capture_report(report: dict[str, Any], expect: dict[str, Any]) -> list[str]:
    """Every way one launch's renderer settings depart from the manifest; an expected setting the launch did not read back counts, because the renderer then ran at its default."""
    kit = report.get("kit") or {}
    readback = {**(report.get("launch_settings_after_open") or {}), **(kit.get("settings_readback") or {})}
    out = []
    for key, want in expect["readback"].items():
        if key not in readback:
            out.append(f"{key} not read back")
        elif not _same(readback[key], want):
            out.append(f"{key}={readback[key]!r} not {want!r}")
    if kit.get("settings_drift"):
        out.append(f"settings drift {kit['settings_drift']}")
    return out


def field_departures(report: dict[str, Any], expect: dict[str, Any]) -> list[str]:
    """Resolution and samples that differ from the production values; reported beside the settings, because pipeline stages render below production by their own protocols."""
    return [f"{key}={report[key]!r} not {want!r}" for key, want in expect["fields"].items() if key in report and not _same(report[key], want)]


def _same(got: Any, want: Any) -> bool:
    """Equality that reads 1 and 1.0 alike but keeps booleans apart from numbers."""
    if isinstance(got, bool) or isinstance(want, bool):
        return isinstance(got, bool) and isinstance(want, bool) and got == want
    if isinstance(got, int | float) and isinstance(want, int | float):
        return float(got) == float(want)
    return got == want


def judge_capture_tree(root: Path, expect: dict[str, Any]) -> dict[str, Any]:
    """Judge every capture report under one evidence root and tally how each departs from the expected settings."""
    reports = sorted(Path(root).rglob("capture_report.json")) if Path(root).is_dir() else []
    tally: Counter[str] = Counter()
    fields: Counter[str] = Counter()
    failing = []
    for path in reports:
        report = json.loads(path.read_text(encoding="utf-8"))
        deviations = judge_capture_report(report, expect)
        tally.update(deviations)
        fields.update(field_departures(report, expect))
        if deviations:
            failing.append(str(path))
    return {"root": str(root), "reports": len(reports), "conforming": len(reports) - len(failing), "deviations": dict(tally.most_common()), "fields": dict(fields.most_common()), "failing_examples": failing[:3]}


def scan_version_refs(root: Path, suffixes: set[str], max_bytes: int, files_per_ref: int = 3) -> tuple[Counter[tuple[str, str]], int, dict[tuple[str, str], list[str]]]:
    """Count every published version path named inside a package's text and USD files, how many files were read, and the first files naming each."""
    refs: Counter[tuple[str, str]] = Counter()
    where: dict[tuple[str, str], list[str]] = {}
    read = 0
    for path in sorted(Path(root).rglob("*")):
        if not path.is_file() or path.suffix.lower() not in suffixes or path.stat().st_size > max_bytes:
            continue
        read += 1
        for deliverable, version in VERSION_REF.findall(path.read_bytes()):
            key = (deliverable.decode(), version.decode())
            refs[key] += 1
            files = where.setdefault(key, [])
            if len(files) < files_per_ref and str(path.relative_to(root)) not in files:
                files.append(str(path.relative_to(root)))
    return refs, read, where


def composition_refs(root: Path, max_bytes: int, files_per_ref: int = 3) -> tuple[Counter[tuple[str, str]], int, dict[tuple[str, str], list[str]]]:
    """Count every published version a package's USD layers load, how many layers were read, and the first layers loading each, with the arc: the sublayers, references and payloads each layer composes and the asset paths it reads, resolved against the layer; a version that text only names is loaded by nothing and is not counted."""
    from pxr import UsdUtils

    refs: Counter[tuple[str, str]] = Counter()
    where: dict[tuple[str, str], list[str]] = {}
    read = 0
    for path in sorted(Path(root).rglob("*")):
        if not path.is_file() or path.suffix.lower() not in USD_SUFFIXES or path.stat().st_size > max_bytes:
            continue
        read += 1
        sublayers, references, payloads = UsdUtils.ExtractExternalReferences(str(path))
        for arc, assets in (("sublayer", sublayers), ("reference or asset", references), ("payload", payloads)):
            for asset in assets:
                # a relative asset path resolves against its layer, without following links, so a version folder is read as the path names it
                loaded = asset if asset.startswith("/") or "://" in asset else os.path.normpath(os.path.join(path.parent, asset))
                for deliverable, version in VERSION_REF.findall(loaded.encode()):
                    key = (deliverable.decode(), version.decode())
                    refs[key] += 1
                    layers = where.setdefault(key, [])
                    entry = f"{path.relative_to(root)} ({arc})"
                    if len(layers) < files_per_ref and entry not in layers:
                        layers.append(entry)
    return refs, read, where


def absent_tracked(repo_root: Path, commit: str, roots: list[str]) -> list[str]:
    """Files tracked at the commit under the given repository folders that are not on disk, as a sparse checkout leaves them; a run reading one would take its absence for a failure."""
    listed = subprocess.run(["git", "-C", str(repo_root), "ls-tree", "-r", "--full-tree", "--name-only", commit, "--", *roots], capture_output=True, text=True, check=True).stdout.splitlines()
    return [name for name in listed if not os.path.lexists(Path(repo_root) / name)]


def scenario_blocks(lock: dict[str, Any]) -> list[dict[str, Any]]:
    """The lock's scenario entries: one entry naming its release, or one entry per target."""
    block = lock.get("scenarios") or {}
    if not block:
        return []
    return [block] if "release" in block else [entry for entry in block.values() if isinstance(entry, dict) and entry.get("release")]


def lock_pins(lock: dict[str, Any], scene_deliverable: dict[str, str]) -> dict[str, str]:
    """Every pin a version lock sets: the scene it releases, each target and the version each target overlay loads, the inspector, the scenarios, the frames, the golden sets, and the members section naming every other deliverable a release loads on a composition arc; a deliverable pinned at two versions is refused."""
    pins: dict[str, str] = {}

    def pin(deliverable: str, version: str, where: str) -> None:
        if pins.setdefault(deliverable, version) != version:
            raise ValueError(f"the lock pins {deliverable} at {pins[deliverable]} and at {version} ({where})")

    def pin_release(entry: dict[str, Any], where: str) -> None:
        release = Path(entry["release"])
        pin(release.parent.parent.name, release.name, where)

    if lock.get("deliverable") and lock.get("version"):
        pin(Path(lock["deliverable"]).name, lock["version"], "deliverable")
    for target, entry in (lock.get("targets") or {}).items():
        pin(scene_deliverable[target], Path(entry["release"]).name, f"targets.{target}")
        for overlay in entry.get("overlays") or []:
            for deliverable, version in VERSION_REF.findall(str(overlay).encode()):
                pin(deliverable.decode(), version.decode(), f"targets.{target}.overlays")
    for key in ("inspector", "frames"):
        if lock.get(key):
            pin_release(lock[key], key)
    for i, block in enumerate(scenario_blocks(lock)):
        pin_release(block, f"scenarios[{i}]")
    for section in ("regression", "final_regression", "members"):
        for key, entry in (lock.get(section) or {}).items():
            pin_release(entry, f"{section}.{key}")
    return pins


def release_set(run_kind: str, set_spec: str) -> None:
    """Refuse a release run that would read the current-version table instead of the version lock it judges (protocol Rev 4)."""
    if run_kind == "release" and set_spec == "current":
        raise SystemExit("refused: FSG_RUN_KIND=release with FSG_SET=current; a release run reads the version lock (DT_FSG_SET=<lock path>)")


def row_ready(verdict: str, on_pin: bool) -> bool:
    """A matrix row is ready only when it passes on evidence produced on the pin; a row reported not judged still owes its judgement (protocol Rev 4)."""
    return verdict == "PASS" and bool(on_pin)


def orphan_overs(release_root: Path, overlays: list[Path]) -> dict[str, dict[str, Any]]:
    """Each overlay composed onto a release, strongest first as the composing root lists them: its prim specs, its over specs whose path the release alone does not define, and those
    still undefined once the overlays compose over the release, which are the orphans: an over no prim of the release takes, so what it carries (a material, a family) is never applied.
    Counted the way the release's own reading counts them (orphan_overs.py of jwst_measured_optics, d94bf1ec1126e7df)."""
    from pxr import Sdf, Usd

    release = Usd.Stage.Open(str(release_root))
    stack = Sdf.Layer.CreateAnonymous(".usda")
    stack.subLayerPaths = [str(path) for path in overlays] + [str(release_root)]
    composed = Usd.Stage.Open(stack)
    out: dict[str, dict[str, Any]] = {}
    for path in overlays:
        specs, unclaimed = 0, []
        layer = Sdf.Layer.FindOrOpen(str(path))  # held while its prim specs are read
        pending = list(layer.pseudoRoot.nameChildren)
        while pending:
            spec = pending.pop(0)
            specs += 1
            prim = release.GetPrimAtPath(spec.path)
            if spec.specifier == Sdf.SpecifierOver and not (prim and prim.IsDefined()):
                unclaimed.append(str(spec.path))
            pending[:0] = list(spec.nameChildren)
        orphans = [found for found in unclaimed if not composed.GetPrimAtPath(found).IsDefined()]
        out[str(path)] = {"prim_specs": specs, "overs_undefined_on_release": len(unclaimed), "orphans": orphans}
    return out


def off_origin(deliverable: str, refs: Counter[tuple[str, str]], pins: dict[str, str], allowed: dict[str, set[str]]) -> dict[str, dict[str, int]]:
    """The versions of other set deliverables a package names that are neither the set's pin nor a version its rule allows; a package naming its own earlier versions is lineage, not origin."""
    off: dict[str, dict[str, int]] = {}
    for (other, version), count in refs.items():
        if other == deliverable or other not in pins:
            continue
        if version != pins[other] and version not in allowed.get(other, set()):
            off.setdefault(other, {})[version] = count
    return off


def parse_gate_runs(spec: str) -> list[tuple[str | None, Path]]:
    """Release-gate runs named as target=run_dir or bare run_dir, comma separated."""
    out = []
    for item in [s.strip() for s in spec.split(",") if s.strip()]:
        target, sep, path = item.partition("=")
        out.append((target, Path(path)) if sep and "/" not in target else (None, Path(item)))
    return out


def gate_report(run_dir: Path) -> Path | None:
    """The acceptance report of a release-gate run, under reports/ for a re-gate run and interface/ for a target build."""
    for rel in ("reports/acceptance.json", "interface/acceptance.json"):
        if (Path(run_dir) / rel).is_file():
            return Path(run_dir) / rel
    return None


def judged_package(run_dir: Path) -> dict[str, Any]:
    """The target and package a release-gate run judged, from its run summary and resolved configuration."""
    run_dir = Path(run_dir)
    summary_path = run_dir / "reports" / "run_summary.json"
    summary = json.loads(summary_path.read_text(encoding="utf-8")) if summary_path.is_file() else {}
    config_path = run_dir / "reports" / "resolved_config.yaml"
    knobs = (yaml.safe_load(config_path.read_text(encoding="utf-8")) or {}) if config_path.is_file() else {}
    knobs = knobs.get("knobs", knobs) if isinstance(knobs, dict) else {}
    entry = knobs.get("REGATE_PACKAGE") or {}
    package = entry.get("value") if isinstance(entry, dict) else entry
    out: dict[str, Any] = {"target": summary.get("target"), "package": package, "deliverable": None, "version": None}
    if package:
        p = Path(package)
        if "versions" in p.parts:
            i = p.parts.index("versions")
            out.update(deliverable=p.parts[i - 1], version=p.parts[i + 1])
        elif (m := STAGED_NAME.match(p.name)):
            out.update(deliverable=m["deliverable"], version=m["version"])
    return out


def package_identity(judged: Path, pinned: Path) -> dict[str, Any]:
    """Whether a judged package is the pinned release: the same path, or a staged package whose asset manifest, which digests every file, is byte-identical to the published one."""
    judged, pinned = Path(judged), Path(pinned)
    if judged.resolve() == pinned.resolve():
        return {"same": True, "basis": "pinned path"}
    a, b = judged / "asset_manifest.csv", pinned / "asset_manifest.csv"
    if not b.is_file():
        return {"same": False, "basis": f"pinned release {pinned} has no asset_manifest.csv (not published)"}
    if not a.is_file():
        return {"same": False, "basis": f"judged package {judged} has no asset_manifest.csv"}
    da, db = sha256_file(a), sha256_file(b)
    return {"same": da == db, "basis": f"asset_manifest.csv {da[:12]} judged against {db[:12]} published"}


def composed_digests(release: Path, roles: set[str], records: set[str]) -> dict[str, str] | None:
    """A scene release's content by digest from its asset manifest: every file of the given roles, the stage keyed by its suffix because its name carries the version, the release's own records left out."""
    manifest = Path(release) / "asset_manifest.csv"
    if not manifest.is_file():
        return None
    stage = f"{Path(release).parent.parent.name}_{Path(release).name}"
    with manifest.open(encoding="utf-8", newline="") as handle:
        rows = [r for r in csv.DictReader(handle) if r["role"] in roles and Path(r["path"]).name not in records]
    return {(f"<stage>{Path(r['path']).suffix}" if Path(r["path"]).stem == stage else r["path"]): r["sha256"] for r in rows}


def byte_identical_ancestors(deliverable: str, chain: list[dict[str, Any]], assets: Path, roles: set[str], records: set[str]) -> dict[str, dict[str, Any]]:
    """Each earlier version in a pin's derivation chain, and whether its content digests equal the pin's, so a package built on it composes the pin's bytes."""
    if not chain:
        return {}
    versions = Path(assets) / deliverable / "versions"
    pinned = composed_digests(versions / chain[0]["version"], roles, records)
    out = {}
    for link in chain[1:]:
        other = composed_digests(versions / link["version"], roles, records)
        keys = set(pinned or {}) | set(other or {})
        differing = sorted(k for k in keys if (pinned or {}).get(k) != (other or {}).get(k))
        out[link["version"]] = {"same": pinned is not None and other is not None and not differing, "files": len(other or {}), "differing": differing}
    return out


def _all_true(value: Any) -> bool:
    return value is True or (isinstance(value, dict) and bool(value) and all(v is True for v in value.values()))


def equivalence_allowed(entry: dict[str, Any]) -> dict[str, Any]:
    """Whether a lock's recorded equivalence lets a pinned package name another version: every flag it requires reads true in the measured record it names, or, for evidence text with no record, the decision that accepts it."""
    required = list(entry.get("require") or [])
    if entry.get("record"):
        path = Path(entry["record"]) / str(entry.get("table") or "")
        if not required:
            return {"allowed": False, "basis": f"{path} is named with no flag to require"}
        if not path.is_file():
            return {"allowed": False, "basis": f"{path} is not readable"}
        data = json.loads(path.read_text(encoding="utf-8"))
        failing = [flag for flag in required if not _all_true(data.get(flag))]
        return {"allowed": not failing, "basis": f"{path}: " + (f"{', '.join(required)} true" if not failing else f"{', '.join(failing)} not true")}
    if entry.get("decision"):
        return {"allowed": True, "basis": f"{entry['decision']}: {entry.get('basis', '')}".strip()}
    return {"allowed": False, "basis": "names neither a measured record nor a decision"}


def graph_calibration(frame_graph: Path, target: str, root: Path, *, absent: str = "raise") -> Path | None:
    """The calibration the frame graph places the target's asset frame from, resolved under the package root; raises when the cited file is absent, and when the graph carries no frame for the target unless `absent` is "none", which returns None so the mission-frames check records the missing frame in its own rows (failing for a mission target, reported for one outside the mission)."""
    frames = {f["name"]: f for f in json.loads(Path(frame_graph).read_text(encoding="utf-8")).get("frames", [])}
    name = f"{target.upper()}_ASSET"
    if name not in frames:
        if absent == "none":
            return None
        raise KeyError(f"{frame_graph} has no {name} frame")
    cited = (str(frames[name].get("source") or "").split() or [""])[0]
    path = Path(cited) if Path(cited).is_absolute() else Path(root) / cited
    if not cited or not path.is_file():
        raise FileNotFoundError(f"{name} in {frame_graph} cites {cited!r}, which is not a file under {root}")
    return path


def declared_shift(run_root: Path) -> dict[str, Any]:
    """GATE-06's glare shift as one release-gate run measured it: the paired log2 shift, its basis and tolerance, the baseline's in-job repeat, and every paired render's candidate and baseline ratio."""
    path = Path(run_root) / "interface" / "glare_review_record.json"
    if not path.is_file():
        return {"record": str(path), "measured": False}
    ratio = json.loads(path.read_text(encoding="utf-8"))["ratio"]
    pairs = [p for p in ratio.get("pairs") or [] if p.get("paired")]
    return {"record": str(path), "measured": ratio.get("log2_error") is not None, "log2_shift": ratio.get("log2_error"), "verdict_basis": ratio.get("verdict_basis"),
            "tolerance_stops": ratio.get("tolerance_stops"), "repeat_log2": (ratio.get("repeat_noise") or {}).get("log2_error"), "worst_stratum": ratio.get("worst_stratum"),
            "renders": {p["render"]: {"candidate_ratio": p["candidate_ratio"], "baseline_ratio": p["baseline_ratio"], "log2_diff": p["log2_diff"]} for p in pairs}}


def shift_spread(shifts: list[dict[str, Any]]) -> dict[str, Any]:
    """How far independent runs of one target's release gate agree on GATE-06's shift, and how much of each paired render's spread is the candidate's and how much the baseline's, in stops."""
    measured = [s for s in shifts if s.get("measured")]
    values = [s["log2_shift"] for s in measured]
    renders = {}
    for name in sorted(set().union(*[s["renders"] for s in measured])) if measured else []:
        rows = [s["renders"][name] for s in measured if name in s["renders"]]
        span = lambda key: math.log2(max(r[key] for r in rows) / min(r[key] for r in rows)) if len(rows) > 1 and min(r[key] for r in rows) > 0 else 0.0
        renders[name] = {"runs": len(rows), "candidate_spread_stops": span("candidate_ratio"), "baseline_spread_stops": span("baseline_ratio")}
    tolerances = [s["tolerance_stops"] for s in measured if s.get("tolerance_stops") is not None]
    largest_repeat = max((abs(s["repeat_log2"]) for s in measured if s.get("repeat_log2") is not None), default=None)
    spread = max(values) - min(values) if len(values) > 1 else 0.0
    return {"runs": len(measured), "shifts": values, "spread_stops": spread, "tolerance_stops": min(tolerances) if tolerances else None, "largest_repeat_stops": largest_repeat,
            "within_tolerance": spread <= min(tolerances) if tolerances and len(values) > 1 else None, "renders": renders}


def series_repeats(evidence: list[dict[str, str]], summaries: list[dict[str, Any]]) -> list[dict[str, str]]:
    """Every evidence item of this run whose digest or run root an earlier run of the series already read."""
    seen = {}
    for s in summaries:
        for item in s.get("evidence", []):
            seen[item["sha256"]] = s.get("run_id", "?")
            seen[item["run_root"]] = s.get("run_id", "?")
    return [{**item, "earlier_run": seen.get(item["sha256"]) or seen.get(item["run_root"])} for item in evidence if item["sha256"] in seen or item["run_root"] in seen]


# a registered criterion's decision file, as dtlib.decision_stats.write_decision lands it: <attempt>/outputs/decisions/<criterion>/look_<n>.json (a recorded decision, plan section 5)
DECISION_SCHEMA = "dt-decision-record-v1"
# the decision record schemas the reader accepts: v1 and v2, which adds a family member's rank and an unmeasurable reason to every v1 field
DECISION_SCHEMAS = (DECISION_SCHEMA, "dt-decision-record-v2")
DECISION_LOOK = re.compile(r"^look_([1-9][0-9]*)\.json$")
# a reading of the decision standard as a matrix verdict: supported passes, contradicted fails, and not resolved blocks the part without failing it
DECISION_VERDICTS = {"supported": "PASS", "contradicted": "FAIL", "not_resolved": "BLOCKED"}


def decision_folders(report: Path) -> list[Path]:
    """The decisions folders a release-gate report's run can hold: its attempt's outputs/decisions, and the run folder's own, nearest first."""
    report = Path(report)
    run_dir = report.parent.parent
    folders = [run_dir / "decisions"]
    # a re-gate report sits at <attempt>/outputs/runs/<run>/reports/acceptance.json, so its attempt's outputs folder is two above the run
    if run_dir.parent.name == "runs":
        folders.append(run_dir.parent.parent / "decisions")
    return folders


def gate_decision(report: Path, criterion: str) -> dict[str, Any] | None:
    """The latest look of one criterion's decision file beside a release-gate report, read as a matrix verdict with its interval and margin; None where the run wrote no decision for it."""
    for folder in decision_folders(report):
        looks = sorted((int(m.group(1)), p) for p in (folder / criterion).glob("look_*.json") if (m := DECISION_LOOK.match(p.name)))
        if not looks:
            continue
        look, path = looks[-1]
        record = json.loads(path.read_text(encoding="utf-8"))
        if record.get("schema") not in DECISION_SCHEMAS or record.get("criterion") != criterion:
            raise ValueError(f"{path} is not a decision record of {criterion}: schema {record.get('schema')!r}, criterion {record.get('criterion')!r}")
        reading = record.get("reading")
        if reading not in DECISION_VERDICTS:
            raise ValueError(f"{path} reads {reading!r}, not one of {sorted(DECISION_VERDICTS)}")
        return {"criterion": criterion, "look": look, "reading": reading, "verdict": DECISION_VERDICTS[reading], "path": str(path), "sha256": sha256_file(path),
                "p": record.get("p"), "lower": record.get("lower"), "upper": record.get("upper"), "margin": record.get("margin"), "test": record.get("test"), "n": record.get("n"),
                "schema": record["schema"], "family": record.get("family"), "unmeasurable": record.get("unmeasurable")}
    return None


def part_verdict(verdicts: list[str], on_pin: list[bool]) -> bool | None:
    """A part's acceptance from its rows: True when every row passes on the pin, None when the rows that do not are only blocked by a not-resolved decision, False otherwise."""
    held = [v for v, pinned in zip(verdicts, on_pin) if not row_ready(v, pinned)]
    if not held:
        return True
    return None if all(v == "BLOCKED" for v in held) and all(on_pin) else False


def golden_launch_verdict(summary: dict[str, Any], target: str, report: Path) -> tuple[str, str] | None:
    """GATE-10 of one target from a golden-gate run's launch-level test: FAIL when a candidate preset reads contradicted or the canary reads supported, BLOCKED when any criterion is unread or not resolved, else PASS; None where the run carries no launch test."""
    launch = summary.get("launch_test") or {}
    rows = {criterion: row for criterion, row in (launch.get("verdicts") or {}).items() if row.get("target") == target}
    if not rows:
        return None
    held: list[str] = []
    failed = False
    for criterion, row in sorted(rows.items()):
        decision = gate_decision(report, criterion)
        reading = decision["reading"] if decision else row.get("reading")
        canary = criterion.endswith(".canary") or row.get("arm") == "canary"
        if reading not in DECISION_VERDICTS:
            held.append(f"{criterion} unread ({row.get('blocked') or 'no reading'})")
            continue
        verdict = DECISION_VERDICTS[reading]
        if canary:
            verdict = {"FAIL": "PASS", "PASS": "FAIL"}.get(verdict, verdict)
        failed |= verdict == "FAIL"
        note = f" ({row['blocked']})" if row.get("blocked") and not decision else ""
        held.append(f"{criterion} {reading}{' (canary)' if canary else ''}{' from its decision file' if decision else ''}{note}")
    blocked = any("unread" in text or "not_resolved" in text for text in held)
    return ("FAIL" if failed else "BLOCKED" if blocked else "PASS"), "; ".join(held)
