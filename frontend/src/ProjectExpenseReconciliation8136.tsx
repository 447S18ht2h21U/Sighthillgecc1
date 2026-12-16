import {useEffect,useState} from 'react';
type API=<T>(path:string,method?:string,data?:unknown)=>Promise<T>;
const fields=[
 ['accrued_expenses','Accrued expenses'],
 ['invoice_open','Invoice payable'],
 ['other_vendor_open','Other vendor payable'],
 ['vendor_cash_paid','Vendor payments'],
 ['gross_compensation_open','Gross compensation payable'],
 ['gross_compensation_cleared','Gross compensation cleared'],
 ['net_payroll_paid','Net payroll paid'],
 ['deductions_unremitted','Deductions transferred to payable'],
] as const;
type Amounts=Record<typeof fields[number][0],string|null>;
type Project=Amounts&{project_id:string;project_code:string;customer_name:string;expense_version:number;total_expenses:string;status:string;review_reason:string|null;pending_journals:number};
type Report={projects:Project[];totals:Amounts;accrued_project_count:number;review_required:{project_code:string;reason:string}[];prior_period_revisions:{project_code:string;revision_approval_date:string}[]};
const money=(v:string|null)=>v===null?'—':Number(v).toLocaleString('en-US',{style:'currency',currency:'USD'});
const today=()=>{const parts=new Intl.DateTimeFormat('en-US',{timeZone:'America/New_York',year:'numeric',month:'2-digit',day:'2-digit'}).formatToParts(new Date());return ['year','month','day'].map(k=>parts.find(p=>p.type===k)?.value).join('-');};
const status=(v:string)=>({ACCRUAL_REQUIRED:'Expense accrual required',ACCRUAL_AWAITING_APPROVAL:'Accrual awaits approval',ACCRUED_LIABILITIES_OPEN:'Outstanding liabilities',PROJECT_EXPENSES_SETTLED:'Project expenses settled',REVIEW_REQUIRED:'Review required'} as Record<string,string>)[v]||v;
export function ProjectExpenseReconciliation8136({api,onBack}:{api:API;onBack:()=>void}){
 const [end,setEnd]=useState(today),[start,setStart]=useState(()=>today().slice(0,7)+'-01');
 const [r,setR]=useState<Report|null>(null),[busy,setBusy]=useState(false),[error,setError]=useState('');
 const [query,setQuery]=useState(()=>({start:today().slice(0,7)+'-01',end:today(),revision:0}));
 useEffect(()=>{let active=true;setBusy(true);setError('');setR(null);
   void api<Report>('project-expense-reconciliation/?'+new URLSearchParams({start_date:query.start,end_date:query.end}).toString()).then(v=>{if(active)setR(v);})
    .catch(e=>{if(active)setError((e as Error).message);}).finally(()=>{if(active)setBusy(false);});
   return()=>{active=false;};
 },[api,query]);
 return <section className="management-section-6113">
   <button className="quiet" onClick={onBack}>Back to Corporate Accounting</button>
   <h2>Project expense reconciliation</h2>
   <p>Select projects by first financial approval date. Amounts show independently approved expense and settlement journals as of the end date.</p>
   <form className="actions" onSubmit={e=>{e.preventDefault();setQuery(q=>({start,end,revision:q.revision+1}));}}>
     <label>Start date <input type="date" value={start} max={end} onChange={e=>setStart(e.target.value)}/></label>
     <label>End date <input type="date" value={end} min={start} max={today()} onChange={e=>setEnd(e.target.value)}/></label>
     <button disabled={busy||!start||!end||start>end}>View reconciliation</button>
   </form>
   {busy&&<p>Loading approved journals…</p>}{error&&<p role="alert">{error}</p>}
   {r&&<>
     <p>{r.projects.length} projects selected; {r.accrued_project_count} included in accrued totals.</p>
     {r.projects.length===0?<p>No approved projects in this period.</p>:<div className="management-table-6113" style={{overflowX:'auto'}}><table>
       <thead><tr><th>Project / status</th><th>Approved project expenses</th>{fields.map(([key,label])=><th key={key}>{label}</th>)}</tr></thead>
       <tbody>{r.projects.map(p=><tr key={p.project_id}><td><strong>{p.project_code}</strong><p>{p.customer_name}</p><p>{status(p.status)}</p>{p.pending_journals>0&&<p>{p.pending_journals} pending journal(s)</p>}{p.review_reason&&<p role="alert">{p.review_reason}</p>}</td>
         <td>{money(p.total_expenses)}</td>{fields.map(([key])=><td key={key}>{money(p[key])}</td>)}</tr>)}</tbody>
       <tfoot><tr><th>Accrued totals only</th><td>—</td>{fields.map(([key])=><th key={key}>{money(r.totals[key])}</th>)}</tr></tfoot>
     </table></div>}
     {r.review_required.map(x=><p key={x.project_code} role="alert">{x.project_code}: {x.reason}</p>)}
     {r.prior_period_revisions.map(x=><p key={x.project_code}>{x.project_code}: prior-period approval revised {x.revision_approval_date}; review in its original cohort.</p>)}
     <p>Corporate weekly expenses and customer receipts are excluded. Deductions show amounts transferred to the deduction liability account, not confirmed remittances. These are fictional ledger balances; no actual payments are authorized.</p>
   </>}
 </section>;
}