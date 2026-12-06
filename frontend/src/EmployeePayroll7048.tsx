import React, {useEffect, useState} from 'react';
import {
  payrollDisplayDate7093,
  payrollAmountStyle7093,
  payrollDateFormStyle7093,
  payrollDateLabelStyle7093,
  payrollDateButtonStyle7093,
} from './payrollPresentation7093';

type Api = (path: string, method?: string, body?: any) => Promise<any>;

type Row = {
  project_code: string;
  recipient_name: string;
  category: string;
  period_start: string;
  period_end: string;
  gross_amount: string;
  deduction_amount: string;
  net_amount: string;
  fictional_settled_amount: string;
  fictional_outstanding_amount: string;
  status: string;
  development_only: true;
  actual_bank_settlement_verified: false;
};

type History = {
  actor_role: string;
  scope: string;
  period_start: string;
  period_end: string;
  rows: Row[];
  own_rows?: Row[];
  assigned_employee_rows?: Row[];
  historical_records_included: false;
};

const amounts = [
  'gross_amount',
  'deduction_amount',
  'net_amount',
  'fictional_settled_amount',
  'fictional_outstanding_amount',
] as const;

const roles = [
  'SALES_MANAGER',
  'INSTALLATION_MANAGER',
  'SALES_ASSOCIATE',
  'TECHNICIAN',
];

const statusLabels: Record<string, string> = {
  FICTIONAL_SETTLEMENT_CONFIRMED: 'Fictional settlement confirmed',
  FICTIONAL_PAYMENT_RECORDED: 'Fictional payment recorded',
  FICTIONAL_PAYMENT_AUTHORIZED: 'Fictional payment authorized',
  FICTIONAL_PAYMENT_PREPARED: 'Fictional payment prepared',
  FICTIONAL_NET_APPROVED: 'Fictional net compensation approved',
};

function manager(role: string) {
  return ['SALES_MANAGER','INSTALLATION_MANAGER'].includes(role);
}

function validRow(row: any): row is Row {
  return !!row &&
    ['project_code','recipient_name','category','period_start','period_end']
      .every(key => typeof row[key] === 'string' && row[key].trim()) &&
    amounts.every(key =>
      typeof row[key] === 'string' && /^\d+\.\d{2}$/.test(row[key])
    ) &&
    Object.prototype.hasOwnProperty.call(statusLabels,row.status) &&
    row.development_only === true &&
    row.actual_bank_settlement_verified === false &&
    row.actual_paid_date === null &&
    row.actual_earnings_date === null;
}

export function checkedHistory7048(
  value: any, role: string, start: string, end: string
): History {
  const managed = manager(role);

  if (
    !roles.includes(role) ||
    !value ||
    value.actor_role !== role ||
    value.scope !== (managed
      ? 'OWN_AND_ASSIGNED_EMPLOYEE_HISTORY'
      : 'OWN_INTEGRATED_HISTORY') ||
    value.period_start !== start ||
    value.period_end !== end ||
    value.development_only !== true ||
    value.read_only !== true ||
    value.historical_records_included !== false ||
    value.manager_subordinate_access_enabled !== managed ||
    value.actual_payroll_authorized !== false ||
    value.actual_payment_authorized !== false ||
    value.actual_bank_settlement_verified !== false ||
    value.financial_posting_authorized !== false ||
    !Array.isArray(value.rows) ||
    !value.rows.every(validRow)
  ) {
    throw new Error('Payroll history requires reconciliation.');
  }

  if (managed) {
    if (
      !Array.isArray(value.own_rows) ||
      !Array.isArray(value.assigned_employee_rows) ||
      !value.own_rows.every(validRow) ||
      !value.assigned_employee_rows.every(validRow) ||
      JSON.stringify(value.rows) !== JSON.stringify([
        ...value.own_rows,...value.assigned_employee_rows
      ])
    ) {
      throw new Error('Employee Payroll scope requires reconciliation.');
    }
  } else if (
    'own_rows' in value ||
    'assigned_employee_rows' in value
  ) {
    throw new Error('Unexpected team Payroll history.');
  }

  return value;
}

function currency(value: string) {
  return '$' + Number(value).toLocaleString('en-US',{
    minimumFractionDigits:2,
    maximumFractionDigits:2,
  });
}

function HistoryRows({rows}: {rows: Row[]}) {
  if (!rows.length) {
    return <p>No verified integrated Payroll records are available
      for this reporting period. This does not establish that
      no compensation is due.</p>;
  }

  return <div style={{display:'grid',gap:12}}>
    {rows.map((row,index)=>
      <article key={index} style={{
        border:'1px solid #829DAA',
        borderRadius:8,
        background:'white',
        padding:16,
        overflowWrap:'anywhere',
      }}>
        <h3>{row.project_code}</h3>
        <p><strong>{row.recipient_name}</strong></p>
        <p>Reporting period: {payrollDisplayDate7093(row.period_start)}
          {' to '}{payrollDisplayDate7093(row.period_end)}</p>
        <p>{statusLabels[row.status]}</p>
        <dl style={{
          display:'grid',
          gridTemplateColumns:'minmax(0,1fr) auto',
          gap:8,
        }}>
          <dt>Gross compensation</dt>
          <dd style={payrollAmountStyle7093}>{currency(row.gross_amount)}</dd>
          <dt>Deductions</dt>
          <dd style={payrollAmountStyle7093}>{currency(row.deduction_amount)}</dd>
          <dt>Net compensation</dt>
          <dd style={payrollAmountStyle7093}>{currency(row.net_amount)}</dd>
          <dt>Fictional settlement</dt>
          <dd style={payrollAmountStyle7093}>{currency(row.fictional_settled_amount)}</dd>
          <dt>Fictional outstanding amount</dt>
          <dd style={payrollAmountStyle7093}>{currency(row.fictional_outstanding_amount)}</dd>
        </dl>
      </article>
    )}
  </div>;
}

function localDate(date: Date) {
  const year=date.getFullYear();
  const month=String(date.getMonth()+1).padStart(2,'0');
  const day=String(date.getDate()).padStart(2,'0');
  return `${year}-${month}-${day}`;
}

export function EmployeePayroll7048({
  api,actorRole
}:{
  api: Api;
  actorRole: string;
}) {
  const today=new Date();
  const [start,setStart]=useState(
    localDate(new Date(today.getFullYear(),0,1))
  );
  const [end,setEnd]=useState(localDate(today));
  const [period,setPeriod]=useState({start,end});
  const [history,setHistory]=useState<History|null>(null);
  const [loading,setLoading]=useState(true);
  const [error,setError]=useState('');
  const [revision,setRevision]=useState(0);

  useEffect(()=>{
    let active=true;

    setHistory(null);
    setError('');
    setLoading(true);

    const query=new URLSearchParams({
      start_date:period.start,
      end_date:period.end,
    });

    async function load() {
      try {
        const value=await api(
          `employee-payroll/history/?${query.toString()}`
        );
        const checked=checkedHistory7048(
          value,actorRole,period.start,period.end
        );
        if(active) setHistory(checked);
      } catch {
        if(active) setError(
          'Payroll history is unavailable. Contact the Comptroller if this continues.'
        );
      } finally {
        if(active) setLoading(false);
      }
    }

    void load();

    return ()=>{active=false;};
  },[actorRole,period.start,period.end,revision]);

  function reviewPeriod(event: React.FormEvent) {
    event.preventDefault();

    const first=Date.parse(start);
    const last=Date.parse(end);

    if (
      !Number.isFinite(first) ||
      !Number.isFinite(last) ||
      first>last ||
      (last-first)/86400000>366
    ) {
      setHistory(null);
      setError('Select a valid reporting period of no more than 366 days.');
      return;
    }

    setHistory(null);
    setError('');
    setLoading(true);
    setPeriod({start,end});
    setRevision(value=>value+1);
  }

  return <section aria-label="Employee Payroll" style={{
    color:'#142B3B',
    maxWidth:1080,
    margin:'0 auto',
    padding:18,
  }}>

    <p>{manager(actorRole)
      ? 'Review your Payroll and permitted assigned employee records.'
      : 'Review your own Payroll records.'}</p>

    <div className="veridian-notification--awaiting-others">
      <strong>Development history only</strong>
      <p>These are retained fictional Payroll records.
        Historical coverage is incomplete. No actual payment
        or bank settlement is established by this workspace.</p>
    </div>

    <form onSubmit={reviewPeriod}
      style={payrollDateFormStyle7093}>
      <label style={payrollDateLabelStyle7093}>Start date
        <input type="date" value={start} required
          onChange={event=>setStart(event.target.value)}/>
      </label>
      <label style={payrollDateLabelStyle7093}>End date
        <input type="date" value={end} required
          onChange={event=>setEnd(event.target.value)}/>
      </label>
      <button type="submit" disabled={loading}
        style={payrollDateButtonStyle7093}>View Payroll</button>
    </form>

    {loading&&<p role="status">Loading verified Payroll history...</p>}
    {error&&<p role="alert">{error}</p>}

    {!loading&&!error&&history&&<>
      <h2>My Payroll</h2>
      <HistoryRows rows={history.own_rows??history.rows}/>
      {manager(actorRole)&&<>
        <h2>Assigned employee Payroll</h2>
        <p>Only records permitted by current employee
          reporting relationships are included.</p>
        <HistoryRows rows={history.assigned_employee_rows??[]}/>
      </>}
    </>}
  </section>;
}