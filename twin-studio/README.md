# Twin Studio, Recorded Copy

This folder is a recorded copy of Twin Studio, the application of the Digital Twin Asset Benchmark for spacecraft inspection. It opens on your own computer with no connection to the project's workstation: the same pages, drawn by the application's own client, over a recording of the answers its public site gives.

## Contents

- [Open It](#open-it)
- [What It Was Recorded From](#what-it-was-recorded-from)
- [What The Copy Holds](#what-the-copy-holds)
- [What It Refuses](#what-it-refuses)
- [How It Was Recorded](#how-it-was-recorded)
- [Known Limits](#known-limits)
- [Check The Copy](#check-the-copy)
- [Where It Came From](#where-it-came-from)
- [What Stays On The Project's Own Site](#what-stays-on-the-projects-own-site)

## Open It

You need Python 3.9 or later and a web browser. Nothing is installed and nothing is downloaded.

In this repository the copy is the folder `twin-studio/`; run the launcher there.

```
python3 serve.py
```

The launcher prints the address to open, `http://127.0.0.1:7870/` unless you name another port with `TWIN_STUDIO_SNAPSHOT_PORT`. It listens on your own computer only and stops with Ctrl+C.

## What It Was Recorded From

- **Evidence:** The evidence in this copy is the project's evidence library as built on December 18, 2026, the library installed with the application when the copy was recorded. Results recorded after that day are not in it. A refreshed copy follows the application's update.
- **Library:** built 2026-12-18T19:20:00Z at commit `a2ee1c91a057`.
- **Application:** commit `d03d22274c9f`.

## What The Copy Holds

- **`serve.py`:** the launcher, written with the Python standard library alone. It serves the client and the recording and reaches no other machine.
- **`web/`:** the application's client as built from its source for a public audience. The live view's streaming library is not in it, because a copy for outside readers has no live scene.
- **`THIRD_PARTY_LICENSES`:** every third-party package whose code is in the client, with the licence it states and the text of its licence file.
- **`snapshot/index.json`:** every address the client may ask for and the file that answers it, with the refusals the application gave. Under `source` it names the commit of the application, the build time and commit of the evidence library the copy was recorded from, and the sentence this page states about them.
- **`snapshot/manifest.csv`:** one row for every recorded answer: its route, size and SHA-256 digest, and whether its file is placed in this copy. A PNG picture is written without the chunks that hold the date and time its file was made or text its writing program left in it; the row of a picture that held one gives the digest of the file as placed and, under `source_sha256`, the digest of the file the application served.
- **`snapshot/files/`:** the recorded answers and the pictures and films they name, byte for byte as the application served them, but for those chunks.
- **`MANIFEST.csv`:** one row for every other file of this folder: its path, size and SHA-256 digest.
- **`PROVENANCE.json`:** when and from which version of the application the copy was recorded, the counts of its files, and what was added when it was placed in this repository.
- **`check_copy.py`:** the check of this folder against those two files and against the digest recorded with each answer, written with the Python standard library alone.
- **`trim_report.json`:** the report of the step that chose which recorded files are placed here: the size it was allowed, and the files and bytes placed and left out in each class of file.

Every page of the application is here. The pictures and films a page shows when it opens are placed in this copy; some larger files deeper in the pages are listed in the index but not placed, and the page shows one sentence where such a file would be.

## What It Refuses

The copy is read-only. Starting an experiment, a live scene or a check answers with the application's own sentence that it is in Read-Only mode. Pages of the project's internal site, such as its test runs, answer with the application's own refusal. Photographs of the hardware taken by other parties are not shown; the pages that compare a photograph with the models show the models drawn through the photograph's camera.

## How It Was Recorded

We ran the application in its public mode, where it withholds every name of the workstation, and read every read-only answer and every file those answers name. No answer was edited afterwards: what the copy shows is what the application served. One rule applies as a file is written: a PNG picture is written without the chunks that hold the date and time its file was made or text its writing program left in it, with every pixel and every other byte unchanged.

## Known Limits

- **Webb solar array:** On two of the five panels of the Webb solar array, every version of the Webb scene up to version 7, and every release built on them (damage scenes, thermal states, mission scene), carries the silver blanket film on the Sun-facing face and the solar-cell material on the panel edges. The assignment came with the model file that NASA distributes; our construction assigns materials by source name, and no validation check read which way a face points. In versions 5 and 6 of the thermal states the Sun-facing faces of the two film-faced panels read 243.64 and 243.28 K, against 368.05 to 369.96 K on the three cell-faced panels. A corrected version of the Webb scene, release 7.1, was published on 2026-12-17; the thermal states, the damage scenes and the mission scene are not yet rebuilt on it, and every result read before 2026-12-17 was read on the uncorrected scenes.
- **Lighting presets:** On Webb the presets `mirror_specular` and `grazing_relief`, and on Roman the preset `mirror_specular`, are diagnostic stress lighting the telescope cannot fly; they are kept as stress conditions. Webb's `sunshield_backlit` lighting, in every release up to 7, is lighting at an attitude Webb cannot take: its Sun sits at a solar elongation of 133.97 deg, inside the 85 to 135 deg field of regard, at a roll of -26.87 deg about the boresight, outside the roll Webb's attitude allows; release 7.1, published on 2026-12-17, corrects it. On Roman release 9, the presets `mirror_specular` and `sunshield_backlit` place the Sun 52.3 and 49.1 degrees from the boresight, outside the 54 to 126 degree field of regard, while `grazing_relief` places it at 88.9 degrees and roll -7.5 degrees, inside it, so grazing sunlight is lighting Roman can fly; release 9.1 moves the backlit Sun to 125.31 degrees at roll 0, inside the field of regard (each angle computed from the preset's authored Sun direction in Roman's mission frame; the computation and the sealed record of release 9.1 are available on request, as below). Each Roman render in this copy is captioned with the release it was drawn from. The pages of this copy show renders under these presets under the names the application gave them when the copy was recorded, in words mirror glint, grazing sunlight and the backlit flight light; the caption beside the lead of the Webb Lighting page states the Webb part.

## Check The Copy

```
python3 check_copy.py
```

The check reads every file of this folder and prints one line for each of its three parts. It needs Python 3.9 or later and nothing else, and it ends with status 0 when nothing fails. From the root of the repository the same check is `make verify-copy`.

- **Against the list of files:** this folder holds 9,410 files and 656,629,123 bytes, the largest of 38,306,298 bytes, and each file other than the list is a row of `MANIFEST.csv` with its size and SHA-256 digest.
- **Against the recording:** `snapshot/manifest.csv` has 15,289 rows: 14,879 with status 200 and a body, and 410 with another status (403, 404 or 422), which are the application's refusals and its statements that nothing is there. 10,067 of the answers are placed here as 9,332 files (8,529 data answers, 790 pictures and 13 films), and each is read again and compared with the size and digest recorded for it; 4,812 answers, 4,783 files of 3,163,095,741 bytes, are listed and not placed.
- **Against this page:** the counts above are those of `PROVENANCE.json`, and the check fails when a file is added, removed or changed, or when this page and the files disagree.

## Where It Came From

- **Recorded:** 2026-12-19T00:05:23Z, as `snapshot/index.json` states it, with these fields of the application: application Twin Studio, version 1.0.0, mode showcase, audience public, library built December 18, 2026; interface: schema twin-studio-api-v1, revision 3.
- **Placed unchanged:** every file of the copy is here byte for byte as the recording wrote it, except this page, which is the copy's own page with the sentences about this repository added. `PROVENANCE.json` holds the size and SHA-256 digest of the page as recorded.
- **Added here:** `MANIFEST.csv`, `PROVENANCE.json` and `check_copy.py`.
- **Licences:** the `LICENSE` file at the root of the repository states the licence of each part of this folder; the third-party packages in `web/` keep the licences that `THIRD_PARTY_LICENSES` lists.

## What Stays On The Project's Own Site

The application's server, its evidence library and its sealed records are not part of this copy. They are available on request from the project: contact@arthurperotti.io.
