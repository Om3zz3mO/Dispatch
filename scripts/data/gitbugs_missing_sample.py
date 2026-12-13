import csv, sys, ast, re, random, subprocess, json
csv.field_size_limit(sys.maxsize)
b = "data/external/gitbugs"
cid = lambda x: (int(m.group(1)) if (m := re.fullmatch(r"(\d+)\.?", str(x).strip())) and not (len(m.group(1)) > 1 and m.group(1)[0] == "0") else None)
have = {cid(r["Issue id"]) for r in csv.DictReader(open(f"{b}/vscode_full/vscode_bugs.csv", newline="", encoding="utf-8"))}
ids = set()
for r in csv.DictReader(open(f"{b}/repo/ms_vscode_bugs/vscode_bugs-combined.csv", newline="", encoding="utf-8")):
    for x in [r["Issue id"], *ast.literal_eval(r["Duplicates"])]:
        if cid(x): ids.add(cid(x))
missing = sorted(i for i in ids if i not in have)
random.seed(1)
pick = random.sample([i for i in missing if i <= 223706], 15) + missing[-5:]
for i in pick:
    p = subprocess.run(["gh", "api", f"repos/microsoft/vscode/issues/{i}"], capture_output=True, text=True)
    if p.returncode:
        print(i, "->", "NOT FOUND" if "Not Found" in p.stdout + p.stderr else p.stderr.strip()[:60]); continue
    d = json.loads(p.stdout)
    kind = "PR" if "pull_request" in d else "issue"
    print(i, kind, d["state"], d["created_at"][:10], "|", d["title"][:70])
