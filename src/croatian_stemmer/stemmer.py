"""
Croatian stemmer based on the Ljubešić-Pandžić algorithm.

Reference: "Retrieving Information in Croatian: Building a Simple and Efficient
Rule-Based Stemmer" — Ljubešić, Boras & Kubelka (2007).
"""

import re
from typing import NamedTuple

from .rules import _RULES, CATCH_ALL, Rule, L_PARTICIPLE, STOP_WORDS, TRANSFORMATIONS, VERB_A, VERB_E, VERB_I, WORD_PATTERNS
_VERB_CLASSES = frozenset({VERB_A, VERB_I, VERB_E, L_PARTICIPLE})

# Syllabic r stands between consonants (trg, krv, prst, crkva) or starts
# the word before a consonant (rđa). A stem-final r after a consonant
# (br-oj, str-oj, vjetr) is not syllabic: it closes the syllable before.
_SYLLABIC_R = re.compile(r"(^|[^aeiou])r(?=[^aeiou])")
_VOWEL = re.compile(r"[aeiouR]")
_DEVOICE = {"z": "s", "ž": "š", "b": "p", "g": "k"}
_NO_COMPARATIVE_IJ = frozenset("cčćđfghjkszšž")
_REGULAR_COMPARATIVE_CASE_ENDINGS = (
    "ijima", "ijega", "ijemu", "ijeg", "ijem", "ijim",
    "ijih", "ijoj", "iji", "ije", "ija", "iju",
)


def _mark_syllabic_r(word: str) -> str:
    """Mark syllabic R as uppercase (counts as vowel in Croatian)."""
    return _SYLLABIC_R.sub(r"\1R", word)


def _syllables(word: str) -> int:
    """Count syllable nuclei: vowel groups plus a syllabic r between
    consonants (trg, prst). A stem-final r after a consonant (vjetr, žanr)
    is not counted: it closes the syllable before it. The long jat reflex
    -ije- is one syllable (dijel, snijeg)."""
    return len(re.findall(r"ije|[aeiou]+|(?:^|(?<=[^aeiou]))r(?=[^aeiou])", word))


def _has_vowel(word: str) -> bool:
    """Check if word contains a vowel (including syllabic R)."""
    return bool(_VOWEL.search(_mark_syllabic_r(word)))


def _has_vowel_before(word: str, cut: int) -> bool:
    """Check word[:-cut] for a vowel, judging a syllabic r by the whole
    word (cvr-čak, škr-tac, smr-zla: the r is syllabic before the cut)."""
    return bool(_VOWEL.search(_mark_syllabic_r(word)[:-cut]))


def _normalize_regular_comparative_case(word: str) -> str | None:
    """Collapse regular -ij comparative case forms back to the base stem."""
    for ending in _REGULAR_COMPARATIVE_CASE_ENDINGS:
        if word.endswith(ending):
            candidate = word[: -len(ending)]
            if len(candidate) > 1 and _has_vowel(candidate):
                return candidate
            break
    return None


def _normalize_terminal_i_case(word: str, stemmed: str) -> str:
    """Unify adjective/plural -ih forms that still retain a final stem i.
    In -enih the i is the participle's root vowel (ubijenih -> ubi)."""
    if (word.endswith("ih") and not word.endswith("enih")
            and stemmed.endswith("i") and len(stemmed) > 2):
        candidate = stemmed[:-1]
        if len(candidate) > 1 and _has_vowel(candidate):
            return candidate
    return stemmed


# Longest match first, as in the C port.
_TRANSFORMATIONS_LONGEST_FIRST = sorted(
    TRANSFORMATIONS.items(), key=lambda item: -len(item[0]))


def _apply_transformations(word: str) -> str:
    """Apply morphophonological transformations to normalize consonant alternations."""
    for suffix, replacement in _TRANSFORMATIONS_LONGEST_FIRST:
        if word.endswith(suffix):
            return word[: len(word) - len(suffix)] + replacement
    return word


# Verbal endings that follow the thematic vowel (rad-i-la, gled-a-ti):
# l-participle, infinitive, present person endings, imperative, aorist and
# imperfect, past and present gerund. Case endings (-lu, -lom, -ama, ...) are absent.
_THEMATIC_ENDINGS = frozenset({
    "l", "la", "li", "lo", "le", "o", "lu", "lom", "lima", "lama",
    "lih", "lim", "log", "loga", "loj", "lome", "lomu",
    "ti", "t",
    "m", "š", "mo", "te", "ju",
    "j", "jmo", "jte",
    "h", "še", "smo", "ste", "hu",
    "vši", "jući",
    # -j- present of vowel stems (dobi-je, razumi-jem, pozna-je)
    "je", "jem", "ješ", "jemo", "jete",
})


def _is_root(stem: str) -> bool:
    """A verb root before a derivational suffix: three letters and a vowel."""
    return len(stem) > 2 and _has_vowel(stem)


class _Stripped(NamedTuple):
    """Result of suffix stripping: the stem, the ending the matched rule
    removed (before any thematic-vowel adjustment), whether that ending was
    verbal, i.e. a non-catch-all rule removed an infinitive, l-participle or
    other thematic ending (radi-ti, gleda-la, traži-ti), and the word class
    of the rule (None when no rule fired)."""

    stem: str
    ending: str
    verbal: bool
    word_class: str | None


# The rules from the first catch-all on form the final group: their
# suffixes are tried longest first across the group (each with its rule's
# stem condition), so a later catch-all's longer ending is not lost to an
# earlier one's shorter ending.
_FIRST_FINAL = next(i for i, rule in enumerate(_RULES) if rule.word_class == CATCH_ALL)
_FINAL_SUFFIXES: list[tuple[str, Rule, re.Pattern[str]]] = sorted(
    ((suffix, rule, re.compile(rf"(?:{rule.stem})"))
     for rule in _RULES[_FIRST_FINAL:]
     for suffix in dict.fromkeys(rule.suffixes.split("|"))),
    key=lambda item: -len(item[0]),
)


def _finish_strip(rule: Rule, stem: str, ending: str) -> _Stripped | None:
    """The stem a rule leaves, or None if the rule does not apply after all."""
    # Thematic vowel: verb rules keep it on the stem (radi-la,
    # gleda-ti) while the bare forms lose it to the catch-all
    # (radi -> rad, gleda -> gled). Drop it so they agree.
    catch_all = rule.word_class == CATCH_ALL
    verbal = rule.word_class in _VERB_CLASSES and ending in _THEMATIC_ENDINGS
    # The short infinitive -t (gleda-t, radi-t) needs a root
    # syllable before the thematic vowel: in brat and vrat the r
    # before -at is not syllabic, so -t is not an ending.
    if verbal and ending == "t" and not _has_vowel(stem[:-1]):
        return None
    # -ovati/-ivati verbs: the infinitive stem -ova-/-iva- alternates
    # with the present -uj- (djelova-ti/djeluj-e, pokaziva-ti/
    # pokazuj-e). Map all three to one -iv stem. The root before the
    # suffix needs three letters and a vowel of its own: in struj-a
    # the -uj- is part of the root.
    if verbal and stem.endswith(("ova", "iva")) and _is_root(stem[:-3]):
        return _Stripped(stem[:-3] + "iv", ending, verbal, rule.word_class)
    if stem.endswith("uj") and not catch_all and _is_root(stem[:-2]):
        return _Stripped(stem[:-2] + "iv", ending, verbal, rule.word_class)
    if (stem[-1] in "ai" and len(stem) > 3 and verbal
            and _has_vowel(stem[:-1])):
        return _Stripped(stem[:-1], ending, verbal, rule.word_class)
    return _Stripped(stem, ending, verbal, rule.word_class)


def _strip_suffixes(word: str) -> _Stripped:
    """Apply suffix stripping rules to a word."""
    for rule, pattern in zip(_RULES[:_FIRST_FINAL], WORD_PATTERNS):
        match = pattern.match(word)
        if match and len(match.group(1)) > 1 and _has_vowel(match.group(1)):
            stem = match.group(1)
            result = _finish_strip(rule, stem, word[len(stem):])
            if result is not None:
                return result
    # Each rule still gets one try, as a regex would give it: the longest
    # of its endings that fits. If that leaves too short a stem (s-amo),
    # the rule is out, and shorter endings of other rules are tried (nov-i).
    tried: set[int] = set()
    for suffix, rule, stem_pattern in _FINAL_SUFFIXES:
        if id(rule) in tried or not word.endswith(suffix):
            continue
        stem = word[: len(word) - len(suffix)]
        if not stem or not stem_pattern.fullmatch(stem):
            continue
        tried.add(id(rule))
        if len(stem) > 1 and _has_vowel(stem):
            result = _finish_strip(rule, stem, suffix)
            if result is not None:
                return result
    return _Stripped(word, "", False, None)


# -je-/-ije- verbs (vidjeti, voljela, donijeli): the jat reflex is their
# thematic vowel, which the present and the -io participle drop (vidi,
# vidio, volio, donio). Strip it with the infinitive or l-participle ending.
# A stem shorter than three letters is left alone (cijela, bijeli, tijelo).
_PRESENT_ENDINGS = frozenset({"e", "em", "eš", "emo", "ete", "u", "i", "imo", "ite"})
_JE_VERB_ENDINGS = (
    "ijeti", "jeti",
    "ijela", "ijeli", "ijelo", "ijele", "jela", "jeli", "jelo", "jele",
)
# Verbal prefixes, longest first, used to find the root a -je- follows.
_VERB_PREFIXES = (
    "pred", "pod", "nad", "raz", "ras",
    "pre", "pri", "pro",
    "do", "iz", "na", "ne", "ob", "od", "po", "sa", "za",
    "o", "s", "u",
)


def _root_after_prefix(stem: str) -> str:
    """Strip one leading verbal prefix, keeping at least one letter."""
    for prefix in _VERB_PREFIXES:
        if stem.startswith(prefix) and len(stem) > len(prefix):
            return stem[len(prefix):]
    return stem


def _strip_je_theme(word: str) -> str | None:
    """Strip a -je-/-ije- thematic vowel with its verbal ending, if any.

    Long -ije- is thematic only in -nijeti/-rijeti verbs (donijeti,
    umrijeti), and only -nijeti keeps it in the l-participle (donijela, but
    umro/umrla): elsewhere -ije- is a root (podijeliti, odijelo, strijela,
    primijetiti). Short -je- needs a root of its own before it: after
    a prefix plus a single consonant it is part of the root (sav-jet,
    za-vjet, po-djela, do-djela, raz-djela, po-sjet), and a candidate in s
    is the sjet- root (posjetiti, podsjetiti, prisjetiti).
    """
    for ending in _JE_VERB_ENDINGS:
        if word.endswith(ending):
            candidate = word[: -len(ending)]
            if len(candidate) <= 2 or not _has_vowel(candidate):
                return None
            if ending.startswith("ij"):
                allowed = "nr" if ending == "ijeti" else "n"
                if candidate[-1] not in allowed:
                    return None
            elif (candidate[-1] == "s"
                    or len(_root_after_prefix(candidate)) == 1):
                return None
            return candidate
    return None


_JOTATED_PARTICIPLE = (
    ("šćen", "st"), ("šten", "st"), ("žđen", "zd"),
    ("plj" + "en", "p"), ("blj" + "en", "b"), ("vlj" + "en", "v"),
    ("mlj" + "en", "m"),
    # sl jotates to šlj (misl-iti -> mišljen, zamišljen, osmišljen).
    ("šljen", "sl"), ("ljen", "l"), ("njen", "n"),
    ("đen", "d"), ("ćen", "t"),
    # i-verbs whose root already ends in a palatal (završ-iti, uključ-iti,
    # ulož-iti) keep it in the participle (završen, uključen, uložen).
    ("čen", "č"), ("šen", "š"), ("žen", "ž"),
    # e-verbs in -sti keep the root dental after -e- (dovesti -> doved-en,
    # donijeti -> dones-en, plesti -> plet-en).
    ("eden", "ed"), ("esen", "es"), ("ezen", "ez"), ("eten", "et"),
    # i-verbs with a root in vowel + r do not jotate (otvor-iti -> otvoren,
    # ostvar-iti -> ostvaren, uvjer-iti -> uvjeren, proširiti -> proširen).
    ("oren", "or"), ("aren", "ar"), ("eren", "er"), ("iren", "ir"),
    # -oj- roots keep j (spoj-iti -> spojen); vowel roots insert -v-
    # (otkri-ti -> otkriven, obu-ti -> obuven), which goes with -en.
    ("ojen", "oj"), ("iven", ""), ("uven", ""),
    # bi-ti/vi-ti compounds insert -j- instead (ubijen, razvijen).
    ("bijen", "b"), ("vijen", "v"),
)


def _undo_participle_jotation(stem: str) -> str | None:
    """Map a jotated -en participle stem back to the verb root."""
    for ending, root in _JOTATED_PARTICIPLE:
        if stem.endswith(ending):
            candidate = stem[: -len(ending)] + root
            if len(candidate) > 2 and _has_vowel(candidate):
                return candidate
            # A one-syllable vowel root (u-bi-ti, o-bu-ti) keeps its vowel:
            # drop only the inserted -j-/-v- and -en (ubijen -> ubi, like
            # ubiti/ubio; obuven -> obu, like obuo).
            if ending in _VOWEL_ROOT_PARTICIPLE:
                candidate = stem[:-3]
                if len(candidate) > 2 and _has_vowel(candidate):
                    return candidate
            return None
    return None


_VOWEL_ROOT_PARTICIPLE = frozenset({"iven", "uven", "bijen", "vijen"})


def _stem_word(word: str) -> tuple[str, str | None]:
    """Transformations, suffix stripping and the steps after it.

    Returns the stem and the word class of the rule that fired (VERB_E for
    the -je- theme, None when nothing was stripped).
    """
    transformed = _apply_transformations(word)
    je_stem = _strip_je_theme(transformed)
    if je_stem is not None:
        stripped = _Stripped(je_stem, transformed[len(je_stem):], True, VERB_E)
    else:
        stripped = _strip_suffixes(transformed)
    stemmed = stripped.stem

    # -ići compounds (doći, proći, naći, poći, izaći): the l-participle and
    # the adjective prošli build on -šl-, the present on -đ- (došla/dođe,
    # prošli/prođe, našli/nađem, pošla/pođu). When a case or gender ending
    # follows the l, map vowel + šl to vowel + đ, so these forms meet the
    # present and keep apart from dodati/prodati/nada.
    if (stripped.ending and len(stemmed) > 2 and stemmed.endswith("šl")
            and stemmed[-3] in "aeiou"):
        stemmed = stemmed[:-2] + "đ"

    # Comparative -ij-: strip it first, so the positive stem then goes
    # through the same participle and fleeting-a steps as the positive
    # (kompliciranij -> kompliciran -> komplicir, složenij -> slož).
    # e.g., "starij" → "star", "novij" → "nov". Velar, sibilant and palatal
    # stems never take -ij- (they jotate: jak -> jači, brz -> brži), so -ij
    # after them belongs to a noun (akcija, strategija, misija, vizija).
    if (stemmed.endswith("ij") and len(stemmed) > 3
            and stemmed[-3] not in _NO_COMPARATIVE_IJ
            and _has_vowel(stemmed[:-2])):
        stemmed = stemmed[:-2]


    # Comparatives in -š- after k/p (lak-š-i, mek-š-i, ljep-š-i).
    if stemmed.endswith(("kš", "pš")) and len(stemmed) > 3:
        stemmed = stemmed[:-1]

    # Velar -ći verbs take -n- in the present (pomog-n-e, stig-n-u, dig-n-eš)
    # but not in the l-participle (pomogla, stigao). Drop it after g.
    if stemmed.endswith("gn") and len(stemmed) > 3:
        stemmed = stemmed[:-1]

    # Passive participles of i-verbs jotate the root before -en
    # (objav-iti -> objavlj-en, učin-iti -> učinj-en, vrat-iti -> vrać-en,
    # izgrad-iti -> izgrađ-en). Strip -en and undo the jotation. After a
    # non-palatal consonant -en is too often a noun or adjective (jesen,
    # leden, bazen) to strip.
    participle = _undo_participle_jotation(stemmed)
    if participle is not None:
        stemmed = participle

    # -stati verbs build the present on -stan- (posta-n-e, osta-n-u), which
    # the -an noun rule hands over as postan; drop -an to meet posta-la.
    # Only with a present-tense ending on the stripped stem itself: bare
    # koristan/bolestan are adjectives, and nastanjen-e is a participle.
    if (stemmed.endswith("stan") and len(stemmed) > 4
            and participle is None
            and stripped.ending in _PRESENT_ENDINGS
            and _has_vowel(stemmed[:-2])):
        stemmed = stemmed[:-2]
    # -irati verbs form their participle in -iran (organiziran, planiran);
    # its a is not fleeting (organizirana), so drop -an to meet organizir-ati.
    elif stemmed.endswith("iran") and len(stemmed) > 5:
        stemmed = stemmed[:-2]
    # a-verb participles keep their a (napisana, povezana, održana), while
    # fleeting-a adjectives lose it (jasna, obavezna). A -an stem left by an
    # ending after s/z, a palatal or h is therefore a participle (nouns with
    # a stable -an mostly have -lan/-ran/-van/-kan/-tan: plan, ekran, Ivan):
    # drop -an to meet napis-ati. The bare form stays with fleeting-a.
    # -ovati/-ivati participles (očekivana, imenovanog) join the -iv stem
    # that results.tsv #89 gives these verbs.
    elif (stemmed.endswith(("ivan", "ovan")) and len(stemmed) > 6
            and stripped.ending):
        stemmed = stemmed[:-4] + "iv"
    elif (stemmed.endswith(("san", "zan", "čan", "ćan", "žan", "šan", "han"))
            and len(stemmed) > 5
            and (stripped.ending or stemmed.endswith("isan"))):
        stemmed = stemmed[:-2]

    # Plural -ov-/-ev- extension: monosyllabic masculine nouns add -ov-
    # (after hard consonants) or -ev- (after soft) before plural endings.
    # Strip to unify with singular: planov→plan, ratov→rat, kraljev→kralj.
    # Longer stems keep it: there -ov/-ev is mostly the possessive adjective
    # suffix (premijerov, prijateljev), a separate lemma.
    if len(stemmed) > 3:
        for ext in ("ov", "ev"):
            if stemmed.endswith(ext):
                candidate = stemmed[:-2]
                if _syllables(candidate) == 1 and len(candidate) > 2:
                    stemmed = candidate
                break


    # Reverse consonant alternations in stems to unify comparative/derived
    # forms with their base: duž→dug, jač→jak, mlađ→mlad, viš→vis,
    # skuplj→skup, dublj→dub (jotation), šir→širok (not handled here)
    # Jotation patterns (multi-char) — allowed up to 7 chars
    _JOTATION = {"plj": "p", "blj": "b", "vlj": "v", "mlj": "m",
                 "šć": "st", "žd": "zd"}
    if len(stemmed) <= 7:
        for pal, base in _JOTATION.items():
            if stemmed.endswith(pal):
                candidate = stemmed[: -len(pal)] + base
                if _has_vowel(candidate) and len(candidate) > 1:
                    return candidate, stripped.word_class
                break

    # No single-consonant depalatalization (ž -> g, č -> k, š -> s). A stem
    # ending in a palatal is read as the root's own: the ending cannot tell
    # a comparative or e-verb present (jači, piše) from an i-/a-verb or noun
    # with a palatal root (traži, priča, naš, riječ), and undoing it merged
    # tražiti with trag, pokušati with pokus and naš with nas.

    return stemmed, stripped.word_class


def _stem_raw(word: str) -> tuple[str, str | None]:
    """Stem a single word before the fleeting-a normalizer; also return
    the word class of the rule that fired."""
    lower = word.lower()

    # Strip superlative prefix "naj" and stem the remainder,
    # so "najveći" and "veći" converge to the same stem.
    if lower.startswith("naj") and len(lower) > 4:
        without_prefix = lower[3:]
        regular_comparative = _normalize_regular_comparative_case(without_prefix)
        if regular_comparative is not None:
            # Stem the positive like any other word (najsloženiji -> složen
            # -> slož, najkompliciraniji -> komplicir).
            return _stem_word(regular_comparative)

    # Otherwise naj- before a vowel is na- + a j- root (najava, najaviti,
    # najam, naježiti): superlatives there take the regular -iji (najaktivniji,
    # handled above).
    if (lower.startswith("naj") and len(lower) > 4
            and lower[3] not in "aeiou"):
        without_prefix = lower[3:]
        stemmed, word_class = _stem_word(without_prefix)
        if stemmed != without_prefix:
            return _normalize_terminal_i_case(lower, stemmed), word_class
        # Inner word unchanged (too short for rules) — stem the full word
        # and strip naj- from the result to unify superlative forms.
        # e.g., najnovijeg → _stem_word → najnov → strip → nov
        result, word_class = _stem_word(lower)
        if result.startswith("naj") and len(result) > 4:
            stripped = result[3:]
            if _has_vowel(stripped) and len(stripped) > 1:
                return _normalize_terminal_i_case(lower, stripped), word_class
        return _normalize_terminal_i_case(lower, result), word_class

    stemmed, word_class = _stem_word(lower)
    return _normalize_terminal_i_case(lower, stemmed), word_class


def _fleeting_a(stemmed: str, word_class: str | None) -> str:
    """Drop the fleeting a, the one place that handles it.

    Masculine nominatives (and genitive plurals) put an a into the stem's
    final cluster that every other form lacks: postupak/postupka,
    kupac/kupca, važan/važna, metar/metra, posao/posla. Applied to every
    stem: a word with a stable a (korak/koraka, plan/plana) gets the same
    stem in all its forms, so it does not split.
    """
    # -Cak: drop the a and devoice the consonant before k as the oblique
    # forms do (odlazak/odlaska, petak/petka). Vowel + tak then goes on to
    # the -tk step, unless a verb rule left it (potak-ao, pretak-ati); after
    # a consonant -tak keeps its a (the -aci plural nedostaci reads as
    # nedostak). -dak (pogodak/pogotka) is read as -tk.
    if (len(stemmed) > 4 and stemmed.endswith("ak")
            and stemmed[-3] not in "aeioud"
            and (stemmed[-3] != "t" or (stemmed[-4] in "aeiou"
                                        and word_class not in _VERB_CLASSES))):
        candidate = stemmed[:-2] + "k"
        candidate = candidate[:-2] + _DEVOICE.get(candidate[-2], candidate[-2]) + "k"
        if _has_vowel_before(candidate, 2):
            stemmed = candidate
    # -Cac: kupac/kupca/kupci, stranac, borac.
    if (len(stemmed) > 4 and stemmed.endswith("ac")
            and stemmed[-3] not in "aeiou" and _has_vowel_before(stemmed, 3)):
        stemmed = stemmed[:-2] + "c"
    # -dak nouns devoice the d (pogodak/pogotka, napredak/napretka). The
    # short -dak stems the -aci plural of -datak nouns leaves (podak from
    # podaci, zadak) already match the -tk step's output.
    if (len(stemmed) > 5 and stemmed.endswith("dak")
            and stemmed[-4] in "aeiou"):
        stemmed = stemmed[:-3] + "tk"
    # -tak nouns lose the t before the plural -ci (podatak/podatka/podaci,
    # trenutak/trenuci, gubitak/gubici): vowel + tk drops the t.
    if (len(stemmed) > 5 and stemmed.endswith("tk")
            and stemmed[-3] in "aeiou"):
        stemmed = stemmed[:-2] + "k"
    # -Can adjectives: važan/važna, slobodan/slobodna; -stan also loses the
    # t (koristan/korisna, svjestan/svjesna).
    if (stemmed.endswith("an") and len(stemmed) > 3
            and stemmed[-3] not in "aeiou"):
        candidate = stemmed[:-2] + "n"
        if candidate.endswith("stn"):
            candidate = candidate[:-2] + "n"
        if _has_vowel(candidate) and len(candidate) > 1:
            stemmed = candidate
    # -tar/-bar/-dar: metar/metra, dobar/dobra, Zadar/Zadra.
    if (len(stemmed) > 4 and stemmed.endswith(("tar", "bar", "dar"))
            and _has_vowel_before(stemmed, 3)):
        return stemmed[:-2] + "r"
    # -Cao: posao/posla, topao/topla, misao/misli. The masculine loses the l
    # (pos-a-o -> pos), the other forms keep it after a consonant (posl-a).
    # Drop a stem-final l after a consonant so both meet; a-verb
    # participles (čeka-la) have a vowel before the l.
    if (len(stemmed) > 3 and stemmed[-1] == "l"
            and stemmed[-2] in "bcdfghkmnprstvzčćđšž"
            and _has_vowel_before(stemmed, 2)):
        return stemmed[:-1]
    return stemmed


def stem(word: str) -> str:
    """Stem a single Croatian word.

    Returns the lowercased word unchanged if it is a stop word or no rule
    matches.
    """
    lower = word.lower()
    if lower in STOP_WORDS:
        return lower
    return _fleeting_a(*_stem_raw(lower))


def stem_text(text: str) -> list[str]:
    """Stem all words in a text, returning a list of stems.

    Stop words (auxiliary and modal forms such as "sam", "će", "mogu") are
    excluded from the output; every other token is stemmed.
    """
    tokens = re.findall(r"\w+", text.lower())
    result = []
    for token in tokens:
        if token in STOP_WORDS:
            continue
        result.append(stem(token))
    return result
