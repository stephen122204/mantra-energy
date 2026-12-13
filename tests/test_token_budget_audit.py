import json
import pytest
from studies.energy_diagnosis.moe.audit_token_budget import audit


class Tokenizer:
    chat_template='owned-test-template'
    def apply_chat_template(self,messages,*,tokenize,add_generation_prompt):
        assert tokenize is False and add_generation_prompt is True
        assert messages[0]['role']=='user'
        return '<u>'+messages[0]['content']+'<a>'
    def encode(self,text,add_special_tokens=True):
        return list(text)+([0] if add_special_tokens else [])


def saved(tmp_path,adapter=None):
    path=tmp_path/'goals'/'run1'/'model-calls.json';path.parent.mkdir(parents=True)
    path.write_text(json.dumps([dict(prompt='abc',adapter=adapter or dict(status='ok',content='xyz'))]))
    return path


def test_exact_context_and_output_boundaries(tmp_path):
    path=saved(tmp_path);before=path.read_bytes()
    result=audit(tmp_path,Tokenizer(),max_context=14,max_tokens=4)
    assert result['all_saved_calls_fit']
    assert result['records'][0]['prompt_tokens']==10
    assert result['records'][0]['response_margin']==0
    assert result['records'][0]['context_remaining']==0
    assert path.read_bytes()==before
    assert audit(tmp_path,Tokenizer(),max_context=13,max_tokens=4)['errors'][0]['reasons']==['prompt_plus_output_exceeds_context']
    assert audit(tmp_path,Tokenizer(),max_context=14,max_tokens=3)['errors'][0]['reasons']==['saved_response_plus_end_token_exceeds_output']


@pytest.mark.parametrize('adapter',[dict(status='error',content='x'),dict(status='ok',content=''),dict(status='ok')])
def test_failed_or_absent_response_is_not_qualified(tmp_path,adapter):
    saved(tmp_path,adapter)
    report=audit(tmp_path,Tokenizer(),max_context=100,max_tokens=50)
    assert not report['all_saved_calls_fit']
    assert report['errors'][0]['reasons']==['response_unavailable_or_failed']


def test_no_artifacts_and_invalid_budgets_fail(tmp_path):
    with pytest.raises(ValueError,match='no recorded'):audit(tmp_path,Tokenizer(),max_context=100,max_tokens=50)
    saved(tmp_path)
    for context,output in ((True,1),(0,1),(10,11),(10,-1)):
        with pytest.raises(ValueError):audit(tmp_path,Tokenizer(),max_context=context,max_tokens=output)


def test_malformed_artifact_fails(tmp_path):
    path=saved(tmp_path);path.write_text('[{}]')
    with pytest.raises(ValueError,match='missing prompt'):audit(tmp_path,Tokenizer(),max_context=100,max_tokens=50)


class ChatTokenizer(Tokenizer):
    def apply_chat_template(self, messages, *, tools=None, tokenize, add_generation_prompt):
        assert tokenize is False and add_generation_prompt is True
        return json.dumps([messages, tools])


def _chat_call(tmp_path, finish, content):
    path = tmp_path / 'goals' / 'g' / 'model-calls.json'
    path.parent.mkdir(parents=True, exist_ok=True)
    request = dict(messages=[dict(role='user', content='go')], tools=[])
    path.write_text(json.dumps([dict(request=request, adapter=dict(status='ok', content=content, finish_reason=finish))]))
    return len(ChatTokenizer().encode(json.dumps([request['messages'], []])))


def test_chat_requests_replay_and_classified_budget_outcomes(tmp_path):
    prompt = _chat_call(tmp_path, 'stop', 'ok')
    assert audit(tmp_path, ChatTokenizer(), max_context=prompt + 50, max_tokens=50)['all_saved_calls_fit']
    # A truncation the harness recorded is an outcome, not an audit error.
    _chat_call(tmp_path, 'length', 'x' * 50)
    result = audit(tmp_path, ChatTokenizer(), max_context=prompt + 50, max_tokens=50)
    assert result['all_saved_calls_fit'] and result['records'][0]['budget_outcome'] == 'output_truncated'
    _chat_call(tmp_path, 'context_exhausted', '')
    result = audit(tmp_path, ChatTokenizer(), max_context=prompt + 10, max_tokens=50)
    assert result['all_saved_calls_fit'] and result['records'][0]['budget_outcome'] == 'context_exhausted'
    # An unrecorded truncation is still an error.
    _chat_call(tmp_path, 'stop', 'x' * 50)
    assert not audit(tmp_path, ChatTokenizer(), max_context=prompt + 50, max_tokens=50)['all_saved_calls_fit']


def test_chat_audit_uses_recorded_remaining_output_allowance(tmp_path):
    prompt = _chat_call(tmp_path, 'stop', 'ok')
    path = tmp_path / 'goals' / 'g' / 'model-calls.json'
    calls = json.loads(path.read_text())
    calls[0]['max_tokens'] = 3
    path.write_text(json.dumps(calls))
    result = audit(tmp_path, ChatTokenizer(), max_context=prompt + 3, max_tokens=40)
    assert result['all_saved_calls_fit']
    assert result['records'][0]['output_budget'] == 3
    assert result['records'][0]['context_remaining'] == 0
    calls[0]['max_tokens'] = 51
    path.write_text(json.dumps(calls))
    with pytest.raises(ValueError, match='per-call token budget'):
        audit(tmp_path, ChatTokenizer(), max_context=prompt + 50, max_tokens=50)


def test_chat_evidence_keeps_template_sensitive_order(tmp_path):
    """A function schema and a previous call can both affect tokenization."""
    import hashlib
    from pathlib import Path
    from studies.energy_diagnosis.local_run import write_artifact

    args = {"z": 1, "a": 2}
    request = {
        "messages": [{"role": "assistant", "tool_calls": [
            {"function": {"name": "f", "arguments": args}}]}],
        "tools": [{"type": "function", "function": {
            "name": "f", "parameters": {"type": "object", "properties": {
                "z": {"type": "number"}, "a": {"type": "number"}}}}}],
    }
    call = {"request": request, "max_tokens": 16,
            "response": {"prompt_tokens": 9, "token_provenance": "tokenizer"},
            "adapter": {"status": "ok", "content": "yes"}}
    for name, role, payload in (
        ("model-calls.json", "model-calls", [call]),
        ("turns/000-model.json", "agent-turn-model", {"payload": call}),
    ):
        path = Path("goals/session") / name
        ref = write_artifact(tmp_path, path, payload, role)
        raw = (tmp_path / path).read_bytes()
        assert ref.sha256 == hashlib.sha256(raw).hexdigest()
        saved = json.loads(raw)
        restored = (saved[0] if isinstance(saved, list) else saved["payload"])["request"]
        assert json.dumps(restored) == json.dumps(request)

    class ChatTokenizer(Tokenizer):
        def apply_chat_template(self, messages, *, tools, tokenize, add_generation_prompt):
            assert not tokenize and add_generation_prompt
            return "template"

    result = audit(tmp_path, ChatTokenizer(), max_context=40, max_tokens=16)
    assert result["all_saved_calls_fit"]
    call["response"]["prompt_tokens"] += 1
    (tmp_path / "goals/session/model-calls.json").write_text(json.dumps([call]))
    mismatch = audit(tmp_path, ChatTokenizer(), max_context=40, max_tokens=16)
    assert mismatch["errors"][0]["reasons"] == ["recorded_prompt_token_count_mismatch"]
