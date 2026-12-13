#!/usr/bin/env bash
# Final survey for Dispatch. Needs gh (logged in) and jq. Safe to rerun.
set -uo pipefail
MAP=scripts/data/label_map.json
OUT=data/survey/final
PAGES=3                       # 3 x 100 issues sampled per repo for pair yield
mkdir -p "$OUT"
[ -f "$MAP" ] || { echo "missing $MAP"; exit 1; }

retry() {  # run a command up to 4 times until it prints something
  local i out
  for i in 1 2 3 4; do
    if out=$("$@" 2>/dev/null) && [ -n "$out" ]; then printf '%s' "$out"; return 0; fi
    sleep $((i * 8))
  done
  return 1
}

# closed-issue count for an OR-union of labels (empty list = all closed issues)
search_count() {
  local repo=$1 labels=$2 lab q
  lab=$(jq -r 'map("\"" + . + "\"") | join(",")' <<<"$labels")
  q="repo:$repo is:issue is:closed"
  [ -n "$lab" ] && q="$q label:$lab"
  sleep 2.5                    # search API allows ~30 requests/min
  retry gh api -X GET search/issues -f q="$q" --jq .total_count || echo "?"
}

class_count() {  # repo labels -> count, or 0 if the class has no labels
  [ "$(jq length <<<"$2")" -eq 0 ] && { echo 0; return; }
  search_count "$1" "$2"
}

JQ_ROWS='.data.repository.issues.nodes[] | . as $i
 | ([$i.timelineItems.nodes[]? | .duplicateOf?.number? | select(. != null)] | first) as $nat
 | ([$i.comments.nodes[]?.body | capture("(?i)duplicate[^\\n]{0,40}(#|/issues/)(?<n>[0-9]+)")? | .n] | first) as $txt
 | [$i.number, ($nat // $txt // ""), (if $nat then "native" elif $txt then "comment" else "none" end)] | @tsv'

sample_pairs() {  # owner name labels_json -> prints "pairs sample"
  local o=$1 n=$2 labels=$3 cursor="" after larg="" p res
  local file="$OUT/pairs_${o}_${n}.tsv"; : > "$file"
  [ "$(jq length <<<"$labels")" -gt 0 ] && larg="labels:$(jq -c . <<<"$labels"),"
  for p in $(seq 1 "$PAGES"); do
    after=""; [ -n "$cursor" ] && after=",after:\"$cursor\""
    res=$(retry gh api graphql -f query="{repository(owner:\"$o\",name:\"$n\"){issues(first:100,states:CLOSED,${larg}orderBy:{field:CREATED_AT,direction:DESC}${after}){pageInfo{hasNextPage endCursor} nodes{number comments(last:10){nodes{body}} timelineItems(itemTypes:[CLOSED_EVENT],last:3){nodes{... on ClosedEvent{duplicateOf{... on Issue{number}}}}}}}}}") || break
    jq -r "$JQ_ROWS" <<<"$res" >> "$file" 2>/dev/null
    [ "$(jq -r '.data.repository.issues.pageInfo.hasNextPage' <<<"$res")" = "true" ] || break
    cursor=$(jq -r '.data.repository.issues.pageInfo.endCursor' <<<"$res")
  done
  # a pair needs an original that is a different issue
  awk -F'\t' '{t++} $2!="" && $2!=$1 {k++} END{printf "%d %d", k+0, t+0}' "$file"
}

SUMMARY="$OUT/summary.tsv"
printf 'repo\tbug\tfeature\tquestion\tdocs\tdup_total\tsample\tpairs\trate_pct\test_pairs\tsuggest\n' > "$SUMMARY"

for r in $(jq -r 'keys[]' "$MAP"); do
  o=${r%/*}; n=${r#*/}
  echo ">> $r" >&2
  get() { jq -c --arg r "$r" --arg k "$1" '.[$r][$k]' "$MAP"; }
  bug=$(class_count "$r" "$(get bug)");      feat=$(class_count "$r" "$(get feature)")
  qst=$(class_count "$r" "$(get question)"); doc=$(class_count "$r" "$(get docs)")
  dupl=$(get dup)

  if [ "$(jq length <<<"$dupl")" -gt 0 ]; then
    dup_total=$(search_count "$r" "$dupl"); tag=""
  else
    dup_total=$(search_count "$r" "[]"); tag="~"     # native method: rate x all closed
  fi
  read -r pairs sample < <(sample_pairs "$o" "$n" "$dupl")

  rate=$(awk -v p="$pairs" -v s="$sample" 'BEGIN{ if(s>0) printf "%.1f", 100*p/s; else print "?" }')
  est=$(awk -v t="$dup_total" -v p="$pairs" -v s="$sample" 'BEGIN{ if(s>0 && t+0>0) printf "%d", t*p/s; else print "?" }')

  suggest="D"
  total=$(( ${bug//[!0-9]/0} + ${feat//[!0-9]/0} + ${qst//[!0-9]/0} + ${doc//[!0-9]/0} ))
  big=0; for v in "$bug" "$feat" "$qst" "$doc"; do [[ "$v" =~ ^[0-9]+$ ]] && [ "$v" -ge 100 ] && big=$((big+1)); done
  [ "$total" -ge 2000 ] && [ "$big" -ge 3 ] && suggest="A,$suggest"
  [[ "$est" =~ ^[0-9]+$ ]] && [ "$est" -ge 50 ] && suggest="${suggest/D/B,D}"

  printf '%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s%s\t%s\n' \
    "$r" "$bug" "$feat" "$qst" "$doc" "$dup_total" "$sample" "$pairs" "$rate" "$tag" "$est" "$suggest" >> "$SUMMARY"
done

echo; column -t -s$'\t' "$SUMMARY"
echo; echo "Saved: $SUMMARY and per-repo pair samples in $OUT/"