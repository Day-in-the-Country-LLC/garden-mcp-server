from __future__ import annotations

import pytest

from garden_mcp_server.tools.plant_id import choose_plant_id_key


def test_choose_key_prefers_passed_key() -> None:
    key = choose_plant_id_key(
        "user-key", env_key="server-key", required_scope="internal", caller_scopes=[]
    )
    assert key == "user-key"


def test_choose_key_env_requires_scope() -> None:
    # No passed key, server key present, scope missing -> PermissionError
    with pytest.raises(PermissionError):
        choose_plant_id_key(
            None, env_key="server-key", required_scope="internal", caller_scopes=["read"]
        )

    # With proper scope -> allows env key
    key = choose_plant_id_key(
        None,
        env_key="server-key",
        required_scope="internal",
        caller_scopes=["internal", "read"],
    )
    assert key == "server-key"


def test_choose_key_env_no_required_scope_allows() -> None:
    key = choose_plant_id_key(None, env_key="server-key", required_scope=None, caller_scopes=None)
    assert key == "server-key"


def test_choose_key_missing_all_raises_value_error() -> None:
    with pytest.raises(ValueError):
        choose_plant_id_key(None, env_key=None, required_scope=None, caller_scopes=None)

