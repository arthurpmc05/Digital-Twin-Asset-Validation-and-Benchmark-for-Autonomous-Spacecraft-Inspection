"""Compare the published decision statistics with an independent computation that uses only the standard library."""
from __future__ import annotations

import importlib.util
import math
import sys
from fractions import Fraction
from pathlib import Path

HERE = Path(__file__).resolve().parent
TOLERANCE = 1e-12  # largest accepted absolute difference between the two computations
BOUND_TOLERANCE = 1e-6  # the published bounds are found by bisection, so they are compared more loosely
LIBRARY_TOLERANCE = 1e-9  # largest accepted relative difference from scipy's binomial functions, when scipy is installed
LEVEL = 0.05  # the one-look level of the standard
DESIGN = "one_look"  # the design whose level is LEVEL
BISECTIONS = 80  # halvings of the independent bisection, more than a float can resolve
CASES = ((13, 13), (3, 24), (0, 12), (4, 6), (92, 96), (7, 7))  # successes and units, the shapes of the tables in evidence/
LARGE_CASES = ((1940, 2000, (0.95, 0.97)), (30, 2000, (0.01, 0.02)))  # successes, units and rates beyond the trials at which a float sum of binomial terms overflows
RATES = (0.5, 0.9)  # the rates each tail of CASES is taken against
POWER_CASES = ((30, 0.99, 0.9), (59, 0.999, 0.95))  # units, true rate and null rate of the exact binomial power
PAIRED_CASES = ((12, 0.5, 0.125), (20, 0.3, 0.05))  # units, chance of +1 and chance of -1 of the exact paired power


def load():
    """Import the published module from its file, without installing anything."""
    spec = importlib.util.spec_from_file_location("decision_stats", HERE / "decision_stats.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules["decision_stats"] = module
    spec.loader.exec_module(module)
    return module


def chance(first: int, last: int, n: int, p: float) -> float:
    """The chance that a binomial count lies in first..last, every term from direct powers of the rate's exact fraction."""
    rate = Fraction(p)
    num, den = rate.numerator, rate.denominator
    total = sum(math.comb(n, k) * num**k * (den - num) ** (n - k) for k in range(first, last + 1))
    return float(Fraction(total, den**n))


def upper_tail(successes: int, n: int, p: float) -> float:
    """Probability of at least this many successes."""
    return chance(successes, n, n, p)


def lower_tail(successes: int, n: int, p: float) -> float:
    """Probability of at most this many successes."""
    return chance(0, successes, n, p)


def bisect(inside, lo: float, hi: float) -> float:
    """The boundary between a rate where the condition fails and one where it holds."""
    for _ in range(BISECTIONS):
        mid = (lo + hi) / 2
        lo, hi = (lo, mid) if inside(mid) else (mid, hi)
    return (lo + hi) / 2


def clopper_pearson(successes: int, n: int, level: float) -> tuple[float, float]:
    """Exact one-sided bounds of a rate at the level each."""
    lower = 0.0 if successes == 0 else bisect(lambda r: upper_tail(successes, n, r) >= level, 0.0, 1.0)
    upper = 1.0 if successes == n else 1.0 - bisect(lambda r: lower_tail(successes, n, 1.0 - r) >= level, 0.0, 1.0)
    return lower, upper


def holm(ps: list[Fraction]) -> list[Fraction]:
    """Holm's step-down adjusted p-values in the input order."""
    m, out, running = len(ps), [Fraction(0)] * len(ps), Fraction(0)
    for rank, i in enumerate(sorted(range(m), key=lambda j: ps[j])):
        running = max(running, min(Fraction(1), (m - rank) * ps[i]))
        out[i] = running
    return out


def rate_power(n: int, rate_true: float, rate_null: float, level: float) -> tuple[int, float]:
    """The smallest rejecting count of the exact one-sided binomial test and the chance of reaching it at the true rate."""
    critical = next(k for k in range(n + 1) if upper_tail(k, n, rate_null) < level)
    return critical, upper_tail(critical, n, rate_true)


def paired_power(n: int, p_plus: float, p_minus: float, level: float) -> float:
    """The chance that n units, each +1, -1 or 0, reject by the exact one-sided sign test, every outcome enumerated."""
    plus, minus, bar = Fraction(p_plus), Fraction(p_minus), Fraction(str(level))
    power = Fraction(0)
    for b in range(n + 1):
        for c in range(n - b + 1):
            d = b + c
            if Fraction(sum(math.comb(d, j) for j in range(b, d + 1)), 2**d) < bar:
                ways = math.factorial(n) // (math.factorial(b) * math.factorial(c) * math.factorial(n - d))
                power += ways * plus**b * minus**c * (1 - plus - minus) ** (n - d)
    return float(power)


def main() -> int:
    stats = load()
    failures: list[str] = []

    def check(name: str, got: float, want: float, tolerance: float = TOLERANCE, other: str = "independent") -> None:
        ok = abs(got - want) <= tolerance
        print(f"{'ok  ' if ok else 'FAIL'} {name}: published {got!r} {other} {want!r}")
        if not ok:
            failures.append(name)

    tails = tuple((successes, n, RATES) for successes, n in CASES) + LARGE_CASES
    for successes, n, rates in tails:
        for rate in rates:
            check(f"upper tail {successes}/{n} at {rate}", stats._binomial_p(successes, n, rate, alternative="greater"), upper_tail(successes, n, rate))
            check(f"lower tail {successes}/{n} at {rate}", stats._binomial_p(successes, n, rate, alternative="less"), lower_tail(successes, n, rate))
            check(f"point chance {successes}/{n} at {rate}", stats._binomial_sum(successes, successes, n, rate), chance(successes, successes, n, rate))
    for successes, n in CASES:
        got, want = stats._clopper_pearson(successes, n, LEVEL), clopper_pearson(successes, n, LEVEL)
        check(f"lower bound {successes}/{n}", got[0], want[0], BOUND_TOLERANCE)
        check(f"upper bound {successes}/{n}", got[1], want[1], BOUND_TOLERANCE)

    for n, rate_true, rate_null in POWER_CASES:
        got, (critical, power) = stats.rate_power(n, rate_true, rate_null, design=DESIGN), rate_power(n, rate_true, rate_null, LEVEL)
        check(f"smallest rejecting count at {n} units against {rate_null}", got["critical"], critical)
        check(f"binomial power at {n} units, true rate {rate_true} against {rate_null}", got["power"], power)
    for n, p_plus, p_minus in PAIRED_CASES:
        check(f"paired power at {n} units, {p_plus} up and {p_minus} down", stats.three_valued_power(p_plus, p_minus, n, design=DESIGN)["power"], paired_power(n, p_plus, p_minus, LEVEL))

    ps = [Fraction(1, 2048), Fraction(1, 64), Fraction(1, 2), Fraction(1, 64), Fraction(3, 100)]
    for i, (got, want) in enumerate(zip(stats._holm_adjusted(ps), holm(ps))):
        check(f"Holm member {i}", float(got), float(want))

    readings = (
        (dict(lower=0.0, upper=0.4, claim="below", margin=0.5), "supported"),
        (dict(lower=0.6, upper=0.9, claim="below", margin=0.5), "contradicted"),
        (dict(lower=0.2, upper=0.7, claim="below", margin=0.5), "not_resolved"),
        (dict(lower=0.8, upper=1.0, claim="above", margin=0.75), "supported"),
        (dict(lower=0.2, upper=0.7, claim="above", margin=0.75), "contradicted"),
        (dict(lower=0.1, upper=0.6, claim="difference", smallest_effect=0.3), "supported"),
        (dict(lower=-0.1, upper=0.2, claim="difference", smallest_effect=0.3), "contradicted"),
        (dict(lower=-0.1, upper=0.5, claim="difference", smallest_effect=0.3), "not_resolved"),
    )
    for arguments, want in readings:
        got = stats._reading(derivation="self-check of the reading rule", **arguments)
        ok = got == want
        print(f"{'ok  ' if ok else 'FAIL'} reading {arguments}: published {got} expected {want}")
        if not ok:
            failures.append(f"reading {arguments}")

    for rate in (0.9, 0.95, 0.99):
        want = next(n for n in range(1, 10**6) if rate**n < LEVEL)
        check(f"fewest successes with no miss against {rate}", stats._zero_miss(rate, LEVEL), want)
    check("fewest pairs for a sign-flip test", stats._min_pairs(LEVEL), next(n for n in range(1, 64) if 0.5**n < LEVEL))

    try:
        from scipy import stats as library
    except ImportError:
        print("scipy comparison: not run, scipy is not installed and is not needed")
    else:
        import scipy

        compared = 0
        for successes, n, rates in tails:
            for rate in rates:
                pairs = (
                    ("upper tail", stats._binomial_p(successes, n, rate, alternative="greater"), float(library.binom.sf(successes - 1, n, rate))),
                    ("lower tail", stats._binomial_p(successes, n, rate, alternative="less"), float(library.binom.cdf(successes, n, rate))),
                    ("point chance", stats._binomial_sum(successes, successes, n, rate), float(library.binom.pmf(successes, n, rate))),
                )
                for name, got, want in pairs:
                    compared += 1
                    check(f"{name} {successes}/{n} at {rate}", got, want, LIBRARY_TOLERANCE * max(abs(want), sys.float_info.min), "scipy")
        print(f"scipy comparison: run against scipy {scipy.__version__}, values compared {compared}")

    print(f"selfcheck statistics: failures={len(failures)}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
