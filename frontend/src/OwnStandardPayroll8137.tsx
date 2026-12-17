import {useEffect,useState} from 'react';
import {
  PersonalPayrollReadiness,
  type ReadinessProject,
} from './PayrollReadiness8220';
type API=<T>(path:string,method?:string,data?:unknown)=>Promise<T>;
const keys=['distribution_amount','gross_amount','deduction_amount','net_amount','fictional_confirmed_paid','fictional_outstanding'] as const;
const headers=['Approved distribution','Approved gross payroll','Deductions','Net approved','Confirmed fictional paid','Outstanding net'];
type Amounts=Record<typeof keys[number],string|null>;
type Row=Amounts&{project_id:string;project_code:string;expense_version:number;financial_version:number;first_approval_date:string;positions:{position:string;amount:string}[];status:string;settlement_date:string|null};
type WeeklyAmounts8226 = {
  gross_amount:string|null;
  deduction_amount:string|null;
  net_amount:string|null;
  fictional_confirmed_paid:string|null;
  fictional_outstanding:string|null;
};

type WeeklyStatement8226 = WeeklyAmounts8226 & {
  batch_id:string;
  period_start:string;
  period_end:string;
  status:string;
  payment_due_date:string|null;
  payment_method:string|null;
  settlement_date:string|null;
  project_details:{
    project_id:string;
    project_code:string;
    gross_amount:string;
    carry_forward:boolean;
  }[];
};

const weeklyLabels8226:Record<string,string> = {
  WEEKLY_RETURNED:'Returned for correction',
  WEEKLY_AWAITING_APPROVAL:'Awaiting CEO approval',
  WEEKLY_APPROVED:'Payroll approved',
  WEEKLY_PAY_PREPARE:'Payment prepared',
  WEEKLY_PAY_AUTHORIZE:'Payment authorized',
  WEEKLY_PAY_RECORD:'Payment recorded',
  WEEKLY_SETTLEMENT_CONFIRMED:'Settlement confirmed',
  ZERO_NET:'No net payment due',
};

type Report={reporting_date:string;rows:Row[];totals:Amounts;scope:string;net_approved_row_count:number;weekly_statements:WeeklyStatement8226[];weekly_totals:WeeklyAmounts8226};
const labels:Record<string,string>={WEEKLY_PAYROLL_ASSIGNED:'Included in consolidated weekly payroll',DISTRIBUTION_APPROVED:'Distribution approved; payroll not prepared',GROSS_AWAITING_APPROVAL:'Gross awaiting approval',GROSS_APPROVED:'Gross approved; net not prepared',NET_AWAITING_APPROVAL:'Net awaiting approval',NET_APPROVED:'Net approved',PAYMENT_PREPARED:'Payment prepared',PAYMENT_AUTHORIZED:'Payment authorized (fictional)',PAYMENT_RECORDED:'Payment recorded (fictional)',FICTIONAL_SETTLEMENT_CONFIRMED:'Fictional settlement confirmed',ZERO_NET:'No net payment due',REVIEW_REQUIRED:'Payroll requires review'};
const money=(v:string|null)=>v===null?'—':Number(v).toLocaleString('en-US',{style:'currency',currency:'USD'});
const today=()=>{const p=new Intl.DateTimeFormat('en-US',{timeZone:'America/New_York',year:'numeric',month:'2-digit',day:'2-digit'}).formatToParts(new Date());return ['year','month','day'].map(k=>p.find(x=>x.type===k)?.value).join('-');};
export function OwnStandardPayroll8137({api,onBack}:{api:API;onBack:()=>void}){
 const [start,setStart]=useState(()=>today().slice(0,7)+'-01'),[end,setEnd]=useState(today);
 const [serverDate,setServerDate]=useState(today);
 const [q,setQ]=useState(()=>({start:today().slice(0,7)+'-01',end:today(),revision:0}));
 const [selectedProject,setSelectedProject]=useState<ReadinessProject|null>(null);
 const [r,setR]=useState<Report|null>(null),[busy,setBusy]=useState(false),[error,setError]=useState('');
 useEffect(()=>{let live=true;setBusy(true);setR(null);setError('');
   void api<Report>('own-standard-payroll/?'+new URLSearchParams({start_date:q.start,end_date:q.end}).toString()).then(v=>{if(live){if(v.scope!=='OWN_STANDARD_PAYROLL')throw new Error('Personal payroll scope differs.');setServerDate(v.reporting_date);
      if(q.revision===0&&q.end!==v.reporting_date){
        const first=v.reporting_date.slice(0,7)+'-01';
        setStart(first);
        setEnd(v.reporting_date);
        setQ({start:first,end:v.reporting_date,revision:1});
      }else{
        setR(v);
      }}}).catch(e=>{if(live)setError((e as Error).message);}).finally(()=>{if(live)setBusy(false);});
   return()=>{live=false;};
 },[api,q]);
 return <section className="management-section-6113">
   <button className="quiet" onClick={onBack}>Back to Payroll</button>
   <h2>My payroll statement</h2>
   <PersonalPayrollReadiness
     api={api}
     selected={selectedProject}
     onSelect={setSelectedProject}
   />
   <p>Only compensation assigned to your account. Project earnings are selected by financial approval date. Weekly statements are selected by pay-period ending date.</p>
   <form className="actions" onSubmit={e=>{e.preventDefault();setQ(x=>({start,end,revision:x.revision+1}));}}>
     <label>Start date <input type="date" value={start} max={end} onChange={e=>setStart(e.target.value)}/></label><label>End date <input type="date" value={end} min={start} max={serverDate} onChange={e=>setEnd(e.target.value)}/></label>
     <button disabled={busy||!start||!end||start>end}>View payroll</button>
   </form>
   {busy&&<p>Loading payroll…</p>}{error&&<p role="alert">{error}</p>}
   {r&&<>{r.rows.length?<div className="management-table-6113" style={{overflowX:'auto'}}><table>
     <thead><tr><th>Project / status</th>{headers.map(h=><th key={h}>{h}</th>)}</tr></thead>
     <tbody>{r.rows.map((row,i)=><tr key={row.project_id+':'+i}><td><strong>{row.project_code}</strong><p>{labels[row.status]||row.status}</p>
       <button className="quiet" onClick={()=>setSelectedProject({
         project_id:row.project_id,
         project_code:row.project_code,
       })}>{row.status==='FICTIONAL_SETTLEMENT_CONFIRMED'||row.status==='WEEKLY_PAYROLL_ASSIGNED'||row.status==='ZERO_NET'?'View project requirements':'Why is my compensation not paid?'}</button>{row.positions.map(p=><p key={p.position}>{p.position.replaceAll('_',' ')}: {money(p.amount)}</p>)}{row.settlement_date&&<p>Settlement date: {row.settlement_date}</p>}</td>{keys.map(k=><td key={k}>{money(row[k])}</td>)}</tr>)}</tbody>
     <tfoot><tr><th>Totals (approved amounts only)</th>{keys.map(k=><th key={k}>{money(r.totals[k])}</th>)}</tr></tfoot>
   </table></div>:<p>No approved compensation assigned to your account in this period.</p>}
      <h3>Weekly payroll statements</h3>
   <p>Each statement combines your compensation from eligible projects into one weekly payroll. Project contributions shown below are included in the weekly totals, not additional payments.</p>

   {(r.weekly_statements||[]).length===0
     ? <p>No weekly payroll statements in the selected period.</p>
     : (r.weekly_statements||[]).map(statement=>
       <section key={statement.batch_id}
         style={{border:'1px solid #ccd8d5',borderRadius:10,padding:16,marginBlock:16}}>

         <h4 style={{color:'#142B3B',marginTop:0}}>
           {statement.period_start} through {statement.period_end}
         </h4>

         <strong style={{color:'#087F75'}}>
           {weeklyLabels8226[statement.status]||statement.status}
         </strong>

         <div className="management-table-6113"
           style={{overflowX:'auto',marginTop:12}}>
           <table>
             <thead><tr>
               <th>Gross earnings</th>
               <th>Deductions</th>
               <th>Net payroll</th>
               <th>Confirmed paid</th>
               <th>Outstanding</th>
             </tr></thead>
             <tbody><tr>
               <td>{money(statement.gross_amount??null)}</td>
               <td>{money(statement.deduction_amount??null)}</td>
               <td><strong>{money(statement.net_amount??null)}</strong></td>
               <td>{money(statement.fictional_confirmed_paid??null)}</td>
               <td>{money(statement.fictional_outstanding??null)}</td>
             </tr></tbody>
           </table>
         </div>

         <p>Payment method: {statement.payment_method||'Not established'}</p>
         <p>Payment due: {statement.payment_due_date||'Not established'}</p>
         {statement.settlement_date&&
           <p>Settlement confirmed: {statement.settlement_date}</p>}

         <h4>Projects included in this payroll</h4>

         <div className="management-table-6113" style={{overflowX:'auto'}}>
           <table>
             <thead><tr>
               <th>Project</th>
               <th>Gross compensation</th>
               <th>Origin</th>
             </tr></thead>
             <tbody>
               {statement.project_details.map(project=>
                 <tr key={project.project_id}>
                   <td>{project.project_code}</td>
                   <td>{money(project.gross_amount)}</td>
                   <td>{project.carry_forward?'Prior-period carry-forward':'Current period'}</td>
                 </tr>
               )}
             </tbody>
           </table>
         </div>
       </section>
     )
   }

   {r.weekly_totals&&(r.weekly_statements||[]).length>0&&
     <div className="management-table-6113" style={{overflowX:'auto'}}>
       <table>
         <thead><tr>
           <th>Weekly payroll totals</th>
           <th>Gross</th>
           <th>Deductions</th>
           <th>Net</th>
           <th>Confirmed paid</th>
           <th>Outstanding</th>
         </tr></thead>
         <tbody><tr>
           <th>Selected period</th>
           <td>{money(r.weekly_totals.gross_amount??null)}</td>
           <td>{money(r.weekly_totals.deduction_amount??null)}</td>
           <td>{money(r.weekly_totals.net_amount??null)}</td>
           <td>{money(r.weekly_totals.fictional_confirmed_paid??null)}</td>
           <td>{money(r.weekly_totals.fictional_outstanding??null)}</td>
         </tr></tbody>
       </table>
     </div>
   }

   <p>{r.net_approved_row_count} of {r.rows.length} recipient/project entries have approved net amounts. A dash means not yet established. Confirmed payments are fictional acceptance records, not actual deposits.</p></>}
 </section>;
}