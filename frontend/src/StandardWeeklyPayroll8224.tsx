import {useState,useEffect} from 'react';
import {
  PersonalPayrollReadiness,
  type ReadinessProject,
} from './PayrollReadiness8220';

type API=<T>(path:string,method?:string,data?:unknown)=>Promise<T>;
type Contribution=ReadinessProject&{
  gross_amount:string;approval_date:string;carry_forward:boolean;
};
type Recipient={
  identity_type:string;identity_id:string;recipient_name:string;
  gross_amount:string;project_details:Contribution[];
};
type Entry={
  identity_type:string;identity_id:string;payment_method:string;
  deduction_amount:string;deduction_explanation:string;
  deduction_evidence_reference:string;payment_due_date:string;
};
type Calculated=Recipient&Entry&{
  net_amount:string;fictional_due_date:string;
};
type Excluded=ReadinessProject&{reason:string;detail?:string};
type PaymentRow={
  source_reference:string;recipient_name:string;net_amount:string;
  payment_method?:string;proposed_payment_date?:string;
  payment_date?:string;transaction_reference?:string;
  bank_reference?:string;
};
type Settlement={
  proposal:{
    proposal_digest:string;accounting_date:string;
    lines:{account_code:string;description:string;debit:string;credit:string}[];
  };
  journal:{
    journal_digest:string;approval_available:boolean;
    included_in_fictional_ledger:boolean;approval?:{authorization_basis?:string}|null;
  }|null;
};
type Workspace={
  period_start:string;period_end:string;period_closed:boolean;payroll_date:string;suggested_payment_due_date:string;
  status:string;actor_role:string;expected_digest:string|null;
  actions:string[];blockers:string[];return_reason:string|null;
  inventory:{
    inventory_digest:string;project_count:number;recipient_count:number;
    combined_gross_amount:string;recipients:Recipient[];
    excluded_projects:Excluded[];review_required:Excluded[];
  };
  calculation:{
    shared_due_date:string;rows:Calculated[];
    totals:{COMBINED:{
      gross_amount:string;deduction_amount:string;net_amount:string;
    }};
  }|null;
  payment:{
    next_stage:string|null;rows:PaymentRow[];
    net_total:string;lifecycle_complete:boolean;action_available:boolean;
  }|null;
  settlements:Settlement[];
};

const endpoint='standard-weekly-payroll/';
const money=(v:string|number)=>Number(v).toLocaleString(
  'en-US',{style:'currency',currency:'USD'}
);
const key=(r:Recipient)=>r.identity_type+':'+r.identity_id;
const today=()=>new Intl.DateTimeFormat('en-CA',{
  timeZone:'America/New_York',year:'numeric',month:'2-digit',day:'2-digit'
}).format(new Date());

function lastSunday(){
  const d=new Date(today()+'T12:00:00Z');
  d.setUTCDate(d.getUTCDate()-(d.getUTCDay()||7));
  return d.toISOString().slice(0,10);
}

const statusLabels:Record<string,string>={
  NOT_PREPARED:'Not prepared',
  PREPARE:'Awaiting CEO approval',
  RETURN:'Returned for correction',
  APPROVE:'Payroll approved',
  PAY_PREPARE:'Awaiting payment authorization',
  PAY_AUTHORIZE:'Awaiting transaction recording',
  PAY_RECORD:'Awaiting bank settlement confirmation',
  PAY_CONFIRM:'Bank settlement confirmed',
  SETTLEMENT_APPROVED:'Settlement accounting complete',
};
const paymentLabels:Record<string,string>={
  PREPARE:'Prepare recipient payments',
  AUTHORIZE:'Independently authorize payments',
  RECORD:'Record recipient transactions',
  CONFIRM:'Independently confirm bank settlement',
};
const excludedLabels:Record<string,string>={
  EXISTING_WEEKLY_PAYROLL:'Already assigned to weekly payroll',
  EXISTING_INDIVIDUAL_PAYROLL:'Existing individual payroll',
  PROJECT_NOT_YET_ELIGIBLE:'Project requirements outstanding',
  APPROVED_AFTER_PAY_PERIOD:'Eligible after selected pay period',
  PROJECT_STATUS_REQUIRES_REVIEW:'Project requires review',
  SOURCE_REQUIRES_REVIEW:'Compensation source requires review',
};

function nextResponsibility(s:Workspace){
  if(s.status==='SETTLEMENT_APPROVED')return 'Complete';
  if(s.payment?.lifecycle_complete){
    if(s.settlements.some(x=>!x.journal))return 'Comptroller — review settlement accounting';
    if(s.settlements.some(x=>!x.journal?.included_in_fictional_ledger))return 'CEO — approve settlement journal';
  }
  const labels:Record<string,string>={
    NOT_PREPARED:'Comptroller — prepare weekly payroll',
    RETURN:'Comptroller — correct payroll',
    PREPARE:'CEO — approve or return payroll',
    APPROVE:'Comptroller — prepare payments',
    PAY_PREPARE:'CEO — authorize payments',
    PAY_AUTHORIZE:'Comptroller — record transactions',
    PAY_RECORD:'CEO — confirm bank settlement',
  };
  return labels[s.status]||'Review retained workflow status';
}

export function StandardWeeklyPayroll8224({api,initialWeekEnd=''}:{api:API;initialWeekEnd?:string}){
  const [week,setWeek]=useState(()=>initialWeekEnd||lastSunday());
  const [query,setQuery]=useState(()=>initialWeekEnd||lastSunday());
  const [revision,setRevision]=useState(0);
  const [state,setState]=useState<Workspace|null>(null);
  const [busy,setBusy]=useState(false);
  const [error,setError]=useState('');
  const [notice,setNotice]=useState('');
  const [confirmed,setConfirmed]=useState(false);
  const [reason,setReason]=useState('');
  const [due,setDue]=useState(today);
  const [entries,setEntries]=useState<Entry[]>([]);
  const [paymentEntries,setPaymentEntries]=useState<{
    source_reference:string;date:string;reference:string;supporting_reference:string;
  }[]>([]);
  const [selected,setSelected]=useState<ReadinessProject|null>(null);

  function adopt(s:Workspace){
    setState(s);setConfirmed(false);setReason('');
    const prior=s.calculation;
    const date=prior?.shared_due_date||s.suggested_payment_due_date;
    setDue(s.actions.includes("revise")&&date<s.suggested_payment_due_date?s.suggested_payment_due_date:date);

    setEntries(s.inventory.recipients.map(r=>{
      const p=prior?.rows.find(row=>key(row)===key(r));
      return {
        identity_type:r.identity_type,identity_id:r.identity_id,
        payment_method:p?.payment_method||'ACH',
        deduction_amount:p?.deduction_amount||'0.00',
        deduction_explanation:p?.deduction_explanation||'',
        deduction_evidence_reference:p?.deduction_evidence_reference||'',
        payment_due_date:p?.fictional_due_date!==date?p?.fictional_due_date||'':'',
      };
    }));

    setPaymentEntries((s.payment?.rows||[]).map(r=>({
      source_reference:r.source_reference,
      date:s.payment?.next_stage==='CONFIRM'
        ?r.payment_date||s.payroll_date
        :(r.proposed_payment_date&&r.proposed_payment_date>s.payroll_date?r.proposed_payment_date:s.payroll_date),
      reference:'',
      supporting_reference:'',
    })));
  }

  useEffect(()=>{
    let live=true;
    setBusy(true);setError('');setState(null);setNotice('');
    void api<Workspace>(endpoint+'?week_end='+encodeURIComponent(query))
      .then(s=>{if(live)adopt(s);})
      .catch(e=>{if(live)setError(String(e.message||e));})
      .finally(()=>{if(live)setBusy(false);});
    return ()=>{live=false;};
  },[api,query,revision]);

  async function run(action:string,digest:string,extra:Record<string,unknown>={}){
    if(!state)return;
    setBusy(true);setError('');setNotice('');
    try{
      const next=await api<Workspace>(endpoint,'POST',{
        week_end:state.period_end,action,expected_digest:digest,
        reviewed:confirmed,fictional_confirmed:confirmed,...extra,
      });
      adopt(next);
      setNotice('Week ending '+next.period_end+' — '+
        (statusLabels[next.status]||next.status)+
        (next.calculation?' — '+money(next.calculation.totals.COMBINED.net_amount)+' net':'')+
        (next.status==='SETTLEMENT_APPROVED'
          ?'. Payroll complete. No further payroll action is required.'
          :'. Next: '+nextResponsibility(next)+'.'));
    }catch(e){setError((e as Error).message);}
    finally{setBusy(false);}
  }

  function update(i:number,k:keyof Entry,v:string){
    setEntries(old=>old.map((e,j)=>{
      if(i!==j)return e;
      const next={...e,[k]:v};
      if(k==='deduction_amount'&&Number(v)===0){
        next.deduction_explanation='';next.deduction_evidence_reference='';
      }
      return next;
    }));
    setConfirmed(false);
  }

  function updatePayment(i:number,k:'date'|'reference'|'supporting_reference',v:string){
    setPaymentEntries(old=>old.map((e,j)=>j===i?{...e,[k]:v}:e));
    setConfirmed(false);
  }

  const s=state;
  const actions=s?.actions||[];
  const editing=actions.includes('prepare')||actions.includes('revise');
  const stage=s?.payment?.next_stage;
  const sunday=Boolean(week)&&new Date(week+'T12:00:00Z').getUTCDay()===0;
  const validEntries=Boolean(due&&due>=(s?.suggested_payment_due_date||today()))&&entries.every((e,i)=>
    /^\d{1,12}(\.\d{1,2})?$/.test(e.deduction_amount)
    &&Number(e.deduction_amount)<=Number(s?.inventory.recipients[i]?.gross_amount||0)
    &&(!e.payment_due_date||e.payment_due_date>=(s?.suggested_payment_due_date||today()))
    &&(Number(e.deduction_amount)===0||
      Boolean(e.deduction_explanation.trim())&&e.deduction_evidence_reference.startsWith('TEST-'))
  );
  const paymentReady=stage!=='RECORD'&&stage!=='CONFIRM'||paymentEntries.every(e=>
    Boolean(e.date)&&(stage!=='RECORD'||e.reference.startsWith('TEST-'))
  );

  return <section className="management-section-6113">
    <h2>Consolidated weekly payroll</h2>
    <form className="actions" onSubmit={e=>{
      e.preventDefault();setQuery(week);setRevision(v=>v+1);
    }}>
      <label>Week ending (Sunday)
        <input type="date" value={week} onChange={e=>setWeek(e.target.value)}/>
      </label>
      <button disabled={busy||!sunday}>View payroll week</button>
    </form>
    {!sunday&&<p role="status">Select a Sunday to close the Monday–Sunday reporting period.</p>}
    {busy&&<p role="status">Loading weekly payroll…</p>}
    {error&&<p role="alert">{error}</p>}
    {notice&&<div role="status" style={{background:'#087F75',color:'white',padding:14,borderRadius:6}}>{notice}</div>}

    {s&&<>
      <div style={{borderLeft:'5px solid #087F75',padding:'12px 16px',margin:'16px 0'}}>
        <strong>{s.period_start} through {s.period_end}</strong>
        <h3>{statusLabels[s.status]||s.status}</h3>
        <p><strong>Next responsibility:</strong> {nextResponsibility(s)}</p>
        <p>{s.inventory.project_count} projects · {s.inventory.recipient_count} recipients ·
          <strong> {money(s.inventory.combined_gross_amount)} gross</strong>
        </p>
      </div>

      {s.blockers.map(v=><p key={v} role="status">{v}</p>)}
      {s.return_reason&&<p role="status"><strong>Correction required:</strong> {s.return_reason}</p>}

      <div className="management-table-6113" style={{overflowX:'auto'}}>
        <table><thead><tr><th>Recipient</th><th>Project earnings</th><th>Gross</th></tr></thead>
          <tbody>{s.inventory.recipients.map(r=><tr key={key(r)}>
            <td>{r.recipient_name}</td>
            <td><details><summary>{r.project_details.length} project(s)</summary>
              {r.project_details.map(p=><div key={p.project_id}>
                <button className="quiet" onClick={()=>setSelected(p)}>{p.project_code}</button>
                {' — '+money(p.gross_amount)}{p.carry_forward?' (carried forward)':''}
              </div>)}
            </details></td>
            <td>{money(r.gross_amount)}</td>
          </tr>)}</tbody>
        </table>
      </div>

      {editing&&<>
        <h3>Prepare weekly payroll</h3>
        <label>Shared payment due date
          <input type="date" min={s.suggested_payment_due_date} value={due} onChange={e=>{setDue(e.target.value);setConfirmed(false);}}/>
        </label>
        {entries.map((e,i)=><fieldset key={e.identity_type+':'+e.identity_id}>
          <legend>{s.inventory.recipients[i].recipient_name}</legend>
          <label>Deduction
            <input type="number" min="0" step=".01" max={s.inventory.recipients[i].gross_amount}
              value={e.deduction_amount} onChange={x=>update(i,'deduction_amount',x.target.value)}/>
          </label>
          {Number(e.deduction_amount)>0&&<>
            <label>Deduction explanation <input value={e.deduction_explanation}
              onChange={x=>update(i,'deduction_explanation',x.target.value)}/></label>
            <label>Evidence reference (TEST-) <input value={e.deduction_evidence_reference}
              onChange={x=>update(i,'deduction_evidence_reference',x.target.value)}/></label>
          </>}
          <label>Payment method <select value={e.payment_method} onChange={x=>update(i,'payment_method',x.target.value)}>
            <option value="ACH">ACH</option><option value="CHECK">Check</option>
          </select></label>
          <label>Different due date (optional — otherwise shared date)
            <input type="date" min={s.suggested_payment_due_date} value={e.payment_due_date}
              onChange={x=>update(i,'payment_due_date',x.target.value)}/>
          </label>
        </fieldset>)}
        <section style={{
          background:'#F7F8F5',
          border:'1px solid #ccd8d5',
          borderRadius:8,
          padding:16,
          marginBlock:16
        }}>
          <h4>Payroll preparation preview</h4>
          <div className="management-table-6113">
            <table>
              <thead><tr>
                <th>Recipient</th>
                <th>Gross</th>
                <th>Deduction</th>
                <th>Expected net</th>
              </tr></thead>
              <tbody>{entries.map((entry,i)=>{
                const recipient=s.inventory.recipients[i];
                return <tr key={entry.identity_type+':'+entry.identity_id}>
                  <td>{recipient.recipient_name}</td>
                  <td>{money(recipient.gross_amount)}</td>
                  <td>{money(Number(entry.deduction_amount)||0)}</td>
                  <td>{money(Number(recipient.gross_amount)-(Number(entry.deduction_amount)||0))}</td>
                </tr>;
              })}</tbody>
              <tfoot><tr>
                <th>Total</th>
                <th>{money(s.inventory.combined_gross_amount)}</th>
                <th>{money(entries.reduce((sum,e)=>sum+(Number(e.deduction_amount)||0),0))}</th>
                <th>{money(Number(s.inventory.combined_gross_amount)-entries.reduce((sum,e)=>sum+(Number(e.deduction_amount)||0),0))}</th>
              </tr></tfoot>
            </table>
          </div>
        </section>

        {!validEntries&&<p role="status">Check dates and deduction amounts. Nonzero deductions require an explanation and TEST- evidence.</p>}
      </>}

      {s.calculation&&<div className="management-table-6113" style={{overflowX:'auto'}}>
        <h3>Payroll calculation</h3>
        <table><thead><tr><th>Recipient</th><th>Gross</th><th>Deduction</th><th>Net</th><th>Due date</th><th>Method</th></tr></thead>
          <tbody>{s.calculation.rows.map(r=><tr key={key(r)}>
            <td>{r.recipient_name}</td><td>{money(r.gross_amount)}</td>
            <td>{money(r.deduction_amount)}</td><td>{money(r.net_amount)}</td>
            <td>{r.fictional_due_date}</td><td>{r.payment_method}</td>
          </tr>)}</tbody>
          <tfoot><tr><th>Total</th>
            <th>{money(s.calculation.totals.COMBINED.gross_amount)}</th>
            <th>{money(s.calculation.totals.COMBINED.deduction_amount)}</th>
            <th>{money(s.calculation.totals.COMBINED.net_amount)}</th><th/><th/>
          </tr></tfoot>
        </table>
      </div>}

      {actions.includes('return')&&<label>Reason for correction
        <textarea maxLength={1000} value={reason} onChange={e=>setReason(e.target.value)}/>
      </label>}

      {s.payment&&stage&&<section>
        <h3>{paymentLabels[stage]}</h3>
        {s.payment.rows.map((r,i)=><fieldset key={r.source_reference}>
          <legend>{r.recipient_name} — {money(r.net_amount)}</legend>
          <p>{r.payment_method||''} {r.transaction_reference?' · Transaction: '+r.transaction_reference:''}</p>
          {actions.includes('payment')&&paymentEntries[i]&&(stage==='RECORD'||stage==='CONFIRM')&&<>
            <label>{stage==='RECORD'?'Payment date':'Bank settlement date'}
              <input type="date" value={paymentEntries[i].date}
                onChange={e=>updatePayment(i,'date',e.target.value)}/>
            </label>
            <label>{stage==='RECORD'?'Transaction reference (TEST-)':'Different bank reference (optional)'}
              <input value={paymentEntries[i].reference}
                placeholder={stage==='CONFIRM'?r.transaction_reference:undefined}
                onChange={e=>updatePayment(i,'reference',e.target.value)}/>
            </label>
            <label>Supporting reference (optional)
              <input value={paymentEntries[i].supporting_reference}
                onChange={e=>updatePayment(i,'supporting_reference',e.target.value)}/>
            </label>
          </>}
        </fieldset>)}
      </section>}

      {actions.length>0&&<label>
        <input type="checkbox" checked={confirmed} onChange={e=>setConfirmed(e.target.checked)}/>
        I reviewed this fictional payroll action.
      </label>}

      <div className="actions">
        {editing&&<button disabled={busy||!confirmed||!validEntries} onClick={()=>void run(
          actions.includes('prepare')?'prepare':'revise',
          s.expected_digest||s.inventory.inventory_digest,
          {shared_due_date:due,entries:entries.map(e=>({...e,payment_due_date:e.payment_due_date||undefined}))}
        )}>Submit weekly payroll for CEO approval</button>}

        {actions.includes('approve')&&s.expected_digest&&
          <button disabled={busy||!confirmed} onClick={()=>void run('approve',s.expected_digest!)}>Approve weekly payroll</button>}

        {actions.includes('return')&&s.expected_digest&&
          <button className="quiet" disabled={busy||!confirmed||!reason.trim()}
            onClick={()=>void run('return',s.expected_digest!,{reason})}>Return for correction</button>}

        {actions.includes('payment')&&stage&&s.expected_digest&&
          <button disabled={busy||!confirmed||!paymentReady} onClick={()=>void run('payment',s.expected_digest!,{
            stage,
            entries:stage==='RECORD'?paymentEntries.map(e=>({
              source_reference:e.source_reference,payment_date:e.date,
              transaction_reference:e.reference,supporting_reference:e.supporting_reference,
            })):stage==='CONFIRM'?paymentEntries.map(e=>({
              source_reference:e.source_reference,settlement_date:e.date,
              bank_reference:e.reference||undefined,supporting_reference:e.supporting_reference,
            })):[],
          })}>{paymentLabels[stage]}</button>}
      </div>

      {s.settlements.map(row=><section key={row.proposal.proposal_digest}>
        <h3>Settlement journal — {row.proposal.accounting_date}</h3>
        <div className="management-table-6113"><table>
          <thead><tr><th>Account</th><th>Description</th><th>Debit</th><th>Credit</th></tr></thead>
          <tbody>{row.proposal.lines.map((l,i)=><tr key={i}>
            <td>{l.account_code}</td><td>{l.description}</td><td>{money(l.debit)}</td><td>{money(l.credit)}</td>
          </tr>)}</tbody>
        </table></div>
        {!row.journal&&actions.includes('prepare_settlement')&&
          <button disabled={busy||!confirmed} onClick={()=>void run('prepare_settlement',row.proposal.proposal_digest)}>Prepare settlement journal</button>}
        {row.journal?.approval_available&&
          <button disabled={busy||!confirmed} onClick={()=>void run('approve_settlement',row.journal!.journal_digest)}>Approve settlement journal</button>}
        {row.journal?.included_in_fictional_ledger&&<p>{row.journal.approval?.authorization_basis==="INHERITED_INDEPENDENT_BANK_CONFIRMATION"?"Automatically posted from independently confirmed bank settlement. No additional approval required.":"Independently approved in the fictional ledger."}</p>}
      </section>)}

      {(s.inventory.excluded_projects.length>0||s.inventory.review_required.length>0)&&<details>
        <summary>Projects not included in this payroll</summary>
        {[...s.inventory.excluded_projects,...s.inventory.review_required].map((p,i)=><p key={p.project_id+':'+i}>
          <button className="quiet" onClick={()=>setSelected(p)}>{p.project_code}</button>
          {' — '+(excludedLabels[p.reason]||p.reason)}
          {p.detail?' — '+p.detail:''}
        </p>)}
      </details>}

      <PersonalPayrollReadiness api={api} selected={selected} onSelect={setSelected}/>
    </>}

    <p>Development exercise only. No actual payroll or bank transfers.</p>
  </section>;
}
