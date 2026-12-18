# Reproduction Guide

There are three levels, in rising cost. Each states what it needs, what to run, and what it does and does not prove.

## Contents

- [1. Level 1: Recompute The Statistics](#1-level-1-recompute-the-statistics)
- [2. Level 2: Trace A Number To Its Record](#2-level-2-trace-a-number-to-its-record)
- [3. Level 3: Run The Pipeline](#3-level-3-run-the-pipeline)
- [4. What Is Withheld And How To Ask](#4-what-is-withheld-and-how-to-ask)

## 1. Level 1: Recompute The Statistics

- **Needs:** Python 3.11 and the packages pinned in `requirements.txt`: numpy and pandas with their four dependencies, and PyYAML for the self-check. A laptop is enough.
- **Run:**

```
python -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
make verify
make selfcheck
```

- **What it does:** checks that every table under `evidence/tables/` has the byte count and SHA-256 recorded in `evidence/MANIFEST.csv` and that no table lacks a manifest row; recomputes every value in `evidence/claims.csv` from those tables; checks that each sentence listed for a value appears word for word in `README.md`; and fails if any recomputed value has no row. For the first question's registered test it rebuilds the frame, the seeded order, the count rules and the level from the scene list of the damage release and compares them with the files in `evidence/registrations/`. It exits with a non-zero status on any difference and prints each one.
- **What it proves:** the numbers in the README are the numbers the published tables give, under the definitions in `verify/verify.py`.
- **What it does not prove:** that the tables are the tables of the sealed records. That is Level 2. Nor that the registration text is the text as it was frozen: the frozen text's digest is stated in `evidence/README.md` and cannot be recomputed from the published edition.
- **The self-check:** `make selfcheck` compares the published decision-statistics module with an independent computation that uses only the standard library, and checks the three target layers against the adapter schema. It needs nothing beyond `requirements.txt`. When scipy is also installed it compares the module's binomial tails with scipy's binomial functions, which the project's own copy of the module calls, and prints each pair; without scipy it says that this comparison was not run.

## 2. Level 2: Trace A Number To Its Record

- **Needs:** this repository only.
- **Steps:** find the value in `evidence/claims.csv` and read the tables it names. Find each table in `evidence/MANIFEST.csv`: the row names the study, experiment, time stamp and identifier of the sealed record or the name and version of the published release, the file inside it, that file's SHA-256 as the record's manifest holds it, and the SHA-256 of the manifest itself. For a picture, `media/PROVENANCE.csv` and the sidecar beside the picture give the same fields.
- **What it proves:** which record a value comes from, and the digest a holder of that record must find. A table marked as copied byte for byte has the same SHA-256 here as in the record.
- **What it does not prove without the records:** that the record holds that file. We hold the sealed records and provide access on request, so that a reviewer can match the digests independently.
- **Executed notebooks:** `notebooks/` holds retained executed runs of the stages that write these tables, as notebook, HTML and PDF. Several predate the run a table is cited from; `notebooks/README.md` lists the dates.

## 3. Level 3: Run The Pipeline

- **Needs:** an NVIDIA RTX workstation with Omniverse Kit and Isaac Sim, the authored scenes, the material libraries and the inspection vehicle model, and the project's pinned environment files. None of these is in this repository.
- **What this repository gives toward it:** `pipeline/` holds the decision statistics, the release gates, the target adapter with three target layers, and the stage scripts of the published notebooks. Private storage locations in that source are replaced by named variables, listed in `pipeline/README.md`.
- **What it would prove:** that the sealed tables can be regenerated from the scenes under fixed seeds.
- **Status:** we have not yet had a party outside the project carry out a Level 3 run.

## 4. What Is Withheld And How To Ask

- **Withheld:** the inspection vehicle's design files, the full authored scenes and material libraries, raw run records, third-party vendor documents, and anything that describes the computing facility.
- **Why:** the scenes and the vehicle model are the project's working assets and carry third-party terms that do not allow redistribution in every case; raw records are large and name private storage.
- **How to ask:** write to Arthur Perotti at contact@arthurperotti.io with the level you want to reproduce and your affiliation. Access is for research use.
