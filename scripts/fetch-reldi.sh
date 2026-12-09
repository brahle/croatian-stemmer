#!/usr/bin/env bash
# Download the second held-out corpus, ReLDI-NormTagNER-hr 3.0 (CLARIN.SI,
# http://hdl.handle.net/11356/1793, CC BY-SA 4.0): 89,855 tokens of Croatian
# tweets with manual lemmas and parts of speech. It stays in the gitignored
# data/ like hr500k: the licence allows redistribution, but the tweets are
# identifiable people's posts, so the repository does not carry them.
#
#   scripts/fetch-reldi.sh
#   cat data/reldi-normtagner-hr-3.0/*.conllu | python evaluate_score.py --corpus - --correct-forms
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."

DEST=data/reldi-normtagner-hr-3.0
BASE=https://www.clarin.si/repository/xmlui/bitstream/handle/11356/1793
mkdir -p "$DEST"

fetch() {
  local name=$1 sequence=$2 sha256=$3
  local file="$DEST/reldi-normtagner-hr-$name.conllu.gz"
  if [[ ! -f "$file" ]]; then
    curl -sSfL -o "$file.part" "$BASE/reldi-normtagner-hr-$name.conllu.gz?sequence=$sequence&isAllowed=y"
    mv "$file.part" "$file"
  fi
  echo "$sha256  $file" | shasum -a 256 -c - >/dev/null
  gzip -dc "$file" > "$DEST/reldi-normtagner-hr-$name.conllu"
}

fetch train 3 29560cfdc5f8b63316284f95c3da3cf919774f2a87f78e6673f24cad55140d56
fetch dev 4 f3aa1314c9ada43b5b8e7568167e68ef039bcea5cea2b30fce20a882fdfce5e4
fetch test 5 431ae9c8f8020f4de71f7e08a41779a46ca5fee2f1e559ac601476ef7ffd9f89
echo "ReLDI-NormTagNER-hr 3.0 in $DEST"
