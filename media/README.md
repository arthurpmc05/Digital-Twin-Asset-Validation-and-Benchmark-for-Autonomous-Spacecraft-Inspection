# Media

Pictures and one film rendered by the project from its own scenes. None is a photograph of a spacecraft and none contains a third-party photograph.

## Contents

- [1. Files](#1-files)
- [2. Kinds Of Picture](#2-kinds-of-picture)
- [3. Provenance](#3-provenance)
- [4. Bytes And Metadata](#4-bytes-and-metadata)
- [5. Replacing A Picture](#5-replacing-a-picture)

## 1. Files

- **`images/`:** each picture as a PNG with a JSON sidecar of the same name.
- **`films/`:** one film as an MP4 with its sidecar.
- **`PROVENANCE.csv`:** one row per file.

The pictures are shown with their notes in `docs/gallery.md`.

## 2. Kinds Of Picture

- **Frame through an inspector instrument:** rendered through one of the inspection vehicle's cameras from a station outside the keep-out region, with the vehicle's lamps on. These are the only pictures that show what the inspector sees.
- **Presentation still:** rendered through a free camera under presentation lighting, not mission lighting, to show an object whole. The pictures of the inspection vehicle are of this kind, since the vehicle cannot image itself. Not evidence of visibility.
- **Diagnostic view:** a magnified view of a damage site, closer than any inspection station.
- **Figure:** a plot or an annotated figure written by a run or published with a release. The numbers behind each plot are in `evidence/tables/`.
- **Temperature map:** modelled surface temperature drawn on the geometry. Not a frame through the thermal cameras.

## 3. Provenance

Each sidecar and each row of `PROVENANCE.csv` records the subject, the scene release, the camera, what the source records about the renderer, the pixel size, the sealed record or published release the file comes from, the file inside it, its SHA-256 as that source's manifest holds it, the digest of that manifest, the credit, and a note on what the picture does not show. Where a picture is a copy made from a larger master, the row also records the master's pixel size, the crop box and the resampling. The film comes from a figure set staged for an earlier briefing in late October 2026; its note says so, and it is not used as a leading item.

## 4. Bytes And Metadata

A picture whose source file carries no metadata is the source file's own bytes: its SHA-256 here equals the source digest. A picture whose source file carried a metadata field was written again as a bare PNG after checking that every pixel is identical, and its row records both digests and what was removed. Three pictures, those of the inspection vehicle, are copies made for the page from 3840 by 2160 masters: one is cropped to the box its row gives, all three are reduced to 1920 pixels on the long side with a Lanczos filter, and each is written as a PNG without metadata. For these the source digest in the row is the master's, and the picture's own digest differs from it. No other picture is cropped or scaled, and none is retouched. The film was encoded again at a smaller size with its container tags removed; its sidecar gives the settings and both digests.

## 5. Replacing A Picture

Every reference to a picture in this repository goes through its file name, and every fact about it is in its one row and its sidecar. Replacing a picture with a later capture is a change to that file, its sidecar and its row.
