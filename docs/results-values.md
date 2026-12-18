# Every Recomputed Value

This page is generated from `evidence/claims.csv`. Each value is recomputed by `make verify` from the tables named beside it, under `evidence/tables/`; the groups of the registered test and of its addenda read the files under `evidence/registrations/`. The standing column says whether a pass rule existed before the run (gated), whether the comparison was chosen after the data existed (retrospective), or neither (descriptive). A value marked registered is a parameter of a test fixed before its data were read, and is not a result. No value here is a verdict on a research question.

## Contents

- [1. What Was Built](#1-what-was-built)
- [2. Reference Dimensions](#2-reference-dimensions)
- [3. Roman Reference Model](#3-roman-reference-model)
- [4. Release Gates](#4-release-gates)
- [5. Damage Visibility](#5-damage-visibility)
- [6. Agreement Of Rendering Paths On Damage Verdicts](#6-agreement-of-rendering-paths-on-damage-verdicts)
- [7. Multispectral Re-score](#7-multispectral-re-score)
- [8. Long-Wave Infrared](#8-long-wave-infrared)
- [9. Rendering Paths](#9-rendering-paths)
- [10. Edge Position On A Calibration Fixture](#10-edge-position-on-a-calibration-fixture)
- [11. Reuse](#11-reuse)
- [12. Compute And Cost](#12-compute-and-cost)
- [13. Registered Test Of The First Question](#13-registered-test-of-the-first-question)
- [14. Asset Validation Of The Current Roman Release](#14-asset-validation-of-the-current-roman-release)
- [15. The Webb Solar Array](#15-the-webb-solar-array)
- [16. Comparison With Photographs](#16-comparison-with-photographs)
- [17. Addenda To The Registration](#17-addenda-to-the-registration)

## 1. What Was Built

| Quantity | Value | Standing |
|---|---|---|
| `built.inspector.cameras` | 7 | descriptive |
| `built.inspector.navigation` | 2 x 16 mm, 2464 by 2056 pixels, 29.75 by 25.00 degrees | descriptive |
| `built.inspector.telephoto` | 2 x 150 mm, 2464 by 2056 pixels, 3.25 by 2.71 degrees | descriptive |
| `built.inspector.thermal` | 2 x 14 mm, 640 by 512 pixels, 30.68 by 24.75 degrees | descriptive |
| `built.inspector.thermal_zoom` | 1 x 72.8 mm, 640 by 512 pixels, 6.04 by 4.83 degrees | descriptive |
| `built.roman.acceptance` | 9 of 9 | descriptive |
| `built.roman.contract` | 25 of 25 | descriptive |
| `built.roman.damage_classes_drawn` | 3 | descriptive |
| `built.roman.damage_scenes` | 30 (26 single, 4 combined) | descriptive |
| `built.roman.damage_sites` | 102 of 120 | descriptive |
| `built.roman.files` | 493 | descriptive |
| `built.roman.gigabytes` | 3.15 | descriptive |
| `built.roman.prims` | 338 | descriptive |
| `built.roman.source_commit_state` | on_main | descriptive |
| `built.roman.thermal_cases` | 25 | descriptive |
| `built.roman.thermal_parts` | 52 | descriptive |
| `built.roman.thermal_range_k` | 50.0 to 509.2 | descriptive |
| `built.roman.thermal_scene` | roman_inspect_scene_v9.usda | descriptive |
| `built.roman.thermal_triangles` | 311,977 | descriptive |
| `built.webb.acceptance` | 9 of 9 | descriptive |
| `built.webb.contract` | 20 of 20 | descriptive |
| `built.webb.damage_classes_drawn` | 5 | descriptive |
| `built.webb.damage_scenes` | 58 (54 single, 4 combined) | descriptive |
| `built.webb.damage_sites` | 136 of 156 | descriptive |
| `built.webb.files` | 498 | descriptive |
| `built.webb.gigabytes` | 3.11 | descriptive |
| `built.webb.prims` | 5,568 | descriptive |
| `built.webb.source_commit_state` | unmerged | descriptive |
| `built.webb.thermal_cases` | 9 | descriptive |
| `built.webb.thermal_parts` | 1,600 | descriptive |
| `built.webb.thermal_range_k` | 19.0 to 510.8 | descriptive |
| `built.webb.thermal_scene` | jwst_inspect_scene_v7.usda | descriptive |
| `built.webb.thermal_triangles` | 492,930 | descriptive |

Tables: `damage/roman_damage_sites.csv`, `damage/webb_damage_sites.csv`, `built/inspector_cameras.csv`, `built/scene_releases.csv`, `built/thermal_states.csv`, `damage/roman_damage_scenes.csv`, `damage/webb_damage_scenes.csv`.

## 2. Reference Dimensions

| Quantity | Value | Standing |
|---|---|---|
| `geometry.roman.dimensions` | 4 of 4 | gated |
| `geometry.roman.explained` | 2 | gated |
| `geometry.roman.explained_rows` | primary_mirror_diameter_m 2.120 m against 2.4 m published; observatory_deployed_width_m 6.770 m against 4.4 m published | gated |
| `geometry.roman.ratio_range` | 1.0000 to 1.0368 | gated |
| `geometry.roman.row.high_gain_antenna_diameter_m` | 1.7626 m against 1.7 m published, 3.68 percent over; in the scale fit | gated |
| `geometry.roman.row.observatory_deployed_length_m` | 12.7000 m against 12.7 m published, 0.00 percent short; in the scale fit | gated |
| `geometry.roman.row.observatory_deployed_width_m` | 6.7700 m against 4.4 m published, 53.86 percent over; scored against 6.77 m, the model's own measurement | gated |
| `geometry.roman.row.primary_mirror_diameter_m` | 2.1203 m against 2.4 m published, 11.65 percent short; scored against 2.1203 m, the model's own measurement | gated |
| `geometry.roman.scale.figures_in_the_fit` | 5 of 6 | gated |
| `geometry.roman.scale.is_the_median_of_the_fitted_figures` | True | gated |
| `geometry.roman.scale.largest_residual_in_the_fit` | primary_mirror_diameter_m, 11.66 percent | gated |
| `geometry.roman.scale.one_scale_on_every_row` | 6 of 6 | gated |
| `geometry.roman.scale.row_with_no_residual` | observatory_deployed_length_m (1 of 6) | gated |
| `geometry.roman.standing.bracket` | 0 of 4 | gated |
| `geometry.roman.standing.free_to_fail` | 0 of 4 | gated |
| `geometry.roman.standing.in_the_scale_fit` | 2 of 4 (observatory_deployed_length_m, high_gain_antenna_diameter_m) | gated |
| `geometry.roman.standing.scored_against_the_models_own_measurement` | 2 of 4 (primary_mirror_diameter_m, observatory_deployed_width_m) | gated |
| `geometry.roman.standing.set_by_the_build` | 0 of 4 | gated |
| `geometry.tolerance_percent` | 5 | gated |
| `geometry.webb.dimensions` | 6 of 6 | gated |
| `geometry.webb.explained` | 1 | gated |
| `geometry.webb.explained_rows` | observatory_height_m 12.033 m against 8 m published | gated |
| `geometry.webb.ratio_range` | 0.9930 to 1.0000 | gated |
| `geometry.webb.row.observatory_height_m` | 12.0328 m against 8 m published, 50.41 percent over; scored against 12.0328 m, the model's own measurement | gated |
| `geometry.webb.row.primary_mirror_effective_diameter_m` | 6.5 m published lies between 6.0737 m and 6.5622 m; bracket 0.49 m wide | gated |
| `geometry.webb.row.primary_mirror_segment_flat_to_flat_m` | 1.3108 m against 1.32 m published, 0.70 percent short; free to fail | gated |
| `geometry.webb.row.primary_mirror_widest_point_m` | 6.5622 m against 6.6 m published, 0.57 percent short; free to fail | gated |
| `geometry.webb.row.sunshield_length_m` | 21.1974 m against 21.197 m published, 0.00 percent over; set by the build | gated |
| `geometry.webb.row.sunshield_width_m` | 14.1620 m against 14.162 m published, 0.00 percent over; set by the build | gated |
| `geometry.webb.standing.bracket` | 1 of 6 (primary_mirror_effective_diameter_m) | gated |
| `geometry.webb.standing.free_to_fail` | 2 of 6 (primary_mirror_widest_point_m, primary_mirror_segment_flat_to_flat_m) | gated |
| `geometry.webb.standing.in_the_scale_fit` | 0 of 6 | gated |
| `geometry.webb.standing.scored_against_the_models_own_measurement` | 1 of 6 (observatory_height_m) | gated |
| `geometry.webb.standing.set_by_the_build` | 2 of 6 (sunshield_length_m, sunshield_width_m) | gated |
| `geometry.webb.stretch_stated_in_the_reference_layer` | True | gated |
| `geometry.within_tolerance_follows_from_the_expected_value` | True | gated |

Tables: `../../pipeline/adapter/target_roman/reference_dimensions.yaml`, `../../pipeline/adapter/target_webb/reference_dimensions.yaml`, `../../pipeline/stages/release_regate_v1.py`, `geometry/reference_dimensions_roman.csv`, `geometry/roman_reference_model_scale.csv`, `../../pipeline/adapter/target_webb/reference_dimensions.yaml`, `../../pipeline/stages/release_regate_v1.py`, `geometry/reference_dimensions_roman.csv`, `geometry/reference_dimensions_webb.csv`, `geometry/roman_reference_model_scale.csv`.

## 3. Roman Reference Model

| Quantity | Value | Standing |
|---|---|---|
| `reference_model.roman.mirror` | 57.47 model units, 2.120 m at the adopted scale against 2.4 m published, -11.7 percent | descriptive |
| `reference_model.roman.mirror.card` | RCM-01 outside_tolerance, note: the scale anchor of the conversion; the aperture stop is 2.36 m per the technical repository | descriptive |
| `reference_model.roman.scale_m_per_unit` | 0.036893 | descriptive |
| `reference_model.roman.width` | 183.50 model units, 6.770 m at the adopted scale against 4.4 m published, +53.9 percent | descriptive |
| `reference_model.roman.width.card` | RCM-03 outside_tolerance, note: none | descriptive |

Tables: `geometry/roman_reference_model_discrepancy_cards.csv`, `geometry/roman_reference_model_scale.csv`.

## 4. Release Gates

| Quantity | Value | Standing |
|---|---|---|
| `gates.jwst_inspect_scene_v7.evaluations` | 3 | gated |
| `gates.jwst_inspect_scene_v7.gate_06` | shift 0.0739 to 0.0739 stops against a tolerance of 0.0020 stops in 3 evaluations; basis expected_change; verdict PASS | gated |
| `gates.jwst_inspect_scene_v7.gate_06.factor_in_the_ratio` | 1.05 to 1.05 | gated |
| `gates.jwst_inspect_scene_v7.gate_06.shift_over_tolerance` | 36.7 to 36.7 | gated |
| `gates.jwst_inspect_scene_v7.gate_08` | 15 of 15 reviewed layers identical to the release's in 3 evaluations; review green: True | gated |
| `gates.jwst_inspect_scene_v7.gate_10.2026-12-09.056b2c` | first comparison failed in 35 of 35 judged views (12, 12, 11); confirmation failed in 0 of 35; gate passed: True | gated |
| `gates.jwst_inspect_scene_v7.gate_10.2026-12-09.705d35` | first comparison failed in 35 of 35 judged views (12, 12, 11); confirmation failed in 0 of 35; gate passed: True | gated |
| `gates.jwst_inspect_scene_v7.gate_10.2026-12-09.823eb2` | first comparison failed in 35 of 35 judged views (12, 12, 11); confirmation failed in 0 of 35; gate passed: True | gated |
| `gates.jwst_inspect_scene_v7.not_passed` | none | gated |
| `gates.jwst_inspect_scene_v7.pass_bases` | 1 first comparison failed, not repeated on confirmation; 8 met as stated; 1 tolerance exceeded, accepted as a declared change | 1 first comparison failed, not repeated on confirmation; 8 met as stated; 1 tolerance exceeded, accepted as a declared change | 1 first comparison failed, not repeated on confirmation; 8 met as stated; 1 tolerance exceeded, accepted as a declared change | gated |
| `gates.jwst_inspect_scene_v7.passes` | 10 of 10, 10 of 10, 10 of 10 | gated |
| `gates.roman_inspect_scene_v8.evaluations` | 3 | gated |
| `gates.roman_inspect_scene_v8.gate_06` | shift 3.1986 to 3.1986 stops against a tolerance of 0.0020 stops in 3 evaluations; basis expected_change; verdict PASS | gated |
| `gates.roman_inspect_scene_v8.gate_06.factor_in_the_ratio` | 9.18 to 9.18 | gated |
| `gates.roman_inspect_scene_v8.gate_06.shift_over_tolerance` | 1588.7 to 1588.7 | gated |
| `gates.roman_inspect_scene_v8.gate_08` | 15 of 15 reviewed layers identical to the release's in 3 evaluations; review green: True | gated |
| `gates.roman_inspect_scene_v8.gate_10.2026-12-09.6cf81b` | first comparison failed in 32 of 32 judged views (10, 10, 12); confirmation failed in 0 of 32; gate passed: True | gated |
| `gates.roman_inspect_scene_v8.gate_10.2026-12-09.ad5337` | first comparison failed in 32 of 32 judged views (10, 10, 12); confirmation failed in 0 of 32; gate passed: True | gated |
| `gates.roman_inspect_scene_v8.gate_10.2026-12-09.b7be1b` | first comparison failed in 32 of 32 judged views (10, 10, 12); confirmation failed in 0 of 32; gate passed: True | gated |
| `gates.roman_inspect_scene_v8.not_passed` | none | gated |
| `gates.roman_inspect_scene_v8.pass_bases` | 1 first comparison failed, not repeated on confirmation; 8 met as stated; 1 tolerance exceeded, accepted as a declared change | 1 first comparison failed, not repeated on confirmation; 8 met as stated; 1 tolerance exceeded, accepted as a declared change | 1 first comparison failed, not repeated on confirmation; 8 met as stated; 1 tolerance exceeded, accepted as a declared change | gated |
| `gates.roman_inspect_scene_v8.passes` | 10 of 10, 10 of 10, 10 of 10 | gated |
| `gates.roman_inspect_scene_v9.evaluations` | 2 | gated |
| `gates.roman_inspect_scene_v9.evaluations_with_every_gate_at_pass` | 0 of 2 | gated |
| `gates.roman_inspect_scene_v9.first.date` | 2026-12-15 | gated |
| `gates.roman_inspect_scene_v9.first.named_checks` | 4 of 5 (telemetry_schema FAIL) | gated |
| `gates.roman_inspect_scene_v9.first.named_checks_follow_count_columns` | True | gated |
| `gates.roman_inspect_scene_v9.first.not_pass` | GATE-08 BLOCKED, GATE-09 FAIL, GATE-10 FAIL | gated |
| `gates.roman_inspect_scene_v9.first.package` | the package as built | gated |
| `gates.roman_inspect_scene_v9.first.pass` | GATE-01 to GATE-07 | gated |
| `gates.roman_inspect_scene_v9.first.rendering_phase` | run | gated |
| `gates.roman_inspect_scene_v9.first.unmeasured` | GATE-08 | gated |
| `gates.roman_inspect_scene_v9.gate_06` | shift 3.5475 to 3.5475 stops against a tolerance of 0.0020 stops in 1 evaluations; basis expected_change; verdict PASS | gated |
| `gates.roman_inspect_scene_v9.gate_06.factor_in_the_ratio` | 11.69 to 11.69 | gated |
| `gates.roman_inspect_scene_v9.gate_06.shift_over_tolerance` | 1762.0 to 1762.0 | gated |
| `gates.roman_inspect_scene_v9.gate_08_read_sample_floor` | 1,024 samples | gated |
| `gates.roman_inspect_scene_v9.gate_10.2026-12-15.cdce5c` | first comparison failed in 27 of 36 judged views (12, 3, 12); confirmation failed in 11 of 36; gate passed: False | gated |
| `gates.roman_inspect_scene_v9.gate_10_cache.evaluation` | 2026-12-15 | gated |
| `gates.roman_inspect_scene_v9.gate_10_cache.read_back_follows_accumulation` | True | gated |
| `gates.roman_inspect_scene_v9.gate_10_cache.reference` | on in 36 of 36 views | gated |
| `gates.roman_inspect_scene_v9.gate_10_cache.release` | off in 36 of 36 views | gated |
| `gates.roman_inspect_scene_v9.gate_10_cache.samples_per_pixel` | 128 | gated |
| `gates.roman_inspect_scene_v9.gate_10_launches.limits` | registered | gated |
| `gates.roman_inspect_scene_v9.gate_10_launches.release_first_launch.over_reference_limits` | 10, 12, 12 of 12 views; identical views 0, 0, 0 | gated |
| `gates.roman_inspect_scene_v9.gate_10_launches.release_rendered_again.over_reference_limits` | 10, 12, 12 of 12 views; identical views 0, 0, 0 | gated |
| `gates.roman_inspect_scene_v9.gate_10_launches.superseded_release_rendered_anew.over_reference_limits` | 10, 10, 12 of 12 views; identical views 0, 0, 0 | gated |
| `gates.roman_inspect_scene_v9.gate_10_regression.first_and_confirmation` | first 12, 3, 12; confirmation 4, 3, 4 of 12 views | gated |
| `gates.roman_inspect_scene_v9.gate_10_reread.acceptance_table_reads` | FAIL | gated |
| `gates.roman_inspect_scene_v9.gate_10_reread.accepted_label_classes` | 2 (optical_barrel, secondary_support_strut) | gated |
| `gates.roman_inspect_scene_v9.gate_10_reread.control` | high_gain_antenna: regression, failed, 0 other views failed | gated |
| `gates.roman_inspect_scene_v9.gate_10_reread.evaluation` | 2026-12-15 | gated |
| `gates.roman_inspect_scene_v9.gate_10_reread.presets` | grazing_relief unconfirmed; mirror_specular pass; sunshield_backlit unconfirmed | gated |
| `gates.roman_inspect_scene_v9.gate_10_reread.reading` | gate passed | gated |
| `gates.roman_inspect_scene_v9.gate_10_reread.scope` | holds; 11 of 11 views change in the accepted classes only | gated |
| `gates.roman_inspect_scene_v9.not_passed` | 2026-12-15: GATE-08 BLOCKED, GATE-09 FAIL, GATE-10 FAIL; 2026-12-17: GATE-05 BLOCKED, GATE-06 BLOCKED, GATE-07 BLOCKED, GATE-08 BLOCKED, GATE-10 BLOCKED | gated |
| `gates.roman_inspect_scene_v9.pass_bases` | 6 met as stated; 1 tolerance exceeded, accepted as a declared change | 5 met as stated | gated |
| `gates.roman_inspect_scene_v9.passes` | 7 of 10, 5 of 10 | gated |
| `gates.roman_inspect_scene_v9.scene_roots_evaluated` | 1 | gated |
| `gates.roman_inspect_scene_v9.second.date` | 2026-12-17 | gated |
| `gates.roman_inspect_scene_v9.second.named_checks` | 5 of 5 | gated |
| `gates.roman_inspect_scene_v9.second.named_checks_follow_count_columns` | True | gated |
| `gates.roman_inspect_scene_v9.second.not_pass` | GATE-05 BLOCKED, GATE-06 BLOCKED, GATE-07 BLOCKED, GATE-08 BLOCKED, GATE-10 BLOCKED | gated |
| `gates.roman_inspect_scene_v9.second.package` | the published package | gated |
| `gates.roman_inspect_scene_v9.second.pass` | GATE-01 to GATE-04 and GATE-09 | gated |
| `gates.roman_inspect_scene_v9.second.rendering_phase` | not run | gated |
| `gates.roman_inspect_scene_v9.second.unmeasured` | GATE-05 to GATE-08 and GATE-10 | gated |

Tables: `geometry/release_gates.csv`, `geometry/roman_release_9_evaluations.csv`, `geometry/roman_release_9_gate_10_reread_presets.csv`, `geometry/roman_release_9_named_checks.csv`, `geometry/release_gate_06_glare.csv`, `geometry/release_gate_08_review.csv`, `geometry/release_gate_10_regression.csv`, `geometry/release_gates.csv`, `geometry/roman_release_9_evaluations.csv`, `geometry/roman_release_9_gate_10_cache_setting.csv`, `geometry/roman_release_9_gate_10_launch_states.csv`, `geometry/roman_release_9_gate_10_reread.csv`.

## 5. Damage Visibility

| Quantity | Value | Standing |
|---|---|---|
| `visibility.camera_comparisons` | 14 | retrospective |
| `visibility.roman.blanket_loss.close` | 0 of 6 [0.00, 0.39] | descriptive |
| `visibility.roman.blanket_loss.close.cameras` | both 0, telephoto only 0, navigation only 0 | descriptive |
| `visibility.roman.blanket_loss.survey` | 0 of 6 [0.00, 0.39] | descriptive |
| `visibility.roman.blanket_loss.survey.cameras` | both 0, telephoto only 0, navigation only 0 | descriptive |
| `visibility.roman.close.range_m` | 21.6 to 21.7 | descriptive |
| `visibility.roman.film_perforation.close` | 0 of 11 [0.00, 0.26] | descriptive |
| `visibility.roman.film_perforation.close.cameras` | both 0, telephoto only 0, navigation only 0 | descriptive |
| `visibility.roman.film_perforation.survey` | 0 of 11 [0.00, 0.26] | descriptive |
| `visibility.roman.film_perforation.survey.cameras` | both 0, telephoto only 0, navigation only 0 | descriptive |
| `visibility.roman.micrometeoroid_crater.close` | 7 of 7 [0.65, 1.00] | descriptive |
| `visibility.roman.micrometeoroid_crater.close.cameras` | both 0, telephoto only 7, navigation only 0 | descriptive |
| `visibility.roman.micrometeoroid_crater.close.mcnemar` | p = 0.015625, Holm-adjusted 0.1875 | retrospective |
| `visibility.roman.micrometeoroid_crater.survey` | 7 of 7 [0.65, 1.00] | descriptive |
| `visibility.roman.micrometeoroid_crater.survey.cameras` | both 0, telephoto only 7, navigation only 0 | descriptive |
| `visibility.roman.micrometeoroid_crater.survey.mcnemar` | p = 0.015625, Holm-adjusted 0.1875 | retrospective |
| `visibility.roman.survey.range_m` | 30.4 to 35.4 | descriptive |
| `visibility.webb.blanket_loss.close` | 4 of 6 [0.30, 0.90] | descriptive |
| `visibility.webb.blanket_loss.close.cameras` | both 0, telephoto only 4, navigation only 0 | descriptive |
| `visibility.webb.blanket_loss.survey` | 1 of 6 [0.03, 0.56] | descriptive |
| `visibility.webb.blanket_loss.survey.cameras` | both 0, telephoto only 1, navigation only 0 | descriptive |
| `visibility.webb.close.range_m` | 21.6 to 21.7 | descriptive |
| `visibility.webb.film_perforation.close` | 3 of 24 [0.04, 0.31] | descriptive |
| `visibility.webb.film_perforation.close.cameras` | both 0, telephoto only 3, navigation only 0 | descriptive |
| `visibility.webb.film_perforation.survey` | 0 of 24 [0.00, 0.14] | descriptive |
| `visibility.webb.film_perforation.survey.cameras` | both 0, telephoto only 0, navigation only 0 | descriptive |
| `visibility.webb.membrane_or_panel_tear.close` | 0 of 12 [0.00, 0.24] | descriptive |
| `visibility.webb.membrane_or_panel_tear.close.cameras` | both 0, telephoto only 0, navigation only 0 | descriptive |
| `visibility.webb.membrane_or_panel_tear.survey` | 0 of 12 [0.00, 0.24] | descriptive |
| `visibility.webb.membrane_or_panel_tear.survey.cameras` | both 0, telephoto only 0, navigation only 0 | descriptive |
| `visibility.webb.micrometeoroid_crater.close` | 13 of 13 [0.77, 1.00] | descriptive |
| `visibility.webb.micrometeoroid_crater.close.cameras` | both 1, telephoto only 12, navigation only 0 | descriptive |
| `visibility.webb.micrometeoroid_crater.close.mcnemar` | p = 0.000488, Holm-adjusted 0.0068 | retrospective |
| `visibility.webb.micrometeoroid_crater.survey` | 13 of 13 [0.77, 1.00] | descriptive |
| `visibility.webb.micrometeoroid_crater.survey.cameras` | both 1, telephoto only 12, navigation only 0 | descriptive |
| `visibility.webb.micrometeoroid_crater.survey.mcnemar` | p = 0.000488, Holm-adjusted 0.0068 | retrospective |
| `visibility.webb.survey.range_m` | 35.9 to 45.8 | descriptive |

Tables: `damage/footprint_by_range.csv`, `damage/site_verdicts.csv`.

## 6. Agreement Of Rendering Paths On Damage Verdicts

| Quantity | Value | Standing |
|---|---|---|
| `agreement.roman.blanket_loss.raster` | 24 of 24 [0.86, 1.00], 0 missed, 0 additional | descriptive |
| `agreement.roman.blanket_loss.realtime` | 24 of 24 [0.86, 1.00], 0 missed, 0 additional | descriptive |
| `agreement.roman.film_perforation.raster` | 38 of 44 [0.73, 0.94], 0 missed, 6 additional | descriptive |
| `agreement.roman.film_perforation.realtime` | 44 of 44 [0.92, 1.00], 0 missed, 0 additional | descriptive |
| `agreement.roman.micrometeoroid_crater.raster` | 36 of 36 [0.90, 1.00], 0 missed, 0 additional | descriptive |
| `agreement.roman.micrometeoroid_crater.realtime` | 36 of 36 [0.90, 1.00], 0 missed, 0 additional | descriptive |
| `agreement.roman.raster.families_met` | 2 of 3 | gated |
| `agreement.roman.realtime.families_met` | 3 of 3 | gated |
| `agreement.rule_matches_pairs` | True | gated |
| `agreement.webb.blanket_loss.raster` | 23 of 24 [0.80, 0.99], 1 missed, 0 additional | descriptive |
| `agreement.webb.blanket_loss.realtime` | 23 of 24 [0.80, 0.99], 1 missed, 0 additional | descriptive |
| `agreement.webb.film_perforation.raster` | 81 of 96 [0.76, 0.90], 0 missed, 15 additional | descriptive |
| `agreement.webb.film_perforation.realtime` | 92 of 96 [0.90, 0.98], 3 missed, 1 additional | descriptive |
| `agreement.webb.membrane_or_panel_tear.raster` | 48 of 48 [0.93, 1.00], 0 missed, 0 additional | descriptive |
| `agreement.webb.membrane_or_panel_tear.realtime` | 48 of 48 [0.93, 1.00], 0 missed, 0 additional | descriptive |
| `agreement.webb.micrometeoroid_crater.raster` | 132 of 136 [0.93, 0.99], 2 missed, 2 additional | descriptive |
| `agreement.webb.micrometeoroid_crater.realtime` | 135 of 136 [0.96, 1.00], 0 missed, 1 additional | descriptive |
| `agreement.webb.raster.families_met` | 1 of 4 | gated |
| `agreement.webb.realtime.families_met` | 1 of 4 | gated |

Tables: `damage/renderer_agreement.csv`, `damage/renderer_pair_agreement.csv`.

## 7. Multispectral Re-score

| Quantity | Value | Standing |
|---|---|---|
| `multispectral.amended.film_perforation.close` | 7 of 9 | descriptive |
| `multispectral.amended.film_perforation.survey` | 3 of 9 | descriptive |
| `multispectral.amended.membrane_or_panel_tear.close` | 3 of 3 | descriptive |
| `multispectral.amended.membrane_or_panel_tear.survey` | 3 of 3 | descriptive |
| `multispectral.amended.micrometeoroid_crater.close` | 5 of 5 | descriptive |
| `multispectral.amended.micrometeoroid_crater.survey` | 0 of 5 | descriptive |
| `multispectral.controls` | 0 of 56 | descriptive |
| `multispectral.section_11.film_perforation` | 7 of 9 (visible channels alone 6) | descriptive |
| `multispectral.section_11.membrane_or_panel_tear` | 3 of 3 (visible channels alone 0) | descriptive |
| `multispectral.section_11.micrometeoroid_crater` | 5 of 5 (visible channels alone 5) | descriptive |
| `multispectral.section_5.film_perforation` | 7 of 9 (visible channels alone 5) | descriptive |
| `multispectral.section_5.membrane_or_panel_tear` | 3 of 3 (visible channels alone 0) | descriptive |
| `multispectral.section_5.micrometeoroid_crater` | 0 of 5 (visible channels alone 0) | descriptive |

Tables: `damage/multispectral_site_matrix.csv`, `damage/multispectral_verdicts.csv`, `damage/multispectral_family_target_both_rules.csv`.

## 8. Long-Wave Infrared

| Quantity | Value | Standing |
|---|---|---|
| `infrared.film_perforation_spray` | 6 of 18 | descriptive |
| `infrared.membrane_tear` | 12 of 12 | descriptive |
| `infrared.mirror_crater` | 0 of 30 | descriptive |
| `infrared.mli_damage` | 0 of 36 | descriptive |

Tables: `damage/longwave_infrared_verdicts.csv`.

## 9. Rendering Paths

| Quantity | Value | Standing |
|---|---|---|
| `render.roman.raster.difference_levels_mean` | 7.27 | descriptive |
| `render.roman.raster.difference_levels_median` | 4.47 | descriptive |
| `render.roman.raster.label_agreement_by_pose` | lowest 0.7555 (secondary_instrument_side); below 0.99 in 4 of 12 poses | descriptive |
| `render.roman.raster.ssim_median` | 0.842 | descriptive |
| `render.roman.raster.views` | 36 | descriptive |
| `render.roman.raster_normal_inputs_dropped.difference_levels_mean` | 6.66 | descriptive |
| `render.roman.raster_normal_inputs_dropped.difference_levels_median` | 4.38 | descriptive |
| `render.roman.raster_normal_inputs_dropped.label_agreement_by_pose` | lowest 0.7555 (secondary_instrument_side); below 0.99 in 4 of 12 poses | descriptive |
| `render.roman.raster_normal_inputs_dropped.ssim_median` | 0.845 | descriptive |
| `render.roman.raster_normal_inputs_dropped.views` | 36 | descriptive |
| `render.roman.realtime.difference_levels_mean` | 1.77 | descriptive |
| `render.roman.realtime.difference_levels_median` | 1.31 | descriptive |
| `render.roman.realtime.label_agreement_by_pose` | lowest 1.0000 (approach); below 0.99 in 0 of 12 poses | descriptive |
| `render.roman.realtime.ssim_median` | 0.964 | descriptive |
| `render.roman.realtime.views` | 36 | descriptive |
| `render.roman.views_are` | 36 views: 12 camera poses under 3 Sun presets | descriptive |
| `render.webb.card_share` | 0.25 | descriptive |
| `render.webb.cloud_rate_spread` | 0.0000 | descriptive |
| `render.webb.cloud_rate_usd_per_card_hour` | 3.36 | descriptive |
| `render.webb.configurations` | 16 | descriptive |
| `render.webb.damage.sites` | 6 (3 film_perforation; 3 micrometeoroid_crater) | descriptive |
| `render.webb.damage.threshold_is_snr_3` | True | descriptive |
| `render.webb.pt16.card_hours_matches_table` | True | descriptive |
| `render.webb.pt16.card_hours_per_1000` | 0.074 | descriptive |
| `render.webb.pt16.damage_signal_over_reference` | 0.92 to 1.09 in 6 views that are not black | descriptive |
| `render.webb.pt16.damage_views_black` | 0 of its 6 view pairs entirely black | descriptive |
| `render.webb.pt16.damage_views_observable` | 6 of 6 | descriptive |
| `render.webb.pt16.difference_levels` | 0.45 | descriptive |
| `render.webb.pt16.label_agreement_min` | 1.0000 | descriptive |
| `render.webb.pt16.seconds` | 1.066 | descriptive |
| `render.webb.pt16.ssim` | 0.990 | descriptive |
| `render.webb.pt16.timed_views` | 27 | descriptive |
| `render.webb.pt16.usd_per_1000` | 0.249 | descriptive |
| `render.webb.pt4.card_hours_matches_table` | True | descriptive |
| `render.webb.pt4.card_hours_per_1000` | 0.056 | descriptive |
| `render.webb.pt4.damage_signal_over_reference` | 0.82 to 1.16 in 6 views that are not black | descriptive |
| `render.webb.pt4.damage_views_black` | 0 of its 6 view pairs entirely black | descriptive |
| `render.webb.pt4.damage_views_observable` | 6 of 6 | descriptive |
| `render.webb.pt4.difference_levels` | 0.77 | descriptive |
| `render.webb.pt4.label_agreement_min` | 1.0000 | descriptive |
| `render.webb.pt4.seconds` | 0.807 | descriptive |
| `render.webb.pt4.ssim` | 0.977 | descriptive |
| `render.webb.pt4.timed_views` | 27 | descriptive |
| `render.webb.pt4.usd_per_1000` | 0.188 | descriptive |
| `render.webb.pt64.card_hours_matches_table` | True | descriptive |
| `render.webb.pt64.card_hours_per_1000` | 0.188 | descriptive |
| `render.webb.pt64.damage_signal_over_reference` | 0.98 to 1.08 in 6 views that are not black | descriptive |
| `render.webb.pt64.damage_views_black` | 0 of its 6 view pairs entirely black | descriptive |
| `render.webb.pt64.damage_views_observable` | 6 of 6 | descriptive |
| `render.webb.pt64.difference_levels` | 0.21 | descriptive |
| `render.webb.pt64.label_agreement_min` | 1.0000 | descriptive |
| `render.webb.pt64.seconds` | 2.712 | descriptive |
| `render.webb.pt64.ssim` | 0.997 | descriptive |
| `render.webb.pt64.timed_views` | 27 | descriptive |
| `render.webb.pt64.usd_per_1000` | 0.633 | descriptive |
| `render.webb.raster.card_hours_matches_table` | True | descriptive |
| `render.webb.raster.card_hours_per_1000` | 0.000904 | descriptive |
| `render.webb.raster.damage_signal_over_reference` | 0.15 to 4.31 in 3 views that are not black | descriptive |
| `render.webb.raster.damage_views_black` | 3 of its 6 view pairs entirely black | descriptive |
| `render.webb.raster.damage_views_observable` | 3 of 6 | descriptive |
| `render.webb.raster.difference_levels` | 4.21 | descriptive |
| `render.webb.raster.label_agreement_min` | 0.9995 | descriptive |
| `render.webb.raster.label_agreement_one_value_per_pose` | 12 of 12 | descriptive |
| `render.webb.raster.seconds` | 0.013 | descriptive |
| `render.webb.raster.ssim` | 0.897 | descriptive |
| `render.webb.raster.timed_views` | 36 | descriptive |
| `render.webb.raster.usd_per_1000` | 0.003 | descriptive |
| `render.webb.realtime.card_hours_matches_table` | True | descriptive |
| `render.webb.realtime.card_hours_per_1000` | 0.182 | descriptive |
| `render.webb.realtime.damage_signal_over_reference` | 0.06 to 1.07 in 5 views that are not black | descriptive |
| `render.webb.realtime.damage_views_black` | 1 of its 6 view pairs entirely black | descriptive |
| `render.webb.realtime.damage_views_observable` | 4 of 6 | descriptive |
| `render.webb.realtime.difference_levels` | 2.32 | descriptive |
| `render.webb.realtime.label_agreement_min` | 1.0000 | descriptive |
| `render.webb.realtime.label_agreement_one_value_per_pose` | 12 of 12 | descriptive |
| `render.webb.realtime.seconds` | 2.622 | descriptive |
| `render.webb.realtime.ssim` | 0.944 | descriptive |
| `render.webb.realtime.timed_views` | 27 | descriptive |
| `render.webb.realtime.usd_per_1000` | 0.612 | descriptive |
| `render.webb.reference.card_hours_matches_table` | True | descriptive |
| `render.webb.reference.card_hours_per_1000` | 0.479 | descriptive |
| `render.webb.reference.damage_views_black` | 0 of its 6 view pairs entirely black | descriptive |
| `render.webb.reference.damage_views_observable` | 6 of 6 | descriptive |
| `render.webb.reference.difference_levels` | 0.00 | descriptive |
| `render.webb.reference.seconds` | 6.900 | descriptive |
| `render.webb.reference.ssim` | 1.000 | descriptive |
| `render.webb.reference.timed_views` | 27 | descriptive |
| `render.webb.reference.usd_per_1000` | 1.612 | descriptive |
| `render.webb.target_share_of_frame` | 0.14 to 0.96 | descriptive |
| `render.webb.views` | 36 | descriptive |
| `render.webb.views_are` | 36 views: 12 camera poses under 3 Sun presets | descriptive |

Tables: `rendering/webb_configurations.csv`, `rendering/webb_damage_views_by_configuration.csv`, `rendering/roman_views_by_path.csv`, `rendering/webb_views_by_configuration.csv`.

## 10. Edge Position On A Calibration Fixture

| Quantity | Value | Standing |
|---|---|---|
| `fixtures.bar_px` | 0.5 | descriptive |
| `fixtures.launches_per_lane` | 2 | descriptive |
| `fixtures.roman.first_frame` | pt_mdl 0.019 px (floor 0.000) PASS; rt2 0.937 px (floor 0.225) FAIL; legacy 0.834 px (floor 0.255) FAIL; minimal_m3 0.444 px (floor 0.000) PASS; storm_preview 0.111 px (floor 0.000) PASS; storm_preview_normals 0.111 px (floor 0.000) PASS | descriptive |
| `fixtures.roman.first_frame.edge_statistic` | median | descriptive |
| `fixtures.roman.first_frame.targets` | 90 | descriptive |
| `fixtures.roman.settled` | rt2 0.941 px (floor 0.095) FAIL; legacy 0.878 px (floor 0.085) FAIL | descriptive |
| `fixtures.roman.settled.edge_statistic` | median | descriptive |
| `fixtures.roman.settled.settle_frames` | 16 | descriptive |
| `fixtures.roman.settled.targets` | 90 | descriptive |
| `fixtures.verdicts_follow_from_the_bar` | True | descriptive |
| `fixtures.webb.run_1.first_frame` | pt_mdl 0.019 px (floor 0.000) PASS; legacy_dlaa 0.724 px (floor 0.545) UNMEASURABLE; legacy_unlimited_rr_off_aa0 5.553 px (floor 1.026) UNMEASURABLE; nvdiffrast_preview 0.222 px (floor 0.000) PASS; nvdiffrast_preview_normals 0.222 px (floor 0.000) PASS | descriptive |
| `fixtures.webb.run_1.first_frame.edge_statistic` | median | descriptive |
| `fixtures.webb.run_1.first_frame.targets` | 90 | descriptive |
| `fixtures.webb.run_1.settled` | legacy_dlaa 0.657 px (floor 0.332) FAIL; legacy_unlimited_rr_off_aa0 0.445 px (floor 0.004) PASS | descriptive |
| `fixtures.webb.run_1.settled.anti_aliasing_off_by_statistic` | 0.445 px by the median, 1.281 px by the mean | descriptive |
| `fixtures.webb.run_1.settled.edge_statistic` | median | descriptive |
| `fixtures.webb.run_1.settled.settle_frames` | 16 | descriptive |
| `fixtures.webb.run_1.settled.targets` | 90 | descriptive |
| `fixtures.webb.run_2.first_frame` | pt_mdl 0.019 px (floor 0.000) PASS; rt2 1.161 px (floor 1.186) UNMEASURABLE; legacy 1.294 px (floor 1.927) UNMEASURABLE; minimal_m3 0.444 px (floor 0.000) PASS; storm_preview 0.111 px (floor 0.000) PASS; storm_preview_normals 0.111 px (floor 0.000) PASS | descriptive |
| `fixtures.webb.run_2.first_frame.edge_statistic` | median | descriptive |
| `fixtures.webb.run_2.first_frame.targets` | 90 | descriptive |
| `fixtures.webb.run_2.settled` | rt2 1.038 px (floor 0.395) FAIL; legacy 0.970 px (floor 0.263) FAIL | descriptive |
| `fixtures.webb.run_2.settled.edge_statistic` | median | descriptive |
| `fixtures.webb.run_2.settled.settle_frames` | 16 | descriptive |
| `fixtures.webb.run_2.settled.targets` | 90 | descriptive |

Tables: `../../pipeline/stages/lane_fixtures_v1.py`, `rendering/fixture_certificate_roman.csv`, `rendering/fixture_certificate_roman_settled.csv`, `rendering/fixture_certificate_webb_run_2.csv`, `rendering/fixture_certificate_webb_run_2_settled.csv`, `rendering/fixture_certificate_webb_settled.csv`, `../../pipeline/stages/lane_fixtures_v1.py`, `rendering/fixture_certificate_roman.csv`, `rendering/fixture_certificate_roman_settled.csv`, `rendering/fixture_certificate_webb.csv`, `rendering/fixture_certificate_webb_run_2.csv`, `rendering/fixture_certificate_webb_run_2_settled.csv`, `rendering/fixture_certificate_webb_settled.csv`.

## 11. Reuse

| Quantity | Value | Standing |
|---|---|---|
| `reuse.epochs` | 46 epochs, largest Sun-direction difference 0.00020 degrees | descriptive |
| `reuse.epochs.predicted` | 11 epochs, largest position difference 658,178.8 m | descriptive |
| `reuse.epochs.reconstructed` | 35 epochs, largest position difference 37.0 m | descriptive |
| `reuse.mission_checks` | 130 of 130 | descriptive |
| `reuse.mission_checks_by_target` | 129 jwst; 1 roman | descriptive |
| `reuse.mission_composition_errors` | 0 | descriptive |
| `reuse.mission_scene.input_files_in_their_release_manifests` | 8 of 8 | descriptive |
| `reuse.mission_scene.inputs` | jwst_inspect_scene v7; jwst_measured_optics v2; roman_inspect_scene v9; inspector_microsat v6.2; jwst_anomaly_scenes v6.1 | descriptive |
| `reuse.mission_scene.release` | v8 | descriptive |
| `reuse.replay` | 24 frames, largest pose gap 1.1e-14 m | descriptive |
| `reuse.replay.package` | mission_scene v7; its manifest digest equals the published release's: yes | descriptive |

Tables: `reuse/epoch_fixtures.csv`, `reuse/mission_replay.csv`, `reuse/mission_replay_package.csv`, `reuse/mission_scene_checks.csv`, `reuse/mission_scene_inputs.csv`.

## 12. Compute And Cost

| Quantity | Value | Standing |
|---|---|---|
| `compute.by_class_total_matches` | True | descriptive |
| `compute.by_day_total_matches` | True | descriptive |
| `compute.cloud.cost_record_instance_hours` | 473.2 | descriptive |
| `compute.cloud.cost_record_jobs` | 649 | descriptive |
| `compute.cloud.cost_record_usd` | 1,947.98 | descriptive |
| `compute.cloud.counted_card_hours` | 307.6 | descriptive |
| `compute.cloud.counted_jobs` | 351 | descriptive |
| `compute.cloud.left_out_card_hours` | 21.9 | descriptive |
| `compute.cloud.left_out_jobs` | 9 | descriptive |
| `compute.cloud.request_keys` | 8 | descriptive |
| `compute.cloud.requests_counted_above_cost_record` | 1 | descriptive |
| `compute.cost_record.counted_equals_the_cloud_scope` | True | descriptive |
| `compute.cost_record.eight_keys_match_the_itemized_table` | True | descriptive |
| `compute.cost_record.limit` | 22 of 30 node names held by more than one instance type, up to 3 on one name | descriptive |
| `compute.cost_record.nine_keys` | US$ 2,511.54 for 584.22 instance-hours in 723 jobs | descriptive |
| `compute.cost_record.nine_keys.counted` | 329.49 card-hours in 360 jobs, cloud-equivalent US$ 1,108.13 | descriptive |
| `compute.cost_record.requests_with_fewer_hours_than_counted` | 1 of the 8 itemized: 94.17 against 139.44 | descriptive |
| `compute.cost_record.window` | jobs since 2026-11-01, read 2026-12-03 | descriptive |
| `compute.in_force.card_hours` | 106.8 | descriptive |
| `compute.in_force.card_hours_exact` | 106.77 in 439 jobs | descriptive |
| `compute.in_force.share_percent` | 15.2 | descriptive |
| `compute.rate_usd_per_card_hour` | 3.36312 | descriptive |
| `compute.research.card_hours` | 701.61 in 3,495 jobs | descriptive |
| `compute.research.cloud` | 329.49 card-hours in 360 jobs, cloud-equivalent US$ 1,108.13 | descriptive |
| `compute.research.cloud_card_hours` | 329.5 | descriptive |
| `compute.research.cloud_equivalent_usd` | 2,360 | descriptive |
| `compute.research.cloud_equivalent_usd_exact` | 2,359.60 | descriptive |
| `compute.research.jobs` | 3,495 | descriptive |
| `compute.research.local_card_hours` | 372.1 | descriptive |
| `compute.research.total_card_hours` | 701.6 | descriptive |
| `compute.research.workstation` | 372.12 card-hours in 3,135 jobs, cloud-equivalent US$ 1,251.48 | descriptive |
| `compute.sealed_count.read` | 10:08 Pacific time on 2026-12-03 | descriptive |
| `compute.window` | 2026-09-08 to 2026-12-03 | descriptive |

Tables: `compute/card_hours_by_class.csv`, `compute/card_hours_by_day.csv`, `compute/card_hours_by_scope.csv`, `compute/cloud_cost_record_by_request.csv`, `compute/card_hours_by_scope.csv`, `compute/cloud_cost_record_limits.csv`, `compute/cloud_cost_record_totals.csv`.

## 13. Registered Test Of The First Question

| Quantity | Value | Standing |
|---|---|---|
| `registration.q1.claim` | 43 of 47 | registered |
| `registration.q1.digests_printed_in_text` | 6 of 6 | registered |
| `registration.q1.edition_sha256` | 21a9a9066c6a7015666c308965fe3e66d9ebfe6b9a962c24efd439800a513dd5 | registered |
| `registration.q1.first_step` | 0.0125 | registered |
| `registration.q1.frame_by_family` | 24 film perforation, 16 micrometeoroid crater, 6 membrane or panel tear, 1 segment figure | registered |
| `registration.q1.frame_families` | 4 | registered |
| `registration.q1.frame_scenes` | 47 | registered |
| `registration.q1.level` | 0.012080 | registered |
| `registration.q1.level_first_alone` | 0.011762 | registered |
| `registration.q1.level_first_if_unsound_scenes_read_together` | 0.0572 | registered |
| `registration.q1.level_largest_over_unsound_counts` | 0.012080 | registered |
| `registration.q1.level_one_scene_fewer` | 0.015070 and 0.013543 | registered |
| `registration.q1.level_second_alone` | 0.008611 | registered |
| `registration.q1.level_second_if_unsound_scenes_read_together` | 0.0530 | registered |
| `registration.q1.level_third_rule_smallest` | 2 allowed: 0.012503 | registered |
| `registration.q1.null_unsound` | 5 | registered |
| `registration.q1.order_follows_seed_rule` | True | registered |
| `registration.q1.pilot_places` | 39, 40 | registered |
| `registration.q1.pilot_scenes` | 2 | registered |
| `registration.q1.removed_places_of_54` | 5, 22, 29, 36, 40, 46 | registered |
| `registration.q1.removed_scenes` | 6 | registered |
| `registration.q1.rule_first` | 28 scenes, 0 not resolved allowed | registered |
| `registration.q1.rule_second` | 38 scenes, 1 not resolved allowed | registered |
| `registration.q1.rules` | 2 | registered |
| `registration.q1.samples_follow_order` | True | registered |
| `registration.q1.single_scenes` | 54 | registered |
| `registration.q1.tokens_in_edition` | 1 ${DT_WORK}, 4 job-number, 1 a recorded decision, 2 [Left out of this edition: | registered |

Tables: `../registrations/Q1_ORDER.csv`, `../registrations/Q1_REGISTRATION.md`, `../registrations/q1_registration.py`, `damage/webb_damage_scenes.csv`.

## 14. Asset Validation Of The Current Roman Release

| Quantity | Value | Standing |
|---|---|---|
| `assets.roman_inspect_scene_v9.acceptance` | 6 of 6 | gated |
| `assets.roman_inspect_scene_v9.contract_checks` | 25 of 25 | gated |
| `assets.roman_inspect_scene_v9.findings` | 55 (43 failures, 12 warnings) | gated |
| `assets.roman_inspect_scene_v9.findings_by_rule` | MaterialPathChecker 39, WeldChecker 9, ManifoldChecker 3, MissingReferenceChecker 2, KindChecker 1, UsdAsciiPerformanceChecker 1 | gated |
| `assets.roman_inspect_scene_v9.findings_explained` | 55 of 55 | gated |
| `assets.roman_inspect_scene_v9.rule_rows_follow_findings` | True | gated |
| `assets.roman_inspect_scene_v9.rules` | 40 | gated |
| `assets.roman_inspect_scene_v9.rules_by_verdict` | 34 passed, 6 explained, 0 failed | gated |
| `assets.roman_inspect_scene_v9.rules_enabled` | 40 of 40 | gated |
| `assets.roman_inspect_scene_v9.rules_with_another_verdict` | 0 | gated |
| `assets.roman_inspect_scene_v9.seeded_defect_findings` | 12 over 7 defects | gated |
| `assets.roman_inspect_scene_v9.seeded_defects_rejected` | 7 of 7 | gated |
| `assets.roman_inspect_scene_v9.seeded_defects_reported_by_their_rule` | 7 of 7 | gated |
| `assets.roman_inspect_scene_v9.seeded_rule_findings_on_the_clean_stage` | 0 | gated |

Tables: `geometry/roman_asset_validation_acceptance.csv`, `geometry/roman_asset_validation_contract_checks.csv`, `geometry/roman_asset_validation_findings.csv`, `geometry/roman_asset_validation_seeded_defect_findings.csv`, `geometry/roman_asset_validation_seeded_defects.csv`, `geometry/roman_asset_validation_rules.csv`.

## 15. The Webb Solar Array

| Quantity | Value | Standing |
|---|---|---|
| `array.webb.cells_on_edge_faces` | 2 of 5 panels (Panel_002, Panel_003) | descriptive |
| `array.webb.drawn_damage_sites_on_the_array` | 0 of 136 | descriptive |
| `array.webb.drawn_damage_sites_without_a_location` | 0 | descriptive |
| `array.webb.labels` | solar_array_panel on 5 of 5 panels; 0 of 15 face groups carry a label of their own | descriptive |
| `array.webb.panels` | 5 | descriptive |
| `array.webb.registered_test_scenes_in_the_damage_release` | 47 of 47 | descriptive |
| `array.webb.source_model.cells_across_the_thickness` | 2 of 5 panel meshes (slrpnl2, slrpnl3) | descriptive |
| `array.webb.source_model.triangles_of_those_groups` | 40 | descriptive |
| `array.webb.sun_side_area_with_cells_m2` | 7.22 of 12.03 m2 | descriptive |
| `array.webb.sun_side_material` | silver_mli on 2 of 5 panels (Panel_002, Panel_003); solar_cells on 3 of 5 panels (Panel_001, Panel_004, Panel_005) | descriptive |
| `array.webb.sun_side_temperature_k.cells` | 368.1 to 370.0 K on 3 panels | descriptive |
| `array.webb.sun_side_temperature_k.film` | 243.3 to 243.6 K on 2 panels | descriptive |
| `array.webb.sun_sides_carrying_the_electrical_draw` | 3 of 5 panels (Panel_001, Panel_004, Panel_005); 3 of 3 of them faced with cells | descriptive |

Tables: `../registrations/Q1_ORDER.csv`, `built/webb_solar_array_source_model.csv`, `built/webb_solar_array_sun_side_thermal.csv`, `damage/webb_damage_sites.csv`, `built/webb_solar_array_panel_faces.csv`.

## 16. Comparison With Photographs

| Quantity | Value | Standing |
|---|---|---|
| `photographs.J4.interval` | 0.7837, interval 0.7626 to 0.8054 | gated |
| `photographs.J6.interval` | 0.8674, interval 0.8470 to 0.8873 | gated |
| `photographs.acceptance_rows_passing` | 17 of 23 | gated |
| `photographs.at_or_above_the_bar` | 6 of 8 (0.9356 to 0.9841) | gated |
| `photographs.bar` | 0.9 | gated |
| `photographs.below_the_bar` | 2 of 8 (J4 0.7837, J6 0.8674) | gated |
| `photographs.each_public_address_credited_in_the_table_note_and_the_list` | True | gated |
| `photographs.held_out` | view J4: 0.784 against 0.90, passed false | gated |
| `photographs.held_out.registered` | True | gated |
| `photographs.overlap_table_equals_the_acceptance_table` | True | gated |
| `photographs.roman` | 2 photographs, read on roman_inspect_scene v8 | gated |
| `photographs.same_value_under_every_lighting_regime` | 16 of 16 | gated |
| `photographs.source_model.roman` | R1 0.6617 against the twin's 0.9841, R2 0.8989 against the twin's 0.9356 | gated |
| `photographs.source_model_reads_the_same_on_the_views_below_the_bar` | 2 of 2 | gated |
| `photographs.table_agrees_with_its_own_verdicts` | True | gated |
| `photographs.views` | 8 | gated |
| `photographs.webb` | 6 photographs, read on jwst_inspect_scene v7 | gated |
| `photographs.with_a_public_source` | 5 of 8 | gated |

Tables: `geometry/photograph_overlap_by_view.csv`, `geometry/photograph_comparison.csv`, `geometry/photograph_comparison_held_out_view.csv`.

## 17. Addenda To The Registration

| Quantity | Value | Standing |
|---|---|---|
| `registration_addenda.first.edition_sha256` | 407a97fe22f1f037b1c5e40c6a5b65978ba94ad29bdcfc095f503fe8acceaf82 | descriptive |
| `registration_addenda.first.script_digest_printed_is_the_script_here` | True | descriptive |
| `registration_addenda.first.states_no_parameter_changes` | True | descriptive |
| `registration_addenda.first.tokens_in_edition` | 1 ${DT_RECORDS}, 2 job-number, 1 a recorded decision, 1 record name without its account | descriptive |
| `registration_addenda.first.working_paths_left` | 0 | descriptive |
| `registration_addenda.registration_digest_named` | 4a32829015c1b0355c0b92953bd6d9e6d130eb58ae5606fac228a021e059f852 | descriptive |
| `registration_addenda.second_summary.quotes_no_parameter_changes` | True | descriptive |
| `registration_addenda.second_summary.sha256` | 5e9806793b49d8b2caaaada8520ebac0f5cf7ceaac01c0355efc72ef17e6f5f0 | descriptive |

Tables: `../registrations/Q1_ADDENDUM_2_SUMMARY.md`, `../registrations/q1_registration.py`, `../registrations/Q1_REGISTRATION_ADDENDUM_20261217.md`.
