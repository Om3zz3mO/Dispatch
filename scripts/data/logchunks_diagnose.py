import xml.etree.ElementTree as ET, glob, os, re, collections
root = "data/external/logchunks/LogChunks"
ansi = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]")
fold = re.compile(r"travis_(fold|time):(start|end):[^\r\n]*")
ws = lambda s: re.sub(r"\s+", " ", s or "").strip()
def variants(t):
    yield "raw", ws(t)
    t2 = ansi.sub("", t); yield "no ANSI", ws(t2)
    t3 = fold.sub("", t2); yield "no ANSI + no travis markers", ws(t3)
    yield "alphanumerics only", re.sub(r"[^A-Za-z0-9]+", "", t3)
res = collections.Counter(); samples = []
for xf in sorted(glob.glob(f"{root}/build-failure-reason/*/*.xml")):
    for ex in ET.parse(xf).getroot().findall("Example"):
        path = os.path.join(root, "logs", (ex.findtext("Log") or "").strip())
        if not os.path.exists(path): res["missing log"] += 1; continue
        text = open(path, encoding="utf-8", errors="replace").read()
        chunk = ex.findtext("Chunk") or ""
        hit = None
        for name, norm_text in variants(text):
            c = ws(chunk) if name != "alphanumerics only" else re.sub(r"[^A-Za-z0-9]+", "", ansi.sub("", chunk))
            if c and c in norm_text: hit = name; break
        res[hit or "NOT FOUND"] += 1
        if not hit and len(samples) < 3:
            first = next((l for l in chunk.splitlines() if l.strip()), "")[:100]
            samples.append((path.split("/logs/")[-1], len(chunk), first, first.strip()[:40] in ansi.sub("", text)))
print(dict(res))
for s in samples: print("unmatched:", s)
