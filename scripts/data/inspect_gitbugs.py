import csv, sys, ast, re, collections
csv.field_size_limit(sys.maxsize)
b = "data/external/gitbugs"

def clean_id(x):
    m = re.fullmatch(r"\s*(\d+)\.?\s*", str(x))
    return int(m.group(1)) if m else None

with open(f"{b}/vscode_full/vscode_bugs.csv", newline="", encoding="utf-8") as f:
    full = list(csv.DictReader(f))
created = {}; cnt = collections.Counter()
for r in full:
    i = clean_id(r["Issue id"]); cnt[i] += 1; created[i] = r["Created"]
print("repeated ids in full file:", [i for i, c in cnt.items() if c > 1])

with open(f"{b}/repo/ms_vscode_bugs/vscode_bugs-combined.csv", newline="", encoding="utf-8") as f:
    comb = list(csv.DictReader(f))
pairs = []; sizes = collections.Counter(); odd = []; bad_master = 0
for r in comb:
    m = clean_id(r["Issue id"])
    if m is None: bad_master += 1; continue
    try: raw = ast.literal_eval(r["Duplicates"])
    except Exception: odd.append(("unparsable", r["Duplicates"][:60])); continue
    d = []
    for x in raw:
        c = clean_id(x)
        if c is None: odd.append(("bad id", x))
        else:
            if str(x).strip() != str(c): odd.append(("needed cleaning", x))
            d.append(c)
    sizes[len(d)] += 1
    pairs += [(m, x) for x in d]

print("\nrows:", len(comb), "| bad master ids:", bad_master)
print("odd entries:", len(odd), odd[:10])
masters = {m for m, _ in pairs}; dups = [x for _, x in pairs]
print("clusters (masters):", len(masters), "| pairs:", len(pairs), "| unique duplicate ids:", len(set(dups)))
print("cluster size distribution:", sorted(sizes.items())[:8], "... max", max(sizes))
print("masters not in full file:", sum(1 for m in masters if m not in created))
print("duplicate ids not in full file:", sum(1 for x in set(dups) if x not in created))
print("dup id under several masters:", sum(1 for c in collections.Counter(dups).values() if c > 1))
print("ids that are both master and listed duplicate:", len(masters & set(dups)))
later = sum(1 for m, x in pairs if m in created and x in created and created[x] > created[m])
earlier = sum(1 for m, x in pairs if m in created and x in created and created[x] < created[m])
print(f"listed duplicate created AFTER master: {later} | BEFORE: {earlier}")
yr = collections.Counter(created[x][:4] for x in dups if x in created)
print("duplicate reports by year created:", sorted(yr.items()))
