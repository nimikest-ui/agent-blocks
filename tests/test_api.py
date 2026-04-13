"""
tests/test_api.py — Integration tests for composer/api.py via Flask test client.
"""
import json
import pytest
from tests.helpers import make_block_def, make_joint


def _post_validate(client, blocks, joints=None, settings=None):
    topo = {"blocks": blocks, "joints": joints or [], "settings": settings or {}}
    resp = client.post("/api/topology/validate", json=topo)
    assert resp.status_code == 200
    return resp.get_json()


def severities(diags):
    return {d["severity"] for d in diags}


def messages(diags):
    return [d["message"] for d in diags]


# ═══════════════════════════════════════════════════════════════════════════
# Basic validate endpoint
# ═══════════════════════════════════════════════════════════════════════════

class TestValidateEndpoint:
    def test_empty_topology_returns_info(self, flask_client):
        diags = _post_validate(flask_client, [])
        assert any(d["severity"] == "info" for d in diags)

    def test_unknown_block_type_warns(self, flask_client):
        diags = _post_validate(flask_client, [make_block_def("a", "NonExistentXYZBlock")])
        assert "warning" in severities(diags)

    def test_missing_input_block_errors(self, flask_client, echo_block_cls):
        # EchoBlock is category=processing, not input → triggers the no-input error
        diags = _post_validate(flask_client, [make_block_def("a", "EchoBlock")])
        msgs = messages(diags)
        assert any("input" in m.lower() for m in msgs)

    def test_known_input_block_no_error(self, flask_client):
        # CLIInputBlock is registered and category=input
        diags = _post_validate(flask_client, [make_block_def("a", "CLIInputBlock")])
        error_msgs = [d for d in diags if d["severity"] == "error"]
        # Should have no "no input block" error
        assert not any("No input block" in d["message"] for d in error_msgs)

    def test_bad_joint_ref_errors(self, flask_client):
        diags = _post_validate(
            flask_client,
            [make_block_def("a", "CLIInputBlock")],
            joints=[make_joint("a", "ghost_id")],
        )
        assert "error" in severities(diags)

    def test_orphan_block_warns(self, flask_client):
        # Two blocks, no joints → both orphans
        diags = _post_validate(flask_client, [
            make_block_def("a", "CLIInputBlock"),
            make_block_def("b", "EchoBlock"),
        ])
        assert any("Orphan" in d["message"] for d in diags)

    def test_duplicate_id_errors(self, flask_client):
        diags = _post_validate(flask_client, [
            make_block_def("dup", "CLIInputBlock"),
            make_block_def("dup", "CLIInputBlock"),
        ])
        assert any("Duplicate block ID" in d["message"] for d in diags)

    def test_cycle_detection_errors(self, flask_client):
        # a → b (pipe) → a creates a forbidden cycle
        diags = _post_validate(
            flask_client,
            [make_block_def("a", "CLIInputBlock"), make_block_def("b", "EchoBlock")],
            joints=[
                make_joint("a", "b"),
                make_joint("b", "a"),  # cycle
            ],
        )
        assert any("Cycle" in d["message"] for d in diags)

    def test_loop_joint_not_flagged_as_cycle(self, flask_client):
        # b → a via LOOP joint should not trigger cycle error
        diags = _post_validate(
            flask_client,
            [make_block_def("a", "CLIInputBlock"), make_block_def("b", "EchoBlock")],
            joints=[
                make_joint("a", "b"),
                make_joint("b", "a", joint_type="loop"),
            ],
        )
        assert not any("Cycle" in d["message"] for d in diags)

    def test_valid_linear_topology_ok(self, flask_client):
        diags = _post_validate(
            flask_client,
            [make_block_def("a", "CLIInputBlock"), make_block_def("b", "EchoBlock")],
            joints=[make_joint("a", "b")],
        )
        # No errors
        assert "error" not in severities(diags)


# ═══════════════════════════════════════════════════════════════════════════
# Topology save / load
# ═══════════════════════════════════════════════════════════════════════════

class TestTopologyIO:
    def test_save_and_load_roundtrip(self, flask_client):
        topo = {
            "name": "test-rt",
            "blocks": [make_block_def("a", "CLIInputBlock")],
            "joints": [],
            "settings": {},
        }
        save_resp = flask_client.post("/api/topology/save", json=topo)
        assert save_resp.status_code == 200
        assert save_resp.get_json()["ok"] is True

        load_resp = flask_client.get("/api/topology/test-rt")
        assert load_resp.status_code == 200
        loaded = load_resp.get_json()
        assert loaded["name"] == "test-rt"

    def test_load_missing_topology_404(self, flask_client):
        resp = flask_client.get("/api/topology/__this_does_not_exist__")
        assert resp.status_code == 404

    def test_list_includes_saved(self, flask_client):
        topo = {"name": "listed-topo", "blocks": [], "joints": [], "settings": {}}
        flask_client.post("/api/topology/save", json=topo)
        resp = flask_client.get("/api/topology/list")
        assert resp.status_code == 200
        names = resp.get_json()
        assert "listed-topo" in names


# ═══════════════════════════════════════════════════════════════════════════
# Block catalog
# ═══════════════════════════════════════════════════════════════════════════

class TestBlockCatalog:
    def test_catalog_returns_list(self, flask_client):
        resp = flask_client.get("/api/blocks")
        assert resp.status_code == 200
        catalog = resp.get_json()
        assert isinstance(catalog, list)
        assert len(catalog) > 0

    def test_catalog_has_required_fields(self, flask_client):
        resp = flask_client.get("/api/blocks")
        for entry in resp.get_json():
            assert "class_name" in entry
            assert "metadata" in entry
            meta = entry["metadata"]
            for field in ("name", "category", "description", "input_ports", "output_ports"):
                assert field in meta, f"{field!r} missing in {entry['class_name']}"
