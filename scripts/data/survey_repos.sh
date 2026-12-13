#!/usr/bin/env bash
# Survey candidate repos for Dispatch. Needs: gh (logged in), jq.
# Output goes to data/survey/ (gitignored). Safe to rerun.
set -uo pipefail
command -v gh >/dev/null && command -v jq >/dev/null || { echo "need gh and jq"; exit 1; }

REPOS=(
  microsoft/vscode apache/airflow denoland/deno home-assistant/core
  nodejs/node pytorch/pytorch numpy/numpy kubernetes/kubernetes
  tensorflow/tensorflow pandas-dev/pandas scikit-learn/scikit-learn django/django
)

OUT=data/survey
mkdir -p "$OUT"
SINCE=$(date -d '1 year ago' +%F)
CUTOFF=$(date -d '1 year ago' +%s)
SUMMARY="$OUT/summary.tsv"
printf 'repo\tlicence\tpushed\topen\tclosed\tnew_12m\tmain_dup_label\tdup_closed\tother_dup_labels\tnative_dup_of100\tpair_evidence_of30\tbug\tfeature\tquestion\tdocs\tverdict\n' > "$SUMMARY"

js() { jq -Rn --arg s "$1" '$s'; }          # safe GraphQL string literal
gq() { gh api graphql -f query="$1" 2>/dev/null; }

closed_count() {  # owner name label
  gq "{repository(owner:$(js "$1"),name:$(js "$2")){issues(states:CLOSED,labels:[$(js "$3")]){totalCount}}}" \
    | jq -r '.data.repository.issues.totalCount // 0'
}

find_labels() {   # owner name text limit
  gq "{repository(owner:$(js "$1"),name:$(js "$2")){labels(first:$4,query:$(js "$3")){nodes{name}}}}" \
    | jq -r '.data.repository.labels.nodes[]?.name'
}

class_best() {    # owner name text -> highest closed count among matching labels
  local best=0 c lab
  while IFS= read -r lab; do
    [ -z "$lab" ] && continue
    c=$(closed_count "$1" "$2" "$lab")
    printf '%s\t%s\t%s\n' "$3" "$c" "$lab" >> "$OUT/class_labels_${1}_${2}.tsv"
    [ "${c:-0}" -gt "$best" ] && best=${c:-0}
  done < <(find_labels "$1" "$2" "$3" 5)
  echo "$best"
}

for r in "${REPOS[@]}"; do
  o=${r%/*}; n=${r#*/}
  echo ">> $r" >&2
  : > "$OUT/class_labels_${o}_${n}.tsv"

  base=$(gq "{repository(owner:$(js "$o"),name:$(js "$n")){isArchived pushedAt hasIssuesEnabled licenseInfo{spdxId} open:issues(states:OPEN){totalCount} closed:issues(states:CLOSED){totalCount}}}")
  if [ "$(jq -r '.data.repository.hasIssuesEnabled' <<<"$base")" != "true" ]; then
    printf '%s\t-\t-\t-\t-\t-\t-\t-\t-\t-\t-\t-\t-\t-\t-\tdrop: issues disabled or repo not found\n' "$r" >> "$SUMMARY"
    continue
  fi

  lic=$(jq -r '.data.repository.licenseInfo.spdxId // "none"' <<<"$base")
  archived=$(jq -r '.data.repository.isArchived' <<<"$base")
  pushed=$(jq -r '.data.repository.pushedAt' <<<"$base")
  open=$(jq -r '.data.repository.open.totalCount' <<<"$base")
  closed=$(jq -r '.data.repository.closed.totalCount' <<<"$base")

  new12=$(gh api -X GET search/issues -f q="repo:$r is:issue created:>$SINCE" --jq .total_count 2>/dev/null || echo "?")
  sleep 2   # search API allows ~30 requests/min

  # duplicate labels with true closed counts
  dupfile="$OUT/dup_labels_${o}_${n}.tsv"; : > "$dupfile"
  while IFS= read -r lab; do
    [ -z "$lab" ] && continue
    printf '%s\t%s\n' "$(closed_count "$o" "$n" "$lab")" "$lab" >> "$dupfile"
  done < <(find_labels "$o" "$n" "dup" 30)

  main=$(awk -F'\t' '$2 !~ /^~/ && tolower($2) !~ /potential/' "$dupfile" | sort -rn | head -1)
  dup_closed=${main%%$'\t'*}; main_label=${main#*$'\t'}
  if [ -z "$main" ]; then dup_closed=0; main_label="-"; fi
  others=$(cut -f2 "$dupfile" | grep -vxF -- "$main_label" | paste -sd';' - | cut -c1-50)
  [ -z "$others" ] && others="-"

  # pair-yield sample on the main duplicate label
  pair="-"
  if [ "$main_label" != "-" ]; then
    s=$(gq "{repository(owner:$(js "$o"),name:$(js "$n")){issues(first:30,states:CLOSED,labels:[$(js "$main_label")],orderBy:{field:CREATED_AT,direction:DESC}){nodes{number comments(last:10){nodes{body}} timelineItems(itemTypes:[MARKED_AS_DUPLICATE_EVENT],first:1){totalCount}}}}}")
    evid=$(jq -r '[.data.repository.issues.nodes[]? | select((.timelineItems.totalCount>0) or ([.comments.nodes[].body | test("(?i)(duplicate|dup)[^\\n]{0,25}(#|/issues/)[0-9]+")] | any))] | length' <<<"$s" 2>/dev/null)
    tot=$(jq -r '.data.repository.issues.nodes | length' <<<"$s" 2>/dev/null)
    pair="${evid:-?}/${tot:-?}"
  fi

  # native "closed as duplicate" in the last 100 closed issues
  nat=$(gq "{repository(owner:$(js "$o"),name:$(js "$n")){issues(first:100,states:CLOSED,orderBy:{field:CREATED_AT,direction:DESC}){nodes{stateReason}}}}" \
        | jq -r '[.data.repository.issues.nodes[]? | select(.stateReason=="DUPLICATE")] | length' 2>/dev/null)
  nat=${nat:-?}

  # classification labels
  bug=$(class_best "$o" "$n" "bug")
  enh=$(class_best "$o" "$n" "enhancement")
  fea=$(class_best "$o" "$n" "feature")
  [ "$fea" -gt "$enh" ] && enh=$fea
  qst=$(class_best "$o" "$n" "question")
  doc=$(class_best "$o" "$n" "doc")

  # suggested verdict (thresholds are mine; adjust if you disagree)
  verdict="A,D"
  [ "$dup_closed" -ge 100 ] && verdict="A,B,D"
  notes=""
  [ "$lic" = "NOASSERTION" ] || [ "$lic" = "none" ] && notes="$notes; confirm licence by hand"
  [ "$(date -d "$pushed" +%s)" -lt "$CUTOFF" ] && verdict="drop: inactive"
  [ "$archived" = "true" ] && verdict="drop: archived"
  min=$(printf '%s\n' "$bug" "$enh" "$qst" "$doc" | sort -n | head -1)
  [ "$min" -lt 30 ] && notes="$notes; thin classes"
  [ "$pair" != "-" ] && [ "${pair%%/*}" != "?" ] && [ "${pair%%/*}" -lt 10 ] && [ "$dup_closed" -ge 100 ] && notes="$notes; low pair yield"

  printf '%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\n' \
    "$r" "$lic" "${pushed%%T*}" "$open" "$closed" "$new12" "$main_label" "$dup_closed" \
    "$others" "$nat" "$pair" "$bug" "$enh" "$qst" "$doc" "$verdict$notes" >> "$SUMMARY"
done

echo
column -t -s$'\t' "$SUMMARY"
echo
echo "Saved: $SUMMARY (details in $OUT/)"