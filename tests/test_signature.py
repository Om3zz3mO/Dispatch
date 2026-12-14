from dispatch.signature import verify_signature

# GitHub's documented example, recomputed locally
SECRET = b"It's a Secret to Everybody"
BODY = b"Hello, World!"
GOOD = "sha256=757107ea0eb2509fc211221cce984b8a37570b6d7586c22c46f4379c8b043e17"


def test_known_vector() -> None:
    assert verify_signature(SECRET, BODY, GOOD)


def test_rejections() -> None:
    assert not verify_signature(b"other", BODY, GOOD)
    assert not verify_signature(SECRET, BODY + b"x", GOOD)
    assert not verify_signature(SECRET, BODY, None)
    assert not verify_signature(SECRET, BODY, "")
    assert not verify_signature(SECRET, BODY, GOOD.replace("sha256=", "sha1="))
    assert not verify_signature(SECRET, BODY, GOOD[len("sha256=") :])
    assert not verify_signature(SECRET, BODY, "sha256=" + "0" * 64)
