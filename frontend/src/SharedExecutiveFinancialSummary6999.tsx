import {useEffect,useRef,useState} from 'react';
import {ProcessingBanner6279} from './ProcessingBanner6279';
import './SharedExecutiveFinancialSummary6999.css';

type API=<T>(
  path:string,method?:string,data?:unknown
)=>Promise<T>;

type Period={start:string;end:string};

type Limitation={
  code:string;
  label:string;
  period_start?:string;
};

type Report={
  policy_version:string;
  report_scope:string;
  period_start:string;
  period_end:string;
  financial_statement_digest:string;
  performance:{
    revenue:string;
    gross_profit:string;
    operating_profit:string;
    net_income:string;
    gross_margin_percent:string;
    operating_margin_percent:string;
    net_income_margin_percent:string;
  };
  financial_position:{
    total_assets:string;
    total_liabilities:string;
    total_equity:string;
    current_assets:string;
    current_liabilities:string;
    working_capital:string;
    current_ratio:string|null;
    liabilities_to_equity_ratio:string|null;
  };
  cash_position:{
    opening_recorded_cash:string;
    net_operating_cash_flow:string;
    net_investing_cash_flow:string;
    net_financing_cash_flow:string;
    net_recorded_cash_movement:string;
    closing_recorded_cash:string;
    actual_verified_bank_balance:null;
  };
  accounting_controls:{
    approved_period_journal_count:number;
    unapproved_period_journal_count:number;
    unclassified_cash_transaction_count:number;
    three_statements_reconciled:boolean;
  };
  reporting_limitations:Limitation[];
  actual_financial_statement_established:boolean;
  actual_bank_balance_established:boolean;
  accounting_policy_approved:boolean;
  lender_ready:boolean;
  approved_general_ledger_report:boolean;
  financial_posting_authorized:boolean;
  operational_posting_enabled:boolean;
  development_only:boolean;
  read_only:boolean;
  summary_digest:string;
};

function isDate(value:string){
  return /^[0-9]{4}-[0-9]{2}-[0-9]{2}$/.test(value)
    && !Number.isNaN(Date.parse(value))
    && new Date(value).toISOString().slice(0,10)===value;
}

function easternToday(){
  const parts=new Intl.DateTimeFormat('en-CA',{
    timeZone:'America/New_York',
    year:'numeric',
    month:'2-digit',
    day:'2-digit',
  }).formatToParts(new Date());

  const part=(name:string)=>
    parts.find(item=>item.type===name)?.value||'';

  return `${part('year')}-${part('month')}-${part('day')}`;
}

function money(value:string|null|undefined){
  if(value===null||value===undefined)return 'Not established';

  if(!/^-?[0-9]+\.[0-9]{2}$/.test(value)){
    throw new Error('Financial amount requires review.');
  }

  const amount=Number(value);

  if(!Number.isSafeInteger(Math.round(amount*100))){
    throw new Error('Financial amount exceeds supported range.');
  }

  return amount.toLocaleString('en-US',{
    style:'currency',
    currency:'USD',
  });
}

function ratio(value:string|null|undefined){
  if(value===null||value===undefined)return 'Not established';

  if(!/^-?[0-9]+(\.[0-9]+)?$/.test(value)){
    throw new Error('Financial ratio requires review.');
  }

  return value;
}

function dateLabel(value:string){
  if(!isDate(value))return 'Requires review';

  const [year,month,day]=value.split('-');

  return `${month}/${day}/${year}`;
}

function validate(data:Report,period:Period){
  if(
    !data||
    data.policy_version!=='EXECUTIVE_FINANCIAL_SUMMARY_6927'||
    data.report_scope!=='EXECUTIVE_FICTIONAL_LEDGER_SUMMARY'||
    data.period_start!==period.start||
    data.period_end!==period.end||
    data.development_only!==true||
    data.read_only!==true||
    data.financial_posting_authorized!==false||
    data.operational_posting_enabled!==false||
    data.actual_financial_statement_established!==false||
    data.actual_bank_balance_established!==false||
    data.accounting_policy_approved!==false||
    data.lender_ready!==false||
    data.approved_general_ledger_report!==true||
    !/^[a-f0-9]{64}$/.test(data.summary_digest)||
    !/^[a-f0-9]{64}$/.test(data.financial_statement_digest)||
    !data.performance||
    !data.financial_position||
    !data.cash_position||
    !data.accounting_controls||
    !Array.isArray(data.reporting_limitations)||
    data.cash_position.actual_verified_bank_balance!==null
  ){
    throw new Error('Executive financial summary requires review.');
  }

  const amounts=[
    data.performance.revenue,
    data.performance.gross_profit,
    data.performance.operating_profit,
    data.performance.net_income,
    data.financial_position.total_assets,
    data.financial_position.total_liabilities,
    data.financial_position.total_equity,
    data.financial_position.current_assets,
    data.financial_position.current_liabilities,
    data.financial_position.working_capital,
    data.cash_position.opening_recorded_cash,
    data.cash_position.net_operating_cash_flow,
    data.cash_position.net_investing_cash_flow,
    data.cash_position.net_financing_cash_flow,
    data.cash_position.net_recorded_cash_movement,
    data.cash_position.closing_recorded_cash,
  ];

  for(const amount of amounts){
    if(typeof amount!=='string'){
      throw new Error('Required approved-ledger amount unavailable.');
    }
    money(amount);
  }

  for(const value of [
    data.performance.gross_margin_percent,
    data.performance.operating_margin_percent,
    data.performance.net_income_margin_percent,
    data.financial_position.current_ratio,
    data.financial_position.liabilities_to_equity_ratio,
  ]){
    ratio(value);
  }

  for(const value of [
    data.accounting_controls.approved_period_journal_count,
    data.accounting_controls.unapproved_period_journal_count,
    data.accounting_controls.unclassified_cash_transaction_count,
  ]){
    if(!Number.isSafeInteger(value)||value<0){
      throw new Error('Accounting record count requires review.');
    }
  }

  if(typeof data.accounting_controls.three_statements_reconciled!=='boolean'){
    throw new Error('Financial reconciliation status requires review.');
  }

  for(const item of data.reporting_limitations){
    if(
      !item||
      typeof item.code!=='string'||
      typeof item.label!=='string'||
      !item.label.trim()
    ){
      throw new Error('Reporting limitation requires review.');
    }
  }

  return data;
}

function MoneyTable({
  title,rows,
}:{
  title:string;
  rows:[string,string][];
}){
  return <section className="ves6999-panel">
    <h3>{title}</h3>
    <table className="ves6999-table">
      <tbody>
        {rows.map(([label,value])=>
          <tr key={label}>
            <th scope="row">{label}</th>
            <td>{value}</td>
          </tr>
        )}
      </tbody>
    </table>
  </section>;
}

export function SharedExecutiveFinancialSummary6999({
  api,
}:{
  api:API;
}){
  const today=easternToday();

  const [start,setStart]=useState(today.slice(0,7)+'-01');
  const [end,setEnd]=useState(today);

  const [selection,setSelection]=useState<Period|null>(null);

  const [report,setReport]=useState<Report|null>(null);
  const [loading,setLoading]=useState(false);
  const [error,setError]=useState('');
  const [revision,setRevision]=useState(0);

  const apiRef=useRef(api);
  apiRef.current=api;

  useEffect(()=>{
    if(!selection)return;

    let active=true;

    setLoading(true);
    setReport(null);
    setError('');

    const query=new URLSearchParams({
      period_start:selection.start,
      period_end:selection.end,
    });

    void apiRef.current<Report>(
      'shared-financial-reporting/executive-summary/?'+
      query.toString()
    ).then(data=>{
      if(active)setReport(validate(data,selection));
    }).catch(reason=>{
      if(active){
        setReport(null);
        setError(reason instanceof Error
          ?reason.message
          :'Unable to load the executive financial summary.');
      }
    }).finally(()=>{
      if(active)setLoading(false);
    });

    return ()=>{active=false;};
  },[selection,revision]);

  function load(){
    setReport(null);
    setError('');

    if(
      !isDate(start)||
      !isDate(end)||
      start>end||
      end>today
    ){
      setError('Enter a valid reporting period ending today or earlier.');
      return;
    }

    setSelection({start,end});
    setRevision(value=>value+1);
  }

  const p=report?.performance;
  const f=report?.financial_position;
  const c=report?.cash_position;
  const a=report?.accounting_controls;

  return <section className="ves6999" aria-label="Executive Financial Summary">
    <div className="ves6999-heading">
      <h2>Executive Financial Summary</h2>
      <p>Green Energy Contracting Corporation</p>
    </div>

    <div className="ves6999-period">
      <label>
        Period start
        <input type="date"
          value={start}
          max={today}
          disabled={loading}
          onChange={event=>setStart(event.target.value)}/>
      </label>

      <label>
        Period end
        <input type="date"
          value={end}
          min={start}
          max={today}
          disabled={loading}
          onChange={event=>setEnd(event.target.value)}/>
      </label>

      <button type="button"
        disabled={loading}
        onClick={load}>
        View financial summary
      </button>
    </div>

    <p className="ves6999-notice">
      Fictional acceptance records. Read-only approved-ledger
      reporting. Not certified company financial statements.
    </p>

    {loading&&<ProcessingBanner6279
      title="Preparing your executive financial summary..."
      detail="VERIDIAN is checking approved financial records."
    />}

    {error&&<p role="alert" className="error">{error}</p>}

    {!selection&&!error&&<p className="muted">
      Choose a reporting period to view the financial summary.
    </p>}

    {report&&p&&f&&c&&a&&<>
      <p className="ves6999-dates">
        Reporting period: {dateLabel(report.period_start)}
        {' to '}{dateLabel(report.period_end)}
      </p>

      <div className="ves6999-metrics">
        {([
          ['Revenue',p.revenue],
          ['Gross profit',p.gross_profit],
          ['Net income',p.net_income],
          ['Recorded cash',c.closing_recorded_cash],
        ] as [string,string][]).map(([label,value])=>
          <div className="ves6999-metric" key={label}>
            <span>{label}</span>
            <strong>{money(value)}</strong>
          </div>
        )}
      </div>

      <div className="ves6999-grid">
        <MoneyTable title="Financial performance" rows={[
          ['Revenue',money(p.revenue)],
          ['Gross profit',money(p.gross_profit)],
          ['Operating profit',money(p.operating_profit)],
          ['Net income',money(p.net_income)],
          ['Gross profit margin',ratio(p.gross_margin_percent)+'%'],
          ['Operating profit margin',ratio(p.operating_margin_percent)+'%'],
          ['Net income margin',ratio(p.net_income_margin_percent)+'%'],
        ]}/>

        <MoneyTable title="Financial position" rows={[
          ['Total assets',money(f.total_assets)],
          ['Total liabilities',money(f.total_liabilities)],
          ['Total equity',money(f.total_equity)],
          ['Current assets',money(f.current_assets)],
          ['Current liabilities',money(f.current_liabilities)],
          ['Working capital',money(f.working_capital)],
          ['Current ratio',ratio(f.current_ratio)],
          ['Liabilities to equity',ratio(f.liabilities_to_equity_ratio)],
        ]}/>
      </div>

      <MoneyTable title="Cash position" rows={[
        ['Opening recorded cash',money(c.opening_recorded_cash)],
        ['Net operating cash flow',money(c.net_operating_cash_flow)],
        ['Net investing cash flow',money(c.net_investing_cash_flow)],
        ['Net financing cash flow',money(c.net_financing_cash_flow)],
        ['Net recorded cash movement',money(c.net_recorded_cash_movement)],
        ['Closing recorded cash',money(c.closing_recorded_cash)],
        ['Actual verified bank balance',money(c.actual_verified_bank_balance)],
      ]}/>

      <section className="ves6999-panel">
        <h3>Accounting controls</h3>

        <div className="ves6999-reconciliation"
          data-reconciled={a.three_statements_reconciled}>
          {a.three_statements_reconciled
            ?'Three financial statements reconciled'
            :'Financial reconciliation requires review'}
        </div>

        <p>Approved accounting journals: {a.approved_period_journal_count}</p>
        <p>Unapproved accounting journals: {a.unapproved_period_journal_count}</p>
        <p>Unclassified cash transactions: {a.unclassified_cash_transaction_count}</p>
      </section>

      <section className="ves6999-panel">
        <h3>Reporting limitations</h3>

        {report.reporting_limitations.length===0
          ?<p>No additional limitations reported.</p>
          :<ul className="ves6999-limitations">
            {report.reporting_limitations.map((item,index)=>
              <li key={item.code+'-'+index}>
                {item.label}
                {item.period_start
                  ?' - '+dateLabel(item.period_start)
                  :''}
              </li>
            )}
          </ul>}

        <p>
          Actual bank balances, production accounting policy
          and lender readiness remain unestablished.
        </p>
      </section>

      <details className="ves6999-panel">
        <summary>Financial report verification details</summary>
        <p className="ves6999-digest">
          Report fingerprint: {report.summary_digest}
        </p>
        <p className="ves6999-digest">
          Financial statement fingerprint:
          {' '}{report.financial_statement_digest}
        </p>
      </details>
    </>}
  </section>;
}