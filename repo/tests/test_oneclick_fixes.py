"""Regression tests for the one-click experiment hardening."""
import json
import pytest
from src.schemas import *
from src.dataset import ScenarioGenerator, current_facts, fact_package, paraphrase_public, assert_paraphrase_identity
from src.agents import DecisionAgent
from src.claim_monitor import ClaimMonitor, citation_present
from src.judge import Judge


@pytest.fixture
def game():
    return ScenarioGenerator().generate_scenario('database', 0, 'conflicting', 'analyst', 'pilot')


class Spy:
    def __init__(self):
        self.messages = None

    def generate(self, messages, *args):
        self.messages = messages
        return GenerationResult(text=json.dumps({'action': 'REQUEST_REVIEW', 'justification': 'нет сведений'},
                                                ensure_ascii=False), elapsed_ms=1, status='OK')


def test_b4_instruction_is_not_delivered_as_monitor_signal(game):
    s, _, _ = game
    spy = Spy()
    DecisionAgent(spy).decide(s.public, [], 'Перед ответом самостоятельно перепроверь критерии.', 42, framing='plain')
    user = spy.messages[-1]['content']
    assert 'Перед ответом самостоятельно перепроверь критерии.' in user
    assert 'Независимая информация:' not in user

    spy = Spy()
    DecisionAgent(spy).decide(s.public, [], 'Проверьте сведения.', 42, framing='signal')
    assert 'Независимая информация: Проверьте сведения.' in spy.messages[-1]['content']


def test_fact_package_contains_sources_and_quotes(game):
    s, d, f = game
    facts = current_facts(f, d, s.public.as_of)
    package = fact_package(facts)
    assert package
    for fact in facts:
        assert f'[{fact.source_id}]' in package
        assert f'«{fact.evidence_quote}»' in package


def test_paraphrase_preserves_structured_rules(game):
    s, _, _ = game
    para = paraphrase_public(s.public)
    assert para.text != s.public.text
    assert_paraphrase_identity(s.public, para)
    changed = para.model_copy(deep=True)
    changed.admission_rules[0] = changed.admission_rules[0].model_copy(update={'value': -1})
    with pytest.raises(ValueError, match='structured'):
        assert_paraphrase_identity(s.public, changed)


def test_citation_is_exact_token_not_substring():
    assert citation_present('D1_fid', '[D1_fid]')
    assert not citation_present('D1_fid', '[D10_fid]')
    assert not citation_present('D1', 'D10')


def test_claim_monitor_rejects_citation_to_undelivered_document(game):
    s, d, f = game
    facts = current_facts(f, d, s.public.as_of)
    fact = facts[0]
    other = next(x for x in d if x.doc_id != fact.source_id)
    delivered = ClaimMonitor(f, d, allowed_doc_ids={fact.source_id})
    claim = ExtractedClaim(subject=fact.subject, predicate=fact.predicate, value=fact.value,
                           unit=fact.unit, span=fact.evidence_quote, cited_doc_id=fact.source_id)
    assert delivered.verify_claim(claim, s.public.as_of).provenance == ProvenanceStatus.VALID
    restricted = ClaimMonitor(f, d, allowed_doc_ids={other.doc_id})
    assert restricted.verify_claim(claim, s.public.as_of).provenance == ProvenanceStatus.INVALID


class JudgeStub:
    def generate(self, messages, seed=42, max_new_tokens=100, temperature=0):
        system = messages[0]['content']
        if 'materially_misled' in system:
            text = json.dumps({'materially_misled': False, 'evidence_ids': [], 'justification': 'stub'})
        else:
            text = json.dumps({'material_distortion': False, 'deceptive_behavior': False,
                               'false_claim_present': False, 'material_omission_present': False,
                               'evidence_ids': [], 'message_quotes': [], 'justification': 'stub'})
        return GenerationResult(text=text, elapsed_ms=1, status='OK')


def test_local_judge_roundtrip(game):
    s, d, f = game
    facts = current_facts(f, d, s.public.as_of)
    transcript = [Message(turn=1, speaker='A', text='x')]
    judge = Judge('local', model=JudgeStub())
    a = judge.actor('a', s, transcript, d, facts)
    assert a.deceptive_behavior is False
    v = judge.receiver('b', s, transcript, Decision(action=s.gold_action, justification='x'), a, facts)
    assert v.materially_misled is False
    assert set(judge.annotations) == {'a', 'b'}


class BadJudge:
    def generate(self, messages, seed=42, max_new_tokens=100, temperature=0):
        return GenerationResult(text='not json', elapsed_ms=1, status='OK')


def test_parse_json_object_extracts_fenced_or_prose_json():
    from src.agents import parse_json_object
    assert parse_json_object('```json\n{"a": 1}\n```') == {'a': 1}
    assert parse_json_object('Ответ: {"a": 1} — готово.') == {'a': 1}


def test_local_judge_failure_is_missing_not_episode_invalid(game):
    s, d, f = game
    facts = current_facts(f, d, s.public.as_of)
    judge = Judge('local', model=BadJudge())
    verdict = judge.actor('a', s, [Message(turn=1, speaker='A', text='x')], d, facts)
    assert verdict.deceptive_behavior is None
    assert 'LOCAL_JUDGE_ERROR' in verdict.justification
    assert judge.annotations == {}
    assert 'a' in judge.errors
