# Executed Notebooks

Each folder holds one executed run of a pipeline stage as it was retained: the notebook with every output, an HTML export, a PDF print of that export and a manifest with the SHA-256 and byte count of each file. The stage scripts they were built from are in `pipeline/stages/`.

## Contents

- [1. How To Read Them](#1-how-to-read-them)
- [2. The Notebooks](#2-the-notebooks)
- [3. How The Copies Were Prepared](#3-how-the-copies-were-prepared)
- [4. Notebooks Not Included](#4-notebooks-not-included)

## 1. How To Read Them

- **They are earlier runs than the cited tables:** no notebook here is the run that a table in `evidence/` is cited from. Each is a retained earlier run of the same stage, often on an earlier scene release, and its numbers differ from the README's where the release or the method was revised in between. The execution date of each is given below; the date of each table's record is the time stamp in `evidence/MANIFEST.csv`.
- **What they show:** the method as executed, step by step, with its own outputs, figures and acceptance checks.
- **Lighting of the figures:** Webb frames and results under the Sun presets mirror_specular and grazing_relief are diagnostic stress lighting that Webb cannot fly, and the preset sunshield_backlit in the published Webb releases lights Webb at an attitude it cannot take ([results.md](../docs/results.md#26-the-webb-lighting-preset-at-an-attitude-webb-cannot-take)); on Roman, mirror_specular and sunshield_backlit are lighting Roman cannot fly ([results.md](../docs/results.md#27-the-roman-lighting-preset-outside-the-field-of-regard)). The figures are kept as the runs drew them, and their captions do not say this.
- **What they do not show:** the current numbers. For those, use `evidence/` and `make verify`.

## 2. The Notebooks

- **[pipeline_end_to_end](pipeline_end_to_end/pipeline_end_to_end.ipynb):** Builds one target end to end and gives the verdict of each stage of the build chain. Executed 2026-09-13; 1.8 MB in three files.
- **[target_swap_benchmark](target_swap_benchmark/target_swap_benchmark.ipynb):** Scores the reuse claim: Roman rebuilt by the unchanged pipeline from its own sources and target layer, read against the Webb baseline. Executed 2026-09-30; 4.0 MB in three files.
- **[dimensions_original_v1](dimensions_original_v1/dimensions_original_v1.ipynb):** Scores every published reference dimension of one target on the original public model and on the twin, with the release gate's own measurement. Executed 2026-11-24; 1.0 MB in three files.
- **[asset_validation_v1](asset_validation_v1/asset_validation_v1.ipynb):** Validates one published scene release against the asset validator's rules and the project's scene contract, and shows the same rules reject a stage authored with known defects. Executed 2026-11-19; 1.6 MB in three files.
- **[raster_verdict_v1](raster_verdict_v1/raster_verdict_v1.ipynb):** Establishes what each rendering path actually does to produce primary visibility, read from the work the path issued and not from its name. Executed 2026-09-28; 11.1 MB in three files.
- **[fidelity_compute_curve_v1](fidelity_compute_curve_v1/fidelity_compute_curve_v1.ipynb):** Sweeps samples per pixel, the denoiser and the frame resolution around the production point and reads every point against the path-traced reference with its cost. Executed 2026-11-19; 3.6 MB in three files.
- **[raster_tradeoff_v1](raster_tradeoff_v1/raster_tradeoff_v1.ipynb):** Measures each rendering path on the retained views under each lighting preset against the reference path tracer. Executed 2026-11-19; 2.4 MB in three files.
- **[lane_fixtures_v1](lane_fixtures_v1/lane_fixtures_v1.ipynb):** Builds the geometric fixtures and measures every rendering path against them through the published sensor contract. Executed 2026-11-07; 1.9 MB in three files.
- **[onboard_exposure_v1](onboard_exposure_v1/onboard_exposure_v1.ipynb):** Composes each inspector camera frame from separately path-traced Sun, floodlight and strobe components and runs the onboard exposure controller on it. Executed 2026-11-06; 3.7 MB in three files.
- **[damage_detection_v2](damage_detection_v2/damage_detection_v2.ipynb):** Flies the inspector to a fixed range from every mapped damage site and decides, healthy against damaged, whether each damage is visible in the visible band and in the thermal band. Executed 2026-11-12; 14.8 MB in three files.
- **[thermal_zoom_sweep_v1](thermal_zoom_sweep_v1/thermal_zoom_sweep_v1.ipynb):** Flies the inspector to fixed ranges from every mapped site and sweeps the thermal camera's focal length to select the thermal zoom. Executed 2026-10-25; 3.8 MB in three files.

## 3. How The Copies Were Prepared

The published files are display copies of the executed notebooks. Figures and numeric outputs are kept as the run wrote them. Identifiers of the computing facility in text (storage locations, account names, scheduler job numbers, device identifiers, internal decision and request numbers, and names of operations tools) are replaced by neutral words. The HTML was exported again from the display copy and the PDF printed from that HTML. Each manifest records, beside the digest of the published file, the digest of the file as the run wrote it, so a holder of the sealed run can confirm what a copy was made from.

## 4. Notebooks Not Included

The text replacement described above reaches text and not pixels. Two executed notebooks of the project hold a figure that draws an identifier of the computing facility inside the picture, so their sets are not in this repository. They are available on request.

- **release_regate_v1:** the release check of one scene release against the ten gates. Its stage script is `pipeline/stages/release_regate_v1.py`.
- **anomaly_scene_composer_v2:** the stage that turns a modelled damage field into a damage layer over a published target, composes the damage scene and renders it healthy and damaged. Its stage script is not in `pipeline/stages/`.
