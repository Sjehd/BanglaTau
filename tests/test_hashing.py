from __future__ import annotations

import hashlib
import json

from banglatau.hashing import canonical_json, db_hash, verify_hash


def test_canonical_json_sorted_keys():
    assert canonical_json({"b": 1, "a": 2}) == '{"a":2,"b":1}'


def test_canonical_json_ensure_ascii_false():
    assert canonical_json({"name": "আহমেদ"}) == '{"name":"আহমেদ"}'


def test_db_hash_format():
    h = db_hash({"x": 1})
    assert h.startswith("sha256:")
    assert len(h) == 7 + 64


def test_db_hash_deterministic():
    assert db_hash({"x": [1, 2, 3]}) == db_hash({"x": [1, 2, 3]})


def test_db_hash_different_inputs():
    assert db_hash({"x": 1}) != db_hash({"x": 2})


def test_verify_hash_true():
    h = db_hash({"a": 5})
    assert verify_hash({"a": 5}, h) is True


def test_verify_hash_false_wrong_value():
    h = db_hash({"a": 5})
    assert verify_hash({"a": 6}, h) is False


def test_verify_hash_false_bad_string():
    assert verify_hash({"a": 5}, "not-a-hash") is False
    assert verify_hash({"a": 5}, 123) is False
    assert verify_hash({"a": 5}, "sha256:abc") is False


def test_canonical_matches_stdlib():
    obj = {"k": [1, 2, 3], "n": "x"}
    expected = json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    assert canonical_json(obj) == expected
    assert db_hash(obj) == "sha256:" + hashlib.sha256(expected.encode("utf-8")).hexdigest()
