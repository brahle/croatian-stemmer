"""
Stemming rules for the Ljubešić-Pandžić Croatian stemmer.

Based on: "Retrieving Information in Croatian: Building a Simple and Efficient
Rule-Based Stemmer" by Ljubešić, Boras & Kubelka (2007).

The stop list, transformations and suffix rules derive from "Simple stemmer
for Croatian v0.1", Copyright 2012 Nikola Ljubešić and Ivan Pandžić, released
under the GNU LGPL v3.0 or later. The rule additions were tuned against the
hr500k corpus (see AUTORESEARCH.md and results.tsv).
"""

import re
from typing import NamedTuple

# Stop words: the original v0.1 list of auxiliary/modal forms (biti, htjeti,
# željeti, morati, trebati, moći). stem() returns them unchanged;
# stem_text() and the PostgreSQL dictionary drop them as function words.
STOP_WORDS: frozenset[str] = frozenset({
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

# Morphophonological suffix transformations.
# Applied before suffix stripping to normalize consonant alternations
# (palatalization, sibilarization, jotation, fleeting-a, etc.)
TRANSFORMATIONS: dict[str, str] = {
    "lozi": "loga", "lozima": "loga", "pjesi": "pjeh", "pjesima": "pjeh",
    "vojci": "vojka", "bojci": "bojka", "jaci": "jak", "jacima": "jak",
    "čajan": "čajni", "ijeran": "ijerni", "laran": "larni",
    "ijesan": "ijesni", "anjac": "anjca", "ajac": "ajca", "ajaca": "ajca",
    "ljaca": "ljca", "ljac": "ljca", "ejac": "ejca", "ejaca": "ejca",
    "ojac": "ojca", "ojaca": "ojca", "ajaka": "ajka", "ojaka": "ojka",
    "šaca": "šca", "šac": "šca", "inzima": "ing", "inzi": "ing",
    "tvenici": "tvenik", "tetici": "tetika", "teticima": "tetika",
    "nstava": "nstva", "nicima": "nik", "nici": "nik",
    "ticima": "tik", "tici": "tik", "zicima": "zik", "zici": "zik",
    "snici": "snik", "kuse": "kusi", "kusan": "kusni", "kustava": "kustva",
    "dušan": "dušni", "antan": "antni", "bilan": "bilni", "tilan": "tilni",
    "avilan": "avilni", "silan": "silni", "gilan": "gilni", "rilan": "rilni",
    "nilan": "nilni", "alan": "alni", "ozan": "ozni", "rave": "ravi",
    "stavan": "stavni", "pravan": "pravni", "tivan": "tivni",
    "sivan": "sivni", "atan": "atni", "cenata": "centa", "denata": "denta",
    "genata": "genta", "lenata": "lenta", "menata": "menta",
    "jenata": "jenta", "venata": "venta", "tetan": "tetni",
    "pletan": "pletni", "šave": "šavi", "manata": "manta",
    "tanata": "tanta", "lanata": "lanta", "sanata": "santa",
    "ačak": "ačka", "ačaka": "ačka", "ušak": "uška", "atak": "atka",
    "ataka": "atka", "atci": "atka", "atcima": "atka", "etak": "etka",
    "etaka": "etka", "itak": "itka", "itaka": "itka", "itci": "itka",
    "otak": "otka", "otaka": "otka", "utak": "utka", "utaka": "utka",
    "utci": "utka", "utcima": "utka", "eskan": "eskna", "tičan": "tični",
    "ojsci": "ojska", "esama": "esma", "metara": "metra",
    "centar": "centra", "centara": "centra", "istara": "istra",
    "istar": "istra", "ošću": "osti", "daba": "dba", "čcima": "čka",
    "čci": "čka", "mac": "mca", "maca": "mca", "naca": "nca", "nac": "nca",
    "voljan": "voljni", "anaka": "anki", "vac": "vca", "vaca": "vca",
    "saca": "sca", "sac": "sca", "raca": "rca", "rac": "rca",
    "aoca": "alca", "alaca": "alca", "alac": "alca", "elaca": "elca",
    "elac": "elca", "olaca": "olca", "olac": "olca", "olce": "olca",
    "njac": "njca", "njaca": "njca", "ekata": "ekta", "ekat": "ekta",
    "izam": "izma", "izama": "izma", "jebe": "jebi", "baci": "baci",
    "ašan": "ašni",
    # Sibilarization k -> c before -i: masculine plurals (koraci, počeci,
    # trenuci), feminine dative/locative (ruci, odluci) and -ći imperatives
    # (povuci). -icima is always a -k plural (-ica nouns take -icama);
    # bare -ici (stranici) and -eci (mjeseci) are left alone: there -c- is
    # usually part of the noun.
    "acima": "ak", "icima": "ik", "ocima": "ok",
    "ucima": "uk", "aci": "ak", "oci": "ok", "uci": "uk",
    # l -> o vocalization: masculine -eo stands for -el- (počeo/počela,
    # doveo/dovela, debeo/debela, anđeo/anđela); stem it as the feminine.
    "eo": "ela",
    # Fleeting a in the genitive plural of -stvo nouns after a consonant
    # (ministarstava, svojstava, jamstava, sredstava, bogatstava), extending
    # the v0.1 nstava/kustava entries; after a vowel -stava is usually a
    # verb or noun with a stable a (ostava, zaustava). -uštava: društava.
    "rstava": "rstva", "jstava": "jstva", "mstava": "mstva",
    "dstava": "dstva", "tstava": "tstva", "lstava": "lstva",
    "vstava": "vstva", "kstava": "kstva", "pstava": "pstva",
    "bstava": "bstva", "gstava": "gstva", "uštava": "uštva",
    # Masculine l-participle of -ići compounds (došao, prošao, otišao,
    # naišao, našao, izašao, pronašao): read as the present stem (dođe,
    # prođe, otiđe, naiđe, nađe, izađe), which došla/prošli also reach.
    # -ušao is left alone because a-verbs in -šati share it (pokušao,
    # slušao); -ašao a-verbs need a root in -aš- (ponašao, obnašao), which
    # is rare.
    "ošao": "ođe", "išao": "iđe", "ašao": "ađe",
    # Imperative plural of velar -ći verbs sibilarizes k -> c (recite,
    # recimo, povucite, izvucimo); -ecite/-ecimo/-ucite/-ucimo are only
    # verbal, unlike bare -eci (mjeseci).
    "ecite": "ek", "ecimo": "ek", "ucite": "uk", "ucimo": "uk",
}

# Word classes of the suffix rules. Steps after stripping read the class of
# the rule that fired and the ending it removed instead of guessing them
# from the stem's last letters.
NOUN = "noun"
ADJ = "adj"
VERB_A = "verb-a"            # a-verbs (gleda-ti, -ova-ti, -ira-ti)
VERB_I = "verb-i"            # i-verbs (radi-ti)
VERB_E = "verb-e"            # e-presents (-uj-e, -n-e, ved-e, kaž-e)
L_PARTICIPLE = "l-participle"  # -l-/-la/-li after any thematic vowel
CATCH_ALL = "catch-all"      # bare endings, no class evidence
WORD_CLASSES = (NOUN, ADJ, VERB_A, VERB_I, VERB_E, L_PARTICIPLE, CATCH_ALL)


class Rule(NamedTuple):
    """A suffix rule: ^(stem)(suffix1|suffix2|...)$ for one word class.

    A catch-all rule has the non-greedy stem `.+?` (longest suffix first);
    every other rule is greedy (shortest suffix first).
    """

    word_class: str
    stem: str
    suffixes: str


# Suffix stripping rules: (word class, stem pattern, suffix alternatives).
# Each compiles to ^(stem_pattern)(suffix1|suffix2|...)$.
# Ordered by specificity — first match wins.
# The v0.1 rule set, in its original order, plus additions found by the
# autoresearch loop (the .+ed rule, non-greedy catch-alls).
_RULES: list[Rule] = [
    # --- Nouns ---
    Rule(ADJ, '.+(s|š)k', 'ijima|ijega|ijemu|ijem|ijim|ijih|ijoj|ijeg|iji|ije|ija|oga|ome|omu|ima|og|om|im|ih|oj|i|e|o|a|u'),
    Rule(NOUN, '.+(s|š)tv', 'ima|om|o|a|u'),
    Rule(NOUN, '.+(t|m|p|r|g)anij', 'ama|ima|om|a|u|e|i|'),
    Rule(NOUN, '.+an', 'inom|ina|inu|ine|ima|in|om|u|i|a|e|'),
    Rule(NOUN, '.+in', 'ima|ama|om|a|e|i|u|o|'),
    Rule(NOUN, '.+on', 'ovima|ova|ove|ovi|ima|om|a|e|i|u|'),
    Rule(ADJ, '.+n', 'ijima|ijega|ijemu|ijeg|ijem|ijim|ijih|ijoj|iji|ije|ija|iju|ima|ome|omu|oga|oj|om|ih|im|og|o|e|a|u|i|'),
    # --- Ć ---
    Rule(ADJ, '.+(a|e|u)ć', 'oga|ome|omu|ega|emu|ima|oj|ih|om|eg|em|og|uh|im|e|a'),
    # --- G ---
    Rule(NOUN, '.+ugov', 'ima|i|e|a'),
    Rule(NOUN, '.+ug', 'ama|om|a|e|i|u|o'),
    # Nouns in -log follow a vowel (dijalog, psiholog, prilog, nalog) or a
    # prefix ending in b/d/z (oblog, prijedlog, razlog); after -e- or another
    # consonant -log is an adjective genitive (cijel-og, topl-og, prošl-og).
    Rule(NOUN, '.*([aiou]|[bdz])log', 'ama|om|a|u|e|'),
    Rule(NOUN, '.+[^eo]g', 'ovima|ama|ovi|ove|ova|om|a|e|i|u|o|'),
    # --- I ---
    Rule(NOUN, '.+(rrar|ott|ss|ll)i', 'jem|ja|ju|o|'),
    # --- J ---
    Rule(VERB_E, '.+uj', 'ući|emo|ete|mo|te|em|eš|e|u|'),
    # Dative/locative -u of -aj nouns. -čaj/-caj/-žaj/-đaj are noun
    # suffixes (slučaj, utjecaj, položaj, događaj) whose -aju outnumbers the
    # a-verb 3pl (pričaju, bacaju, pružaju) by token. Before -raj only a
    # vowelless onset marks the noun (kraj-u); a-verb 3pl -raju has a
    # syllable before it (igraju, smatraju, otvaraju).
    Rule(NOUN, '.+(c|č|ž|đ)aj', 'u'),
    Rule(NOUN, '[^aeiou]+raj', 'u'),
    Rule(NOUN, '.+(c|č|ć|đ|l|r)aj', 'evima|evi|eva|eve|ama|ima|em|a|e|i|'),
    Rule(NOUN, '.+(b|c|d|l|n|m|ž|g|f|p|r|s|t|z)ij', 'ima|ama|om|a|e|i|u|o|'),
    # --- L ---
    Rule(NOUN, '.+[^z]nal', 'ima|ama|om|a|e|i|u|o|'),
    # The Latin -ijal suffix follows -c- or vowel+r (potencijal, materijal);
    # after other consonants -ijal- is a verb's -ija- + l-participle
    # (odbijala, zagrijali, smijali).
    Rule(NOUN, '.+(c|[aeiou]r)ijal', 'ima|ama|om|a|e|i|u|o|'),
    # Neuter -ozilo nouns (vozilo, prijevozilo) take -o like the other cases.
    Rule(NOUN, '.+ozil', 'ima|om|a|e|u|i|o|'),
    Rule(NOUN, '.+olov', 'ima|i|a|e'),
    Rule(NOUN, '.+ol', 'ima|om|a|u|e|i|'),
    # --- M ---
    Rule(NOUN, '.+lem', 'ama|ima|om|a|e|i|u|o|'),
    # Masculine -ram nouns are -gram/-hram/-sram (program, kilogram, hram);
    # elsewhere -rama is a feminine -ra noun's plural (mjerama, sestrama).
    Rule(NOUN, '.*(g|h|s)ram', 'ama|om|a|e|i|u|'),
    # --- R ---
    Rule(NOUN, '.+(a|d|e|o)r', 'ama|ima|om|u|a|e|i|'),
    # --- S ---
    Rule(NOUN, '.+(e|i)s', 'ima|om|e|a|u'),
    # --- Š ---
    Rule(NOUN, '.+(t|n|j|k|j|t|b|g|v)aš', 'ama|ima|om|em|a|u|i|e'),
    Rule(NOUN, '.+(e|i)š', 'ima|ama|om|em|i|e|a|u'),
    # --- T ---
    Rule(NOUN, '.+ikat', 'ima|om|a|e|i|u|o|'),
    Rule(NOUN, '.+lat', 'ima|om|a|e|i|u|o|'),
    # Verb e-class present (provesti, jesti) — insert before noun .+et
    Rule(VERB_E, '.+ed', 'ete|emo|eš|em|e|u'),
    # e-class present after a palatal (kaž-ete, piš-eš, dođ-ete), before
    # the -et noun rule would read kažete as kažet-e
    Rule(VERB_E, '.+(č|ć|đ|š|ž)', 'ete|eš'),
    # no -e: -ete is far more often the 2pl present (kren-ete, uzm-ete)
    # than the accusative plural of an -et noun (uvjet-e)
    Rule(NOUN, '.+et', 'ama|ima|om|a|i|u|o|'),
    Rule(NOUN, '.+(e|i|k|o)st', 'ima|ama|om|a|e|i|u|o|'),
    Rule(NOUN, '.+išt', 'ima|em|a|e|u'),
    # --- V ---
    Rule(VERB_A, '.+ova', 'smo|ste|hu|ti|še|li|la|le|lo|t|h|o'),
    Rule(ADJ, '.+(a|e|i)v', 'ijemu|ijima|ijega|ijeg|ijem|ijim|ijih|ijoj|oga|ome|omu|ima|ama|iji|ije|ija|iju|im|ih|oj|om|og|i|a|u|e|o|'),
    Rule(ADJ, '.+[^dkml]ov', 'ijemu|ijima|ijega|ijeg|ijem|ijim|ijih|ijoj|oga|ome|omu|ima|iji|ije|ija|iju|im|ih|oj|om|og|i|a|u|e|o|'),
    Rule(NOUN, '.+(m|l)ov', 'ima|om|a|u|e|i|'),
    # --- Adjectives ---
    Rule(ADJ, '.+el', 'ijemu|ijima|ijega|ijeg|ijem|ijim|ijih|ijoj|oga|ome|omu|ima|iji|ije|ija|iju|im|ih|oj|om|og|i|a|u|e|o|'),
    Rule(ADJ, '.+(a|e|š)nj', 'ijemu|ijima|ijega|ijeg|ijem|ijim|ijih|ijoj|oga|ome|omu|ima|iji|ije|ija|iju|ega|emu|eg|em|im|ih|oj|om|og|a|e|i|o|u'),
    Rule(ADJ, '.+čin', 'ama|ome|omu|oga|ima|og|om|im|ih|oj|a|u|i|o|e|'),
    Rule(VERB_I, '.+roši', 'vši|smo|ste|še|mo|te|ti|li|la|lo|le|m|š|t|h|o'),
    Rule(ADJ, '.+oš', 'ijemu|ijima|ijega|ijeg|ijem|ijim|ijih|ijoj|oga|ome|omu|ima|iji|ije|ija|iju|im|ih|oj|om|og|i|a|u|e|'),
    Rule(ADJ, '.+(e|o)vit', 'ijima|ijega|ijemu|ijem|ijim|ijih|ijoj|ijeg|iji|ije|ija|oga|ome|omu|ima|og|om|im|ih|oj|i|e|o|a|u|'),
    Rule(ADJ, '.+ast', 'ijima|ijega|ijemu|ijem|ijim|ijih|ijoj|ijeg|iji|ije|ija|oga|ome|omu|ima|og|om|im|ih|oj|i|e|o|a|u|'),
    Rule(ADJ, '.+k', 'ijemu|ijima|ijega|ijeg|ijem|ijim|ijih|ijoj|oga|ome|omu|ima|iji|ije|ija|iju|im|ih|oj|om|og|i|a|u|e|o|'),
    # --- Verbs ---
    Rule(VERB_A, '.+(e|a|i|u)va', 'jući|smo|ste|jmo|jte|ju|la|le|li|lo|mo|na|ne|ni|no|te|ti|še|hu|h|j|m|n|o|t|v|š|'),
    Rule(VERB_A, '.+ir', 'ujemo|ujete|ujući|ajući|ivat|ujem|uješ|ujmo|ujte|avši|asmo|aste|ati|amo|ate|aju|aše|ahu|ala|alo|ali|ale|uje|uju|uj|al|an|am|aš|at|ah|ao'),
    Rule(VERB_I, '.+ač', 'ismo|iste|iti|imo|ite|iše|eći|ila|ilo|ili|ile|ena|eno|eni|ene|io|im|iš|it|ih|en|i|e'),
    Rule(VERB_A, '.+ača', 'vši|smo|ste|smo|ste|hu|ti|mo|te|še|la|lo|li|le|ju|na|no|ni|ne|o|m|š|t|h|n'),
    # --- Verb n-class ---
    # -nuti verbs; the passive participle -nut- takes every adjective ending
    # (spomenut-a, spomenut-ih, spomenut-og), not only -ut/-uta/-uti/-uto
    Rule(VERB_E, '.+n', 'utima|uvši|usmo|uste|utih|utim|utog|utom|utoj|ući|imo|ite|emo|ete|ula|ulo|ule|uli|uto|uti|uta|ute|utu|em|eš|uo|ut|e|u|i'),
    Rule(VERB_I, '.+ni', 'vši|smo|ste|ti|mo|te|mo|te|la|lo|le|li|m|š|o'),
    # --- Verb a-class ---
    Rule(VERB_A, '.+((a|r|i|p|e|u)st|[^o]g|ik|uc|oj|aj|lj|ak|ck|čk|šk|uk|nj|im|ar|at|et|št|it|ot|ut|zn|zv)a', 'jući|vši|smo|ste|jmo|jte|jem|mo|te|je|ju|ti|še|hu|la|li|le|lo|na|no|ni|ne|t|h|o|j|n|m|š'),
    Rule(VERB_A, '.+ur', 'ajući|asmo|aste|ajmo|ajte|amo|ate|aju|ati|aše|ahu|ala|ali|ale|alo|ana|ano|ani|ane|al|at|ah|ao|aj|an|am|aš'),
    Rule(VERB_E, '.+(a|i|o)staj', 'asmo|aste|ahu|ati|emo|ete|aše|ali|ući|ala|alo|ale|mo|ao|em|eš|at|ah|te|e|u|'),
    # l-participles used as adjectives (ostali, nastali, preostali) take the
    # adjective case endings too: ostalih, ostalim, ostalog, ostaloj.
    Rule(L_PARTICIPLE, '.+(b|c|č|ć|d|e|f|g|j|k|n|r|t|u|v)a', 'lama|lima|loga|lome|lomu|lih|lim|log|loj|lom|lu|li|la|le|lo|l'),
    Rule(NOUN, '.+(t|č|j|ž|š)aj', 'evima|evi|eva|eve|ama|ima|em|a|e|i|'),
    Rule(VERB_A, '.+([^o]m|ič|nč|uč|b|c|ć|d|đ|h|j|k|l|n|p|r|s|š|v|z|ž)a', 'jući|vši|smo|ste|jmo|jte|mo|te|ju|ti|še|hu|la|li|le|lo|na|no|ni|ne|t|h|o|j|n|m|š'),
    Rule(VERB_E, '.+(a|i|o)sta', 'dosmo|doste|doše|nemo|demo|nete|dete|nimo|nite|nila|vši|nem|dem|neš|deš|doh|de|ti|ne|nu|du|la|li|lo|le|t|o'),
    Rule(VERB_A, '.+ta', 'smo|ste|jmo|jte|vši|ti|mo|te|ju|še|la|lo|le|li|na|no|ni|ne|n|j|o|m|š|t|h'),
    Rule(VERB_A, '.+inj', 'asmo|aste|ati|emo|ete|ali|ala|alo|ale|aše|ahu|em|eš|at|ah|ao'),
    Rule(VERB_E, '.+as', 'temo|tete|timo|tite|tući|tem|teš|tao|te|li|ti|la|lo|le'),
    # --- Verb i-class ---
    Rule(VERB_I, '.+(elj|ulj|tit|ac|ič|od|oj|et|av|ov)i', 'vši|eći|smo|ste|še|mo|te|ti|li|la|lo|le|m|š|t|h|o'),
    Rule(VERB_I, '.+(tit|jeb|ar|ed|uš|ič)i', 'jemo|jete|jem|ješ|smo|ste|jmo|jte|vši|mo|še|te|ti|ju|je|la|lo|li|le|t|m|š|h|j|o'),
    Rule(VERB_I, '.+(b|c|č|ć|d|đ|g|h|j|k|l|m|n|p|r|s|š|t|v|z|ž)i', 'jemo|jete|jem|ješ|smo|ste|jmo|jte|vši|mo|lu|še|te|ti|ju|je|la|lo|li|le|t|m|š|h|j|o'),
    Rule(VERB_I, '.+luč', 'ujete|ujući|ujemo|ujem|uješ|ismo|iste|ujmo|ujte|uje|uju|iše|iti|imo|ite|ila|ilo|ili|ile|ena|eno|eni|ene|uj|io|en|im|iš|it|ih|e|i'),
    Rule(VERB_E, '.+jeti', 'smo|ste|še|mo|te|ti|li|la|lo|le|m|š|t|h|o'),
    # --- L-participle ---
    Rule(L_PARTICIPLE, '.+e', 'lama|lima|lom|lu|li|la|le|lo|l'),
    Rule(L_PARTICIPLE, '.+i', 'lama|lima|lom|lu|li|la|le|lo|l'),
    # --- Adjective participle ---
    Rule(ADJ, '.+at', 'ijega|ijemu|ijima|ijeg|ijem|ijih|ijim|ima|oga|ome|omu|iji|ije|ija|iju|oj|og|om|im|ih|a|u|i|e|o|'),
    Rule(VERB_E, '.+et', 'avši|ući|emo|imo|em|eš|e|u|i'),
    # --- Catch-all rules (non-greedy stems, results.tsv #2) ---
    Rule(CATCH_ALL, '.+?', 'ajući|alima|alom|avši|asmo|aste|ajmo|ajte|ivši|amo|ate|aju|ati|aše|ahu|ali|ala|ale|alo|ana|ano|ani|ane|am|aš|at|ah|ao|aj|an'),
    Rule(CATCH_ALL, '.+?', 'anje|enje|anja|enja|enom|enoj|enog|enim|enih|anom|anoj|anog|anim|anih|eno|ovi|ova|oga|ima|ove|enu|anu|ena|ama'),
    Rule(CATCH_ALL, '.+?', 'nijega|nijemu|nijima|nijeg|nijem|nijim|nijih|nima|niji|nije|nija|niju|noj|nom|nog|nim|nih|an|na|nu|ni|ne|no'),
    # Long pronominal dative/locative of adjectives and determiners. Soft
    # -emu follows a palatal (našemu, kojemu, nečemu); hard -ome/-omu follow
    # the adjective-forming -k-/-n-/-v- (ljudskome, glavnome, novome, svakomu).
    # Elsewhere they are a noun's -em-u/-om-e (problemu, diplome, sindromu).
    Rule(ADJ, '.+(č|ć|đ|j|š|ž)', 'emu'),
    Rule(ADJ, '.+(k|n|v)', 'ome|omu'),
    # Soft adjective/pronoun genitive -eg/-ega, the counterpart of -og/-oga,
    # follows a palatal or j (našeg, općeg, nečega, boljeg, posljednjeg,
    # kojeg, svojeg, dječjeg). -ijeg is the comparative (starijeg) only
    # with a syllable before -ij: after a vowelless onset it is a noun's jat
    # root (snijeg, bijeg, brijeg). After other consonants -eg/-ega belongs
    # to a noun (kolega, bubreg, opseg, strateg).
    Rule(ADJ, '.+(č|ć|đ|š|ž|[^i]j)', 'ega|eg'),
    Rule(ADJ, '.*[aeiou].*ij', 'ega|eg'),
    Rule(CATCH_ALL, '.+?', 'emo|ete|amo|ate|imo|ite|om|og|im|ih|em|eš|oj|an|u|o|i|e|a'),
]

# Precompiled regex patterns for suffix stripping
WORD_PATTERNS: list[re.Pattern[str]] = [
    re.compile(rf"^({rule.stem})({rule.suffixes})$")
    for rule in _RULES
]

for _rule in _RULES:
    assert _rule.word_class in WORD_CLASSES, _rule
    assert (_rule.stem == ".+?") == (_rule.word_class == CATCH_ALL), _rule
