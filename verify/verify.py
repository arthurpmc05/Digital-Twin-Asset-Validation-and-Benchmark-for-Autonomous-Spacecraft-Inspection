"""Recompute every statistic the README cites from the tables in evidence/ and fail on any mismatch.

Run from the repository root: python verify/verify.py
Three checks: (1) every table matches the size and SHA-256 its manifest row records; (2) every value in
evidence/claims.csv is recomputed here from the tables and must equal the claimed text exactly; (3) every
quotation in evidence/claims.csv must appear verbatim in README.md, so the front page cannot drift from the tables.
The values under registration.q1 are parameters of a registered test, not results: its frame, seeded order, count
rules and level are recomputed from the release's scene table and compared with the files in evidence/registrations/.
"""
from __future__ import annotations

import csv
import hashlib
import math
import re
import sys
from fractions import Fraction
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
TABLES = ROOT / "evidence" / "tables"
REGISTRATIONS = ROOT / "evidence" / "registrations"
Z95 = 1.959963984540054  # two-sided 95 percent normal quantile used by the Wilson interval


def table(name: str) -> pd.DataFrame:
    return pd.read_csv(TABLES / name)


def wilson(successes: int, n: int) -> tuple[float, float]:
    """Wilson score interval at 95 percent."""
    if n == 0:
        return (0.0, 1.0)
    p = successes / n
    centre = (p + Z95**2 / (2 * n)) / (1 + Z95**2 / n)
    half = Z95 * math.sqrt(p * (1 - p) / n + Z95**2 / (4 * n * n)) / (1 + Z95**2 / n)
    return (max(0.0, centre - half), min(1.0, centre + half))


def mcnemar_exact(only_a: int, only_b: int) -> float:
    """Exact two-sided McNemar p-value: a binomial test of the discordant pairs at one half."""
    n = only_a + only_b
    if n == 0:
        return 1.0
    tail = sum(math.comb(n, k) for k in range(0, min(only_a, only_b) + 1)) / 2**n
    return min(1.0, 2 * tail)


def holm(ps: list[float]) -> list[float]:
    """Holm step-down adjusted p-values, in the order given."""
    order = sorted(range(len(ps)), key=lambda i: ps[i])
    adjusted, running = [0.0] * len(ps), 0.0
    for rank, index in enumerate(order):
        running = max(running, min(1.0, (len(ps) - rank) * ps[index]))
        adjusted[index] = running
    return adjusted


def seconds(rows: pd.DataFrame) -> tuple[float, int]:
    """Median seconds per delivered frame over the views whose exposure had not settled; the rasterizer has no delivery step, so its render time is used."""
    timed = rows[~rows.exposure_settled]
    column = timed.delivered_s if timed.delivered_s.notna().any() else timed.renderer_s
    return float(column.median()), len(timed)


def interval(successes: int, n: int) -> str:
    low, high = wilson(successes, n)
    return f"{successes} of {n} [{low:.2f}, {high:.2f}]"


# Parameters the first question's registration states, with the section of evidence/registrations/Q1_REGISTRATION.md that states each.
Q1_SEED = 50  # section 3: the project seed, first in the hashed text of the order
Q1_CONTROL = "crater_micro_seg03"  # section 3: the sealed control, outside the frame
Q1_UNREADABLE_FAMILY = "blanket_loss"  # section 3: the six scenes the registered instrument cannot read are every blanket loss scene among the single scenes
Q1_DESIGN_CLAIM = (48, 53)  # section 1: the design's claim, sound scenes of its frame
Q1_UNSOUND_SUPPORTED = Fraction(5, 100)  # section 2: largest chance that an unsound scene reads supported over its two looks
Q1_FIRST_STEP = Fraction(5, 100) / 4  # section 7: Holm's first step for four questions at 0.05
Q1_ALLOWANCES = (0, 1, 2)  # section 5: not resolved scenes each rule allows, in the order the counts are fixed
Q1_PILOT_AFTER = 43  # section 3: place of the 54-scene order after which a family's first scene is its pilot scene
Q1_PILOT_FAMILIES = ("film_perforation", "membrane_or_panel_tear")  # section 3: the families of the two pilot scenes it names
Q1_TOKENS = ("${DT_WORK}", "job-number", "a recorded decision", "[Left out of this edition:")  # the neutral words and the marks of cut passages that stand in the published text
FIRST_ADDENDUM = "Q1_REGISTRATION_ADDENDUM_20261217.md"  # the first addendum written on the day of the registration, published as an edition
SECOND_ADDENDUM_SUMMARY = "Q1_ADDENDUM_2_SUMMARY.md"  # our summary of the second addendum, whose text is not published
ADDENDUM_TOKENS = ("${DT_RECORDS}", "job-number", "a recorded decision")  # the neutral words in the first addendum's published text
ADDENDA_STATEMENT = "The frozen text is not edited and no parameter of Q1 changes."  # what each addendum states of the registration
Q1_FAMILY_WORDS = {"film_perforation": "film perforation", "micrometeoroid_crater": "micrometeoroid crater", "membrane_or_panel_tear": "membrane or panel tear", "segment_figure": "segment figure"}


def hypergeometric(k: int, population: int, marked: int, draws: int) -> Fraction:
    """Chance of k marked items among draws taken without replacement from a population holding that many marked."""
    if k < 0 or k > marked or draws - k < 0 or draws - k > population - marked:
        return Fraction(0)
    return Fraction(math.comb(marked, k) * math.comb(population - marked, draws - k), math.comb(population, draws))


def binomial_at_most(limit: int, n: int, p: Fraction) -> Fraction:
    """Chance of at most limit successes in n independent trials of chance p."""
    return sum((math.comb(n, j) * p**j * (1 - p) ** (n - j) for j in range(0, min(limit, n) + 1)), Fraction(0))


def rule_met_at_most(rest: int, unsound: int, sample: int, allowed: int) -> Fraction:
    """Largest chance that a count rule is met when the scenes it samples from hold that many unsound: every unsound scene sampled but the allowed number must read supported."""
    return sum((hypergeometric(k, rest, unsound, sample) * binomial_at_most(allowed, k, 1 - Q1_UNSOUND_SUPPORTED) for k in range(0, min(unsound, sample) + 1)), Fraction(0))


def choice_level(frame: int, pilot: int, rules: list[tuple[int, int]], unsound: int) -> Fraction:
    """Level of a choice among count rules made by pilot scenes inside the frame, taken least favourably: at each number of unsound pilot scenes the rule most likely to be met is the one counted."""
    return sum((hypergeometric(u, frame, unsound, pilot) * max(rule_met_at_most(frame - pilot, unsound - u, n, c) for n, c in rules) for u in range(0, min(pilot, unsound) + 1)), Fraction(0))


def ids_digest(names) -> str:
    """SHA-256 of the sorted names, one a line, as the registration defines an ids digest."""
    return hashlib.sha256("".join(f"{name}\n" for name in sorted(names)).encode("utf-8")).hexdigest()


def registration_addenda() -> dict[str, str]:
    """The digest of the first addendum's published text and of the second addendum's summary page, the neutral words in the first, and what each says of the registration."""
    out: dict[str, str] = {}
    script = hashlib.sha256((REGISTRATIONS / "q1_registration.py").read_bytes()).hexdigest()
    data = (REGISTRATIONS / FIRST_ADDENDUM).read_bytes()
    text = data.decode("utf-8")
    records = len(re.findall(r"__\d{8}T\d{6}Z-[0-9a-f]{6}", text))
    out["registration_addenda.first.edition_sha256"] = hashlib.sha256(data).hexdigest()
    out["registration_addenda.first.tokens_in_edition"] = ", ".join(f"{text.count(token)} {token}" for token in ADDENDUM_TOKENS) + f", {records} record name without its account"
    out["registration_addenda.first.states_no_parameter_changes"] = str(ADDENDA_STATEMENT in text)
    out["registration_addenda.first.script_digest_printed_is_the_script_here"] = str(script in text)
    out["registration_addenda.first.working_paths_left"] = str(len(re.findall(r"streams/|closeout_\d{8}", text)))
    summary_bytes = (REGISTRATIONS / SECOND_ADDENDUM_SUMMARY).read_bytes()
    summary = summary_bytes.decode("utf-8")
    out["registration_addenda.second_summary.sha256"] = hashlib.sha256(summary_bytes).hexdigest()
    out["registration_addenda.second_summary.quotes_no_parameter_changes"] = str(ADDENDA_STATEMENT in summary)
    named = set(re.findall(r"Q1_REGISTRATION\.md` \(sha256 ([0-9a-f]{64})", text)) | {digest for digest in re.findall(r"\b[0-9a-f]{64}\b", summary) if digest in text}
    out["registration_addenda.registration_digest_named"] = "; ".join(sorted(named))
    return out


def first_question_registration() -> dict[str, str]:
    """The registered frame, order, count rules and level of the first question, recomputed from the release's scene table and the parameters its text states."""
    out: dict[str, str] = {}
    edition = (REGISTRATIONS / "Q1_REGISTRATION.md").read_bytes()
    text = edition.decode("utf-8")
    order_bytes = (REGISTRATIONS / "Q1_ORDER.csv").read_bytes()
    order = pd.read_csv(REGISTRATIONS / "Q1_ORDER.csv")
    with (ROOT / "evidence" / "MANIFEST.csv").open(newline="", encoding="utf-8") as handle:
        release_manifest = next(row["source_manifest_sha256"] for row in csv.DictReader(handle) if row["table"] == "tables/damage/webb_damage_scenes.csv")
    scenes = table("damage/webb_damage_scenes.csv")
    single = scenes[scenes.kind == "single"]
    family = dict(zip(single.scene, single.families))

    # frame and order: every single-damage scene by the hash of seed, release manifest and name; the control and the unreadable scenes leave the frame and the rest keep their order
    order_54 = sorted(single.scene, key=lambda name: hashlib.sha256(f"{Q1_SEED}|{release_manifest}|{name}".encode("utf-8")).hexdigest())
    removed = [name for name in order_54 if family[name] == Q1_UNREADABLE_FAMILY]
    frame = [name for name in order_54 if name != Q1_CONTROL and name not in removed]
    order_digest = hashlib.sha256("".join(f"{place}\t{name}\n" for place, name in enumerate(frame, 1)).encode("utf-8")).hexdigest()
    by_family = pd.Series([family[name] for name in frame]).value_counts()
    out["registration.q1.single_scenes"] = f"{len(single)}"
    out["registration.q1.removed_scenes"] = f"{len(removed)}"
    out["registration.q1.removed_places_of_54"] = ", ".join(str(order_54.index(name) + 1) for name in removed)
    out["registration.q1.frame_scenes"] = f"{len(frame)}"
    out["registration.q1.frame_families"] = f"{by_family.size}"
    out["registration.q1.frame_by_family"] = ", ".join(f"{count} {Q1_FAMILY_WORDS[name]}" for name, count in by_family.items())
    out["registration.q1.order_follows_seed_rule"] = str(list(order.scene) == frame and list(order.place) == list(range(1, len(frame) + 1)) and list(order.family) == [family[name] for name in frame])

    # pilot scenes by the rule, and each rule's sample as the first scenes of the order with the pilot scenes passed over
    pilot = []
    for name in Q1_PILOT_FAMILIES:
        members = [scene for scene in frame if family[scene] == name]
        after = [scene for scene in members if order_54.index(scene) + 1 > Q1_PILOT_AFTER]
        pilot.append(after[0] if after else members[-1])
    out["registration.q1.pilot_scenes"] = f"{len(pilot)}"
    out["registration.q1.pilot_places"] = ", ".join(str(frame.index(scene) + 1) for scene in pilot)
    pool = [scene for scene in frame if scene not in pilot]

    # the null's count: the largest whose exclusion claims no smaller a share of the frame than the design's claim, in whole numbers
    sound, of = Q1_DESIGN_CLAIM
    unsound = max(u for u in range(1, len(frame) + 1) if (len(frame) - u + 1) * of >= sound * len(frame))
    out["registration.q1.null_unsound"] = f"{unsound}"
    out["registration.q1.claim"] = f"{len(frame) - unsound + 1} of {len(frame)}"

    # the count rules: in the order of the allowances, the smallest sample that keeps the least favourable level of the rules so far at or under the first step
    rules: list[tuple[int, int]] = []
    without: dict[int, Fraction] = {}
    for allowed in Q1_ALLOWANCES:
        candidates = range(max(allowed + 1, rules[-1][0] + 1 if rules else 1), len(pool) + 1)
        fits = [n for n in candidates if choice_level(len(frame), len(pilot), [*rules, (n, allowed)], unsound) <= Q1_FIRST_STEP]
        if fits:
            rules.append((fits[0], allowed))
        else:
            without[allowed] = min(choice_level(len(frame), len(pilot), [*rules, (n, allowed)], unsound) for n in range(allowed + 1, len(pool) + 1))
    level = choice_level(len(frame), len(pilot), rules, unsound)
    for label, (n, allowed) in zip(("first", "second"), rules):
        out[f"registration.q1.rule_{label}"] = f"{n} scenes, {allowed} not resolved allowed"
        out[f"registration.q1.level_{label}_alone"] = f"{float(choice_level(len(frame), len(pilot), [(n, allowed)], unsound)):.6f}"
        low = sum((hypergeometric(k, len(frame), unsound, n) for k in range(0, allowed + 1)), Fraction(0))
        out[f"registration.q1.level_{label}_if_unsound_scenes_read_together"] = f"{float(low + Q1_UNSOUND_SUPPORTED * (1 - low)):.4f}"
    out["registration.q1.rules"] = f"{len(rules)}"
    out["registration.q1.samples_follow_order"] = str(all(list(order.scene[order[f"in_rule_{n}"] == 1]) == pool[:n] for n, _ in rules) and list(order.scene[order.pilot_scene == 1]) == pilot)
    out["registration.q1.level"] = f"{float(level):.6f}"
    out["registration.q1.level_largest_over_unsound_counts"] = f"{float(max(choice_level(len(frame), len(pilot), rules, u) for u in range(unsound, len(frame) + 1))):.6f}"
    out["registration.q1.level_one_scene_fewer"] = " and ".join(f"{float(choice_level(len(frame), len(pilot), [*rules[:i], (rules[i][0] - 1, rules[i][1])], unsound)):.6f}" for i in range(len(rules)))
    out["registration.q1.level_third_rule_smallest"] = "; ".join(f"{allowed} allowed: {float(value):.6f}" for allowed, value in without.items())
    out["registration.q1.first_step"] = f"{float(Q1_FIRST_STEP):.4f}"

    # the digests the text prints are the digests of what is recomputed here and of the two files staged beside it
    printed = [ids_digest(single.scene), ids_digest(frame), order_digest, hashlib.sha256(order_bytes).hexdigest(), hashlib.sha256((REGISTRATIONS / "q1_registration.py").read_bytes()).hexdigest(), release_manifest]
    out["registration.q1.digests_printed_in_text"] = f"{sum(digest in text for digest in printed)} of {len(printed)}"
    out["registration.q1.edition_sha256"] = hashlib.sha256(edition).hexdigest()
    out["registration.q1.tokens_in_edition"] = ", ".join(f"{text.count(token)} {token}" for token in Q1_TOKENS)
    return out


def day_of(stamp: str) -> str:
    """The calendar day of a UTC stamp written as 20261215T093858Z."""
    return f"{stamp[:4]}-{stamp[4:6]}-{stamp[6:8]}"


def gate_spans(gates: list[str]) -> str:
    """Gate names with runs of consecutive numbers written as one span."""
    numbers = sorted(int(name.split("-")[1]) for name in gates)
    runs: list[list[int]] = []
    for number in numbers:
        if runs and number == runs[-1][-1] + 1:
            runs[-1].append(number)
        else:
            runs.append([number])
    parts = [f"GATE-{run[0]:02d}" if len(run) == 1 else f"GATE-{run[0]:02d} to GATE-{run[-1]:02d}" for run in runs]
    return parts[0] if len(parts) == 1 else ", ".join(parts[:-1]) + " and " + parts[-1] if parts else "none"


def current_roman_release() -> dict[str, str]:
    """What each sealed evaluation of the current Roman release reads, gate by gate, with its named checks and two recorded settings."""
    out: dict[str, str] = {}
    key = "gates.roman_inspect_scene_v9"
    gates = table("geometry/release_gates.csv")
    gates = gates[gates.release == "roman_inspect_scene v9"]
    runs = table("geometry/roman_release_9_evaluations.csv").sort_values("evaluation_utc").reset_index(drop=True)
    checks = table("geometry/roman_release_9_named_checks.csv")
    every = []
    for name, run in zip(("first", "second"), runs.itertuples()):
        mine = gates[gates.evaluation == run.evaluation].sort_values("gate")
        every.append(bool((mine.verdict == "PASS").all()))
        out[f"{key}.{name}.date"] = day_of(run.evaluation_utc)
        out[f"{key}.{name}.pass"] = gate_spans(list(mine[mine.verdict == "PASS"].gate))
        out[f"{key}.{name}.not_pass"] = ", ".join(f"{r.gate} {r.verdict}" for r in mine[mine.verdict != "PASS"].itertuples()) or "none"
        out[f"{key}.{name}.unmeasured"] = gate_spans(list(mine[mine.measured == "no"].gate))
        out[f"{key}.{name}.package"] = run.package_evaluated
        out[f"{key}.{name}.rendering_phase"] = "run" if run.rendering_phase_run == "yes" else "not run"
        own = checks[checks.evaluation == run.evaluation]
        failed = ", ".join(f"{r.check} {r.status}" for r in own[own.status != "PASS"].itertuples())
        out[f"{key}.{name}.named_checks"] = f"{int((own.status == 'PASS').sum())} of {len(own)}" + (f" ({failed})" if failed else "")
        out[f"{key}.{name}.named_checks_follow_count_columns"] = str((int(run.named_checks), int(run.named_checks_passing)) == (len(own), int((own.status == "PASS").sum())))
    out[f"{key}.evaluations_with_every_gate_at_pass"] = f"{sum(every)} of {len(every)}"
    out[f"{key}.scene_roots_evaluated"] = f"{runs.scene_root_sha256.nunique()}"
    floors = runs.gate_08_read_sample_floor.unique()
    out[f"{key}.gate_08_read_sample_floor"] = ", ".join(f"{int(value):,} {runs.gate_08_read_sample_floor_units.iloc[0]}" for value in floors)
    cache = table("geometry/roman_release_9_gate_10_cache_setting.csv")
    for frames, word in (("stored reference set", "reference"), ("release frames", "release")):
        rows = cache[cache.frames == frames]
        on = rows.path_tracing_cache_read_back.astype(str).str.lower() == "true"
        out[f"{key}.gate_10_cache.{word}"] = f"on in {int(on.sum())} of {len(rows)} views" if on.sum() * 2 >= len(rows) else f"off in {int((~on).sum())} of {len(rows)} views"
    out[f"{key}.gate_10_cache.evaluation"] = ", ".join(day_of(stamp) for stamp in sorted(cache.evaluation_utc.unique()))
    out[f"{key}.gate_10_cache.read_back_follows_accumulation"] = str(bool((cache.path_tracing_cache_read_back.astype(str).str.lower() == cache.accumulation_cache.astype(str).str.lower()).all()))
    out[f"{key}.gate_10_cache.samples_per_pixel"] = ", ".join(str(int(value)) for value in sorted(cache.samples_per_pixel.unique()))
    # the second reading of GATE-10 that the first evaluation's record holds, beside what its acceptance table reads
    reread = table("geometry/roman_release_9_gate_10_reread.csv").iloc[0]
    presets = table("geometry/roman_release_9_gate_10_reread_presets.csv")
    classes = [name.strip() for name in str(reread.accepted_label_classes).split(";")]
    out[f"{key}.gate_10_reread.evaluation"] = day_of(reread.evaluation_utc)
    out[f"{key}.gate_10_reread.reading"] = "gate passed" if str(reread.gate_passed).lower() == "true" else "gate not passed"
    out[f"{key}.gate_10_reread.accepted_label_classes"] = f"{len(classes)} ({', '.join(classes)})"
    out[f"{key}.gate_10_reread.scope"] = f"{'holds' if str(reread.scope_holds).lower() == 'true' else 'does not hold'}; {int(reread.scope_views) - int(reread.scope_views_with_change_outside_the_accepted_classes)} of {int(reread.scope_views)} views change in the accepted classes only"
    out[f"{key}.gate_10_reread.control"] = f"{reread.control_label_class}: {reread.control_verdict}, {'failed' if str(reread.control_failed).lower() == 'true' else 'not failed'}, {int(reread.control_other_views_failed)} other views failed"
    out[f"{key}.gate_10_reread.presets"] = "; ".join(f"{r.preset} {r.outcome}" for r in presets.itertuples())
    first_gate_10 = gates[(gates.release == "roman_inspect_scene v9") & (gates.evaluation == reread.evaluation) & (gates.gate == "GATE-10")]
    out[f"{key}.gate_10_reread.acceptance_table_reads"] = ", ".join(first_gate_10.verdict)
    states = table("geometry/roman_release_9_gate_10_launch_states.csv")
    order = ["grazing_relief", "mirror_specular", "sunshield_backlit"]
    for launch, word in (("first", "release_first_launch"), ("confirm_candidate", "release_rendered_again"), ("confirm_golden", "superseded_release_rendered_anew")):
        rows = states[states.launch == launch].set_index("preset").loc[order]
        out[f"{key}.gate_10_launches.{word}.over_reference_limits"] = ", ".join(str(int(value)) for value in rows.breached_views) + f" of {int(rows.views.iloc[0])} views; identical views " + ", ".join(str(int(value)) for value in rows.identical_views)
    out[f"{key}.gate_10_launches.limits"] = ", ".join(sorted(states.limits.unique()))
    regression = table("geometry/release_gate_10_regression.csv")
    nine = regression[(regression.release == "roman_inspect_scene v9")].set_index("preset").loc[order]
    out[f"{key}.gate_10_regression.first_and_confirmation"] = "first " + ", ".join(str(int(value)) for value in nine.first_comparison_failed_views) + "; confirmation " + ", ".join(str(int(value)) for value in nine.confirmation_failed_views) + f" of {int(nine.views.iloc[0])} views"
    return out


def reference_layer(telescope: str) -> dict[str, str]:
    """The text of each reference's block in a telescope's reference dimension layer under pipeline/adapter/."""
    text = (ROOT / "pipeline" / "adapter" / f"target_{telescope}" / "reference_dimensions.yaml").read_text(encoding="utf-8")
    body = text.split("\nreferences:\n", 1)[1]
    blocks: dict[str, str] = {}
    name = ""
    for line in body.splitlines():
        if line.startswith("  ") and not line.startswith("   ") and line.rstrip().endswith(":"):
            name = line.strip()[:-1]
            blocks[name] = ""
        elif name:
            blocks[name] += line + "\n"
    return blocks


def dimension_standing() -> dict[str, str]:
    """Which reference dimension rows were free to fail, which were set by the build, which belong to a fitted scale and which are scored against the model's own measurement."""
    out: dict[str, str] = {}
    short = lambda ratio: f"{100 * abs(ratio - 1):.2f} percent {'short' if ratio < 1 else 'over'}"
    fitted_scale = table("geometry/roman_reference_model_scale.csv")
    in_fit = set(fitted_scale[fitted_scale.fit].reference)
    for name in ("webb", "roman"):
        dims = table(f"geometry/reference_dimensions_{name}.csv")
        layer = reference_layer(name)
        if set(dims.reference) != set(layer):
            raise SystemExit(f"{name}: the reference layer and the scale table name different references")
        standing = {}
        for row in dims.itertuples():
            block = layer[row.reference]
            if row.measure == "bracket":
                standing[row.reference] = "bracket"
            elif row.deviation_explained:
                if "model_deviation:" not in block:
                    raise SystemExit(f"{row.reference}: marked explained with no deviation block in the reference layer")
                standing[row.reference] = "scored against the model's own measurement"
            elif "note_flight:" in block and "stretch" in block.split("note_flight:", 1)[1].splitlines()[0]:
                standing[row.reference] = "set by the build"
            elif name == "roman" and row.reference in in_fit:
                standing[row.reference] = "in the scale fit"
            else:
                standing[row.reference] = "free to fail"
        dims = dims.assign(standing=dims.reference.map(standing))
        for label in ("free to fail", "set by the build", "in the scale fit", "bracket", "scored against the model's own measurement"):
            rows = dims[dims.standing == label]
            key = label.replace(" ", "_").replace("'", "")
            out[f"geometry.{name}.standing.{key}"] = f"{len(rows)} of {len(dims)}" + (f" ({', '.join(rows.reference)})" if len(rows) else "")
        for row in dims[dims.standing.isin(["free to fail", "set by the build", "in the scale fit"])].itertuples():
            out[f"geometry.{name}.row.{row.reference}"] = f"{row.measured_m:.4f} m against {row.published_m:g} m published, {short(row.ratio_published)}; {row.standing}"
        for row in dims[dims.standing == "scored against the model's own measurement"].itertuples():
            out[f"geometry.{name}.row.{row.reference}"] = f"{row.measured_m:.4f} m against {row.published_m:g} m published, {short(row.ratio_published)}; scored against {row.expected_m:g} m, the model's own measurement"
        for row in dims[dims.standing == "bracket"].itertuples():
            out[f"geometry.{name}.row.{row.reference}"] = f"{row.published_m:g} m published lies between {row.measured_low_m:.4f} m and {row.measured_high_m:.4f} m; bracket {row.measured_high_m - row.measured_low_m:.2f} m wide"
    stage_text = (ROOT / "pipeline" / "stages" / "release_regate_v1.py").read_text(encoding="utf-8")
    tolerance = float(stage_text.split('K("SCALE_TOLERANCE_FRACTION", ', 1)[1].split(",", 1)[0])
    out["geometry.tolerance_percent"] = f"{100 * tolerance:g}"
    scored = pd.concat([table(f"geometry/reference_dimensions_{name}.csv") for name in ("webb", "roman")])
    scored = scored[scored.measure != "bracket"]
    out["geometry.within_tolerance_follows_from_the_expected_value"] = str(bool(((abs(scored.ratio_expected - 1) <= tolerance) == scored.within_tolerance).all()))
    adopted = fitted_scale.model_m / fitted_scale.measured_units
    anchor = fitted_scale[fitted_scale.residual_frac == 0]
    out["geometry.roman.scale.one_scale_on_every_row"] = f"{int((abs(adopted - adopted.iloc[0]) < 1e-9).sum())} of {len(fitted_scale)}"
    out["geometry.roman.scale.figures_in_the_fit"] = f"{int(fitted_scale.fit.sum())} of {len(fitted_scale)}"
    out["geometry.roman.scale.is_the_median_of_the_fitted_figures"] = str(bool(abs(fitted_scale[fitted_scale.fit].implied_m_per_unit.median() - adopted.iloc[0]) < 1e-9))
    in_the_fit = fitted_scale[fitted_scale.fit]
    out["geometry.roman.scale.largest_residual_in_the_fit"] = f"{in_the_fit.loc[in_the_fit.residual_frac.abs().idxmax(), 'reference']}, {100 * in_the_fit.residual_frac.abs().max():.2f} percent"
    out["geometry.roman.scale.row_with_no_residual"] = "; ".join(anchor.reference) + f" ({len(anchor)} of {len(fitted_scale)})"
    webb_layer = reference_layer("webb")["sunshield_length_m"]
    out["geometry.webb.stretch_stated_in_the_reference_layer"] = str("19.997 m by 14.316 m" in webb_layer and "stretches the five membranes" in webb_layer)
    return out


def release_gate_bases() -> dict[str, str]:
    """On what basis each release gate reads PASS: the glare readings of GATE-06 and the first comparisons of GATE-10."""
    out: dict[str, str] = {}
    gates = table("geometry/release_gates.csv")
    glare = table("geometry/release_gate_06_glare.csv")
    regression = table("geometry/release_gate_10_regression.csv")
    for release, group in gates.groupby("release"):
        key = release.replace(" ", "_")
        per_evaluation = []
        for stamp in sorted(group.evaluation_utc.unique()):
            rows = group[(group.evaluation_utc == stamp) & (group.verdict == "PASS")]
            per_evaluation.append("; ".join(f"{count} {basis}" for basis, count in rows.basis.value_counts().sort_index().items()))
        out[f"gates.{key}.pass_bases"] = " | ".join(per_evaluation)
        shifts = glare[glare.release == release]
        if len(shifts):
            out[f"gates.{key}.gate_06"] = f"shift {abs(shifts.glare_shift_stops).min():.4f} to {abs(shifts.glare_shift_stops).max():.4f} stops against a tolerance of {shifts.tolerance_stops.max():.4f} stops in {len(shifts)} evaluations; basis {', '.join(sorted(shifts.verdict_basis.unique()))}; verdict {', '.join(sorted(shifts.verdict.unique()))}"
        reviews = table("geometry/release_gate_08_review.csv")
        reviewed = reviews[reviews.release == release]
        if len(reviewed):
            out[f"gates.{key}.gate_08"] = f"{int(reviewed.reviewed_layers_identical_to_the_release.min())} of {int(reviewed.reviewed_layers.max())} reviewed layers identical to the release's in {len(reviewed)} evaluations; review green: {', '.join(sorted(reviewed.review_green.astype(str).unique()))}"
        if len(shifts):
            out[f"gates.{key}.gate_06.factor_in_the_ratio"] = f"{2 ** abs(shifts.glare_shift_stops).min():.2f} to {2 ** abs(shifts.glare_shift_stops).max():.2f}"
            out[f"gates.{key}.gate_06.shift_over_tolerance"] = f"{shifts.shift_over_tolerance.min():.1f} to {shifts.shift_over_tolerance.max():.1f}"
        first = regression[regression.release == release]
        for stamp in sorted(first.evaluation_utc.unique()):
            rows = first[first.evaluation_utc == stamp]
            out[f"gates.{key}.gate_10.{day_of(stamp)}.{rows.evaluation.iloc[0]}"] = (f"first comparison failed in {int(rows.first_comparison_failed_views.sum())} of {int(rows.views_judged.sum())} judged views ({', '.join(str(int(n)) for n in rows.first_comparison_failed_views)}); "
                                                                                   f"confirmation failed in {int(rows.confirmation_failed_views.sum())} of {int(rows.confirmation_views_judged.sum())}; gate passed: {bool(rows.gate_passed.iloc[0])}")
    return out


def photograph_comparison() -> dict[str, str]:
    """The silhouette overlap of each twin with photographs of the hardware, and the registered held-out view."""
    out: dict[str, str] = {}
    matrix = table("geometry/photograph_comparison.csv")
    twin = matrix[(matrix.id == "PV-02")].assign(detected=lambda f: f.detected.astype(float), configured=lambda f: f.configured.astype(float))
    passed = twin[twin.detected >= twin.configured]
    failed = twin[twin.detected < twin.configured]
    out["photographs.views"] = f"{len(twin)}"
    out["photographs.bar"] = ", ".join(f"{value:g}" for value in sorted(twin.configured.unique()))
    out["photographs.at_or_above_the_bar"] = f"{len(passed)} of {len(twin)} ({passed.detected.min():.4f} to {passed.detected.max():.4f})"
    out["photographs.below_the_bar"] = f"{len(failed)} of {len(twin)} (" + ", ".join(f"{r.view} {r.detected:.4f}" for r in failed.sort_values("detected").itertuples()) + ")"
    out["photographs.acceptance_rows_passing"] = f"{int(matrix.passed.astype(str).str.lower().eq('true').sum())} of {len(matrix)}"
    out["photographs.table_agrees_with_its_own_verdicts"] = str(bool(((twin.detected >= twin.configured) == twin.passed.astype(str).str.lower().eq("true")).all()))
    by_view = table("geometry/photograph_overlap_by_view.csv")
    twins = by_view[by_view.model == "twin"].set_index("view")
    source = by_view[by_view.model != "twin"].set_index("view")
    out["photographs.overlap_table_equals_the_acceptance_table"] = str(bool(all(abs(twins.loc[r.view, "silhouette_overlap"] - r.detected) < 5e-5 for r in twin.itertuples())))
    for telescope in ("webb", "roman"):
        rows = twins[twins.telescope == telescope]
        out[f"photographs.{telescope}"] = f"{len(rows)} photographs, read on {', '.join(sorted(rows.scene_release.unique()))}"
    for view in failed.sort_values("detected")["view"]:
        row = twins.loc[view]
        out[f"photographs.{view}.interval"] = f"{row.silhouette_overlap:.4f}, interval {row.interval_low:.4f} to {row.interval_high:.4f}"
    same = [view for view in failed["view"] if abs(source.loc[view, "silhouette_overlap"] - twins.loc[view, "silhouette_overlap"]) < 5e-7]
    out["photographs.source_model_reads_the_same_on_the_views_below_the_bar"] = f"{len(same)} of {len(failed)}"
    out["photographs.source_model.roman"] = ", ".join(f"{view} {source.loc[view, 'silhouette_overlap']:.4f} against the twin's {twins.loc[view, 'silhouette_overlap']:.4f}" for view in twins[twins.telescope == "roman"].index)
    out["photographs.same_value_under_every_lighting_regime"] = f"{int((by_view.lighting_regimes_with_this_value == '6 of 6').sum())} of {len(by_view)}"
    out["photographs.with_a_public_source"] = f"{int(twins.photograph_public_source.str.startswith('https://').sum())} of {len(twins)}"
    with (ROOT / "evidence" / "MANIFEST.csv").open(newline="", encoding="utf-8") as handle:
        note = next(row["transform"] for row in csv.DictReader(handle) if row["table"] == "tables/geometry/photograph_overlap_by_view.csv")
    results = (ROOT / "docs" / "results.md").read_text(encoding="utf-8")
    listed = results.split("**Photographs compared:**", 1)[1].split("\n- **", 1)[0] if "**Photographs compared:**" in results else ""
    public = twins[twins.photograph_public_source.str.startswith("https://")]
    out["photographs.each_public_address_credited_in_the_table_note_and_the_list"] = str(bool(len(public)) and all(f"{view}: " in note and address in note and f"**{view}:**" in listed and address in listed for view, address in public.photograph_public_source.items()))
    held = table("geometry/photograph_comparison_held_out_view.csv")
    row = held[held.id == "PV-02"].iloc[0]
    out["photographs.held_out"] = f"view {row['view']}: {float(row.detected):.3f} against {float(row.configured):.2f}, passed {str(row.passed).lower()}"
    out["photographs.held_out.registered"] = str("registered held-out measure" in row.criterion)
    return out


def rendering_populations() -> dict[str, str]:
    """What the 36 views are, label agreement per camera pose, and the damage signals against the reference's."""
    out: dict[str, str] = {}
    views = table("rendering/webb_views_by_configuration.csv")
    views = views.assign(pose=views["view"].str.split("__").str[1])
    out["render.webb.views_are"] = f"{views['view'].nunique()} views: {views.pose.nunique()} camera poses under {views.preset.nunique()} Sun presets"
    out["render.webb.target_share_of_frame"] = f"{views.target_fraction.min():.2f} to {views.target_fraction.max():.2f}"
    for key, point in (("raster", "nvdiffrast_preview_normals_scale_100"), ("realtime", "rt2_scale_100")):
        per_pose = views[views.point == point].groupby("pose").label_agreement
        out[f"render.webb.{key}.label_agreement_one_value_per_pose"] = f"{int((per_pose.nunique() == 1).sum())} of {per_pose.ngroups}"
    roman = table("rendering/roman_views_by_path.csv")
    roman = roman.assign(pose=roman["view"].str.split("__").str[1])
    out["render.roman.views_are"] = f"{roman['view'].nunique()} views: {roman.pose.nunique()} camera poses under {roman.preset.nunique()} Sun presets"
    for key, lane in (("realtime", "rt2"), ("raster", "nvdiffrast_preview_normals"), ("raster_normal_inputs_dropped", "nvdiffrast_preview")):
        per_pose = roman[roman.lane == lane].groupby("pose").label_agreement__ref.min()
        out[f"render.roman.{key}.label_agreement_by_pose"] = f"lowest {per_pose.min():.4f} ({per_pose.idxmin()}); below 0.99 in {int((per_pose < 0.99).sum())} of {len(per_pose)} poses"
    damage = table("rendering/webb_damage_views_by_configuration.csv")
    out["render.webb.damage.threshold_is_snr_3"] = str(bool((damage.observable == (damage.snr >= 3)).all()))
    out["render.webb.damage.sites"] = f"{damage['view'].nunique()} ({'; '.join(f'{count} {family}' for family, count in damage[damage.point == 'reference'].family.value_counts().sort_index().items())})"
    reference = damage[damage.point == "reference"].set_index("view").signal_levels
    for key, point in (("pt4", "spp_0004"), ("pt16", "spp_0016"), ("pt64", "spp_0064"), ("realtime", "rt2_scale_100"), ("raster", "nvdiffrast_preview_normals_scale_100")):
        rows = damage[(damage.point == point) & ~(damage.healthy_black & damage.damaged_black)].set_index("view")
        ratio = rows.signal_levels / reference.loc[rows.index]
        out[f"render.webb.{key}.damage_signal_over_reference"] = f"{ratio.min():.2f} to {ratio.max():.2f} in {len(rows)} views that are not black"
    return out


def fixture_readings() -> dict[str, str]:
    """The largest edge-position error of each rendering lane over the fixture's targets, at the first frame and after settling, with the lane's own floor."""
    out: dict[str, str] = {}
    reading = lambda r: f"{r.lane} {r.worst_edge_error_px:.3f} px (floor {r.edge_floor_px:.3f}) {r.verdict}"
    for key, name in (("webb.run_1.first_frame", "fixture_certificate_webb"), ("webb.run_1.settled", "fixture_certificate_webb_settled"), ("webb.run_2.first_frame", "fixture_certificate_webb_run_2"), ("webb.run_2.settled", "fixture_certificate_webb_run_2_settled"),
                      ("roman.first_frame", "fixture_certificate_roman"), ("roman.settled", "fixture_certificate_roman_settled")):
        certificate = table(f"rendering/{name}.csv")
        out[f"fixtures.{key}"] = "; ".join(reading(r) for r in certificate.itertuples())
        out[f"fixtures.{key}.targets"] = ", ".join(str(int(n)) for n in sorted(certificate.targets.unique()))
        out[f"fixtures.{key}.edge_statistic"] = ", ".join(sorted(certificate.edge_statistic.unique()))
        if "settle_frames_rendered" in certificate:
            out[f"fixtures.{key}.settle_frames"] = ", ".join(sorted(str(value).strip("[]") for value in certificate.settle_frames_rendered.unique()))
    stage_text = (ROOT / "pipeline" / "stages" / "lane_fixtures_v1.py").read_text(encoding="utf-8")
    bar = float(stage_text.split('K("FIXTURE_PROJECTION_TOL_PX", ', 1)[1].split(",", 1)[0])
    out["fixtures.bar_px"] = f"{bar:g}"
    out["fixtures.launches_per_lane"] = stage_text.split('K("FIXTURE_REPEATS", ', 1)[1].split(",", 1)[0]
    every = pd.concat([table(f"rendering/{name}.csv") for name in ("fixture_certificate_webb", "fixture_certificate_webb_settled", "fixture_certificate_webb_run_2", "fixture_certificate_webb_run_2_settled", "fixture_certificate_roman", "fixture_certificate_roman_settled")])
    passing, failing = every[every.verdict == "PASS"], every[every.verdict == "FAIL"]
    out["fixtures.verdicts_follow_from_the_bar"] = str(bool((passing.worst_edge_error_px <= bar).all() and (failing.worst_edge_error_px > bar).all() and (every[every.verdict == "UNMEASURABLE"].edge_floor_px >= bar).all()))
    settled = table("rendering/fixture_certificate_webb_settled.csv").set_index("lane")
    row = settled.loc["legacy_unlimited_rr_off_aa0"]
    out["fixtures.webb.run_1.settled.anti_aliasing_off_by_statistic"] = f"{row.worst_edge_error_px:.3f} px by the median, {row.worst_edge_error_px_mean:.3f} px by the mean"
    return out


def cost_populations() -> dict[str, str]:
    """Each cost figure with the jobs and card-hours it covers."""
    out: dict[str, str] = {}
    scope = table("compute/card_hours_by_scope.csv")
    research = scope[scope.scope == "Research, every job"].set_index("pool")
    out["compute.research.card_hours"] = f"{research.card_hours.sum():.2f} in {int(research.jobs.sum()):,} jobs"
    out["compute.research.workstation"] = f"{research.loc['local', 'card_hours']:.2f} card-hours in {int(research.loc['local', 'jobs']):,} jobs, cloud-equivalent US$ {research.loc['local', 'usd_cloud_equivalent']:,.2f}"
    out["compute.research.cloud"] = f"{research.loc['aws', 'card_hours']:.2f} card-hours in {int(research.loc['aws', 'jobs']):,} jobs, cloud-equivalent US$ {research.loc['aws', 'usd_cloud_equivalent']:,.2f}"
    out["compute.research.cloud_equivalent_usd_exact"] = f"{research.usd_cloud_equivalent.sum():,.2f}"
    out["compute.rate_usd_per_card_hour"] = f"{(research.usd_cloud_equivalent / research.card_hours).median():.5f}"
    in_force = scope[scope.scope == "Reproduction, results in force"]
    out["compute.in_force.card_hours_exact"] = f"{in_force.card_hours.sum():.2f} in {int(in_force.jobs.sum())} jobs"
    totals = table("compute/cloud_cost_record_totals.csv").set_index("key_count")
    nine = totals.loc[9]
    out["compute.cost_record.nine_keys"] = f"US$ {nine.cost_usd:,.2f} for {nine.instance_hours_in_cost_record:.2f} instance-hours in {int(nine.jobs_in_cost_record)} jobs"
    out["compute.cost_record.nine_keys.counted"] = f"{nine.card_hours_counted:.2f} card-hours in {int(nine.jobs_counted)} jobs, cloud-equivalent US$ {nine.usd_cloud_equivalent_counted:,.2f}"
    out["compute.cost_record.counted_equals_the_cloud_scope"] = str(bool(abs(nine.card_hours_counted - research.loc["aws", "card_hours"]) < 1e-6 and int(nine.jobs_counted) == int(research.loc["aws", "jobs"])))
    read = pd.Timestamp(nine.job_accounting_read_utc).tz_convert("America/Los_Angeles")
    out["compute.sealed_count.read"] = f"{read:%H:%M} Pacific time on {read:%Y-%m-%d}"
    eight = table("compute/cloud_cost_record_by_request.csv")
    fewer = eight[eight.instance_hours_in_cost_record < eight.card_hours_counted]
    out["compute.cost_record.requests_with_fewer_hours_than_counted"] = f"{len(fewer)} of the {len(eight)} itemized: " + "; ".join(f"{r.instance_hours_in_cost_record:.2f} against {r.card_hours_counted:.2f}" for r in fewer.itertuples())
    out["compute.cost_record.window"] = f"jobs since {nine.covers_jobs_since}, read {day_of(nine.cost_record_read_utc.replace('-', '').replace(':', ''))}"
    limit = table("compute/cloud_cost_record_limits.csv").iloc[0]
    out["compute.cost_record.limit"] = f"{int(limit.held_by_more_than_one_type)} of {int(limit.node_names)} node names held by more than one instance type, up to {int(limit.most_types_on_one_name)} on one name"
    out["compute.cost_record.eight_keys_match_the_itemized_table"] = str(bool(abs(totals.loc[8].cost_usd - eight.cost_usd.sum()) < 1e-6 and int(totals.loc[8].jobs_in_cost_record) == int(eight.jobs_in_cost_record.sum())))
    return out


def webb_solar_array() -> dict[str, str]:
    """The Webb solar array: the material on each panel's faces in the published scene and in the source model file, and what the thermal state reads on each Sun side."""
    out: dict[str, str] = {}
    key = "array.webb"
    faces = table("built/webb_solar_array_panel_faces.csv")
    thermal = table("built/webb_solar_array_sun_side_thermal.csv")
    source = table("built/webb_solar_array_source_model.csv")
    panels = faces.panel.nunique()
    sun = faces[faces["where"] == "Sun-side large faces"]
    out[f"{key}.panels"] = f"{panels}"
    out[f"{key}.sun_side_material"] = "; ".join(f"{material} on {len(rows)} of {len(sun)} panels ({', '.join(sorted(rows.panel))})" for material, rows in sun.groupby("material"))
    edge_cells = faces[(faces.material == "solar_cells") & (faces["where"] == "edge faces")]
    out[f"{key}.cells_on_edge_faces"] = f"{len(edge_cells)} of {panels} panels ({', '.join(sorted(edge_cells.panel))})"
    out[f"{key}.sun_side_area_with_cells_m2"] = f"{sun[sun.material == 'solar_cells'].area_m2.sum():.2f} of {sun.area_m2.sum():.2f} m2"
    out[f"{key}.labels"] = f"{', '.join(sorted(faces.panel_label.unique()))} on {faces.groupby('panel').panel_label.first().notna().sum()} of {panels} panels; {int((faces.face_group_label != 'none').sum())} of {len(faces)} face groups carry a label of their own"
    cells = source[source.material == "sacells_blinn"]
    thick = cells[cells["shape"] == "across the thickness"]
    out[f"{key}.source_model.cells_across_the_thickness"] = f"{len(thick)} of {len(cells)} panel meshes ({', '.join(sorted(thick.panel_mesh))})"
    out[f"{key}.source_model.triangles_of_those_groups"] = ", ".join(str(int(value)) for value in sorted(thick.triangles.unique()))
    merged = thermal.merge(sun[["panel", "material"]], on="panel")
    for material, word in (("solar_cells", "cells"), ("silver_mli", "film")):
        rows = merged[merged.material == material]
        out[f"{key}.sun_side_temperature_k.{word}"] = f"{rows.sun_side_temperature_k.min():.1f} to {rows.sun_side_temperature_k.max():.1f} K on {len(rows)} panels"
    with_draw = merged[merged.carries_the_electrical_draw == "yes"]
    out[f"{key}.sun_sides_carrying_the_electrical_draw"] = f"{len(with_draw)} of {panels} panels ({', '.join(sorted(with_draw.panel))}); {int((with_draw.material == 'solar_cells').sum())} of {len(with_draw)} of them faced with cells"
    sites = table("damage/webb_damage_sites.csv")
    drawn = sites[sites.drawn.astype(str).str.lower() == "true"]
    out[f"{key}.drawn_damage_sites_on_the_array"] = f"{int(drawn.location.astype(str).str.contains('solar|array', case=False).sum())} of {len(drawn)}"
    out[f"{key}.drawn_damage_sites_without_a_location"] = f"{int(drawn.location.isna().sum() + (drawn.location.astype(str).str.strip() == '').sum())}"
    order = pd.read_csv(REGISTRATIONS / "Q1_ORDER.csv")
    out[f"{key}.registered_test_scenes_in_the_damage_release"] = f"{int(order.scene.isin(sites.scene).sum())} of {len(order)}"
    return out


def roman_asset_validation() -> dict[str, str]:
    """The asset validation of the current Roman release: rules, findings and their explanation, contract checks, seeded defects and acceptance."""
    out: dict[str, str] = {}
    key = "assets.roman_inspect_scene_v9"
    rules = table("geometry/roman_asset_validation_rules.csv")
    findings = table("geometry/roman_asset_validation_findings.csv")
    contract = table("geometry/roman_asset_validation_contract_checks.csv")
    defects = table("geometry/roman_asset_validation_seeded_defects.csv")
    defect_findings = table("geometry/roman_asset_validation_seeded_defect_findings.csv")
    acceptance = table("geometry/roman_asset_validation_acceptance.csv")
    out[f"{key}.rules"] = f"{len(rules)}"
    out[f"{key}.rules_enabled"] = f"{int(rules.enabled.astype(str).str.lower().eq('true').sum())} of {len(rules)}"
    out[f"{key}.rules_by_verdict"] = ", ".join(f"{int((rules.verdict == verdict).sum())} {verdict}" for verdict in ("passed", "explained", "failed"))
    out[f"{key}.rules_with_another_verdict"] = f"{int((~rules.verdict.isin(['passed', 'explained', 'failed'])).sum())}"
    out[f"{key}.findings"] = f"{len(findings)} ({int((findings.severity == 'FAILURE').sum())} failures, {int((findings.severity == 'WARNING').sum())} warnings)"
    explained = findings.explained.astype(str).str.lower() == "true"
    out[f"{key}.findings_explained"] = f"{int(explained.sum())} of {len(findings)}"
    by_rule = findings.groupby("rule").size().sort_index().sort_values(ascending=False, kind="stable")
    out[f"{key}.findings_by_rule"] = ", ".join(f"{rule} {int(count)}" for rule, count in by_rule.items())
    counted = rules[rules.findings > 0].set_index("rule").findings.sort_index()
    out[f"{key}.rule_rows_follow_findings"] = str(counted.to_dict() == findings.groupby("rule").size().sort_index().to_dict() and int(rules.failures.sum()) == int((findings.severity == "FAILURE").sum()) and int(rules.warnings.sum()) == int((findings.severity == "WARNING").sum()) and int(rules.unexplained.sum()) == int((~explained).sum()))
    out[f"{key}.contract_checks"] = f"{int((contract.verdict == 'passed').sum())} of {len(contract)}"
    rejected = defects.rejected.astype(str).str.lower() == "true"
    out[f"{key}.seeded_defects_rejected"] = f"{int(rejected.sum())} of {len(defects)}"
    out[f"{key}.seeded_defects_reported_by_their_rule"] = f"{int((defects.expected_rule_findings > 0).sum())} of {len(defects)}"
    out[f"{key}.seeded_rule_findings_on_the_clean_stage"] = f"{int(defects.expected_rule_findings_on_clean.sum())}"
    out[f"{key}.seeded_defect_findings"] = f"{len(defect_findings)} over {defect_findings.defect.nunique()} defects"
    out[f"{key}.acceptance"] = f"{int((acceptance.verdict == 'PASS').sum())} of {len(acceptance)}"
    return out


def compute() -> dict[str, str]:
    out: dict[str, str] = {}

    # what was built
    scenes = table("built/scene_releases.csv").set_index("telescope")
    for name in ("webb", "roman"):
        row = scenes.loc[name]
        out[f"built.{name}.files"] = f"{int(row.files)}"
        out[f"built.{name}.gigabytes"] = f"{row.bytes / 1e9:.2f}"
        out[f"built.{name}.prims"] = f"{int(row.stage_prims):,}"
        out[f"built.{name}.contract"] = f"{int(row.contract_checks) - int(row.contract_failures)} of {int(row.contract_checks)}"
        out[f"built.{name}.acceptance"] = f"{int(row.acceptance_dimensions_passing)} of {int(row.acceptance_dimensions)}"
        out[f"built.{name}.source_commit_state"] = f"{row.source_commit_state}"
    thermal = table("built/thermal_states.csv").set_index("telescope")
    for name in ("webb", "roman"):
        row = thermal.loc[name]
        out[f"built.{name}.thermal_parts"] = f"{int(row.mesh_parts):,}"
        out[f"built.{name}.thermal_triangles"] = f"{int(row.triangles):,}"
        out[f"built.{name}.thermal_range_k"] = f"{row.temperature_min_k:.1f} to {row.temperature_max_k:.1f}"
        out[f"built.{name}.thermal_cases"] = f"{int(row.cases)}"
        out[f"built.{name}.thermal_scene"] = f"{row.scene_file}"
    cameras = table("built/inspector_cameras.csv")
    out["built.inspector.cameras"] = f"{len(cameras)}"
    for role, key in (("navigation", "navigation"), ("inspection_telephoto", "telephoto"), ("thermal", "thermal"), ("thermal_zoom", "thermal_zoom")):
        rows = cameras[cameras.role == role]
        first = rows.iloc[0]
        width, height = (int(v) for v in first.resolution_pixels.strip("[]").split(","))
        fov = [math.degrees(2 * math.atan(n * first.pixel_pitch_m / (2 * first.focal_length_m))) for n in (width, height)]
        out[f"built.inspector.{key}"] = f"{len(rows)} x {first.focal_length_m * 1000:g} mm, {width} by {height} pixels, {fov[0]:.2f} by {fov[1]:.2f} degrees"
    for name in ("webb", "roman"):
        damage_scenes, sites = table(f"damage/{name}_damage_scenes.csv"), table(f"damage/{name}_damage_sites.csv")
        kinds = damage_scenes.kind.value_counts()
        out[f"built.{name}.damage_scenes"] = f"{len(damage_scenes)} ({int(kinds['single'])} single, {int(kinds['combined'])} combined)"
        out[f"built.{name}.damage_sites"] = f"{int(sites.drawn.sum())} of {len(sites)}"
        out[f"built.{name}.damage_classes_drawn"] = f"{sites[sites.drawn].family_class.nunique()}"
    checks = table("reuse/mission_scene_checks.csv")
    out["reuse.mission_checks"] = f"{int(checks.passed.sum())} of {len(checks)}"
    out["reuse.mission_composition_errors"] = f"{int(checks.composition_errors.sum())}"
    replay = table("reuse/mission_replay.csv")
    out["reuse.replay"] = f"{len(replay)} frames, largest pose gap {replay.pose_gap_m.abs().max():.1e} m"
    epochs = table("reuse/epoch_fixtures.csv")
    out["reuse.epochs"] = f"{len(epochs)} epochs, largest Sun-direction difference {epochs.sun_direction_delta_deg.max():.5f} degrees"
    for state, key in (("reconstructed_at_retrieval", "reconstructed"), ("predicted_at_retrieval", "predicted")):
        rows = epochs[epochs.table_state == state]
        out[f"reuse.epochs.{key}"] = f"{len(rows)} epochs, largest position difference {rows.position_delta_m.max():,.1f} m"
    out["reuse.mission_checks_by_target"] = "; ".join(f"{len(g)} {name}" for name, g in checks.groupby("target"))
    inputs = table("reuse/mission_scene_inputs.csv")
    out["reuse.mission_scene.release"] = "; ".join(sorted(inputs.mission_scene.unique()))
    out["reuse.mission_scene.inputs"] = "; ".join(f"{deliverable} {version}" for (deliverable, version), _ in inputs.groupby(["deliverable", "version"], sort=False))
    out["reuse.mission_scene.input_files_in_their_release_manifests"] = f"{int((inputs.in_the_input_release_manifest == 'yes').sum())} of {len(inputs)}"
    package = table("reuse/mission_replay_package.csv").iloc[0]
    out["reuse.replay.package"] = f"{package.package} {package.version}; its manifest digest equals the published release's: {package.equals_the_published_release_manifest}"

    # geometry
    for name in ("webb", "roman"):
        dims = table(f"geometry/reference_dimensions_{name}.csv")
        out[f"geometry.{name}.dimensions"] = f"{int(dims.within_tolerance.sum())} of {len(dims)}"
        out[f"geometry.{name}.explained"] = f"{int(dims.deviation_explained.sum())}"
        unexplained = dims[~dims.deviation_explained & dims.ratio_published.notna()]
        out[f"geometry.{name}.ratio_range"] = f"{unexplained.ratio_published.min():.4f} to {unexplained.ratio_published.max():.4f}"
        explained = dims[dims.deviation_explained]
        out[f"geometry.{name}.explained_rows"] = "; ".join(f"{r.reference} {r.measured_m:.3f} m against {r.published_m:g} m published" for r in explained.itertuples())
    # the Roman reference model's own scale table and discrepancy cards, which the two explained Roman rows cite
    scale = table("geometry/roman_reference_model_scale.csv").set_index("reference")
    cards = table("geometry/roman_reference_model_discrepancy_cards.csv").set_index("attribute")
    for key, reference in (("mirror", "primary_mirror_diameter_m"), ("width", "observatory_deployed_width_m")):
        row = scale.loc[reference]
        out[f"reference_model.roman.{key}"] = f"{row.measured_units:.2f} model units, {row.model_m:.3f} m at the adopted scale against {row.published_m:g} m published, {100 * row.residual_frac:+.1f} percent"
        out[f"reference_model.roman.{key}.card"] = f"{cards.loc[reference, 'id']} {cards.loc[reference, 'status']}, note: {cards.loc[reference, 'note'] if isinstance(cards.loc[reference, 'note'], str) else 'none'}"
    out["reference_model.roman.scale_m_per_unit"] = f"{scale.loc['observatory_deployed_length_m', 'implied_m_per_unit']:.6f}"
    gates = table("geometry/release_gates.csv")
    for release, group in gates.groupby("release"):
        key = release.replace(" ", "_")
        stamps = sorted(group.evaluation_utc.unique())
        out[f"gates.{key}.evaluations"] = f"{len(stamps)}"
        out[f"gates.{key}.passes"] = ", ".join(f"{int((group[group.evaluation_utc == stamp].verdict == 'PASS').sum())} of 10" for stamp in stamps)
        readings = []
        for stamp in stamps:
            failing = group[(group.evaluation_utc == stamp) & (group.verdict != "PASS")].sort_values("gate")
            if len(failing):
                readings.append(f"{day_of(stamp)}: " + ", ".join(f"{r.gate} {r.verdict}" for r in failing.itertuples()))
        out[f"gates.{key}.not_passed"] = "; ".join(readings) or "none"
    out.update(current_roman_release())
    out.update(roman_asset_validation())
    out.update(webb_solar_array())
    out.update(dimension_standing())
    out.update(release_gate_bases())
    out.update(photograph_comparison())
    out.update(rendering_populations())
    out.update(fixture_readings())
    out.update(cost_populations())

    # rendering paths on Webb: 36 views against the path-traced reference at 128 samples per pixel
    views = table("rendering/webb_views_by_configuration.csv")
    points = {"raster": "nvdiffrast_preview_normals_scale_100", "realtime": "rt2_scale_100", "pt4": "spp_0004", "pt16": "spp_0016", "pt64": "spp_0064", "reference": "reference"}
    out["render.webb.views"] = f"{views.view.nunique()}"
    out["render.webb.configurations"] = f"{views.point.nunique()}"
    for key, point in points.items():
        rows = views[views.point == point]
        out[f"render.webb.{key}.difference_levels"] = f"{rows.mapd_levels.median():.2f}"
        out[f"render.webb.{key}.ssim"] = f"{rows.ssim.median():.3f}"
        out[f"render.webb.{key}.seconds"] = f"{seconds(rows)[0]:.3f}"
        out[f"render.webb.{key}.timed_views"] = f"{seconds(rows)[1]}"
        if key != "reference":
            out[f"render.webb.{key}.label_agreement_min"] = f"{rows.label_agreement.min():.4f}"
    configurations = table("rendering/webb_configurations.csv").set_index("point")
    rate = (configurations.cloud_equivalent_usd_per_1000_frames / configurations.card_hours_per_1000_frames)
    out["render.webb.cloud_rate_usd_per_card_hour"] = f"{rate.median():.2f}"
    out["render.webb.cloud_rate_spread"] = f"{rate.max() - rate.min():.4f}"
    for key, point in points.items():
        row = configurations.loc[point]
        recomputed = seconds(views[views.point == point])[0] * 1000 / 3600 * row.cards
        out[f"render.webb.{key}.card_hours_per_1000"] = f"{recomputed:.3g}"
        out[f"render.webb.{key}.card_hours_matches_table"] = str(abs(recomputed - row.card_hours_per_1000_frames) < 5e-7)
        out[f"render.webb.{key}.usd_per_1000"] = f"{row.cloud_equivalent_usd_per_1000_frames:.3f}"
    out["render.webb.card_share"] = f"{configurations.cards.iloc[0]:g}"
    damage_views = table("rendering/webb_damage_views_by_configuration.csv")
    for key in ("raster", "realtime", "pt4", "pt16", "pt64", "reference"):
        rows = damage_views[damage_views.point == points[key]]
        out[f"render.webb.{key}.damage_views_observable"] = f"{int(rows.observable.sum())} of {len(rows)}"
        out[f"render.webb.{key}.damage_views_black"] = f"{int((rows.healthy_black & rows.damaged_black).sum())} of its {len(rows)} view pairs entirely black"

    # rendering paths on Roman
    roman = table("rendering/roman_views_by_path.csv")
    for key, lane in (("realtime", "rt2"), ("raster", "nvdiffrast_preview_normals"), ("raster_normal_inputs_dropped", "nvdiffrast_preview")):
        rows = roman[roman.lane == lane]
        out[f"render.roman.{key}.difference_levels_mean"] = f"{rows.mapd_levels__ref.mean():.2f}"
        out[f"render.roman.{key}.difference_levels_median"] = f"{rows.mapd_levels__ref.median():.2f}"
        out[f"render.roman.{key}.ssim_median"] = f"{rows.ssim__ref.median():.3f}"
        out[f"render.roman.{key}.views"] = f"{len(rows)}"

    # damage visibility through the inspector's cameras, path traced
    verdicts = table("damage/site_verdicts.csv")
    traced = verdicts[(verdicts.renderer == "path_tracer") & ~verdicts.control_manifest]
    pvalues, cells = [], []
    for (telescope, family, distance), rows in traced.groupby(["telescope", "family", "distance"]):
        name = {"jwst": "webb", "roman": "roman"}[telescope]
        station = {"site": "close", "survey": "survey"}[distance]
        out[f"visibility.{name}.{family}.{station}"] = interval(int(rows.detected.sum()), len(rows))
        tele_only, nav_only = int((rows.TL & ~rows.NL).sum()), int((~rows.TL & rows.NL).sum())
        both = int((rows.TL & rows.NL).sum())
        out[f"visibility.{name}.{family}.{station}.cameras"] = f"both {both}, telephoto only {tele_only}, navigation only {nav_only}"
        pvalues.append(mcnemar_exact(tele_only, nav_only))
        cells.append((name, family, station))
    adjusted = holm(pvalues)
    out["visibility.camera_comparisons"] = f"{len(pvalues)}"
    for (name, family, station), p, q in zip(cells, pvalues, adjusted):
        if family == "micrometeoroid_crater":
            out[f"visibility.{name}.{family}.{station}.mcnemar"] = f"p = {p:.6f}, Holm-adjusted {q:.4f}"
    ranges = table("damage/footprint_by_range.csv")
    for telescope, name in (("jwst", "webb"), ("roman", "roman")):
        for distance, station in (("site", "close"), ("survey", "survey")):
            rows = ranges[(ranges.telescope == telescope) & (ranges.distance == distance)]
            out[f"visibility.{name}.{station}.range_m"] = f"{rows.geometric_range_m.min():.1f} to {rows.geometric_range_m.max():.1f}"
    pairs = table("damage/renderer_pair_agreement.csv")
    for (renderer, telescope, family), rows in pairs.groupby(["renderer", "telescope", "family"]):
        name = {"jwst": "webb", "roman": "roman"}[telescope]
        path = {"rasterizer": "raster", "rtx_realtime": "realtime"}[renderer]
        agree = int((rows.reference == rows.candidate).sum())
        missed = int((rows.reference & ~rows.candidate).sum())
        extra = int((~rows.reference & rows.candidate).sum())
        out[f"agreement.{name}.{family}.{path}"] = f"{interval(agree, len(rows))}, {missed} missed, {extra} additional"
    stated = table("damage/renderer_agreement.csv")
    recomputed = pairs.assign(same=pairs.reference == pairs.candidate).groupby(["renderer", "telescope", "family"]).same.all()
    held = stated.set_index(["renderer", "telescope", "family"]).meets
    out["agreement.rule_matches_pairs"] = str(bool((recomputed.sort_index() == held.sort_index()).all()) and len(recomputed) == len(held))
    for (renderer, telescope), rows in stated.groupby(["renderer", "telescope"]):
        name = {"jwst": "webb", "roman": "roman"}[telescope]
        path = {"rasterizer": "raster", "rtx_realtime": "realtime"}[renderer]
        out[f"agreement.{name}.{path}.families_met"] = f"{int(rows.meets.sum())} of {len(rows)}"

    # multispectral re-score: both rules the record carries
    both_rules = table("damage/multispectral_family_target_both_rules.csv")
    for row in both_rules.itertuples():
        rule = row.rule.replace(" ", "_")
        out[f"multispectral.{rule}.{row.family_class}"] = f"{int(row.v3_best)} of {int(row.sites)} (visible channels alone {int(row.v3_visible_best)})"
    matrix = table("damage/multispectral_site_matrix.csv")
    family_rows = matrix[~matrix.control & (matrix.preset_role == "family")]
    for (family, distance), rows in family_rows.groupby(["family_class", "distance"]):
        station = {"site": "close", "survey": "survey"}[distance]
        out[f"multispectral.amended.{family}.{station}"] = f"{int(rows.v3_best.sum())} of {rows.anomaly_key.nunique()}"
    control_pairs = table("damage/multispectral_verdicts.csv")
    control_pairs = control_pairs[control_pairs.control]
    out["multispectral.controls"] = f"{int(control_pairs.observable_positive.sum())} of {len(control_pairs)}"
    infrared = table("damage/longwave_infrared_verdicts.csv")
    for family, rows in infrared.groupby("family"):
        out[f"infrared.{family}"] = f"{int(rows.observable.sum())} of {len(rows)}"

    # compute and cost
    scope = table("compute/card_hours_by_scope.csv")
    research = scope[scope.scope == "Research, every job"].set_index("pool")
    in_force = scope[scope.scope == "Reproduction, results in force"].set_index("pool")
    total = research.card_hours.sum()
    out["compute.research.local_card_hours"] = f"{research.loc['local', 'card_hours']:.1f}"
    out["compute.research.cloud_card_hours"] = f"{research.loc['aws', 'card_hours']:.1f}"
    out["compute.research.total_card_hours"] = f"{total:.1f}"
    out["compute.research.jobs"] = f"{int(research.jobs.sum()):,}"
    out["compute.in_force.card_hours"] = f"{in_force.card_hours.sum():.1f}"
    out["compute.in_force.share_percent"] = f"{100 * in_force.card_hours.sum() / total:.1f}"
    out["compute.research.cloud_equivalent_usd"] = f"{research.usd_cloud_equivalent.sum():,.0f}"
    by_request = table("compute/cloud_cost_record_by_request.csv")
    out["compute.cloud.cost_record_usd"] = f"{by_request.cost_usd.sum():,.2f}"
    out["compute.cloud.cost_record_instance_hours"] = f"{by_request.instance_hours_in_cost_record.sum():.1f}"
    out["compute.cloud.cost_record_jobs"] = f"{int(by_request.jobs_in_cost_record.sum())}"
    out["compute.cloud.counted_jobs"] = f"{int(by_request.jobs_counted.sum())}"
    out["compute.cloud.counted_card_hours"] = f"{by_request.card_hours_counted.sum():.1f}"
    out["compute.cloud.requests_counted_above_cost_record"] = f"{int((by_request.card_hours_counted > by_request.instance_hours_in_cost_record).sum())}"
    out["compute.cloud.left_out_card_hours"] = f"{research.loc['aws', 'card_hours'] - by_request.card_hours_counted.sum():.1f}"
    out["compute.cloud.left_out_jobs"] = f"{int(research.loc['aws', 'jobs'] - by_request.jobs_counted.sum())}"
    by_day = table("compute/card_hours_by_day.csv")
    out["compute.window"] = f"{by_day.day.min()} to {by_day.day.max()}"
    out["compute.by_day_total_matches"] = str(abs(by_day.card_hours.sum() - total) < 1e-6)
    out["compute.cloud.request_keys"] = f"{len(by_request)}"
    by_class = table("compute/card_hours_by_class.csv")
    out["compute.by_class_total_matches"] = str(abs(by_class.card_hours.sum() - total) < 1e-6)

    # the first question's registration: parameters of a registered test, not results
    out.update(first_question_registration())
    out.update(registration_addenda())
    return out


def main() -> int:
    failures: list[str] = []
    with (ROOT / "evidence" / "MANIFEST.csv").open(newline="", encoding="utf-8") as handle:
        manifest = list(csv.DictReader(handle))
    for row in manifest:
        data = (ROOT / "evidence" / row["table"]).read_bytes()
        if len(data) != int(row["bytes"]) or hashlib.sha256(data).hexdigest() != row["sha256"]:
            failures.append(f"table {row['table']} does not match its manifest row")
    listed = {row["table"] for row in manifest}
    for path in sorted(TABLES.rglob("*.csv")):
        if f"tables/{path.relative_to(TABLES).as_posix()}" not in listed:
            failures.append(f"table {path.relative_to(ROOT)} has no manifest row")

    computed = compute()
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    with (ROOT / "evidence" / "claims.csv").open(newline="", encoding="utf-8") as handle:
        claims = list(csv.DictReader(handle))
    claimed = {row["key"] for row in claims}
    for row in claims:
        if row["key"] not in computed:
            failures.append(f"claim {row['key']} is not recomputed by this script")
        elif computed[row["key"]] != row["value"]:
            failures.append(f"claim {row['key']}: claimed {row['value']!r}, recomputed {computed[row['key']]!r}")
        for quote in filter(None, (q.strip() for q in row["readme_quotes"].split(" || "))):
            if quote not in readme:
                failures.append(f"claim {row['key']}: README.md does not contain {quote!r}")
    for key in sorted(set(computed) - claimed):
        failures.append(f"recomputed value {key} has no row in evidence/claims.csv")

    if "--print" in sys.argv:
        for key in sorted(computed):
            print(f"{key}\t{computed[key]}")
    print(f"verify: tables={len(manifest)} claims={len(claims)} recomputed={len(computed)} failures={len(failures)} numpy={np.__version__} pandas={pd.__version__}")
    for failure in failures:
        print(f"FAIL {failure}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
