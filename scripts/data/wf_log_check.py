import pandas as pd, re, random, subprocess, json
b = "data/external/workflow_failure/repo"
df = pd.read_excel(f"{b}/replication-labeling.xlsx")
pat = re.compile(r"github\.com/([^/]+)/([^/]+)/actions/runs/(\d+)/job/(\d+)", re.I)
rows = []
for _, r in df.iterrows():
    m = pat.search(str(r["url"]))
    if m: rows.append((m.group(1), m.group(2), m.group(4)))
print("parsable urls:", len(rows), "of", len(df))
random.seed(3); sample = random.sample(rows, 12); ok = 0
for o, rp, j in sample:
    p = subprocess.run(["gh", "api", f"repos/{o}/{rp}/actions/jobs/{j}/logs"], capture_output=True, text=True)
    good = p.returncode == 0 and bool(p.stdout.strip())
    ok += good
    print(f"{o}/{rp} job {j}:", f"OK {len(p.stdout)} chars" if good else "ERR " + (p.stderr or p.stdout)[:90].replace("\n", " "))
print("retrievable:", ok, "of", len(sample))

r = json.load(open(f"{b}/data/results.json"))
for k, v in r.items():
    print("results.json key:", k, type(v).__name__, len(v) if hasattr(v, "__len__") else v)
    if isinstance(v, list) and v: print("  first item keys:", list(v[0])[:12] if isinstance(v[0], dict) else str(v[0])[:100])
