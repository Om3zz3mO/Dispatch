#!/usr/bin/env python3
"""Collect closed issues for one repo into data/raw/github/ (gitignored). Resumable."""

import argparse
import collections
import json
import random
import subprocess
import sys
import time
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

from dispatch import collect as C

OUT = Path("data/raw/github")
MAP = json.loads(Path("scripts/data/label_map.json").read_text(encoding="utf-8"))

FRAGMENT = """
fragment F on Issue {
  number title body createdAt closedAt stateReason authorAssociation
  labels(first: 30) { nodes { name } }
  assignees(first: 5) { nodes { login } }
  comments(last: 10) { nodes { body } }
  timelineItems(itemTypes: [CLOSED_EVENT], last: 3) {
    nodes { ... on ClosedEvent { duplicateOf { ... on Issue { number } } } }
  }
}
"""
SEARCH = (
    "query($q: String!, $after: String) { rateLimit { remaining resetAt } "
    "search(query: $q, type: ISSUE, first: 100, after: $after) "
    "{ issueCount pageInfo { hasNextPage endCursor } nodes { ...F } } } " + FRAGMENT
)
NATIVE = (
    "query($after: String) { rateLimit { remaining resetAt } "
    "repository(owner: __OWNER__, name: __NAME__) { "
    "issues(first: 100, states: CLOSED, orderBy: {field: CREATED_AT, direction: DESC}, after: $after) "
    "{ pageInfo { hasNextPage endCursor } nodes { number createdAt stateReason "
    "timelineItems(itemTypes: [CLOSED_EVENT], last: 3) "
    "{ nodes { ... on ClosedEvent { duplicateOf { ... on Issue { number } } } } } } } } }"
)


COUNT = (
    "query($q: String!) { rateLimit { remaining resetAt } "
    "search(query: $q, type: ISSUE, first: 1) { issueCount } }"
)


def call(query: str, **variables: str | None) -> dict[str, Any]:
    cmd = ["gh", "api", "graphql", "-f", f"query={query}"]
    for key, value in variables.items():
        if value is not None:
            cmd += ["-f", f"{key}={value}"]
    for attempt in range(5):
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=180, check=False)
        try:
            data = json.loads(proc.stdout)
        except ValueError:
            data = None
        if isinstance(data, dict) and data.get("data"):
            limit = data["data"].get("rateLimit") or {}
            if limit.get("remaining", 1000) < 100:
                wait = C.seconds_until(limit["resetAt"], datetime.now(UTC)) + 5
                print(f"  rate limit low, sleeping {wait:.0f}s", flush=True)
                time.sleep(wait)
            return data
        text = (proc.stdout + proc.stderr)[:300]
        wait = 60 if "rate limit" in text.lower() else 5 * 2**attempt
        print(f"  retry {attempt + 1} in {wait}s: {text!r}", file=sys.stderr, flush=True)
        time.sleep(wait)
    raise RuntimeError("GitHub API kept failing; rerun to resume")


class Store:
    def __init__(self, repo: str) -> None:
        OUT.mkdir(parents=True, exist_ok=True)
        stem = OUT / repo.replace("/", "__")
        self.data_path = Path(f"{stem}.jsonl")
        self.state_path = Path(f"{stem}.state.json")
        self.records: dict[int, dict[str, Any]] = {}
        self.state: dict[str, Any] = {
            "done": [], "missing": [], "native_numbers": [], "native_cursor": None, "native_done": False,
        }
        if self.data_path.exists():
            for line in self.data_path.read_text(encoding="utf-8").splitlines():
                rec = json.loads(line)
                self.records[rec["number"]] = rec
        if self.state_path.exists():
            self.state.update(json.loads(self.state_path.read_text(encoding="utf-8")))
        self.done = set(self.state["done"])
        self.missing = set(self.state["missing"])
        self.pending = 0

    def add(self, rec: dict[str, Any]) -> None:
        n = rec["number"]
        self.records[n] = C.merge_record(self.records[n], rec) if n in self.records else rec

    def tick(self, every: int = 10) -> None:
        self.pending += 1
        if self.pending >= every:
            self.save()

    def save(self) -> None:
        tmp = self.data_path.with_suffix(".tmp")
        tmp.write_text("\n".join(json.dumps(r) for r in self.records.values()) + "\n", encoding="utf-8")
        tmp.replace(self.data_path)
        self.state["done"] = sorted(self.done)
        self.state["missing"] = sorted(self.missing)
        self.state_path.write_text(json.dumps(self.state), encoding="utf-8")
        self.pending = 0


def fetch_search(q: str, limit: int) -> tuple[list[dict[str, Any]], int]:
    out: list[dict[str, Any]] = []
    after, total = None, 0
    while len(out) < limit:
        block = call(SEARCH, q=q, after=after)["data"]["search"]
        total = block["issueCount"]
        out += [n for n in block["nodes"] if n and "number" in n]
        if not block["pageInfo"]["hasNextPage"]:
            break
        after = block["pageInfo"]["endCursor"]
    return out[:limit], total


def fetch_numbers(store: Store, repo: str, numbers: list[int], source: str) -> None:
    owner, name = repo.split("/")
    todo = [n for n in numbers if n not in store.records and n not in store.missing]
    for i in range(0, len(todo), 20):
        batch = todo[i : i + 20]
        aliases = " ".join(
            f"n{n}: issueOrPullRequest(number: {n}) {{ __typename ...F }}" for n in batch
        )
        query = (
            f"query {{ rateLimit {{ remaining resetAt }} repository(owner: {json.dumps(owner)}, "
            f"name: {json.dumps(name)}) {{ {aliases} }} }} " + FRAGMENT
        )
        repo_data = call(query)["data"].get("repository") or {}
        for n in batch:
            node = repo_data.get(f"n{n}")
            if node and node.get("__typename") == "Issue":
                store.add(C.parse_issue(node, repo, source))
            else:
                store.missing.add(n)
        store.tick()
        print(f"  {source}: fetched {min(i + 20, len(todo))}/{len(todo)}", flush=True)


def phase_dup_labels(
    store: Store, repo: str, since: date, today: date, cap: int, rng: random.Random
) -> None:
    labels = MAP[repo]["dup"]
    if not labels:
        return
    windows = C.month_windows(since, today)
    yms = [f"{w[0]:%Y-%m}" for w in windows]
    quotas: dict[str, int] = {}
    if cap:
        counts = store.state.setdefault("dup_counts", {})
        for w, ym in zip(windows, yms, strict=True):
            if ym not in counts:
                query = C.search_query(repo, w, labels=labels)
                counts[ym] = call(COUNT, q=query)["data"]["search"]["issueCount"]
        store.save()
        quotas = dict(zip(yms, C.allocate([counts[y] for y in yms], cap), strict=True))
        print(f"dup cap {cap}: {sum(counts.values())} labelled, keeping about {sum(quotas.values())}", flush=True)
    for window, ym in zip(windows, yms, strict=True):
        key = f"dup:{ym}:{cap}" if cap else f"dup:{ym}"
        if key in store.done:
            continue
        if cap and quotas[ym] == 0:
            store.done.add(key)
            continue
        want = quotas[ym] if cap else 1000
        nodes, total = fetch_search(C.search_query(repo, window, labels=labels), max(want, 100))
        if not cap and total > 1000:
            print(f"  WARNING {key}: {total} results, only 1000 reachable", flush=True)
        chosen = rng.sample(nodes, min(want, len(nodes))) if cap else nodes
        for n in chosen:
            store.add(C.parse_issue(n, repo, "dup_label"))
        store.done.add(key)
        store.tick()
        print(f"dup {ym} kept={len(chosen)}/{total} records={len(store.records)}", flush=True)


def phase_native(store: Store, repo: str, since: date) -> None:
    owner, name = repo.split("/")
    query = NATIVE.replace("__OWNER__", json.dumps(owner)).replace("__NAME__", json.dumps(name))
    if not store.state["native_done"]:
        after = store.state["native_cursor"]
        found = set(store.state["native_numbers"])
        pages, stop = 0, False
        while not stop:
            block = call(query, after=after)["data"]["repository"]["issues"]
            for n in block["nodes"]:
                if not n:
                    continue
                if date.fromisoformat(n["createdAt"][:10]) < since:
                    stop = True
                    continue
                events = [e for e in n["timelineItems"]["nodes"] or [] if e]
                if n["stateReason"] == "DUPLICATE" or any(e.get("duplicateOf") for e in events):
                    found.add(n["number"])
            pages += 1
            after = block["pageInfo"]["endCursor"]
            store.state["native_cursor"], store.state["native_numbers"] = after, sorted(found)
            if pages % 10 == 0:
                store.save()
                print(f"native scan: {pages} pages, {len(found)} duplicates so far", flush=True)
            stop = stop or not block["pageInfo"]["hasNextPage"]
        store.state["native_done"] = True
        store.save()
        print(f"native scan done: {len(found)} duplicates", flush=True)
    fetch_numbers(store, repo, store.state["native_numbers"], "native_scan")


def phase_sample(store: Store, repo: str, since: date, today: date, size: int, rng: random.Random) -> None:
    windows = C.month_windows(since, today)
    quota = C.per_window_quota(size, len(windows))
    print(f"sample: {len(windows)} months, keep up to {quota} per month", flush=True)
    for i, window in enumerate(windows):
        key = f"sample:{window[0]:%Y-%m}"
        if key in store.done:
            continue
        nodes, _ = fetch_search(C.search_query(repo, window, direction="asc" if i % 2 == 0 else "desc"), 100)
        for n in rng.sample(nodes, min(quota, len(nodes))):
            store.add(C.parse_issue(n, repo, "sample"))
        store.done.add(key)
        store.tick()
        print(f"sample {window[0]:%Y-%m} got={len(nodes)} records={len(store.records)}", flush=True)


def phase_topup(store: Store, repo: str, since: date, today: date, total: int, rng: random.Random) -> None:
    windows = C.year_windows(since, today)
    quota = C.per_window_quota(total, len(windows))
    for cls in ("question", "docs"):
        labels = MAP[repo][cls]
        if not labels or total <= 0:
            continue
        for window in windows:
            key = f"top:{cls}:{window[0].year}"
            if key in store.done:
                continue
            nodes, _ = fetch_search(C.search_query(repo, window, labels=labels), 100)
            for n in rng.sample(nodes, min(quota, len(nodes))):
                store.add(C.parse_issue(n, repo, f"top_{cls}"))
            store.done.add(key)
            store.tick()
            print(f"topup {cls} {window[0].year} got={len(nodes)} records={len(store.records)}", flush=True)


def phase_originals(store: Store, repo: str) -> None:
    targets = {t for r in store.records.values() if (t := C.duplicate_target(r))}
    fetch_numbers(store, repo, sorted(targets - set(store.records)), "duplicate_original")


def summarize(store: Store, repo: str) -> None:
    recs = list(store.records.values())
    dup_labels = MAP[repo]["dup"]
    kinds = collections.Counter(C.pair_kind(r, dup_labels) for r in recs)
    targets = [t for r in recs if (t := C.duplicate_target(r))]
    print(f"\n== {repo}: {len(recs)} records")
    print("by source:", dict(collections.Counter(s for r in recs for s in r["sources"])))
    print("by class:", dict(collections.Counter(C.classify(r["labels"], MAP[repo]) or "none/multi" for r in recs)))
    print("pair kinds:", dict(kinds))
    print(f"issues with a duplicate target: {len(targets)}; originals present: "
          f"{sum(1 for t in targets if t in store.records)}; missing or PR: {len(store.missing)}")
    years = collections.Counter(r["created_at"][:4] for r in recs if C.duplicate_target(r))
    print("duplicates by year:", dict(sorted(years.items())))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("repo")
    ap.add_argument("--sample", type=int, default=5000)
    ap.add_argument("--topup", type=int, default=1500)
    ap.add_argument("--since", default=None, help="YYYY-MM; default: the month the repo was created")
    ap.add_argument("--native-scan", action="store_true")
    ap.add_argument("--dup-cap", type=int, default=0, help="keep about N duplicate-labelled issues, spread by month")
    ap.add_argument("--summary-only", action="store_true")
    args = ap.parse_args()
    if args.repo not in MAP:
        print(f"{args.repo} is not in scripts/data/label_map.json")
        return 2
    store = Store(args.repo)
    today = datetime.now(UTC).date()
    try:
        if not args.summary_only:
            if args.since:
                y, m = args.since.split("-")
                since = date(int(y), int(m), 1)
            else:
                owner, name = args.repo.split("/")
                q = f"query {{ repository(owner: {json.dumps(owner)}, name: {json.dumps(name)}) {{ createdAt }} }}"
                since = date.fromisoformat(call(q)["data"]["repository"]["createdAt"][:7] + "-01")
            params = {"sample": args.sample, "topup": args.topup, "since": since.isoformat()}
            saved = store.state.get("params")
            if saved is not None and saved != params:
                print(f"settings changed {saved} -> {params}: redoing sample and top-up windows")
                store.done = {k for k in store.done if k.startswith("dup:")}
            store.state["params"] = params
            rng = random.Random(7)
            phase_dup_labels(store, args.repo, since, today, args.dup_cap, rng)
            if args.native_scan:
                phase_native(store, args.repo, since)
            phase_sample(store, args.repo, since, today, args.sample, rng)
            phase_topup(store, args.repo, since, today, args.topup, rng)
            phase_originals(store, args.repo)
    finally:
        store.save()
    summarize(store, args.repo)
    return 0


if __name__ == "__main__":
    sys.exit(main())