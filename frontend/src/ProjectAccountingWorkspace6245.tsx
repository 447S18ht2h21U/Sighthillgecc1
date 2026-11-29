import {
  useEffect,
  useRef,
  useState,
} from 'react';

import {ActionConfirmation6191}
  from './ActionConfirmation6191';

import './ProjectAccountingWorkspace6245.css';

type API=<T>(
  path:string,
  method?:string,
  data?:unknown,
)=>Promise<T>;

type Line={
  account_code:string;
  account_name:string;
  debit:string;
  credit:string;
  description:string;
};

type Journal={
  journal_id:string;
  journal_digest:string;
  source_reference:string;
  accounting_date:string;
  evidence_reference:string;
  preparer_role:string;
  total_debits:string;
  total_credits:string;
  status:string;
  lines:Line[];
  approval_available:boolean;
  included_in_fictional_ledger:boolean;
  approval:{
    reviewer_role:string;
    approved_at:string;
  }|null;
};

type Stage={
  sequence:number;
  stage:string;
  title:string;
  description:string;
  accounting_date:string|null;
  source_reference:string;
  source_digest:string;
  operation:string;
  extra_payload:Record<string,unknown>;
  lines:Line[];
  total_debits:string;
  total_credits:string;
  journal:Journal|null;
  status:string;
  preparation_available:boolean;
  approval_available:boolean;
  blockers:string[];
};

type Report={
  report_scope:string;
  actor_role:string;
  project_id:string;
  project_code:string;
  msr_id:string;
  today:string;
  stages:Stage[];
  stage_count:number;
  approved_count:number;
  pending_count:number;
  lifecycle_complete:boolean;
  unrelated_accounting_activity:boolean;
  source_review_digest:string;
};

type Message={
  kind:'success'|'error'|'pending';
  title:string;
  project:string;
  detail:string;
  next:string;
};

type Task={
  stage:Stage;
  mode:'prepare'|'approve';
};

const order=[
  'CUSTOMER_ADVANCE',
  'REVENUE',
  'DEPOSIT_APPLICATION',
  'FINAL_COLLECTION',
  'INVOICE',
  'PROJECT_CONSUMPTION',
  'VENDOR_SETTLEMENT',
  'REMAINING_EXPENSES',
  'CONTRACTOR_COMPENSATION',
  'EMPLOYEE_COMPENSATION',
];

const digest=/^[a-f0-9]{64}$/;

const uuid=
  /^[a-f0-9]{8}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{12}$/i;

function cents(value:string):bigint{

  if(
    typeof value!=='string'||
    !/^\d{1,14}\.\d{2}$/.test(value)
  ){

    throw new Error(
      'An accounting amount requires review.'
    );
  }

  return BigInt(value.replace('.',''));
}

function money(value:string){

  const amount=cents(value);

  return '$'+
    (amount/100n).toLocaleString('en-US')+
    '.'+
    String(amount%100n).padStart(2,'0');
}

function verifyFlags(raw:unknown){

  if(
    !raw||
    typeof raw!=='object'||
    Array.isArray(raw)
  ){

    throw new Error(
      'Accounting response requires review.'
    );
  }

  const data=raw as Record<string,unknown>;

  if(
    data.development_only!==true||
    data.operational_posting_enabled!==false||
    data.financial_posting_authorized!==false||
    data.payment_release_authorized!==false||
    data.actual_financial_statement_established!==false||
    data.accounting_policy_approved!==false||
    data.lender_ready!==false
  ){

    throw new Error(
      'Accounting safeguards require review.'
    );
  }

  return data;
}

function validate(raw:unknown):Report{

  const data=verifyFlags(raw);

  const report=raw as Report;

  if(
    report.report_scope!==
      'FICTIONAL_PROJECT_ACCOUNTING_WORKSPACE'||
    !['CEO','COMPTROLLER'].includes(
      report.actor_role
    )||
    !uuid.test(report.project_id)||
    !uuid.test(report.msr_id)||
    !digest.test(report.source_review_digest)||
    data.read_only_inventory!==true||
    data.actual_payroll_authorized!==false||
    data.actual_payment_authorized!==false||
    data.actual_bank_balance_established!==false||
    !Array.isArray(report.stages)||
    report.stages.length!==10||
    report.stage_count!==10
  ){

    throw new Error(
      'Project accounting source inventory requires review.'
    );
  }

  let approved=0;
  let pending=0;
  let previousApproved=true;

  const references=new Set<string>();

  for(const [index,stage] of
    report.stages.entries()){

    const operation=
      index===0
        ?'prepare_customer_advance'
        :index<4
          ?'prepare_customer_accounting_stage'
          :index<7
            ?'prepare_vendor_accounting_stage'
            :'prepare_project_cost_stage';

    if(
      stage.sequence!==index+1||
      stage.stage!==order[index]||
      stage.operation!==operation||
      !digest.test(stage.source_digest)||
      !stage.source_reference||
      references.has(stage.source_reference)||
      !Array.isArray(stage.lines)||
      stage.lines.length<2||
      !Array.isArray(stage.blockers)||
      !['NOT_PREPARED',
        'AWAITING_INDEPENDENT_APPROVAL',
        'APPROVED_FICTIONAL'
      ].includes(stage.status)
    ){

      throw new Error(
        'Project accounting stage requires review.'
      );
    }

    references.add(stage.source_reference);

    let debit=0n;
    let credit=0n;

    for(const line of stage.lines){

      const d=cents(line.debit);
      const c=cents(line.credit);

      if(
        !/^\d{4}$/.test(line.account_code)||
        (d>0n)===(c>0n)
      ){

        throw new Error(
          'Project journal accounting line differs.'
        );
      }

      debit+=d;
      credit+=c;
    }

    if(
      debit<=0n||
      debit!==credit||
      debit!==cents(stage.total_debits)||
      credit!==cents(stage.total_credits)
    ){

      throw new Error(
        'Project accounting journal does not balance.'
      );
    }

    if(stage.status==='NOT_PREPARED'){

      if(
        stage.journal!==null||
        stage.approval_available!==false
      ){

        throw new Error(
          'Unprepared project journal requires review.'
        );
      }

    }else{

      const journal=stage.journal;

      if(
        !journal||
        !uuid.test(journal.journal_id)||
        !digest.test(journal.journal_digest)||
        journal.source_reference!==stage.source_reference||
        journal.accounting_date!==stage.accounting_date||
        journal.status!==stage.status||
        journal.total_debits!==stage.total_debits||
        journal.total_credits!==stage.total_credits||
        stage.preparation_available!==false
      ){

        throw new Error(
          'Retained project journal requires review.'
        );
      }

      if(stage.status==='APPROVED_FICTIONAL'){

        approved++;

        if(
          journal.included_in_fictional_ledger!==true||
          !journal.approval||
          stage.approval_available!==false||
          journal.approval.reviewer_role===
            journal.preparer_role
        ){

          throw new Error(
            'Independent accounting approval requires review.'
          );
        }

      }else{

        pending++;

        if(
          journal.approval!==null||
          journal.included_in_fictional_ledger!==false
        ){

          throw new Error(
            'Pending journal approval state differs.'
          );
        }

        if(
          stage.approval_available&&
          (
            journal.approval_available!==true||
            journal.preparer_role===report.actor_role
          )
        ){

          throw new Error(
            'Independent journal approval is unavailable.'
          );
        }
      }
    }

    if(
      stage.preparation_available&&
      (
        stage.accounting_date===null||
        !previousApproved||
        stage.blockers.length>0||
        report.unrelated_accounting_activity
      )
    ){

      throw new Error(
        'Project accounting preparation dependencies differ.'
      );
    }

    if(stage.approval_available&&!previousApproved){

      throw new Error(
        'Project accounting approval dependencies differ.'
      );
    }

    previousApproved=
      previousApproved&&
      stage.status==='APPROVED_FICTIONAL';
  }

  if(
    report.approved_count!==approved||
    report.pending_count!==pending||
    (
      report.lifecycle_complete&&
      (
        approved!==10||
        pending!==0||
        report.unrelated_accounting_activity
      )
    )
  ){

    throw new Error(
      'Project accounting completion counts differ.'
    );
  }

  return report;
}

function JournalLines({stage}:{stage:Stage}){

  return <div className="vpa-table-wrap">
    <table className="vpa-table">
      <thead>
        <tr>
          <th scope="col">Account</th>
          <th scope="col">Debit</th>
          <th scope="col">Credit</th>
        </tr>
      </thead>

      <tbody>
        {stage.lines.map((line,index)=>
          <tr key={index}>
            <td>
              <strong>
                {line.account_code}
                {' '}
                {line.account_name}
              </strong>
              <small>{line.description}</small>
            </td>
            <td>{money(line.debit)}</td>
            <td>{money(line.credit)}</td>
          </tr>
        )}
      </tbody>

      <tfoot>
        <tr>
          <th scope="row">Total</th>
          <th>{money(stage.total_debits)}</th>
          <th>{money(stage.total_credits)}</th>
        </tr>
      </tfoot>
    </table>
  </div>;
}

function stageStatus(stage:Stage){

  if(stage.status==='APPROVED_FICTIONAL'){
    return 'Approved';
  }

  if(
    stage.status===
      'AWAITING_INDEPENDENT_APPROVAL'
  ){
    return 'Awaiting independent approval';
  }

  if(stage.preparation_available){
    return 'Ready to prepare';
  }

  return 'Not ready';
}

export function ProjectAccountingWorkspace6245({
  api,
  onBack,
}:{
  api:API;
  onBack:()=>void;
}){

  const [report,setReport]=useState<Report|null>(null);
  const [loading,setLoading]=useState(true);
  const [busy,setBusy]=useState(false);
  const [error,setError]=useState('');
  const [revision,setRevision]=useState(0);

  const [task,setTask]=useState<Task|null>(null);

  const [reviewed,setReviewed]=useState(false);
  const [fictional,setFictional]=useState(false);
  const [classification,setClassification]=useState(false);
  const [noOverlap,setNoOverlap]=useState(false);
  const [accrual,setAccrual]=useState(false);
  const [advance,setAdvance]=useState(false);
  const [bank,setBank]=useState(false);

  const [message,setMessage]=useState<Message|null>(null);

  const apiRef=useRef(api);

  apiRef.current=api;

  const submitting=useRef(false);

  useEffect(()=>{

    let active=true;

    setLoading(true);
    setReport(null);
    setError('');

    apiRef.current<unknown>(
      'project-accounting-workspace/'
    )
      .then(raw=>{

        if(active)setReport(validate(raw));

      }).catch(reason=>{

        if(active)setError(
          reason instanceof Error
            ?reason.message
            :'Unable to load project accounting.'
        );

      }).finally(()=>{

        if(active)setLoading(false);

      });

    return ()=>{active=false;};

  },[revision]);

  function begin(stage:Stage,mode:Task['mode']){

    if(busy||!report)return;

    if(
      mode==='prepare'&&!stage.preparation_available
    )return;

    if(
      mode==='approve'&&!stage.approval_available
    )return;

    setTask({stage,mode});

    setReviewed(false);
    setFictional(false);
    setClassification(false);
    setNoOverlap(false);
    setAccrual(false);
    setAdvance(false);
    setBank(false);
    setMessage(null);

    requestAnimationFrame(()=>{

      document.getElementById(
        'vpa-action-6245'
      )?.scrollIntoView({
        behavior:'smooth',
        block:'start',
      });

    });
  }

  const isAdvance=task?.stage.stage==='CUSTOMER_ADVANCE';

  const isAccrual=task?.stage.operation===
    'prepare_project_cost_stage';

  const prepareMode=task?.mode==='prepare';

  const confirmed=Boolean(
    task&&
    reviewed&&
    fictional&&
    (
      !prepareMode||
      (
        noOverlap&&
        (
          isAdvance
            ?advance&&bank
            :classification&&(
              !isAccrual||accrual
            )
        )
      )
    )
  );

  async function submit(){

    if(
      !task||
      !report||
      !confirmed||
      busy||
      submitting.current
    )return;

    submitting.current=true;

    setBusy(true);

    try{

      const stage=task.stage;

      const payload:Record<string,unknown>={
        reviewed:true,
        fictional_confirmed:true,
      };

      if(task.mode==='approve'){

        if(
          !stage.journal||
          !stage.approval_available
        ){

          throw new Error(
            'Independent accounting approval is unavailable.'
          );
        }

        payload.operation='approve_journal';

        payload.journal_id=
          stage.journal.journal_id;

        payload.expected_journal_digest=
          stage.journal.journal_digest;

      }else{

        if(!stage.preparation_available){

          throw new Error(
            'Project accounting preparation is not available.'
          );
        }

        payload.operation=stage.operation;

        payload.expected_source_digest=
          stage.source_digest;

        payload.no_overlap_confirmed=true;

        if(isAdvance){

          const payment=stage.extra_payload.payment_id;

          if(
            typeof payment!=='string'||
            !uuid.test(payment)
          ){

            throw new Error(
              'Customer advance source identity differs.'
            );
          }

          payload.payment_id=payment;

          payload.customer_advance_confirmed=true;

          payload.proposed_bank_account_confirmed=true;

        }else{

          payload.stage=stage.stage;

          payload.accounting_classification_confirmed=true;

          if(isAccrual){

            payload.accrual_only_confirmed=true;
          }
        }
      }

      const raw=await apiRef.current<unknown>(
        'corporate-accounting/',
        'POST',
        payload,
      );

      const result=verifyFlags(raw);

      if(
        typeof result.journal_id!=='string'||
        !uuid.test(result.journal_id)||
        result.source_reference!==stage.source_reference||
        result.total_debits!==stage.total_debits||
        result.total_credits!==stage.total_credits||
        result.included_in_fictional_ledger!==
          (task.mode==='approve')
      ){

        throw new Error(
          'The saved journal response requires review. Refresh accounting records before retrying.'
        );
      }

      setMessage({
        kind:'success',
        title:task.mode==='approve'
          ?'Independent accounting approval recorded'
          :'Project accounting journal prepared',
        project:report.project_code,
        detail:stage.title+' completed successfully.',
        next:task.mode==='approve'
          ?'Review the next available accounting step.'
          :'The other management officer must independently review and approve this journal.',
      });

      setTask(null);

      setRevision(value=>value+1);

    }catch(reason){

      setMessage({
        kind:'error',
        title:'Accounting action not confirmed',
        project:report.project_code,
        detail:reason instanceof Error
          ?reason.message
          :'The accounting action could not be confirmed.',
        next:'Refresh the accounting records before retrying.',
      });

      setTask(null);

      setRevision(value=>value+1);

    }finally{

      submitting.current=false;

      setBusy(false);
    }
  }

  function confirmation(
    label:string,
    checked:boolean,
    change:(value:boolean)=>void,
  ){

    return <label className="vpa-confirm">
      <input type="checkbox"
        checked={checked}
        onChange={event=>change(
          event.target.checked
        )}/>
      <span>{label}</span>
    </label>;
  }

  const firstIncomplete=report?.stages.find(
    stage=>stage.status!=='APPROVED_FICTIONAL'
  );

  return <section className="vpa-workspace">

    {message&&<ActionConfirmation6191
      message={message}
      onDismiss={()=>setMessage(null)}
    />}

    <div className="vpa-heading">

      <button type="button"
        className="quiet"
        disabled={busy}
        onClick={onBack}>
        Back to Corporate Accounting
      </button>

      <button type="button"
        className="quiet"
        disabled={busy||loading||task!==null}
        onClick={()=>setRevision(value=>value+1)}>
        Refresh accounting records
      </button>

    </div>

    <h2>Project Accounting</h2>

    <div className="vpa-notice">

      <strong>Fictional development activity only</strong>

      <p>
        These accounting actions do not authorize actual
        company expenses, payroll, vendor payments, bank
        transactions or lender-ready financial statements.
      </p>

    </div>

    {loading&&<p role="status">
      Loading project accounting sources...
    </p>}

    {error&&<div className="vpa-error" role="alert">
      <strong>Project accounting could not be loaded.</strong>
      <p>{error}</p>
      <button type="button"
        onClick={()=>setRevision(value=>value+1)}>
        Try again
      </button>
    </div>}

    {report&&<>

      <h3>Project {report.project_code}</h3>

      <p>
        Prepare each accounting journal using its approved
        source records. The other management officer must
        independently approve it before the next step.
      </p>

      <div className="vpa-summary">
        <div>
          <span>Independently approved</span>
          <strong>{report.approved_count} of 10</strong>
        </div>

        <div>
          <span>Awaiting approval</span>
          <strong>{report.pending_count}</strong>
        </div>

        <div>
          <span>Remaining steps</span>
          <strong>{10-report.approved_count}</strong>
        </div>
      </div>

      <progress
        className="vpa-progress"
        value={report.approved_count}
        max={10}
        aria-label="Approved project accounting steps"
      />

      {report.unrelated_accounting_activity&&
        <p className="vpa-error" role="alert">
          Other accounting activity requires reconciliation.
          The designated fictional project preparation
          workflow cannot continue.
        </p>
      }

      {report.lifecycle_complete
        ?<div className="vpa-success">
            All ten fictional accounting journals are
            independently approved. Review Financial
            Statements and Financial Statement Reconciliation.
          </div>
        :firstIncomplete&&
          <div className="vpa-next">
            <strong>Next accounting step</strong>
            <p>
              {firstIncomplete.sequence}.
              {' '}
              {firstIncomplete.title}
            </p>
            <p>{stageStatus(firstIncomplete)}</p>
          </div>
      }

      {task&&
        <section
          id="vpa-action-6245"
          className="vpa-action-panel">

          <h3>
            {task.mode==='approve'
              ?'Independent journal approval'
              :'Prepare source-linked journal'}
          </h3>

          <p>
            <strong>{task.stage.title}</strong>
          </p>

          <p>{task.stage.description}</p>

          <p>
            Accounting date: {
              task.stage.accounting_date??'Not established'
            }
          </p>

          {task.stage.journal&&
            <p>
              Prepared by:
              {' '}
              {task.stage.journal.preparer_role}
            </p>
          }

          <JournalLines stage={task.stage}/>

          <form onSubmit={event=>{
            event.preventDefault();
            void submit();
          }}>

            <fieldset disabled={busy}>

              <legend>Required review confirmations</legend>

              {confirmation(
                'I have reviewed the source accounting details and proposed journal.',
                reviewed,
                setReviewed,
              )}

              {confirmation(
                'I confirm that this is fictional development activity only.',
                fictional,
                setFictional,
              )}

              {prepareMode&&<>

                {confirmation(
                  'I have reviewed existing accounting activity and confirmed there is no duplicate recognition.',
                  noOverlap,
                  setNoOverlap,
                )}

                {isAdvance
                  ?<>

                    {confirmation(
                      'I confirm the receipt is a customer advance, not recognized sales revenue.',
                      advance,
                      setAdvance,
                    )}

                    {confirmation(
                      'I confirm the proposed fictional operating bank account classification.',
                      bank,
                      setBank,
                    )}

                  </>
                  :confirmation(
                    'I confirm the proposed accounting classifications for this fictional journal.',
                    classification,
                    setClassification,
                  )
                }

                {isAccrual&&confirmation(
                  'I confirm this journal recognizes a fictional accrual only and does not authorize payment.',
                  accrual,
                  setAccrual,
                )}

              </>}

              <div className="vpa-buttons">

                <button type="submit"
                  disabled={!confirmed||busy}>
                  {busy
                    ?'Saving...'
                    :task.mode==='approve'
                      ?'Approve accounting journal'
                      :'Prepare accounting journal'}
                </button>

                <button type="button"
                  className="quiet"
                  onClick={()=>setTask(null)}>
                  Cancel
                </button>

              </div>

            </fieldset>

          </form>

        </section>
      }

      <h3>Accounting steps</h3>

      {report.stages.map(stage=>
        <section
          key={stage.stage}
          className={
            'vpa-stage'+
            (
              firstIncomplete?.stage===stage.stage
                ?' vpa-current'
                :''
            )
          }>

          <div className="vpa-stage-heading">

            <div>

              <span className="vpa-step">
                Step {stage.sequence} of 10
              </span>

              <h4>{stage.title}</h4>

            </div>

            <strong>{money(stage.total_debits)}</strong>

          </div>

          <p className={
            stage.status==='APPROVED_FICTIONAL'
              ?'vpa-approved'
              :'vpa-status'
          }>
            {stageStatus(stage)}
          </p>

          {stage.status==='NOT_PREPARED'&&
            firstIncomplete?.stage===stage.stage&&<>

              <p>{stage.description}</p>

              {stage.blockers.map(
                (blocker,index)=>
                  <p className="vpa-blocker"
                    key={index}>
                    {blocker}
                  </p>
              )}

              {stage.stage==='INVOICE'&&
                !stage.preparation_available&&
                <p>
                  Review the distributor obligation in
                  Accounts Payable and obtain independent
                  approval before continuing.
                </p>
              }

              {stage.stage==='VENDOR_SETTLEMENT'&&
                !stage.preparation_available&&
                <p>
                  Review the vendor payment and independent
                  settlement confirmation in Accounts Payable.
                </p>
              }

            </>
          }

          {stage.journal&&<>

            <p>
              Prepared by: {stage.journal.preparer_role}
            </p>

            {stage.journal.approval&&
              <p>
                Independently approved by:
                {' '}
                {stage.journal.approval.reviewer_role}
              </p>
            }

            {stage.status===
              'AWAITING_INDEPENDENT_APPROVAL'&&
              !stage.approval_available&&
              <p>
                This journal requires an eligible independent
                management reviewer.
              </p>
            }

          </>}

          <details>

            <summary>
              View accounting details and evidence
            </summary>

            <p>{stage.description}</p>

            <JournalLines stage={stage}/>

            <dl className="vpa-evidence">

              <dt>Accounting date</dt>
              <dd>{
                stage.accounting_date??'Not established'
              }</dd>

              <dt>Source reference</dt>
              <dd>{stage.source_reference}</dd>

              <dt>Current source fingerprint</dt>
              <dd>{stage.source_digest}</dd>

              {stage.journal&&<>

                <dt>Retained journal ID</dt>
                <dd>{stage.journal.journal_id}</dd>

                <dt>Journal fingerprint</dt>
                <dd>{stage.journal.journal_digest}</dd>

                <dt>Supporting evidence reference</dt>
                <dd>{stage.journal.evidence_reference}</dd>

                {stage.journal.approval&&<>

                  <dt>Independent approval recorded</dt>

                  <dd>
                    {stage.journal.approval.approved_at}
                  </dd>

                </>}

              </>}

            </dl>

          </details>

          {stage.preparation_available&&
            <button type="button"
              disabled={busy||task!==null}
              onClick={()=>begin(stage,'prepare')}>
              Review and prepare journal
            </button>
          }

          {stage.approval_available&&
            <button type="button"
              disabled={busy||task!==null}
              onClick={()=>begin(stage,'approve')}>
              Review for independent approval
            </button>
          }

        </section>
      )}

    </>}

  </section>;
}
