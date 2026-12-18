# Methodology

This page states how the twins are built, checked, rendered and measured, and how a number reaches this repository. It describes method only. Measured values are in [results.md](results.md) and [results-values.md](results-values.md).

## Contents

- [1. Scope And Claim](#1-scope-and-claim)
- [2. From Public Geometry To A Twin](#2-from-public-geometry-to-a-twin)
- [3. Release Gates](#3-release-gates)
- [4. Damage And Thermal States](#4-damage-and-thermal-states)
- [5. The Inspection Vehicle](#5-the-inspection-vehicle)
- [6. Rendering Paths And Their Comparison](#6-rendering-paths-and-their-comparison)
- [7. Damage Visibility](#7-damage-visibility)
- [8. Records, Seals And Evidence](#8-records-seals-and-evidence)
- [9. Statistical Reading](#9-statistical-reading)
- [10. Limits](#10-limits)

## 1. Scope And Claim

We study inspection of a spacecraft by a small free-flying vehicle, in simulation. The hypothesis at our scope is that, on twins of Webb and Roman that have been through the release check of section 3, a rendering path cheaper than the path-traced reference delivers the reference's inspection-relevant signals within bars registered before the test, at a measured fraction of the reference's cost. Both outcomes are results: where the cheaper path stays inside the bars it can be used within the measured envelope, and where it does not, the finding is which conditions break it. Nothing here is a claim about flight hardware or about the real observatories.

## 2. From Public Geometry To A Twin

- **Sources:** each twin starts from a public NASA model of the spacecraft and from published dimensions, each recorded with its source address, the quoted sentence and the retrieval time. Material response is grounded on published optical constants, Sun direction on a public ephemeris service, the solar spectrum on a public reference spectrum and the star background on a public star map. `NOTICE` lists every source and its terms.
- **One configuration layer per spacecraft:** everything that differs between spacecraft (source geometry, component classes, published dimensions, mirror and membrane counts, materials, epoch, lighting presets, safety regions) is a value in that spacecraft's target layer. Shared code reads those values and never supplies one telescope's number as a default for another. The schema is `pipeline/adapter/target_adapter_schema_v1_3.yaml` and the guide is [bring-your-spacecraft.md](bring-your-spacecraft.md).
- **Reconstruction:** the pipeline converts the source geometry to OpenUSD, groups parts into labelled components by the layer's taxonomy, assigns materials, places the lighting presets, and authors the safety regions (keep-out, standoff, approach corridor, survey shell) as multiples of the measured bounding radius, so the regions follow the asset.
- **Where the build is fitted to a published figure:** the Webb build stretches the sunshield membranes to the published span and width, and the Roman build scales NASA's model, which is delivered in units of its own, by one factor fitted to five published figures. A reference dimension that the build was fitted to recovers an input and is not evidence of fidelity; [results.md](results.md#23-dimension-rows-fitted-and-rows-free-to-fail) says which rows those are and which were free to fail.
- **Model departures are disclosed:** where the public model departs from a published dimension, the row is kept, marked explained, scored against the model's own measurement and published with both values. Such a row cannot fail on the model's geometry; we report it as a disclosure. The largest is Roman's primary mirror, 2.1203 m at the fitted scale against 2.4 m published.

## 3. Release Gates

A scene release is judged by ten gates whose statements are fixed before the evaluation. They cover composition and the frozen scene contract, reference dimensions, the acceptance report, custody and provenance of the package, use by a consumer, render consistency against the previous certified package, the assembly animation, a material and appearance review, every separately owed check, and a regression against the golden set of the release it supersedes. A gate whose input is missing reads BLOCKED and never PASS. The statements and the verdicts we cite are in [validation-gates.md](validation-gates.md); the code is in `pipeline/gates/` and `pipeline/stages/release_regate_v1.py`.

- **What the gates judge:** a package against statements about itself and about the release before it. None compares the twin with the hardware.
- **A PASS and its basis:** the glare gate prints PASS when the glare response departs from the certified package beyond its tolerance and the package declares that change, and the regression gate prints PASS when its first comparison fails and a confirmation rendered in the same job does not. Both happened on the releases we report, and we print those readings with their basis and their counts.
- **Comparison with photographs:** a separate sealed run compares each twin's silhouette with photographs of the hardware against an overlap bar of 0.9. Its registered held-out view reads 0.784, so that comparison did not pass; [results.md](results.md#25-comparison-with-photographs-of-the-hardware) gives every view.

## 4. Damage And Thermal States

- **Damage is authored, not observed:** damage scenes are authored from impact and tear models as changes to a copy of the healthy scene, so every damaged frame has a healthy twin from the same camera and light. Each damage row carries its family, size, position and whether it was drawn.
- **Controls:** sites whose characteristic size is far below any camera's resolution are kept as negative controls. A control that reads as detected is a false detection.
- **Thermal states:** surface temperatures are computed per triangle from a radiative model for a set of cases and stored with the scene. They are modelled values and are labelled as such wherever they appear.

## 5. The Inspection Vehicle

The vehicle is a modelled microsatellite carrying two navigation cameras, two telephoto cameras, two thermal cameras, one thermal zoom camera and its own lamps. Camera intrinsics come from the vehicle release and are listed in `evidence/tables/built/inspector_cameras.csv`. Results that speak of what the inspector sees are taken through these cameras from stations outside the telescope's keep-out region, with the lamps on. Pictures from a free presentation camera are labelled as presentation views and are never used as evidence of visibility.

## 6. Rendering Paths And Their Comparison

- **Reference:** RTX path tracing on the release materials at the production frame size with 128 samples per pixel and the denoiser as released. The reference is rendered twice in separate launches, so every comparison is read beside the distance between two references.
- **Cheaper paths:** the same path tracer at 4, 16 and 64 samples per pixel; RTX Real-Time 2.0 after its settle frames at a still pose; and a rasterizer (nvdiffrast) on preview materials with normal maps kept.
- **Matched pairs:** a comparison holds the scene, pose, camera, lights, exposure and frame size fixed and changes only the rendering path.
- **Views:** the thirty-six views of a telescope are twelve camera poses under three Sun presets. They are not thirty-six independent samples. On Webb none of the three presets is a Sun Webb flies: mirror_specular and grazing_relief are diagnostic stress lighting that Webb cannot fly, and the Sun of sunshield_backlit lights Webb at an attitude it cannot take in releases v1_1 to v7, its roll outside the allowed roll ([results.md](results.md#26-the-webb-lighting-preset-at-an-attitude-webb-cannot-take)). On Roman, mirror_specular and sunshield_backlit are lighting Roman cannot fly, and the Sun of grazing_relief lies inside Roman's field of regard ([results.md](results.md#27-the-roman-lighting-preset-outside-the-field-of-regard)).
- **Fidelity:** per view, the mean absolute pixel difference in 8-bit levels and the structural similarity against the reference, summarised by the median and range over views; agreement of part labels where the path writes them.
- **Cost:** delivered seconds per frame from each capture report, peak device memory, card-hours per thousand frames from the scheduler's allocation, and the cloud-equivalent cost of those card-hours at the on-demand rate of the matching single-card instance. Timing medians are taken over the views whose exposure had not already settled, which is the subset the record's own summary uses; `make verify` checks that the two agree.
- **Calibration fixture:** each path also renders a fixture of flat square synthetic targets at several ranges, placed across the field of view with different sub-pixel phases, twice in separate launches. The measured position of every target edge is compared with its pinhole projection, and the certificate marks each lane PASS, FAIL or UNMEASURABLE against bars fixed in the protocol. The reported figure is a maximum over 90 targets in one run; we treat it as a description of that lane at that setting and not as a recommendation.
- **One knob at a time:** each sweep moves one setting from the production point. The tables carry no combination that was not rendered.

## 7. Damage Visibility

- **Population by rule:** the sites are every drawn damage of the damage release in force, merged where two rows describe the same physical damage. The rule is executed by a program that writes a frozen manifest with its digest before the first frame.
- **Conditions:** each site is rendered healthy and damaged through the navigation camera and the telephoto camera with the vehicle's lamps on, at a close station and at a survey station, both outside the keep-out region with a clear line to the site.
- **Detection rule:** the rule compares the projected footprint of the damage with a resolvable threshold of 2 pixels and the contrast of the footprint with a required fraction derived from the band that surrounds it. A site counts as detected at a station when it is observable through at least one of the two cameras under the lighting preset of its family.
- **Rates:** for each telescope, family and station we report detected sites over all non-control sites with the Wilson 95 percent interval. A site whose pair could not be scored stays in the denominator as not detected.
- **Agreement between paths:** a cheaper path meets the damage signal for a family only when its verdict equals the path tracer's on every judged pair of that family. Misses and additional detections are counted separately.
- **Every miss is explained from measurements:** footprint in pixels, contrast against the required fraction, the level of the surrounding band and which lights reach the site are recorded for each site the path tracer does not detect.

## 8. Records, Seals And Evidence

- **Runs are recorded whole:** each run writes its tables, frames, sidecars, settings and device memory-error counters into one folder. When the run is accepted, the folder is sealed: a manifest lists every file with its SHA-256 and the seal records the digest of the manifest.
- **Releases are published the same way:** a scene or data release is a folder with a publication manifest and its digest.
- **Evidence tables are copies with digests:** every table in `evidence/tables/` is taken from one file of one sealed record or published release. `evidence/MANIFEST.csv` names the record, the file, the file's SHA-256 as the record's manifest holds it, the digest of that manifest, and the transform applied. Most tables are copied byte for byte; the others keep a named subset of columns or are assembled from a release's own files, and each row says which.
- **Every cited value is recomputed:** `evidence/claims.csv` lists each value this repository cites, the tables it is computed from and the sentence that cites it. `make verify` recomputes each from the tables and fails on any difference.
- **What we do not publish:** raw records, full authored scenes and material libraries, and the vehicle's design files. The digests in the manifests let a holder of those materials confirm that a table here is the table of the record.

## 9. Statistical Reading

Sampled criteria are read by one implementation under a registered design: the test, the claim, the bar and the number of looks are fixed before the data are read, the p-value is exact, and the reading is one of supported, contradicted or not resolved. The standard is described in [statistical-decision-standard.md](statistical-decision-standard.md). Results that were not read under a registered design are labelled descriptive or retrospective wherever they appear.

## 10. Limits

- **Simulation only:** every result is for a modelled scene, modelled damage and modelled sensors.
- **Two telescopes:** behaviour on another spacecraft has to be measured on that spacecraft.
- **Pinhole cameras:** the visibility runs model no depth of field and no diffraction, and render each pair once.
- **Releases move:** several results were measured on releases earlier than the current one. Each result names the release it was measured on.
- **Correspondence to the hardware:** it rests on two Webb mirror dimensions that were free to fail and on a silhouette comparison with photographs that did not pass. No Roman dimension was free to fail. The twins are models built from NASA's public models, checked as stated, and are not validated copies of the observatories.
- **Authored damage:** detection rates describe the authored population, not the damage a real observatory carries.
