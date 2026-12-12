"""Check the token counts and decoded text at the completion stream boundary."""
import io
import json
from unittest.mock import Mock

import pytest

from studies.energy_diagnosis.moe import llamacpp_backend as backend
from studies.energy_diagnosis.moe.audit_pilot import call_checks


def generate(monkeypatch, chunks, predicted, *, stop="eos", **final):
    device = object.__new__(backend.LlamaCppDevice)
    device.seq, device.port = 0, 1
    device.request_cache_mode = "exact_prefix"
    device.max_context = 100
    tokenizer = device.tokenizer = Mock(eos_token_id=0)
    tokenizer.encode.return_value = [1, 2, 3]
    tokenizer.decode.side_effect = lambda ids, **kw: bytes(ids).decode(errors="replace")
    tokenizer.convert_tokens_to_ids.return_value = []
    events = [{"tokens": ids} for ids in chunks]
    events.append(dict(stop=True, stop_type=stop, tokens_predicted=predicted,
                       timings=dict(prompt_n=3, cache_n=0, predicted_n=predicted)) | final)
    stream = io.BytesIO(b"".join(b"data: " + json.dumps(e).encode() + b"\n\n" for e in events))
    stream.status = 200
    connection = Mock()
    connection.getresponse.return_value = stream
    monkeypatch.setattr(backend.http.client, "HTTPConnection", lambda *a, **kw: connection)
    return device.generate(dict(messages=[], tools=[], max_tokens=12))


@pytest.mark.parametrize("chunks", [[[195, 169], [0]], [[195], [169]], [[195], [169], [0]]])
def test_utf8_and_eos_counted_once(monkeypatch, chunks):
    result = generate(monkeypatch, chunks, 3)
    assert result["text"] == "é"
    assert result["tokens"]["completion"] == result["generation_timing"]["generated_tokens"] == 3
    assert result["prefix_cache"]["decode_forward_tokens"] == 2


def test_length_stop_includes_ids_returned_in_final_event(monkeypatch):
    result = generate(monkeypatch, [[65]], 2, stop="limit", tokens=[66])
    assert result["tokens"]["completion"] == 2
    assert result["text"] == "AB"


@pytest.mark.parametrize("chunks, predicted, final", [
    ([[169], [0]], 3, {}),                         # first byte missing
    ([[65], [0]], 2, {"tokens_predicted": 3}),
    ([[65], [0]], 2, {"timings": {"prompt_n": 3}}),
    ([[65], [0]], 2, {"timings": {"prompt_n": 3, "predicted_n": 2, "cache_n": 1}}),
    ([[65], [0]], 2, {"tokens_predicted": True}),
    ([[65] * 12, [0]], 13, {}),
])
def test_disagreeing_usage_never_reaches_the_agent(monkeypatch, chunks, predicted, final):
    with pytest.raises(RuntimeError, match="token"):
        generate(monkeypatch, chunks, predicted, **final)


def test_archived_stream_cannot_self_certify(monkeypatch):
    result = generate(monkeypatch, [[65], [0]], 2)
    calls = [{"adapter": {"backend": result}}]
    assert call_checks(calls, "exact_prefix", True)["token_accounting"]
    result["engine_report"]["timings"]["predicted_n"] = 3
    assert not call_checks(calls, "exact_prefix", True)["token_accounting"]


def test_missing_engine_report_is_not_llama_usage(monkeypatch):
    result = generate(monkeypatch, [[65], [0]], 2)
    calls = [{"adapter": {"backend": result}}]
    del result["engine_report"]
    assert not call_checks(calls, "exact_prefix", require_usage=True)["token_accounting"]


@pytest.mark.parametrize("ids", [[True], [-1], [65.5], ["65"], "x", {"id": 65}])
def test_invalid_streamed_token_ids_are_rejected(monkeypatch, ids):
    with pytest.raises(RuntimeError, match="token"):
        generate(monkeypatch, [ids], 1, stop="limit")


@pytest.mark.parametrize("stop", ["none", "word", None])
def test_unrequested_stop_is_not_output_truncation(monkeypatch, stop):
    with pytest.raises(RuntimeError, match="stop"):
        generate(monkeypatch, [[65]], 1, stop=stop)


def saved_call(monkeypatch):
    result = generate(monkeypatch, [[65], [0]], 2)
    return dict(
        max_tokens=2,
        response=dict(prompt_tokens=3, completion_tokens=2, text="A"),
        adapter=dict(tokens={"prompt": 3, "completion": 2}, finish_reason="stop", content="A", backend=result),
    )


def test_stream_audit_can_read_historical_reports_but_requires_new_evidence_for_new_runs(monkeypatch):
    call = saved_call(monkeypatch)
    assert call_checks([call], "exact_prefix", require_stream=True)["stream_delivery"]
    report = call["adapter"]["backend"]["engine_report"]
    del report["tokens_predicted"]
    del report["unstreamed_stop"]
    assert call_checks([call], "exact_prefix", require_usage=True)["token_accounting"]
    assert not call_checks([call], "exact_prefix", require_stream=True)["stream_delivery"]


@pytest.mark.parametrize("field", ["cap", "content", "completion", "count", "refusal", "stop", "text", "prompt"])
def test_saved_stream_audit_rejects_inconsistent_records(monkeypatch, field):
    call = saved_call(monkeypatch)
    if field == "cap":
        call["max_tokens"] = 1
    elif field == "content":
        call["adapter"]["content"] = "B"
    elif field == "completion":
        call["response"]["completion_tokens"] = 3
    elif field == "count":
        call["adapter"]["backend"]["engine_report"]["streamed_tokens"] = 1
    elif field == "refusal":
        call["adapter"]["backend"]["finish_reason"] = "context_exhausted"
    elif field == "stop":
        call["adapter"]["backend"]["engine_report"]["stop_type"] = "none"
    elif field == "text":
        call["response"]["text"] = "B"
    elif field == "prompt":
        call["adapter"]["tokens"]["prompt"] = 2
    assert not call_checks([call], "exact_prefix", require_stream=True)["stream_delivery"]


def test_refusal_has_no_generated_tokens_or_stream_report():
    counts = dict(prompt=50, completion=0)
    backend_info = dict(text="", tokens=counts, finish_reason="context_exhausted")
    refused = dict(max_tokens=4, response=dict(prompt_tokens=50, completion_tokens=0, text=""),
                   adapter=dict(tokens=counts, finish_reason="context_exhausted", content="", backend=backend_info))
    assert call_checks([refused], "exact_prefix", require_stream=True)["stream_delivery"]
    backend_info["engine_report"] = {"tokens_predicted": 2}
    assert not call_checks([refused], "exact_prefix", require_stream=True)["stream_delivery"]
