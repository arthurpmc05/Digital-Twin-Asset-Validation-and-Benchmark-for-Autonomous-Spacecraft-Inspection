<p align="center"><img src="media/images/digital_twin_logo.png" alt="Seal of the Digital Twin group of JWST-Inspect" width="200"></p>

# Digital Twin Asset Validation and Benchmark for Autonomous Spacecraft Inspection

<p align="center"><a href="LICENSE"><img src="https://img.shields.io/badge/License-Apache--2.0%20%7C%20CC%20BY%204.0%20%7C%20CC%20BY--NC%204.0-blue" alt="License: Apache-2.0 | CC BY 4.0 | CC BY-NC 4.0"></a> <a href="docs/methodology.md"><img src="https://img.shields.io/badge/OpenUSD-scenes-555555" alt="OpenUSD: scenes"></a> <a href="docs/final-report.pdf"><img src="https://img.shields.io/badge/NVIDIA%20Omniverse-Kit-76b900" alt="NVIDIA Omniverse: Kit"></a> <a href="#81-the-twins-in-isaac-sim"><img src="https://img.shields.io/badge/Isaac%20Sim-6.1-76b900" alt="Isaac Sim: 6.1"></a> <a href="#41-does-a-cheaper-rendering-path-carry-the-same-signal"><img src="https://img.shields.io/badge/RTX-path%20tracing-76b900" alt="RTX: path tracing"></a> <a href="docs/reproduction.md"><img src="https://img.shields.io/badge/Python-3.11-3776ab" alt="Python: 3.11"></a> <a href="CITATION.cff"><img src="https://img.shields.io/badge/Cite-CITATION.cff-orange" alt="Cite: CITATION.cff"></a></p>

<p align="center"><img src="media/images/jwst_release_7_three_quarter.jpg" alt="The JWST digital twin, release 7, from three-quarters ahead: the gold primary mirror of 18 segments above the five-layer sunshield"></p>

*The digital twin of the James Webb Space Telescope, release 7, from three-quarters ahead: the 18 gold segments of the primary mirror, the secondary mirror on its support and the five-layer sunshield below. Release 7 is the release before 7.1, the current release, published on 2026-12-17. A presentation still of the twin, rendered by the project from its own scene; not a photograph of the observatory. Source record and digests: `media/PROVENANCE.csv`.*

This repository is the digital-twin asset validation and benchmark for autonomous spacecraft inspection, a capstone project sponsored by NVIDIA. It tests one hypothesis: whether a lower-cost renderer is sufficient for physical AI spacecraft inspection, measured against a path-traced reference. The pictures on this page are renders of the twins, frames through the simulated inspector's cameras, charts drawn from the evidence tables, screenshots of Twin Studio, the project's application, and captures of both twins in Isaac Sim.

We build OpenUSD digital twins of two space telescopes, the James Webb Space Telescope and the Nancy Grace Roman Space Telescope, together with a simulated inspection vehicle, authored damage and thermal states, and three rendering paths. Each twin was put through a release check of ten gates, and section 3.1 says what those gates established, what they could not, and which comparison with the hardware did not pass. On them we measure what an inspector's cameras can and cannot see from a given station, and what each rendering path costs against a path-traced reference. Every result here is a simulation result. None is a flight result or a claim about the real observatories.

**[Twin Studio](#7-twin-studio)** | **[Capstone report (PDF)](docs/final-report.pdf)** | **[Results](#9-results)** | **[Reproduce](#10-reproduce-it)** | **[Citation](#13-team-and-citation)**

## Contents

- [1. Why This Matters](#1-why-this-matters)
- [2. The Digital Twin](#2-the-digital-twin)
- [3. Asset Validation](#3-asset-validation)
- [4. The Benchmark](#4-the-benchmark)
- [5. The Inspector And Damage](#5-the-inspector-and-damage)
- [6. Thermal](#6-thermal)
- [7. Twin Studio](#7-twin-studio)
- [8. The NVIDIA Stack](#8-the-nvidia-stack)
- [9. Results](#9-results)
- [10. Reproduce It](#10-reproduce-it)
- [11. Apply It To Your Spacecraft](#11-apply-it-to-your-spacecraft)
- [12. Repository Layout](#12-repository-layout)
- [13. Team And Citation](#13-team-and-citation)

## 1. Why This Matters

A team planning in-space inspection or servicing needs two answers before flight. The first is which damage a given camera resolves from a given station under given light. The second is whether a fast renderer is a safe stand-in for a path tracer when perception is trained and tested, since a model trained on a cheap render is rarely tested again under physically based light on specular surfaces. Both answers need a target whose geometry, materials and light are checked against public references, with the reach of each check stated, and a record that lets a third party recompute every reported number. This repository gives two telescopes with the checks we ran on them, the defects we know of, and the interface through which a third spacecraft enters the same pipeline.

## 2. The Digital Twin

Each twin starts from the model NASA publishes and is rebuilt release by release through one configuration layer per spacecraft. Every picture below names the release it shows. Several show earlier releases than the current ones, Webb release 7.1, published on 2026-12-17, and Roman release 9.1, published on 2026-12-18; the caption says so where it applies.

### 2.1 From NASA's Model To The Twin

<p align="center"><img src="media/images/jwst_versions_row.jpg" alt="Three versions of the JWST twin under one camera and light: NASA model as delivered, first benchmark release 1.1, release 7"></p>

*JWST, left to right: the NASA 3D Resources model as delivered, the first benchmark release (1.1) and release 7, the release before 7.1, under the camera and light all three share. In the first two, one panel of the momentum trim flap stands apart beyond the sunshield's aft end, as in NASA's source model; release 7 and every later release seat it.*

<p align="center"><img src="media/images/roman_versions_row.jpg" alt="Three versions of the Roman twin under one camera and light: NASA model as imported, first reconstruction release 2, release 8"></p>

*Roman, left to right: NASA's model as imported (release 0.1), the first reconstruction (release 2) and release 8, the latest release recorded in these pictures, under the camera and light all three share. The current release is 9.1.*

### 2.2 Anatomy Of The Webb Twin

<table>
<tr>
<td width="33%" valign="top"><img src="media/images/jwst_release_6_primary_mirror.jpg" alt="The 18 hexagonal segments of the JWST twin's primary mirror and the secondary mirror on its tripod"><br><sub>The 18 hexagonal beryllium segments of the primary mirror and the secondary mirror on its tripod. Release 6.</sub></td>
<td width="33%" valign="top"><img src="media/images/jwst_release_7_cold_side.jpg" alt="The cold side of the JWST twin from above"><br><sub>The cold side from above: mirror segments, secondary mirror, backplane, instrument module and stray-light baffle. Release 7.</sub></td>
<td width="33%" valign="top"><img src="media/images/jwst_release_7_sun_side.jpg" alt="The Sun side of the JWST twin from below"><br><sub>The Sun side from below: sunshield, spacecraft bus, solar array, antennas and star trackers. Release 7; its solar array carries the defect stated in 9.2.</sub></td>
</tr>
<tr>
<td width="33%" valign="top"><img src="media/images/jwst_release_7_side_elevation.jpg" alt="Side elevation of the JWST twin"><br><sub>Side elevation: the deployable tower between the bus and the optics, the sunshield booms, the propulsion and the thermal blankets. Release 7.</sub></td>
<td width="33%" valign="top"><img src="media/images/jwst_release_6_sunshield_profile.jpg" alt="Profile along the JWST twin's sunshield"><br><sub>Profile along the sunshield, its five membranes spread apart at their edges. Release 6, which places one trim-flap panel apart, as NASA's model does; the panel alone at the right is that panel.</sub></td>
<td width="33%" valign="top"><img src="media/images/webb_material_swatches.png" alt="The Webb twin's materials on test spheres"><br><sub>The Webb twin's materials on test spheres. Dark spheres are dark materials (black Kapton and similar), not unlit ones.</sub></td>
</tr>
</table>

### 2.3 The Roman Twin

<table>
<tr>
<td width="33%" valign="top"><img src="media/images/roman_release_7_three_quarter.jpg" alt="The Roman twin from three-quarters ahead"><br><sub>From three-quarters ahead: the aperture cover open over the optical barrel and the solar array sun shield behind. Release 7.</sub></td>
<td width="33%" valign="top"><img src="media/images/roman_release_7_aperture.jpg" alt="Down the aperture of the Roman twin"><br><sub>Down the aperture: the secondary mirror and the 2.4 m primary mirror inside the barrel. Release 7.</sub></td>
<td width="33%" valign="top"><img src="media/images/roman_release_7_sun_side.jpg" alt="The Sun side of the Roman twin"><br><sub>The Sun side: the combined solar array and sun shield that keeps the optics in shade. Release 7.</sub></td>
</tr>
</table>

*Pictures of Roman release 7, an earlier release; the current release is 9.1.*

### 2.4 What We Built

```mermaid
flowchart LR
  A[Public geometry and references] --> B[Target adapter: one configuration per spacecraft]
  B --> C[OpenUSD twin: geometry, materials, labels, frames, safety regions]
  C --> D[Ten release gates]
  D --> E[Damage and thermal states]
  E --> F[Inspection vehicle: cameras and lamps]
  F --> G[Three rendering paths]
  G --> H[Sealed run records with digests]
  H --> I[Evidence tables and executed notebooks]
  I --> J[make verify]
```

Each count below is read from a published release or a sealed run record and is recomputed by `make verify` from `evidence/tables/built/` and `evidence/tables/damage/`.

- **Webb twin, release 7:** 498 files, 3.11 GB, 5,568 scene prims; 20 of 20 scene-contract checks and 9 of 9 acceptance dimensions pass.
- **Roman twin, release 9:** 493 files, 3.15 GB, 338 scene prims; 25 of 25 scene-contract checks and 9 of 9 acceptance dimensions pass.
- **Inspection vehicle, seven cameras:** navigation, 2 x 16 mm, 2464 by 2056 pixels, 29.75 by 25.00 degrees; telephoto, 2 x 150 mm, 2464 by 2056 pixels, 3.25 by 2.71 degrees; thermal, 2 x 14 mm, 640 by 512 pixels, 30.68 by 24.75 degrees; thermal zoom, 1 x 72.8 mm, 640 by 512 pixels, 6.04 by 4.83 degrees. The vehicle carries its own lamps.
- **Damage scenes:** Webb, 58 (54 single, 4 combined) scenes with 136 of 156 authored damage rows drawn; Roman, 30 (26 single, 4 combined) scenes with 102 of 120 drawn. The drawn classes are micrometeoroid craters, film perforations, membrane or panel tears, blanket loss and one mirror-segment figure error on Webb, and craters, perforations and blanket loss on Roman. All damage is authored from impact and tear models; none is observed damage.
- **Thermal states:** Webb, 1,600 mesh parts and 492,930 triangles, 9 cases, 19.0 to 510.8 K; Roman, 52 mesh parts and 311,977 triangles, 25 cases, 50.0 to 509.2 K. These are modelled surface temperatures, not measurements. The Roman state is solved on release 9 and the Webb state on release 7, whose solar array carries the defect stated in 9.2.
- **Mission scene:** each telescope composed with the vehicle, and Webb also with its damage scenarios; 130 of 130 compositions (129 Webb scenario combinations and the Roman composition) open and pass their checks, with 0 composition errors. Release 8 of the mission scene composes Webb release 7, Roman release 9 and vehicle release 6.2, with Webb damage release 6.1 as its scenarios; 8 of 8 input files its reproduction record lists carry the digests their own releases publish.
- **Three rendering paths:** a rasterizer (nvdiffrast), RTX Real-Time 2.0 (the renderer's real-time path-tracing mode), and RTX path tracing, whose 128 samples per pixel setting is the reference.
- **Application:** Twin Studio, described in section 7.

<p align="center"><img src="media/images/l2_halo_orbit.png" alt="The Sun-Earth L2 geometry and JWST halo orbit in the rotating and inertial frames" width="960"></p>

*The Sun-Earth L2 geometry and JWST's halo orbit in the rotating frame (ecliptic plane and view along the Sun line) and in the Earth-centred inertial frame, from which each observation takes its direction of sunlight. Drawn from public ephemerides; section 9.1 gives the comparison of our Sun vectors with an independent computation.*

More pictures, each with its row in `media/PROVENANCE.csv`, are in [docs/gallery.md](docs/gallery.md).

## 3. Asset Validation

Each release of each twin passes through a release check of ten gates, described in [docs/validation-gates.md](docs/validation-gates.md), and its silhouette is compared with photographs of the hardware. This section says what those checks established and what they did not.

The project asks four questions under one hypothesis at our scope: on the twins of Webb and Roman as their release checks leave them (3.1), a rendering path cheaper than the path-traced reference delivers the reference's inspection-relevant signals within bars registered before the test, at a measured fraction of the reference's cost. Sampled criteria are read under a statistical decision standard in which the test, the claim and the bar are fixed before a result is read; the standard is in [docs/statistical-decision-standard.md](docs/statistical-decision-standard.md) and its code in `pipeline/statistics/`. At the date of this repository no research question has a verdict under that standard, so nothing below is a verdict on a research question or on the hypothesis. What follows are measurements from sealed runs, each with its denominator, each labelled as gated (a pass rule existed before the run), descriptive, or retrospective (the comparison was chosen after the data existed). Intervals are Wilson 95 percent intervals.

### 3.1 How Far The Twins Were Checked

Question 1 asks what physical component, condition and damage state generated an observation. Its precondition is a twin that corresponds to the spacecraft. The checks below say how far that correspondence was tested: a row that recovers a figure the build was fitted to is not evidence of it, and we mark such rows.

- **Reference dimensions on Webb, gated:** the release check scores each published dimension on the twin, and on Webb release 7 it reads 6 of 6 rows within tolerance. Of the 6 rows, 2 were free to fail, and they are the dimensional evidence: the primary mirror's widest point measures 6.5622 m against 6.6 m published, 0.57 percent short, and a segment's flat-to-flat width 1.3108 m against 1.32 m published, 0.70 percent short. The 2 sunshield rows (21.1974 m against 21.197 m published and 14.1620 m against 14.162 m published) recover an input: the build stretches the sunshield membranes to the published span and width, and `pipeline/adapter/target_webb/reference_dimensions.yaml` states it, giving the source model's largest layer as 19.997 m by 14.316 m. One row is a bracket (6.5 m published lies between 6.0737 m and 6.5622 m), and one is scored against the model's own measurement, the height, 12.0328 m against 8 m published. That row's explanation is quoted in [docs/results.md](docs/results.md#21-dimension-rows-marked-explained).
- **Reference dimensions on Roman, gated:** on Roman release 9 the check reads 4 of 4 rows within tolerance, and none of the 4 was free to fail. The Roman model is scaled by one factor fitted to 5 published figures; the factor is their median, which is the one the deployed length implies, so the length row (12.7000 m against 12.7 m published) recovers an input and the antenna row (1.7626 m against 1.7 m published, 3.68 percent over) is a residual of the same fit. The other 2 rows are scored against the model's own measurement: at the fitted scale the primary mirror of the source model measures 2.1203 m against 2.4 m published, 11.65 percent short, and the deployed width 6.7700 m against 4.4 m published. What the project's records state about these two rows is quoted in [docs/results.md](docs/results.md#21-dimension-rows-marked-explained). The sealed cards for them state little, and that page says so.
- **Rows that are inputs to the construction:** on Webb the sunshield's length and width, to whose published figures the build stretches the membranes, and on Roman the deployed length, the antenna and the primary mirror, three of the 5 published figures the model's one scale is fitted to, while the Roman deployed width is not in the fit and is scored against the model's own measurement.
- **Comparison with photographs of the hardware, gated:** the silhouette of each twin was compared with 8 photographs of the hardware under lighting matched to each photograph, against an overlap bar of 0.9: 6 photographs of Webb, read on release 7, and 2 photographs of Roman, read on release 8. The overlap is at or above the bar in 6 of 8 views (0.9356 to 0.9841) and below it in 2 of 8 (J4 0.7837, J6 0.8674), both of Webb. J4 is the view the record registers as held out, and its registered reading is 0.784 against 0.90 (the record's interval is 0.7626 to 0.8054), so the photograph comparison did not pass. The source model NASA distributes reads the same overlap as the twin on those two views (2 of 2), so the shortfall is not introduced by our rebuild; whether it lies in the model, in the camera the record holds for the view or in the configuration of the hardware in the photograph is not established. On Roman the source model reads lower than the twin (R1 0.6617 against the twin's 0.9841, R2 0.8989 against the twin's 0.9356). The comparison is not one of the ten release gates: the gate readings below stand beside this result and do not include it. Per-view values, with each photograph's digest and its public source where one is recorded (5 of 8), are in `evidence/tables/geometry/photograph_overlap_by_view.csv`; no photograph file is in this repository, and [results.md](docs/results.md#25-comparison-with-photographs-of-the-hardware) credits each photograph with a public address by its title, author or agency, licence and address.
- **Asset validation on Roman, gated:** on Roman release 9 as published, the asset validator ran 40 rules: 34 passed, 6 explained, 0 failed. The findings number 55 (43 failures, 12 warnings), and 55 of 55 are explained by the release's curated list; the largest group, MaterialPathChecker 39, names material definitions that are part of the renderer or of the converter's material library, which the validator, run without the renderer, cannot open. 25 of 25 checks of the scene contract pass. The same rules reject 7 of 7 stages seeded with one defect each, with 0 findings of those rules on the clean stage, and the run meets 6 of 6 acceptance criteria. GATE-01 of the release check also asks that every validator finding be explained; passing this validation is not passing the release check.
- **Ten release gates, gated:** the gate table of Webb release 7 reads PASS on 10 of 10 gates in each of 3 evaluations, and that of Roman release 8 the same. A PASS is not always the criterion met as first stated: in each of those evaluations 8 gates read met as stated and 2 need their basis said. GATE-06 compares a glare ratio of the release's frames with that of the certified package rendered in the same job. On Webb release 7 it moved 0.0739 stops against a tolerance of 0.0020 stops, and on Roman release 8 by 3.1986 stops. The tolerance was exceeded and the shift accepted as a change the package declared, a clause the criterion carries; we print it as exceeded and accepted, not as met. GATE-10 compares renders of the release with the stored views of the release it supersedes. On Webb release 7 its first comparison failed in 35 of 35 judged views in each evaluation, and on Roman release 8 in 32 of 32. The gate passed on its confirmation, a fresh render of the release and a renewed render of the stored set in new launches of the same job, in which no judged view failed (0 of 35 and 0 of 32). Roman release 9 has not passed its release check: it has 2 sealed evaluations and neither reads PASS on all ten gates. On Roman release 9.1 GATE-06 reads met under its frozen second registration, in a sealed record of 2026-12-18: the gold-to-aluminium glare shift is equivalent to zero under mirror_specular (+0.0006 stops, p 0.0002) and grazing_relief (+0.0005 stops, p 0.0006), and positive under the moved sunshield_backlit Sun as the registration predicted (+4.36 stops, 90 percent interval 3.51 to 5.22, p 0.0012); the tolerance misses above stand as the record of the earlier releases. These release 9.1 figures come from that sealed record, which this repository does not carry as a table, and `make verify` does not recompute them. The capstone report's Table 8 gives the gate table's PASS on all ten gates for Webb release 7 and Roman release 8; for GATE-06 and GATE-10 that PASS rests on the bases stated here. What each gate measures is stated in [docs/validation-gates.md](docs/validation-gates.md); the readings of the two gates are in `evidence/tables/geometry/release_gate_06_glare.csv` and `evidence/tables/geometry/release_gate_10_regression.csv`.
- **Roman release 9, gate by gate:** the first evaluation, of 2026-12-15, reads PASS on GATE-01 to GATE-07, GATE-06 again as an accepted declared change of 3.5475 stops, and, for the rest, GATE-08 BLOCKED, GATE-09 FAIL, GATE-10 FAIL; GATE-09 fails with 4 of 5 named checks passing, telemetry_schema failing. The second evaluation, of 2026-12-17, was run on the published package without its rendering phase; it reads PASS on GATE-01 to GATE-04 and GATE-09, with 5 of 5 named checks passing, and records GATE-05 to GATE-08 and GATE-10 as unmeasured. It stands beside the first and replaces none of its readings. GATE-08 reads BLOCKED in both: the first names no appearance review of release 9, the review the second names is of release 8, and the read that may decide the gate has a floor of 1,024 samples.
- **GATE-10 on Roman release 9, not yet answered:** the record reads FAIL, and we report the gate as not yet answered: the first comparison could not pass an unchanged release. The first launches of release 9, compared with the stored reference views of release 8, read regression in 12, 3 and 12 of 12 views under the three Sun presets, and the confirmation launches, compared with release 8 rendered anew in the same job, in 4, 3 and 4. In that job the unchanged release 8, rendered anew, exceeded the registered limits of the stored reference in 10, 10 and 12 of 12 views, with no view identical; the launches of release 9 exceeded them in 10, 12 and 12. The stored reference views were rendered with the path tracer's cache on in 36 of 36 views and the check's frames with it off in 36 of 36 views; no record isolates that setting, and we do not state it as the cause. An analysis of the sealed label buffers, which is not itself a sealed record and so has no table here, finds the part labels of both release 9 launches equal to the reference on every pixel of all 36 views once the one registered change of labels is applied. The same record holds a reread under a registered accepted-change entry for 2 label classes, which reads the gate passed; its acceptance table reads FAIL for GATE-10, and the table is the reading of record. None of this shows that release 9 meets the criterion. An amended comparison is in preparation; it is not registered and has not been run. The launch counts are in `evidence/tables/geometry/roman_release_9_gate_10_launch_states.csv`.
- **Registered, not yet read:** the first question's test is registered and has not been read; its registration text, frozen before any frame of a sampled scene was read, is published as an edition in [evidence/registrations/Q1_REGISTRATION.md](evidence/registrations/Q1_REGISTRATION.md), with the floors and the breakdown by storage pool of its custody figure left out and marked, and its working paths shortened to file names. Two addenda were written the same day; the first is published beside it and the second as our summary, and each states that the frozen text is not edited and that no parameter of the first question changes. They recompute only the chance that storage custody, and not the count, decides the question. Its frame is the 47 single-damage Webb scenes in 4 families that the registered instrument can read, the sealed control scene set aside, and it claims that at least 43 of the 47 are sound, against a null of at least 5 unsound. Two count rules are registered, 28 scenes with 0 not resolved allowed and 38 scenes with 1 allowed, chosen between by 2 pilot scenes inside the frame; the level of that choice, taken least favourably, is 0.012080, under Holm's first step of 0.0125 for four questions, and `make verify` recomputes the frame, the seeded order, the rules and the level.

<table>
<tr>
<td width="50%" valign="top"><img src="media/images/twin_studio_jwst_visual_validation.png" alt="Twin Studio visual validation page: the reconstructed JWST outline against NASA's scene through a photograph's fitted camera"><br><sub>Twin Studio, Visual Validation: the reconstructed outline against NASA's scene through the photograph's fitted camera. Photographs by other parties are not shown in the copy.</sub></td>
<td width="50%" valign="top"><img src="media/images/twin_studio_jwst_reconstruction.png" alt="Twin Studio reconstruction page: NASA scene and automatic reconstruction split in one view"><br><sub>Twin Studio, Reconstruction: NASA's scene and the automatic reconstruction split in one view.</sub></td>
</tr>
</table>

## 4. The Benchmark

The benchmark renders the same views of each twin through three rendering paths, a rasterizer, RTX Real-Time 2.0 and RTX path tracing, and measures how far each departs from the path-traced reference and what each costs.

### 4.1 Does A Cheaper Rendering Path Carry The Same Signal?

Question 3 asks how geometry, illumination, sensor uncertainty and disturbances change learned inspection performance. Our part of it is the rendering path: learned performance is measured by the project's partner groups and is not reported here. We rendered 36 Webb views under 16 configurations and compared each with the path-traced reference at 128 samples per pixel. The 36 views are 12 camera poses under 3 Sun presets, so they are 12 poses each seen three times and not 36 independent samples. The difference is the mean absolute pixel difference over the whole frame, background included (the telescope covers 0.14 to 0.96 of a frame), in 8-bit levels, given as the median over the 36 views, beside the median structural similarity (SSIM); seconds are medians per delivered frame over the views whose exposure had not already settled (27 of 36 for the RTX paths, 36 for the rasterizer).

| Path | Median difference, SSIM | Seconds per frame |
|---|---|---|
| Rasterizer | 4.21 levels, 0.897 | 0.013 |
| RTX Real-Time 2.0 | 2.32 levels, 0.944 | 2.622 |
| Path traced, 4 samples | 0.77 levels, 0.977 | 0.807 |
| Path traced, 16 samples | 0.45 levels, 0.990 | 1.066 |
| Path traced, 64 samples | 0.21 levels, 0.997 | 2.712 |
| Path traced, 128 samples (reference) | 0.00 levels, 1.000 | 6.900 |

- **Labels, descriptive:** part labels do not depend on the Sun, so label agreement with the reference has one value for each camera pose (12 of 12 poses, for each path). On Webb the lowest pose reads 0.9995 for the rasterizer and 1.0000 for RTX Real-Time 2.0. On Roman the rasterizer's lowest pose reads 0.7555 and it is below 0.99 in 4 of 12 poses, in both of its lanes; RTX Real-Time 2.0 reads 1.0000 in all 12 poses.
- **Damage in six diagnostic views, descriptive:** six sites, 3 craters and 3 perforations, in one run. Each setting is judged in its own frames: the damage counts as detectable when the difference between that setting's damaged and healthy frames is at least 3 times its noise. That says the signal is above the detection threshold in that renderer's own frames; it does not say the signal equals the reference's. By that rule the reference and the 4, 16 and 64 sample path-traced settings are each above the threshold in 6 of 6 views, with signals of 0.82 to 1.16, 0.92 to 1.09 and 0.98 to 1.08 times the reference's. RTX Real-Time 2.0 in 4 of 6, with 1 of its 6 view pairs entirely black; the rasterizer in 3 of 6, with 3 of its 6 view pairs entirely black, and in its 3 views that are not black its signal is 0.15 to 4.31 times the reference's. A black pair means the path delivered no image of that view, healthy or damaged, which is a different failure from rendering the view without the damage.
- **Agreement with the path tracer on damage verdicts, gated:** the visibility run of section 5.1 fixed its rule before any frame: a path meets the damage signal for a family only when its verdict equals the path tracer's on every judged pair (site, camera, station and lighting). By that rule RTX Real-Time 2.0 meets it in 1 of 4 Webb families (tears) and in 3 of 3 Roman families; the rasterizer meets it in 1 of 4 Webb families (tears) and in 2 of 3 Roman families (not perforations). The counts behind it: on Webb perforations RTX Real-Time 2.0 agrees on 92 of 96 [0.90, 0.98], 3 missed, 1 additional, and the rasterizer on 81 of 96 [0.76, 0.90], 0 missed, 15 additional. On Webb craters the figures are 135 of 136 [0.96, 1.00], 0 missed, 1 additional and 132 of 136 [0.93, 0.99], 2 missed, 2 additional. On Roman perforations the rasterizer agrees on 38 of 44 [0.73, 0.94], 0 missed, 6 additional, and RTX Real-Time 2.0 on 44 of 44 [0.92, 1.00], 0 missed, 0 additional.
- **Edge position on a calibration fixture, descriptive:** each path renders a fixture of 90 flat synthetic targets placed in each release's scene; the targets are not telescope geometry. The figure is the largest edge-position error over the 90 targets, each edge read by the median across its band, against a bar of 0.5 px fixed in the protocol; a lane's floor is the largest difference between its 2 launches. A single maximum has no interval and no registered test behind it, so we report these as measurements with their setting and draw no recommendation from them. On the Webb scene, two runs of 2026-12-03: the path tracer reads 0.019 px and the rasterizer 0.222 px. The real-time modes depend on their setting and on settling. After 16 settling frames RTX Real-Time 2.0 at its default setting (lane `rt2`) reads 1.038 px, with a floor of its own of 0.395 px; the RTX Real-Time (Legacy) mode reads 0.970 px as the build ships it (`legacy`), 0.657 px with DLAA (`legacy_dlaa`) and 0.445 px with its reconstruction switches declared off (`legacy_unlimited_rr_off_aa0`). That last reading is under the bar by the median and reads 1.281 px by the mean, which the certificate reports beside it. On the Roman scene, one run of 2026-12-16: the path tracer reads 0.019 px, and after settling RTX Real-Time 2.0 reads 0.941 px (floor 0.095 px) and the Legacy mode 0.878 px. The Roman run has no row for the nvdiffrast rasterizer. First-frame and settled readings of every lane are in `evidence/tables/rendering/`.
- **Roman, descriptive:** over 36 Roman views, again 12 camera poses under 3 Sun presets, RTX Real-Time 2.0 differs from the reference by a mean of 1.77 levels (median 1.31). The rasterizer ran in two lanes on the same views. The result of record is the lane that keeps the normal-map inputs of the preview materials, which differs by a mean of 7.27 levels (median 4.47); the lane that drops those inputs differs by a mean of 6.66 levels (median 4.38).

The measured pattern is that fewer path-traced samples stay close to the reference at a fraction of its time, while the two non-path-traced paths depart further and miss or add damage detections. Whether those departures stay inside registered bars on the current releases is what a reading under the decision standard would decide, and no such reading exists yet.

![Rendering fidelity against cost](media/images/rendering_fidelity_against_cost.png)

*Distance from the path-traced reference against samples per pixel and against delivered seconds per frame, 36 Webb views (12 camera poses under 3 Sun presets). Numbers: `evidence/tables/rendering/`. None of the three presets is a Sun Webb flies: mirror_specular and grazing_relief are diagnostic stress lighting that Webb cannot fly, and the Sun of sunshield_backlit lights Webb at an attitude it cannot take ([results.md](docs/results.md#26-the-webb-lighting-preset-at-an-attitude-webb-cannot-take)).*

<table>
<tr>
<td width="50%" valign="top"><img src="media/images/roman_fidelity_against_cost.png" alt="Fidelity against cost on Roman: each renderer by its distance from the path-traced reference and its renderer seconds per view"><br><sub>Roman: each renderer placed by its distance from the path-traced reference and its renderer seconds per view, measured with two launches at once. An earlier record than the tables in <code>evidence/tables/rendering/</code>; its seconds are not the delivered seconds per frame of the table above, and <code>make verify</code> does not recompute it.</sub></td>
<td width="50%" valign="top"><img src="media/images/twin_studio_jwst_renderers.png" alt="Twin Studio three renderers page: per-part difference of each renderer from the path-traced reference"><br><sub>Twin Studio, Three Renderers: where on JWST each renderer differs from the path-traced reference, part by part.</sub></td>
</tr>
</table>

### 4.2 Cost And Fidelity

A card-hour is one graphics card held for one hour, the unit our report calls a GPU-hour; the rendering measurements ran on a 0.25 share of an NVIDIA RTX PRO 6000 class card. Cloud-equivalent cost prices a card-hour at the on-demand list price of a single-card cloud instance, US$ 3.36312 per card-hour. It is a price for comparison, not money spent.

| Path on Webb | Card-hours per 1,000 frames | Cloud-equivalent US$ per 1,000 frames |
|---|---|---|
| Rasterizer | 0.000904 | 0.003 |
| RTX Real-Time 2.0 | 0.182 | 0.612 |
| Path traced, 4 samples | 0.056 | 0.188 |
| Path traced, 16 samples | 0.074 | 0.249 |
| Path traced, 64 samples | 0.188 | 0.633 |
| Path traced, 128 samples (reference) | 0.479 | 1.612 |

- **Sealed count, 2026-09-08 to 2026-12-03:** from September 8 to the reading of the sealed count at 10:08 Pacific time on December 3, 2026, the scheduler jobs named by the project's experiment folders held 701.61 card-hours in 3,495 jobs, counting every job whatever its outcome. Workstation cards accounted for 372.12 card-hours and cloud cards for 329.49 card-hours in 360 jobs. Of the 372.12 workstation card-hours, 2.49 ran on the L4 and A2 cards and 369.63 on the two RTX PRO 6000 cards, the figure the capstone report gives (a sealed record of 2026-12-18 splits them by card; this repository carries no table of the split, and `make verify` does not recompute it).
- **Share behind results in force:** 106.77 card-hours in 439 jobs, 15.2 percent of the total. The remainder went to tests, superseded runs, runs that ended early and runs with no passed result, which we count and publish by class in `evidence/tables/compute/card_hours_by_class.csv`.
- **Equivalent at a list rate, not an invoice:** at the on-demand list price of a single-card cloud instance, US$ 3.36312 per card-hour, the counted cloud hours come to US$ 1,108.13, and the 701.61 card-hours priced at the same rate, the workstation hours as a cloud equivalent, come to US$ 2,359.60. These are costings of job time and not invoices.
- **The cost record, a different population:** the same sealed record carries a third figure, for a different population: the project's cost record of the cloud requests under which the cloud jobs were filed reads US$ 2,511.54 for 584.22 instance-hours in 723 jobs, and no provider invoice is stored with it. The 360 counted jobs fall under the same nine requests, but the two figures are measured differently: the cost record prices each job at the instance type that last held its node name and not at the type that ran the job, and for one request it holds fewer hours than the counted jobs held (94.17 against 139.44), so its total should not be divided by the counted hours. [docs/results.md](docs/results.md#81-cloud-cost-record-against-counted-work) sets the two populations side by side.
- **All provider charges, the figure of the capstone report:** the capstone report states US$ 12,084.41, every AWS charge from September 8 through December 18, 2026 (AWS Cost Explorer, unblended cost, all services, read on December 18, 2026). It is not from a sealed record and has no table here, it covers every service and not only the GPU instances, and no provider invoice is stored. Within that window the cost record of the cloud GPU requests archived by December 3 reads US$ 2,511.54, and the counted cloud hours come to US$ 1,108.13 at list rate.
- **Not in the sealed count, and not from a sealed record:** the sealed count does not cover the rest of December 3. From its reading to midnight, scheduler accounting shows a further 52.45 cloud card-hours in 53 jobs, with 22 cloud cards held at once at 15:34, and 6.72 workstation card-hours for the users who ran this study's jobs. From December 4 through December 16 it shows 227.34 workstation card-hours for those users, of which 174.31 were tied to code submissions of this study, and no cloud card-hours. These two later readings come from our working read of the scheduler's accounting on December 17 and not from a sealed record; they follow a different population rule and are not added to the 701.61. They have no table here and are not among the values `make verify` recomputes.

![Compute by study](media/images/compute_by_study.png)

*Card-hours of every job of the research, by study and by what became of the job.*

## 5. The Inspector And Damage

A simulated inspection vehicle carries the cameras and lamps through which every inspection frame is taken. Damage is authored on the twins from impact and tear models, and each damage site is rendered beside its healthy twin.

<p align="center"><img src="media/images/inspector_release_6_2_three_quarter.png" alt="The inspection vehicle, release 6.2, from three-quarters ahead" width="420"></p>

*The inspection vehicle, release 6.2, from three-quarters ahead: the bus with its camera block between two arms that carry the solar wings, the floodlights and the thrusters. A render of the vehicle model, not hardware. It is a presentation view: path traced at 1024 samples per pixel through a presentation camera placed outside the vehicle, since the vehicle cannot image itself, and under presentation lighting, not mission lighting. Cropped from the 3840 by 2160 frame and reduced for the page; the crop box and the frame's digest are in `media/PROVENANCE.csv`.*

<table>
<tr>
<td width="50%" valign="top"><img src="media/images/inspector_release_6_2_front.png" alt="The inspection vehicle, release 6.2, from the front"><br><sub>Release 6.2 from the front: the telephoto, navigation, multispectral and thermal cameras, the four camera-block spotlights and the four arm floodlights. A presentation view, not an instrument frame.</sub></td>
<td width="50%" valign="top"><img src="media/images/inspector_release_6_2_camera_block.png" alt="The camera block of the inspection vehicle, release 6.2"><br><sub>The camera block of release 6.2: the telephoto, navigation, multispectral and thermal cameras and the four spotlights. A presentation view, not an instrument frame.</sub></td>
</tr>
</table>

![The edge of the Webb twin's primary mirror through the inspection vehicle's telephoto camera](media/images/hero_webb_primary_mirror_telephoto_camera.png)

*Webb's primary mirror through the inspection vehicle's port telephoto camera from its keep-out station: the edges of three gold segments beside the stray-light baffle and a secondary-mirror support strut, lit by the vehicle's eight lamps. No telescope part in the frame is directly sunlit. A third of the light on the gold (0.33) is sunlight reflected off the inspection vehicle, as hiding the vehicle showed from the same station through its navigation camera; the Sun is that of the preset sunshield_backlit, which lights Webb at an attitude it cannot take (inside the field of regard's elongation, outside its allowed roll) and is corrected in release 7.1, published on 2026-12-17 ([results.md](docs/results.md#26-the-webb-lighting-preset-at-an-attitude-webb-cannot-take)). The floodlights give 0.66 of the light on the gold and the spotlights 0.01. Webb scene, release 7, with vehicle release 4; path traced at 1,024 samples per pixel, denoiser on, one exposure. A simulated frame, not a photograph. Source record and digests: `media/PROVENANCE.csv`.*

<p align="center"><img src="media/images/jwst_crater_navigation_camera.jpg" alt="A mirror crater on the JWST twin through the inspector port navigation camera under mirror glint" width="960"></p>

*JWST, mirror crater site A0010, 4.95 mm across: the port navigation camera at 14.8 m from the site under mirror glint, exposure 11.89 ms, the inspector's lights off. A frame through the camera, reduced for the page, recorded in Twin Studio's copy; the crater is authored, not observed damage.*

### 5.1 What Can The Inspector See?

Question 2 asks what an inspector with the declared sensors could observe from a given distance, direction, exposure and time. We rendered each damage site and its healthy twin through the vehicle's navigation and telephoto cameras with the path tracer, from a close station (21.6 to 21.7 m) and a survey station (35.9 to 45.8 m on Webb, 30.4 to 35.4 m on Roman). The population rule, the stations and the detection rule were fixed before any frame, and the rates were declared findings rather than pass conditions. The run is dated 2026-12-03 and its protocol names Webb damage release 5 on Webb scene release 6, sealed Roman damage records on Roman scene release 7, and vehicle release 4, all earlier than the releases counted in section 2. Counts are sites detected by either camera, excluding the sites the manifest marks as controls.

| Damage family | Close station | Survey station |
|---|---|---|
| Webb micrometeoroid crater | 13 of 13 [0.77, 1.00] | 13 of 13 [0.77, 1.00] |
| Webb film perforation | 3 of 24 [0.04, 0.31] | 0 of 24 [0.00, 0.14] |
| Webb membrane or panel tear | 0 of 12 [0.00, 0.24] | 0 of 12 [0.00, 0.24] |
| Webb blanket loss | 4 of 6 [0.30, 0.90] | 1 of 6 [0.03, 0.56] |
| Roman micrometeoroid crater | 7 of 7 [0.65, 1.00] | 7 of 7 [0.65, 1.00] |
| Roman film perforation | 0 of 11 [0.00, 0.26] | 0 of 11 [0.00, 0.26] |
| Roman blanket loss | 0 of 6 [0.00, 0.39] | 0 of 6 [0.00, 0.39] |

- **Reading, descriptive:** craters on the mirrors were seen at every site and both stations. Most perforations, every tear and every Roman blanket opening were not seen by the visible cameras at these stations. This is a limit of the declared sensors at these ranges, and we report it as measured.
- **Telephoto against navigation camera, retrospective:** on the 13 Webb craters at the close station the cameras split as both 1, telephoto only 12, navigation only 0. An exact McNemar test gives p = 0.000488, Holm-adjusted 0.0068 over the 14 family, telescope and station comparisons. On the 7 Roman craters the split is both 0, telephoto only 7, navigation only 0, with p = 0.015625, Holm-adjusted 0.1875. This comparison was not registered before the run and is exploratory.
- **Multispectral re-score, descriptive:** a later record, dated 2026-12-09, scores 17 Webb sites (9 perforations, 3 tears, 5 craters) across the vehicle's instrument channels and carries two scoring rules. Under the rule of its protocol section 5, the best channel sees perforations at 7 of 9 (visible channels alone 5), tears at 3 of 3 (visible channels alone 0) and craters at 0 of 5 (visible channels alone 0). Under the amended rule of its section 11 the crater count is 5 of 5 (visible channels alone 5) and perforations 7 of 9 (visible channels alone 6). Under the amended rule, at the survey station the counts fall to 3 of 9 perforations and 0 of 5 craters. Healthy control pairs read positive in 0 of 56 cases. Because the crater count depends on which rule is applied, we do not draw a conclusion on craters from this record. The capstone report's count of all five crater sites is the count under the amended local-contrast rule.
- **Long-wave infrared, descriptive:** in an earlier record, dated 2026-11-13, the vehicle's thermal cameras read tears as observable in 12 of 12 camera and range rows, perforation spray in 6 of 18, mirror craters in 0 of 30 and blanket damage in 0 of 36.

![A crater, a perforation and a tear on Webb](media/images/webb_damage_gallery.png)

*A crater, a perforation and a tear on Webb, each in a magnified diagnostic view: healthy, damaged and the difference. Diagnostic views are closer than any inspection station and are not what the inspector sees. The crater row is lit by the Sun preset mirror_specular, a diagnostic stress lighting that Webb cannot fly, and the perforation and tear rows by the preset sunshield_backlit, whose Sun lights Webb at an attitude it cannot take ([results.md](docs/results.md#26-the-webb-lighting-preset-at-an-attitude-webb-cannot-take)).*

<table>
<tr>
<td width="50%" valign="top"><img src="media/images/webb_damage_sites_overview.png" alt="Every damage site of the combined Webb damage scene on a whole-observatory view"><br><sub>Every damage site of the combined Webb damage scene on a whole-observatory view, under the Sun preset mirror_specular, a diagnostic stress lighting that Webb cannot fly.</sub></td>
<td width="50%" valign="top"><img src="media/images/roman_damage_gallery.png" alt="One damage of each drawn family on Roman: healthy, damaged and difference"><br><sub>One damage of each drawn family on Roman: healthy, damaged and difference, in diagnostic views under lighting Roman cannot fly (9.2).</sub></td>
</tr>
</table>

<table>
<tr>
<td width="50%" valign="top"><img src="media/images/twin_studio_jwst_damage.png" alt="Twin Studio detection by distance: inspector poses joined to damage sites"><br><sub>Twin Studio, Detection By Distance: inspector poses joined to the damage sites they see, with the per-camera strip.</sub></td>
<td width="50%" valign="top"><img src="media/images/twin_studio_jwst_tour_inspection.png" alt="Twin Studio guided tour slide of the inspector approach to a mirror crater"><br><sub>Twin Studio, Guided Tour: the inspector's approach film to a mirror crater, first frame.</sub></td>
</tr>
</table>

## 6. Thermal

Each twin carries a modelled surface-temperature state for its thermal cameras and its damage models. Its size and range are given in 2.4. These are modelled temperatures, not measurements, and the Webb state is solved on release 7, whose solar array carries the defect stated in 9.2.

<table>
<tr>
<td width="50%" valign="top"><img src="media/images/webb_surface_temperature.png" alt="Modelled surface temperature of the Webb twin, Sun side from below"><br><sub>Webb, Sun side from below: modelled steady state from our radiative model, not flight telemetry. Solved on release 7, whose solar array carries the defect stated in 9.2.</sub></td>
<td width="50%" valign="top"><img src="media/images/roman_surface_temperature.png" alt="Modelled surface temperature of the Roman twin, Sun side"><br><sub>Roman, Sun side: modelled steady state from our radiative model, not flight telemetry.</sub></td>
</tr>
</table>

<p align="center"><img src="media/images/twin_studio_jwst_thermal.png" alt="Twin Studio thermal and anomaly page: JWST temperature map beside a magnified damage-site view" width="960"></p>

*Twin Studio, Thermal & Anomaly: the temperature map of JWST beside a magnified view of a damage site.*

## 7. Twin Studio

Twin Studio is the project's application: a web service and browser client that serves the twins, the evidence tables and the figures, and lets a reader follow a figure back to the sealed record and digest behind it. A recorded copy of it is in [twin-studio/](twin-studio/README.md): the application's client with a recording of its read-only answers, which opens on the reader's own computer with `python3 serve.py` and reaches no other machine. The copy starts no experiment and no live scene, and `make verify-copy` checks every file of it against its list and against the digest recorded with each answer.

```
cd twin-studio
python3 serve.py
```

<p align="center"><img src="media/images/twin_studio_jwst_overview.png" alt="Twin Studio overview page: the research question and a path-traced render of JWST release 7.1"></p>

*Overview: the research question and the path-traced render of JWST release 7.1, with the renderer rows under it. At this window width the renderer rows overlap the grey source line of the caption, a layout fault of the application that the copy shows as well.*

<table>
<tr>
<td width="33%" valign="top"><img src="media/images/twin_studio_jwst_digital_twin.png" alt="Twin Studio digital twin overview for JWST"><br><sub>Digital Twin Overview, JWST: NASA's scene, the first reconstruction and the latest release.</sub></td>
<td width="33%" valign="top"><img src="media/images/twin_studio_roman_digital_twin.png" alt="Twin Studio digital twin overview for Roman"><br><sub>Digital Twin Overview, Roman: the same three panels.</sub></td>
<td width="33%" valign="top"><img src="media/images/twin_studio_jwst_geometry.png" alt="Twin Studio source, geometry and materials page with numbered parts"><br><sub>Source, Geometry & Materials: the Sun side of JWST with numbered parts.</sub></td>
</tr>
<tr>
<td width="33%" valign="top"><img src="media/images/twin_studio_jwst_materials.png" alt="Twin Studio materials table and OpenUSD layer stack"><br><sub>Materials used and the OpenUSD layer stack of the scene.</sub></td>
<td width="33%" valign="top"><img src="media/images/twin_studio_jwst_inspector.png" alt="Twin Studio inspector microsatellite page"><br><sub>Inspector Microsatellite: front and rear with numbered sensors and lights.</sub></td>
<td width="33%" valign="top"><img src="media/images/twin_studio_jwst_findings.png" alt="Twin Studio findings and conclusions verdict matrix"><br><sub>Findings & Conclusions: the matrix of hypotheses and research questions.</sub></td>
</tr>
<tr>
<td width="33%" valign="top"><img src="media/images/twin_studio_jwst_versus_roman.png" alt="Twin Studio JWST and Roman side by side"><br><sub>JWST x Roman: both telescopes, films at their first frame.</sub></td>
<td width="33%" valign="top"><img src="media/images/twin_studio_jwst_digital_twin_full.png" alt="Twin Studio digital twin overview, whole page"><br><sub>Digital Twin Overview, the whole page: hero panels, project statement and section list.</sub></td>
<td width="33%" valign="top"><img src="media/images/twin_studio_jwst_geometry_full.png" alt="Twin Studio geometry page, whole page with three labelled renders"><br><sub>Source, Geometry & Materials, the whole page: three labelled renders of JWST.</sub></td>
</tr>
</table>

*Screenshots of the recorded copy in `twin-studio/` as a reader opens it, at 1920 by 1080, reduced for the page. Pictures on each page carry their own release in their captions. More screenshots appear in sections 3 to 6.*

## 8. The NVIDIA Stack

Both twins are OpenUSD scenes that open in NVIDIA Isaac Sim, and the benchmark of section 4 measures the NVIDIA RTX renderer in two modes, RTX path tracing as the reference and RTX Real-Time 2.0, beside the nvdiffrast rasterizer. Appendix C of the [capstone report](docs/final-report.pdf) (Table 10) lists the rest of the software the work used. The pictures below are captures of the Isaac Sim 6.1 window with the current releases of both twins, Webb 7.1 and Roman 9.1, open.

### 8.1 The Twins In Isaac Sim

<p align="center"><img src="media/images/isaac_sim_jwst_7_1_rtx_realtime.png" alt="Isaac Sim window with the JWST twin, release 7.1, in the RTX Real-Time 2.0 viewport and the Stage panel"></p>

*The JWST twin, release 7.1, in the Isaac Sim 6.1 viewport, renderer RTX Real-Time 2.0, with the Stage panel showing its component hierarchy. Under the scene's own published Sun and star dome at a fixed exposure, at which the primary mirror reads dim.*

<table>
<tr>
<td width="50%" valign="top"><img src="media/images/isaac_sim_jwst_7_1_stage_hierarchy.png" alt="Isaac Sim Stage panel with the JWST sunshield layers and primary mirror segments selected and outlined"><br><sub>JWST 7.1, RTX Real-Time 2.0: the five sunshield layers and the 18 primary-mirror segments selected in the Stage panel and outlined on the twin.</sub></td>
<td width="50%" valign="top"><img src="media/images/isaac_sim_jwst_7_1_semantics.png" alt="Isaac Sim Semantics Schema Editor listing the primary_mirror_segment class label of the JWST segments"><br><sub>JWST 7.1, RTX Real-Time 2.0: the Semantics Schema Editor listing each segment's class label, primary_mirror_segment.</sub></td>
</tr>
<tr>
<td width="50%" valign="top"><img src="media/images/isaac_sim_jwst_7_1_path_traced.png" alt="Isaac Sim window with the JWST twin path traced and the Render Settings panel"><br><sub>JWST 7.1, RTX Interactive (Path Tracing), with the Render Settings panel.</sub></td>
<td width="50%" valign="top"><img src="media/images/isaac_sim_roman_9_1_rtx_realtime.png" alt="Isaac Sim window with the Roman twin, release 9.1, on its sunlit side"><br><sub>Roman 9.1 on its sunlit side, RTX Real-Time 2.0, with the Stage panel showing its hierarchy.</sub></td>
</tr>
<tr>
<td width="50%" valign="top"><img src="media/images/isaac_sim_roman_9_1_stage_hierarchy.png" alt="Isaac Sim Stage panel with Roman sun shield panels, antenna parts and instruments selected"><br><sub>Roman 9.1, RTX Real-Time 2.0: the six solar-array sun-shield panels, the four high-gain antenna parts and the instruments selected and outlined.</sub></td>
<td width="50%" valign="top"><img src="media/images/isaac_sim_roman_9_1_semantics.png" alt="Isaac Sim Semantics Schema Editor listing class labels of Roman instruments and antenna"><br><sub>Roman 9.1, RTX Real-Time 2.0: Wide Field Instrument, Coronagraph and an antenna part with their class labels in the Semantics Schema Editor.</sub></td>
</tr>
<tr>
<td width="50%" valign="top"><img src="media/images/isaac_sim_roman_9_1_path_traced.png" alt="Isaac Sim window with the Roman twin path traced and the Render Settings panel"><br><sub>Roman 9.1, RTX Interactive (Path Tracing), with the Render Settings panel.</sub></td>
</tr>
</table>

*Captures of the application window, reduced for the page; free viewport cameras under each scene's own lights at a fixed exposure, not inspection frames, and kept as a record of the twins in the application rather than as presentation pictures. The renderer of each is the mode the application reported when it was captured; settings and digests are in `media/PROVENANCE.csv`.*

### 8.2 Live Twins

<table>
<tr>
<td width="33%" valign="top"><img src="media/images/live_frame_jwst_release_6.jpg" alt="A frame of the JWST live twin as it streams to the page"><br><sub>JWST inspection scene, release 6, obliquely from above the primary mirror at the scene's recorded lighting. The panel alone beyond the sunshield's aft end is the trim-flap panel release 6 places apart, as NASA's model does.</sub></td>
<td width="33%" valign="top"><img src="media/images/live_frame_roman_release_7.jpg" alt="A frame of the Roman live twin as it streams to the page"><br><sub>Roman inspection scene, release 7: solar array sun shield, blanketed barrel and high-gain antenna, the sun dimmed four stops and the inspection light on.</sub></td>
<td width="33%" valign="top"><img src="media/images/live_frame_inspector_release_4.jpg" alt="A frame of the inspector live twin as it streams to the page"><br><sub>Inspector microsatellite, release 4, front three-quarter view with its inspection light on.</sub></td>
</tr>
</table>

*Frames of the live twins as they stream to Twin Studio's live view at 1920 by 1080, from earlier releases (JWST 6, Roman 7, inspector 4; current: JWST 7.1, Roman 9.1, inspector 6.2). The recorded copy has no live scene.*

## 9. Results

Sections 3, 4 and 5 report the measurements on the first three questions: how far the twins were checked (3.1), what the inspector can see (5.1) and whether a cheaper rendering path carries the same signal (4.1). This section gives the fourth question and what is not yet decided.

### 9.1 Can Another Team Bring Its Own Spacecraft?

Question 4 asks whether another team can reconstruct the assets and replace the telescope through documented configuration, then reproduce the benchmark.

- **Second target through the same pipeline, descriptive:** Roman was built through the same target adapter as Webb, and both compose with the vehicle in the mission scene, which passes 130 of 130 composition checks.
- **Replay, descriptive:** a recorded pass replays on release 7 of the mission scene, the release before the current one, over 24 frames, largest pose gap 1.1e-14 m. The replay has not been run on release 8.
- **Time and frames, descriptive:** spacecraft-to-Sun vectors from our frame reference are compared with an independent computation at 46 epochs, largest Sun-direction difference 0.00020 degrees. Where the ephemeris was reconstructed the table reads 35 epochs, largest position difference 37.0 m; where it was a prediction at retrieval it reads 11 epochs, largest position difference 658,178.8 m.
- **Not yet shown:** no team outside the project has run the adapter on its own spacecraft. That run is what would answer this question. The adapter, its schema and a worked configuration for a third spacecraft are in `pipeline/adapter/`.

### 9.2 What Is Not Yet Decided

- **No registered verdict:** none of the four questions, and so not the hypothesis, has a verdict under the decision standard. The first question's test is registered and not yet read (3.1).
- **Roman release 9:** it has not passed its release check; 3.1 gives what each of its two sealed evaluations reads. On its calibration fixture RTX Real-Time 2.0 reads an edge error above the bar; 4.1 gives the reading with its setting.
- **Correspondence to the hardware:** the comparison with photographs did not pass (3.1), and on Roman no reference dimension was free to fail. The dimensional evidence that could have failed is two Webb mirror rows.
- **Source of the Webb release:** the publication record of Webb release 7 gives the commit its reproduction entry names as unmerged, so the source of Webb release 7 is not on the project's main line; that of Roman release 9 reads on_main.
- **Visible-light limits:** most perforations and all tears were not detected by the visible cameras at the stations tested; the thermal and multispectral readings come from records on earlier releases and from a scoring rule that changed.
- **Known defect in the Webb solar array:** in the published Webb scene, 2 of 5 solar array panels (Panel_002, Panel_003) carry the silver film material on their Sun-side faces and the cell material on their edge faces, so cells face the Sun on 7.22 of 12.03 m2. The assignment came with the source geometry: in the model file NASA distributes, 2 of 5 panel meshes carry the cells material on 40 triangles across the panel's thickness, and our build binds each face group's material by the source's material name. It affects the thermal state on the array: the Sun-side faces read 243.3 to 243.6 K on the 2 film-faced panels against 368.1 to 370.0 K on the 3 cell-faced panels, and the Sun-side faces carry the array's electrical draw on 3 of 5 panels. It also affects any picture of the array's Sun side. None of the ten gate statements compares a face group's material with the side it faces, so the gates read PASS on this release with the defect present. No drawn damage site of the Webb damage release lies on the array (0 of 136), and 47 of 47 scenes of the registered test are scenes of that release, so no site that test reads is on the array; the array's part label is authored on each panel, not on its faces, so the labels are unaffected. The thermal state and release 8 of the mission scene are built on this Webb release and carry the defect. A corrected scene is being built; until it is published, the array's Sun side and its temperatures carry this defect.
- **Webb lighting at an attitude Webb cannot take:** in the published Webb releases v1_1 to v7 the Sun of the preset sunshield_backlit lies 133.97 degrees from the boresight, inside the 85 to 135 degree field of regard STScI gives for Webb, but at a roll of -26.87 degrees, far outside the roll flexibility STScI gives, about ±7 degrees near 135 degrees, so the preset lights Webb at an attitude Webb cannot take; on release 7 it directly sunlights 1.410 m2 of telescope-side parts that Webb's allowed attitudes keep in shadow. The presets mirror_specular and grazing_relief are diagnostic stress lighting that Webb cannot fly. The Webb rendering-path views, the release gates' Webb renders and the Webb damage frames compared across renderers and bands were made under these three presets, and the telephoto frame of section 5 is under sunshield_backlit, with no telescope part directly sunlit but a third of the light on its gold reflected off the sunlit inspection vehicle. The correction moves the preset's Sun to an attitude Webb can take in release 7.1, published on 2026-12-17 ([results.md](docs/results.md#26-the-webb-lighting-preset-at-an-attitude-webb-cannot-take), which lists both STScI pages).
- **Roman lighting outside the field of regard:** in published Roman release 9 the Sun of the preset sunshield_backlit lies 49.07 degrees from the boresight, under the 54 degree edge of Roman's field of regard, and directly sunlights 60.88 m2 outside the sun shield; 10 of the 12 validation renders of release 9 under it show this. The preset mirror_specular is a diagnostic stress lighting that Roman cannot fly. The correction moves the preset's Sun inside the field of regard in release 9.1, published on 2026-12-18 ([results.md](docs/results.md#27-the-roman-lighting-preset-outside-the-field-of-regard), which names the public source of Roman's field of regard).
- **Roman frame of the mission scene:** release 8 of the mission scene keeps the Roman frame that its earlier releases pin. That frame was fitted on earlier Roman releases, and no sealed record refits it on release 9, which carries a registered change of part labels. A rerun of the fit exists only as an analysis that is not a sealed record, so we print no figure from it; we state the pinned frame as a limit of the published mission scene on Roman.
- **Retrospective comparisons:** the camera comparison in 5.1 is exploratory.
- **Scope:** all results are for two telescopes in simulation. Performance on another spacecraft has to be measured on that spacecraft.

## 10. Reproduce It

- **Level 1, verify the statistics on a laptop:** `make verify` recomputes every number on this page from the tables in `evidence/`, checks each table against its recorded SHA-256, and fails on any mismatch. `make selfcheck` compares the published decision statistics with an independent computation and checks the target layers against the adapter schema. Both need Python 3.11 and the packages pinned in `requirements.txt`: numpy and pandas for `make verify`, and PyYAML, with which `make selfcheck` reads the target layers. Both commands run in the public continuous-integration definitions for GitHub and GitLab.
- **Level 2, trace a figure to its record:** every table row in `evidence/MANIFEST.csv` and every picture row in `media/PROVENANCE.csv` names the sealed record or published release it came from, the file inside it and its SHA-256. The records and releases are the authors' and are not in this repository; a name is the handle with which to request one, and the digest is what its holder must find. The executed notebooks in `notebooks/` are retained runs of the stages that write these tables; several were executed before the run a table is cited from, and `notebooks/README.md` gives each notebook's execution date so the two are not confused. Twin Studio offers the same trace interactively; see section 7.
- **Level 3, run the pipeline:** the full pipeline needs an NVIDIA RTX workstation with Omniverse Kit and Isaac Sim, plus the authored scenes, material libraries and the inspection vehicle model, which are not in this repository. We provide them on request for research use; write to the contact below. `pipeline/` holds the statistics, gates, adapter and stage scripts, and [docs/reproduction.md](docs/reproduction.md) says what each level needs and what it proves.

```
python -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
make verify
make selfcheck
```

## 11. Apply It To Your Spacecraft

A spacecraft enters the pipeline through one configuration layer, the target adapter, and the files it names: the source geometry, the reference dimensions with their public sources, the component taxonomy, the lighting presets, the camera rig and the orbit regime. The schema is `pipeline/adapter/target_adapter_schema_v1_3.yaml`. A worked configuration for the Neil Gehrels Swift Observatory, built from NASA's public model, is in `pipeline/adapter/example_target_swift/`; we publish it as an example of the interface and report no results for it here.

For your own vehicle the same pipeline returns the release gates on your geometry, damage visibility tables for your sensors and stations, and the cost and fidelity of each rendering path on your materials. The guide is [docs/bring-your-spacecraft.md](docs/bring-your-spacecraft.md). If you would like to try it on your spacecraft, write to Arthur Perotti at contact@arthurperotti.io.

## 12. Repository Layout

- **`evidence/`:** aggregate tables behind every number here, with `MANIFEST.csv` (source record, file and digests) and `claims.csv` (each cited value and the tables it comes from), and `registrations/`, the first question's registered test with its first addendum and our summary of the second.
- **`verify/`:** the script behind `make verify`.
- **`notebooks/`:** 12 executed proof sets, each as notebook, HTML and PDF with a manifest.
- **`pipeline/`:** curated source: decision statistics, validation gates, the target adapter and stage scripts.
- **`media/`:** pictures and one film, each with a sidecar and a provenance row.
- **`docs/`:** methodology, gates, the decision standard, the adapter guide, results, gallery, reproduction and the capstone report as a PDF.
- **`twin-studio/`:** a recorded copy of the application, with the list of its files and the script behind `make verify-copy`.

## 13. Team And Citation

### 13.1 Team

This was a team effort of six people. Roles are those of the project's role record.

- **Arthur Perotti:** project sponsor, team lead and administrator; delivery owner for scope, coordination, capacity and platform.
- **Michal Maciejewski:** physical scale, material properties, environment, frames and inspector physical specification.
- **Swapnil Daingade:** reconstruction, OpenUSD automation and target adapters.
- **Chenchen Shen:** semantic component labels, inspection regions and anomaly ground truth.
- **Seema Kavatkar:** validation specifications, assembly co-build, documentation, claim traceability and release coordination.
- **Sarthak Baral:** validation, packaging, render measurement and replay evidence.

### 13.2 Sponsor And Acknowledgments

This is an NVIDIA-sponsored capstone project. It is reported in a capstone report ([docs/final-report.pdf](docs/final-report.pdf)) in the field of Data Science and Artificial Intelligence for the degree of Master of Liberal Arts in Extension Studies, Harvard Extension School, December 2026.

We thank our capstone instructors for their guidance throughout the capstone and our technical mentor for technical guidance; the acknowledgments of the capstone report name them. We are grateful to NVIDIA for sponsoring this work and providing computing resources. We thank our colleagues who evaluated the spacecraft scenes in independent perception and inspection studies. We also acknowledge the teams at NASA and the Space Telescope Science Institute whose models, photographs, and engineering documentation provided the physical references for this research. We thank our families for their encouragement and support.

Third-party sources and their terms are listed in `NOTICE`.

### 13.3 Licence

`LICENSE` states which licence covers which part of this repository, and `LICENSES/` holds the full texts. Code is licensed separately from documentation and from scene-derived content (renders, figures and films). Third-party material keeps its own terms, listed in `NOTICE`. The authored scenes, the material libraries and the inspection vehicle model are not in this repository and are provided on request for research use.

### 13.4 Citation

Please cite the work through `CITATION.cff`. In text: Perotti, A., Maciejewski, M., Daingade, S., Shen, C., Kavatkar, S., and Baral, S. (2026). Digital Twin Asset Validation and Benchmark for Autonomous Spacecraft Inspection. Harvard Extension School.

The repository is mirrored at <https://github.com/arthurpmc05/Digital-Twin-Asset-Validation-and-Benchmark-for-Autonomous-Spacecraft-Inspection> and <https://gitlab.com/arthurpmc5/digital-twin-asset-validation-and-benchmark-for-autonomous-spacecraft-inspection>.

### 13.5 Contact

Arthur Perotti, contact@arthurperotti.io.
