"""
tests/conftest.py — Shared fixtures for Agent-Blocks test suite.
"""
import sys
from pathlib import Path
import pytest

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from blocks.base import Block, BlockResult, BlockMetadata, BlockRegistry
from typing import Dict, Any


# ── EchoBlock fixture ─────────────────────────────────────────────────────

@pytest.fixture
def echo_block_cls(registry_snapshot):
    """Return a minimal EchoBlock class, registered for the duration of the test."""

    class EchoBlock(Block):
        def process(self, inputs: Dict[str, Any]) -> BlockResult:
            return BlockResult(success=True, data=inputs)

        def metadata(self) -> BlockMetadata:
            return BlockMetadata(
                name="EchoBlock",
                category="processing",
                description="Returns its inputs unchanged",
                input_ports=["input"],
                output_ports=["output"],
                config_schema={},
                icon="🔁",
                color="#555555",
            )

    BlockRegistry.register(EchoBlock)
    return EchoBlock


# ── Registry snapshot fixture ─────────────────────────────────────────────

@pytest.fixture
def registry_snapshot():
    """Save and restore BlockRegistry._blocks around each test."""
    original = dict(BlockRegistry._blocks)
    yield
    BlockRegistry._blocks.clear()
    BlockRegistry._blocks.update(original)


# ── Topology builder helper ───────────────────────────────────────────────

@pytest.fixture
def topology_builder():
    """Return a callable that builds a minimal topology dict."""

    def _build(blocks: list, joints: list = None, settings: dict = None) -> dict:
        return {
            "blocks": blocks,
            "joints": joints or [],
            "settings": settings or {},
        }

    return _build


# ── Flask test client fixture ─────────────────────────────────────────────

@pytest.fixture
def flask_client(tmp_topology_dir):
    """Return a Flask test client for composer/api.py."""
    import composer.api as api_module
    api_module.TOPOLOGIES_DIR = tmp_topology_dir
    api_module.app.config["TESTING"] = True
    with api_module.app.test_client() as client:
        yield client


# ── Temp topology dir fixture ─────────────────────────────────────────────

@pytest.fixture
def tmp_topology_dir(tmp_path):
    """Return a temporary directory for topology YAML files."""
    d = tmp_path / "topologies"
    d.mkdir()
    return d
