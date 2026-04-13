"""
tests/test_base.py — Unit tests for blocks/base.py (pure, no I/O).
"""
import pytest
from blocks.base import (
    PORT_TYPES,
    PORT_COMPATIBILITY,
    BlockResult,
    BlockRegistry,
    Joint,
    JointType,
    Block,
    BlockMetadata,
)
from typing import Dict, Any


# ═══════════════════════════════════════════════════════════════════════════
# PORT_TYPES / PORT_COMPATIBILITY
# ═══════════════════════════════════════════════════════════════════════════

class TestPortTypes:
    def test_every_type_key_in_compatibility(self):
        for key in PORT_TYPES:
            assert key in PORT_COMPATIBILITY, f"{key!r} missing from PORT_COMPATIBILITY"

    def test_any_includes_all_concrete_types(self):
        concrete = {k for k in PORT_TYPES if k != "any"}
        assert concrete.issubset(PORT_COMPATIBILITY["any"])

    def test_text_to_messages_compatible(self):
        assert "messages" in PORT_COMPATIBILITY["text"]

    def test_text_to_image_incompatible(self):
        assert "image" not in PORT_COMPATIBILITY["text"]

    def test_image_to_any_compatible(self):
        assert "any" in PORT_COMPATIBILITY["image"]

    def test_image_to_text_incompatible(self):
        assert "text" not in PORT_COMPATIBILITY["image"]


# ═══════════════════════════════════════════════════════════════════════════
# BlockResult
# ═══════════════════════════════════════════════════════════════════════════

class TestBlockResult:
    def test_to_dict_round_trips_all_fields(self):
        r = BlockResult(success=True, data={"key": "val"}, metadata={"m": 1}, error=None)
        d = r.to_dict()
        assert d["success"] is True
        assert d["data"] == {"key": "val"}
        assert d["metadata"] == {"m": 1}
        assert d["error"] is None

    def test_metadata_defaults_to_none(self):
        r = BlockResult(success=False, data={})
        assert r.metadata is None

    def test_to_dict_with_nested_data(self):
        nested = {"a": {"b": [1, 2, 3]}}
        r = BlockResult(success=True, data=nested)
        assert r.to_dict()["data"] == nested


# ═══════════════════════════════════════════════════════════════════════════
# Block.execute() wrapper (via EchoBlock)
# ═══════════════════════════════════════════════════════════════════════════

class TestBlockExecute:
    def test_calls_increments(self, echo_block_cls):
        b = echo_block_cls("b1", {})
        b.execute({"input": "hi"})
        assert b.metrics["calls"] == 1
        b.execute({"input": "hi"})
        assert b.metrics["calls"] == 2

    def test_successes_increments_on_success(self, echo_block_cls):
        b = echo_block_cls("b1", {})
        b.execute({"input": "hi"})
        assert b.metrics["successes"] == 1

    def test_failures_increments_on_exception(self, echo_block_cls, registry_snapshot):
        class BrokenBlock(Block):
            def process(self, inputs):
                raise RuntimeError("boom")
            def metadata(self):
                return BlockMetadata(
                    name="Broken", category="processing", description="",
                    input_ports=["input"], output_ports=["output"], config_schema={},
                )

        BlockRegistry.register(BrokenBlock)
        b = BrokenBlock("b2", {})
        result = b.execute({})
        assert b.metrics["failures"] == 1
        assert result.success is False

    def test_failures_increments_on_false_result(self, registry_snapshot):
        class FailBlock(Block):
            def process(self, inputs):
                return BlockResult(success=False, data={})
            def metadata(self):
                return BlockMetadata(
                    name="Fail", category="processing", description="",
                    input_ports=["input"], output_ports=["output"], config_schema={},
                )

        BlockRegistry.register(FailBlock)
        b = FailBlock("b3", {})
        b.execute({})
        assert b.metrics["failures"] == 1

    def test_exception_does_not_propagate(self, registry_snapshot):
        class BoomBlock(Block):
            def process(self, inputs):
                raise ValueError("kaboom")
            def metadata(self):
                return BlockMetadata(
                    name="Boom", category="processing", description="",
                    input_ports=[], output_ports=[], config_schema={},
                )

        BlockRegistry.register(BoomBlock)
        b = BoomBlock("b4", {})
        result = b.execute({})   # must not raise
        assert result.success is False

    def test_avg_latency_n1(self, echo_block_cls):
        b = echo_block_cls("b1", {})
        b.execute({})
        assert b.metrics["avg_latency"] >= 0

    def test_avg_latency_running_average(self, echo_block_cls):
        b = echo_block_cls("b1", {})
        for _ in range(10):
            b.execute({})
        assert b.metrics["avg_latency"] >= 0
        assert b.metrics["calls"] == 10

    def test_reset_metrics(self, echo_block_cls):
        b = echo_block_cls("b1", {})
        b.execute({})
        b.reset_metrics()
        assert b.metrics == {"calls": 0, "successes": 0, "failures": 0, "avg_latency": 0.0}


# ═══════════════════════════════════════════════════════════════════════════
# BlockRegistry
# ═══════════════════════════════════════════════════════════════════════════

class TestBlockRegistry:
    def test_get_unknown_raises_value_error(self):
        with pytest.raises(ValueError):
            BlockRegistry.get("__ThisDoesNotExist__")

    def test_register_returns_class(self, registry_snapshot):
        class MyBlock(Block):
            def process(self, inputs): return BlockResult(success=True, data={})
            def metadata(self): return BlockMetadata("My", "processing", "", [], [], {})

        result = BlockRegistry.register(MyBlock)
        assert result is MyBlock

    def test_create_block_correct_type(self, echo_block_cls):
        b = BlockRegistry.create_block("EchoBlock", "x", {})
        assert isinstance(b, echo_block_cls)

    def test_registry_isolated_between_tests(self):
        # After registry_snapshot teardown in previous tests, __TestBlock__ should not exist
        assert "__TestBlock__" not in BlockRegistry.list_blocks()


# ═══════════════════════════════════════════════════════════════════════════
# Joint.from_dict()
# ═══════════════════════════════════════════════════════════════════════════

class TestJointFromDict:
    def test_unknown_type_falls_back_to_pipe(self):
        j = Joint.from_dict({"jointType": "nonexistent"}, None, None)
        assert j.joint_type == JointType.PIPE

    def test_missing_type_falls_back_to_pipe(self):
        j = Joint.from_dict({}, None, None)
        assert j.joint_type == JointType.PIPE

    def test_condition_str_populated(self):
        j = Joint.from_dict({"jointType": "switch", "condition": "data > 5"}, None, None)
        assert j._condition_str == "data > 5"

    def test_none_blocks_accepted(self):
        j = Joint.from_dict({"jointType": "pipe"}, None, None)
        assert j.source_block is None
        assert j.target_block is None

    def test_valid_joint_types(self):
        for jtype in ["pipe", "fork", "broadcast", "buffer", "loop", "switch"]:
            j = Joint.from_dict({"jointType": jtype}, None, None)
            assert j.joint_type.value == jtype


# ═══════════════════════════════════════════════════════════════════════════
# Joint.route()
# ═══════════════════════════════════════════════════════════════════════════

class TestJointRoute:
    def _result(self, data=None, success=True):
        return BlockResult(success=success, data=data or {"output": "hello"})

    def _joint(self, jtype: str, condition: str = "") -> Joint:
        j = Joint.from_dict({"jointType": jtype, "condition": condition}, None, None)
        return j

    def test_pipe_always_passes(self):
        r = self._result()
        assert self._joint("pipe").route(r, "output") == "hello"

    def test_fork_always_passes(self):
        r = self._result()
        assert self._joint("fork").route(r, "output") == "hello"

    def test_broadcast_always_passes(self):
        r = self._result()
        assert self._joint("broadcast").route(r, "output") == "hello"

    def test_buffer_always_passes(self):
        r = self._result()
        assert self._joint("buffer").route(r, "output") == "hello"

    def test_loop_always_passes(self):
        r = self._result()
        assert self._joint("loop").route(r, "output") == "hello"

    def test_switch_no_condition_passes(self):
        r = self._result({"output": 10})
        assert self._joint("switch").route(r, "output") == 10

    def test_switch_true_condition_passes(self):
        r = self._result({"output": 10})
        j = self._joint("switch", "data > 5")
        assert j.route(r, "output") == 10

    def test_switch_false_condition_blocks(self):
        r = self._result({"output": 3})
        j = self._joint("switch", "data > 5")
        assert j.route(r, "output") is None

    def test_switch_broken_expression_blocks(self):
        r = self._result({"output": 10})
        j = self._joint("switch", "data >>>")
        assert j.route(r, "output") is None

    def test_failed_result_data_is_empty(self):
        r = self._result(success=False)
        result = self._joint("pipe").route(r, "output")
        assert result == {}

    def test_missing_src_port_falls_back_to_whole_data(self):
        r = self._result({"foo": "bar"})
        result = self._joint("pipe").route(r, "nonexistent_port")
        assert result == {"foo": "bar"}
