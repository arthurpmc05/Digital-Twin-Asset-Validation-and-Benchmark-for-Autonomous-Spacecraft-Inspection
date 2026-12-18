# Statistical Decision Standard

Every sampled criterion of the project is read by one implementation, `pipeline/statistics/decision_stats.py`. This page states what that implementation fixes before a result is read and how it turns a table into a reading. At the date of this repository no research question has a verdict under it; the results we publish are labelled gated, descriptive or retrospective instead.

## Contents

- [1. What Is Registered Before The Data](#1-what-is-registered-before-the-data)
- [2. The Three Readings](#2-the-three-readings)
- [3. Tests](#3-tests)
- [4. Looks And Levels](#4-looks-and-levels)
- [5. Families](#5-families)
- [6. Sample Size](#6-sample-size)
- [7. Reading Of Record](#7-reading-of-record)
- [8. Statistics In This Repository](#8-statistics-in-this-repository)
- [9. Running The Self-Check](#9-running-the-self-check)

## 1. What Is Registered Before The Data

A criterion's registration names its independent unit, its per-unit table, its test, its claim, its bar with the derivation of that bar, and its design. The registration is a file whose digest is recorded with every reading, so a reading can be tied to the registration it was read under. Settings that would move a level, the registration or the records a reading is read against are refused outside a declared test.

## 2. The Three Readings

A reading is one of three words, decided from one-sided bounds at the level of the look.

- **Supported:** for a claim that a gap is below a margin, the upper bound lies inside the margin (for a signed gap, both bounds lie within plus and minus the margin). For a claim that a rate or level is above a margin, the lower bound lies above it. For a claim of difference, the lower bound is above zero.
- **Contradicted:** a bound lies wholly on the other side of the margin. For a claim of difference, the upper bound is under the smallest useful effect, which the registration must state.
- **Not resolved:** neither holds. The sample did not decide the claim, and we report it in those words instead of leaning either way.

A sufficiency claim states a margin and a difference claim states a smallest useful effect; the code refuses a registration that gives the wrong one.

## 3. Tests

The registration names one of seven tests, each with a fixed per-unit table.

- **rate:** an exact binomial test of a success rate against a bar, with exact Clopper-Pearson bounds.
- **sign_flip:** an exact or resampled sign-flip test of the mean paired difference.
- **permutation:** a permutation test of the difference of means between two arms.
- **bootstrap:** a bootstrap of a registered statistic (mean, median or mean absolute value), with the cluster structure the registration names.
- **null_draws:** an observed statistic against draws from its own registered null.
- **margin_conjunction:** a conjunction over views of a reading against each view's own margin.
- **tile_overlap:** summed intersection over summed union of tiles.

The resampling tests enumerate exactly where the number of arrangements is at most 65,536 and otherwise draw 10,000 resamples with the project seed, 50; these three values are the standard's defaults and are recorded with every reading. Bounds come from the same test as the p-value.

## 4. Looks And Levels

A criterion registers one of three designs: one look at level 0.05 with no extension; two looks at level 0.025 each; or one look at level 0.025. A second look is taken only under the two-look design and only on the population the registration fixes for it. There is no stopping rule outside these.

## 5. Families

Criteria that answer one question together are read as a family with Holm's step-down method in exact arithmetic: members are ranked by p-value, rank r carries the running maximum of (m - r + 1) times its p-value capped at 1, and a member is rejected at a level exactly when its adjusted p-value is below it.

## 6. Sample Size

The implementation also returns the smallest sample a test can decide with, so a criterion is not registered on a population that cannot reach its level. Examples the code computes: the fewest independent successes with no miss whose exact p-value against a rate bar is below the level, and the fewest pairs at which an exact one-sided sign-flip test can fall below the level.

## 7. Reading Of Record

A reading counts only from a sealed record. The implementation recomputes the reading from the record's own decision files and tables and accepts it only when they agree, so a reading cannot be quoted from a working folder or edited after the fact.

## 8. Statistics In This Repository

`make verify` uses a separate, small implementation in `verify/verify.py` so that a reader can check the published numbers with two common packages: Wilson 95 percent intervals for detection and agreement rates, the exact two-sided McNemar test for paired camera verdicts, Holm's adjustment over the comparisons made, and medians and means of the published per-view tables. These are descriptive summaries of sealed tables. They are not readings under the standard above.

## 9. Running The Self-Check

`make selfcheck` imports `pipeline/statistics/decision_stats.py` as published and compares its exact binomial tail, its Clopper-Pearson bounds, its Holm adjustment, its reading rule and its minimum-sample functions with an independent computation that uses only the Python standard library. It also checks the three published target layers against the adapter schema. It also compares the module's exact binomial power and its exact paired power with full enumerations. It needs only the packages pinned in `requirements.txt`. The published copy of the module sums its exact binomial tails with the standard library, where the project's own copy calls scipy's binomial functions; when scipy is installed the self-check compares the published tails with scipy's and prints each pair. The public entry point `decide()` additionally needs a criterion's registration file and per-unit table, which belong to the sealed records and are not in this repository.
