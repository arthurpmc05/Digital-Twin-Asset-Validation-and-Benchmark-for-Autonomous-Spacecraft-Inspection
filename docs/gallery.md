# Gallery

Every picture here was rendered by the project from its own scenes. Each has a sidecar beside it in `media/images/` and a row in `media/PROVENANCE.csv` naming the sealed record or published release it came from, the file inside it and both digests. Pictures are simulated; none is a photograph of a spacecraft. This page holds the pictures of release 1.0 with their notes. Of these, one frame through the inspector's telephoto camera is shown and no presentation still of either telescope. The pictures added in release 1.0.1, among them presentation stills of both telescopes, one frame through the inspector's navigation camera and screenshots of Twin Studio, are shown in the [README](../README.md); each has its sidecar and its row like those here.

## 1. Webb primary mirror edge, three gold segments beside the stray-light baffle and a secondary-mirror support strut, from a keep-out station

![Webb primary mirror edge, three gold segments beside the stray-light baffle and a secondary-mirror support strut, from a keep-out station](../media/images/hero_webb_primary_mirror_telephoto_camera.png)

- **Kind:** frame through an inspector instrument.
- **Scene:** jwst_inspect_scene v7 with inspector release 4 and its four floodlights and four spotlights on, lighting preset sunshield_backlit.
- **Camera:** inspector telephoto camera (port), 2464 by 2056 pixels, 150 mm lens.
- **Renderer:** the three launches the frame sums (the preset's Sun, the floodlights and the spotlights) each read back path tracing at 1024 samples per pixel, the denoiser on and the path-tracing result cache on.
- **Source:** authors' records, available on request; the sealed run record and the file inside it are named in this picture's row of `media/PROVENANCE.csv`.
- **Note:** A simulated frame of the digital twin, not a photograph of the observatory. No telescope part in the frame is directly sunlit. Of the light on the gold, 0.66 is the floodlights', 0.01 the spotlights' and 0.33, a third, is sunlight reflected off the inspection vehicle: hiding the vehicle in the navigation view from the same station removed the Sun's light on the mirror, a test not repeated through the telephoto camera. That Sun is the preset sunshield_backlit's, which lights Webb at an attitude it cannot take: 133.97 degrees from the boresight, inside the field of regard, but at a roll of -26.87 degrees, outside the allowed roll (docs/results.md, section 2.6); it is corrected in release 7.1, published on 2026-12-17, and this frame was not rendered under the corrected Sun. One exposure, rendered before the inspector's two-exposure bracketing was adopted. The baffle, the strut and a small block behind the segments are flat-shaded without surface texture.
- **Credit:** Geometry derived from NASA's James Webb Space Telescope model (NASA, public domain).

## 2. The inspection vehicle, release 6.2, from three-quarters ahead

![the inspection vehicle, release 6.2, from three-quarters ahead](../media/images/inspector_release_6_2_three_quarter.png)

- **Kind:** presentation still.
- **Scene:** inspector_microsat v6.2.
- **Camera:** a presentation camera placed outside the vehicle, since the vehicle cannot image itself; not one of the inspector's instruments; 50 mm lens, 8.254 m from the vehicle.
- **Renderer:** path traced, 1024 samples per pixel, denoiser on, ACES tone mapping; presentation lighting, not mission lighting: the calibrated Sun turned toward the camera for the view, with a uniform white dome fill that is invisible to the camera.
- **Source:** authors' records, available on request; the sealed run record and the file inside it are named in this picture's row of `media/PROVENANCE.csv`.
- **Copy:** made from the 3840 by 2160 master, cropped to the box [1307, 47, 2536, 2113] (left, top, right, bottom) and reduced to 1142 by 1920 with a Lanczos filter; the master's digest is in the sidecar.
- **Note:** A render of the vehicle model, not hardware, and not a frame from any instrument: a presentation view under presentation lighting. The record's own caption: "Inspector release 6.2 from three-quarters ahead, its two arms carrying the solar wings, the floodlights and the thrusters either side of the bus".
- **Credit:** Rendered by the authors from the project's scenes.

## 3. The camera block of the inspection vehicle, release 6.2

![the camera block of the inspection vehicle, release 6.2](../media/images/inspector_release_6_2_camera_block.png)

- **Kind:** presentation still.
- **Scene:** inspector_microsat v6.2.
- **Camera:** a presentation camera placed outside the vehicle, since the vehicle cannot image itself; not one of the inspector's instruments; 85 mm lens, 4.891 m from the vehicle.
- **Renderer:** path traced, 1024 samples per pixel, denoiser on, ACES tone mapping; presentation lighting, not mission lighting: the calibrated Sun turned toward the camera for the view, with a uniform white dome fill that is invisible to the camera.
- **Source:** authors' records, available on request; the sealed run record and the file inside it are named in this picture's row of `media/PROVENANCE.csv`.
- **Copy:** made from the 3840 by 2160 master and reduced to 1920 by 1080 with a Lanczos filter; the master's digest is in the sidecar.
- **Note:** A render of the vehicle model, not hardware, and not a frame from any instrument: a presentation view under presentation lighting. The record's own caption: "The camera block of inspector release 6.2: the telephoto, navigation, multispectral and thermal cameras and the four spotlights".
- **Credit:** Rendered by the authors from the project's scenes.

## 4. The inspection vehicle, release 6.2, from the front

![the inspection vehicle, release 6.2, from the front](../media/images/inspector_release_6_2_front.png)

- **Kind:** presentation still.
- **Scene:** inspector_microsat v6.2.
- **Camera:** a presentation camera placed outside the vehicle, since the vehicle cannot image itself; not one of the inspector's instruments; 50 mm lens, 8.058 m from the vehicle.
- **Renderer:** path traced, 1024 samples per pixel, denoiser on, ACES tone mapping; presentation lighting, not mission lighting: the calibrated Sun turned toward the camera for the view, with a uniform white dome fill that is invisible to the camera.
- **Source:** authors' records, available on request; the sealed run record and the file inside it are named in this picture's row of `media/PROVENANCE.csv`.
- **Copy:** made from the 3840 by 2160 master and reduced to 1920 by 1080 with a Lanczos filter; the master's digest is in the sidecar.
- **Note:** A render of the vehicle model, not hardware, and not a frame from any instrument: a presentation view under presentation lighting. The record's own caption: "Inspector release 6.2 from the front, its sensor face toward the camera: the telephoto, navigation, multispectral and thermal cameras, the four camera-block spotlights and the four arm floodlights".
- **Credit:** Rendered by the authors from the project's scenes.

## 5. Modelled surface temperature of the Webb twin, Sun side from below

![modelled surface temperature of the Webb twin, Sun side from below](../media/images/webb_surface_temperature.png)

- **Kind:** data rendering.
- **Scene:** Webb twin with its per-face thermal state.
- **Camera:** presentation camera, not an inspector thermal camera.
- **Renderer:** mesh ray cast of the per-face temperature, primary visibility, no shading.
- **Source:** authors' records, available on request; the sealed run record and the file inside it are named in this picture's row of `media/PROVENANCE.csv`.
- **Note:** A modelled steady state from our radiative model, not flight telemetry. The colour scale is the one drawn in the picture.
- **Credit:** Geometry derived from NASA's James Webb Space Telescope model (NASA, public domain).

## 6. Modelled surface temperature of the Roman twin, Sun side

![modelled surface temperature of the Roman twin, Sun side](../media/images/roman_surface_temperature.png)

- **Kind:** data rendering.
- **Scene:** Roman twin with its per-face thermal state.
- **Camera:** presentation camera, not an inspector thermal camera.
- **Renderer:** mesh ray cast of the per-face temperature, primary visibility, no shading.
- **Source:** authors' records, available on request; the sealed run record and the file inside it are named in this picture's row of `media/PROVENANCE.csv`.
- **Note:** A modelled steady state from our radiative model, not flight telemetry.
- **Credit:** Geometry derived from NASA's Nancy Grace Roman Space Telescope model (NASA, public domain).

## 7. The Webb twin's materials on test spheres

![the Webb twin's materials on test spheres](../media/images/webb_material_swatches.png)

- **Kind:** presentation still.
- **Scene:** material library of the Webb twin.
- **Camera:** presentation camera.
- **Renderer:** path traced, 1024 samples per pixel, denoiser on.
- **Source:** authors' records, available on request; the sealed run record and the file inside it are named in this picture's row of `media/PROVENANCE.csv`.
- **Note:** Dark spheres are dark materials (black Kapton and similar), not unlit ones.

## 8. Distance from the path-traced reference against samples per pixel and against delivered seconds per frame, 36 Webb views

![distance from the path-traced reference against samples per pixel and against delivered seconds per frame, 36 Webb views](../media/images/rendering_fidelity_against_cost.png)

- **Kind:** plot.
- **Scene:** jwst_inspect_scene v7.
- **Camera:** not applicable.
- **Renderer:** not applicable.
- **Source:** authors' records, available on request; the sealed run record and the file inside it are named in this picture's row of `media/PROVENANCE.csv`.
- **Note:** The numbers behind this plot are in evidence/tables/rendering/. Its 36 views are 12 camera poses under three Sun presets, none of them a Sun Webb flies: mirror_specular and grazing_relief are each a diagnostic stress lighting that Webb cannot fly, and sunshield_backlit is a preset whose Sun in the published Webb releases lights Webb at an attitude it cannot take, its roll outside the allowed roll (docs/results.md, section 2.6).

## 9. Card-hours of every job of the research, by study and by what became of the job

![card-hours of every job of the research, by study and by what became of the job](../media/images/compute_by_study.png)

- **Kind:** plot.
- **Scene:** not applicable.
- **Camera:** not applicable.
- **Renderer:** not applicable.
- **Source:** authors' records, available on request; the sealed run record and the file inside it are named in this picture's row of `media/PROVENANCE.csv`.
- **Note:** Accounting window 2026-09-08 to 2026-12-03. Totals by scope are in evidence/tables/compute/.

## 10. Film: The Webb twin separating into its labelled component classes and closing again

File: [`media/films/webb_exploded_view.mp4`](../media/films/webb_exploded_view.mp4).

- **Scene:** Webb twin of late October 2026.
- **Encoding:** H.264, constant rate factor 22, encoded again from the published film at 1080 by 1080; no audio.
- **Source:** authors' records, available on request; the published release and the file inside it are named in the film's row of `media/PROVENANCE.csv`.
- **Note:** Staged on the release of late October 2026; an exploded view is a presentation device, not a physical state.
