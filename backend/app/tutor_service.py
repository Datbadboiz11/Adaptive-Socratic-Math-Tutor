"""Durable preparation outside business transaction; atomic evidence + result commit."""
import hashlib
import os
from datetime import datetime, timedelta, timezone
from uuid import uuid4
from psycopg.types.json import Jsonb
from app.contracts import MAX_HINT_LEVEL
from app.db import connect
from app.manage import digest
from app.member2_runtime import ASSESSMENT_MODE, approved_demo_problem, demo_topic_ids
from app import knowledge, progress, tutor, teaching_runtime


def context(c, row):
    op=c.execute('''SELECT o.*,p.private_payload,p.public_payload,p.family_id,p.source_group,
        p.topic_id,p.primary_skill_id,p.review_status,p.content_hash FROM opportunities o
        JOIN problems p USING(problem_id,content_version) WHERE opportunity_id=%s''', (row['current_opportunity_id'],)).fetchone()
    if row['topic_id'] in demo_topic_ids():
        from app.sessions import ApiError
        item = approved_demo_problem(op)
        if item is None or op['target_skill_id'] != item.public['primary_skill_id']:
            raise ApiError(409, 'content_not_ready', 'Bài này hiện không có bộ chấm khả dụng.')
        op['private_payload'] = item.private
        if row['rag_mode'] == 'full':
            withdrawal = c.execute('''SELECT 1 FROM kb_withdrawals
                WHERE namespace='runtime' AND concept_id=%s AND pack_version=%s''',
                (item.approved_teaching['concept_id'], item.approved_teaching['pack_version'])).fetchone()
            if not withdrawal:
                op['private_payload'] = {**item.private, '_approved_teaching': item.approved_teaching}
    observed=c.execute('SELECT 1 FROM observations WHERE opportunity_id=%s AND skill_id=%s',
                       (op['opportunity_id'],op['target_skill_id'])).fetchone() is not None
    near=c.execute('''SELECT 1 FROM opportunities o JOIN problems p USING(problem_id,content_version)
        WHERE o.session_id=%s AND o.opportunity_id<>%s AND (o.assistance_received OR o.assistance_level>0)
        AND (p.family_id=%s OR p.source_group=%s) LIMIT 1''',
        (row['session_id'],op['opportunity_id'],op['family_id'],op['source_group'])).fetchone() is not None
    earlier=c.execute('''SELECT 1 FROM opportunities WHERE student_id=%s AND problem_id=%s
        AND (created_at,opportunity_id)<(%s,%s) LIMIT 1''',
        (row['student_id'],op['problem_id'],op['created_at'],op['opportunity_id'])).fetchone()
    prior_evidence=c.execute('''SELECT 1 FROM observations e JOIN opportunities o USING(opportunity_id)
        WHERE e.student_id=%s AND o.problem_id=%s AND o.opportunity_id<>%s LIMIT 1''',
        (row['student_id'],op['problem_id'],op['opportunity_id'])).fetchone()
    if earlier or prior_evidence: op['relation']='repeat'
    # A parse failure or a mathematically unverified draft is not a completed
    # attempt.  Count only verified submissions here so a learner can clarify
    # their work and still make their first independent, evidence-eligible try.
    prior_verified_attempt=c.execute('''SELECT 1 FROM turns
        WHERE session_id=%s AND opportunity_id=%s AND action='submit'
          AND assessment->>'assessment_status' IN ('verified_correct','verified_incorrect')
        LIMIT 1''',(row['session_id'],op['opportunity_id'])).fetchone()
    op['is_first_attempt']=prior_verified_attempt is None
    example_near=c.execute('''SELECT 1 FROM teaching_deliveries d JOIN turns t USING(turn_id)
        WHERE t.session_id=%s AND (d.family_id=%s OR d.source_group=%s OR %s=ANY(d.lineage_ids)) LIMIT 1''',
        (row['session_id'],op['family_id'],op['source_group'],op['source_group'])).fetchone()
    near=near or bool(example_near)
    if example_near and op['relation']!='repeat': op['relation']='near_practice'
    return op,observed,near


def agent_context(c, row, op, body, student):
    """What the Member 3 Agent needs beyond the problem (``agent_runtime``): identities, the problems already
    given in this session, the stored mastery of every skill and the BKT parameters ``persist_evidence`` uses."""
    used=c.execute('SELECT DISTINCT problem_id FROM opportunities WHERE session_id=%s',(row['session_id'],)).fetchall()
    known=c.execute('SELECT skill_id,mastery,evidence_count,parameter_version FROM knowledge_states WHERE student_id=%s',
                    (student,)).fetchall()
    parameters={}
    for validator,version in (('g2-v1',knowledge.VIETNAMESE_INIT_VERSION),('default',None)):
        try:
            found=progress.parameters_for(c,op['target_skill_id'],version)
        except ValueError:
            continue
        parameters[validator]={k:found[k] for k in ('parameter_version','prior','learn','guess','slip','forget') if k in found}
    context = {'session_id':str(row['session_id']),'student_id':student,'request_id':str(body.request_id),
            'opportunity_id':str(op['opportunity_id']),'relation':op['relation'],
            'assistance_level':op['assistance_level'],
            'session_problem_ids':[u['problem_id'] for u in used],
            'masteries':[dict(k) for k in known],'parameters':parameters}
    if op['assistance_level'] == MAX_HINT_LEVEL and body.action == 'submit':
        examples = c.execute('''SELECT d.family_id,d.source_group,d.lineage_ids FROM teaching_deliveries d
            JOIN turns t USING(turn_id) WHERE t.session_id=%s AND d.kind='example' ''',
            (row['session_id'],)).fetchall()
        shown_families = {example['family_id'] for example in examples}
        shown_sources = {source for example in examples for source in [example['source_group'], *example['lineage_ids']]}
        problems = c.execute('''SELECT DISTINCT ON (problem_id) problem_id,family_id,source_group FROM problems
            WHERE topic_id=ANY(%s) ORDER BY problem_id,content_version DESC''', ([row['topic_id'], *demo_topic_ids()],)).fetchall()
        context['example_problem_ids'] = [p['problem_id'] for p in problems
            if p['family_id'] in shown_families or p['source_group'] in shown_sources]
    return context


def persist_evidence(c, row, op, turn_id, a, allowed):
    if not allowed['eligible']: return None
    parameter_version = (knowledge.VIETNAMESE_INIT_VERSION
                         if a.get('validator_version') == 'g2-v1' else None)
    params=progress.parameters_for(c,op['target_skill_id'],parameter_version)
    version=params['parameter_version']
    # Serialize mastery across DIFFERENT sessions for one student/skill as well.
    c.execute('''INSERT INTO knowledge_states(student_id,skill_id,mastery,evidence_count,parameter_version)
        VALUES (%s,%s,%s,0,%s) ON CONFLICT DO NOTHING''',
        (row['student_id'],op['target_skill_id'],params['prior'],version))
    before=c.execute('SELECT * FROM knowledge_states WHERE student_id=%s AND skill_id=%s FOR UPDATE',
                     (row['student_id'],op['target_skill_id'])).fetchone()
    if before['parameter_version']!=version:
        progress.replay_skill_mastery(c,row['student_id'],op['target_skill_id'],version)
        before=c.execute('SELECT * FROM knowledge_states WHERE student_id=%s AND skill_id=%s FOR UPDATE',
                         (row['student_id'],op['target_skill_id'])).fetchone()
        if before['parameter_version']!=version:
            raise ValueError('Parameter version migration required')
    correct=a['assessment_status']=='verified_correct'
    values=knowledge.update(before['mastery'],correct,params)
    oid=uuid4(); count=before['evidence_count']+1
    c.execute('''INSERT INTO observations(observation_id,student_id,opportunity_id,skill_id,turn_id,correct,
        prediction_before,mastery_before,mastery_after,parameter_version,protocol_version)
        VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,'g2-v1')''',
        (oid,row['student_id'],op['opportunity_id'],op['target_skill_id'],turn_id,correct,
         values['prediction_before'],values['mastery_before'],values['mastery_after'],version))
    c.execute('INSERT INTO mastery_history(observation_id,state_before,state_after) VALUES (%s,%s,%s)',
        (oid,Jsonb({'mastery':before['mastery'],'evidence_count':before['evidence_count'],'parameter_version':version}),
         Jsonb({'mastery':values['mastery_after'],'evidence_count':count,'parameter_version':version})))
    synced=progress.sync_knowledge_progress(
        c,row['student_id'],op['target_skill_id'],correct=correct,params=params,
        observation_id=oid,mastery_before=values['mastery_before'],mastery_after=values['mastery_after'],
        parameter_version=version)
    return {'observation_id':str(oid),**values,'evidence_count':synced['evidence_count'],
            'parameter_version':version}


def process(session_id, body, student):
    from app import sessions as service
    scope=f'{session_id}/turns'; key=(student,session_id,body.request_id); payload_hash=digest(body.model_dump(mode='json'))
    lease=uuid4(); prepared=None
    # A short claim prevents parallel model calls. Business state is unchanged here.
    with connect() as c:
        request_lock=int.from_bytes(hashlib.sha256(f'{student}:{scope}:{body.request_id}'.encode()).digest()[:8],'big',signed=True)
        c.execute("SET LOCAL lock_timeout = '5s'")
        c.execute('SELECT pg_advisory_xact_lock(%s)',(request_lock,))
        cached=c.execute('SELECT payload_hash,response FROM requests WHERE student_id=%s AND scope=%s AND request_id=%s',
                         (student,scope,body.request_id)).fetchone()
        if cached:
            if cached['payload_hash']!=payload_hash: raise service.ApiError(409,'idempotency_conflict','Request ID đã được dùng với nội dung khác.')
            return cached['response']
        row=service.locked(c,session_id,student,body)
        if row['status']!='active': raise service.ApiError(409,'session_paused','Tiếp tục phiên trước khi gửi bài.')
        if row['current_opportunity_id']!=body.opportunity_id: raise service.ApiError(409,'opportunity_conflict','Bài hiện tại đã thay đổi.')
        c.execute('''INSERT INTO turn_jobs VALUES (%s,%s,%s,%s,'preparing',%s,%s,NULL) ON CONFLICT DO NOTHING''',
                  (*key,payload_hash,lease,datetime.now(timezone.utc)+timedelta(seconds=45)))
        job=c.execute('SELECT * FROM turn_jobs WHERE student_id=%s AND session_id=%s AND request_id=%s FOR UPDATE',key).fetchone()
        if job['payload_hash']!=payload_hash: raise service.ApiError(409,'idempotency_conflict','Request ID đã được dùng với nội dung khác.')
        if job['status'] in ('ready','committed'): prepared=job['prepared']
        elif job['lease_id']!=lease:
            if job['lease_until']>datetime.now(timezone.utc):
                raise service.ApiError(503,'turn_in_progress','Lượt này đang được xử lý. Giữ nội dung và thử lại cùng yêu cầu.',True)
            c.execute('UPDATE turn_jobs SET lease_id=%s,lease_until=%s WHERE student_id=%s AND session_id=%s AND request_id=%s',
                      (lease,datetime.now(timezone.utc)+timedelta(seconds=45),*key))
        op,observed,near=context(c,row)
        used=c.execute('SELECT count(*) n FROM turn_jobs WHERE session_id=%s',(session_id,)).fetchone()['n']
        limit=min(20,max(0,int(os.getenv('LLM_MAX_CALLS_PER_SESSION','8'))))
        state={'problem':op['private_payload'],'opportunity':{
            k:op[k] for k in ('target_skill_id','assistance_level','assistance_received','is_first_attempt','relation','no_progress_count','best_progress')},
            'observed':observed,'near':near,'action':body.action,'steps':body.steps,'llm_allowed':used<=limit,
            'teaching':teaching_runtime.trusted_context(row,op),'agent_context':agent_context(c,row,op,body,student)}
    thread=f'{session_id}:{body.request_id}'
    if prepared is None:
        try:
            prepared=tutor.run_graph(state,thread)
        except Exception as error:
            service.log.error('pipeline failure session=%s request=%s type=%s',session_id,body.request_id,type(error).__name__)
            with connect() as c:
                c.execute('UPDATE turn_jobs SET lease_until=now() WHERE student_id=%s AND session_id=%s AND request_id=%s AND lease_id=%s',(*key,lease))
            raise service.ApiError(503,'pipeline_unavailable','Lượt xử lý bị gián đoạn. Bài làm được giữ; hãy thử lại cùng yêu cầu.',True) from None
        with connect() as c:
            updated=c.execute('''UPDATE turn_jobs SET status='ready',prepared=%s
                WHERE student_id=%s AND session_id=%s AND request_id=%s AND lease_id=%s RETURNING request_id''',
                (Jsonb(prepared),*key,lease)).fetchone()
            if not updated: raise service.ApiError(503,'turn_in_progress','Lượt đang được khôi phục. Hãy thử lại cùng yêu cầu.',True)

    def operation(c):
        row=service.locked(c,session_id,student,body)
        if row['status']!='active' or row['current_opportunity_id']!=body.opportunity_id:
            raise service.ApiError(409,'state_conflict','Trạng thái đã thay đổi trong khi xử lý. Tải lại phiên rồi gửi lại thao tác.',True)
        # Global skill lock also makes repeat/evidence checks across sessions consistent.
        lock_id=int.from_bytes(hashlib.sha256(f'knowledge:{student}:{state["opportunity"]["target_skill_id"]}'.encode()).digest()[:8],'big',signed=True)
        c.execute('SELECT pg_advisory_xact_lock(%s)',(lock_id,))
        op,observed,near=context(c,row)
        a=prepared['validation']['assessment']; policy=prepared['policy']; response=prepared['response']
        if not teaching_runtime.delivery_still_authorized(c,prepared):
            raise service.ApiError(409,'teaching_content_changed','Nội dung hỗ trợ vừa thay đổi. Bài làm vẫn được giữ; hãy gửi một yêu cầu mới.')
        g2_steps = a.get('validator_version') == 'g2-v1'
        final_answer = (op['private_payload'].get('assessment_mode') == ASSESSMENT_MODE
                        and not g2_steps)
        allowed = tutor.outcome_eligibility(op['private_payload'], a, op, observed, near)
        turn_id=uuid4()
        pipeline={'pipeline_version':tutor.PIPELINE_VERSION,
            'parameter_version':(knowledge.VIETNAMESE_INIT_VERSION if g2_steps else
                                 (None if final_answer else knowledge.VERSION)),
            'protocol_version':'g2-v1' if g2_steps else ('final-answer-demo-v1' if final_answer else 'g2-v1'),
            'evidence_scope':'solution_steps' if g2_steps else 'final_answer',
            'validation':prepared['validation'],'eligibility':allowed,'policy':{k:v for k,v in policy.items() if k!='candidates'},
            'checkpoint_thread':thread,'nodes':['validate','eligibility','policy','retrieve','respond','guard','commit'],
            'retrieval':prepared.get('retrieval',{})}
        c.execute('''INSERT INTO turns(turn_id,session_id,opportunity_id,request_id,action,steps,assessment,response,pipeline)
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)''',
            (turn_id,session_id,body.opportunity_id,body.request_id,body.action,Jsonb(body.steps),Jsonb(a),Jsonb(response),Jsonb(pipeline)))
        evidence=persist_evidence(c,row,op,turn_id,a,allowed)
        # Outcome records the FIRST correct completion, not a later supported retry.
        outcome=('assisted_correct' if op['assistance_received'] or op['assistance_level'] else 'independent_correct') if a['assessment_status']=='verified_correct' else None
        if outcome=='assisted_correct' and op.get('outcome') is None:
            progress.sync_knowledge_progress(c,row['student_id'],op['target_skill_id'],
                                             correct=True,assisted=True)
        # Delivery and the assistance flag commit atomically with the result. Retrieval alone is not delivery.
        if response.get('content_refs'):
            for chunk in teaching_runtime.selected_chunks(prepared):
                c.execute('''INSERT INTO teaching_deliveries VALUES (%s,%s,%s,%s,%s,%s,%s,%s)''',
                    (turn_id,chunk['content_id'],chunk['content_version'],prepared['retrieval']['snapshot_id'],
                     chunk['kind'],chunk['family_id'],chunk['source_group'],chunk['lineage_ids']))
        c.execute('''UPDATE opportunities SET draft=%s,assistance_level=%s,assistance_received=assistance_received OR %s,
            no_progress_count=%s,best_progress=%s,
            outcome=COALESCE(outcome,%s),relation=%s WHERE opportunity_id=%s''',
            ('\n'.join(body.steps) if body.action=='submit' else op['draft'],response['hint_level'],response.get('counts_as_assistance',False),policy['no_progress_count'],
             policy['best_progress'],outcome,op['relation'],body.opportunity_id))
        c.execute('INSERT INTO decisions(decision_id,turn_id,action,reason,pipeline_version) VALUES (%s,%s,%s,%s,%s)',
                  (uuid4(),turn_id,policy['action'],a['reason_code'],tutor.PIPELINE_VERSION))
        c.execute("UPDATE turn_jobs SET status='committed' WHERE student_id=%s AND session_id=%s AND request_id=%s",key)
        updated=service.advance(c,row)
        service.log.info('tutor turn=%s session=%s opportunity=%s request=%s assessment=%s eligibility=%s source=%s',
                         turn_id,session_id,body.opportunity_id,body.request_id,a['assessment_status'],allowed['reason'],response['response_source'])
        return {'session':service.view(c,updated),'assessment':a,'eligibility':allowed,'observation':evidence,
                'message':response['message'],'response_source':response['response_source'],'tutor':response}
    return service.mutation(student,scope,body,operation)
