"""Machine-readable evaluation for the autoresearch loop.

Outputs a single JSON line to stdout with all metrics.
Human-readable summary goes to stderr.
Exit code 0 = success, 1 = broken code (import/syntax error).

Metrics (unique form/lemma pairs unless marked token-weighted):
    form_consistency            forms on their lemma's majority stem
    form_consistency_weighted   the same, each form weighted by its tokens
    over_stemming               stems shared by two or more lemmas
    over_stemming_weighted      tokens whose stem is shared with a more
                                frequent lemma: a stem with lemma counts
                                f1 >= f2 >= ... costs f2 + f3 + ..., i.e.
                                each conflated pair with the dominant lemma
                                weighs min(f1, fk)
    guardrail_violations        unrelated hr500k lemma pairs that share a
                                stem (tests/data/guardrail_pairs.tsv); any
                                violation fails the guardrails
    watch_conflations           unrelated pairs the stemmer already conflated
                                when the guardrail was built
                                (tests/data/guardrail_watch.tsv); reported only

The v0.1 stop words are left out of every metric: stem() returns them
unchanged and stem_text() and the PostgreSQL dictionary drop them, so scoring
them only measures the stop list. The list is frozen here rather than read
from the stemmer, so growing STOP_WORDS cannot hide hard words.
"""

import argparse
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

CORPUS_PATH = Path(__file__).parent / "data" / "hr500k.conllup"

# Guardrails — auto-discard if violated
NOUN_FLOOR = 0.63
ADJ_FLOOR = 0.72
OVER_STEMMING_CEILING = 0.12

# The v0.1 stop list (auxiliary and modal forms), excluded from scoring.
EXCLUDED_FORMS = frozenset({
    "biti", "jesam", "budem", "sam", "jesi", "budeš", "si", "jesmo",
    "budemo", "smo", "jeste", "budete", "ste", "jesu", "budu", "su", "bih",
    "bijah", "bjeh", "bijaše", "bi", "bje", "bješe", "bijasmo", "bismo",
    "bjesmo", "bijaste", "biste", "bjeste", "bijahu", "biše", "bjehu", "bio",
    "bili", "budimo", "budite", "bila", "bilo", "bile",
    "ću", "ćeš", "će", "ćemo", "ćete",
    "želim", "želiš", "želi", "želimo", "želite", "žele",
    "moram", "moraš", "mora", "moramo", "morate", "moraju",
    "trebam", "trebaš", "treba", "trebamo", "trebate", "trebaju",
    "mogu", "možeš", "može", "možemo", "možete",
})

# Composite score weights (score v2, round 3). Search sees tokens, not
# types, so half of each component is token-weighted: form consistency by
# the form's token count, over-stemming by the tokens a stem takes from a
# more frequent lemma (see over_stemming_weighted).
W_FORM = 0.3
W_FORM_WEIGHTED = 0.3
W_DISC = 0.15
W_DISC_WEIGHTED = 0.15
W_VERB = 0.1

# The score before round 3, reported as score_v1 so old results.tsv rows
# stay comparable.
W1_FORM = 0.6
W1_DISC = 0.3
W1_VERB = 0.1

GUARDRAIL_PAIRS_PATH = Path(__file__).parent / "tests" / "data" / "guardrail_pairs.tsv"
WATCH_PAIRS_PATH = Path(__file__).parent / "tests" / "data" / "guardrail_watch.tsv"


def load_corpus(
    path: Path | str = CORPUS_PATH, correct_forms: bool = False,
) -> Counter[tuple[str, str, str]]:
    """Count (form, lemma, upos) tokens in a corpus.

    Reads CoNLL-U (a path, or "-" for stdin) or a types file written by
    --dump-types (form, lemma, upos, count per line). Keeping counts per
    unique triple lets large corpora such as ParlaMint-HR fit in memory.
    With correct_forms, a CoNLL-U token's MISC CorrectForm= (the normalised
    spelling in ReLDI-NormTagNER) replaces its form.
    """
    counts: Counter[tuple[str, str, str]] = Counter()
    f = sys.stdin if str(path) == "-" else open(path, encoding="utf-8")
    with f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            parts = line.split("\t")
            if len(parts) == 4 and parts[3].isdigit():
                form, lemma, upos, n = parts[0], parts[1], parts[2], int(parts[3])
            elif len(parts) >= 4:
                token_id, form, lemma, upos, n = parts[0], parts[1], parts[2], parts[3], 1
                if "-" in token_id or "." in token_id:
                    continue
                if correct_forms and len(parts) >= 10:
                    for item in parts[9].split("|"):
                        if item.startswith("CorrectForm="):
                            form = item[len("CorrectForm="):]
            else:
                continue
            if not form.isalpha():
                continue
            form = form.lower()
            if form in EXCLUDED_FORMS:
                continue
            counts[(form, lemma.lower(), upos)] += n
    return counts


def load_guardrail_pairs(path: Path = GUARDRAIL_PAIRS_PATH):
    """Read the unrelated lemma pairs: (lemma_a, lemma_b, forms_a, forms_b)."""
    pairs = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            if not line.strip() or line.startswith("#"):
                continue
            lemma_a, lemma_b, forms_a, forms_b = line.rstrip("\n").split("\t")
            pairs.append((lemma_a, lemma_b, forms_a.split(","), forms_b.split(",")))
    return pairs


def guardrail_violations(stem_fn, pairs=None) -> list[tuple[str, str, str]]:
    """(lemma_a, lemma_b, shared stem) for every guarded pair that meets."""
    if pairs is None:
        pairs = load_guardrail_pairs()
    found = []
    for lemma_a, lemma_b, forms_a, forms_b in pairs:
        shared = {stem_fn(f) for f in forms_a} & {stem_fn(f) for f in forms_b}
        for s in sorted(shared):
            found.append((lemma_a, lemma_b, s))
    return found


def compute_metrics(counts, stem_fn):
    """All corpus metrics from (form, lemma, upos) -> token counts."""
    if not isinstance(counts, Counter):
        counts = Counter(counts)
    stems: dict[str, str] = {}
    for form, _, _ in counts:
        if form not in stems:
            stems[form] = stem_fn(form)

    # --- Form-level consistency, by type and by token ---
    lemma_forms: dict[str, Counter[str]] = defaultdict(Counter)
    for (form, lemma, _), n in counts.items():
        lemma_forms[lemma][form] += n

    total_forms = consistently_stemmed = 0
    total_tokens = consistent_tokens = 0
    total_lemmas = consistent_lemmas = 0
    for forms in lemma_forms.values():
        if len(forms) < 2:
            continue
        by_type: Counter[str] = Counter()
        by_token: Counter[str] = Counter()
        for form, n in forms.items():
            by_type[stems[form]] += 1
            by_token[stems[form]] += n
        total_forms += len(forms)
        consistently_stemmed += by_type.most_common(1)[0][1]
        total_tokens += sum(forms.values())
        consistent_tokens += by_token.most_common(1)[0][1]
        total_lemmas += 1
        consistent_lemmas += len(by_type) == 1

    # --- Over-stemming, by stem and by token ---
    stem_lemmas: dict[str, Counter[str]] = defaultdict(Counter)
    for (form, lemma, _), n in counts.items():
        stem_lemmas[stems[form]][lemma] += n
    conflating = 0
    stolen = 0
    for lemmas in stem_lemmas.values():
        if len(lemmas) > 1:
            conflating += 1
            stolen += sum(lemmas.values()) - lemmas.most_common(1)[0][1]
    all_tokens = sum(counts.values())

    # --- Per-POS consistency (lemmas whose forms all share one stem) ---
    pos_lemmas: dict[str, dict[str, set[str]]] = defaultdict(lambda: defaultdict(set))
    for form, lemma, upos in counts:
        pos_lemmas[upos][lemma].add(form)

    def pos_consistency(upos: str) -> float:
        total = consistent = 0
        for forms in pos_lemmas.get(upos, {}).values():
            if len(forms) < 2:
                continue
            total += 1
            consistent += len({stems[f] for f in forms}) == 1
        return consistent / total if total else 0.0

    return {
        "form_consistency": consistently_stemmed / total_forms if total_forms else 0.0,
        "form_consistency_weighted": consistent_tokens / total_tokens if total_tokens else 0.0,
        "lemma_consistency": consistent_lemmas / total_lemmas if total_lemmas else 0.0,
        "over_stemming": conflating / len(stem_lemmas) if stem_lemmas else 0.0,
        "over_stemming_weighted": stolen / all_tokens if all_tokens else 0.0,
        "noun_consistency": pos_consistency("NOUN"),
        "adj_consistency": pos_consistency("ADJ"),
        "verb_consistency": pos_consistency("VERB"),
    }


def weighted_form_consistency(counts, stem_fn) -> float:
    """Form-level consistency with each form weighted by its token count."""
    return compute_metrics(counts, stem_fn)["form_consistency_weighted"]


def composite_scores(metrics) -> tuple[float, float]:
    """(score, score_v1) from compute_metrics() output."""
    score = (
        W_FORM * metrics["form_consistency"]
        + W_FORM_WEIGHTED * metrics["form_consistency_weighted"]
        + W_DISC * (1 - metrics["over_stemming"])
        + W_DISC_WEIGHTED * (1 - metrics["over_stemming_weighted"])
        + W_VERB * metrics["verb_consistency"]
    )
    score_v1 = (
        W1_FORM * metrics["form_consistency"]
        + W1_DISC * (1 - metrics["over_stemming"])
        + W1_VERB * metrics["verb_consistency"]
    )
    return score, score_v1


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--corpus", default=CORPUS_PATH,
        help="CoNLL-U file to score against, or - for stdin (default: data/hr500k.conllup)",
    )
    parser.add_argument(
        "--correct-forms", action="store_true",
        help="use the MISC CorrectForm= spelling where a token has one (ReLDI-NormTagNER)",
    )
    parser.add_argument(
        "--dump-types", type=Path,
        help="also write the corpus as form/lemma/upos/count lines, a faster --corpus input",
    )
    parser.add_argument("--labels", action="append", type=Path, default=[])
    parser.add_argument("--labels-only", action="store_true")
    parser.add_argument("--min-annotators", type=int, default=1)
    args = parser.parse_args(argv)
    if args.labels_only and not args.labels:
        parser.error("--labels-only requires --labels")
    # Import stemmer — catch syntax/import errors
    try:
        from croatian_stemmer import stem
    except Exception as e:
        json.dump({"error": f"import_failed: {e}"}, sys.stdout)
        print(file=sys.stdout)
        sys.exit(1)

    human_report = None
    if args.labels:
        from croatian_stemmer.labeling.evaluation import evaluate
        from croatian_stemmer.labeling.schema import load

        try:
            annotations, sources = load(args.labels)
            human_report = evaluate(annotations, stem, min_annotators=args.min_annotators)
        except (OSError, ValueError) as exc:
            parser.error(str(exc))
        human_report["inputs"] = sources
    if args.labels_only:
        print(json.dumps({"human_labels": human_report}, ensure_ascii=False))
        return

    print("Loading corpus...", file=sys.stderr)
    if args.correct_forms:
        counts = Counter(load_corpus(args.corpus, correct_forms=True))
    else:
        counts = Counter(load_corpus(args.corpus))
    print(f"  {sum(counts.values())} tokens, {len(counts)} unique form/lemma/POS triples",
          file=sys.stderr)
    if args.dump_types:
        with open(args.dump_types, "w", encoding="utf-8") as out:
            for (form, lemma, upos), n in counts.most_common():
                out.write(f"{form}\t{lemma}\t{upos}\t{n}\n")

    print("Evaluating...", file=sys.stderr)
    metrics = compute_metrics(counts, stem)
    score, score_v1 = composite_scores(metrics)
    violations = guardrail_violations(stem)
    watch = guardrail_violations(stem, load_guardrail_pairs(WATCH_PAIRS_PATH))

    passed = (
        metrics["noun_consistency"] >= NOUN_FLOOR
        and metrics["adj_consistency"] >= ADJ_FLOOR
        and metrics["over_stemming"] <= OVER_STEMMING_CEILING
        and not violations
    )

    result = {
        "score": round(score, 6),
        "score_v1": round(score_v1, 6),
        "form_consistency": round(metrics["form_consistency"], 4),
        "form_consistency_weighted": round(metrics["form_consistency_weighted"], 4),
        "lemma_consistency": round(metrics["lemma_consistency"], 4),
        "over_stemming": round(metrics["over_stemming"], 4),
        "over_stemming_weighted": round(metrics["over_stemming_weighted"], 4),
        "verb_consistency": round(metrics["verb_consistency"], 4),
        "noun_consistency": round(metrics["noun_consistency"], 4),
        "adj_consistency": round(metrics["adj_consistency"], 4),
        "guardrail_violations": len(violations),
        "watch_conflations": len({(a, b) for a, b, _ in watch}),
        "passed_guardrails": passed,
    }
    if human_report is not None:
        result["human_labels"] = human_report

    # Human summary on stderr
    print(f"\n  Score:             {result['score']:.4f}  (v1 {result['score_v1']:.4f})",
          file=sys.stderr)
    print(f"  Form consistency:  {result['form_consistency']:.1%}", file=sys.stderr)
    print(f"    token-weighted:  {result['form_consistency_weighted']:.1%}", file=sys.stderr)
    print(f"  Over-stemming:     {result['over_stemming']:.1%}", file=sys.stderr)
    print(f"    token-weighted:  {result['over_stemming_weighted']:.2%}", file=sys.stderr)
    print(f"  Verb consistency:  {result['verb_consistency']:.1%}", file=sys.stderr)
    print(f"  Noun consistency:  {result['noun_consistency']:.1%}", file=sys.stderr)
    print(f"  Adj consistency:   {result['adj_consistency']:.1%}", file=sys.stderr)
    for lemma_a, lemma_b, shared in violations:
        print(f"  GUARDRAIL: {lemma_a} / {lemma_b} share {shared}", file=sys.stderr)
    print(f"  Watch pairs met:   {result['watch_conflations']}", file=sys.stderr)
    print(f"  Guardrails:        {'PASS' if passed else 'FAIL'}", file=sys.stderr)

    # Machine-readable JSON on stdout
    json.dump(result, sys.stdout)
    print(file=sys.stdout)


if __name__ == "__main__":
    main()
