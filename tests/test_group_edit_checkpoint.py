from types import SimpleNamespace
from unittest.mock import Mock

from fastapi import HTTPException
import pytest

from app.schemas.group import GroupUpdate
from app.services import group_service


@pytest.mark.parametrize("role", ["owner", "member"])
def test_group_edit_locks_before_authorizing(monkeypatch, role):
    db = Mock()
    item = SimpleNamespace(name="Old", archived_at=None, deleted_at=None)
    lock = Mock(return_value=item)
    monkeypatch.setattr(group_service, "lock_group", lock)
    monkeypatch.setattr(group_service, "get_membership", lambda *_: SimpleNamespace(role=role))
    payload = GroupUpdate(name="New", category="Home")
    if role == "owner":
        assert group_service.update_group(db, 1, 2, payload).name == "New"
        db.commit.assert_called_once()
    else:
        with pytest.raises(HTTPException) as rejected:
            group_service.update_group(db, 1, 2, payload)
        assert rejected.value.status_code == 403
        assert item.name == "Old"
        db.commit.assert_not_called()
        db.rollback.assert_called_once()
    lock.assert_called_once_with(db, 1)
