# Summary Of The Second Addendum To The Q1 Registration

The registration of the first question has a second addendum, written at 07:30 Pacific time on December 17, 2026, the day of the registration. Its frozen text has SHA-256 f33260d34cf155b4c8ac5b5e3bbd4fdd2725a9f3ee1c681dde3eabbcf664fe11 and is written to the registration whose frozen text has SHA-256 4a32829015c1b0355c0b92953bd6d9e6d130eb58ae5606fac228a021e059f852. This page is our summary of it and not an edition of it. Every figure below is quoted from the frozen text, and `make verify` recomputes none of them.

## Contents

- [1. What It Is](#1-what-it-is)
- [2. Bytes Under The Layout](#2-bytes-under-the-layout)
- [3. Section 11 Under The Layout](#3-section-11-under-the-layout)
- [4. Custody's Target](#4-custodys-target)
- [5. When It Holds](#5-when-it-holds)
- [6. Not Verified](#6-not-verified)
- [7. What Is Left Out](#7-what-is-left-out)

## 1. What It Is

- **No parameter changes:** the addendum states of itself, "The frozen text is not edited and no parameter of Q1 changes."
- **What it restates:** section 11 of the registration, on custody, for a layout in which only the files the sealed reader opens are held, whole and encoded. The registration's own layout holds every file.

## 2. Bytes Under The Layout

- **The layout's share of a look, on the control:** 1,944 of the sealed manifest's 4,572 files are held, 12 a view, 5,425,812,033 bytes as held of 12,935,013,807 (0.41947) and 32,863,988,563 bytes apparent of 74,120,694,196 (0.44338). Bytes as held are the sizes of the encoded objects; apparent bytes are the files once decoded.
- **As allocated:** where it was measured, the encoded objects took 12,965,836,800 bytes allocated for 12,935,013,807 (1.0024). The figures on this page are sizes, as in the frozen registration.
- **A second look is taken as large as a first,** 1.000 of it on the control in view pairs, as the first addendum finds. Closer views would add to it as the first addendum's section 3 bounds.
- **28 scenes, 0 not resolved allowed:** first looks 204.8e9 bytes as held and 1,240.5e9 apparent; both looks of every scene 409.6e9 as held (381.5 GiB) and 2,481.1e9 apparent. With every file held, the frozen registration's layout, both looks are 976.5e9 as held.
- **38 scenes, 1 not resolved allowed:** first looks 267.7e9 bytes as held and 1,621.4e9 apparent; both looks of every scene 535.4e9 as held (498.6 GiB) and 3,242.7e9 apparent. With every file held, both looks are 1,276.3e9 as held.

## 3. Section 11 Under The Layout

- **How it is computed:** the frozen function `met` of `q1_registration.py` is run as written, at the control's values (0.9986 for both looks, 0.6956 at look one), with each look at 0.41947 of its bytes.
- **Custody clear of the pilot scenes' frames, 28 scenes:** 28 first looks and 28 second looks held, 174.7e9 to spare; custody alone decides with chance 0; met with chance 0.9615.
- **Custody clear of the pilot scenes' frames, 38 scenes:** 38 first looks and 38 second looks held, 48.9e9 to spare; custody alone decides with chance 0; met with chance 0.9987.
- **For comparison, every file held, 28 scenes:** 28 first looks and 4 second looks held; custody alone decides with chance 0.9571; met with chance 0.0422.
- **For comparison, every file held, 38 scenes:** 33 first looks and 0 second looks held; custody alone decides with chance 1.0000; met with chance 0.
- **What these lines are:** they show what the layout changes at the control's values, with custody as it was read when the addendum was written. The choice between the two rules is made from the pilot scenes' values and the custody read at that time, as section 6 of the registration has it.

## 4. Custody's Target

- **Under the layout the target is the bytes that hold both looks of every scene:** 409,619,790,863 (381.5 GiB) for the rule of 28 scenes and 535,369,410,276 (498.6 GiB) for the rule of 38, clear of the pilot scenes' frames. While the choice of rule is open the larger is the target.
- **What it replaces:** 714,955,338,700 bytes (665.9 GiB), the registration's need for the first rule at a chance of 0.05 that custody alone decides, and 890.1e9 for the second. Those figures stand for the layout that holds every file.
- **With both looks of every scene held, custody decides nothing:** its chance of deciding the question alone is 0 and the chance of being met is the rule's power at the pilot's values.

## 5. When It Holds

- **Its condition:** the addendum holds only once the amendment that sets this layout is recorded, before the choice of rule and before the first sampled scene renders. If the amendment is not recorded, the registration and the first addendum stand and the second addendum is void.
- **The arrangement was adopted on December 17, 2026:** the project's decision record holds the amendment's line, dated that day. The amendment's text is not in this repository.
- **The amendment's check on the control, as the addendum reports it:** each held file decodes to the digest in the sealed frame manifest by a second decoder, and the sealed reader, observed on the control's whole capture, opens no file outside the held list. Both passed.

## 6. Not Verified

The addendum states these limits of itself.

- **One scene:** the share of a look that the held files make, and the size of a second look, rest on the control alone.
- **Room while reading:** the room a look needs while its whole frames are read is not counted, here as in the registration.
- **Allocation:** what the held objects take as allocated where the looks will be kept is not measured; the one figure on record was measured elsewhere.
- **The pilot scene's frames** were sized by file sizes while the scene was still rendering; its look was not complete.

## 7. What Is Left Out

The full text also records storage readings of the build workstation, which are not published. It is available on request.
