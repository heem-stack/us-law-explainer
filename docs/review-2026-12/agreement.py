"""Agreement between the raters: python agreement.py"""

import csv
from itertools import combinations
from pathlib import Path

HERE = Path(__file__).parent


def answers(name: str) -> dict[str, str]:
    with (HERE / f"ratings-{name}.csv").open(encoding="utf-8") as f:
        return {row["id"]: row["answer"] for row in csv.DictReader(f)}


def kappa(a: dict[str, str], b: dict[str, str]) -> tuple[int, int, float]:
    """Same answers, claims, and Cohen's kappa (agreement beyond chance)."""
    n = len(a)
    same = sum(a[k] == b[k] for k in a)
    chance = sum((list(a.values()).count(v) / n) * (list(b.values()).count(v) / n) for v in ("true", "false"))
    return same, n, (same / n - chance) / (1 - chance)


for x, y in combinations(["claude", "codex", "python-first-run", "python"], 2):
    if {x, y} != {"python-first-run", "python"}:
        a, b = answers(x), answers(y)
        same, n, k = kappa(a, b)
        print(f"{x} / {y}: {same} of {n}, kappa {k:.2f}, differ on {[i for i in a if a[i] != b[i]]}")
