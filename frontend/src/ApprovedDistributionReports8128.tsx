import {useEffect,useState} from 'react';
import {StandardExpensePayroll8131} from './StandardExpensePayroll8131';
import {StandardWeeklyPayroll8224} from './StandardWeeklyPayroll8224';
import {OwnStandardPayroll8137} from './OwnStandardPayroll8137';
import {ExecutivePayrollHistory7076} from './ExecutivePayrollHistory7076';
import {EmployeePayroll7048} from './EmployeePayroll7048';

type API=<T>(path:string,method?:string,data?:unknown)=>Promise<T>;
type Mode='corporate'|'payroll'|'own';
type Recipient={
  identity_type:string;identity_id:string;recipient_name:string;
  gross_amount:string;project_count:number;
};
type PositionRow=Omit<Recipient,'project_count'>&{
  project_id:string;project_code:string;first_approval_date:string;
  expense_version:number;financial_version:number;position:string;
};
type ProjectRow={
  project_id:string;project_code:string;customer_name:string;
  expense_version:number;financial_version:number;first_approval_date:string;
  revenue:string;vendor_expenses:string;compensation_expenses:string;
  total_expenses:string;company_project_earnings:string;
};
type HistoricalRow={
  project_code:string;approval_date:string;
  revenue:string;total_expenses:string;company_profit:string;
};
type Report={
  period_start:string;period_end:string;scope:'EXECUTIVE'|'OWN_COMPENSATION';
  gross_compensation:string;employee_gross:string;contractor_gross:string;
  recipients:Recipient[];payroll_rows:PositionRow[];
  projects?:ProjectRow[];vendor_recipient_rows?:PositionRow[];
  totals?:Pick<ProjectRow,'revenue'|'vendor_expenses'|'compensation_expenses'|'total_expenses'|'company_project_earnings'>;
  approved_weekly_corporate_expenses?:string;project_earnings_after_weekly_expenses?:string;
  weekly_policy_rates?:{expense_version:number;weekly_total:string;rows:{category:string;amount:string}[]}[];
  historical_projects?:HistoricalRow[];
  historical_totals?:Pick<HistoricalRow,'revenue'|'total_expenses'|'company_profit'>;
  prior_period_revisions?:{project_code:string;first_approval_date:string;revision_approval_date:string}[];
  review_required?:{project_code:string;reason:string}[];
  read_only:boolean;development_only:boolean;
  earned_compensation_established:boolean;actual_payroll_authorized:boolean;
  actual_payment_authorized:boolean;financial_posting_authorized:boolean;
};

const currency=(value:string|undefined)=>value===undefined?'—':
  Number(value).toLocaleString('en-US',{style:'currency',currency:'USD'});
const label=(value:string)=>value.replaceAll('_',' ').replace(/\b\w/g,c=>c.toUpperCase());
const today=()=>{
  const parts=new Intl.DateTimeFormat('en-US',{
    timeZone:'America/New_York',year:'numeric',month:'2-digit',day:'2-digit',
  }).formatToParts(new Date());
  const part=(kind:string)=>parts.find(item=>item.type===kind)?.value||'';
  return part('year')+'-'+part('month')+'-'+part('day');
};
function monthRange(){const end=today();return {start:end.slice(0,7)+'-01',end};}
function weekRange(){
  const end=today(),date=new Date(end+'T12:00:00Z');
  date.setUTCDate(date.getUTCDate()-((date.getUTCDay()+6)%7));
  return {start:date.toISOString().slice(0,10),end};
}

function PositionTable({rows,showName=true}:{rows:PositionRow[];showName?:boolean}){
  return rows.length?<div className="management-table-6113"><table>
    <thead><tr><th>Project</th><th>Position</th>{showName&&<th>Recipient</th>}
      <th>Expense version</th><th>Approved gross amount</th></tr></thead>
    <tbody>{rows.map(row=><tr key={row.project_id+':'+row.position}>
      <td>{row.project_code}</td><td>{label(row.position)}</td>
      {showName&&<td>{row.recipient_name}</td>}
      <td>{row.expense_version}</td>
      <td style={{textAlign:'right'}}>{currency(row.gross_amount)}</td>
    </tr>)}</tbody>
  </table></div>:<p>No approved distributions for the selected period.</p>;
}

export function ApprovedDistributionReports8128({api,mode}:{api:API;mode:Mode}){
  const [range,setRange]=useState(monthRange);
  const [request,setRequest]=useState(()=>({...monthRange(),revision:0}));
  const [report,setReport]=useState<Report|null>(null);
  const [loading,setLoading]=useState(true);
  const [error,setError]=useState('');
  const [selected,setSelected]=useState('');
  useEffect(()=>{
    let active=true;
    setLoading(true);setError('');setReport(null);setSelected('');
    const params=new URLSearchParams({start_date:request.start,end_date:request.end});
    void api<Report>('approved-distribution-reporting/?'+params.toString()).then(value=>{
      if(!active)return;
      if(value.read_only!==true||value.development_only!==true||
         value.earned_compensation_established!==false||
         value.actual_payroll_authorized!==false||
         value.actual_payment_authorized!==false||
         value.financial_posting_authorized!==false||
         value.scope!==(mode==='own'?'OWN_COMPENSATION':'EXECUTIVE')){
        throw new Error('Approved distribution reporting requires review.');
      }
      setReport(value);
    }).catch(problem=>{if(active)setError((problem as Error).message);})
    .finally(()=>{if(active)setLoading(false);});
    return ()=>{active=false;};
  },[api,mode,request]);

  function load(next=range){
    setRange(next);
    setRequest(previous=>({...next,revision:previous.revision+1}));
  }
  const filtered=report?.payroll_rows.filter(row=>!selected||
    row.identity_type+':'+row.identity_id===selected)||[];

  return <section className="management-section-6113">
    <h2>{mode==='corporate'?'Approved Project Income and Expenses':
      mode==='own'?'My approved project compensation':'Approved Compensation Register'}</h2>
    <p>Projects are grouped by their first financial approval date.
      The amounts reflect the latest approved version as of the period end.</p>
    <div className="veridian-navigation-row">
      <button className="quiet" type="button" disabled={loading} onClick={()=>load(weekRange())}>This week</button>
      <button className="quiet" type="button" disabled={loading} onClick={()=>load(monthRange())}>This month</button>
    </div>
    <form className="actions" onSubmit={event=>{event.preventDefault();load();}} style={{margin:'12px 0'}}>
      <label>Start date<input type="date" required value={range.start}
        onChange={event=>setRange({...range,start:event.target.value})}/></label>
      <label>End date<input type="date" required value={range.end}
        onChange={event=>setRange({...range,end:event.target.value})}/></label>
      <button type="submit" disabled={loading||!range.start||!range.end||range.start>range.end}>View report</button>
    </form>
    {loading&&<p role="status">Retrieving approved financial evidence...</p>}
    {error&&<p role="alert" className="error">{error}</p>}
    {report&&<>
      <p>{report.period_start} to {report.period_end}</p>
      {mode==='corporate'&&report.totals&&<>
        <div className="management-summary-6117A">
          <div><span>Revenue</span><strong>{currency(report.totals.revenue)}</strong></div>
          <div><span>Vendor expenses</span><strong>{currency(report.totals.vendor_expenses)}</strong></div>
          <div><span>Compensation expenses</span><strong>{currency(report.totals.compensation_expenses)}</strong></div>
          <div><span>Total project expenses</span><strong>{currency(report.totals.total_expenses)}</strong></div>
          <div><span>Company project earnings (RE)</span><strong>{currency(report.totals.company_project_earnings)}</strong></div>
        </div>
        <div className="management-table-6113"><table>
          <thead><tr><th>Project</th><th>Expense / financial version</th><th>Revenue</th>
            <th>Vendor expenses</th><th>Compensation</th><th>Company earnings</th></tr></thead>
          <tbody>{report.projects?.map(row=><tr key={row.project_id}>
            <td>{row.project_code} — {row.customer_name}</td>
            <td>{row.expense_version} / {row.financial_version}</td>
            <td>{currency(row.revenue)}</td><td>{currency(row.vendor_expenses)}</td>
            <td>{currency(row.compensation_expenses)}</td>
            <td>{currency(row.company_project_earnings)}</td>
          </tr>)}</tbody>
        </table></div>
        {!report.projects?.length&&<p>No current-policy approved projects in this period.</p>}
        <details>
          <summary>Approved vendor recipient distributions</summary>
          <PositionTable rows={report.vendor_recipient_rows||[]}/>
        </details>
        <h3>Weekly corporate expense rules</h3>
        {report.weekly_policy_rates?.map(version=><div key={version.expense_version}>
          <p>Expense Version {version.expense_version}: {currency(version.weekly_total)} per week</p>
          {version.rows.map(row=><p key={row.category}>{label(row.category)}: {currency(row.amount)} per week</p>)}
        </div>)}
        <p>Approved weekly corporate expenses for this period: {currency(report.approved_weekly_corporate_expenses)}.</p>
        <p>Project earnings less approved weekly expenses: {currency(report.project_earnings_after_weekly_expenses)}.</p>
        <p>Weekly expenses are separate from project costs. This management balance is not actual bank cash or the formal income statement.</p>
        {Boolean(report.historical_projects?.length)&&<>
          <h3>Historical approved statements (separate from current policy)</h3>
          <div className="management-table-6113"><table>
            <thead><tr><th>Project</th><th>Revenue</th><th>Total expenses</th><th>Company profit</th></tr></thead>
            <tbody>{report.historical_projects?.map(row=><tr key={row.project_code}>
              <td>{row.project_code}</td><td>{currency(row.revenue)}</td>
              <td>{currency(row.total_expenses)}</td><td>{currency(row.company_profit)}</td>
            </tr>)}</tbody>
            <tfoot><tr><th>Historical total</th><th>{currency(report.historical_totals?.revenue)}</th>
              <th>{currency(report.historical_totals?.total_expenses)}</th><th>{currency(report.historical_totals?.company_profit)}</th></tr></tfoot>
          </table></div>
          <p>Original approved amounts, not recalculated under either policy.</p>
        </>}
        <p>This is a project-income and expense register, not a posted general ledger income statement, balance sheet or cash flow statement.</p>
      </>}
      {mode!=='corporate'&&<>
        <div className="management-summary-6117A">
          <div><span>Approved gross compensation</span><strong>{currency(report.gross_compensation)}</strong></div>
          {mode==='payroll'&&<>
            <div><span>Employee recipient compensation</span><strong>{currency(report.employee_gross)}</strong></div>
            <div><span>Contractor engagement compensation</span><strong>{currency(report.contractor_gross)}</strong></div>
          </>}
        </div>
        {mode==='payroll'&&<>
          <h3>Compensation by recipient</h3>
          <div className="management-table-6113"><table>
            <thead><tr><th>Recipient</th><th>Identity</th><th>Projects</th><th>Approved gross</th></tr></thead>
            <tbody>{report.recipients.map(row=><tr key={row.identity_type+':'+row.identity_id}>
              <td>{row.recipient_name}</td><td>{label(row.identity_type)}</td>
              <td>{row.project_count}</td><td>{currency(row.gross_amount)}</td>
            </tr>)}</tbody>
          </table></div>
          <label>Recipient detail
            <select value={selected} onChange={event=>setSelected(event.target.value)}>
              <option value="">All recipients</option>
              {report.recipients.map(row=><option key={row.identity_type+':'+row.identity_id}
                value={row.identity_type+':'+row.identity_id}>{row.recipient_name} — {label(row.identity_type)}</option>)}
            </select>
          </label>
        </>}
        <PositionTable rows={filtered} showName={mode==='payroll'}/>
        <p>Vendor expenses are excluded. These are approved distribution amounts, not yet earned payroll, deductions, net pay or bank settlement.</p>
      </>}
      {Boolean(report.prior_period_revisions?.length)&&<details>
        <summary>Revisions to prior approval periods ({report.prior_period_revisions?.length})</summary>
        {report.prior_period_revisions?.map(row=><p key={row.project_code}>
          {row.project_code}: first approved {row.first_approval_date}, revised {row.revision_approval_date}.
          Not counted as a second sale. Review for a controlled accounting adjustment.
        </p>)}
      </details>}
      {Boolean(report.review_required?.length)&&<div role="alert">
        <strong>Report incomplete — records require reconciliation.</strong>
        {report.review_required?.map(row=><p key={row.project_code}>{row.project_code}: {row.reason}</p>)}
      </div>}
    </>}
  </section>;
}

export function DistributionPayroll8128({api,actorRole,initialProjectId=''}:{api:API;actorRole:string;initialProjectId?:string}){
  const executive=['CEO','COMPTROLLER'].includes(actorRole);
  const [history,setHistory]=useState(false);
  const [process,setProcess]=useState(Boolean(initialProjectId)&&!initialProjectId.startsWith('weekly:'));
  const [weekly,setWeekly]=useState(initialProjectId.startsWith('weekly:'));
  const [own,setOwn]=useState(false);
  if(own)return <OwnStandardPayroll8137 api={api} onBack={()=>setOwn(false)}/>;
  if(executive&&weekly)return <>
    <button className="quiet" type="button" onClick={()=>setWeekly(false)}>Back to Payroll</button>
    <StandardWeeklyPayroll8224 api={api} initialWeekEnd={initialProjectId.startsWith("weekly:")?initialProjectId.slice(7):""}/>
  </>;
  if(executive&&process)return <>
    <button className="quiet" type="button" onClick={()=>setProcess(false)}>Back to approved compensation</button>
    <StandardExpensePayroll8131 api={api} initialProjectId={initialProjectId}/>
  </>;
  if(history)return <>
    <button className="quiet" type="button" onClick={()=>setHistory(false)}>Back to approved compensation</button>
    <p>Previously recorded payroll history. No new payments or amounts are created here.</p>
    {executive?<ExecutivePayrollHistory7076 api={api}/>:<EmployeePayroll7048 api={api} actorRole={actorRole}/>}
  </>;
  return <>
    {executive&&<div className="actions">
      <button type="button" onClick={()=>setWeekly(true)}>Consolidated weekly payroll</button>
      <button className="quiet" type="button" onClick={()=>setProcess(true)}>Process individual project payroll</button>
    </div>}
    <button type="button" onClick={()=>setOwn(true)}>My payroll statement</button>
    <ApprovedDistributionReports8128 api={api} mode={executive?'payroll':'own'}/>
    <button className="quiet" type="button" onClick={()=>setHistory(true)}>Historical Payroll records</button>
  </>;
}