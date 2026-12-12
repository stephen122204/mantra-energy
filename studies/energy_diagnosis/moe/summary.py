"""Raw-linked per-domain costs; failures count, missing measurements stay missing."""
from collections import defaultdict
import json
import math
from pathlib import Path
import random
import statistics
from studies.energy_diagnosis.moe import event_log


def paired_interval(pairs, *, seed=7, draws=2000):
    """Bootstrap independent pair units; do not pass tokens or within-run samples."""
    differences = [b - a for a, b in pairs]
    if len(differences) < 2:
        return dict(
            n=len(differences),
            mean=statistics.mean(differences) if differences else None,
            interval=None,
            reason="at least two independent pair units required",
        )
    rng = random.Random(seed)
    means = sorted(
        statistics.mean(rng.choices(differences, k=len(differences)))
        for _ in range(draws)
    )
    return dict(
        n=len(differences),
        mean=statistics.mean(differences),
        interval=[means[int(0.025 * draws)], means[int(0.975 * draws)]],
    )


def _initialized_costs(entries, successes, domains, registered_windows):
    windows = []
    for path, record in entries:
        artifact = path.with_name("initialized-model-window.json")
        window = json.loads(artifact.read_text()) if path in registered_windows else None
        if window is not None and (
            window.get("goal_execution_id") != record["goal_execution_id"]
            or window.get("clock_domain") != record["clock_domain"]
            or window.get("protocol") != "initialized-model-fresh-process-v1"
        ):
            raise ValueError("initialized-model window identity or protocol mismatch")
        windows.append(window)

    def total(domain, part=None):
        values = []
        for window in windows:
            # A missing GPU does not invalidate a readable CPU counter.
            if window is None or window.get("status") not in {"valid", "unavailable"}:
                return None
            if part in {"task_window", "verifier_window"} and (
                window.get("task_window_reason") or not {"task_window", "verifier_window"} <= window.keys()
            ):
                return None
            records = (window if part is None else window.get(part, {})).get("measurements", [])
            matches = [m for m in records if m["domain_id"] == domain]
            if len(matches) != 1 or matches[0]["status"] != "valid":
                return None
            value = matches[0].get("energy_j")
            if type(value) not in (float, int) or not math.isfinite(value) or value < 0:
                return None
            values.append(value)
        return sum(values) if values else None

    energy = {}
    for domain in domains:
        joules = total(domain)
        task = total(domain, "task_window")
        energy[domain] = dict(
            task_joules=task,
            task_joules_per_success=task / successes if task is not None and successes else None,
            verifier_joules=total(domain, "verifier_window"),
            total_attempt_joules=joules,
            joules_per_success=joules / successes if joules is not None and successes else None,
            before_task_window_joules=total(domain, "before_task_window"),
            after_task_window_joules=total(domain, "after_task_window"),
        )
    return dict(
        scope="Initialized model with fresh process-local state. Total includes grading. Task ends before grading.",
        attempts=len(windows),
        attempts_with_valid_window=sum(w is not None and w.get("status") == "valid" for w in windows),
        energy=energy,
        missingness="Any missing/invalid domain value makes its full-attempt total unavailable; failures remain included.",
    )


def summarize(root):
    root = Path(root)
    groups = defaultdict(list)
    registered_windows = set()
    recovered = set()   # attempts classified by explicit recovery (reconcile): expected unknown energy
    attempts_path = root / "exports" / "attempts.jsonl"
    if attempts_path.exists():
        for line in attempts_path.read_text().splitlines():
            row = json.loads(line)
            attempt = row["attempt"]
            path = root / "goals" / attempt["execution_id"] / "record.json"
            record = attempt.get("execution_record")
            if "recovery" in (attempt.get("outcome_metadata") or {}):
                recovered.add(attempt["execution_id"])
            if record is None:
                record = dict(
                    setting_id=row["plan"]["setting_id"],
                    execution_status="incomplete",
                    verifier={"outcome": "unavailable"},
                    measurements=[],
                    started_ns=attempt["started_ns"],
                    ended_ns=attempt.get("ended_ns"),
                )
            elif "recovery" in (attempt.get("outcome_metadata") or {}):
                from .audit_windows import audit_recovered

                # The terminal recovery record intentionally differs from the
                # preserved pre-recovery observation. Validate its provenance,
                # but never count that earlier window as complete goal energy.
                audit_recovered(row, root)
            elif not any(a["role"] == "execution-record" for a in attempt["artifacts"]):
                # A recovered interrupted attempt has a ledger record but no goal
                # artifacts. Keep it as an incomplete attempt with unknown cost;
                # anything else without artifacts is unexplained evidence loss.
                if "recovery" not in (attempt.get("outcome_metadata") or {}):
                    raise ValueError("attempt without execution artifacts lacks recovery evidence")
                if record["execution_status"] != "incomplete" or any(
                    m.get("status") == "valid" for m in record.get("measurements", [])
                ):
                    raise ValueError("recovered attempt claims completion or valid energy")
            else:
                import hashlib

                for artifact in attempt["artifacts"]:
                    artifact_path = root / artifact["path"]
                    if (
                        hashlib.sha256(artifact_path.read_bytes()).hexdigest()
                        != artifact["sha256"]
                    ):
                        raise ValueError("attempt artifact hash mismatch")
                reference = next(
                    a for a in attempt["artifacts"] if a["role"] == "execution-record"
                )
                if hashlib.sha256(path.read_bytes()).hexdigest() != reference["sha256"]:
                    raise ValueError("execution artifact hash mismatch")
                if json.loads(path.read_text()) != record:
                    raise ValueError("export and execution artifact disagree")
                for artifact in attempt["artifacts"]:
                    if artifact["role"] == "initialized-model-window":
                        if root / artifact["path"] != path.with_name("initialized-model-window.json"):
                            raise ValueError("initialized-model artifact path mismatch")
                        registered_windows.add(path)
            groups[record["setting_id"]].append((path, record))
    else:
        raise ValueError("summary requires the complete ledger attempt export")
    result = {}
    for setting, entries in groups.items():
        successes = sum(
            r["execution_status"] == "completed" and r["verifier"]["outcome"] == "pass"
            for _, r in entries
        )
        domains = sorted(
            {m["domain_id"] for _, r in entries for m in r["measurements"]}
        )
        energies = {}
        invalid = sum(
            any(
                m["status"] != "valid" or m["energy_j"] is None
                for m in r["measurements"]
            )
            or not r["measurements"]
            for _, r in entries
        )
        for domain in domains:
            values = [
                next(
                    (
                        m["energy_j"]
                        for m in r["measurements"]
                        if m["domain_id"] == domain and m["status"] == "valid"
                    ),
                    None,
                )
                for _, r in entries
            ]
            total = sum(values) if all(v is not None for v in values) else None
            energies[domain] = dict(
                total_attempt_joules=total,
                joules_per_success=total / successes
                if total is not None and successes
                else None,
                reason="zero successes"
                if not successes
                else "missing/invalid energy"
                if total is None
                else "",
            )
        prepared_bytes = 0
        resume_barrier_ns = (
            startup_ns
        ) = routing_hook_ns = transfer_bracket_ns = unused_bytes = 0
        for path, _ in entries:
            events_path = event_log.path_in(path.parent)
            if events_path is not None:
                events = event_log.read(events_path)
                finishes = {}
                for event in events:
                    kind = event["event"]
                    if kind == "expert_transfer":
                        transfer = event["transfer"]
                        transfer_bracket_ns += transfer["transfer_ns"]
                        if transfer["outcome"] == "completed":
                            prepared_bytes += transfer["transferred_bytes"]
                    elif kind == "tools_finished":
                        finishes[event["pause_id"]] = event["monotonic_ns"]
                    elif kind == "model_resume" and event["pause_id"] in finishes:
                        resume_barrier_ns += (
                            event["monotonic_ns"] - finishes[event["pause_id"]]
                        )
                    elif kind == "goal_start":
                        window = event["startup_window"]
                        startup_ns += window["end_ns"] - window["start_ns"]
                    elif kind in {
                        "prepared_not_used_by_goal_end",
                        "prepared_not_used_before_reprepare",
                    }:
                        unused_bytes += event["prepared"]["transferred_bytes"]
            calls_path = path.with_name("model-calls.json")
            if calls_path.exists():
                routing_hook_ns += sum(
                    c["adapter"].get("backend", {}).get("hook_ns", 0)
                    for c in json.loads(calls_path.read_text())
                )
        components_complete = all(
            r["execution_status"] == "completed"
            and event_log.path_in(path.parent) is not None
            and path.with_name("model-calls.json").exists()
            for path, r in entries
        )
        result[setting] = dict(
            component_totals_complete=components_complete,
            completed_preparation_bytes=prepared_bytes if components_complete else None,
            prepared_bytes_not_requested=unused_bytes if components_complete else None,
            startup_seconds=startup_ns / 1e9 if components_complete else None,
            resume_barrier_seconds=resume_barrier_ns / 1e9
            if components_complete
            else None,
            python_routing_hook_seconds=routing_hook_ns / 1e9
            if components_complete
            else None,
            summed_transfer_host_bracket_seconds=transfer_bracket_ns / 1e9
            if components_complete
            else None,
            attempts=len(entries),
            successful=successes,
            invalid_energy_attempts=invalid,
            # From the ledger export, never from goal files: a recovered attempt may have no record.json, and a
            # preserved pre-recovery observation is not its terminal status.
            crashed_attempts=sum(r["execution_status"] == "crashed" for _, r in entries),
            recovered_attempts=sum(p.parent.name in recovered for p, _ in entries),
            total_seconds=sum(
                (r["ended_ns"] - r["started_ns"]) / 1e9 for _, r in entries
            )
            if all(r["ended_ns"] is not None for _, r in entries)
            else None,
            energy=energies,
            initialized_model=_initialized_costs(entries, successes, domains, registered_windows),
            records=[str(p.relative_to(root)) for p, _ in entries],
        )
    return dict(
        settings=result,
        scope="per recorded energy domain; never sum overlapping domains",
        uncertainty="paired_interval requires independent task/session pairs; one smoke run is insufficient",
    )
