import csv, sys, ast, re, collections
csv.field_size_limit(sys.maxsize)
b = "data/external/gitbugs"

def cid(x):
    m = re.fullmatch(r"(\d+)\.?", str(x).strip())
    if not m: return None
    d = m.group(1)
    return None if (len(d) > 1 and d.startswith("0")) else int(d)

created = {}
with open(f"{b}/vscode_full/vscode_bugs.csv", newline="", encoding="utf-8") as f:
    for r in csv.DictReader(f):
        created[cid(r["Issue id"])] = r["Created"]

edges, dropped = set(), 0
with open(f"{b}/repo/ms_vscode_bugs/vscode_bugs-combined.csv", newline="", encoding="utf-8") as f:
    for r in csv.DictReader(f):
        m = cid(r["Issue id"])
        for x in ast.literal_eval(r["Duplicates"]):
            c = cid(x)
            if m is None or c is None or c == m: dropped += 1; continue
            edges.add((min(m, c), max(m, c)))
print("unique undirected pairs:", len(edges), "| dropped entries:", dropped)

parent = {}
def find(a):
    parent.setdefault(a, a)
    while parent[a] != a:
        parent[a] = parent[parent[a]]; a = parent[a]
    return a
for a, c in edges: parent[find(a)] = find(c)
comps = collections.defaultdict(set)
for a in list(parent): comps[find(a)].add(a)
sizes = collections.Counter(len(m) for m in comps.values())
print("components:", len(comps), "| size distribution:", sorted(sizes.items())[:8], "| max", max(sizes))

both = [(a, c) for a, c in edges if a in created and c in created]
print("pairs with text on both ends:", len(both))
usable = [m for m in comps.values() if sum(1 for i in m if i in created) >= 2]
print("components with at least 2 members that have text:", len(usable),
      "| members with text:", sum(1 for m in usable for i in m if i in created))
yr = collections.Counter(max(created[a], created[c])[:4] for a, c in both)
print("pairs with text on both ends, by year of the later report:", sorted(yr.items()))

ids = {i for e in edges for i in e}
missing = sorted(i for i in ids if i not in created)
have = sorted(i for i in ids if i in created)
print("pair ids with no text:", len(missing), "| with text:", len(have))
if missing: print("missing id range:", missing[0], "to", missing[-1], "| sample:", missing[:3], missing[len(missing)//2], missing[-1])
if have: print("text id range:", have[0], "to", have[-1])
