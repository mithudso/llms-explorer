"""Adversarial contract checks independent of paid models and shared state."""
import copy
import importlib.util
import json
import shutil
import tempfile
from pathlib import Path
from types import SimpleNamespace

import pytest

spec = importlib.util.spec_from_file_location('bound_gate', Path(__file__).resolve().parents[1] / 'scripts/research_gate.py')
gate = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gate)


@pytest.fixture
def pinned():
    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp)
        text = 'Café evidence: The atomic rename retains the directory entry after a crash.'
        body = root / 'body.txt'
        body.write_text(text)
        doc = {'concept': 'Durability', 'claims': [{'text': text[15:], 'confidence': 'high', 'sources': ['https://example.org/docs']}]}
        manifest = {'slug': 'test', 'gate_contract_version': 3, 'depth': 'standard', 'concepts': [{'name': 'Durability', 'slug': 'durability', 'status': 'done'}]}
        def write(path, content):
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content)
        shared = SimpleNamespace(load_claims=lambda slug, errors: {'durability': doc},
            lib_find=lambda url: {'id': 'src:abc', 'url': url, 'text_path': str(body), 'sha256': gate.digest(text.encode())},
            source_id=lambda url: 'src:abc', atomic_write=write, run_dir=lambda slug: root)
        packet = gate.prepare(shared, manifest, root / 'attempt', 'all', 0)
        row = packet['claims'][0]
        response = {'schema': gate.SCHEMA, 'packet_sha256': packet['packet_sha256'], 'verdicts': [
            {**{k: row[k] for k in ('claim_id', 'claim_sha256', 'text')}, 'verdict': 'SUPPORTED',
             'rationale': 'The pinned evidence establishes the entire statement.',
             'evidence': [{'url': row['sources'][0], 'source_id': 'src:abc',
                          'snapshot_sha256': gate.digest(text.encode()), 'start': 15, 'end': len(text), 'quote': text[15:]}]}]}
        yield shared, manifest, doc, root / 'attempt', packet, response


def test_missing_snapshot_stays_unavailable_with_legacy_refetch_budget(pinned):
    shared, manifest, doc, root, _, _ = pinned
    url = doc["claims"][0]["sources"][0]
    shared.lib_find = lambda _: None
    shared.lib_snapshot = lambda *args, **kwargs: pytest.fail("gate attempted source acquisition")
    packet = gate.prepare(shared, manifest, root, sample="all", refetch_cap=15)
    assert packet["sources"][url]["available"] is False


def test_exact_unicode_span_and_deterministic_risk_coverage(pinned):
    *_, root, packet, response = pinned
    assert gate.validate(packet, response, root)['all_supported']
    rows = [{'claim_id': str(i), 'risk': ['numeric'] if i < 8 else []} for i in range(20)]
    selected = gate.select_claims(rows, 3, 'fixed')
    assert len(selected) == 11
    assert selected == gate.select_claims(rows, 3, 'fixed')
    assert len(gate.select_claims(rows, 0, 'fixed')) == 8
    for text in ('The default is enabled.', 'The limit is 64.', 'Use GET /v1/jobs.', 'Authentication requires a role.'):
        assert gate.risks({'text': text})


def test_supported_subset_does_not_establish_full_commissioned_scope(pinned):
    _, manifest, _, root, packet, response = pinned
    manifest['cohort_completion_assessment'] = {'ready_for_full_scope_export': False,
                                                'remaining_gap': 'A required method is not sourced.'}
    assert gate.validate(packet, response, root)['all_supported']
    with pytest.raises(ValueError, match='full commissioned scope'):
        gate.verify_completion_scope(manifest)
    manifest['cohort_completion_assessment']['ready_for_full_scope_export'] = True
    gate.verify_completion_scope(manifest)
    del manifest['cohort_completion_assessment']
    gate.verify_completion_scope(manifest)


def test_repaired_ordinary_claims_are_additional_to_existing_sample_and_risk_floor():
    rows = [{'claim_id': str(i), 'risk': ['numeric'] if i < 3 else []} for i in range(24)]
    before = gate.select_claims(rows, 4, 'fixed')
    required = next(row['claim_id'] for row in rows if row not in before)
    after = gate.select_claims(rows, 4, 'fixed', [required])
    assert {row['claim_id'] for row in before} < {row['claim_id'] for row in after}
    assert required in {row['claim_id'] for row in after}
    assert len(after) == 8
    with pytest.raises(ValueError, match='no longer canonical'):
        gate.select_claims(rows, 'all', 'fixed', ['retired-version'])
    with pytest.raises(ValueError, match='list of strings'):
        gate.select_claims(rows, 'all', 'fixed', 'wrong-type')


def test_current_green_sample_cannot_clear_an_unjudged_repaired_version(pinned):
    shared, manifest, doc, original, _packet, response = pinned
    doc['claims'].append({'text':'The directory entry remains after a failure.',
                          'confidence':'high', 'sources':['https://example.org/docs']})
    run = original.parent / 'run'
    root = run / 'gate/attempts/current'
    shutil.copytree(original, root)
    packet = gate.prepare(shared, manifest, root, 1, 0)
    assert packet['coverage']['selected_claims'] == 1
    selected = packet['claims'][0]
    response['packet_sha256'] = packet['packet_sha256']
    response['verdicts'][0].update({key:selected[key] for key in ('claim_id','claim_sha256','text')})
    (root / 'verdicts.json').write_text(json.dumps(response))
    shared.run_dir = lambda slug: run
    manifest['gate'] = {'schema':gate.SCHEMA, 'validated':True,
                        'attempt':'gate/attempts/current', 'packet_sha256':packet['packet_sha256']}
    all_ids = {row['claim_id'] for row in gate.claim_rows(manifest, {'durability':doc})}
    manifest['required_gate_claim_ids'] = list(all_ids - {selected['claim_id']})
    with pytest.raises(ValueError, match='lack current judgments'):
        gate.verify_current(shared, manifest)
    manifest['required_gate_claim_ids'] = [selected['claim_id']]
    assert gate.verify_current(shared, manifest)['required_claim_ids'] == [selected['claim_id']]


@pytest.mark.parametrize('mutation', ['missing', 'extra', 'duplicate', 'identity', 'hash', 'text', 'packet', 'quote', 'offset', 'source', 'snapshot', 'empty', 'rationale'])
def test_rejects_unbound_or_fabricated_judgments(pinned, mutation):
    *_, root, packet, response = pinned
    verdict = response['verdicts'][0]
    if mutation == 'missing': response['verdicts'] = []
    elif mutation in ('extra', 'duplicate'): response['verdicts'].append(copy.deepcopy(verdict))
    elif mutation == 'identity': verdict['claim_id'] = 'other'
    elif mutation == 'hash': verdict['claim_sha256'] = 'wrong'
    elif mutation == 'text': verdict['text'] += ' without a caveat'
    elif mutation == 'packet': response['packet_sha256'] = 'old'
    elif mutation == 'quote': verdict['evidence'][0]['quote'] = 'fabricated'
    elif mutation == 'offset': verdict['evidence'][0]['start'] = True
    elif mutation == 'source': verdict['evidence'][0]['url'] = 'https://other.example/'
    elif mutation == 'snapshot': verdict['evidence'][0]['snapshot_sha256'] = 'old'
    elif mutation == 'empty': verdict['evidence'] = []
    elif mutation == 'rationale': verdict['rationale'] = 'yes'
    with pytest.raises(ValueError): gate.validate(packet, response, root)


def test_duplicate_claims_and_mutated_snapshots_fail(pinned):
    _shared, manifest, doc, root, packet, response = pinned
    doc['claims'].append(copy.deepcopy(doc['claims'][0]))
    with pytest.raises(ValueError, match='duplicate'): gate.claim_rows(manifest, {'durability': doc})
    source = next(iter(packet['sources'].values()))
    (root / source['file']).write_text('changed')
    with pytest.raises(ValueError, match='snapshot changed'): gate.validate(packet, response, root)


def test_dissent_is_never_rewritten_as_support(pinned):
    *_, root, packet, response = pinned
    response['verdicts'][0]['verdict'] = 'CONTRADICTED'
    assert not gate.validate(packet, response, root)['all_supported']


@pytest.fixture
def publisher_evidence(tmp_path):
    def make(url='https://design-system.service.gov.uk/components/',
             label='GOV.UK', extra='', claim_text='GOV.UK recommends accessible components.'):
        substance = 'The design system recommends accessible components.'
        text = f'Publisher: {label}\n{extra}\n{substance}'
        (tmp_path / 'publisher.txt').write_text(text)
        start = text.index(substance)
        source = {'source_id': 'src:publisher', 'snapshot_sha256': gate.digest(text.encode()),
                  'available': True, 'file': 'publisher.txt'}
        packet = {'schema': gate.STRICT_SCHEMA, 'sources': {url: source}}
        claim = {'claim_id': 'publisher-claim', 'claim_sha256': gate.digest(claim_text),
                 'text': claim_text, 'sources': [url]}
        span = {**source, 'url': url, 'start': start, 'end': len(text),
                'quote': substance, 'extraction_status': 'complete'}
        judgment = {**{key: claim[key] for key in ('claim_id', 'claim_sha256', 'text')},
                    'verdict': 'SUPPORTED', 'rationale': 'The selected official paragraph supports the complete statement.',
                    'evidence': [span]}
        return packet, claim, judgment, tmp_path
    return make


@pytest.mark.parametrize('url', ['https://gov.uk/components/',
                                'https://design-system.service.gov.uk/components/'])
def test_official_publisher_identity_does_not_need_to_repeat_in_judge_excerpt(publisher_evidence, url):
    packet, claim, judgment, root = publisher_evidence(url=url)
    assert gate.validate_judgment(packet, claim, judgment, root) == 'SUPPORTED'
    # The authored all-claim integrity check remains stricter and unchanged.
    with pytest.raises(ValueError, match='GOV.UK'):
        gate.check_spans(packet, claim, judgment['evidence'], root, authored=True)


@pytest.mark.parametrize('url', ['https://gov.uk.example.com/components/',
                                'https://evilgov.uk/components/',
                                'https://example.org/components/',
                                'http://design-system.service.gov.uk/components/'])
def test_publisher_identity_requires_a_cited_official_https_host(publisher_evidence, url):
    packet, claim, judgment, root = publisher_evidence(url=url)
    with pytest.raises(ValueError, match='GOV.UK'):
        gate.validate_judgment(packet, claim, judgment, root)


def test_publisher_identity_requires_the_exact_label_in_immutable_body(publisher_evidence):
    packet, claim, judgment, root = publisher_evidence(label='Another publisher')
    with pytest.raises(ValueError, match='GOV.UK'):
        gate.validate_judgment(packet, claim, judgment, root)


def test_publisher_identity_cannot_borrow_an_uncited_or_unjudged_source(publisher_evidence):
    packet, claim, judgment, root = publisher_evidence()
    official = claim['sources'][0]
    other = 'https://example.org/components/'
    packet['sources'][other] = dict(packet['sources'][official])
    claim['sources'] = [other]
    with pytest.raises(ValueError, match='not bound'):
        gate.validate_judgment(packet, claim, judgment, root)
    claim['sources'].append(official)
    judgment['evidence'][0]['url'] = other
    with pytest.raises(ValueError, match='GOV.UK'):
        gate.validate_judgment(packet, claim, judgment, root)


@pytest.mark.parametrize('literal', ['`GOV.UK`', 'HTTP.OK', 'GOV.UK.field',
                                    'rowCount', '$user.name', 'v1.2.3', '0x1A', '64'])
def test_publisher_identity_never_waives_code_or_factual_literal_coverage(publisher_evidence, literal):
    packet, claim, judgment, root = publisher_evidence(
        extra=f'Technical context outside the selected paragraph: {literal.strip(chr(96))}',
        claim_text=f'GOV.UK recommends {literal} for accessible components.')
    with pytest.raises(ValueError, match='evidence omits claim identifiers or numbers'):
        gate.validate_judgment(packet, claim, judgment, root)


@pytest.mark.parametrize('mutation', ['snapshot', 'offset', 'omissions'])
def test_publisher_identity_preserves_snapshot_offset_and_extraction_guards(publisher_evidence, mutation):
    packet, claim, judgment, root = publisher_evidence()
    if mutation == 'snapshot':
        judgment['evidence'][0]['snapshot_sha256'] = 'wrong'
    elif mutation == 'offset':
        judgment['evidence'][0]['start'] = True
    else:
        packet, claim, judgment, root = publisher_evidence(extra='[truncated]')
    with pytest.raises(ValueError):
        gate.validate_judgment(packet, claim, judgment, root)


@pytest.mark.parametrize('verdict', ['SUPPORTED', 'NOT-IN-SOURCE', 'CONTRADICTED', 'UNVERIFIED'])
def test_packet_source_cannot_be_borrowed_from_another_claim(pinned, verdict):
    *_, root, packet, response = pinned
    original_url = response['verdicts'][0]['evidence'][0]['url']
    other_url = 'https://example.org/another-claims-source'
    packet['sources'][other_url] = {**packet['sources'][original_url], 'url': other_url}
    packet['packet_sha256'] = gate.digest({key: value for key, value in packet.items() if key != 'packet_sha256'})
    response['packet_sha256'] = packet['packet_sha256']
    judgment = response['verdicts'][0]
    judgment['verdict'] = verdict
    judgment['evidence'][0]['url'] = other_url
    with pytest.raises(ValueError, match='not bound') as error:
        gate.validate(packet, response, root)
    assert judgment['claim_id'] in str(error.value)
    assert other_url in str(error.value)


def test_completion_rejects_changed_claims_and_selection(pinned):
    shared, manifest, doc, root, packet, response = pinned
    run = root.parent
    destination = run / 'gate/attempts/one'
    destination.parent.mkdir(parents=True)
    root.rename(destination)
    (destination / 'verdicts.json').write_text(json.dumps(response))
    shared.run_dir = lambda slug: run
    manifest['gate'] = {**gate.validate(packet, response, destination), 'attempt': 'gate/attempts/one'}
    assert gate.verify_current(shared, manifest)['all_supported']
    doc['claims'][0]['text'] += ' corrected'
    with pytest.raises(ValueError, match='claims changed'): gate.verify_current(shared, manifest)
    doc['claims'][0]['text'] = packet['claims'][0]['text']
    manifest['depth'] = 'quick'
    with pytest.raises(ValueError, match='selection or depth'): gate.verify_current(shared, manifest)
    manifest['gate']['is_error'] = True
    with pytest.raises(ValueError, match='validated'): gate.verify_current(shared, manifest)


def test_editorial_title_requires_an_explicit_recorded_slug_binding(pinned):
    _shared, manifest, doc, *_rest = pinned
    doc['concept'] = 'Editorial title'
    with pytest.raises(ValueError, match='canonical claims'): gate.claim_rows(manifest, {'durability': doc})
    doc['slug'] = 'durability'
    assert gate.claim_rows(manifest, {'durability': doc})[0]['concept'] == 'Durability'


def test_all_auxiliary_prose_is_mandatory_even_without_claim_sampling(pinned):
    shared, manifest, doc, root, *_ = pinned
    doc.update(summary='An unsupported inference survives in the summary.',
               sources=[{'url': 'https://example.org/docs'}],
               disagreements=[{'text': 'The source establishes a different limit.', 'sources': ['https://example.org/docs']}],
               open_questions=['Which workload should be tested next?'])
    packet = gate.prepare(shared, manifest, root, 0, 0)
    assert {r['assertion_kind'] for r in packet['claims']} == {'summary', 'disagreement', 'open_question'}
    assert packet['claims'][0]['text'] == doc['summary']
    assert all(r['sources'] == ['https://example.org/docs'] for r in packet['claims'])
    manifest['gate_contract_version'] = 2
    legacy = gate.prepare(shared, manifest, root, 'all', 0)
    assert legacy['schema'] == gate.LEGACY_SCHEMA
    assert len(legacy['claims']) == 1


def test_no_assertion_verdict_cannot_bypass_a_structured_claim(pinned):
    *_, root, packet, response = pinned
    response['verdicts'][0].update(verdict=gate.NO_ASSERTION, evidence=[])
    with pytest.raises(ValueError, match='invalid verdict'):
        gate.validate(packet, response, root)
    packet['claims'][0]['assertion_kind'] = 'open_question'
    packet['packet_sha256'] = gate.digest({k: v for k, v in packet.items() if k != 'packet_sha256'})
    response['packet_sha256'] = packet['packet_sha256']
    assert gate.validate(packet, response, root)['all_supported']


def test_legacy_gate_receipts_remain_readable(pinned):
    *_, root, packet, response = pinned
    packet['schema'] = gate.LEGACY_SCHEMA
    packet['packet_sha256'] = gate.digest({k: v for k, v in packet.items() if k != 'packet_sha256'})
    response.update(schema=gate.LEGACY_SCHEMA, packet_sha256=packet['packet_sha256'])
    assert gate.validate(packet, response, root)['all_supported']


def test_canonical_judgments_come_from_the_verified_attempt_not_the_run_copy(pinned):
    shared, manifest, _doc, root, packet, response = pinned
    run = root.parent
    destination = run / 'gate/attempts/one'
    destination.parent.mkdir(parents=True)
    root.rename(destination)
    (destination / 'verdicts.json').write_text(json.dumps(response))
    shared.run_dir = lambda slug: run
    manifest['gate'] = {**gate.validate(packet, response, destination), 'attempt': 'gate/attempts/one'}
    forged = copy.deepcopy(response)
    forged['verdicts'][0]['evidence'][0]['evidence_id'] = 'ev:forged-projection'
    (run / 'gate.json').write_text(json.dumps(forged))
    report, judgments = gate.verify_current(shared, manifest, with_verdicts=True)
    assert report['all_supported']
    assert judgments[0]['evidence'][0]['evidence_id'] != 'ev:forged-projection'
    assert judgments[0]['evidence'][0]['quote'] == packet['claims'][0]['text']


def test_brief_requires_collective_whole_claim_support_without_invented_relationships():
    text = gate.brief({'schema': gate.STRICT_SCHEMA, 'packet_sha256': 'fixture'}, Path('/tmp/gate-fixture'))
    assert 'collectively establish the entire claim' in text
    assert 'every factual\nclause, asserted relationship' in text
    assert 'Separate keyword\nmatches do not establish a relationship' in text
    assert 'Do not invent causal links, temporal joins or guarantees' in text
    assert 'For every schema, return only claims whose IDs are absent from reused_verdicts' in text
