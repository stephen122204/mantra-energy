"""Node lifecycle fixtures; no hardware, model, or optional packages required."""

import threading
from concurrent.futures import ThreadPoolExecutor
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from studies.energy_diagnosis.runtime.measurement import EnvironmentIdentity
from studies.energy_diagnosis.runtime.node_measurement import (
    FixtureCounterReader,
    NodeMeasurement,
)


ENVIRONMENT = EnvironmentIdentity(
    "fixture-commit", "fixture-host", "fixture-boot", "fixture-allocation",
    "fixture-cpus", ("fixture-gpu",), "simulated",
)


class Clock:
    def __init__(self):
        self.now = 1_000_000_000

    def __call__(self):
        return self.now


class ClockReader(FixtureCounterReader):
    def __init__(self, clock):
        super().__init__()
        self.clock = clock

    def read_energy(self):
        return {
            "CPU_FIXTURE": self.clock.now // 1000,
            "GPU_FIXTURE": self.clock.now // 500,
        }


class NodeMeasurementTests(unittest.TestCase):
    def delayed_finish(self, delay_ns):
        clock = Clock()
        measured = NodeMeasurement(ClockReader(clock), ENVIRONMENT, session_id="fixture")
        measured.session._monotonic_ns = clock
        measured.session._wall_time_ns = clock
        worker = Mock()

        def join():
            clock.now += delay_ns

        worker.join.side_effect = join
        with patch(
            "studies.energy_diagnosis.runtime.node_measurement.threading.Thread",
            return_value=worker,
        ):
            measured.start_goal()
        clock.now += 100_000_000  # Identical completed work in both cases.
        artifacts = measured.finish_goal()
        worker.join.assert_called_once_with()
        self.assertTrue(measured.stop.is_set())
        self.assertIs(measured.artifacts, artifacts)
        return artifacts

    def test_delayed_join_cannot_extend_goal_or_cpu_gpu_endpoints(self):
        fast = self.delayed_finish(0)
        slow = self.delayed_finish(1_000_000_000)
        self.assertEqual(fast.goal_start_ns, slow.goal_start_ns)
        self.assertEqual(fast.goal_end_ns, slow.goal_end_ns)
        self.assertEqual(slow.goal_end_ns - slow.goal_start_ns, 100_000_000)
        self.assertEqual(fast.measurements, slow.measurements)
        self.assertEqual(fast.transitions, slow.transitions)
        self.assertEqual(fast.samples, slow.samples)
        endpoints = {
            s.domain_id: s.value for s in slow.samples if ":goal_end:" in s.sample_id
        }
        self.assertEqual(endpoints, {"CPU_FIXTURE": 1_100_000, "GPU_FIXTURE": 2_200_000})
        self.assertEqual(
            {m.domain_id: m.energy_j for m in slow.measurements},
            {"CPU_FIXTURE": 0.1, "GPU_FIXTURE": 0.2},
        )
        self.assertEqual(slow.session_end_ns - fast.session_end_ns, 1_000_000_000)

    def test_sampler_that_woke_before_stop_does_not_read_after_endpoint(self):
        measured = NodeMeasurement(FixtureCounterReader(), ENVIRONMENT)
        with patch(
            "studies.energy_diagnosis.runtime.node_measurement.threading.Thread"
        ) as thread:
            measured.start_goal()
            sample = thread.call_args.kwargs["target"]
            # Resume a sampler whose timed wait completed before stop was set.
            def join():
                with patch.object(measured.stop, "wait", side_effect=[False, True]):
                    sample()

            thread.return_value.join.side_effect = join
            artifacts = measured.finish_goal()
        self.assertIsNone(measured.sample_error)
        self.assertEqual(len(artifacts.samples), 6)  # Two domains, three endpoints.

    def test_normal_thread_lifecycle_and_checkpoint_boundaries(self):
        measured = NodeMeasurement(FixtureCounterReader(), ENVIRONMENT)
        sampled = threading.Event()
        original = measured.session.sample_goal

        def sample():
            original()
            sampled.set()

        with patch.object(measured.session, "sample_goal", side_effect=sample):
            start = measured.start_goal()
            try:
                self.assertTrue(sampled.wait(2), "sampler did not run")
                measured.checkpoint("initialized_model_start")
                measured.checkpoint("initialized_model_end")
            finally:
                artifacts = measured.finish_goal()
        self.assertFalse(measured.thread.is_alive())
        self.assertIsNone(measured.sample_error)
        self.assertEqual(start, artifacts.goal_start_ns)
        self.assertLessEqual(artifacts.goal_end_ns, artifacts.session_end_ns)
        inner = measured.measure_between("initialized_model_start", "initialized_model_end")
        self.assertTrue(all(m.status == "valid" for m in artifacts.measurements))
        self.assertTrue(all(start <= m.start_ns <= m.end_ns <= artifacts.goal_end_ns for m in inner))

    def test_inflight_sample_finishes_before_endpoint_without_deadlock(self):
        measured = NodeMeasurement(FixtureCounterReader(), ENVIRONMENT)
        entered, release = threading.Event(), threading.Event()
        original = measured.session.sample_goal

        def sample():
            entered.set()
            if not release.wait(2):
                raise RuntimeError("fixture release timed out")
            original()

        with patch.object(measured.session, "sample_goal", side_effect=sample), patch.object(
            measured.session, "end_goal", wraps=measured.session.end_goal,
        ) as endpoint, ThreadPoolExecutor(max_workers=1) as pool:
            measured.start_goal()
            try:
                self.assertTrue(entered.wait(2), "sampler did not run")
                finishing = pool.submit(measured.finish_goal)
                self.assertTrue(measured.stop.wait(2), "finish did not signal stop")
                endpoint.assert_not_called()
            finally:
                release.set()
            artifacts = finishing.result(timeout=2)
        self.assertFalse(measured.thread.is_alive())
        self.assertIsNone(measured.sample_error)
        self.assertEqual(len(artifacts.samples), 8)
        self.assertTrue(all(m.status == "valid" for m in artifacts.measurements))

    def test_endpoint_failure_still_joins_sampler(self):
        measured = NodeMeasurement(FixtureCounterReader(), ENVIRONMENT)
        with patch(
            "studies.energy_diagnosis.runtime.node_measurement.threading.Thread"
        ) as thread:
            measured.start_goal()
            with patch.object(measured.session, "end_goal", side_effect=RuntimeError("endpoint failure")):
                with self.assertRaisesRegex(RuntimeError, "endpoint failure"):
                    measured.finish_goal()
            thread.return_value.join.assert_called_once_with()
        self.assertTrue(measured.stop.is_set())
        self.assertIsNone(measured.artifacts)

    def test_sampler_failure_is_reported_after_artifacts_and_join(self):
        measured = NodeMeasurement(FixtureCounterReader(), ENVIRONMENT)
        failed = threading.Event()

        def fail():
            failed.set()
            raise ValueError("fixture sampler failure")

        with patch.object(measured.session, "sample_goal", side_effect=fail):
            measured.start_goal()
            try:
                self.assertTrue(failed.wait(2), "sampler did not run")
            finally:
                with self.assertRaisesRegex(RuntimeError, "fixture sampler failure"):
                    measured.finish_goal()
        self.assertFalse(measured.thread.is_alive())
        self.assertIsNotNone(measured.artifacts)


if __name__ == "__main__":
    unittest.main()


def test_node_units_gpu_availability_and_two_socket_wrap(tmp_path, monkeypatch):
    """Use the real read and conversion path with files and a simulated NVML handle."""
    from core.readers.gpu_collector import NVMLBackend
    from studies.energy_diagnosis.runtime import node_measurement as node
    from studies.energy_diagnosis.runtime.measurement import MeasurementSession

    def package(socket, initial):
        zone = tmp_path / f"intel-rapl:{socket}"
        zone.mkdir()
        (zone / "name").write_text(f"package-{socket}\n")
        (zone / "max_energy_range_uj").write_text("10000000\n")
        path = zone / "energy_uj"
        path.write_text(str(initial))
        return path

    first = package(0, 9_750_000)
    second = package(1, 1_000_000)
    gpu = object.__new__(NVMLBackend)
    gpu._pynvml = Mock()
    gpu._handle = object()
    gpu._has_energy_counter = True
    gpu._has_power_reading = True
    # Session start, goal start and goal end. Preserve a large integer baseline.
    baseline = 2**44
    read = gpu._pynvml.nvmlDeviceGetTotalEnergyConsumption
    read.side_effect = [baseline, baseline + 1, baseline + 1235]
    monkeypatch.setattr(node, "Path", lambda p: tmp_path if p == "/sys/class/powercap" else Path(p))
    monkeypatch.setattr("core.readers.gpu_collector.NVMLBackend", lambda gpu_index: gpu)
    monkeypatch.setattr("core.readers.rapl_reader.RAPLReader._detect_gpu_pp1", lambda self: False)
    reader = node.NodeCounterReader()
    measurement = MeasurementSession(reader, environment=ENVIRONMENT)
    measurement.start_session()
    measurement.start_goal()
    first.write_text("250000")
    second.write_text("3750000")
    measurement.end_goal()
    packet = measurement.finish_session()
    assert {r.domain_id: r.energy_j for r in packet.measurements} == {
        "PACKAGE_SOCKET_0": 0.5, "PACKAGE_SOCKET_1": 2.75, "GPU_BOARD_0": 1.234,
    }
    assert [s.value for s in packet.samples if s.domain_id == "GPU_BOARD_0"] == [
        baseline * 1000, (baseline + 1) * 1000, (baseline + 1235) * 1000,
    ]
    # Losing one socket and the GPU cannot turn their values into zero joules.
    first.unlink()
    gpu._has_energy_counter = False
    assert reader.read_energy() == {"intel-rapl:0": None, "intel-rapl:1": 3_750_000, "gpu_0": None}
    gpu._pynvml.nvmlDeviceGetPowerUsage.assert_not_called()
