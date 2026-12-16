from datetime import UTC, date, datetime
from typing import Any

from dispatch import collect as c

REPO = "o/r"
NODE: dict[str, Any] = {
    "number": 7,
    "title": "Crash",
    "body": "b",
    "createdAt": "2025-01-02T03:04:05Z",
    "closedAt": "2025-01-05T00:00:00Z",
    "stateReason": "COMPLETED",
    "authorAssociation": "NONE",
    "labels": {"nodes": [{"name": "bug"}]},
    "assignees": {"nodes": [{"login": "a"}]},
    "comments": {"nodes": [{"body": "Closing as duplicate of #3"}]},
    "timelineItems": {"nodes": [{}, {"duplicateOf": {"number": 3}}]},
}


def test_target_from_hash_and_url() -> None:
    assert c.find_duplicate_target(["Duplicate of #123"], 9, REPO) == 123
    url = "dup of https://github.com/o/r/issues/45"
    assert c.find_duplicate_target([url], 9, REPO) == 45


def test_target_ignores_other_repos_negation_and_reverse_links() -> None:
    assert c.find_duplicate_target(["duplicate of other/repo#5"], 9, REPO) is None
    assert (
        c.find_duplicate_target(["duplicate of https://github.com/x/y/issues/5"], 9, REPO) is None
    )
    assert c.find_duplicate_target(["This is not a duplicate of #12"], 9, REPO) is None
    assert c.find_duplicate_target(["duplicated by #12"], 9, REPO) is None
    assert c.find_duplicate_target(["duplicate of #9"], 9, REPO) is None


def test_latest_comment_wins() -> None:
    assert c.find_duplicate_target(["dup of #1", "Duplicate of #2"], 9, REPO) == 2


def test_native_duplicate_uses_latest_event() -> None:
    events = [{"duplicateOf": {"number": 1}}, {}, {"duplicateOf": {"number": 2}}]
    assert c.native_duplicate_of(events) == 2
    assert c.native_duplicate_of([{}, {"duplicateOf": None}]) is None


def test_parse_issue_flattens_the_graphql_shape() -> None:
    rec = c.parse_issue(NODE, REPO, "sample")
    assert rec["labels"] == ["bug"] and rec["assignees"] == ["a"]
    assert rec["duplicate_of_native"] == 3 and rec["duplicate_of_comment"] == 3
    assert rec["sources"] == ["sample"] and c.duplicate_target(rec) == 3


def test_parse_issue_truncates_long_text() -> None:
    node = {**NODE, "body": "x" * (c.MAX_BODY_CHARS + 5)}
    assert len(c.parse_issue(node, REPO, "sample")["body"]) == c.MAX_BODY_CHARS


def test_merge_unions_sources() -> None:
    a = c.parse_issue(NODE, REPO, "sample")
    b = c.parse_issue(NODE, REPO, "dup_label")
    assert c.merge_record(a, b)["sources"] == ["dup_label", "sample"]


def test_pair_kind() -> None:
    labels = ["duplicate"]
    native = {"duplicate_of_native": 3}
    assert c.pair_kind(native, labels) == "native"
    assert (
        c.pair_kind({"labels": ["duplicate"], "duplicate_of_comment": 3}, labels) == "label+comment"
    )
    assert c.pair_kind({"labels": [], "duplicate_of_comment": 3}, labels) == "comment_only"
    assert c.pair_kind({"labels": ["duplicate"]}, labels) == "label_only"
    assert c.pair_kind({"labels": ["bug"]}, labels) == "none"


def test_classify_needs_exactly_one_class() -> None:
    cmap = {"bug": ["Bug"], "feature": ["New", "Enh"], "question": [], "docs": ["Docs"]}
    assert c.classify(["Bug", "x"], cmap) == "bug"
    assert c.classify(["New"], cmap) == "feature"
    assert c.classify(["Docs"], cmap) == "documentation"
    assert c.classify(["Bug", "Docs"], cmap) is None
    assert c.classify(["other"], cmap) is None


def test_windows() -> None:
    months = c.month_windows(date(2025, 12, 15), date(2026, 2, 3))
    assert months[0] == (date(2025, 12, 1), date(2025, 12, 31))
    assert months[-1] == (date(2026, 2, 1), date(2026, 2, 28))
    assert len(months) == 3
    years = c.year_windows(date(2024, 6, 1), date(2026, 3, 1))
    assert years == [
        (date(2024, 6, 1), date(2024, 12, 31)),
        (date(2025, 1, 1), date(2025, 12, 31)),
        (date(2026, 1, 1), date(2026, 3, 1)),
    ]


def test_quota_is_between_one_and_a_page() -> None:
    assert c.per_window_quota(5000, 150) == 34
    assert c.per_window_quota(5000, 10) == 100
    assert c.per_window_quota(5, 100) == 1


def test_search_query() -> None:
    w = (date(2025, 1, 1), date(2025, 1, 31))
    assert c.search_query(REPO, w) == (
        "repo:o/r is:issue is:closed created:2025-01-01..2025-01-31 sort:created-asc"
    )
    q = c.search_query(REPO, w, labels=["Bug", "good first"], direction="desc")
    assert 'label:"Bug","good first"' in q and q.endswith("sort:created-desc")


def test_seconds_until() -> None:
    now = datetime(2026, 12, 14, 14, 59, 30, tzinfo=UTC)
    assert c.seconds_until("2026-12-14T15:00:00Z", now) == 30
    assert c.seconds_until("2026-12-14T14:00:00Z", now) == 0


def test_other_reference_styles() -> None:
    cases = {
        "duplicate gh-1683": 1683,
        "Closing as a duplicate of gh-6555, which has more discussion.": 6555,
        "#641 closing as duplicate": 641,
        "Closing in favor of more recent #6581.": 6581,
        "closed in favour of #77": 77,
    }
    for text, number in cases.items():
        assert c.find_duplicate_target([text], 9, REPO) == number, text


def test_not_every_reference_is_a_duplicate() -> None:
    texts = [
        "Caused by #8442, which has a few more comments",
        "I'm in favor of #5",
        "https://github.com/scipy/scipy/issues/3882, closing as a duplicate.",
    ]
    for text in texts:
        assert c.find_duplicate_target([text], 9, REPO) is None, text


def test_allocate() -> None:
    assert c.allocate([0, 10, 90], 20) == [0, 2, 18]
    assert c.allocate([1, 1, 998], 10) == [1, 1, 10]
    assert c.allocate([3, 4], 100) == [3, 4]


def test_questions_and_own_duplicates_are_not_targets() -> None:
    texts = [
        "So this is a duplicate of #4197? Can you confirm that this is a crash in np.dot?",
        "Sorry couldn't find this issue and opened a duplicate issue in #13258",
    ]
    for text in texts:
        assert c.find_duplicate_target([text], 9, REPO) is None, text
