import {useState,useEffect} from 'react';
import {
  PayrollReadinessDisplay,
  type PayrollReadiness,
} from './PayrollReadiness8220';
import {StandardPayrollSettlement8132,type PaymentReview,type SettlementRow} from './StandardPayrollSettlement8132';
type API=<T>(path:string,method?:string,data?:unknown)=>Promise<T>;
type Project={project_id:string;project_code:string;payroll_workspace_available:boolean};
type Entry={source_reference:string;deduction_amount:string;deduction_explanation:string;deduction_evidence_reference:string;fictional_due_date:string;payment_method:string};
type Evidence={preparation_digest:string;approval_digest:string;calculation?:{rows:NetRow[];totals:{COMBINED:{gross_amount:string;deduction_amount:string;net_amount:string}}}};
type NetRow={source_reference:string;recipient_name:string;gross_amount:string;deduction_amount:string;net_amount:string;fictional_due_date:string;deduction_explanation:string;deduction_evidence_reference:string;payment_method?:string};
type GrossRow={source_reference:string;gross_amount:string;source_binding:{recipient_name:string;category:string;positions:{position:string;amount:string}[]}};
type Review={eligibility:PayrollReadiness;payment:PaymentReview;settlements:SettlementRow[];gross:{source:{combined_gross_amount:string;obligations:GrossRow[];approved_distribution_basis?:{approved_at:string}};source_digest:string;preparation:Evidence|null;approval:Evidence|null;gross_preparation_available:boolean;independent_approval_available:boolean;status:string};
net:{preparation:Evidence|null;approval:Evidence|null;net_preparation_available:boolean;independent_net_approval_available:boolean;return_available?:boolean;returned?:{reason:string}|null;status:string}};
const endpoint='standard-expense-payroll/';
const money=(v:string)=>new Intl.NumberFormat('en-US',{style:'currency',currency:'USD'}).format(Number(v));
const today=(date=new Date())=>{const p=new Intl.DateTimeFormat('en-US',{timeZone:'America/New_York',year:'numeric',month:'2-digit',day:'2-digit'}).formatToParts(date);return ['year','month','day'].map(k=>p.find(x=>x.type===k)?.value).join('-');};
const exactAmount=(v:string)=>{const [whole,fraction='']=v.split('.');return whole+'.'+fraction.padEnd(2,'0');};
export function StandardExpensePayroll8131({api,initialProjectId=''}:{api:API;initialProjectId?:string}){
  const [projects,setProjects]=useState<Project[]>([]);
  const [selected,setSelected]=useState('');
  const [review,setReview]=useState<Review|null>(null);
  const [readiness,setReadiness]=useState<PayrollReadiness|null>(null);
  const [entries,setEntries]=useState<Entry[]>([]);
  const [busy,setBusy]=useState(false);
  const [error,setError]=useState('');
  const [confirmed,setConfirmed]=useState(false);
  const [reason,setReason]=useState('');
  const [payDate,setPayDate]=useState(today());
  const [dateOverrides,setDateOverrides]=useState<Record<string,boolean>>({});
  const [notice,setNotice]=useState('');
  useEffect(()=>{
    let active=true;
    setBusy(true);
    void api<{projects:Project[]}>(endpoint).then(async r=>{
      if(!active)return;
      setProjects(r.projects);
      if(initialProjectId){
        if(!r.projects.some(p=>p.project_id===initialProjectId)){
          setError('This project no longer has an available payroll workspace.');
          return;
        }
        setSelected(initialProjectId);
        const project=r.projects.find(p=>p.project_id===initialProjectId);
        if(project?.payroll_workspace_available){
          const result=await api<Review>(endpoint+'?project_id='+encodeURIComponent(initialProjectId));
          if(active)adopt(result);
        }else{
          const result=await api<PayrollReadiness>('payroll-readiness/?project_id='+encodeURIComponent(initialProjectId));
          if(active)setReadiness(result);
        }
      }
    })
     .catch(e=>{if(active)setError(String(e.message||e));}).finally(()=>{if(active)setBusy(false);});
    return ()=>{active=false;};
  },[api,initialProjectId]);
  function adopt(r:Review){
    setReview(r);setConfirmed(false);setReason('');
    setReadiness({
      ...r.eligibility,
      payroll_status:r.payment.lifecycle_complete
        ? 'Individual payroll settlement confirmed'
        : r.net.approval
        ? 'Individual payroll approved'
        : undefined,
    });
    const direct=r.gross.status==='APPROVED_DISTRIBUTION_SOURCE';
    const approvedAt=r.gross.source.approved_distribution_basis?.approved_at;
    const minimum=approvedAt?today(new Date(approvedAt)):today();
    const priorRows=r.net.returned?r.net.preparation?.calculation?.rows:undefined;
    const date=priorRows?.[0]?.fictional_due_date||[today(),minimum].sort()[1];
    setPayDate(date);
    setDateOverrides(Object.fromEntries((priorRows||[]).map(row=>[
      row.source_reference,row.fictional_due_date!==date
    ])));
    setEntries(r.gross.source.obligations.map(row=>{
      const prior=priorRows?.find(x=>x.source_reference===row.source_reference);
      return {
        source_reference:row.source_reference,
        deduction_amount:prior?.deduction_amount??(direct?'0.00':''),
        deduction_explanation:prior?.deduction_explanation||'',
        deduction_evidence_reference:prior?.deduction_evidence_reference||'',
        fictional_due_date:prior?.fictional_due_date||date,
        payment_method:prior?.payment_method||'ACH',
      };
    }));
  }
  async function choose(id:string){
    setSelected(id);setReview(null);setReadiness(null);setError('');setNotice('');setConfirmed(false);
    if(!id)return;
    setBusy(true);
    try{
      const project=projects.find(p=>p.project_id===id);
      if(project?.payroll_workspace_available){
        adopt(await api<Review>(endpoint+'?project_id='+encodeURIComponent(id)));
      }else{
        setReadiness(await api<PayrollReadiness>(
          'payroll-readiness/?project_id='+encodeURIComponent(id)
        ));
      }
    }
    catch(e){setError((e as Error).message);}
    finally{setBusy(false);}
  }
  async function submit(action:string,digest:string,extra?:Record<string,unknown>){
    setBusy(true);setError('');setNotice('');
    try{const result=await api<Review>(endpoint,'POST',{project_id:selected,action,expected_digest:digest,
      reviewed:extra?true:confirmed,fictional_confirmed:extra?true:confirmed,...extra,...(action==='prepare_net'?{entries:entries.map(({payment_method,...e})=>({
        ...e,deduction_amount:exactAmount(e.deduction_amount),
        ...(review?.gross.status==='APPROVED_DISTRIBUTION_SOURCE'?{payment_method}:{})
      }))}:{})});
      adopt(result);
      const project=projects.find(p=>p.project_id===selected)?.project_code||selected;
      const total=result.net.preparation?.calculation?.totals.COMBINED.net_amount;
      if(action==='prepare_net')setNotice(project+': Payroll submitted'+(total?' — '+money(total)+' net':'')+'. Awaiting CEO approval.');
      if(action==='approve_net')setNotice(project+': Payroll approved'+(total?' — '+money(total)+' net':'')+'. Comptroller will prepare recipient payments.');
      if(action==='return_net')setNotice(project+': Payroll returned to Comptroller for correction.');
      if(action==='payment'){
        const amount=total?' — '+money(total):'';
        if(extra?.stage==='PREPARE')setNotice(project+': Payments prepared'+amount+'. Awaiting independent authorization.');
        if(extra?.stage==='AUTHORIZE')setNotice(project+': Payments authorized'+amount+'. Comptroller will record transactions.');
        if(extra?.stage==='RECORD')setNotice(project+': Fictional transactions recorded'+amount+'. Awaiting CEO settlement verification.');
        if(extra?.stage==='CONFIRM'){
          const posted=result.settlements.length>0&&result.settlements.every(
            row=>row.journal?.status==='APPROVED_FICTIONAL'
          );
          setNotice(project+': Fictional bank settlement confirmed'+amount+
            (posted
              ?'. Settlement accounting complete. No further payroll action is required.'
              :'. Settlement accounting requires Comptroller review.'));
        }
      }
      if(action==='prepare_settlement')setNotice(project+': Settlement journal prepared. Awaiting CEO approval.');
      if(action==='approve_settlement')setNotice(project+': Settlement journal approved in the fictional ledger.');
    }
    catch(e){setError((e as Error).message);}
    finally{setBusy(false);}
  }
  function update(i:number,key:keyof Entry,value:string){
    setEntries(old=>old.map((e,j)=>{
      if(i!==j)return e;
      const next={...e,[key]:value};
      if(key==='deduction_amount'&&review?.gross.status==='APPROVED_DISTRIBUTION_SOURCE'&&Number(value)===0){
        next.deduction_explanation='';
        next.deduction_evidence_reference='';
      }
      return next;
    }));
    setConfirmed(false);
  }
  function changePayDate(value:string){
    setPayDate(value);
    setEntries(old=>old.map(e=>dateOverrides[e.source_reference]?e:{...e,fictional_due_date:value}));
    setConfirmed(false);
  }
  function changeOverride(i:number,enabled:boolean){
    const ref=entries[i].source_reference;
    setDateOverrides(old=>({...old,[ref]:enabled}));
    if(!enabled)update(i,'fictional_due_date',payDate);
    setConfirmed(false);
  }
  const g=review?.gross,n=review?.net;
  const direct=g?.status==='APPROVED_DISTRIBUTION_SOURCE';
  const calculation=n?.preparation?.calculation;
  const ready=entries.length>0&&entries.every(e=>/^\d{1,12}(\.\d{0,2})?$/.test(e.deduction_amount)&&(direct&&Number(e.deduction_amount)===0||Boolean(e.deduction_explanation.trim())&&e.deduction_evidence_reference.startsWith('TEST-'))&&e.fictional_due_date);
  return <section className="management-section-6113">
    <h2>Process project payroll</h2>
    <p>Select a project to review its requirements and available payroll actions. Development exercise — no actual payment.</p>
    <label>Project <select disabled={busy} value={selected} onChange={e=>void choose(e.target.value)}>
      <option value="">Select a project</option>{projects.map(p=><option key={p.project_id} value={p.project_id}>{p.project_code}</option>)}
    </select></label>
    {busy&&<p>Processing…</p>}{error&&<p role="alert">{error}</p>}
    {notice&&<div role="status" style={{background:'#087F75',color:'white',padding:14,borderRadius:6}}>{notice}</div>}
    {!busy&&!projects.length&&<p>No project payroll records are available.</p>}
    {readiness&&<PayrollReadinessDisplay readiness={readiness}/>}
    {g&&n&&<>
      <h3>Gross compensation: {money(g.source.combined_gross_amount)}</h3>
      <div className="management-table-6113"><table><thead><tr><th>Recipient</th><th>Positions</th><th>Gross</th></tr></thead><tbody>
      {g.source.obligations.map(r=><tr key={r.source_reference}><td>{r.source_binding.recipient_name}</td><td>{r.source_binding.positions.map(p=>p.position.replace(/_/g,' ')+': '+money(p.amount)).join('; ')}</td><td>{money(r.gross_amount)}</td></tr>)}
      </tbody></table></div>
      <p>{g.status==='APPROVED_DISTRIBUTION_SOURCE'?'Gross compensation from approved project distribution':g.approval?'Gross independently approved':g.preparation?'Gross awaiting independent approval':'Gross not prepared'}</p>
      {n.returned&&<div role="status"><strong>Payroll returned for correction</strong><p>{n.returned.reason}</p></div>}
      {n.net_preparation_available&&<><h3>Prepare payroll</h3>
      {direct?<label>Payroll due date (fictional)
        <input type="date" value={payDate} onChange={e=>changePayDate(e.target.value)}/>
      </label>:<p>Enter explicit deductions and their supporting fictional evidence.</p>}
      {entries.map((e,i)=><fieldset key={e.source_reference}><legend>{g.source.obligations[i].source_binding.recipient_name}</legend>
        <label>Deduction <input type="number" min="0" max={g.source.obligations[i].gross_amount} step=".01" value={e.deduction_amount} onChange={x=>update(i,'deduction_amount',x.target.value)}/></label>
        {(!direct||Number(e.deduction_amount)>0)&&<>
          <label>Explanation <input value={e.deduction_explanation} onChange={x=>update(i,'deduction_explanation',x.target.value)}/></label>
          <label>Evidence reference (TEST-) <input value={e.deduction_evidence_reference} onChange={x=>update(i,'deduction_evidence_reference',x.target.value)}/></label>
        </>}
        {direct&&<label>Payment method
          <select value={e.payment_method} onChange={x=>update(i,'payment_method',x.target.value)}>
            <option value="ACH">ACH</option>
            <option value="CHECK">Check</option>
          </select>
        </label>}
        {direct&&<label><input type="checkbox" checked={Boolean(dateOverrides[e.source_reference])} onChange={x=>changeOverride(i,x.target.checked)}/> Different due date</label>}
        {(!direct||dateOverrides[e.source_reference])&&<label>Fictional due date <input type="date" value={e.fictional_due_date} onChange={x=>update(i,'fictional_due_date',x.target.value)}/></label>}
      </fieldset>)}</>}
      {calculation&&<><h3>Net compensation {n.approval?'approved':n.returned?'returned for correction':'awaiting independent approval'}</h3><div className="management-table-6113"><table><thead><tr><th>Recipient</th><th>Gross</th><th>Deduction</th><th>Net</th><th>Deduction evidence</th><th>Payment date (fictional)</th>{direct&&<th>Method</th>}</tr></thead><tbody>
      {calculation.rows.map(r=><tr key={r.source_reference}><td>{r.recipient_name}</td><td>{money(r.gross_amount)}</td><td>{money(r.deduction_amount)}</td><td>{money(r.net_amount)}</td><td>{Number(r.deduction_amount)===0?'No deduction':r.deduction_explanation+' — '+r.deduction_evidence_reference}</td><td>{r.fictional_due_date}</td>{direct&&<td>{r.payment_method||'Not previously specified'}</td>}</tr>)}
      </tbody></table></div><p>Total net: {money(calculation.totals.COMBINED.net_amount)}</p></>}
      {(g.gross_preparation_available||g.independent_approval_available||n.net_preparation_available||n.independent_net_approval_available)&&
        <label><input type="checkbox" checked={confirmed} onChange={e=>setConfirmed(e.target.checked)}/> I reviewed these amounts for the fictional payroll exercise.</label>}
      {n.return_available&&<label>Reason for correction
        <textarea value={reason} onChange={e=>setReason(e.target.value)} maxLength={1000}/>
      </label>}
      {n.net_preparation_available&&!ready&&!busy&&
        <p role="status">Complete payment dates and valid deduction amounts. Nonzero deductions require an explanation and an evidence reference beginning with TEST-.</p>}
      <div className="actions">
        {n.return_available&&n.preparation&&<button className="quiet" disabled={!confirmed||busy||!reason.trim()} onClick={()=>void submit('return_net',n.preparation!.preparation_digest,{reason:reason.trim()})}>Return for correction</button>}
        {g.gross_preparation_available&&<button disabled={!confirmed||busy} onClick={()=>void submit('prepare_gross',g.source_digest)}>Prepare gross payroll</button>}
        {g.independent_approval_available&&g.preparation&&<button disabled={!confirmed||busy} onClick={()=>void submit('approve_gross',g.preparation!.preparation_digest)}>Approve gross payroll</button>}
        {n.net_preparation_available&&(g.approval||g.status==='APPROVED_DISTRIBUTION_SOURCE')&&<button disabled={!confirmed||busy||!ready} onClick={()=>void submit('prepare_net',g.approval?.approval_digest||g.source_digest)}>Submit payroll for CEO approval</button>}
        {n.independent_net_approval_available&&n.preparation&&<button disabled={!confirmed||busy} onClick={()=>void submit('approve_net',n.preparation!.preparation_digest)}>Approve payroll</button>}
      </div>
      {n.approval&&review&&<StandardPayrollSettlement8132 payment={review.payment}
        settlements={review.settlements} busy={busy} directPlan={direct} submit={(action,digest,extra)=>submit(action,digest,extra||{})}/>}
    </>}
  </section>;
}