"""Unrelated frequent hr500k lemma pairs must never share a stem.

tests/data/guardrail_pairs.tsv lists the pairs with their hr500k forms; see
evaluate_score.py. Any shared stem fails, whatever the score says.
"""

import importlib.util
from pathlib import Path

from croatian_stemmer import stem

ROOT = Path(__file__).resolve().parent.parent


def _scorer():
    spec = importlib.util.spec_from_file_location("evaluate_score", ROOT / "evaluate_score.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_no_guarded_pair_shares_a_stem():
    scorer = _scorer()
    pairs = scorer.load_guardrail_pairs()
    assert len(pairs) >= 300
    violations = scorer.guardrail_violations(stem, pairs)
    assert not violations, "unrelated lemmas share a stem: " + ", ".join(
        f"{a}/{b} -> {s}" for a, b, s in violations
    )


def test_watch_pairs_are_not_also_guarded():
    scorer = _scorer()
    guarded = {(a, b) for a, b, _, _ in scorer.load_guardrail_pairs()}
    watch = {(a, b) for a, b, _, _ in scorer.load_guardrail_pairs(scorer.WATCH_PAIRS_PATH)}
    assert not guarded & watch
