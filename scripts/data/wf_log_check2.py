import subprocess, json, re, random
import pandas as pd
def gh(*a):
    p = subprocess.run(["gh", "api", *a], capture_output=True, text=True)
    return p.returncode, (p.stdout if p.returncode == 0 else p.stderr + p.stdout)

rc, out = gh("repos/apache/ratis/actions/runs?per_page=10&status=completed")
runs = json.loads(out)["workflow_runs"] if rc == 0 else []
print("recent ratis runs found:", len(runs))
for r in runs:
    rc, out = gh(f"repos/apache/ratis/actions/runs/{r['id']}/jobs")
    jobs = json.loads(out).get("jobs", []) if rc == 0 else []
    if not jobs: continue
    rc, log = gh(f"repos/apache/ratis/actions/jobs/{jobs[0]['id']}/logs")
    print("CONTROL job", jobs[0]["id"], "->", f"OK, {len(log)} chars" if rc == 0 else "ERR " + log[:90].replace("\n", " "))
    break
else:
    print("CONTROL could not be run")

df = pd.read_excel("data/external/workflow_failure/repo/replication-labeling.xlsx")
pat = re.compile(r"github\.com/([^/]+)/([^/]+)/actions/runs/(\d+)", re.I)
rows = [m.groups() for u in df["url"] for m in [pat.search(str(u))] if m]
random.seed(5)
for o, rp, run in random.sample(rows, 8):
    rc, out = gh(f"repos/{o}/{rp}/actions/runs/{run}", "--jq", ".status + \" \" + (.conclusion // \"-\")")
    print(f"STUDY run {o}/{rp}/{run}:", out.strip()[:40] if rc == 0 else "ERR " + out[:60].replace("\n", " "))
