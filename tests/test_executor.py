"""
tests/test_executor.py — Integration tests for composer/executor.py.
Uses EchoBlock (from conftest) so no real LLM calls are made.
"""
import pytest
from tests.helpers import make_block_def, make_joint, collect_events, events_of_type


class TestExecutorBasic:
    def test_empty_topology_logs_and_returns(self, topology_builder, echo_block_cls):
        topo = topology_builder([])
        events = collect_events(topo)
        assert any("No blocks" in e.get("data", {}).get("message", "") for e in events_of_type(events, "log"))

    def test_single_block_executes(self, topology_builder, echo_block_cls):
        blocks = [make_block_def("a", "EchoBlock")]
        topo = topology_builder(blocks)
        events = collect_events(topo)
        ends = events_of_type(events, "block_end")
        assert any(e["data"]["blockId"] == "a" for e in ends)

    def test_block_end_has_metrics(self, topology_builder, echo_block_cls):
        blocks = [make_block_def("a", "EchoBlock")]
        topo = topology_builder(blocks)
        events = collect_events(topo)
        ends = events_of_type(events, "block_end")
        a_end = next(e for e in ends if e["data"]["blockId"] == "a")
        assert "metrics" in a_end["data"]
        m = a_end["data"]["metrics"]
        assert "calls" in m
        assert "avg_latency_ms" in m
        assert "success_rate" in m

    def test_two_blocks_pipe_both_execute(self, topology_builder, echo_block_cls):
        blocks = [make_block_def("a", "EchoBlock"), make_block_def("b", "EchoBlock")]
        joints = [make_joint("a", "b", src_port="input", tgt_port="input")]
        topo = topology_builder(blocks, joints)
        events = collect_events(topo)
        ends = events_of_type(events, "block_end")
        ids = {e["data"]["blockId"] for e in ends}
        assert {"a", "b"} == ids

    def test_unknown_block_type_emits_block_error(self, topology_builder, echo_block_cls):
        blocks = [make_block_def("x", "NonExistentBlockXYZ")]
        topo = topology_builder(blocks)
        events = collect_events(topo)
        errors = events_of_type(events, "block_error")
        assert any(e["data"]["blockId"] == "x" for e in errors)

    def test_joint_event_emitted(self, topology_builder, echo_block_cls):
        blocks = [make_block_def("a", "EchoBlock"), make_block_def("b", "EchoBlock")]
        joints = [make_joint("a", "b", src_port="input", tgt_port="input")]
        topo = topology_builder(blocks, joints)
        events = collect_events(topo)
        joint_events = events_of_type(events, "joint")
        assert len(joint_events) >= 1

    def test_switch_false_blocks_downstream(self, topology_builder, echo_block_cls):
        """SWITCH joint with always-false condition → downstream block never fires."""
        blocks = [make_block_def("a", "EchoBlock"), make_block_def("b", "EchoBlock")]
        joints = [make_joint("a", "b", joint_type="switch", src_port="input", tgt_port="input", condition="1 == 2")]
        topo = topology_builder(blocks, joints)
        events = collect_events(topo)
        ends = events_of_type(events, "block_end")
        ids = {e["data"]["blockId"] for e in ends}
        assert "a" in ids
        assert "b" not in ids

    def test_loop_respects_max_iterations(self, topology_builder, echo_block_cls):
        """A LOOP back-edge should not cause infinite execution."""
        blocks = [make_block_def("a", "EchoBlock"), make_block_def("b", "EchoBlock")]
        # a → b (pipe), b → a (loop back-edge)
        joints = [
            make_joint("a", "b", src_port="input", tgt_port="input"),
            make_joint("b", "a", joint_type="loop", src_port="input", tgt_port="input"),
        ]
        topo = topology_builder(blocks, joints, settings={"loop_max_iterations": 2})
        events = collect_events(topo, timeout=10.0)
        # Must terminate — just confirm it didn't run forever
        loop_iters = events_of_type(events, "loop_iteration")
        assert len(loop_iters) <= 2 * 2  # cap × 2 blocks at most
