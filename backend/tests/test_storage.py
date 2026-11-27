import pytest

from app.storage import LocalStorage


def test_storage_rejects_path_traversal_keys(tmp_path):
    storage = LocalStorage(tmp_path)

    with pytest.raises(ValueError):
        storage.path_for("../private.env")


def test_storage_generates_private_keys_and_round_trips_bytes(tmp_path):
    storage = LocalStorage(tmp_path)
    key = storage.save_bytes(b"private content", filename="report.csv")

    assert key.endswith(".csv")
    assert storage.read_bytes(key) == b"private content"
    assert storage.path_for(key).is_relative_to(tmp_path.resolve())
