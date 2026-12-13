import xml.etree.ElementTree as ET, glob, os, re, json, csv, random, collections, statistics, sys
csv.field_size_limit(sys.maxsize)
root = "data/external/logchunks/LogChunks"
ansi = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]")
an = lambda s: re.sub(r"[^A-Za-z0-9]+", "", ansi.sub("", s or ""))

# developer validation, keyed by build_id
valid = {}
with open(f"{root}/developer-crossvalidation.csv", newline="", encoding="utf-8") as f:
    for r in csv.DictReader(f):
        b = (r.get("build_id") or "").strip()
        if b:
            t = lambda k: (r.get(k) or "").strip().lower() == "true"
            valid[b] = t("extraction valid") or t("valid - override")
print("validation rows:", len(valid), "| judged valid:", sum(valid.values()))

rows = []
for xf in sorted(glob.glob(f"{root}/build-failure-reason/*/*.xml")):
    lang = os.path.basename(os.path.dirname(xf)); repo = os.path.basename(xf)[:-4]
    for ex in ET.parse(xf).getroot().findall("Example"):
        rows.append(dict(lang=lang, repo=repo, log=(ex.findtext("Log") or "").strip(), chunk=ex.findtext("Chunk") or ""))
print("examples:", len(rows))

stats = collections.Counter(); ok = []; cov_all = []
for r in rows:
    path = os.path.join(root, "logs", r["log"])
    if not os.path.exists(path): stats["log missing"] += 1; continue
    text = open(path, encoding="utf-8", errors="replace").read()
    r["size"] = len(text)
    idx = collections.defaultdict(list)
    for i, line in enumerate(text.splitlines()):
        k = an(line)
        if k: idx[k].append(i)
    lines = [an(l) for l in r["chunk"].splitlines()]
    lines = [l for l in lines if len(l) >= 4]
    if not lines: stats["chunk has no usable lines"] += 1; continue
    found, ptr = [], 0
    for l in lines:
        c = idx.get(l)
        if not c: continue
        nxt = [i for i in c if i >= ptr]
        i = nxt[0] if nxt else c[0]
        found.append(i); ptr = i
    r["coverage"] = len(found) / len(lines); cov_all.append(r["coverage"])
    if r["coverage"] < 0.8: stats["coverage below 80%"] += 1; continue
    if r["size"] > 300_000: stats["log over 300 KB"] += 1; continue
    r["gold"] = [min(found), max(found)]; r["n_lines"] = len(lines)
    bid = os.path.basename(r["log"])[:-4]
    r["validated"] = valid.get(bid)
    ok.append(r)

b = collections.Counter("100%" if c == 1 else ">=80%" if c >= .8 else ">=50%" if c >= .5 else "<50%" for c in cov_all)
print("coverage of chunk lines:", dict(b))
print("excluded:", dict(stats), "| eligible:", len(ok), "| repos:", len({r["repo"] for r in ok}))
print("eligible and developer-validated:", sum(1 for r in ok if r["validated"]), "| not in validation file:", sum(1 for r in ok if r["validated"] is None))
print("log size chars of eligible: median", int(statistics.median(r["size"] for r in ok)), "max", max(r["size"] for r in ok))
print("gold span lines: median", int(statistics.median(r["gold"][1]-r["gold"][0]+1 for r in ok)))

random.seed(7)
by_repo = collections.defaultdict(list)
for r in ok: by_repo[r["repo"]].append(r)
picked, seen = [], set()
for repo in sorted(by_repo):
    c = by_repo[repo][:]; random.shuffle(c); c.sort(key=lambda r: not r["validated"])
    for r in c:
        k = an(r["chunk"])
        if k not in seen: seen.add(k); picked.append(r); break
by_lang = collections.defaultdict(list)
for r in picked: by_lang[r["lang"]].append(r)
final = []
while len(final) < 40 and any(by_lang.values()):
    for l in sorted(by_lang):
        if by_lang[l] and len(final) < 40: final.append(by_lang[l].pop())
print("selected:", len(final), "| languages:", len({r["lang"] for r in final}), "| validated among them:", sum(1 for r in final if r["validated"]))
os.makedirs("splits", exist_ok=True)
json.dump([{k: r[k] for k in ("log","repo","lang","validated","gold","coverage")} for r in final], open("splits/logchunks_cases.json","w"), indent=1)
print("wrote splits/logchunks_cases.json")
