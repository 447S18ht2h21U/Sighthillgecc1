import './AccountingConfirmation6265A.css';
import {CustomerLedgerWorkspace8130} from './CustomerLedgerWorkspace8130';
import {WeeklyOverhead8135} from './WeeklyOverhead8135';
import {ProjectExpenseReconciliation8136} from './ProjectExpenseReconciliation8136';
import {useEffect,useState} from 'react';
import {ActionConfirmation6191} from './ActionConfirmation6191';

type API=<T>(
  path:string,method?:string,data?:unknown
)=>Promise<T>;

type Account={
  code:string;
  name:string;
  classification:string;
  statement_group:string;
  normal_balance:string;
  control_account:boolean;
  posting_enabled:boolean;
};

type Line={
  account_code:string;
  debit:string;
  credit:string;
  description:string;
};

type Journal={
  journal_id:string;
  display_reference?:string;
  display_context?:{
    title:string;
    customer_name:string|null;
    project_code:string|null;
    next_step:string;
  };
  journal_digest:string;
  accounting_date:string;
  source_reference:string;
  evidence_reference:string;
  description:string;
  preparer_role:string;
  prepared_at:string;
  total_debits:string;
  total_credits:string;
  lines:(Line&{account_name:string})[];
  status:string;
  approval_available:boolean;
  included_in_fictional_ledger:boolean;
  controlled_purpose:{
    kind:string;
    original_journal_id:string|null;
  }|null;
  approval:{
    reviewer_role:string;
    approved_at:string;
  }|null;
};

type Trial={
  as_of:string;
  approved_journal_count:number;
  unapproved_journal_count:number;
  trial_balance_debits:string|null;
  trial_balance_credits:string|null;
  balanced:boolean|null;
  actual_trial_balance_established:boolean;
  historical_periods_certified:boolean;
  accounts:{
    account_code:string;
    account_name:string;
    balance_debit:string;
    balance_credit:string;
  }[];
};

type Period={
  period_id:string;
  period_digest:string;
  period_start:string;
  period_end:string;
  state:string;
  preparer_role:string;
  opening_approval_available:boolean;
  closing_approval_available:boolean;
  closing_request_available:boolean;
  journal_activity_allowed:boolean;
  events:{
    action:string;
    actor_role:string;
    recorded_at:string;
    evidence_digest:string;
    snapshot:{
      monthly_journal_count?:number;
      monthly_debits?:string;
      monthly_credits?:string;
      trial_balance?:Trial;
    };
  }[];
};

type Pending={
  kind:string;
  record_id:string;
  label:string;
  reference:string;
  display_reference?:string;
  approval_available:boolean;
};

type Report={
  report_scope:string;
  actor_role:string;
  today:string;
  as_of:string;
  development_only:boolean;
  operational_posting_enabled:boolean;
  financial_posting_authorized:boolean;
  payment_release_authorized:boolean;
  actual_financial_statement_established:boolean;
  actual_general_ledger_established:boolean;
  actual_opening_balances_established:boolean;
  accounting_policy_approved:boolean;
  lender_ready:boolean;
  catalog_sha256:string;
  catalog:{
    catalog_version:string;
    accounts:Account[];
    review_requirements:string[];
    operational_posting_enabled:boolean;
    accounting_policy_approved:boolean;
  };
  periods:Period[];
  journals:Journal[];
  trial_balance:Trial;
  opening_balance:Journal|null;
  approved_fictional_opening_journal_retained:boolean;
  pending_approval_count:number;
  pending_approvals:Pending[];
};

type Operation=
  'prepare_period'|
  'approve_opening'|
  'request_closing'|
  'approve_closing'|
  'prepare_journal'|
  'approve_journal'|
  'prepare_opening_balances'|
  'prepare_reversal';

type Task={
  operation:Operation;
  title:string;
  period?:Period;
  journal?:Journal;
};

type Tab=
  'Periods'|'Journal Entries'|'Opening Balances'|
  'General Ledger'|'Trial Balance'|'Chart of Accounts';

type Message={
  kind:'success'|'error'|'pending';
  title:string;
  project:string;
  detail:string;
  next:string;
};

const stateLabels:Record<string,string>={
  AWAITING_OPEN_APPROVAL:'Awaiting opening approval',
  OPEN:'Open',
  AWAITING_CLOSE_APPROVAL:'Awaiting closing approval',
  CLOSED:'Closed',
  APPROVED_FICTIONAL:'Approved - fictional',
  AWAITING_INDEPENDENT_APPROVAL:'Awaiting independent approval',
};

const operationLabels:Record<Operation,string>={
  prepare_period:'Prepare accounting period',
  approve_opening:'Approve period opening',
  request_closing:'Request period closing',
  approve_closing:'Approve period closing',
  prepare_journal:'Prepare journal entry',
  approve_journal:'Approve journal entry',
  prepare_opening_balances:'Prepare opening balances',
  prepare_reversal:'Prepare reversing entry',
};

function blankLine():Line{

  return {
    account_code:'',
    debit:'0.00',
    credit:'0.00',
    description:'',
  };
}

function cents(value:string){

  if(!/^[0-9]{1,14}([.][0-9]{1,2})?$/.test(value)){
    throw new Error('Enter amounts using dollars and cents.');
  }

  const [whole,fraction='']=value.split('.');

  return BigInt(whole)*100n+
    BigInt(fraction.padEnd(2,'0'));
}

function money(value:string|null){

  if(value===null)return 'Not established';

  const amount=cents(value);

  const whole=amount/100n;
  const fraction=String(amount%100n).padStart(2,'0');

  return '$'+whole.toLocaleString('en-US')+'.'+fraction;
}

function dateLabel(value:string){

  const parts=value.split('-');

  return parts.length===3
    ?parts[1]+'/'+parts[2]+'/'+parts[0]
    :value;
}

function verifyFlags(data:Record<string,unknown>){

  if(
    data.development_only!==true||
    data.operational_posting_enabled!==false||
    data.financial_posting_authorized!==false||
    data.payment_release_authorized!==false||
    data.actual_financial_statement_established!==false||
    data.accounting_policy_approved!==false||
    data.lender_ready!==false
  ){
    throw new Error('Accounting safeguards require review.');
  }
}

function validate(data:Report){

  verifyFlags(data as unknown as Record<string,unknown>);

  if(
    data.report_scope!==
      'FICTIONAL_CORPORATE_ACCOUNTING_WORKSPACE'||
    !['CEO','COMPTROLLER'].includes(data.actor_role)||
    data.actual_general_ledger_established!==false||
    data.actual_opening_balances_established!==false||
    data.catalog.accounting_policy_approved!==false||
    data.catalog.operational_posting_enabled!==false||
    !Array.isArray(data.catalog.accounts)||
    !Array.isArray(data.periods)||
    !Array.isArray(data.journals)||
    !Array.isArray(data.pending_approvals)||
    data.pending_approval_count!==data.pending_approvals.length||
    data.trial_balance.actual_trial_balance_established!==false||
    data.trial_balance.historical_periods_certified!==false
  ){
    throw new Error('Accounting workspace requires review.');
  }

  const codes=new Set<string>();

  for(const account of data.catalog.accounts){

    if(
      !/^[0-9]{4}$/.test(account.code)||
      account.posting_enabled!==false||
      codes.has(account.code)
    ){
      throw new Error('Chart of Accounts requires review.');
    }

    codes.add(account.code);
  }

  const journalIds=new Set<string>();

  for(const journal of data.journals){

    if(journalIds.has(journal.journal_id)){
      throw new Error('Duplicate accounting journal.');
    }

    journalIds.add(journal.journal_id);

    let debits=0n;
    let credits=0n;

    for(const line of journal.lines){

      const debit=cents(line.debit);
      const credit=cents(line.credit);

      if(
        !codes.has(line.account_code)||
        (debit>0n)===(credit>0n)
      ){
        throw new Error('Journal accounting line requires review.');
      }

      debits+=debit;
      credits+=credit;
    }

    if(
      debits!==credits||
      debits!==cents(journal.total_debits)||
      credits!==cents(journal.total_credits)||
      journal.included_in_fictional_ledger!==
        (journal.approval!==null)
    ){
      throw new Error('Journal totals do not reconcile.');
    }
  }

  const trial=data.trial_balance;

  let debitTotal=0n;
  let creditTotal=0n;

  const trialCodes=new Set<string>();

  for(const row of trial.accounts){

    if(
      !codes.has(row.account_code)||
      trialCodes.has(row.account_code)
    ){
      throw new Error('Trial balance account inventory differs.');
    }

    trialCodes.add(row.account_code);

    debitTotal+=cents(row.balance_debit);
    creditTotal+=cents(row.balance_credit);
  }

  if(trial.approved_journal_count>0){

    if(
      trial.balanced!==true||
      trial.trial_balance_debits===null||
      trial.trial_balance_credits===null||
      debitTotal!==creditTotal||
      debitTotal!==cents(trial.trial_balance_debits)||
      creditTotal!==cents(trial.trial_balance_credits)
    ){
      throw new Error('Trial balance does not reconcile.');
    }

  }else if(
    trial.trial_balance_debits!==null||
    trial.trial_balance_credits!==null||
    trial.accounts.length!==0
  ){
    throw new Error('Unestablished trial balance differs.');
  }

  const expected=new Set<string>();

  for(const period of data.periods){

    if(period.opening_approval_available){

      expected.add(
        'ACCOUNTING_PERIOD_OPENING:'+period.period_id
      );
    }

    if(period.closing_approval_available){

      expected.add(
        'ACCOUNTING_PERIOD_CLOSING:'+period.period_id
      );
    }
  }

  for(const journal of data.journals){

    if(journal.approval_available){

      expected.add(
        'CORPORATE_JOURNAL:'+journal.journal_id
      );
    }
  }

  if(expected.size!==data.pending_approval_count){

    throw new Error('Accounting approval count differs.');
  }

  for(const pending of data.pending_approvals){

    if(
      pending.approval_available!==true||
      !expected.delete(
        pending.kind+':'+pending.record_id
      )
    ){
      throw new Error('Accounting approval inventory differs.');
    }
  }

  if(expected.size!==0){

    throw new Error('Accounting approval inventory is incomplete.');
  }

  return data;
}

function JournalDetails({journal}:{journal:Journal}){

  return <div>

    <p><strong>{journal.display_context?.title||journal.description}</strong></p>
    {journal.display_context?.customer_name&&<p>
      Customer: {journal.display_context.customer_name}
      {' | Project: '+journal.display_context.project_code}
    </p>}
    <p>Amount: {money(journal.total_debits)}</p>

    <details>
      <summary>Original journal and audit references</summary>
      <p>{journal.description}</p>
      <p>{journal.source_reference}</p>
      <p>{journal.evidence_reference}</p>
    </details>

    <p>
      Accounting date: {dateLabel(journal.accounting_date)}
      {' | Prepared by: '+journal.preparer_role}
    </p>



    {journal.controlled_purpose&&<p>

      {journal.controlled_purpose.kind==='OPENING_BALANCE'
        ?'Opening balance journal'
        :'Exact reversing journal'}

    </p>}

    <div className="management-table-6113">
      <table>
        <thead>
          <tr>
            <th>Account</th>
            <th>Description</th>
            <th>Debit</th>
            <th>Credit</th>
          </tr>
        </thead>
        <tbody>
          {journal.lines.map((line,index)=>
            <tr key={index}>
              <td>
                {line.account_code+' '+line.account_name}
              </td>
              <td>{line.description}</td>
              <td>{money(line.debit)}</td>
              <td>{money(line.credit)}</td>
            </tr>
          )}
        </tbody>
        <tfoot>
          <tr>
            <th colSpan={2}>Total</th>
            <th>{money(journal.total_debits)}</th>
            <th>{money(journal.total_credits)}</th>
          </tr>
        </tfoot>
      </table>
    </div>

    <p>
      Status: <strong>
        {stateLabels[journal.status]||'Requires review'}
      </strong>
    </p>

    {journal.approval&&<p>
      Independent approval: {journal.approval.reviewer_role}
      {' | '+journal.approval.approved_at}
    </p>}

  </div>;
}

export function CorporateAccountingWorkspace6233({
  api,onBack,initialApprovalTarget='',
}:{
  api:API;
  onBack:()=>void;
  initialApprovalTarget?:string;
}){

  const [weeklyOpen,setWeeklyOpen]=useState(false);
  const [reconciliationOpen,setReconciliationOpen]=useState(false);
  const [projectAccountingOpen,setProjectAccountingOpen]=
    useState(false);

  const [data,setData]=useState<Report|null>(null);
  const [loading,setLoading]=useState(true);
  const [busy,setBusy]=useState(false);
  const [error,setError]=useState('');
  const [revision,setRevision]=useState(0);
  const [tab,setTab]=useState<Tab>('Periods');
  const [task,setTask]=useState<Task|null>(null);
  const [selected,setSelected]=useState<string|null>(null);
  const [asOf,setAsOf]=useState('');
  const [date,setDate]=useState('');
  const [reference,setReference]=useState('');
  const [evidence,setEvidence]=useState('');
  const [description,setDescription]=useState('');
  const [reviewed,setReviewed]=useState(false);
  const [fictional,setFictional]=useState(false);
  const [lines,setLines]=useState<Line[]>([
    blankLine(),blankLine()
  ]);
  const [message,setMessage]=useState<Message|null>(null);
  const [search,setSearch]=useState('');

  const [directTarget,setDirectTarget]=useState(
    initialApprovalTarget
  );

  useEffect(()=>{

    let active=true;

    setLoading(true);
    setData(null);
    setError('');

    const path='corporate-accounting/'+
      (asOf?'?as_of='+encodeURIComponent(asOf):'');

    void api<Report>(path)
      .then(result=>{

        if(active)setData(validate(result));

      }).catch(reason=>{

        if(active)setError((reason as Error).message);

      }).finally(()=>{

        if(active)setLoading(false);

      });

    return ()=>{active=false;};

  },[api,asOf,revision]);

  function begin(
    operation:Operation,
    period?:Period,
    journal?:Journal,
  ){

    if(!data||busy)return;

    setTask({
      operation,
      title:operationLabels[operation],
      period,
      journal,
    });

    setDate(
      operation==='prepare_period'||
      operation==='prepare_opening_balances'
        ?data.today.slice(0,7)+'-01'
        :data.today
    );

    setReference('TEST-');
    setEvidence('');
    setDescription('');
    setReviewed(false);
    setFictional(false);
    setLines([blankLine(),blankLine()]);
    setError('');
    setMessage(null);

    requestAnimationFrame(()=>{

      document.getElementById(
        'accounting-action-6233'
      )?.scrollIntoView({
        behavior:'smooth',
        block:'start',
      });

    });
  }

  function openPending(item:Pending){

    if(!data)return;

    if(item.kind==='CORPORATE_JOURNAL'){

      const journal=data.journals.find(
        row=>row.journal_id===item.record_id
      );

      if(journal)begin(
        'approve_journal',undefined,journal
      );

    }else{

      const period=data.periods.find(
        row=>row.period_id===item.record_id
      );

      if(period)begin(
        item.kind==='ACCOUNTING_PERIOD_OPENING'
          ?'approve_opening'
          :'approve_closing',
        period
      );
    }
  }

  useEffect(()=>{

    if(!data||!directTarget||busy)return;

    const item=data.pending_approvals.find(row=>
      row.kind+':'+row.record_id===directTarget
    );

    setDirectTarget('');

    if(!item){

      setMessage({
        kind:'pending',
        title:'Accounting approval is no longer available',
        project:'Corporate Accounting - fictional',
        detail:'The record may already have been reviewed.',
        next:'Review the current accounting records.',
      });

      return;
    }

    openPending(item);

  },[data,directTarget,busy]);

  const operation=task?.operation;

  const needsLines=
    operation==='prepare_journal'||
    operation==='prepare_opening_balances';

  const needsDate=
    operation==='prepare_period'||
    operation==='prepare_reversal'||
    needsLines;

  const needsEvidence=
    needsLines||operation==='prepare_reversal';

  let lineTotals:{
    debit:string;
    credit:string;
    balanced:boolean;
  }|null=null;

  if(needsLines){

    try{

      let debit=0n;
      let credit=0n;

      for(const line of lines){

        debit+=cents(line.debit);
        credit+=cents(line.credit);
      }

      const format=(amount:bigint)=>
        String(amount/100n)+'.'+
        String(amount%100n).padStart(2,'0');

      if(
        debit>9999999999999999n||
        credit>9999999999999999n
      ){
        throw new Error('Journal total exceeds the supported amount.');
      }

      lineTotals={
        debit:format(debit),
        credit:format(credit),
        balanced:debit===credit&&debit>0n,
      };

    }catch{

      lineTotals=null;
    }
  }

  async function submit(){

    if(!task||!data||busy)return;

    setBusy(true);
    setError('');

    try{

      if(!reviewed||!fictional){

        throw new Error(
          'Complete both review confirmations.'
        );
      }

      const payload:Record<string,unknown>={
        operation:task.operation,
        reviewed:true,
        fictional_confirmed:true,
      };

      switch(task.operation){

        case 'prepare_period':

          payload.period_start=date;
          payload.explanation=description;
          break;

        case 'approve_opening':
        case 'request_closing':

          if(!task.period)throw new Error(
            'Accounting period is missing.'
          );

          payload.period_id=task.period.period_id;
          payload.expected_period_digest=
            task.period.period_digest;
          payload.explanation=description;
          break;

        case 'approve_closing':

          if(!task.period)throw new Error(
            'Accounting period is missing.'
          );

          payload.period_id=task.period.period_id;
          payload.expected_closing_digest=
            task.period.events[
              task.period.events.length-1
            ].evidence_digest;
          payload.explanation=description;
          break;

        case 'prepare_journal':
        case 'prepare_opening_balances':

          if(!lineTotals?.balanced){

            throw new Error(
              'Total debits and credits must balance.'
            );
          }

          for(const line of lines){

            if(
              !line.account_code||
              !line.description.trim()||
              (cents(line.debit)>0n)===
                (cents(line.credit)>0n)
            ){
              throw new Error(
                'Complete each accounting line with a debit or credit.'
              );
            }
          }

          payload.accounting_date=date;
          payload.evidence_reference=evidence;
          payload.description=description;
          payload.lines=lines;

          if(task.operation==='prepare_journal'){

            payload.source_reference=reference;
          }

          break;

        case 'approve_journal':

          if(!task.journal)throw new Error(
            'Journal entry is missing.'
          );

          payload.journal_id=task.journal.journal_id;
          payload.expected_journal_digest=
            task.journal.journal_digest;
          break;

        case 'prepare_reversal':

          if(!task.journal)throw new Error(
            'Original journal is missing.'
          );

          payload.original_journal_id=
            task.journal.journal_id;
          payload.expected_original_digest=
            task.journal.journal_digest;
          payload.accounting_date=date;
          payload.evidence_reference=evidence;
          payload.explanation=description;
          break;
      }

      const result=await api<Record<string,unknown>>(
        'corporate-accounting/',
        'POST',
        payload,
      );

      verifyFlags(result);

      const completed=task.operation.startsWith('approve_');
      const approvedJournal=task.operation==='approve_journal'
        ?task.journal:undefined;
      const context=approvedJournal?.display_context;

      setMessage({
        kind:'success',
        title:approvedJournal
          ?(context?.title||approvedJournal.description)+' approved'
          :completed
            ?task.title+' completed'
            :'Accounting record prepared',
        project:context?.project_code
          ?context.project_code+' — '+context.customer_name
          :'Corporate Accounting - fictional',
        detail:approvedJournal
          ?money(approvedJournal.total_debits)+' — independently approved by '+(data?.actor_role||'authorized reviewer')+'.'
          :task.title+' completed successfully.',
        next:approvedJournal
          ?context?.next_step||'Review the updated accounting records.'
          :completed
            ?'Review the updated accounting records.'
            :'The other management officer must review and approve this record.',
      });

      setTask(null);
      setRevision(value=>value+1);

    }catch(reason){

      setMessage({
        kind:'error',
        title:'Accounting action not confirmed',
        project:'Corporate Accounting - fictional',
        detail:(reason as Error).message,
        next:'Review the message and refresh records before retrying.',
      });

    }finally{

      setBusy(false);
    }
  }

  function changeLine(
    index:number,
    key:keyof Line,
    value:string,
  ){

    setLines(old=>old.map((line,i)=>
      i===index?{...line,[key]:value}:line
    ));
  }

  const openPeriods=data?.periods.filter(
    row=>row.journal_activity_allowed
  )||[];

  const selectedJournal=data?.journals.find(
    row=>row.journal_id===selected
  );

  const journalRows=data?.journals.filter(row=>

    (tab!=='General Ledger'||
      row.included_in_fictional_ledger)&&

    (
      (row.display_reference||'')+' '+
      row.source_reference+' '+
      row.description+' '+
      row.accounting_date
    ).toLowerCase().includes(search.toLowerCase())

  )||[];

  if(reconciliationOpen)return <ProjectExpenseReconciliation8136 api={api} onBack={()=>setReconciliationOpen(false)}/>;
  if(weeklyOpen)return <WeeklyOverhead8135 api={api} onBack={()=>{setWeeklyOpen(false);setRevision(value=>value+1);}}/>;
  if(projectAccountingOpen){

    return <CustomerLedgerWorkspace8130
      api={api}
      onBack={()=>{
        setProjectAccountingOpen(false);
        setRevision(value=>value+1);
      }}
    />;
  }

  return <section className="management-section-6113">

    {message&&<ActionConfirmation6191
      message={message}
      onDismiss={()=>setMessage(null)}
    />}

    <div className="management-period-heading-6117A">

      <h2>Corporate Accounting</h2>
      <button type="button" disabled={busy||task!==null} onClick={()=>setReconciliationOpen(true)}>Project expense reconciliation</button>
      <button type="button" disabled={busy||task!==null} onClick={()=>setWeeklyOpen(true)}>Weekly corporate expenses</button>

      <button type="button"
        disabled={busy||task!==null}
        onClick={()=>setProjectAccountingOpen(true)}>
        Customer Accounting
      </button>

      <button type="button" className="quiet"
        disabled={busy}
        onClick={onBack}>
        Corporate Financial Reports
      </button>

      <button type="button" className="quiet"
        disabled={loading||busy}
        onClick={()=>{
          setTask(null);
          setRevision(value=>value+1);
        }}>
        Refresh accounting records
      </button>

    </div>

    <div className="management-review-6117A">

      <strong>Fictional accounting workspace</strong>

      <p>
        Accounting policy approval is pending.
        Actual financial posting and lender-ready
        statement certification are disabled.
        Do not enter actual company accounting records.
      </p>

    </div>

    {loading&&<p role="status">
      Loading protected accounting records...
    </p>}

    {error&&<p role="alert" className="error">
      {error}
    </p>}

    {data&&<>

      <div className="management-summary-6117A">

        <div>
          <span>Open accounting periods</span>
          <strong>{openPeriods.length}</strong>
        </div>

        <div>
          <span>Approved fictional journals</span>
          <strong>
            {data.journals.filter(
              row=>row.included_in_fictional_ledger
            ).length}
          </strong>
        </div>

        <div>
          <span>Approvals requiring your attention</span>
          <strong>{data.pending_approval_count}</strong>
        </div>

      </div>

      {data.pending_approvals.length>0&&
        <section className="management-section-6113">

          <h3>Pending Accounting Approvals</h3>

          {data.pending_approvals.map(item=>
            <div key={item.kind+item.record_id}
              style={{marginBottom:12}}>

              <strong>{item.label}</strong>

              <p>{item.display_reference||item.reference}</p>

              <button type="button"
                disabled={busy}
                onClick={()=>openPending(item)}>
                Review for approval
              </button>

            </div>
          )}

        </section>
      }

      {task&&<section
        id="accounting-action-6233"
        className="management-section-6113">

        <h3>{task.title}</h3>

        {task.period&&<>

          <p>
            Accounting period:
            {' '+dateLabel(task.period.period_start)}
            {' - '+dateLabel(task.period.period_end)}
          </p>

          <p>
            Prepared by: {task.period.preparer_role}
          </p>

          {operation==='approve_closing'&&
            task.period.events.map(event=>
              event.action==='CLOSE_REQUESTED'
                ?<div key={event.evidence_digest}>

                  <h4>Retained closing review</h4>

                  <p>Requested by: {event.actor_role}</p>

                  <p>
                    Monthly approved journals:
                    {' '+event.snapshot.monthly_journal_count}
                  </p>

                  <p>
                    Monthly debits:
                    {' '+money(
                      event.snapshot.monthly_debits??null
                    )}
                  </p>

                  <p>
                    Monthly credits:
                    {' '+money(
                      event.snapshot.monthly_credits??null
                    )}
                  </p>

                  <p>
                    Closing trial balance:
                    {' '+money(
                      event.snapshot.trial_balance
                        ?.trial_balance_debits??null
                    )}
                  </p>

                  <div className="management-table-6113">
                    <table>
                      <thead>
                        <tr>
                          <th>Account</th>
                          <th>Debit</th>
                          <th>Credit</th>
                        </tr>
                      </thead>
                      <tbody>
                        {event.snapshot.trial_balance
                          ?.accounts.map(row=>
                            <tr key={row.account_code}>
                              <td>
                                {row.account_code+' '+row.account_name}
                              </td>
                              <td>{money(row.balance_debit)}</td>
                              <td>{money(row.balance_credit)}</td>
                            </tr>
                          )}
                      </tbody>
                    </table>
                  </div>

                </div>
                :null
            )
          }

        </>}

        {task.journal&&
          <JournalDetails journal={task.journal}/>
        }

        <form onSubmit={event=>{
          event.preventDefault();
          void submit();
        }}>

          <fieldset disabled={busy}>

            {needsDate&&<label>

              {operation==='prepare_period'
                ?'First day of accounting month'
                :'Accounting date'}

              <input type="date"
                required
                value={date}
                max={data.today}
                onChange={event=>setDate(event.target.value)}
              />

            </label>}

            {operation==='prepare_journal'&&<label>

              Unique fictional journal reference

              <input required
                maxLength={150}
                value={reference}
                onChange={event=>setReference(event.target.value)}
              />

            </label>}

            {needsEvidence&&<label>

              Supporting evidence reference

              <input required
                maxLength={250}
                value={evidence}
                onChange={event=>setEvidence(event.target.value)}
              />

            </label>}

            {operation!=='approve_journal'&&<label>

              {needsLines?'Journal description':'Explanation'}

              <textarea required
                maxLength={2000}
                value={description}
                onChange={event=>setDescription(event.target.value)}
              />

            </label>}

            {needsLines&&<>

              <h4>Accounting lines</h4>

              {lines.map((line,index)=>
                <div key={index}
                  style={{
                    padding:12,
                    border:'1px solid #829DAA',
                    marginBottom:10,
                    borderRadius:6,
                  }}>

                  <strong>Line {index+1}</strong>

                  <label>

                    Account

                    <select required
                      value={line.account_code}
                      onChange={event=>changeLine(
                        index,'account_code',event.target.value
                      )}>

                      <option value="">Select account</option>

                      {data.catalog.accounts.filter(account=>
                        operation!=='prepare_opening_balances'||
                        ['ASSET','LIABILITY','EQUITY'].includes(
                          account.classification
                        )
                      ).map(account=>
                        <option key={account.code}
                          value={account.code}>
                          {account.code+' - '+account.name}
                        </option>
                      )}

                    </select>

                  </label>

                  <label>
                    Debit
                    <input required inputMode="decimal"
                      value={line.debit}
                      onChange={event=>changeLine(
                        index,'debit',event.target.value
                      )}/>
                  </label>

                  <label>
                    Credit
                    <input required inputMode="decimal"
                      value={line.credit}
                      onChange={event=>changeLine(
                        index,'credit',event.target.value
                      )}/>
                  </label>

                  <label>
                    Line description
                    <input required maxLength={500}
                      value={line.description}
                      onChange={event=>changeLine(
                        index,'description',event.target.value
                      )}/>
                  </label>

                  <button type="button" className="quiet"
                    disabled={lines.length<=2}
                    onClick={()=>setLines(old=>old.filter(
                      (_,i)=>i!==index
                    ))}>
                    Remove line
                  </button>

                </div>
              )}

              <button type="button" className="quiet"
                disabled={lines.length>=100}
                onClick={()=>setLines(old=>[
                  ...old,blankLine()
                ])}>
                Add accounting line
              </button>

              <p>
                Total debits:
                {' '+(
                  lineTotals?money(lineTotals.debit):'Requires review'
                )}
              </p>

              <p>
                Total credits:
                {' '+(
                  lineTotals?money(lineTotals.credit):'Requires review'
                )}
              </p>

              <p role="status"
                style={{
                  color:lineTotals?.balanced?'#087F75':'#A12626'
                }}>

                {lineTotals?.balanced
                  ?'Debits and credits balance.'
                  :'Debits and credits must balance.'}

              </p>

            </>}

            {operation==='request_closing'&&<p>
              This request freezes journal activity for the
              selected period until independent closing approval.
              Confirm that all journal entries have been resolved.
            </p>}

            {operation==='prepare_reversal'&&<p>
              The system prepares the exact opposite of the
              original approved journal. The original remains
              unchanged. Independent approval is required.
            </p>}

            <div style={{marginTop:16}}>

              <label style={{
                display:'flex',
                alignItems:'flex-start',
                gap:8,
              }} className="veridian-accounting-confirmation-6265a">
                <input type="checkbox"
                  checked={reviewed}
                  onChange={event=>setReviewed(event.target.checked)}
                />
                <span>
                  I have reviewed the accounting details.
                </span>
              </label>

              <label style={{
                display:'flex',
                alignItems:'flex-start',
                gap:8,
              }} className="veridian-accounting-confirmation-6265a">
                <input type="checkbox"
                  checked={fictional}
                  onChange={event=>setFictional(event.target.checked)}
                />
                <span>
                  I confirm this is fictional development activity.
                </span>
              </label>

            </div>

            <div style={{
              display:'flex',
              gap:10,
              marginTop:16,
              flexWrap:'wrap',
            }}>

              <button type="submit"
                disabled={
                  !reviewed||
                  !fictional||
                  (needsLines&&!lineTotals?.balanced)
                }>
                {busy?'Saving...':task.title}
              </button>

              <button type="button" className="quiet"
                onClick={()=>setTask(null)}>
                Cancel
              </button>

            </div>

          </fieldset>

        </form>

      </section>}

      <div style={{
        display:'flex',
        gap:8,
        flexWrap:'wrap',
        margin:'18px 0',
      }}>

        {([
          'Periods',
          'Journal Entries',
          'Opening Balances',
          'General Ledger',
          'Trial Balance',
          'Chart of Accounts',
        ] as Tab[]).map(value=>
          <button key={value} type="button"
            disabled={busy||task!==null}
            className={tab===value?'':'quiet'}
            aria-pressed={tab===value}
            onClick={()=>{
              setTab(value);
              setSelected(null);
              setSearch('');
            }}>
            {value}
          </button>
        )}

      </div>

      {tab==='Periods'&&<>

        <h3>Accounting Periods</h3>

        <p>VERIDIAN opens standard monthly accounting periods automatically.</p>

        {data.periods.length===0&&<p>
          No accounting periods are available. Refresh accounting records.
        </p>}

        {data.periods.map(period=>
          <section key={period.period_id}
            style={{
              marginTop:16,
              padding:14,
              border:'1px solid #829DAA',
              borderRadius:6,
            }}>

            <strong>
              {dateLabel(period.period_start)}
              {' - '+dateLabel(period.period_end)}
            </strong>

            <p>
              {stateLabels[period.state]||'Requires review'}
            </p>

            <p>Preparation record: {period.preparer_role}</p>
            {period.events.some(event=>event.action==='AUTO_OPENED')&&
              <p>Opened automatically by VERIDIAN</p>}

            {period.opening_approval_available&&
              <button type="button"
                disabled={busy||task!==null}
                onClick={()=>begin('approve_opening',period)}>
                Approve period opening
              </button>
            }

            {period.closing_request_available&&
              <button type="button"
                disabled={busy||task!==null}
                onClick={()=>begin('request_closing',period)}>
                Request period closing
              </button>
            }

            {period.closing_approval_available&&
              <button type="button"
                disabled={busy||task!==null}
                onClick={()=>begin('approve_closing',period)}>
                Approve period closing
              </button>
            }

            {period.events.length>0&&<details>

              <summary>Accounting period history</summary>

              {period.events.map(event=>
                <p key={event.evidence_digest}>
                  {event.action==='AUTO_OPENED'?'Opened automatically by VERIDIAN':event.action.replaceAll('_',' ')}
                  {event.action==='AUTO_OPENED'?' | Triggered by '+event.actor_role:' | '+event.actor_role}
                  {' | '+event.recorded_at}
                </p>
              )}

            </details>}

          </section>
        )}

      </>}

      {tab==='Opening Balances'&&<>

        <h3>Opening Balances</h3>

        <p>
          Opening balances establish the documented starting
          assets, liabilities and equity of the company.
        </p>

        {data.opening_balance
          ?<>

            <JournalDetails journal={data.opening_balance}/>

            {data.opening_balance.approval_available&&
              <button type="button"
                disabled={busy||task!==null}
                onClick={()=>begin(
                  'approve_journal',
                  undefined,
                  data.opening_balance!
                )}>
                Approve opening balance journal
              </button>
            }

          </>
          :<>

            <p>No fictional opening balance journal exists.</p>

            <button type="button"
              disabled={
                busy||
                task!==null||
                openPeriods.length===0||
                data.journals.length>0
              }
              onClick={()=>begin('prepare_opening_balances')}>
              Prepare opening balances
            </button>

            {openPeriods.length===0&&<p>
              Independently open an accounting period first.
            </p>}

            {data.journals.length>0&&<p>
              Initial opening balances must precede
              all other journal activity.
            </p>}

          </>
        }

      </>}

      {(tab==='Journal Entries'||tab==='General Ledger')&&<>

        <h3>{tab}</h3>

        {tab==='Journal Entries'&&<>

          <button type="button"
            disabled={
              busy||task!==null||openPeriods.length===0
            }
            onClick={()=>begin('prepare_journal')}>
            Prepare journal entry
          </button>

          {openPeriods.length===0&&<p>
            An independently opened accounting period is required.
          </p>}

        </>}

        {tab==='General Ledger'&&<p>
          Independently approved fictional journal entries only.
        </p>}

        <label>

          Search accounting records

          <input value={search}
            placeholder="Reference, date or description"
            onChange={event=>setSearch(event.target.value)}
          />

        </label>

        <div className="management-table-6113">

          <table>

            <thead>
              <tr>
                <th>Date and reference</th>
                <th>Amount</th>
                <th>Status</th>
                <th>Review</th>
              </tr>
            </thead>

            <tbody>

              {journalRows.map(journal=>
                <tr key={journal.journal_id}>

                  <td>
                    <strong>{journal.display_reference||journal.description}</strong>
                    <div>{dateLabel(journal.accounting_date)}</div>
                    <div>{journal.description}</div>
                  </td>

                  <td>{money(journal.total_debits)}</td>

                  <td>
                    {stateLabels[journal.status]||'Requires review'}
                  </td>

                  <td>
                    <button type="button" className="quiet"
                      onClick={()=>setSelected(
                        journal.journal_id
                      )}>
                      View journal
                    </button>
                  </td>

                </tr>
              )}

              {journalRows.length===0&&<tr>
                <td colSpan={4}>
                  No matching fictional accounting records.
                </td>
              </tr>}

            </tbody>

          </table>

        </div>

        {selectedJournal&&<section
          className="management-section-6113">

          <JournalDetails journal={selectedJournal}/>

          {selectedJournal.approval_available&&
            <button type="button"
              disabled={busy||task!==null}
              onClick={()=>begin(
                'approve_journal',undefined,selectedJournal
              )}>
              Approve journal entry
            </button>
          }

          {selectedJournal.included_in_fictional_ledger&&
            selectedJournal.controlled_purpose===null&&
            ![
              'TEST-RECEIPT-',
              'TEST-PROJECT-CUSTOMER-',
              'TEST-DISTRIBUTOR-',
              'TEST-PROJECT-COST-',
            ].some(prefix=>
              selectedJournal.source_reference.startsWith(prefix)
            )&&
            !data.journals.some(row=>
              row.controlled_purpose?.original_journal_id===
                selectedJournal.journal_id
            )&&
            <button type="button"
              disabled={
                busy||task!==null||openPeriods.length===0
              }
              onClick={()=>begin(
                'prepare_reversal',undefined,selectedJournal
              )}>
              Prepare reversing entry
            </button>
          }

          <button type="button" className="quiet"
            onClick={()=>setSelected(null)}>
            Close journal details
          </button>

        </section>}

      </>}

      {tab==='Trial Balance'&&<>

        <h3>Trial Balance</h3>

        <label>
          Accounting balance date
          <input type="date"
            max={data.today}
            value={asOf||data.today}
            disabled={task!==null||busy}
            onChange={event=>setAsOf(event.target.value)}
          />
        </label>

        <p>
          As of {dateLabel(data.trial_balance.as_of)}
        </p>

        <p>
          {data.trial_balance.approved_journal_count}
          {' '}approved fictional journals;
          {' '}{data.trial_balance.unapproved_journal_count}
          {' '}unapproved journals excluded.
        </p>

        <div className="management-table-6113">

          <table>

            <thead>
              <tr>
                <th>Account</th>
                <th>Debit balance</th>
                <th>Credit balance</th>
              </tr>
            </thead>

            <tbody>

              {data.trial_balance.accounts.map(row=>
                <tr key={row.account_code}>
                  <td>
                    {row.account_code+' '+row.account_name}
                  </td>
                  <td>{money(row.balance_debit)}</td>
                  <td>{money(row.balance_credit)}</td>
                </tr>
              )}

              {data.trial_balance.accounts.length===0&&<tr>
                <td colSpan={3}>
                  No approved fictional journal balances established.
                </td>
              </tr>}

            </tbody>

            <tfoot>
              <tr>
                <th>Total</th>
                <th>{money(
                  data.trial_balance.trial_balance_debits
                )}</th>
                <th>{money(
                  data.trial_balance.trial_balance_credits
                )}</th>
              </tr>
            </tfoot>

          </table>

        </div>

        <p>
          {data.trial_balance.balanced===true
            ?'Fictional trial balance reconciles.'
            :'Trial balance not established.'}
        </p>

        <p className="muted">
          A balanced trial balance does not establish that
          all company financial records are complete or accurate.
        </p>

      </>}

      {tab==='Chart of Accounts'&&<>

        <h3>Chart of Accounts</h3>

        <p>
          {data.catalog.catalog_version}
          {' | '+data.catalog.accounts.length+' proposed accounts'}
        </p>

        <p>Accounting policy approval pending.</p>

        <label>

          Search accounts

          <input value={search}
            placeholder="Account code or name"
            onChange={event=>setSearch(event.target.value)}
          />

        </label>

        <div className="management-table-6113">

          <table>

            <thead>
              <tr>
                <th>Account</th>
                <th>Classification</th>
                <th>Normal balance</th>
                <th>Control account</th>
              </tr>
            </thead>

            <tbody>

              {data.catalog.accounts.filter(account=>
                (
                  account.code+' '+account.name+' '+
                  account.classification
                ).toLowerCase().includes(search.toLowerCase())
              ).map(account=>
                <tr key={account.code}>
                  <td>{account.code+' '+account.name}</td>
                  <td>
                    {account.classification.replaceAll('_',' ')}
                  </td>
                  <td>{account.normal_balance}</td>
                  <td>{account.control_account?'Yes':'No'}</td>
                </tr>
              )}

            </tbody>

          </table>

        </div>

        <details>

          <summary>Accounting policy review requirements</summary>

          {data.catalog.review_requirements.map(item=>
            <p key={item}>{item}</p>
          )}

        </details>

      </>}

    </>}

  </section>;
}
