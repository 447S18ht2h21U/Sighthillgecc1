import {useEffect,useState} from 'react';
import type {FormEvent} from 'react';
import {
  payrollDisplayDate7093,
  payrollAmountStyle7093,
  payrollDateFormStyle7093,
  payrollDateLabelStyle7093,
  payrollDateButtonStyle7093,
} from './payrollPresentation7093';

type API=<T>(
  path:string,method?:string,data?:unknown
)=>Promise<T>;

const fields=[
  'gross_amount',
  'deduction_amount',
  'net_amount',
  'fictional_settled_amount',
  'fictional_outstanding_amount',
] as const;

type AmountField=typeof fields[number];
type Totals=Record<AmountField,string>;

type Row=Totals&{
  project_code:string;
  recipient_name:string;
  category:string;
  period_start:string;
  period_end:string;
  status:string;
  historical_record?:true;
  historical_account_binding_verified?:false;
};

type History={
  rows:Row[];
  totals:Totals;
  historical_records_included:boolean;
};

const labels:Record<AmountField,string>={
  gross_amount:'Gross Payroll',
  deduction_amount:'Deductions',
  net_amount:'Net Payroll',
  fictional_settled_amount:'Fictional settlement',
  fictional_outstanding_amount:'Fictional outstanding amount',
};

const statuses:Record<string,string>={
  FICTIONAL_SETTLEMENT_CONFIRMED:'Fictional settlement confirmed',
  FICTIONAL_PAYMENT_RECORDED:'Fictional payment recorded',
  FICTIONAL_PAYMENT_AUTHORIZED:'Fictional payment authorized',
  FICTIONAL_PAYMENT_PREPARED:'Fictional payment prepared',
  FICTIONAL_NET_APPROVED:'Fictional net compensation approved',
};

function cents(value:unknown):number {
  if(typeof value!=='string'||!/^\d+\.\d{2}$/.test(value)){
    throw new Error('Payroll amount requires reconciliation.');
  }
  const result=Number(value.replace('.',''));
  if(!Number.isSafeInteger(result)||result<0){
    throw new Error('Payroll amount requires reconciliation.');
  }
  return result;
}

function money(value:string){
  return (cents(value)/100).toLocaleString('en-US',{
    style:'currency',currency:'USD',
  });
}

function validDate(value:unknown):value is string {
  return typeof value==='string'&&
    /^\d{4}-\d{2}-\d{2}$/.test(value)&&
    Number.isFinite(Date.parse(value))&&
    new Date(value+'T00:00:00Z').toISOString().slice(0,10)===value;
}

function validPeriod(start:string,end:string){
  return validDate(start)&&validDate(end)&&start<=end&&
    (Date.parse(end)-Date.parse(start))/86400000<=366;
}

export function checkedExecutiveHistory7076(
  value:any,start:string,end:string
):History {
  if(!validPeriod(start,end)||!value||
    !['CEO','COMPTROLLER'].includes(value.actor_role)||
    value.scope!=='EXECUTIVE_INTEGRATED_HISTORY'||
    value.period_start!==start||
    value.period_end!==end||
    value.development_only!==true||
    value.read_only!==true||
    value.manager_subordinate_access_enabled!==false||
    value.actual_payroll_authorized!==false||
    value.actual_payment_authorized!==false||
    value.actual_bank_settlement_verified!==false||
    value.financial_posting_authorized!==false||
    'own_rows' in value||
    'assigned_employee_rows' in value||
    !Array.isArray(value.rows)||
    !value.totals
  ){
    throw new Error('Executive Payroll evidence requires review.');
  }

  const sums:Record<AmountField,number>={
    gross_amount:0,
    deduction_amount:0,
    net_amount:0,
    fictional_settled_amount:0,
    fictional_outstanding_amount:0,
  };

  for(const row of value.rows){
    if(!row||
      !['project_code','recipient_name','category'].every(
        key=>typeof row[key]==='string'&&row[key].trim()
      )||
      !validDate(row.period_start)||
      !validDate(row.period_end)||
      row.period_start>row.period_end||
      row.period_end<start||
      row.period_start>end||
      row.reporting_period_is_approval_based!==true||
      !Object.prototype.hasOwnProperty.call(statuses,row.status)||
      row.development_only!==true||
      row.actual_bank_settlement_verified!==false||
      row.actual_earnings_date!==null||
      row.actual_paid_date!==null||
      ('historical_record' in row&&row.historical_record!==true)||
      (row.historical_record===true&&
        row.historical_account_binding_verified!==false)
    ){
      throw new Error('Payroll record requires reconciliation.');
    }

    const gross=cents(row.gross_amount);
    const deductions=cents(row.deduction_amount);
    const net=cents(row.net_amount);
    const settled=cents(row.fictional_settled_amount);
    const outstanding=cents(row.fictional_outstanding_amount);

    if(gross!==deductions+net||
       net!==settled+outstanding||
       (row.status==='FICTIONAL_SETTLEMENT_CONFIRMED'
         ? settled!==net
         : settled!==0)){
      throw new Error('Payroll record amounts do not reconcile.');
    }

    for(const field of fields){
      sums[field]+=cents(row[field]);
      if(!Number.isSafeInteger(sums[field])){
        throw new Error('Payroll totals require reconciliation.');
      }
    }
  }

  if(value.historical_records_included!==
    value.rows.some((row:Row)=>row.historical_record===true)){
    throw new Error('Historical Payroll coverage differs.');
  }

  for(const field of fields){
    if(sums[field]!==cents(value.totals[field])){
      throw new Error('Payroll totals do not reconcile.');
    }
  }

  return value;
}

const displayDate=payrollDisplayDate7093;

function displayCategory(value:string){
  if(value==='EMPLOYEE')return 'Employee';
  if(value==='CONTRACTOR')return 'Contractor';
  return value;
}
function easternToday(){
  const parts=new Intl.DateTimeFormat('en-US',{
    timeZone:'America/New_York',
    year:'numeric',month:'2-digit',day:'2-digit',
  }).formatToParts(new Date());
  const part=(key:string)=>
    parts.find(item=>item.type===key)?.value||'';
  return `${part('year')}-${part('month')}-${part('day')}`;
}

const th={
  background:'#142B3B',
  color:'#FFFFFF',
  textAlign:'left' as const,
  padding:10,
};

const td={
  padding:10,
  borderBottom:'1px solid #829DAA',
};

const numeric={
  ...td,
  ...payrollAmountStyle7093,
};

export function ExecutivePayrollHistory7076({api}:{api:API}){
  const today=easternToday();
  const [start,setStart]=useState(today.slice(0,4)+'-01-01');
  const [end,setEnd]=useState(today);
  const [request,setRequest]=useState({
    start:today.slice(0,4)+'-01-01',
    end:today,
    revision:0,
  });

  const [history,setHistory]=useState<History|null>(null);
  const [loading,setLoading]=useState(true);
  const [error,setError]=useState('');

  useEffect(()=>{
    let active=true;
    setHistory(null);
    setError('');
    setLoading(true);

    const query=new URLSearchParams({
      start_date:request.start,
      end_date:request.end,
    });

    void api<unknown>(
      `employee-payroll/history/?${query.toString()}`,'GET'
    ).then(value=>{
      const checked=checkedExecutiveHistory7076(
        value,request.start,request.end
      );
      if(active)setHistory(checked);
    }).catch(()=>{
      if(active)setError(
        'Payroll history could not be verified. No unverified totals are displayed.'
      );
    }).finally(()=>{
      if(active)setLoading(false);
    });

    return ()=>{active=false;};
  },[api,request]);

  function review(event:FormEvent){
    event.preventDefault();
    if(!validPeriod(start,end)){
      setHistory(null);
      setError(
        'Select a valid reporting period of no more than 366 days.'
      );
      return;
    }
    setHistory(null);
    setError('');
    setLoading(true);
    setRequest(previous=>({
      start,end,revision:previous.revision+1,
    }));
  }

  const groups=new Map<string,Row[]>();

  for(const row of history?.rows||[]){
    const key=[
      row.period_start,
      row.period_end,
      row.historical_record?'Historical records':'Integrated records',
    ].join('|');

    const group=groups.get(key)||[];
    group.push(row);
    groups.set(key,group);
  }

  return <section aria-label="Company-wide Payroll history"
    style={{color:'#142B3B',minWidth:0}}>

    <h2>Payroll History</h2>
    <p>Review verified company-wide Payroll records
      for the selected reporting period.</p>

    <div className="veridian-notification--awaiting-others">
      <strong>Development history only</strong>
      <p>These are retained fictional Payroll records.
        No actual payment or bank settlement is established.
        Historical personal account attribution remains unverified.</p>
    </div>

    <form onSubmit={review}
      style={payrollDateFormStyle7093}>
      <label style={payrollDateLabelStyle7093}>Start date
        <input type="date" required value={start}
          onChange={event=>setStart(event.target.value)}/>
      </label>
      <label style={payrollDateLabelStyle7093}>End date
        <input type="date" required value={end}
          onChange={event=>setEnd(event.target.value)}/>
      </label>
      <button type="submit" disabled={loading}
        style={payrollDateButtonStyle7093}>
        View Payroll
      </button>
    </form>

    {loading&&<p role="status">Loading verified Payroll history...</p>}
    {error&&<p role="alert">{error}</p>}

    {!loading&&!error&&history&&<>
      <p>Selected dates: {displayDate(request.start)} through {displayDate(request.end)}.
        Records are included when their approval-based
        reporting period overlaps these dates.</p>

      <div className="management-summary-6117A" style={{
        display:'grid',
        gridTemplateColumns:'repeat(auto-fit,minmax(min(100%,250px),1fr))',
        gap:12,
        maxWidth:900,
      }}>
        {fields.map(field=><div key={field}>
          <p>{labels[field]}</p>
          <strong>{money(history.totals[field])}</strong>
        </div>)}
        <div>
          <p>Verified compensation records</p>
          <strong>{history.rows.length}</strong>
        </div>
      </div>

      {!history.rows.length&&<p>
        No verified Payroll records are available for this period.
        This does not establish that no compensation is due.
      </p>}

      {[...groups.entries()].map(([key,rows])=>{
        const [first,last,category]=key.split('|');

        return <section key={key} style={{marginTop:24,minWidth:0}}>
          <h3>{displayDate(first)} through {displayDate(last)}</h3>
          <p><strong>{category}</strong></p>

          <div style={{overflowX:'auto',maxWidth:'100%'}}>
            <table style={{
              width:'100%',
              borderCollapse:'collapse',
            }}>
              <thead>
                <tr>
                  <th scope="col" style={th}>Recipient</th>
                  <th scope="col" style={th}>Project</th>
                  <th scope="col" style={th}>Category</th>
                  {fields.map(field=>
                    <th scope="col" key={field}
                      style={{...th,textAlign:'right'}}>
                      {labels[field]}
                    </th>
                  )}
                  <th scope="col" style={th}>Status</th>
                </tr>
              </thead>
              <tbody>
                {rows.map((row,index)=>
                  <tr key={index}>
                    <td style={td}>{row.recipient_name}</td>
                    <td style={td}>{row.project_code}</td>
                    <td style={td}>{displayCategory(row.category)}</td>
                    {fields.map(field=>
                      <td key={field} style={numeric}>
                        {money(row[field])}
                      </td>
                    )}
                    <td style={td}>{statuses[row.status]}</td>
                  </tr>
                )}
                <tr>
                  <td colSpan={3} style={td}>
                    <strong>Period total</strong>
                  </td>
                  {fields.map(field=>
                    <td key={field} style={numeric}>
                      <strong>{money(
                        (rows.reduce(
                          (sum,row)=>sum+cents(row[field]),0
                        )/100).toFixed(2)
                      )}</strong>
                    </td>
                  )}
                  <td style={td}/>
                </tr>
              </tbody>
            </table>
          </div>
        </section>;
      })}
    </>}
  </section>;
}