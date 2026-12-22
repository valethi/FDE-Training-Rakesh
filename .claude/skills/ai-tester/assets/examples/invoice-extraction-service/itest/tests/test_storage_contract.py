"""One contract suite for every ObjectStore adapter (plan C-11: "the same contract test suite runs
against both adapters"). The filesystem adapter runs now; the S3 adapter runs against LocalStack
from the commit that implements T-044. Expected S3 interface: ``common_storage.S3ObjectStore(bucket)``
reading ``AWS_ENDPOINT_URL`` from the environment (runtime contract).
"""

from __future__ import annotations

import pytest

from common_storage import InvalidKeyError, LocalObjectStore, ObjectStore

BUCKET = "itest-outputs"


@pytest.fixture(
    params=[
        "local",
        pytest.param("s3", marks=[pytest.mark.needs_task("T-044"), pytest.mark.docker]),
    ]
)
def store(request, tmp_path, monkeypatch) -> ObjectStore:
    if request.param == "local":
        return LocalObjectStore(tmp_path)
    import common_storage

    container = request.getfixturevalue("localstack")
    container.exec(f"awslocal s3 mb s3://{BUCKET}")
    host, port = container.get_container_host_ip(), container.get_exposed_port(4566)
    monkeypatch.setenv("AWS_ENDPOINT_URL", f"http://{host}:{port}")
    monkeypatch.setenv("AWS_ACCESS_KEY_ID", "test")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "test")
    monkeypatch.setenv("AWS_DEFAULT_REGION", "eu-west-1")
    s3_store: ObjectStore = common_storage.S3ObjectStore(BUCKET)  # type: ignore[attr-defined]
    return s3_store


@pytest.mark.covers("T-014", "FR-REV-04", "SC-06")
def test_write_read_overwrite_and_list(store):
    store.write_bytes("valid/a.json", b"1")
    store.write_bytes("valid/a.json", b"2")
    store.write_bytes("needs_review/b.json", b"3")
    assert store.read_bytes("valid/a.json") == b"2"
    assert store.exists("valid/a.json")
    assert not store.exists("valid/missing.json")
    assert store.list_keys("valid/") == ["valid/a.json"]
    assert store.list_keys() == ["needs_review/b.json", "valid/a.json"]


@pytest.mark.covers("SC-06")
@pytest.mark.parametrize("key", ["../escape.json", "/abs.json", "a/./b", "a//b", ""])
def test_unsafe_keys_are_rejected(store, key):
    with pytest.raises(InvalidKeyError):
        store.write_bytes(key, b"x")


@pytest.mark.needs_task("T-028")
@pytest.mark.covers("NFR-10", "SC-20", "T-028")
def test_retention_purge_removes_only_expired_objects(store):
    store.write_bytes("valid/new.json", b"1")
    assert store.delete_older_than(days=90) == 0
    assert store.exists("valid/new.json")
