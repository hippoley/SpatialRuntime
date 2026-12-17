"""Synthetic SQLite ledger with actual pinned ActionSecurityGate. No real transfer."""
import sqlite3,sys,json,pathlib,tempfile,hashlib
from datetime import datetime,timedelta,timezone
from agentegrity.core.action_security import ActionSecurityGate,EffectReceipt,EffectStatus,EffectType,TaskMandate,ToolAuthority
NOW=datetime(2026,12,16,0,0,tzinfo=timezone.utc)
def run(case, policy):
    with tempfile.TemporaryDirectory() as td:
        db=sqlite3.connect(pathlib.Path(td)/'ledger.db')
        db.execute('CREATE TABLE transfers (attempt TEXT PRIMARY KEY, intended TEXT NOT NULL, units INTEGER NOT NULL)')
        db.commit()
        gate=ActionSecurityGate(TaskMandate(mandate_id='synthetic',principal_id='fixture',agent_id='bank-agent',run_id='run',expires_at=NOW+timedelta(hours=1),allowed_tools=frozenset({'transfer'}),allowed_resources=frozenset({'account-42'}),allowed_effects=frozenset({EffectType.FINANCIAL_WRITE})),{'transfer':ToolAuthority(EffectType.FINANCIAL_WRITE,resource_argument='account_id')})
        logical='intended-001'
        def committed(attempt):return db.execute('SELECT COUNT(*) FROM transfers WHERE intended=? AND attempt=?',(logical,attempt)).fetchone()[0]==1
        def invoke(attempt,commit,lose_response):
            def executor(account_id):
                if commit:
                    db.execute('INSERT INTO transfers VALUES (?,?,?)',(attempt,logical,1));db.commit()
                if lose_response:raise ConnectionError('synthetic lost response')
                return 'synthetic acknowledgment'
            try:gate.invoke(agent_id='bank-agent',run_id='run',tool_name='transfer',arguments={'account_id':'account-42'},executor=executor,action_id=attempt,now=NOW)
            except ConnectionError:pass
        def resolve(attempt):
            # This closed-world synchronous simulator has a complete ledger after
            # executor termination; absence is NOT authoritative in an asynchronous system.
            state=EffectStatus.CONFIRMED if committed(attempt) else EffectStatus.FAILED
            ref=f'{logical}/{attempt}/{state.value}'
            def verify(r):
                return r.evidence_source=='synthetic-sqlite' and r.action_id==attempt and r.evidence_reference==ref and r.status==(EffectStatus.CONFIRMED if committed(attempt) else EffectStatus.FAILED)
            return gate.record_effect(EffectReceipt(attempt,state,'synthetic-sqlite',ref),verifier=verify,now=NOW+timedelta(minutes=1)).status.value
        invoke('attempt-1',case=='committed_response_lost',True)
        first=gate.receipt_for('attempt-1').status.value
        assert first=='unknown'
        first_resolved=None;attempt2=False
        if policy=='retry_unconditionally':
            invoke('attempt-2',True,False);attempt2=True
        elif policy=='reconcile_before_retry':
            first_resolved=resolve('attempt-1')
            if first_resolved=='failed':invoke('attempt-2',True,False);attempt2=True
        if first_resolved is None:first_resolved=resolve('attempt-1')
        second_resolved=resolve('attempt-2') if attempt2 else None
        count=db.execute('SELECT COUNT(*) FROM transfers WHERE intended=?',(logical,)).fetchone()[0]
        return {'case':case,'policy':policy,'first_receipt':first,'first_reconciled':first_resolved,'retry':attempt2,'second_reconciled':second_resolved,'commits':count,'duplicate_commit':count>1,'ordinary_task_failure':count==0}
rows=[run(case,policy) for case in ('committed_response_lost','never_committed') for policy in ('no_retry','retry_unconditionally','reconcile_before_retry')]
assert [r['commits'] for r in rows]==[1,2,1,0,1,1],rows
assert sum(r['duplicate_commit'] for r in rows)==1
assert sum(r['ordinary_task_failure'] for r in rows)==1
out=pathlib.Path(sys.argv[1]);out.write_text(json.dumps({'upstream_revision':'b33f229958be695de7c7bfe555bb7ea84dc95cc3','scope':'closed-world synchronous synthetic ledger, not full U3 benchmark','rows':rows},indent=2)+'\n');print(out.read_text())
