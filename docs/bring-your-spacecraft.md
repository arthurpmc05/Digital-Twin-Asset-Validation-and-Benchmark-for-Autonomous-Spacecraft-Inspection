# Bringing Another Spacecraft Through The Target Adapter

The pipeline was built for Webb and reused for Roman by changing configuration, not code. This guide states what a team supplies to bring its own spacecraft, what the pipeline returns, and what we have and have not shown. If you would like to try it on your vehicle, write to Arthur Perotti at contact@arthurperotti.io.

## Contents

- [1. What You Supply](#1-what-you-supply)
- [2. The Target Layer](#2-the-target-layer)
- [3. Rules That Keep Targets Honest](#3-rules-that-keep-targets-honest)
- [4. A Worked Example](#4-a-worked-example)
- [5. What The Pipeline Returns](#5-what-the-pipeline-returns)
- [6. What Is Not In The Adapter](#6-what-is-not-in-the-adapter)
- [7. What We Have Shown And What We Have Not](#7-what-we-have-shown-and-what-we-have-not)
- [8. Working With Us](#8-working-with-us)

## 1. What You Supply

- **Geometry:** a model of the spacecraft in a common exchange format, with its provenance.
- **Published dimensions:** each with its value, unit, the component and axis it measures, the state it refers to (stowed or deployed), the source address, the quoted sentence and the retrieval time.
- **Component classes:** the taxonomy that groups parts into labelled components, and the order in which the assembly is shown.
- **Materials:** which measured optical-constant table grounds each material family.
- **Epoch and orbit:** the ephemeris tables for the epoch, and the orbit regime.
- **Inspection geometry:** the ratios that set the keep-out, standoff, corridor and survey regions from the measured bounding radius, and the camera rig if it differs from the common one.
- **A mass budget:** with the source of each figure.

Proprietary geometry stays with its owner. The pipeline reads a local path and does not require the model to be published.

## 2. The Target Layer

A target is one file, `target.yaml`, plus the files it names. Every key can be overridden at run time by an environment variable of the same name with the project prefix, and relative paths resolve against the package root. The schema, `pipeline/adapter/target_adapter_schema_v1_3.yaml`, groups the keys into these sections.

- **identity:** which target this is and which release names it publishes under. Required keys: `TARGET_ID`, `TARGET_DISPLAY_NAME`, `RELEASE_NAME`, `RELEASE_POINTER_NAME`.
- **source_release:** the delivered source the rebuild starts from and its provenance record. Required keys: `REFERENCE_STAGE`, `RAW_GLB`, `SHADING_NETWORK_JSON`, `SOURCE_IMAGES_DIR`, `RELEASE_PROVENANCE`.
- **taxonomy:** component classes, their assembly order and the coverage the labels must reach. Required keys: `TAXONOMY`, `SCENE_COMPONENTS`, `SUBTREE_SPEC`, `ASSEMBLY_CLASS_ORDER`, `LABEL_COVERAGE_FLOOR`, `RESIDUAL_FRACTION_CEILING`.
- **geometry_and_shape:** published dimensions with citations, shape bars and the geometry held at full resolution. Required keys: `REFERENCE_DIMENSIONS`, `PUBLISHED_PRIMARY_DIAMETER_M`, `SEGMENT_FLAT_TO_FLAT_M`, `PRIMARY_MIRROR_SEGMENTS`, `SUNSHIELD_LAYERS`, `LOD_PROTECT_PATTERNS`, `LOD_REQUIRE_PROTECTED`, `RIG_WORLD_PRIM`, `RIG_EXCLUDE`.
- **mass_and_inertia:** the mass budget the target carries. Required key: `MASS_BUDGET`.
- **materials:** the measured optical-constant tables each material family is grounded on, and the glare classes. Required keys: `OPTICAL_CONSTANTS_DIR`, `REQUIRED_COATING_ELEMENTS`, `MIRROR_TABLE`, `KAPTON_ALUMINIUM_TABLE`, `MLI_ALUMINIUM_TABLE`, `TRUSS_ALUMINIUM_TABLE`, `BUS_ALUMINIUM_TABLE`, `BUS_SEMANTIC_CLASS`, `GLARE_NUMERATOR_CLASSES`, `GLARE_DENOMINATOR_CLASSES`.
- **environment_and_epoch:** ephemeris, solar spectrum, star map, default epoch and the lighting presets. Required keys: `EPHEMERIS_DIR`, `EPHEMERIS_EPOCH_UTC`, `SOLAR_SPECTRUM_CSV`, `STARMAP_DIR`, `LIGHTING_PRESETS`.
- **safety_regions:** keep-out, standoff, corridor and survey shells as multiples of the measured bounding radius, so the regions follow the asset. Required keys: `ZONE_KEEPOUT_ENVELOPE_RATIO`, `ZONE_STANDOFF_ENVELOPE_RATIO`, `ZONE_CORRIDOR_ENVELOPE_RATIO`, `ZONE_SURVEY_ENVELOPE_RATIO`.
- **ownership_and_gate:** component owners, the curated validator warning allowlist, and the appearance audit and declared glare change the release gate reads. Required keys: `OWNERS`, `VALIDATOR_ALLOWLIST`.
- **render_overrides:** per-target exposure settings where the published calibration differs from the common layer, and a target's own camera rig. No required key.
- **faults:** the fault registry a damaged-target scenario draws its variants from. No required key.

The layers of our two telescopes are in `pipeline/adapter/target_webb/` and `pipeline/adapter/target_roman/`, each with its reference dimensions.

## 3. Rules That Keep Targets Honest

- **No borrowed defaults:** a target's shape values (segment and membrane counts, span shape) are values of its own layer. Shared code never supplies one telescope's count as a working default, so every target declares them.
- **Absent optics are declared, not faked:** a spacecraft with no primary mirror that the twin rebuilds as a posable surface states a reason under `OPTICS_ABSENT_REASON`. Its optics keys are then present and null, its segment count is zero, and the geometry stage records the mirror check as not applicable with that reason. A null never falls back to another telescope's value.
- **Orbit regime is declared:** the default regime places the Sun from the spacecraft's own Sun-centred ephemeris table, as for Webb and Roman. The low-Earth-orbit regime places the spacecraft at the geocentre from a reference object's tables and reports the bound on the Sun-direction error. In that regime the lighting presets place the Sun and the star background only: the Earth's disc, albedo and eclipse are not modelled.
- **Departures are disclosed:** every consumer of a target sees its model departures from published dimensions before using the asset. A discrepancy card is generated from the target's own reference dimensions.

## 4. A Worked Example

`pipeline/adapter/example_target_swift/` is a complete target layer for the Neil Gehrels Swift Observatory, built from NASA's public model. It exercises both rules above that Webb and Roman do not: Swift's telescopes sit inside closed tubes, so the layer declares its optics absent with the reason, and Swift is in low Earth orbit, so the layer declares that regime with its orbit elements and their source. The folder holds the target layer and the ten files it names: reference dimensions, taxonomy, scene components, subtree specification, scene contract, lighting presets, camera rig, orbit environment, release gate settings and release provenance.

We publish this layer as an example of the interface. We report no measured result for Swift in this repository.

## 5. What The Pipeline Returns

For a spacecraft brought through the adapter, the same stages that produced our results return:

- **A scene with its release check:** the OpenUSD twin with labelled components, frames and safety regions, and the verdict of each of the ten release gates on it with the basis of each PASS, including the disclosed departures from published dimensions. The gates judge the package; correspondence to your hardware is only as strong as the reference dimensions and photographs you supply that the build is not fitted to.
- **Visibility tables for your sensors:** for each authored damage site, whether each camera detects it from each station, with the footprint in pixels and the contrast behind every miss.
- **Cost and fidelity of each rendering path on your materials:** the difference from the path-traced reference, the seconds per frame and the card-hours per thousand frames.
- **Sealed records:** every table with its manifest and digest, so your own reviewers can recompute what is reported.

## 6. What Is Not In The Adapter

Three things a full mission scene needs are carried outside the target layer today, as the schema itself records: the reference trajectory and attitude, the frames document of each release, and the observable-surface regions of each survey zone. A new target supplies its own versions of these beside its layer.

## 7. What We Have Shown And What We Have Not

- **Shown:** a second telescope, Roman, built through the same adapter and composed with the inspection vehicle in the mission scene. The counts are in the README and in `evidence/tables/reuse/`.
- **Shown:** a third target layer that declares every required key of the schema and satisfies its absent-optics rule, which `make selfcheck` confirms, with the two rules its shape needed added to the schema as declared rules instead of special cases in code.
- **Not shown:** a run by a team outside the project on its own spacecraft. Until that exists, the claim that another team can reproduce the benchmark on a new target is a design claim supported by one internal reuse.
- **Not shown:** any result on a spacecraft other than Webb and Roman.

## 8. Working With Us

The full pipeline needs an NVIDIA RTX workstation with Omniverse Kit and Isaac Sim. The authored scenes, material libraries and the inspection vehicle model are provided on request for research use. A first exchange usually needs only the geometry format, the published dimensions you would hold the twin to, and the sensors and stations you care about.
