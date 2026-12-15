import {ProcessingBanner6279} from './ProcessingBanner6279';
import {useEffect,useRef,useState} from 'react';

import {
  ActionConfirmation6191,
  type ActionMessage6191,
} from './ActionConfirmation6191';

import './ManagementProcessPayroll6262.css';

type API=<T>(
  path:string,method?:string,data?:unknown
)=>Promise<T>;

type Flags={
  development_only:boolean;
  actual_payment_authorized:boolean;
  financial_posting_authorized:boolean;
  payment_release_authorized:boolean;
  actor_role:string;
};

type SourceRow={
  source_reference:string;
  source_digest:string;
  gross_amount:string;
  source_binding:{
    recipient_name:string;
    category:string;
    identity_id:string;
    project_code:string;
  };
};

type NetRow={
  source_reference:string;
  recipient_name:string;
  category:string;
  gross_amount:string;
  deduction_amount:string;
  net_amount:string;
  fictional_due_date:string;
  deduction_explanation:string;
  deduction_evidence_reference:string;
};

type Evidence={
  preparation_id:string;
  preparation_digest:string;
  approval_id:string;
  approval_digest:string;
  prepared_by:string;
  preparer_role:string;
  reviewer_role:string;
  prepared_at:string;
  approved_at:string;
};

type Gross=Flags&{
  status:string;
  source_digest:string;
  source:{
    project_id:string;
    project_code:string;
    msr_id:string;
    employee_gross_amount:string;
    contractor_gross_amount:string;
    combined_gross_amount:string;
    obligation_count:number;
    obligations:SourceRow[];
  };
  preparation:Evidence|null;
  approval:Evidence|null;
  gross_preparation_available:boolean;
  independent_approval_available:boolean;
  approved_fictional_gross_amount:string|null;
};

type Net=Flags&{
  status:string;
  gross_approval:Evidence|null;
  preparation:(Evidence&{
    calculation:{
      rows:NetRow[];
      totals:{
        COMBINED:{
          gross_amount:string;
          deduction_amount:string;
          net_amount:string;
        };
      };
    };
  })|null;
  approval:Evidence|null;
  net_preparation_available:boolean;
  independent_net_approval_available:boolean;
};

type PaymentRow={
  source_reference:string;
  recipient_name:string;
  category:string;
  gross_amount:string;
  deduction_amount:string;
  net_amount:string;
  fictional_due_date:string;
  payment_method?:string;
  proposed_payment_date?:string;
  preparation_reference?:string;
  transaction_amount?:string;
  transaction_reference?:string;
  transaction_supporting_reference?:string;
  payment_date?:string;
  settled_amount?:string;
  settlement_date?:string;
  bank_reference?:string;
  settlement_supporting_reference?:string;
};

type PaymentStage=
  'PREPARE'|'AUTHORIZE'|'RECORD'|'CONFIRM';

type PaymentEvidence={
  actor_role:string;
  recorded_at:string;
  evidence_id:string;
  evidence_digest:string;
  content:{rows:PaymentRow[]};
};

type Payments=Flags&{
  source:{
    project_id:string;
    rows:PaymentRow[];
    gross_total:string;
    deduction_total:string;
    net_total:string;
  }|null;
  completed_stages:Partial<
    Record<PaymentStage,PaymentEvidence>
  >;
  next_stage:PaymentStage|null;
  next_action_available:boolean;
  expected_previous_digest:string|null;
  lifecycle_complete:boolean;
  confirmed_fictional_settlement_total:string|null;
  fictional_recipient_balance:string|null;
  fictional_unremitted_deductions:string|null;
};

type JournalLine={
  account_code:string;
  account_name:string;
  debit:string;
  credit:string;
  description:string;
};

type Journal={
  source_reference:string;
  source_digest:string;
  accounting_date:string;
  journal_id:string|null;
  journal_digest:string|null;
  status:string;
  preparation_available:boolean;
  approval_available:boolean;
  total_debits:string;
  total_credits:string;
  lines:JournalLine[];
  blockers:string[];
};

type Settlement=Flags&{
  settlement_evidence_available:boolean;
  settlement_accounting_complete:boolean;
  journals:Journal[];
};

type Accounting=Flags&{
  original_compensation_accruals_approved:boolean;
  recipient_settlement_complete:boolean;
  blockers:string[];
};

type Report={
  gross:Gross;
  net:Net;
  payments:Payments;
  accounting:Accounting;
  settlement:Settlement;
};

type Operation=
  'gross_prepare'|
  'gross_approve'|
  'net_prepare'|
  'net_approve'|
  'payment_prepare'|
  'payment_authorize'|
  'payment_record'|
  'payment_confirm'|
  'journal_prepare'|
  'journal_approve';

type Step={
  operation:Operation;
  title:string;
  role:'CEO'|'COMPTROLLER';
  completed:boolean;
  available:boolean;
};

type Entry={
  deduction:string;
  explanation:string;
  evidence:string;
  date:string;
  method:string;
  reference:string;
  support:string;
};

const titles:Record<Operation,string>={
  gross_prepare:'Prepare gross compensation',
  gross_approve:'Approve gross compensation',
  net_prepare:'Review deductions and prepare net compensation',
  net_approve:'Approve net compensation',
  payment_prepare:'Prepare recipient payments',
  payment_authorize:'Authorize recipient payments',
  payment_record:'Record payment transactions',
  payment_confirm:'Confirm payment settlements',
  journal_prepare:'Prepare payroll settlement journal',
  journal_approve:'Approve payroll settlement journal',
};

const paymentOperations:Partial<
  Record<Operation,PaymentStage>
>={
  payment_prepare:'PREPARE',
  payment_authorize:'AUTHORIZE',
  payment_record:'RECORD',
  payment_confirm:'CONFIRM',
};

function day(){
  const parts=new Intl.DateTimeFormat('en-US',{
    timeZone:'America/New_York',
    year:'numeric',
    month:'2-digit',
    day:'2-digit',
  }).formatToParts(new Date());

  const get=(key:string)=>
    parts.find(part=>part.type===key)?.value||'';

  return `${get('year')}-${get('month')}-${get('day')}`;
}

function cents(value:string):bigint{
  if(
    typeof value!=='string'||
    !/^\d{1,14}\.\d{2}$/.test(value)
  ){
    throw new Error('A compensation amount requires review.');
  }

  return BigInt(value.replace('.',''));
}

function dollars(value:bigint){
  return '$'+
    (value/100n).toLocaleString('en-US')+
    '.'+String(value%100n).padStart(2,'0');
}

function money(value:string|null|undefined){
  return value===null||value===undefined
    ?'Not established'
    :dollars(cents(value));
}

function category(value:string){
  return value==='EMPLOYEE'
    ?'Employee'
    :'Independent contractor';
}

function roleName(value:string){
  return value==='CEO'?'CEO':'Comptroller';
}

function safe(value:unknown){
  if(!value||typeof value!=='object'){
    throw new Error('Financial response requires review.');
  }

  const report=value as Flags;

  if(
    report.development_only!==true||
    report.financial_posting_authorized!==false||
    report.payment_release_authorized!==false||
    report.actual_payment_authorized!==false
  ){
    throw new Error('Payroll safeguards require review.');
  }
}

function validate(report:Report){
  const {gross,net,payments,accounting,settlement}=report;

  for(const record of [
    gross,net,payments,accounting,settlement,
  ]){
    safe(record);

    if(
      !['CEO','COMPTROLLER'].includes(record.actor_role)||
      record.actor_role!==gross.actor_role
    ){
      throw new Error('Management payroll authority differs.');
    }
  }

  const rows=gross.source.obligations;

  if(
    !Array.isArray(rows)||
    rows.length!==gross.source.obligation_count||
    new Set(rows.map(row=>row.source_reference)).size!==rows.length
  ){
    throw new Error('Compensation recipient inventory differs.');
  }

  let employee=0n;
  let contractor=0n;

  for(const row of rows){
    if(row.source_binding.category==='EMPLOYEE'){
      employee+=cents(row.gross_amount);
    }else if(row.source_binding.category==='CONTRACTOR'){
      contractor+=cents(row.gross_amount);
    }else{
      throw new Error('Recipient category requires review.');
    }
  }

  if(
    employee!==cents(gross.source.employee_gross_amount)||
    contractor!==cents(gross.source.contractor_gross_amount)||
    employee+contractor!==cents(gross.source.combined_gross_amount)
  ){
    throw new Error('Gross compensation totals differ.');
  }

  if(net.preparation){
    const calculation=net.preparation.calculation;
    const totals=calculation.totals.COMBINED;

    if(
      !gross.approval||
      calculation.rows.length!==rows.length||
      new Set(
        calculation.rows.map(row=>row.source_reference)
      ).size!==rows.length
    ){
      throw new Error('Net compensation source inventory differs.');
    }

    let deduction=0n;
    let netTotal=0n;

    for(const row of calculation.rows){
      const source=rows.find(
        item=>item.source_reference===row.source_reference
      );

      if(
        !source||
        source.gross_amount!==row.gross_amount||
        source.source_binding.recipient_name!==row.recipient_name||
        source.source_binding.category!==row.category||
        cents(row.gross_amount)!==
          cents(row.deduction_amount)+cents(row.net_amount)
      ){
        throw new Error('Recipient net compensation does not reconcile.');
      }

      deduction+=cents(row.deduction_amount);
      netTotal+=cents(row.net_amount);
    }

    if(
      deduction!==cents(totals.deduction_amount)||
      netTotal!==cents(totals.net_amount)||
      deduction+netTotal!==cents(totals.gross_amount)||
      totals.gross_amount!==gross.source.combined_gross_amount
    ){
      throw new Error('Gross-to-net compensation totals differ.');
    }
  }

  if(net.approval&&!net.preparation){
    throw new Error('Net approval lacks its required preparation.');
  }

  if(payments.source){
    const calculation=net.preparation?.calculation;

    if(
      !net.approval||
      !calculation||
      payments.source.project_id!==gross.source.project_id||
      payments.source.gross_total!==calculation.totals.COMBINED.gross_amount||
      payments.source.deduction_total!==calculation.totals.COMBINED.deduction_amount||
      payments.source.net_total!==calculation.totals.COMBINED.net_amount
    ){
      throw new Error('Approved payment source differs.');
    }

    const positive=calculation.rows.filter(
      row=>cents(row.net_amount)>0n
    );

    if(
      payments.source.rows.length!==positive.length||
      new Set(
        payments.source.rows.map(row=>row.source_reference)
      ).size!==positive.length
    ){
      throw new Error('Payment recipient inventory differs.');
    }

    for(const row of payments.source.rows){
      const source=positive.find(
        item=>item.source_reference===row.source_reference
      );

      if(
        !source||
        row.net_amount!==source.net_amount||
        row.recipient_name!==source.recipient_name||
        row.category!==source.category
      ){
        throw new Error('Payment recipient differs from approved compensation.');
      }
    }

    let previous=true;

    for(const stage of [
      'PREPARE','AUTHORIZE','RECORD','CONFIRM',
    ] as const){
      const evidence=payments.completed_stages[stage];

      if(evidence&&!previous){
        throw new Error('Payment approval sequence differs.');
      }

      if(evidence){
        const stageRows=evidence.content.rows;

        if(
          stageRows.length!==positive.length||
          new Set(
            stageRows.map(row=>row.source_reference)
          ).size!==positive.length
        ){
          throw new Error('Retained payment recipient inventory differs.');
        }

        for(const row of stageRows){
          const source=positive.find(
            item=>item.source_reference===row.source_reference
          );

          if(!source||source.net_amount!==row.net_amount){
            throw new Error('Retained payment amount differs.');
          }

          if(
            (stage==='RECORD'||stage==='CONFIRM')&&
            row.transaction_amount!==row.net_amount
          ){
            throw new Error('Recorded payment amount differs.');
          }

          if(
            stage==='CONFIRM'&&
            row.settled_amount!==row.net_amount
          ){
            throw new Error('Confirmed settlement amount differs.');
          }
        }
      }

      previous=previous&&Boolean(evidence);
    }

    if(payments.lifecycle_complete){
      if(
        !previous||
        payments.confirmed_fictional_settlement_total!==
          payments.source.net_total||
        payments.fictional_recipient_balance!=='0.00'||
        payments.fictional_unremitted_deductions!==
          payments.source.deduction_total
      ){
        throw new Error('Completed payment settlement does not reconcile.');
      }
    }
  }

  if(
    !Array.isArray(settlement.journals)||
    settlement.journals.length>1
  ){
    throw new Error('Settlement journal inventory requires review.');
  }

  for(const journal of settlement.journals){
    let debit=0n;
    let credit=0n;

    for(const line of journal.lines){
      const d=cents(line.debit);
      const c=cents(line.credit);

      if(
        !['1010','2210','2220','2490'].includes(line.account_code)||
        (d>0n)===(c>0n)
      ){
        throw new Error('Settlement journal classification requires review.');
      }

      debit+=d;
      credit+=c;
    }

    if(
      debit!==credit||
      debit!==cents(journal.total_debits)||
      credit!==cents(journal.total_credits)
    ){
      throw new Error('Settlement journal does not balance.');
    }
  }

  return report;
}

function steps(report:Report):Step[]{
  const {gross,net,payments,settlement}=report;
  const journal=settlement.journals[0];

  const values:[
    Operation,'CEO'|'COMPTROLLER',boolean,boolean
  ][]=[
    [
      'gross_prepare','COMPTROLLER',
      Boolean(gross.preparation),
      gross.gross_preparation_available,
    ],
    [
      'gross_approve','CEO',
      Boolean(gross.approval),
      gross.independent_approval_available,
    ],
    [
      'net_prepare','COMPTROLLER',
      Boolean(net.preparation),
      net.net_preparation_available,
    ],
    [
      'net_approve','CEO',
      Boolean(net.approval),
      net.independent_net_approval_available,
    ],
    [
      'payment_prepare','COMPTROLLER',
      Boolean(payments.completed_stages.PREPARE),
      payments.next_stage==='PREPARE'&&payments.next_action_available,
    ],
    [
      'payment_authorize','CEO',
      Boolean(payments.completed_stages.AUTHORIZE),
      payments.next_stage==='AUTHORIZE'&&payments.next_action_available,
    ],
    [
      'payment_record','COMPTROLLER',
      Boolean(payments.completed_stages.RECORD),
      payments.next_stage==='RECORD'&&payments.next_action_available,
    ],
    [
      'payment_confirm','CEO',
      Boolean(payments.completed_stages.CONFIRM),
      payments.next_stage==='CONFIRM'&&payments.next_action_available,
    ],
    [
      'journal_prepare','COMPTROLLER',
      Boolean(journal?.journal_id),
      journal?.preparation_available===true,
    ],
    [
      'journal_approve','CEO',
      settlement.settlement_accounting_complete,
      journal?.approval_available===true,
    ],
  ];

  return values.map(
    ([operation,role,completed,available])=>({
      operation,
      title:titles[operation],
      role,
      completed,
      available:available&&gross.actor_role===role,
    })
  );
}

function paymentRows(
  report:Report,
  operation:Operation,
):PaymentRow[]{
  if(operation==='payment_record'){
    return report.payments.completed_stages.AUTHORIZE?.content.rows||[];
  }

  if(operation==='payment_confirm'){
    return report.payments.completed_stages.RECORD?.content.rows||[];
  }

  if(operation==='payment_authorize'){
    return report.payments.completed_stages.PREPARE?.content.rows||[];
  }

  return report.payments.source?.rows||[];
}

function EvidenceDetails({
  title,
  record,
}:{
  title:string;
  record:Evidence|null;
}){
  if(!record)return null;

  return <details className="vpp-evidence">
    <summary>{title}</summary>
    {record.preparer_role&&
      <p>Prepared by: {roleName(record.preparer_role)}</p>}
    {record.reviewer_role&&
      <p>Reviewed by: {roleName(record.reviewer_role)}</p>}
    {record.prepared_at&&
      <p>Prepared: {new Date(record.prepared_at).toLocaleString()}</p>}
    {record.approved_at&&
      <p>Approved: {new Date(record.approved_at).toLocaleString()}</p>}
    {record.preparation_id&&
      <p>Preparation record: {record.preparation_id}</p>}
    {record.approval_id&&
      <p>Approval record: {record.approval_id}</p>}
  </details>;
}

type PayrollProject7916={
  project_id:string;
  project_code:string;
  msr_id:string;
};

type PayrollDirectory7916={
  projects:PayrollProject7916[];
  development_only:boolean;
  payroll_authorized:boolean;
  financial_posting_authorized:boolean;
  payment_release_authorized:boolean;
};

export function ManagementProcessPayroll6262({
  api,initialProjectId='',
}:{
  api:API;
  initialProjectId?:string;
}){

  const apiRef=useRef(api);
  apiRef.current=api;

  const [directory,setDirectory]=useState<PayrollProject7916[]>([]);
  const [selected,setSelected]=useState(initialProjectId);
  const [directoryLoading,setDirectoryLoading]=useState(true);
  const [directoryError,setDirectoryError]=useState('');
  const [directoryRevision,setDirectoryRevision]=useState(0);
  const [processing,setProcessing]=useState(false);

  useEffect(()=>{
    let active=true;

    setDirectoryLoading(true);
    setDirectoryError('');

    void apiRef.current<PayrollDirectory7916>(
      'customer-payments/shared-project-approvals/?kind=payroll-directory'
    ).then(result=>{
      if(
        result.development_only!==true||
        result.payroll_authorized!==false||
        result.financial_posting_authorized!==false||
        result.payment_release_authorized!==false||
        !Array.isArray(result.projects)
      ){
        throw new Error('Payroll project directory requires review.');
      }

      const ids=new Set<string>();

      for(const row of result.projects){
        if(
          !row.project_id||
          !row.project_code||
          !row.msr_id||
          ids.has(row.project_id)
        ){
          throw new Error('Payroll project identity requires review.');
        }
        ids.add(row.project_id);
      }

      if(active){
        setDirectory(result.projects);
        setSelected(value=>ids.has(value)?value:'');
      }
    }).catch(reason=>{
      if(active){
        setDirectory([]);
        setSelected('');
        setDirectoryError(reason instanceof Error
          ?reason.message
          :'Payroll projects are unavailable.');
      }
    }).finally(()=>{
      if(active)setDirectoryLoading(false);
    });

    return ()=>{active=false;};

  },[directoryRevision]);

  return <>
    <div style={{marginBottom:16}}>
      <label htmlFor="payroll-project-7916">
        <strong>Payroll project</strong>
      </label>
      <div>
        <select
          id="payroll-project-7916"
          value={selected}
          disabled={directoryLoading||processing}
          onChange={event=>setSelected(event.target.value)}
        >
          <option value="">Select a project</option>
          {directory.map(row=>
            <option
              key={row.project_id}
              value={row.project_id}
            >
              {row.project_code}
            </option>
          )}
        </select>
        <button
          type="button"
          disabled={directoryLoading||processing}
          onClick={()=>setDirectoryRevision(value=>value+1)}
        >
          Refresh projects
        </button>
      </div>

      {directoryLoading&&<p>Loading projects...</p>}
      {directoryError&&<p role="alert">{directoryError}</p>}

      {!directoryLoading&&!directoryError&&!selected&&
        <p>Select the project whose Payroll you want to process.</p>
      }
    </div>

    {selected&&!directoryLoading&&!directoryError&&
      directory.some(row=>row.project_id===selected)&&
      <SelectedPayroll7916
        key={selected}
        api={api}
        projectId={selected}
        onProcessing={setProcessing}
      />
    }
  </>;
}


function SelectedPayroll7916({
  api,projectId,onProcessing,
}:{
  api:API;
  projectId:string;
  onProcessing:(value:boolean)=>void;
}){

  const apiRef=useRef(api);
  apiRef.current=api;

  const submitting=useRef(false);

  const [report,setReport]=useState<Report|null>(null);
  const [loading,setLoading]=useState(true);
  const [busy,setBusy]=useState(false);
  const [revision,setRevision]=useState(0);
  const [error,setError]=useState('');
  const [task,setTask]=useState<Operation|null>(null);
  const [entries,setEntries]=useState<Record<string,Entry>>({});
  const [reviewed,setReviewed]=useState(false);
  const [fictional,setFictional]=useState(false);
  const [classified,setClassified]=useState(false);
  const [message,setMessage]=useState<ActionMessage6191|null>(null);

  useEffect(()=>{
    let active=true;

    setReport(null);
    setLoading(true);
    setError('');

    const get=apiRef.current;

    const query='?project_id='+encodeURIComponent(projectId);

    void Promise.all([
      get<Gross>('payroll-obligations/'+query),
      get<Net>('net-payroll/'+query),
      get<Payments>('payroll-payments/'+query),
      get<Accounting>('payroll-accounting/'+query),
      get<Settlement>('payroll-settlement-journals/'+query),
    ]).then(([gross,net,payments,accounting,settlement])=>{
      if(active){

        if(gross.source.project_id!==projectId){
          throw new Error('Selected Payroll project differs.');
        }

        if(
          payments.source&&
          payments.source.project_id!==projectId
        ){
          throw new Error('Selected payment project differs.');
        }

        setReport(validate({
          gross,net,payments,accounting,settlement,
        }));
      }
    }).catch(reason=>{
      if(active){
        setError(reason instanceof Error
          ?reason.message
          :'Unable to load payroll records.');
      }
    }).finally(()=>{
      if(active)setLoading(false);
    });

    return ()=>{active=false;};
  },[revision,projectId]);

  const allSteps=report?steps(report):[];

  const next=allSteps.find(
    step=>!step.completed
  );

  const project=report?.gross.source.project_code||'Payroll';

  const netTotals=report?.net.preparation?.calculation.totals.COMBINED;

  const journal=report?.settlement.journals[0];

  function begin(operation:Operation){
    if(
      !report||busy||
      next?.operation!==operation||
      !next.available
    )return;

    const data:Record<string,Entry>={};

    const rows=operation==='net_prepare'
      ?report.gross.source.obligations
      :paymentRows(report,operation);

    for(const row of rows){
      data[row.source_reference]={
        deduction:'',
        explanation:'',
        evidence:'',
        date:day(),
        method:'',
        reference:'',
        support:'',
      };
    }

    setEntries(data);
    setTask(operation);
    setReviewed(false);
    setFictional(false);
    setClassified(false);
    setMessage(null);

    requestAnimationFrame(()=>{
      document.getElementById(
        'vpp-action-6262'
      )?.scrollIntoView({
        block:'start',
        behavior:'smooth',
      });
    });
  }

  function update(
    reference:string,
    field:keyof Entry,
    value:string,
  ){
    setEntries(current=>({
      ...current,
      [reference]:{
        ...current[reference],
        [field]:value,
      },
    }));
  }

  function requiredEntry(
    reference:string,
    field:keyof Entry,
    label:string,
    type:'text'|'date'|'number'='text',
  ){
    return <label>
      {label}
      <input
        required
        type={type}
        min={type==='number'?'0':undefined}
        step={type==='number'?'0.01':undefined}
        maxLength={type==='text'?150:undefined}
        value={entries[reference]?.[field]||''}
        onChange={event=>update(
          reference,field,event.target.value
        )}
      />
    </label>;
  }

  function enteredAmount(value:string){
    if(!/^\d{1,10}(?:\.\d{1,2})?$/.test(value)){
      throw new Error('Enter an explicit deduction amount, including zero if applicable.');
    }

    const [whole,fraction='']=value.split('.');

    return `${BigInt(whole).toString()}.${fraction.padEnd(2,'0')}`;
  }

  async function submit(){
    if(
      !report||!task||
      task!==next?.operation||
      !next.available||
      !reviewed||!fictional||
      busy||submitting.current||
      (task==='journal_prepare'&&!classified)
    )return;

    submitting.current=true;
    setBusy(true);
    onProcessing(true);

    const operation=task;

    if(
      ['journal_prepare','journal_approve'].includes(operation)
    ){
      submitting.current=false;
      setBusy(false);
      onProcessing(false);
      setError(
        'Use Corporate Accounting for journal operations until project binding is complete.'
      );
      return;
    }

    const common={
      reviewed:true,
      fictional_confirmed:true,
    };

    try{
      let endpoint:string;
      let payload:Record<string,unknown>;

      if(operation==='gross_prepare'){
        endpoint='payroll-obligations/';

        payload={
          ...common,
          operation:'prepare',
          expected_source_digest:report.gross.source_digest,
        };

      }else if(operation==='gross_approve'){
        endpoint='payroll-obligations/';

        payload={
          ...common,
          operation:'approve',
          expected_preparation_digest:
            report.gross.preparation?.preparation_digest,
        };

      }else if(operation==='net_prepare'){
        endpoint='net-payroll/';

        payload={
          ...common,
          operation:'prepare',
          expected_gross_approval_digest:
            report.gross.approval?.approval_digest,
          entries:report.gross.source.obligations.map(row=>{
            const item=entries[row.source_reference];
            const deduction=enteredAmount(item.deduction);

            if(cents(deduction)>cents(row.gross_amount)){
              throw new Error('Deductions cannot exceed gross compensation.');
            }

            return {
              source_reference:row.source_reference,
              deduction_amount:deduction,
              deduction_explanation:item.explanation.trim(),
              deduction_evidence_reference:item.evidence.trim(),
              fictional_due_date:item.date,
            };
          }),
        };

      }else if(operation==='net_approve'){
        endpoint='net-payroll/';

        payload={
          ...common,
          operation:'approve',
          expected_preparation_digest:
            report.net.preparation?.preparation_digest,
        };

      }else if(operation==='journal_prepare'){
        endpoint='payroll-settlement-journals/';

        payload={
          ...common,
          expected_source_digest:journal?.source_digest,
          classifications_confirmed:true,
        };

      }else if(operation==='journal_approve'){
        endpoint='corporate-accounting/';

        payload={
          ...common,
          operation:'approve_journal',
          journal_id:journal?.journal_id,
          expected_journal_digest:journal?.journal_digest,
        };

      }else{
        endpoint='payroll-payments/';

        const stage=paymentOperations[operation];

        if(!stage){
          throw new Error('Unrecognized payroll payment action.');
        }

        const rows=paymentRows(report,operation);

        const evidence=stage==='AUTHORIZE'
          ?[]
          :rows.map(row=>{
            const item=entries[row.source_reference];

            if(stage==='PREPARE'){
              return {
                source_reference:row.source_reference,
                payment_method:item.method,
                proposed_payment_date:item.date,
                preparation_reference:item.reference.trim(),
              };
            }

            if(stage==='RECORD'){
              return {
                source_reference:row.source_reference,
                amount:row.net_amount,
                payment_method:row.payment_method,
                payment_date:item.date,
                transaction_reference:item.reference.trim(),
                supporting_reference:item.support.trim(),
              };
            }

            return {
              source_reference:row.source_reference,
              amount:row.transaction_amount,
              settlement_date:item.date,
              bank_reference:item.reference.trim(),
              supporting_reference:item.support.trim(),
            };
          });

        payload={
          ...common,
          stage,
          expected_previous_digest:
            report.payments.expected_previous_digest,
          entries:evidence,
        };
      }

      setMessage({
        kind:'pending',
        title:'Saving fictional payroll record',
        project,
        detail:titles[operation],
        next:'Keep this workspace open until the result is confirmed.',
      });

      if([
        'payroll-obligations/',
        'net-payroll/',
        'payroll-payments/',
      ].includes(endpoint)){

        if(report.gross.source.project_id!==projectId){
          throw new Error('Payroll project changed. Refresh and review.');
        }

        payload={
          ...payload,
          project_id:projectId,
        };
      }

      const result=await apiRef.current<
        Record<string,unknown>
      >(endpoint,'POST',payload);

      if(
        result.development_only!==true||
        result.financial_posting_authorized!==false||
        result.payment_release_authorized!==false
      ){
        throw new Error('Saved financial response requires review.');
      }

      const expectedStatus:Partial<
        Record<Operation,string>
      >={
        gross_prepare:'AWAITING_INDEPENDENT_APPROVAL',
        gross_approve:'APPROVED_FICTIONAL_GROSS_OBLIGATION',
        net_prepare:'AWAITING_INDEPENDENT_NET_REVIEW',
        net_approve:'APPROVED_FICTIONAL_NET_COMPENSATION',
        journal_prepare:'AWAITING_INDEPENDENT_APPROVAL',
        journal_approve:'APPROVED_FICTIONAL',
      };

      if(
        expectedStatus[operation]&&
        result.status!==expectedStatus[operation]
      ){
        throw new Error('Saved record status requires review.');
      }

      if(paymentOperations[operation]){
        const completed=result.completed_stages as
          Record<string,unknown>|undefined;

        if(!completed?.[paymentOperations[operation]!]){
          throw new Error('Payment evidence requires review.');
        }
      }

      if(
        (operation==='journal_prepare'||operation==='journal_approve')&&
        (
          result.source_reference!==journal?.source_reference||
          result.total_debits!==journal?.total_debits||
          result.total_credits!==journal?.total_credits||
          result.included_in_fictional_ledger!==
            (operation==='journal_approve')
        )
      ){
        throw new Error('Saved settlement journal requires review.');
      }

      setMessage({
        kind:'success',
        title:'Fictional payroll record saved',
        project,
        detail:titles[operation]+' completed.',
        next:operation==='journal_approve'
          ?'Review the reconciled financial statements.'
          :'Refresh payroll records and follow the next available step.',
      });

    }catch(reason){
      setMessage({
        kind:'error',
        title:'Payroll action not confirmed',
        project,
        detail:reason instanceof Error
          ?reason.message
          :'The payroll action could not be confirmed.',
        next:'Review the refreshed payroll records before trying again.',
      });

    }finally{
      submitting.current=false;
      onProcessing(false);
      setBusy(false);
      setTask(null);
      setRevision(value=>value+1);
    }
  }

  return <section className="vpp-workspace">

    <ActionConfirmation6191
      message={message}
      onDismiss={()=>setMessage(null)}
    />

    <div className="vpp-heading">
      <h2>Process Payroll</h2>
      <button
        type="button"
        className="quiet"
        disabled={loading||busy||task!==null}
        onClick={()=>setRevision(value=>value+1)}>
        Refresh payroll records
      </button>
    </div>

    <p className="vpp-notice">
      <strong>Fictional development activity only.</strong>
      {' '}No actual payroll, withholding calculation,
      bank payment or financial posting is authorized.
    </p>

    {busy ?
      <ProcessingBanner6279
        title="Processing your payroll request..."
        detail="VERIDIAN is processing your selected payroll action."
      /> : loading ?
      <ProcessingBanner6279
        title="Preparing your payroll workspace..."
        detail="VERIDIAN is checking payroll records and outstanding responsibilities."
      /> : null}

    {error&&<div role="alert" className="vpp-error">
      <strong>Payroll records require review.</strong>
      <p>{error}</p>
    </div>}

    {report&&<>

      <h3>Project {project}</h3>

      <div className="vpp-summary">
        <div>
          <span>Source gross compensation</span>
          <strong>{money(report.gross.source.combined_gross_amount)}</strong>
        </div>
        <div>
          <span>Fictional deductions</span>
          <strong>{money(netTotals?.deduction_amount)}</strong>
        </div>
        <div>
          <span>Fictional net compensation</span>
          <strong>{money(netTotals?.net_amount)}</strong>
        </div>
        <div>
          <span>Confirmed fictional settlements</span>
          <strong>{money(
            report.payments.confirmed_fictional_settlement_total
          )}</strong>
        </div>
      </div>

      {netTotals&&!report.net.approval&&
        <p className="muted">
          Net amounts are prepared but awaiting independent approval.
        </p>}

      <div className="vpp-next">
        <strong>{next?'Next action':'Payroll processing complete'}</strong>

        {next?<>

          <h3>{next.title}</h3>

          {!next.available&&
            <p>{
              report.gross.actor_role!==next.role
                ?'Awaiting '+roleName(next.role)+' action.'
                :'Required source records or approvals are not ready.'
            }</p>
          }

          {next.operation.startsWith('journal_')&&
            !next.available&&
            <>
              {(journal?.blockers||[]).map((item,index)=>
                <p key={index}>{item}</p>
              )}

              {!report.accounting.original_compensation_accruals_approved&&
                <p>
                  Complete and approve the original compensation
                  journals in Corporate Accounting first.
                </p>}
            </>
          }

          {next.available&&task===null&&
            <button type="button" disabled={busy}
              onClick={()=>begin(next.operation)}>
              {next.title}
            </button>
          }

        </>:<p>
          Recipient payments and their accounting journal
          have been independently approved.
          Unremitted deductions remain a separate liability.
        </p>}
      </div>

      <h3>Recipient compensation</h3>

      <div className="vpp-table-wrap">
        <table className="vpp-table">
          <thead>
            <tr>
              <th>Recipient</th>
              <th>Category</th>
              <th>Gross</th>
              <th>Deductions</th>
              <th>Net</th>
              <th>Confirmed settlement</th>
            </tr>
          </thead>
          <tbody>
            {report.gross.source.obligations.map(row=>{
              const net=report.net.preparation?.calculation.rows.find(
                item=>item.source_reference===row.source_reference
              );

              const settled=report.payments.completed_stages.CONFIRM
                ?.content.rows.find(
                  item=>item.source_reference===row.source_reference
                );

              return <tr key={row.source_reference}>
                <th scope="row">{row.source_binding.recipient_name}</th>
                <td>{category(row.source_binding.category)}</td>
                <td>{money(row.gross_amount)}</td>
                <td>{money(net?.deduction_amount)}</td>
                <td>{money(net?.net_amount)}</td>
                <td>{money(settled?.settled_amount)}</td>
              </tr>;
            })}
          </tbody>
        </table>
      </div>

      {task&&<section
        id="vpp-action-6262"
        className="vpp-action">

        <h3>{titles[task]}</h3>

        <form onSubmit={event=>{
          event.preventDefault();
          void submit();
        }}>

          <fieldset disabled={busy}>

            <legend>Review and confirm</legend>

            {task==='net_prepare'&&<>

              <p>
                Enter an explicit fictional deduction for every
                recipient. Do not enter actual withholding information.
                Evidence references must begin with TEST-.
              </p>

              {report.gross.source.obligations.map(row=>
                <section className="vpp-recipient"
                  key={row.source_reference}>

                  <h4>{row.source_binding.recipient_name}</h4>
                  <p>
                    {category(row.source_binding.category)}
                    {' | Gross: '+money(row.gross_amount)}
                  </p>

                  <div className="vpp-fields">
                    {requiredEntry(
                      row.source_reference,'deduction',
                      'Fictional deduction amount','number'
                    )}

                    {requiredEntry(
                      row.source_reference,'date',
                      'Fictional payment due date','date'
                    )}

                    {requiredEntry(
                      row.source_reference,'evidence',
                      'Fictional deduction evidence reference'
                    )}

                    <label>
                      Deduction explanation
                      <textarea required maxLength={1000}
                        value={entries[row.source_reference]?.explanation||''}
                        onChange={event=>update(
                          row.source_reference,
                          'explanation',
                          event.target.value,
                        )}/>
                    </label>
                  </div>
                </section>
              )}

            </>}

            {task==='net_approve'&&
              report.net.preparation?.calculation.rows.map(row=>
                <section className="vpp-recipient"
                  key={row.source_reference}>
                  <h4>{row.recipient_name}</h4>
                  <p>
                    Gross: {money(row.gross_amount)}
                    {' | Deductions: '+money(row.deduction_amount)}
                    {' | Net: '+money(row.net_amount)}
                  </p>
                  <p>Due: {row.fictional_due_date}</p>
                  <p>{row.deduction_explanation}</p>
                  <p>Evidence: {row.deduction_evidence_reference}</p>
                </section>
              )
            }

            {task.startsWith('payment_')&&<>

              <p>
                Payment references must begin with TEST-PAYROLL-.
                These actions retain fictional evidence only.
              </p>

              {paymentRows(report,task).map(row=>
                <section className="vpp-recipient"
                  key={row.source_reference}>
                  <h4>{row.recipient_name}</h4>
                  <p>Net payment: <strong>{money(row.net_amount)}</strong></p>

                  {row.payment_method&&
                    <p>Method: {row.payment_method}</p>}

                  {row.proposed_payment_date&&
                    <p>Proposed date: {row.proposed_payment_date}</p>}

                  {row.preparation_reference&&
                    <p>Preparation: {row.preparation_reference}</p>}

                  {row.transaction_reference&&
                    <p>Transaction: {row.transaction_reference}</p>}

                  {row.transaction_supporting_reference&&
                    <p>Evidence: {row.transaction_supporting_reference}</p>}

                  {row.payment_date&&
                    <p>Recorded payment date: {row.payment_date}</p>}

                  {task!=='payment_authorize'&&
                    <div className="vpp-fields">

                      {task==='payment_prepare'&&<label>
                        Payment method
                        <select required
                          value={entries[row.source_reference]?.method||''}
                          onChange={event=>update(
                            row.source_reference,
                            'method',
                            event.target.value,
                          )}>
                          <option value="">Select method</option>
                          <option value="ACH">ACH</option>
                          <option value="CHECK">Check</option>
                        </select>
                      </label>}

                      {requiredEntry(
                        row.source_reference,
                        'date',
                        task==='payment_prepare'
                          ?'Proposed payment date'
                          :task==='payment_record'
                            ?'Payment transaction date'
                            :'Settlement date',
                        'date'
                      )}

                      {requiredEntry(
                        row.source_reference,
                        'reference',
                        task==='payment_prepare'
                          ?'Preparation reference'
                          :task==='payment_record'
                            ?'Transaction reference'
                            :'Bank settlement reference'
                      )}

                      {task!=='payment_prepare'&&requiredEntry(
                        row.source_reference,
                        'support',
                        'Supporting evidence reference'
                      )}
                    </div>}
                </section>
              )}

            </>}

            {task.startsWith('journal_')&&journal&&<>

              <p>Accounting date: {journal.accounting_date}</p>

              <p>
                This journal settles existing compensation
                liabilities. It does not record another expense.
              </p>

              <div className="vpp-table-wrap">
                <table className="vpp-table">
                  <thead>
                    <tr>
                      <th>Account</th>
                      <th>Debit</th>
                      <th>Credit</th>
                    </tr>
                  </thead>
                  <tbody>
                    {journal.lines.map((line,index)=>
                      <tr key={index}>
                        <td>
                          {line.account_code+' '+line.account_name}
                          <small>{line.description}</small>
                        </td>
                        <td>{money(line.debit)}</td>
                        <td>{money(line.credit)}</td>
                      </tr>
                    )}
                  </tbody>
                  <tfoot>
                    <tr>
                      <th>Total</th>
                      <th>{money(journal.total_debits)}</th>
                      <th>{money(journal.total_credits)}</th>
                    </tr>
                  </tfoot>
                </table>
              </div>

            </>}

            <label className="vpp-check">
              <input type="checkbox"
                checked={reviewed}
                onChange={event=>setReviewed(event.target.checked)}/>
              <span>I reviewed the source records and financial amounts for this action.</span>
            </label>

            <label className="vpp-check">
              <input type="checkbox"
                checked={fictional}
                onChange={event=>setFictional(event.target.checked)}/>
              <span>I confirm this is fictional development activity only.</span>
            </label>

            {task==='journal_prepare'&&
              <label className="vpp-check">
                <input type="checkbox"
                  checked={classified}
                  onChange={event=>setClassified(event.target.checked)}/>
                <span>
                  I confirm the provisional cash and deduction
                  liability classifications and no additional
                  compensation expense.
                </span>
              </label>
            }

            <div className="vpp-buttons">
              <button type="submit"
                disabled={
                  busy||!reviewed||!fictional||
                  (task==='journal_prepare'&&!classified)
                }>
                {busy?'Saving...':titles[task]}
              </button>

              <button type="button" className="quiet"
                disabled={busy}
                onClick={()=>setTask(null)}>
                Cancel
              </button>
            </div>

          </fieldset>
        </form>
      </section>}

      <details className="vpp-progress" open>
        <summary>
          Payroll progress
          {' - '+allSteps.filter(step=>step.completed).length}
          {' of '+allSteps.length+' complete'}
        </summary>

        <ol>
          {allSteps.map(step=>
            <li key={step.operation}
              className={step.completed?'vpp-done':
                step.operation===next?.operation?'vpp-current':''}>
              <span>{step.title}</span>
              <small>{
                step.completed?'Complete':
                step.operation===next?.operation
                  ?'Next - '+roleName(step.role)
                  :'Pending - '+roleName(step.role)
              }</small>
            </li>
          )}
        </ol>
      </details>

      <section className="vpp-reconciliation">
        <h3>Payroll and accounting reconciliation</h3>

        <dl>
          <dt>Remaining fictional recipient balance</dt>
          <dd>{money(report.payments.fictional_recipient_balance)}</dd>

          <dt>Unremitted fictional deductions</dt>
          <dd>{money(report.payments.fictional_unremitted_deductions)}</dd>

          <dt>Original compensation journals approved</dt>
          <dd>{report.accounting.original_compensation_accruals_approved
            ?'Yes':'Not yet'}</dd>

          <dt>Payroll settlement journal approved</dt>
          <dd>{report.settlement.settlement_accounting_complete
            ?'Yes':'Not yet'}</dd>

          <dt>Actual payroll payable</dt>
          <dd>Not established</dd>

          <dt>Actual payments</dt>
          <dd>Not authorized</dd>
        </dl>
      </section>

      <details className="vpp-evidence">
        <summary>View retained payroll evidence</summary>

        <EvidenceDetails
          title="Gross compensation preparation"
          record={report.gross.preparation}/>

        <EvidenceDetails
          title="Independent gross compensation approval"
          record={report.gross.approval}/>

        <EvidenceDetails
          title="Net compensation preparation"
          record={report.net.preparation}/>

        <EvidenceDetails
          title="Independent net compensation approval"
          record={report.net.approval}/>

        {Object.entries(report.payments.completed_stages).map(
          ([stage,evidence])=>
            <details className="vpp-evidence" key={stage}>
              <summary>{
                stage==='PREPARE'?'Payment preparation':
                stage==='AUTHORIZE'?'Payment authorization':
                stage==='RECORD'?'Payment transactions':
                'Confirmed settlements'
              }</summary>

              <p>Recorded by: {roleName(evidence.actor_role)}</p>
              <p>Evidence record: {evidence.evidence_id}</p>

              {evidence.content.rows.map(row=>
                <div className="vpp-recipient"
                  key={row.source_reference}>
                  <strong>{row.recipient_name}</strong>
                  <p>{money(row.net_amount)}</p>
                  {row.preparation_reference&&
                    <p>Preparation: {row.preparation_reference}</p>}
                  {row.transaction_reference&&
                    <p>Transaction: {row.transaction_reference}</p>}
                  {row.bank_reference&&
                    <p>Settlement: {row.bank_reference}</p>}
                  {row.settlement_date&&
                    <p>Date: {row.settlement_date}</p>}
                </div>
              )}
            </details>
        )}

        {journal?.journal_id&&
          <p>Settlement accounting journal: {journal.journal_id}</p>}
      </details>

    </>}

  </section>;
}
