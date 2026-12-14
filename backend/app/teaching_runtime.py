"""Server-owned KB context and conservative, grounded response assembly (no API calls)."""
import os
from uuid import uuid4

from app.contracts import MAX_HINT_LEVEL
from app.curriculum import CurriculumRegistry
from app.db import connect
from app.kb_contracts import KBChunk,KBRequest,KBScope
from app.kb_sync import active_snapshot,namespace_lock
from app.member2_contracts import RetrievalQuery
from app.retrieval import KBRetriever

VERSION = 'grounded-delivery-1.1.0'


def session_configuration(connection,canonical):
    mode = os.getenv('TUTOR_RAG_MODE','full').lower()
    if mode not in ('full','no_rag'):
        raise ValueError('TUTOR_RAG_MODE must be full or no_rag')
    # A proposed legacy mapping is not permission to import canonical KB content.
    if not canonical or mode=='no_rag':
        return 'no_rag',None
    return mode,active_snapshot(connection,'runtime')


def trusted_context(row,op):
    return {'mode':row['rag_mode'],'snapshot_id':row['kb_snapshot_id'],
            'session_id':str(row['session_id']),'opportunity_id':str(op['opportunity_id']),
            'problem_id':op['problem_id'],'concept_id':op['public_payload']['concept_id'],
            'skill_id':op['target_skill_id'],'family_id':op['family_id'],'source_group':op['source_group'],
            'difficulty':op['public_payload']['difficulty'],'content_version':op['content_version']}


def withdrawn_pack(trusted):
    """Return True/False for the active withdrawal ledger, or None if unavailable."""
    try:
        with connect() as connection:
            row = connection.execute('''SELECT 1 FROM kb_withdrawals WHERE namespace='runtime'
                AND concept_id=%s AND pack_version=%s''',
                (trusted['concept_id'], trusted['content_version'])).fetchone()
        return bool(row)
    except Exception:
        return None


def requires_worked_example(policy):
    return policy['action'] == 'explanation' and (policy.get('agent') or {}).get('hint_level') == MAX_HINT_LEVEL


def _reference(chunk):
    return {'content_id':chunk.content_id,'content_version':chunk.content_version}


def _retrieve(trusted, snapshot, purpose, level, receipt):
    content_id = None if purpose=='example' else trusted['concept_id'] + (
        '-explanation' if purpose=='explanation' else f'-hint-{level}')
    try:
        with connect() as connection:
            row = connection.execute('''SELECT r.payload, ch.content_version FROM kb_snapshots s JOIN kb_registry_versions r
                ON r.namespace=s.namespace AND r.registry_version=s.registry_version
                LEFT JOIN LATERAL (
                    SELECT ch.content_version FROM kb_snapshot_members m JOIN kb_chunks ch
                        USING(namespace,content_id,content_version)
                    WHERE m.namespace=s.namespace AND m.snapshot_id=s.snapshot_id
                        AND ch.content_id=%s AND ch.pack_version=%s
                    ORDER BY (ch.content_version=s.registry_version) DESC, ch.content_version DESC LIMIT 1
                ) ch ON true WHERE s.namespace='runtime' AND s.snapshot_id=%s''',
                (content_id, trusted['content_version'], snapshot)).fetchone()
        if not row:
            receipt['fallback_reason']='snapshot_unavailable'
            return None
        registry = CurriculumRegistry.model_validate(row['payload'])
        concept = next(c for c in registry.concepts if c.concept_id==trusted['concept_id'])
        scope = KBScope.from_registry(registry,namespace='runtime',session_id=trusted['session_id'],
            opportunity_id=trusted['opportunity_id'],allowed_targets=[{
                'concept_id':trusted['concept_id'],'skill_id':trusted['skill_id']}],
            allowed_hint_level=level,kb_snapshot_version=snapshot,active_problem_id=trusted['problem_id'],
            excluded_source_groups=[trusted['source_group']],excluded_family_ids=[trusted['family_id']],
            excluded_lineage_ids=[trusted['source_group'],trusted['family_id']],
            grade_levels=concept.alignment.grade_levels,difficulty=trusted['difficulty'])
        request = KBRequest(request_id=uuid4(),scope=scope,method='metadata' if purpose=='example' else 'direct',
            query=RetrievalQuery(query=f'{purpose} {concept.title}',concept_id=trusted['concept_id'],
                target_skill_id=trusted['skill_id'],purpose=purpose,top_k=3 if purpose=='example' else 1),
            direct_ref=None if purpose=='example' else {
                'content_id':content_id,'content_version':row.get('content_version') or trusted['content_version']})
        result = KBRetriever().retrieve(request)
        receipt.update(snapshot_id=snapshot,fallback_reason=result.fallback_reason,concept_title=concept.title)
        if 'retrieval_id' in receipt:
            receipt['example_retrieval_id'] = str(result.retrieval_id)
        else:
            receipt.update(retrieval_id=str(result.retrieval_id),method=result.method)
        # Never serve teaching content from a different approved source-pack revision.
        chunks = [chunk for chunk in result.chunks if chunk.provenance.pack_version==trusted['content_version']]
        receipt['retrieved_refs'].extend(_reference(chunk) for chunk in result.chunks)
        if not chunks:
            receipt['fallback_reason']=receipt['fallback_reason'] or 'pack_version_mismatch'
            withdrawal = withdrawn_pack(trusted)
            if withdrawal is True:
                receipt['fallback_reason']='withdrawn_pack_version'
            elif withdrawal is None:
                receipt['fallback_reason']='retrieval_unavailable'
            return None
        return chunks[0]
    except Exception as error:
        receipt['fallback_reason']='retrieval_unavailable'
        receipt['error_class']=type(error).__name__
        return None


def retrieve_context(state):
    """Use pinned direct lookups for hints/explanations and scoped metadata for examples."""
    trusted = state.get('teaching', {})
    policy = state['policy']
    mode = trusted.get('mode', 'no_rag')
    receipt = {'version':VERSION, 'mode':mode, 'retrieved_refs':[], 'generator_refs':[],
               'delivered_refs':[], 'fallback_reason':None}
    empty = {'retrieval':receipt, 'teaching_context':[], 'selected_chunks':[]}
    # No-RAG exits before reading a snapshot, registry, content cache or model.
    if mode != 'full':
        return empty
    levels = {'hint':(policy.get('agent') or {}).get('hint_level', policy.get('hint_level', 0)),
              'explanation':0, 'example':3}
    purpose = {'hint':'hint', 'explanation':'explanation', 'different_example':'example'}.get(policy['action'])
    if not purpose or (purpose == 'hint' and not 1 <= levels[purpose] <= 3):
        return empty
    withdrawal = withdrawn_pack(trusted)
    if withdrawal is not False:
        receipt['fallback_reason'] = 'withdrawn_pack_version' if withdrawal else 'retrieval_unavailable'
        return empty
    snapshot = trusted.get('snapshot_id')
    if not snapshot:
        receipt['fallback_reason'] = 'snapshot_unavailable'
        return empty
    purposes = (purpose, 'example') if requires_worked_example(policy) else (purpose,)
    selected = []
    for kind in purposes:
        chunk = _retrieve(trusted, snapshot, kind, levels[kind], receipt)
        if chunk is None:
            return empty
        selected.append(chunk)
    receipt['generator_refs'] = [_reference(chunk) for chunk in selected]
    return {'retrieval':receipt, 'teaching_context':[chunk.for_generator() for chunk in selected],
            'selected_chunks':[chunk.model_dump(mode='json') for chunk in selected]}


def selected_chunks(state):
    if 'selected_chunks' in state:
        return state['selected_chunks']
    # Prepared turns and LangGraph checkpoints from before level 4 used a single chunk.
    chunk = state.get('selected_chunk')
    return [chunk] if chunk else []


def grounded_candidate(state):
    context = state.get('teaching_context',[])
    if requires_worked_example(state['policy']):
        if [item['kind'] for item in context] != ['explanation', 'example']:
            return None
        explanation, example = context
        message = (f"{explanation['text']}\n\nVí dụ khác\n{example['text']}"
                   "\n\nEm thử tự áp dụng cách này vào bài đang làm nhé.")
        return {'message':message,'response_source':'reviewed_kb'}
    if context:
        return {'message':context[0]['text'],'response_source':'reviewed_kb'}
    return None


def validate_grounded_candidate(state,candidate):
    if state.get('retrieval',{}).get('mode') != 'full':
        return False
    chunks = [KBChunk.model_validate(chunk) for chunk in selected_chunks(state)]
    expected_count = 2 if requires_worked_example(state['policy']) else 1
    return (len(chunks) == expected_count and candidate==grounded_candidate(state)
            and state.get('teaching_context') == [chunk.for_generator() for chunk in chunks])


def delivery_receipts(state):
    title = state.get('retrieval',{}).get('concept_title','Kiến thức liên quan')
    chunks = [KBChunk.model_validate(chunk) for chunk in selected_chunks(state)]
    if len(chunks) == 1:
        return [{**_reference(chunks[0]), 'kind':chunks[0].kind, 'title':title}]
    labels = {'explanation':'Giải thích', 'example':'Ví dụ khác'}
    return [{**_reference(chunk), 'kind':chunk.kind, 'title':f'{labels[chunk.kind]} · {title}'} for chunk in chunks]


def delivery_still_authorized(connection,prepared):
    fallback = prepared.get('pack_fallback')
    if fallback:
        namespace_lock(connection,'runtime')
        row=connection.execute('''SELECT 1 FROM kb_withdrawals WHERE namespace='runtime'
            AND concept_id=%s AND pack_version=%s''',
            (fallback['concept_id'],fallback['pack_version'])).fetchone()
        return not bool(row)
    if not prepared['response'].get('content_refs'):
        return True
    # Serialize the final delivery check with a concurrent approval withdrawal.
    namespace_lock(connection,'runtime')
    chunks = [KBChunk.model_validate(chunk) for chunk in selected_chunks(prepared)]
    refs = [{key: ref[key] for key in ('content_id', 'content_version')}
            for ref in prepared['response']['content_refs']]
    if [_reference(chunk) for chunk in chunks] != refs:
        return False
    for chunk in chunks:
        row=connection.execute('''SELECT ch.content_hash FROM kb_snapshot_members m
            JOIN kb_chunks ch USING(namespace,content_id,content_version)
            WHERE m.namespace='runtime' AND m.snapshot_id=%s AND m.content_id=%s AND m.content_version=%s
            AND NOT EXISTS (SELECT 1 FROM kb_withdrawals w WHERE w.namespace=ch.namespace
                AND w.concept_id=ch.concept_id AND w.pack_version=ch.pack_version)''',
            (prepared['retrieval']['snapshot_id'],chunk.content_id,chunk.content_version)).fetchone()
        if not row or row['content_hash'] != chunk.content_hash:
            return False
    return True
