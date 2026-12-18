# Pipeline Source

This folder is a curated part of the project's source: the statistical decision standard, the release gates, the target adapter and the stage scripts behind the published notebooks. It is published so that the method can be read and checked. It is not the whole pipeline and most of it does not run without the withheld scenes and the rendering software.

## Contents

- [1. What Is Here](#1-what-is-here)
- [2. What Runs From This Repository](#2-what-runs-from-this-repository)
- [3. What Needs More](#3-what-needs-more)
- [4. Named Variables](#4-named-variables)
- [5. How The Files Were Prepared](#5-how-the-files-were-prepared)

## 1. What Is Here

- **`statistics/decision_stats.py`:** the one implementation every sampled criterion is read by. Described in `docs/statistical-decision-standard.md`.
- **`statistics/selfcheck.py`:** a comparison of that module's exact tests with an independent computation.
- **`gates/`:** the release gates and the measurements they read: the gate evaluation, the final scene gate, reference dimensions, acceptance, geometry metrics, image comparison and rendering-path metrics.
- **`adapter/`:** the target adapter schema, the scene contract, and three target layers: Webb, Roman and a worked example for the Neil Gehrels Swift Observatory. `adapter/check_layers.py` checks each layer against the schema.
- **`stages/`:** the scripts the executed notebooks in `notebooks/` were built from, in the percent format.
- **`SOURCES.csv`:** for each file, its byte count and SHA-256 here, the path and SHA-256 of the file it was prepared from, the number of source lines changed or dropped, the number of lines added, and any named adaptation.

## 2. What Runs From This Repository

- **`make selfcheck`:** needs only the packages pinned in the repository's `requirements.txt`. It imports `statistics/decision_stats.py` and compares its exact binomial tails, Clopper-Pearson bounds, Holm adjustment, reading rule and minimum-sample functions with a computation that uses only the standard library, then checks that each target layer declares every required key of the schema and satisfies its absent-optics rule.
- **`make verify`:** does not use this folder. It recomputes the published statistics with `verify/verify.py`.

## 3. What Needs More

- **The entry point `decide()` of the statistics module:** needs a criterion's registration file and its per-unit table, which belong to the sealed records.
- **The record reader `read_of_record()` of the statistics module:** reads a sealed record against its registration and the dated decision line that fixed that registration. The records, the registry and the file of decision lines are not in this repository.
- **The gates:** import OpenUSD and the rest of the project's library, and read a scene package.
- **The stage scripts:** render through Omniverse Kit and read the authored scenes, the vehicle model and the project's configuration.

These parts are published to be read. Running them is Level 3 of `docs/reproduction.md`.

## 4. Named Variables

Private storage locations in the source are replaced by named variables. A reader who holds the materials sets each to their own location.

- **`${DT_PACKAGE_ROOT}`:** the root of the project's source package.
- **`${DT_OTHER_PACKAGE}`:** a published file of another group's package, here the Benchmark group's published schema that the release gates read.
- **`${DT_RECORDS}`:** the root of the sealed run records.
- **`${DT_ASSETS}`:** the root of the published scene and data releases.
- **`${DT_ASSETS_ROOT}`:** the root of the published releases of every group, of which `${DT_ASSETS}` is this group's folder.
- **`${DT_RAW}`:** the root of the downloaded public sources (geometry, ephemerides, spectra, optical constants).
- **`${DT_SHARED}`, `${DT_DATA}`:** shared storage roots.
- **`${DT_ENV}`:** the folder of the software environments whose interpreters a run starts.
- **`${DT_SCRATCH}`, `${DT_POOL}`, `${DT_HOME}`:** working storage of a run.

Record names in the source appear as experiment, time stamp and identifier.

## 5. How The Files Were Prepared

Each file is the project's file with identifiers of the computing facility replaced by neutral words: storage locations by the variables above, scheduler job numbers, internal decision and request numbers, account names and tool names by generic terms. No statement of method was changed. Two files carry a named adaptation beyond that replacement, recorded in `SOURCES.csv`. In `statistics/decision_stats.py` the exact binomial tails and point chances are summed with the standard library, where the project's file calls scipy's binomial functions, so that the self-check needs no further package; `make selfcheck` compares the two when scipy is installed. In the same file and in `stages/release_regate_v1.py` the default location of the dated decision lines is a file name beside the registry, where the project's file names its own record of decisions. After the replacement every Python file was parsed and every YAML file loaded to confirm it is still well formed. `SOURCES.csv` gives the digest of each source file so that a holder of the project's source can confirm what a file was prepared from.
