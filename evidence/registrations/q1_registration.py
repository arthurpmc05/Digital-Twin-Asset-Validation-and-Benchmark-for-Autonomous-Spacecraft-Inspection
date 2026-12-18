"""Q1's registration arithmetic on a given frame: the frame and its seeded order, the pilot scenes by rule, the count rules whose choice keeps its least favourable level under Holm's first step, each rule's sample, power and bytes, and the chance that custody alone decides the question. Exact arithmetic; nothing is rendered or read from a frame."""
import csv
import hashlib
import json
import os
import sys
from pathlib import Path

from scipy import optimize
from scipy.stats import binom, hypergeom

HERE = Path(__file__).resolve().parent
DRAW = Path(os.environ.get("Q1_DRAW", str(HERE.parent / "q1_draw_v3" / "scene_sample_v3_frame54.json")))  # the 54 single-damage scenes in their seeded hash order, with look-one view pairs, launches and bytes
REMOVED = Path(os.environ.get("Q1_REMOVED", str(HERE / "frame_removed.csv")))  # scenes the sealed notebook cannot render, one a row with the record fields that say so; absent means none
OUT = Path(os.environ.get("Q1_OUT", str(HERE / "q1_registration.json")))  # where the arithmetic is written
DESIGN_SOUND, DESIGN_FRAME = (int(x) for x in os.environ.get("Q1_DESIGN_CLAIM", "48/53").split("/"))  # the design's claim, sound scenes of its frame; the null's count here is the largest whose claim is no smaller a share
UNSOUND_KNOB = os.environ.get("Q1_UNSOUND", "")  # the null's least count of unsound scenes, where it is to be set apart from the share
UNSOUND_PASS = float(os.environ.get("Q1_UNSOUND_PASS", "0.05"))  # largest chance an unsound scene reads supported over two looks
STEP = float(os.environ.get("Q1_STEP", "0.0125"))  # Holm's first step of four questions at 0.05
POWER = float(os.environ.get("Q1_POWER", "0.90"))  # the chance of being met a rule is chosen at
ALLOWANCES = [int(a) for a in os.environ.get("Q1_ALLOWANCES", "0,1,2").split(",")]  # not resolved scenes each rule of the menu allows, in order
PILOT_FAMILIES = os.environ.get("Q1_PILOT_FAMILIES", "film_perforation,membrane_or_panel_tear,blanket_loss").split(",")  # families with no first look on record
PILOT_AFTER = int(os.environ.get("Q1_PILOT_AFTER_PLACE", "43"))  # place of the 54-scene order after which a family's first scene is its pilot scene
CONTROL_LOOK1 = float(os.environ.get("Q1_CONTROL_LOOK1", "0.6956311908494638"))  # the sealed control's chance of support at look one (control_scene_chance.json)
CONTROL_VALUE = float(os.environ.get("Q1_CONTROL_VALUE", "0.9986"))  # the sealed control's two-look value
CUSTODY = int(os.environ.get("Q1_CUSTODY_BYTES", str(591 * 2 ** 30)))  # custody above floors as read at 03:44 PT on December 17: 463 G on the frame pool, 94 G and 34 G on two fleet roots
PILOT_HOLD = int(os.environ.get("Q1_PILOT_HOLD_BYTES", str(138 * 2 ** 30)))  # the most the three pilot scenes hold of that custody while they run
VALUES = [float(v) for v in os.environ.get("Q1_VALUES", "0.9986,0.996244,0.99,0.985917,0.98,0.975,0.97,0.96,0.95,0.93,0.90").split(",")]  # two-look values the powers are printed at
SHARES = [float(v) for v in os.environ.get("Q1_SECOND_LOOK_SHARES", "0.20,0.10,0.40").split(",")]  # chances a scene calls for its second look at which custody is read
CUSTODY_RISKS = [float(v) for v in os.environ.get("Q1_CUSTODY_RISKS", "0.10,0.05,0.01").split(",")]  # chances of custody alone deciding the question at which the custody needed is printed
LADDER_PILOT = os.environ.get("Q1_LADDER_PILOT_SCENES", "crater_band_10y_seg10,crater_c3_seg13_c,crater_band_1y_seg06,crater_c3_seg14,crater_band_100y_seg06,crater_c3_seg00,crater_c3_seg11,crater_c3_seg12").split(",")  # single-damage scenes the Q3 ladder pilot renders (PILOT_SPEC_v2.md section 3)


def digest(ids):
    """The population digest of the decision standard: the sorted ids, each followed by a newline."""
    return hashlib.sha256("".join(f"{u}\n" for u in sorted(ids)).encode("utf-8")).hexdigest()


def passes(rest, unsound_rest, n, allowed):
    """Largest chance that at most `allowed` of n scenes drawn from `rest` read not supported when `unsound_rest` of those are unsound."""
    return float(sum(hypergeom.pmf(k, rest, unsound_rest, n) * binom.cdf(allowed, k, 1 - UNSOUND_PASS) for k in range(0, min(unsound_rest, n) + 1)))


def menu_level(frame, pilot, rules, unsound):
    """The level of a menu whose choice follows the number of unsound pilot scenes in the least favourable way."""
    return float(sum(hypergeom.pmf(u, frame, unsound, pilot) * max(passes(frame - pilot, unsound - u, n, c) for n, c in rules) for u in range(0, min(pilot, unsound) + 1)))


def power(n, allowed, value):
    """Chance that at most `allowed` of n sound scenes fail to read supported when each reads supported over two looks with the value and every look is held."""
    return float(binom.cdf(allowed, n, 1 - value))


def held(sizes, custody):
    """Scenes whose first look custody holds, taken in order, and the second looks that fit in what is left at the sample's mean look."""
    used, first = 0, 0
    for size in sizes:
        if used + size > custody:
            break
        used, first = used + size, first + 1
    mean = sum(sizes) / len(sizes)
    return first, (int((custody - used) // mean) if first == len(sizes) else 0)


def met(n, allowed, sizes, custody, look1, value):
    """Chance a rule is met by sound scenes, custody included, and the chance custody alone decides it: first looks are held in order before any second look, a scene calls for its second look with chance 1 - look1, and a look that cannot be held reads not resolved."""
    first, seconds = held(sizes, custody)
    unheld_first = n - first
    stay = (1 - value) / (1 - look1) if look1 < 1 else 0.0
    total, custody_alone = 0.0, 0.0
    for calls in range(0, first + 1):
        chance = float(binom.pmf(calls, first, 1 - look1))
        unheld = unheld_first + max(0, calls - seconds)
        if unheld > allowed:
            custody_alone += chance
            continue
        total += chance * float(binom.cdf(allowed - unheld, min(calls, seconds), stay))
    return {"first_looks_held": first, "second_looks_that_fit": seconds, "met": total, "custody_alone_decides": custody_alone}


def select(rules, look1, value, custody):
    """The registered choice: the smallest rule whose chance of being met, custody included, is at least the power; where none reaches it, the rule with the largest chance, the smaller sample on a tie."""
    chances = [met(r["scenes"], r["allowed_not_resolved"], r["look1_encoded_bytes_by_scene"], custody, look1, value)["met"] for r in rules]
    for rule, chance in zip(rules, chances):
        if chance >= POWER:
            return rule["name"], chance
    best = max(range(len(rules)), key=lambda i: (chances[i], -rules[i]["scenes"]))
    return rules[best]["name"], chances[best]


draw = json.loads(DRAW.read_text())
control = draw["frame"]["sealed_control"]
share = draw["encoded_share"]["share"]
removed = list(csv.DictReader(REMOVED.open(newline=""))) if REMOVED.exists() else []
gone = {row["scene"] for row in removed}
unknown = gone - {row["scene"] for row in draw["order"]}
if unknown or control in gone:
    sys.exit(f"removed scenes not of the 54-scene frame, or the control: {sorted(unknown)} {control in gone}")
order = [row for row in draw["order"] if row["scene"] != control and row["scene"] not in gone]
frame = len(order)
# in whole numbers: the claim "at least frame - u + 1 sound" is no smaller a share than the design's while (frame - u + 1) * DESIGN_FRAME >= DESIGN_SOUND * frame
UNSOUND = int(UNSOUND_KNOB) if UNSOUND_KNOB else max(u for u in range(1, frame + 1) if (frame - u + 1) * DESIGN_FRAME >= DESIGN_SOUND * frame)
pilot_rows = []
for family in PILOT_FAMILIES:
    of_family = [row for row in order if row["families"] == family]
    after = [row for row in of_family if row["place"] > PILOT_AFTER]
    if of_family:
        pilot_rows.append({"family": family, "scene": (after[0] if after else of_family[-1])["scene"], "by": "first of its family after place 43 of the 54-scene order" if after else "last of its family in the frame's order"})
pilot = {row["scene"] for row in pilot_rows}
place = {row["scene"]: i + 1 for i, row in enumerate(order)}
for row in pilot_rows:
    row["place"] = place[row["scene"]]
pool = [row for row in order if row["scene"] not in pilot]
rest = len(pool)
menu, levels, notes = [], [], []
for allowed in ALLOWANCES:
    fits = [n for n in range(max(allowed + 1, menu[-1][0] + 1 if menu else 1), rest + 1) if menu_level(frame, len(pilot), [*menu, (n, allowed)], UNSOUND) <= STEP]
    if not fits:
        notes.append({"allowed_not_resolved": allowed, "note": "no count within the frame keeps the level", "smallest_level": min(menu_level(frame, len(pilot), [*menu, (n, allowed)], UNSOUND) for n in range(allowed + 1, rest + 1))})
        continue
    menu.append((fits[0], allowed))
    levels.append({"rules": list(menu), "level": menu_level(frame, len(pilot), menu, UNSOUND), "level_one_scene_fewer_in_the_last_rule": menu_level(frame, len(pilot), [*menu[:-1], (fits[0] - 1, allowed)], UNSOUND)})
further = {str(a): min(menu_level(frame, len(pilot), [*menu, (n, a)], UNSOUND) for n in range(a + 1, rest + 1)) for a in range(max(ALLOWANCES) + 1, UNSOUND)}
rules = []
for n, allowed in menu:
    rows = pool[:n]
    sizes = [round(row["look1_ordinary_bytes"] * share) for row in rows]
    rules.append({"name": f"{n} scenes, {allowed} not resolved allowed", "scenes": n, "allowed_not_resolved": allowed, "level_alone": menu_level(frame, len(pilot), [(n, allowed)], UNSOUND),
                  "value_for_power": optimize.brentq(lambda s: power(n, allowed, s) - POWER, 0.5, 1 - 1e-12), "power_at": {str(v): power(n, allowed, v) for v in VALUES}, "ids_sha256": digest([row["scene"] for row in rows]),
                  "first_scene": rows[0]["scene"], "last_scene": rows[-1]["scene"], "last_place": place[rows[-1]["scene"]], "families": {f: sum(row["families"] == f for row in rows) for f in sorted({row["families"] for row in order})},
                  "view_pairs_look1": sum(row["look1_view_pairs"] for row in rows), "launches_look1": sum(row["look1_launches"] for row in rows), "look1_raw_bytes": sum(row["look1_ordinary_bytes"] for row in rows),
                  "look1_encoded_bytes": sum(sizes), "both_looks_encoded_bytes": 2 * sum(sizes), "custody_short_of_both_looks_bytes": max(0, 2 * sum(sizes) - CUSTODY), "look1_encoded_bytes_by_scene": sizes, "scenes_list": [row["scene"] for row in rows]})
custody = {}
for label, room in (("as_read", CUSTODY), ("less_the_pilot_scenes", CUSTODY - PILOT_HOLD)):
    custody[label] = {"bytes": room, "rules": {r["name"]: {"control": met(r["scenes"], r["allowed_not_resolved"], r["look1_encoded_bytes_by_scene"], room, CONTROL_LOOK1, CONTROL_VALUE),
                                                           **{str(s): met(r["scenes"], r["allowed_not_resolved"], r["look1_encoded_bytes_by_scene"], room, 1 - s, CONTROL_VALUE) for s in SHARES}} for r in rules},
                      "choice_at_the_control_values": select(rules, CONTROL_LOOK1, CONTROL_VALUE, room)}
ample = {str(v): select(rules, min(CONTROL_LOOK1, v), v, 10 ** 15)[0] for v in VALUES}
needed = {}
for r in rules:
    sizes, mean = r["look1_encoded_bytes_by_scene"], r["look1_encoded_bytes"] / r["scenes"]
    by_risk = {}
    for risk in CUSTODY_RISKS:
        seconds = next(m for m in range(0, r["scenes"] + 1) if float(binom.sf(m + r["allowed_not_resolved"], r["scenes"], 1 - CONTROL_LOOK1)) <= risk)
        by_risk[str(risk)] = {"second_looks": seconds, "custody_bytes": round(r["look1_encoded_bytes"] + seconds * mean), "more_than_read_bytes": round(r["look1_encoded_bytes"] + seconds * mean) - CUSTODY}
    needed[r["name"]] = {"both_looks_at_every_scene_bytes": r["both_looks_encoded_bytes"], "more_than_read_bytes": r["both_looks_encoded_bytes"] - CUSTODY, "at_the_control_share_by_risk": by_risk}
together = {r["name"]: (lambda low: low + UNSOUND_PASS * (1 - low))(float(hypergeom.cdf(r["allowed_not_resolved"], frame, UNSOUND, r["scenes"]))) for r in rules}
ladder = [{"scene": s, "in_frame": s in place, "place": place.get(s), "in_rules": [r["scenes"] for r in rules if s in set(r["scenes_list"])]} for s in LADDER_PILOT]
out = {"knobs": {"design_claim": [DESIGN_SOUND, DESIGN_FRAME], "unsound_set_by_knob": bool(UNSOUND_KNOB), "unsound": UNSOUND, "unsound_pass": UNSOUND_PASS, "step": STEP, "power": POWER, "allowances": ALLOWANCES, "pilot_families": PILOT_FAMILIES, "pilot_after_place": PILOT_AFTER, "control_look1": CONTROL_LOOK1,
                 "control_value": CONTROL_VALUE, "custody_bytes": CUSTODY, "pilot_hold_bytes": PILOT_HOLD},
       "draw_sha256": hashlib.sha256(DRAW.read_bytes()).hexdigest(), "removed_file_sha256": hashlib.sha256(REMOVED.read_bytes()).hexdigest() if REMOVED.exists() else None, "removed": removed, "control": control,
       "frame": {"scenes": frame, "ids_sha256": digest([row["scene"] for row in order]), "order_sha256": hashlib.sha256("".join(f"{i + 1}\t{row['scene']}\n" for i, row in enumerate(order)).encode("utf-8")).hexdigest(),
                 "families": {f: sum(row["families"] == f for row in order) for f in sorted({row["families"] for row in order})}, "claim_sound_at_least": frame - UNSOUND + 1},
       "pilot_scenes": pilot_rows, "menu": menu, "menu_levels": levels, "menu_level": levels[-1]["level"] if levels else None,
       "menu_level_largest_over_unsound_counts": max(menu_level(frame, len(pilot), menu, u) for u in range(UNSOUND, frame + 1)), "allowances_with_no_count": notes, "further_allowances_smallest_level": further,
       "encoded_share": share, "rules": rules, "custody": custody, "custody_needed": needed, "choice_with_ample_custody_by_value": ample, "level_if_unsound_scenes_read_supported_together": together, "ladder_pilot_scenes": ladder,
       "order": [{"place": i + 1, "scene": row["scene"], "family": row["families"], "look1_view_pairs": row["look1_view_pairs"], "look1_launches": row["look1_launches"], "look1_raw_bytes": row["look1_ordinary_bytes"],
                  "pilot_scene": int(row["scene"] in pilot), **{f"in_rule_{r['scenes']}": int(row["scene"] in set(r["scenes_list"])) for r in rules}} for i, row in enumerate(order)]}
OUT.write_text(json.dumps(out, indent=1) + "\n")
with (OUT.parent / "Q1_ORDER.csv").open("w", newline="") as handle:
    writer = csv.DictWriter(handle, fieldnames=list(out["order"][0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(out["order"])
print(f"frame {frame} scenes digest {out['frame']['ids_sha256']} order {out['frame']['order_sha256']} removed {sorted(gone)} pilot {[(r['scene'], r['place']) for r in pilot_rows]}")
print(f"menu {menu} level {out['menu_level']:.6f} largest over unsound counts {out['menu_level_largest_over_unsound_counts']:.6f} further allowances {further}")
for r in rules:
    print(f"rule {r['name']}: alone {r['level_alone']:.6f} value for power {r['value_for_power']:.6f} last {r['last_scene']} at {r['last_place']} pairs {r['view_pairs_look1']} launches {r['launches_look1']} first looks {r['look1_encoded_bytes']} both {r['both_looks_encoded_bytes']} together {together[r['name']]:.4f}")
    for label in custody:
        print(f"  custody {label} {custody[label]['bytes']}: " + "; ".join(f"share {s}: held {v['first_looks_held']} fit {v['second_looks_that_fit']} met {v['met']:.4f} custody alone {v['custody_alone_decides']:.4f}" for s, v in custody[label]["rules"][r["name"]].items()))
    print(f"  needed {json.dumps(needed[r['name']])}")
print(f"choice at the control's values: {[(k, v['choice_at_the_control_values']) for k, v in custody.items()]}")
print(f"ladder pilot scenes {ladder}")
