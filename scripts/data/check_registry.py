import yaml, os, sys
reg = yaml.safe_load(open("data/registry.yaml"))["sources"]
ids = {x["id"] for x in reg}; problems = notes = 0
for x in reg:
    i, lic = x["id"], str(x.get("licence"))
    p = []
    if x.get("tier") != "excluded" and not os.path.exists(f"data_cards/{i}.md"): p.append("no data card")
    if lic in ("unverified", "None", ""): p.append("licence unverified")
    if x.get("kind") != "own" and x.get("tier") != "excluded" and not x.get("licence_checked"): p.append("no licence_checked date")
    if not x.get("accessed"): p.append("no accessed date")
    if lic == "none-stated": notes += 1
    print(f"{'PROBLEM' if p else 'ok     '} {i:34} {lic:14} {', '.join(p)}")
    problems += bool(p)
for f in sorted(os.listdir("data_cards")):
    if f.endswith(".md") and f[:-3] not in ids: print("card without registry entry:", f); problems += 1
print(f"\n{len(reg)} entries, {problems} with problems, {notes} with no stated licence (need the evaluation-only rule in the card)")
sys.exit(1 if problems else 0)
