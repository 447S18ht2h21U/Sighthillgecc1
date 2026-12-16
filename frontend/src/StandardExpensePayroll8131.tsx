import {useState,useEffect} from 'react';
import {StandardPayrollSettlement8132,type PaymentReview,type SettlementRow} from './StandardPayrollSettlement8132';
type API=<T>(path:string,method?:string,data?:unknown)=>Promise<T>;
type Project={project_id:string;project_code:string};
type Entry={source_reference:string;deduction_amount:string;deduction_explanation:string;deduction_evidence_reference:string;fictional_due_date:string};
type Evidence={preparation_digest:string;approval_digest:string;calculation?:{rows:NetRow[];totals:{COMBINED:{gross_amount:string;deduction_amount:string;net_amount:string}}}};
type NetRow={source_reference:string;recipient_name:string;gross_amount:string;deduction_amount:string;net_amount:string;fictional_due_date:string;deduction_explanation:string;deduction_evidence_reference:string};
type GrossRow={source_reference:string;gross_amount:string;source_binding:{recipient_name:string;category:string;positions:{position:string;amount:string}[]}};
type Review={payment:PaymentReview;settlements:SettlementRow[];gross:{source:{combined_gross_amount:string;obligations:GrossRow[]};source_digest:string;preparation:Evidence|null;approval:Evidence|null;gross_preparation_available:boolean;independent_approval_available:boolean;status:string};
net:{preparation:Evidence|null;approval:Evidence|null;net_preparation_available:boolean;independent_net_approval_available:boolean;status:string}};
const endpoint='standard-expense-payroll/';
const money=(v:string)=>new Intl.NumberFormat('en-US',{style:'currency',currency:'USD'}).format(Number(v));
const today=()=>{const p=new Intl.DateTimeFormat('en-US',{timeZone:'America/New_York',year:'numeric',month:'2-digit',day:'2-digit'}).formatToParts(new Date());return ['year','month','day'].map(k=>p.find(x=>x.type===k)?.value).join('-');};
const exactAmount=(v:string)=>{const [whole,fraction='']=v.split('.');return whole+'.'+fraction.padEnd(2,'0');};
export function StandardExpensePayroll8131({api}:{api:API}){
  const [projects,setProjects]=useState<Project[]>([]);
  const [selected,setSelected]=useState('');
  const [review,setReview]=useState<Review|null>(null);
  const [entries,setEntries]=useState<Entry[]>([]);
  const [busy,setBusy]=useState(false);
  const [error,setError]=useState('');
  const [confirmed,setConfirmed]=useState(false);
  useEffect(()=>{
    let active=true;
    setBusy(true);
    void api<{projects:Project[]}>(endpoint).then(r=>{if(active)setProjects(r.projects);})
     .catch(e=>{if(active)setError(String(e.message||e));}).finally(()=>{if(active)setBusy(false);});
    return ()=>{active=false;};
  },[api]);
  function adopt(r:Review){
    setReview(r);setConfirmed(false);
    setEntries(r.gross.source.obligations.map(row=>({
      source_reference:row.source_reference,deduction_amount:'',deduction_explanation:'',
      deduction_evidence_reference:'',fictional_due_date:today(),
    })));
  }
  async function choose(id:string){
    setSelected(id);setReview(null);setError('');setConfirmed(false);
    if(!id)return;
    setBusy(true);
    try{adopt(await api<Review>(endpoint+'?project_id='+encodeURIComponent(id)));}
    catch(e){setError((e as Error).message);}
    finally{setBusy(false);}
  }
  async function submit(action:string,digest:string,extra?:Record<string,unknown>){
    setBusy(true);setError('');
    try{adopt(await api<Review>(endpoint,'POST',{project_id:selected,action,expected_digest:digest,
      reviewed:extra?true:confirmed,fictional_confirmed:extra?true:confirmed,...extra,...(action==='prepare_net'?{entries:entries.map(e=>({...e,deduction_amount:exactAmount(e.deduction_amount)}))}:{})}));}
    catch(e){setError((e as Error).message);}
    finally{setBusy(false);}
  }
  function update(i:number,key:keyof Entry,value:string){
    setEntries(old=>old.map((e,j)=>i===j?{...e,[key]:value}:e));setConfirmed(false);
  }
  const g=review?.gross,n=review?.net;
  const calculation=n?.preparation?.calculation;
  const ready=entries.length>0&&entries.every(e=>/^\d{1,12}(\.\d{0,2})?$/.test(e.deduction_amount)&&e.deduction_explanation.trim()&&e.deduction_evidence_reference.startsWith('TEST-')&&e.fictional_due_date);
  return <section className="management-section-6113">
    <h2>Process project payroll</h2>
    <p>Approved Standard Expense compensation only. Select a project with an approved expense journal. Development exercise — no actual payment.</p>
    <label>Project <select disabled={busy} value={selected} onChange={e=>void choose(e.target.value)}>
      <option value="">Select a project</option>{projects.map(p=><option key={p.project_id} value={p.project_id}>{p.project_code}</option>)}
    </select></label>
    {busy&&<p>Processing…</p>}{error&&<p role="alert">{error}</p>}
    {!busy&&!projects.length&&<p>No projects with approved expense journals are available.</p>}
    {g&&n&&<>
      <h3>Gross compensation: {money(g.source.combined_gross_amount)}</h3>
      <div className="management-table-6113"><table><thead><tr><th>Recipient</th><th>Positions</th><th>Gross</th></tr></thead><tbody>
      {g.source.obligations.map(r=><tr key={r.source_reference}><td>{r.source_binding.recipient_name}</td><td>{r.source_binding.positions.map(p=>p.position.replace(/_/g,' ')+': '+money(p.amount)).join('; ')}</td><td>{money(r.gross_amount)}</td></tr>)}
      </tbody></table></div>
      <p>{g.approval?'Gross independently approved':g.preparation?'Gross awaiting independent approval':'Gross not prepared'}</p>
      {n.net_preparation_available&&<><h3>Prepare net compensation</h3><p>Enter explicit deductions (including zero) and their supporting fictional evidence.</p>
      {entries.map((e,i)=><fieldset key={e.source_reference}><legend>{g.source.obligations[i].source_binding.recipient_name}</legend>
        <label>Deduction <input type="number" min="0" max={g.source.obligations[i].gross_amount} step=".01" value={e.deduction_amount} onChange={x=>update(i,'deduction_amount',x.target.value)}/></label>
        <label>Explanation <input value={e.deduction_explanation} onChange={x=>update(i,'deduction_explanation',x.target.value)}/></label>
        <label>Evidence reference (TEST-) <input value={e.deduction_evidence_reference} onChange={x=>update(i,'deduction_evidence_reference',x.target.value)}/></label>
        <label>Fictional due date <input type="date" value={e.fictional_due_date} onChange={x=>update(i,'fictional_due_date',x.target.value)}/></label>
      </fieldset>)}</>}
      {calculation&&<><h3>Net compensation {n.approval?'approved':'awaiting independent approval'}</h3><div className="management-table-6113"><table><thead><tr><th>Recipient</th><th>Gross</th><th>Deduction</th><th>Net</th><th>Deduction evidence</th><th>Due date (fictional)</th></tr></thead><tbody>
      {calculation.rows.map(r=><tr key={r.source_reference}><td>{r.recipient_name}</td><td>{money(r.gross_amount)}</td><td>{money(r.deduction_amount)}</td><td>{money(r.net_amount)}</td><td>{r.deduction_explanation} — {r.deduction_evidence_reference}</td><td>{r.fictional_due_date}</td></tr>)}
      </tbody></table></div><p>Total net: {money(calculation.totals.COMBINED.net_amount)}</p></>}
      {(g.gross_preparation_available||g.independent_approval_available||n.net_preparation_available||n.independent_net_approval_available)&&
        <label><input type="checkbox" checked={confirmed} onChange={e=>setConfirmed(e.target.checked)}/> I reviewed these amounts for the fictional payroll exercise.</label>}
      <div className="actions">
        {g.gross_preparation_available&&<button disabled={!confirmed||busy} onClick={()=>void submit('prepare_gross',g.source_digest)}>Prepare gross payroll</button>}
        {g.independent_approval_available&&g.preparation&&<button disabled={!confirmed||busy} onClick={()=>void submit('approve_gross',g.preparation!.preparation_digest)}>Approve gross payroll</button>}
        {n.net_preparation_available&&g.approval&&<button disabled={!confirmed||busy||!ready} onClick={()=>void submit('prepare_net',g.approval!.approval_digest)}>Prepare net payroll</button>}
        {n.independent_net_approval_available&&n.preparation&&<button disabled={!confirmed||busy} onClick={()=>void submit('approve_net',n.preparation!.preparation_digest)}>Approve net payroll</button>}
      </div>
      {n.approval&&review&&<StandardPayrollSettlement8132 payment={review.payment}
        settlements={review.settlements} busy={busy} submit={(action,digest,extra)=>submit(action,digest,extra||{})}/>}
    </>}
  </section>;
}