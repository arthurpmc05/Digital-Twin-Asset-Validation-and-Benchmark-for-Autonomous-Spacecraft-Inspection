# Q1 Registration Text

This is the registration text of Q1-C1, the healthy-twin residual at release level, written at 03:59 PT on December 17, 2026, before any frame of a sampled scene or of the Q3 ladder pilot has been read. It is frozen: no parameter of Q1 changes after this text. It takes `review/verdict_design_v4.md` section 3 (sha256 d9574bff…b43b) as its base, closes what the independent reading of that design left open (`review/verdict_design_v4_attack.md`, sha256 c375eabf…0110: M5, M6 and S7), and applies the rulings of 03:38, 03:46 and 03:53 PT. Every figure below is printed by `q1_registration.py` into `q1_registration.json`. Paths without a root are under `${DT_WORK}/`.

## Contents

- [1. What Differs From Design Section 3](#1-what-differs-from-design-section-3)
- [2. Claim, Null And Unit](#2-claim-null-and-unit)
- [3. Frame And Order](#3-frame-and-order)
- [4. Per-Scene Reading](#4-per-scene-reading)
- [5. Count Rules](#5-count-rules)
- [6. Which Rule Is Registered](#6-which-rule-is-registered)
- [7. Level And p](#7-level-and-p)
- [8. Power](#8-power)
- [9. The Pilot That Chooses The Rule](#9-the-pilot-that-chooses-the-rule)
- [10. Scenes The Q3 Ladder Pilot Renders](#10-scenes-the-q3-ladder-pilot-renders)
- [11. Custody And A Look That Cannot Be Held](#11-custody-and-a-look-that-cannot-be-held)
- [12. Controls And Zero Rows](#12-controls-and-zero-rows)
- [13. What The Sentence May Say](#13-what-the-sentence-may-say)
- [14. Not Verified](#14-not-verified)
- [15. Files And Digests](#15-files-and-digests)

## 1. What Differs From Design Section 3

- **The frame is 47 scenes in 4 families.** 6 scenes that the sealed notebook cannot render are outside it by a rule on record fields alone (section 3). The design's frame held 53.
- **The order was drawn again** on the reduced frame by the same seed rule.
- **The null's count keeps the design's claim.** The design claimed at least 48 of 53 sound (0.906) by excluding 6 unsound. On this frame the null is the largest count whose exclusion claims no smaller a share: 5 of 47, a claim of at least 43 of 47 (0.915). Keeping the count of 6 would have claimed 42 of 47 (0.894), less than the design.
- **The open branch is closed (S7).** Below the last threshold the design returned the choice for a ruling. On this frame no rule that allows 2 not resolved keeps the level, so the second rule is the best count within the frame and is registered there with its chance printed. No branch returns for a ruling.
- **One p for the whole rule.** The rule is chosen by pilot scenes that stand inside the claim's frame. We computed the level of the choice itself, least favourably: 0.012080. That is Q1's p when its rule is met, whichever rule was chosen.
- **The choice counts custody.** A scene whose look cannot be held reads not resolved and counts, and the rule registered is the smallest whose chance of being met, custody included, is at least 0.90.
- **Custody has one figure (M5),** and the chance that custody alone decides the question is printed.
- **The scenes the Q3 ladder pilot renders are named (M6).**
- **Unchanged:** the per-scene reading, A8's numbers, the order's seed rule, the pilot scenes of the families that remain, and the chance of 0.05 for an unsound scene.

## 2. Claim, Null And Unit

- **Claim:** at least 43 of the 47 scenes of the frame are sound, 0.915 of it.
- **Unsound scene:** a scene in which, for at least one measurable member, the median over the registered envelope of the counted-view residual divided by that view's margin is at or beyond 1 in absolute value.
- **Null:** at least 5 of the 47 are unsound, and an unsound scene reads supported over its two looks with chance at most 0.05.
- **Unit and draw:** the scene, by simple random sampling without strata, in the seeded order of section 3.
- **Assumptions written into the claim:** a member's counted views are independent draws from the registered envelope, seeded per record; the readings of different scenes are independent, each scene rendering in its own launches; members that are not measurable are outside the claim and are listed by name and count for each scene; no symmetry is assumed.
- **What the second assumption carries:** if unsound scenes read supported together, a rule fixed at 28 scenes has level 0.0572 and a rule fixed at 38 scenes has level 0.0530. The sentence names the assumption.
- **Population:** JWST only. The four combined scenes (`combined_full`, `combined_full_low`, `combined_p50`, `combined_p90`) are outside the claim and are listed as not measured. The Roman scenes are outside the per-scene reading.

## 3. Frame And Order

- **Release:** `jwst_anomaly_scenes` v6.1, manifest sha256 77478eb6265b7cc6db8bf4608a69804ee9367bc8955aa8d51e02f952d31dffa1, `SCENES.csv` sha256 f00c7f591c3476cb6cad49e0df6d001397cc5283e6df95faed4834d2250bbf66.
- **Single-damage scenes:** every scene of `SCENES.csv` of kind single, 54 scenes (ids digest e0fe73e48e7cc57081783b3ee12faf4416ea24c4a90ecde67a0c98e698dcb0c9). An ids digest is the sha256 of the sorted names, one a line.
- **The sealed control is outside the frame:** `crater_micro_seg03`. Its first look caused amendment A8; its sealed reading under A8 is reported as its own descriptive reading.
- **A scene the sealed notebook cannot render is outside the frame.** The rule, on record fields alone, as the reading tool states it: "a scene passes when, for every healthy capture report of its sealed record whose stage sits in the scene's folder, exactly one distinct release contract of the record (outputs/kit/kit_contract_*_release.json) equals the report's exposure.base on exposure_time_s, tonemap_op, film_iso, f_number, responsivity and srgb_to_gamma, and the launch is MEASURED (healthy_twin_residual_v1.py lines 160 to 205 at the sealed control's commit)". The sealed notebook's contract rule is not changed for Q1.
- **The table:** `contract_match_scenes.csv` (sha256 f654a6015e2ecb9c17ed8c77fe148832dc05d6169cecdd5c7b6e43b47581c849), with its launch table (sha256 0c513c3b6a8be314557432469e5101e3824d5673e1ba39fdcd526b888d5e520e), written by `contract_match.py` (sha256 4cc9e3881453f87c9a22ba4e081cb4651a013011cacf90f611f7ee8166e971a7, job job-number, which renders nothing) and read by us at 03:54 PT on December 17. Of the 54 scenes, 48 pass.
- **It removes 6, every blanket loss scene of the release's single scenes:** `mli_opening_jwst_mli_once_per_10_years_p90` (place 5 of the 54), `mli_opening_jwst_mli_once_per_10_years_p50` (place 22 of the 54), `mli_opening_jwst_mli_once_per_100_years_p50` (place 29 of the 54), `mli_opening_jwst_mli_once_per_100_years_p90` (place 36 of the 54), `mli_opening_jwst_mli_once_per_1_years_p50` (place 40 of the 54), `mli_opening_jwst_mli_once_per_1_years_p90` (place 46 of the 54). In each, the healthy launch was recorded at an exposure of 5.5604914077114115e-05 s and the record's one release contract reads 0.00048828125 s; the only key that differs is `exposure_time_s`. `frame_removed.csv` (sha256 59a112a43cf3d4a403d7def6b4b9011880acc88bc3f3f3885f0a8fa28aa88eaf) holds the fields.
- **What that is:** a limit of the instrument's record, not a finding about the twin. The launches were metered to a shorter exposure than the record's release contract carries, so the registered instrument cannot read these scenes. They are listed as not measured.
- **Not part of Q1:** a reading of these scenes may be registered later as a secondary analysis outside the family of four questions, after the notebook's rule is amended on a request with its control and before any frame of them renders.
- **Frame:** 47 scenes, ids digest f5177a3ea176aef8e8b2e73e08cb6019e38adfba17636a831713902badc9e8a2: 24 film perforation, 16 micrometeoroid crater, 6 membrane or panel tear, 1 segment figure.
- **Order, drawn again:** the frame's scenes by the sha256 of `50|<manifest sha256>|<scene>` ascending, the project seed first. The order is `Q1_ORDER.csv` (sha256 fc30329cd3f2268f2a4ff08676ab5cba01a4b2eb2ca8726189ef151d39b4052d); the digest of its place and scene columns, tab separated, one scene a line, is cbf43236f9c772d55609a87365d33b6131ed66e31c0efc641f9ab045db96b901.
- **Why and when the draw was redone:** the first draw's frame of 53 held scenes the registered instrument cannot read, and a sample that held one would have lost it for a reason unrelated to the twin. The read of all 54 followed the notebook's refusal of the blanket loss pilot scene (job job-number), which computed no residual. The draw was redone at 03:59 PT on December 17, before any look of a scene of any rule's sample existed; the only frames of the frame's scenes being rendered then were the film perforation pilot scene's, which no sample holds. A scene's hash does not depend on the frame, so the 47 scenes keep the order they had among themselves in `scene_sample_v3_frame54.json` (sha256 2444b384…7e6d) and nothing in the redraw could be chosen.
- **Pilot scenes, by rule:** for each family with no look on record that has a scene in the frame, the first scene of that family after place 43 of the 54-scene order, and where there is none, the last scene of that family in the frame's order. They are `perforation_a_jwst_perforation_once_per_1_years_p90` (film perforation, place 39) and `tear_f` (membrane or panel tear, place 40). They are the scenes the first draw named for those families. They stay inside the frame the claim counts and outside every rule's sample.

## 4. Per-Scene Reading

- **The reading:** amendment A6 of `healthy_twin_residual_v1.md` as amended by A7 and A8 (a recorded decision), with nothing changed here. Two looks at 0.025.
- **A8's numbers, which do not depend on the frame:** a view counts for a member where it holds at least 1,971 kept pixels, the ring of the margin's cap, ⌈(4.4172/0.0995)²⌉, in place of 1,024; host cells have twice A6's side; the envelope's draws are seeded from the project seed and the text `<record id>:A8`, and look 2 continues them.
- **Measurable:** a member with at least 6 counted views.
- **Supported:** for every measurable member, both one-sided tests of the counted-view readings against each view's margin reject at 0.025, each p the larger of the exact sign-flip p and the sign-test p.
- **Contradicted:** a member's two-sided p rejects at Holm's level across the scene's measurable members at that look.
- **Not resolved:** anything else. It goes to look 2, and after look 2 it stays not resolved.
- **Why the null's 0.05 holds:** the sign test needs no symmetry and tests the median, and a scene read supported under the larger p is supported by the sign test alone, at 0.025 a look over two looks.

## 5. Count Rules

- **A rule is met** when no sampled scene reads contradicted and at most the allowed number read not resolved. Its sample is the first scenes of the order, the pilot scenes passed over.

| Rule | Sample | Not resolved allowed |
|---|---|---|
| First | 28 scenes, to place 28 | 0 |
| Second | 38 scenes, to place 38 | 1 |

- **How the counts were fixed:** in the order of the rules, each count is the smallest that keeps the least favourable level of the rules so far at or under 0.0125 (section 7).
- **Sample digests (ids):** first 612148def8fdaddb232d4651f6a61ae9e0db3b24a588745c97e24e3d43df2a6c, ending at `perforation_b_jwst_perforation_once_per_1_years_p90`; second 7eba5af5e9c8b818de28ec45bd6cf5008c17c1d3bdc5b940d796cd63caaa404d, ending at `crater_c3_seg00`.
- **Look 1 of each:** 6,192 view pairs in 33 launches; 8,094 view pairs in 43 launches.
- **Families in each sample:** first, 14 film perforation, 8 micrometeoroid crater, 5 membrane or panel tear, 1 segment figure; second, 19 film perforation, 13 micrometeoroid crater, 5 membrane or panel tear, 1 segment figure.
- **No further rule exists within the frame.** A rule that allows 2 not resolved cannot keep the level at any count of the 45 scenes outside the pilot: the smallest least favourable level it leaves is 0.012503, above 0.0125.

## 6. Which Rule Is Registered

- **The choice, fixed now:** the smallest rule whose chance of being met is at least 0.90; where none reaches it, the rule with the largest chance, the smaller sample on a tie. No branch returns for a ruling.
- **The chance of being met** is computed for sound scenes by `q1_registration.py` (function `met`) from three numbers: v, the smallest two-look value of the pilot scenes; w, the smallest look-one value of the pilot scenes, so that a scene calls for its second look with chance 1 - w; and C, the custody above floors that the storage side reads for the selection line, less what the pilot scenes' frames still hold.
- **How custody enters it:** first looks are held in the order of the sample before any second look and stay held, since look 2 is read on the views of both looks; second looks are then held in the order in which they fall due, each taken at the sample's mean look; a look that cannot be held reads not resolved (section 11).
- **With custody for every look,** the choice is the design's: the first rule if v is at least 0.996244, otherwise the second. Those are the values at which each rule's chance is 0.90 when every look is held; the script's chance decides.
- **Where a pilot scene's values cannot be computed,** for any reason, v and w are taken over the pilot scenes whose values can be; where none can, they are the sealed control's 0.9986 and 0.6956, and the selection line says so. The level of section 7 covers any choice.
- **The selection line** prints v, w, C, each rule's chance of being met, the chance that custody alone decides it, and the rule chosen, before any sampled scene renders.

## 7. Level And p

- **Why the choice needs its own level:** the pilot scenes are inside the frame. If some of them are unsound, fewer unsound scenes remain to be drawn, and an unsound pilot scene may also be what moves the choice. A rule's own figure does not cover that.
- **The level, exact:** over the number of unsound scenes among the 2 pilot scenes (hypergeometric in 47), the largest of the rules' chances of being met is taken at each number, so the bound holds however the choice follows the pilot. Custody cannot raise it: custody is not a reading of any sampled scene and can only turn a scene to not resolved. With 5 unsound scenes the level is 0.012080, and with more it is smaller (the largest over every count to 47 is 0.012080).
- **Q1's p when its rule is met is 0.012080,** whichever rule was chosen. It is under Holm's first step of 0.0125 for four questions.
- **Each rule alone, for comparison:** 0.011762 and 0.008611.
- **One scene fewer does not clear:** the first rule at 27 scenes leaves 0.015070; the second rule at 37 scenes leaves 0.013543.

## 8. Power

| Rule | Value for power 0.90 | Power at the control's 0.9986 |
|---|---|---|
| First, 28 | 0.996244 | 0.9615 |
| Second, 38 | 0.985917 | 0.9987 |

- **The second rule below its own value:** 0.824 at 0.98, 0.754 at 0.975, 0.684 at 0.97, 0.548 at 0.96, 0.427 at 0.95, 0.245 at 0.93, 0.095 at 0.9. It is the best count within the frame, and where it is registered at a chance under 0.90 the selection line prints that chance.
- **These powers take every look as held.** Section 11 gives the chances with custody as read.

## 9. The Pilot That Chooses The Rule

- **What renders:** the 2 pilot scenes, each to two looks under section 4. The film perforation scene was rendering when this was written and the membrane or panel tear scene follows; no blanket loss pilot runs, since no blanket loss scene is in the frame.
- **The values of a scene:** its chance of reading supported at look one and over two looks, computed from its member table as `control_scene_chance.py` (sha256 9713191b85c3c0be4fbc16b28bb71f2cb4bc444a1e23ecdcef7743574d137332) computes the control's 0.6956 and 0.9986: the product over measurable members of each member's power at its counted views and measured spread.
- **What the pilot covers, and what that does to the rule's inputs:** v and w are the smallest over 2 scenes, one of each of film perforation and membrane or panel tear, families that hold 30 of the 47 scenes. No crater scene and no segment figure scene is piloted: of the 16 crater scenes the only values on record are the sealed control's, which enter the choice only where no pilot value exists, and of the segment figure scene there are none. A family whose scenes resolve less often than the pilot's would lower the rule's chance below the figure the selection line prints.
- **The pilot scenes' own readings** are reported as descriptive readings and enter no count.

## 10. Scenes The Q3 Ladder Pilot Renders

- **Scenes of every rule's sample:** `crater_band_10y_seg10` (place 10), `crater_c3_seg13_c` (place 13), `crater_band_1y_seg06` (place 19), `crater_c3_seg14` (place 22).
- **Scenes of the larger sample only:** `crater_band_100y_seg06` (place 36), `crater_c3_seg00` (place 38).
- **In the frame and in no sample:** `crater_c3_seg11` (place 44), `crater_c3_seg12` (place 46).
- **What that pilot reads there:** the damage protocol's telephoto views of each scene's crater site, the site window, a displaced healthy window a station and a second healthy frame. A healthy window compares the damaged scene with its twin on host surface away from the damage, which is this question asked by another statistic.
- **What follows for Q1:** no frame of that pilot is read before this text is frozen, nothing in this text may change on account of anything seen there, and the Q1 sentence names these scenes and says that their telephoto views at the crater site were read for another question before Q1's frames rendered.

## 11. Custody And A Look That Cannot Be Held

- **One custody figure:** 591.0 GiB (634,581,417,984 bytes), read at 03:44 PT on December 17. [Left out of this edition: the floors above which that figure is counted, its breakdown by storage pool and root, where the records are kept, and three superseded totals.]
- [Left out of this edition: the range of that figure the pilot scenes' frames were expected to hold while they run; the two rules below take its upper end, 138 GiB.]
- **Layout:** every look in the encoded layout, 0.174513 of the frames' apparent bytes (12,935,013,807 of 74,120,694,196 on the control's 4,572 files, 12,965,836,800 allocated), restored to every sealed digest by two decoders (job job-number). It is custody only; the statistic reads the frames.
- **A look that cannot be held.** A look of a scene renders only once custody for its frames is held. First looks of the sample are held in the order of the sample before any second look; second looks in the order in which they fall due. A sampled scene whose look cannot be held when it falls due reads not resolved and counts against the rule's allowance. It is never dropped, deferred past the read, read from part of its frames or replaced by another scene.
- **First rule, 28 scenes:** first looks 2,797.9e9 bytes apparent as frames and 488.3e9 as held in the encoded layout; both looks at every scene 5,595.7e9 apparent and 976.5e9 as held. Every custody figure below is bytes as held. At the custody read, 28 first looks and 8 second looks are held; custody alone decides the question with chance 0.4928 at the control's second-look share of 0.3044, and sound scenes at the control's values meet the rule with chance 0.4921. With 138 GiB of it held by pilot scenes when the sample starts, 27 first looks are held and the two chances are 1.0000 and 0.0000. Custody alone decides with chance at most 0.05 from 715.0e9 bytes, 80.4e9 more than read; both looks at every scene need 341.9e9 more.
- **Second rule, 38 scenes:** first looks 3,656.8e9 bytes apparent as frames and 638.2e9 as held in the encoded layout; both looks at every scene 7,313.6e9 apparent and 1,276.3e9 as held. Every custody figure below is bytes as held. At the custody read, 37 first looks and 0 second looks are held; custody alone decides the question with chance over 0.9999 at the control's second-look share of 0.3044, and sound scenes at the control's values meet the rule with chance under 0.0001. With 138 GiB of it held by pilot scenes when the sample starts, 27 first looks are held and the two chances are 1.0000 and 0.0000. Custody alone decides with chance at most 0.05 from 890.1e9 bytes, 255.5e9 more than read; both looks at every scene need 641.7e9 more.
- **The share moves it:** for the first rule at the custody read, custody alone decides with chance 0.4928 at a share of 0.3044, 0.0900 at a share of 0.2, 0.0012 at a share of 0.1, 0.8515 at a share of 0.4. The share of 0.3044 rests on one scene, the control: one less its look-one chance of 0.6956.
- **What the choice of section 6 gives today, at the control's values:** the rule of 28 scenes, 0 not resolved allowed, with a chance of being met of 0.4921. No rule reaches 0.90 at the custody read: custody holds the expected need, not the need (M5 stands). We say so here instead of registering a question whose custody is expected to decide it without saying so.
- **What would change it:** 80.4e9 bytes more of custody, clear of the pilot scenes' frames, before the first sampled scene renders; or pilot look-one values that put the second-look share near 0.10, which the selection line will show.
- **A lighter second look, proposed and not assumed.** Second looks are already counted in the encoded layout. A7 reads look 2 for the members not resolved at look 1 only (`healthy_twin_residual_v1.md` lines 98 and 144), so a second look could keep, for each of its views, only the frame tiles those members' kept pixels fall in. We have not measured what that saves. Its check would be: on a sealed look of the control, the member table and every plotted array recomputed from the reduced objects equal the sealed ones by digest, and the reduced objects are read cold by a second decoder. It would be an amendment of the evidence layout with its own line before any sampled scene renders.

## 12. Controls And Zero Rows

- **Planted fault:** A6's own plant, twice each view's margin on 20 units of the crater control, must read contradicted. A plant of once the margin on a pilot scene of another family must not read supported. At release level, the scene table with one more sampled scene than a rule allows replaced by planted copies must not meet that rule.
- **True null:** the sealed control reads supported; a table with every sampled scene supported meets each rule.
- **Zero rows:** a scene with no counted view reads not resolved; a scene whose run did not finish counts as not resolved and is never dropped; a contradicted scene is never one of those allowed.
- **Controls can only withhold.** Until they pass, Q1's p is withheld and counted as 1.

## 13. What The Sentence May Say

- **If met:** "Of the 47 single-damage scenes of the release in four families (film perforation, micrometeoroid crater, membrane or panel tear, segment figure) that the registered instrument can read, outside the scene whose first look set the reading's area, n drawn in a seeded order read supported, all or all but k, which excludes 5 or more unsound scenes at p = 0.0121; the rule and its count were chosen by 2 further scenes of the 47 and by the custody held, and the p covers that choice."
- **It says of the scenes left out:** "The 6 blanket loss (MLI opening) scenes could not be read by the registered instrument, because their launches were metered to a shorter exposure than the record's release contract carries; that is a limit of the instrument's record, not a finding about the twin. The four combined scenes, which hold 54 percent of the release's view pairs, were not measured."
- **It also says:** both assumptions of section 2; the measurable members beside the members of each scene; the scenes of section 10; and the chance of being met the rule had at its selection.
- **If not met:** the scenes that read not resolved or contradicted by name, any that read not resolved for custody said so, and no claim about the release.

## 14. Not Verified

- The encoded layout's cold read has not been run. It governs custody, not the statistic.
- The custody figure is the reading told to us at 03:46 PT; we did not read that storage ourselves.
- That no look of a sampled scene existed when the draw was redone, and that the perforation pilot scene was rendering, are as told to us; we opened no launch.
- We read the contract table and its tool; we did not run the tool or open a record's contract ourselves.
- A second look is taken to be as large as a first, and second looks are counted at the sample's mean look. A second look also carries the protocol's closer views (`healthy_twin_residual_v1.md` line 102), which we did not size; where they add frames, custody decides more often than section 11 prints.
- The pilot scenes' tables do not exist yet, so no value is known and no rule is selected.
- The level of section 7 takes the hash order as a random order with respect to which scenes are unsound, and takes the pilot scenes' tables and the custody held as independent of the sampled scenes' readings.
- The 54 percent of section 13 is the design's figure (section 8) for the release of 58 scenes; we did not recompute it here.

## 15. Files And Digests

- **In `q1_registration/`:** `q1_registration.py` (sha256 8a7f652cecfd8a6de9dd023945bbffd833416b1d6fc73c97a0de1ab22e6ea483), `q1_registration.json` (28941b29b7ec161087da76701be11b2469fe2209c4c90d8e1517728807fa1952), `Q1_ORDER.csv` (fc30329cd3f2268f2a4ff08676ab5cba01a4b2eb2ca8726189ef151d39b4052d), `write_registration.py`, which writes this text from the json (2dabbfb5647a4439a749b3b6d876f36e4738e7d1436e24f16366c1a91e6e2dae), `frame_removed.csv` (59a112a43cf3d4a403d7def6b4b9011880acc88bc3f3f3885f0a8fa28aa88eaf) and `frame_table_note.json` (0deaac98b25cc2c5ddb17460211b3a7c314720e1e89930342a155227629d2e8a).
- **Earlier work files of this text, kept and superseded:** `q1_rule_ladder.py`, `q1_selection_level.py`, `q1_menu_level.py` and `q1_custody.py` with their outputs, all on the 53-scene frame; the last took the records pool as custody.
- **Read, not ours:** the contract table, its launch table and its tool; `healthy_twin_residual_v1.md` lines 82 to 98 and 140 to 155; `review/verdict_design_v4_attack.md` M5, M6 and S7; `summary.json` of job job-number.
- **Run directly, no card and no job:** exact arithmetic, under ten seconds.
