import {useEffect,useState} from 'react';
type API=<T>(path:string,method?:string,data?:unknown)=>Promise<T>;
const keys=['distribution_amount','gross_amount','deduction_amount','net_amount','fictional_confirmed_paid','fictional_outstanding'] as const;
const headers=['Approved distribution','Approved gross payroll','Deductions','Net approved','Confirmed fictional paid','Outstanding net'];
type Amounts=Record<typeof keys[number],string|null>;
type Row=Amounts&{project_id:string;project_code:string;expense_version:number;financial_version:number;first_approval_date:string;positions:{position:string;amount:string}[];status:string;settlement_date:string|null};
type Report={rows:Row[];totals:Amounts;scope:string;net_approved_row_count:number};
const labels:Record<string,string>={DISTRIBUTION_APPROVED:'Distribution approved; payroll not prepared',GROSS_AWAITING_APPROVAL:'Gross awaiting approval',GROSS_APPROVED:'Gross approved; net not prepared',NET_AWAITING_APPROVAL:'Net awaiting approval',NET_APPROVED:'Net approved',PAYMENT_PREPARED:'Payment prepared',PAYMENT_AUTHORIZED:'Payment authorized (fictional)',PAYMENT_RECORDED:'Payment recorded (fictional)',FICTIONAL_SETTLEMENT_CONFIRMED:'Fictional settlement confirmed',ZERO_NET:'No net payment due',REVIEW_REQUIRED:'Payroll requires review'};
const money=(v:string|null)=>v===null?'—':Number(v).toLocaleString('en-US',{style:'currency',currency:'USD'});
const today=()=>{const p=new Intl.DateTimeFormat('en-US',{timeZone:'America/New_York',year:'numeric',month:'2-digit',day:'2-digit'}).formatToParts(new Date());return ['year','month','day'].map(k=>p.find(x=>x.type===k)?.value).join('-');};
export function OwnStandardPayroll8137({api,onBack}:{api:API;onBack:()=>void}){
 const [start,setStart]=useState(()=>today().slice(0,7)+'-01'),[end,setEnd]=useState(today);
 const [q,setQ]=useState(()=>({start:today().slice(0,7)+'-01',end:today(),revision:0}));
 const [r,setR]=useState<Report|null>(null),[busy,setBusy]=useState(false),[error,setError]=useState('');
 useEffect(()=>{let live=true;setBusy(true);setR(null);setError('');
   void api<Report>('own-standard-payroll/?'+new URLSearchParams({start_date:q.start,end_date:q.end}).toString()).then(v=>{if(live){if(v.scope!=='OWN_STANDARD_PAYROLL')throw new Error('Personal payroll scope differs.');setR(v);}}).catch(e=>{if(live)setError((e as Error).message);}).finally(()=>{if(live)setBusy(false);});
   return()=>{live=false;};
 },[api,q]);
 return <section className="management-section-6113">
   <button className="quiet" onClick={onBack}>Back to Payroll</button>
   <h2>My payroll statement</h2>
   <p>Only compensation assigned to your account. Select projects by first financial approval date; payroll approvals and confirmations are shown through the end date.</p>
   <form className="actions" onSubmit={e=>{e.preventDefault();setQ(x=>({start,end,revision:x.revision+1}));}}>
     <label>Start date <input type="date" value={start} max={end} onChange={e=>setStart(e.target.value)}/></label><label>End date <input type="date" value={end} min={start} max={today()} onChange={e=>setEnd(e.target.value)}/></label>
     <button disabled={busy||!start||!end||start>end}>View payroll</button>
   </form>
   {busy&&<p>Loading payroll…</p>}{error&&<p role="alert">{error}</p>}
   {r&&<>{r.rows.length?<div className="management-table-6113" style={{overflowX:'auto'}}><table>
     <thead><tr><th>Project / status</th>{headers.map(h=><th key={h}>{h}</th>)}</tr></thead>
     <tbody>{r.rows.map((row,i)=><tr key={row.project_id+':'+i}><td><strong>{row.project_code}</strong><p>{labels[row.status]||row.status}</p>{row.positions.map(p=><p key={p.position}>{p.position.replaceAll('_',' ')}: {money(p.amount)}</p>)}{row.settlement_date&&<p>Settlement date: {row.settlement_date}</p>}</td>{keys.map(k=><td key={k}>{money(row[k])}</td>)}</tr>)}</tbody>
     <tfoot><tr><th>Totals (approved amounts only)</th>{keys.map(k=><th key={k}>{money(r.totals[k])}</th>)}</tr></tfoot>
   </table></div>:<p>No approved compensation assigned to your account in this period.</p>}
   <p>{r.net_approved_row_count} of {r.rows.length} recipient/project entries have approved net amounts. A dash means not yet established. Confirmed payments are fictional acceptance records, not actual deposits.</p></>}
 </section>;
}