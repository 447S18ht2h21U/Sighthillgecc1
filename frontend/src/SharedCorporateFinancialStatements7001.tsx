import {useEffect,useRef,useState} from 'react';
import {ProcessingBanner6279} from './ProcessingBanner6279';
import {IntegratedFinancialStatements6244} from './IntegratedFinancialStatements6244';
import './SharedExecutiveFinancialSummary6999.css';

type API=<T>(
  path:string,method?:string,data?:unknown
)=>Promise<T>;

type Dict=Record<string,unknown>;
type Period={start:string;end:string};

type Tab='income'|'balance'|'cash'|'reconciliation';

type Account={
  account_code:string;
  account_name:string;
  classification:string;
  statement_group:string;
  amount:string;
};

const incomeFields=[
  ['Revenue','revenue'],
  ['Cost of goods sold','cost_of_goods_sold'],
  ['Gross profit','gross_profit'],
  ['Operating expenses','operating_expenses'],
  ['Operating profit','operating_profit'],
  ['Other income','other_income'],
  ['Other expenses','other_expenses'],
  ['Income before tax','pretax_income'],
  ['Recorded income tax expense','income_tax_expense'],
  ['Total expenses','total_expenses'],
  ['Net income','net_income'],
] as const;

const balanceFields=[
  ['Total assets','total_assets'],
  ['Total liabilities','total_liabilities'],
  ['Recorded equity','recorded_equity'],
  ['Prior-period unclosed earnings','prior_period_unclosed_earnings'],
  ['Current-period income','current_period_income'],
  ['Cumulative unclosed earnings','cumulative_unclosed_earnings'],
  ['Total equity','total_equity'],
  ['Total liabilities and equity','total_liabilities_and_equity'],
] as const;

const cashFields=[
  ['Opening recorded cash','opening_recorded_cash'],
  ['Customer receipts','customer_receipts'],
  ['Vendor payments (outflow)','vendor_payments'],
  ['Payroll payments (outflow)','payroll_payments'],
  ['Other operating cash movement','other_operating_cash_movement'],
  ['Net operating cash flow','net_operating_cash_flow'],
  ['Net investing cash flow','net_investing_cash_flow'],
  ['Net financing cash flow','net_financing_cash_flow'],
  ['Opening balance adjustments','opening_balance_adjustments'],
  ['Unclassified cash movement','unclassified_cash_movement'],
  ['Net recorded cash movement','net_recorded_cash_movement'],
  ['Closing recorded cash','closing_recorded_cash'],
] as const;

const incomeGroups=[
  ['Revenue accounts','revenue_accounts'],
  ['Cost of goods sold accounts','cost_of_goods_sold_accounts'],
  ['Operating expense accounts','operating_expense_accounts'],
  ['Other income accounts','other_income_accounts'],
  ['Other expense accounts','other_expense_accounts'],
  ['Income tax accounts','income_tax_accounts'],
] as const;

const balanceGroups=[
  ['Asset accounts','asset_accounts'],
  ['Liability accounts','liability_accounts'],
  ['Equity accounts','equity_accounts'],
] as const;

function object(value:unknown):Dict{
  if(!value||typeof value!=='object'||Array.isArray(value)){
    throw new Error('Required financial report details are unavailable.');
  }
  return value as Dict;
}

function text(value:unknown):string{
  if(typeof value!=='string'||!value.trim()){
    throw new Error('Required financial report information is unavailable.');
  }
  return value;
}

function digest(value:unknown){
  return /^[a-f0-9]{64}$/.test(text(value));
}

function cents(value:unknown):bigint{
  if(typeof value!=='string'||!/^-?\d{1,16}\.\d{2}$/.test(value)){
    throw new Error('Financial amount requires review.');
  }

  return BigInt(value.replace('.',''));
}

function money(value:unknown):string{
  if(value===null)return 'Not established';

  const total=cents(value);
  const negative=total<0n;
  const absolute=negative?-total:total;
  const whole=(absolute/100n).toLocaleString('en-US');
  const fraction=(absolute%100n).toString().padStart(2,'0');
  const result='$'+whole+'.'+fraction;

  return negative?'('+result+')':result;
}

function count(value:unknown):number{
  if(typeof value!=='number'||!Number.isSafeInteger(value)||value<0){
    throw new Error('Accounting record count requires review.');
  }
  return value;
}

function boolean(value:unknown):boolean{
  if(typeof value!=='boolean'){
    throw new Error('Accounting control status requires review.');
  }
  return value;
}

function isDate(value:string){
  return /^\d{4}-\d{2}-\d{2}$/.test(value)
    && !Number.isNaN(Date.parse(value))
    && new Date(value).toISOString().slice(0,10)===value;
}

function dateLabel(value:unknown){
  const raw=text(value);

  if(!isDate(raw)){
    throw new Error('Financial report date requires review.');
  }

  const [year,month,day]=raw.split('-');
  return `${month}/${day}/${year}`;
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

function records(value:unknown):Dict[]{
  if(!Array.isArray(value)){
    throw new Error('Supporting accounting records require review.');
  }
  return value.map(object);
}

function accounts(value:unknown):Account[]{
  return records(value).map(row=>{
    const result={
      account_code:text(row.account_code),
      account_name:text(row.account_name),
      classification:text(row.classification),
      statement_group:text(row.statement_group),
      amount:text(row.amount),
    };

    cents(result.amount);
    return result;
  });
}

function sumAccounts(value:unknown):bigint{
  return accounts(value).reduce(
    (total,row)=>total+cents(row.amount),0n
  );
}

function validateReport(raw:unknown,period:Period){
  const report=object(raw);

  if(
    report.policy_version!=='APPROVED_LEDGER_CASH_FLOW_6926'||
    report.report_scope!=='THREE_APPROVED_FICTIONAL_LEDGER_STATEMENTS'||
    report.period_start!==period.start||
    report.period_end!==period.end||
    report.development_only!==true||
    report.read_only!==true||
    report.approved_general_ledger_report!==true||
    report.financial_posting_authorized!==false||
    report.actual_financial_statement_established!==false||
    report.corporate_financial_statement_complete!==false||
    report.accounting_policy_approved!==false||
    report.lender_ready!==false||
    !digest(report.report_digest)||
    !digest(report.approved_statement_source_digest)
  ){
    throw new Error('Shared financial statement safeguards require review.');
  }

  const income=object(report.income_statement);
  const balance=object(report.balance_sheet);
  const cash=object(report.cash_flow_statement);

  for(const [,key] of incomeFields)cents(income[key]);
  for(const [,key] of balanceFields)cents(balance[key]);
  for(const [,key] of cashFields)cents(cash[key]);

  for(const [,key] of incomeGroups)accounts(income[key]);
  for(const [,key] of balanceGroups)accounts(balance[key]);

  const reconciled=boolean(report.three_statements_reconciled);
  const classified=boolean(report.cash_classification_complete);
  const balanced=boolean(balance.balanced);
  const cashReconciled=boolean(cash.cash_reconciliation_verified);

  if(
    cash.period_start!==period.start||
    cash.period_end!==period.end||
    cash.method!=='DIRECT'||
    cash.development_only!==true||
    cash.read_only!==true||
    cash.financial_posting_authorized!==false||
    cash.operational_posting_enabled!==false||
    cash.actual_bank_balance!==null||
    cash.actual_bank_reconciliation_established!==false||
    cash.actual_financial_statement_established!==false||
    cash.unapproved_journals_excluded!==true||
    cash.cash_classification_complete!==classified||
    !digest(cash.cash_flow_digest)
  ){
    throw new Error('Cash flow reporting safeguards require review.');
  }

  const incomeChecks=[
    sumAccounts(income.revenue_accounts)===cents(income.revenue),
    sumAccounts(income.cost_of_goods_sold_accounts)===cents(income.cost_of_goods_sold),
    sumAccounts(income.operating_expense_accounts)===cents(income.operating_expenses),
    sumAccounts(income.other_income_accounts)===cents(income.other_income),
    sumAccounts(income.other_expense_accounts)===cents(income.other_expenses),
    sumAccounts(income.income_tax_accounts)===cents(income.income_tax_expense),
    cents(income.revenue)-cents(income.cost_of_goods_sold)===cents(income.gross_profit),
    cents(income.gross_profit)-cents(income.operating_expenses)===cents(income.operating_profit),
    cents(income.operating_profit)+cents(income.other_income)-cents(income.other_expenses)===cents(income.pretax_income),
    cents(income.pretax_income)-cents(income.income_tax_expense)===cents(income.net_income),
  ];

  if(incomeChecks.some(value=>!value)){
    throw new Error('Income statement amounts require reconciliation.');
  }

  if(
    sumAccounts(balance.asset_accounts)!==cents(balance.total_assets)||
    sumAccounts(balance.liability_accounts)!==cents(balance.total_liabilities)||
    sumAccounts(balance.equity_accounts)!==cents(balance.recorded_equity)||
    cents(balance.total_liabilities)+cents(balance.total_equity)!==cents(balance.total_liabilities_and_equity)||
    cents(balance.current_period_income)!==cents(income.net_income)||
    balanced!==(cents(balance.total_assets)===cents(balance.total_liabilities_and_equity))
  ){
    throw new Error('Balance sheet amounts require reconciliation.');
  }

  if(
    cents(cash.customer_receipts)
      -cents(cash.vendor_payments)
      -cents(cash.payroll_payments)
      +cents(cash.other_operating_cash_movement)
      !==cents(cash.net_operating_cash_flow)
  ){
    throw new Error('Operating cash movement requires reconciliation.');
  }

  if(cashReconciled&&
    cents(cash.opening_recorded_cash)+cents(cash.net_recorded_cash_movement)
      !==cents(cash.closing_recorded_cash)
  ){
    throw new Error('Closing recorded cash requires reconciliation.');
  }

  if(reconciled&&(!balanced||!cashReconciled||!classified)){
    throw new Error('Financial reconciliation status differs.');
  }

  const approved=count(cash.approved_period_journal_count);
  const unapproved=count(cash.unapproved_period_journal_count);
  const unclassified=count(cash.unclassified_transaction_count);

  const cashDetails=records(cash.cash_transaction_details);

  for(const row of cashDetails){
    text(row.source_reference);
    text(row.classification);
    dateLabel(row.accounting_date);
    cents(row.cash_movement);

    if(!digest(row.journal_digest)||!digest(row.approval_digest)){
      throw new Error('Cash transaction evidence requires review.');
    }
  }

  const unresolved=records(cash.unclassified_cash_transactions);

  if(unresolved.length!==unclassified){
    throw new Error('Unclassified cash evidence count differs.');
  }

  const periods=records(report.accounting_periods);

  for(const row of periods){
    dateLabel(row.period_start);
    dateLabel(row.period_end);
    text(row.state);

    if(!digest(row.period_digest)){
      throw new Error('Accounting period evidence requires review.');
    }
  }

  if(!Array.isArray(report.missing_accounting_months)){
    throw new Error('Accounting period coverage requires review.');
  }

  return {
    report,income,balance,cash,
    reconciled,classified,balanced,cashReconciled,
    approved,unapproved,unclassified,
    cashDetails,periods,
  };
}

type ValidatedReport=ReturnType<typeof validateReport>;

function StatementTable({
  title,data,fields,
}:{
  title:string;
  data:Dict;
  fields:readonly (readonly [string,string])[];
}){
  const totals=new Set([
    'gross_profit','operating_profit','pretax_income',
    'net_income','total_assets','total_liabilities',
    'total_equity','total_liabilities_and_equity',
    'net_operating_cash_flow','net_recorded_cash_movement',
    'closing_recorded_cash',
  ]);

  return <section className="ves6999-panel">
    <h3>{title}</h3>

    <table className="ves6999-table">
      <tbody>
        {fields.map(([label,key])=>
          <tr key={key}
            style={totals.has(key)
              ?{background:'#F7F8F5',fontWeight:700}
              :undefined}>
            <th scope="row">
              {totals.has(key)?<strong>{label}</strong>:label}
            </th>
            <td>{money(data[key])}</td>
          </tr>
        )}
      </tbody>
    </table>
  </section>;
}

function AccountSchedules({
  data,groups,
}:{
  data:Dict;
  groups:readonly (readonly [string,string])[];
}){
  return <section className="ves6999-panel">
    <h3>Supporting account details</h3>

    {groups.map(([label,key])=>{
      const rows=accounts(data[key]);

      return <details key={key}>
        <summary>{label} ({rows.length})</summary>

        {rows.length===0
          ?<p>No approved account activity in this group.</p>
          :<table className="ves6999-table">
            <tbody>
              {rows.map(row=>
                <tr key={row.account_code}>
                  <th scope="row">
                    {row.account_code+' '+row.account_name}
                  </th>
                  <td>{money(row.amount)}</td>
                </tr>
              )}
            </tbody>
          </table>}
      </details>;
    })}
  </section>;
}

export function SharedCorporateFinancialStatements7001({
  api,onBack,
}:{
  api:API;
  onBack:()=>void;
}){
  const [today,setToday]=useState(easternToday);
  const [calendarReady,setCalendarReady]=useState(false);
  const [legacyAvailable,setLegacyAvailable]=useState(false);

  const [start,setStart]=useState(today.slice(0,7)+'-01');
  const [end,setEnd]=useState(today);

  const [selection,setSelection]=useState<Period|null>(null);
  const [report,setReport]=useState<ValidatedReport|null>(null);
  const [tab,setTab]=useState<Tab>('income');
  const [legacy,setLegacy]=useState(false);

  const [loading,setLoading]=useState(false);
  const [error,setError]=useState('');
  const [revision,setRevision]=useState(0);

  const apiRef=useRef(api);
  apiRef.current=api;

  useEffect(()=>{
    let active=true;

    void apiRef.current<{
      reporting_date:string;
      legacy_project_available:boolean;
      development_only:boolean;
      financial_posting_authorized:boolean;
    }>('shared-financial-reporting/reporting-calendar/')
      .then(calendar=>{
        if(!active)return;

        if(
          !isDate(calendar.reporting_date)||
          calendar.development_only!==true||
          calendar.financial_posting_authorized!==false||
          typeof calendar.legacy_project_available!=='boolean'
        ){
          throw new Error('Financial reporting calendar unavailable.');
        }

        setToday(calendar.reporting_date);
        setStart(calendar.reporting_date.slice(0,7)+'-01');
        setEnd(calendar.reporting_date);
        setLegacyAvailable(calendar.legacy_project_available);
        setCalendarReady(true);
      })
      .catch(error=>{
        if(active)setError(
          error instanceof Error
            ?error.message
            :'Unable to establish the financial reporting calendar.'
        );
      });

    return ()=>{active=false;};
  },[]);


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

    void apiRef.current<unknown>(
      'shared-financial-reporting/statements/?'+query.toString()
    ).then(raw=>{
      if(active)setReport(validateReport(raw,selection));
    }).catch(reason=>{
      if(active){
        setReport(null);
        setError(reason instanceof Error
          ?reason.message
          :'Unable to load financial statements.');
      }
    }).finally(()=>{
      if(active)setLoading(false);
    });

    return ()=>{active=false;};
  },[selection,revision]);

  function load(){
    setReport(null);
    setError('');

    if(!isDate(start)||!isDate(end)||start>end||end>today){
      setError('Enter a valid reporting period ending today or earlier.');
      return;
    }

    setSelection({start,end});
    setRevision(value=>value+1);
  }

  const tabs:readonly [Tab,string][]=[
    ['income','Income Statement'],
    ['balance','Balance Sheet'],
    ['cash','Statement of Cash Flows'],
    ['reconciliation','Financial Statement Reconciliation'],
  ];

  if(legacy){
    return <>
      <section className="ves6999-notice">
        <strong>Earlier project-based financial analysis</strong>
        <p>
          This workspace uses the earlier designated-project
          reporting service. Its project-based figures are not
          the company-wide approved-ledger financial statements.
        </p>
      </section>

      <IntegratedFinancialStatements6244
        api={api}
        onBack={()=>setLegacy(false)}
      />
    </>;
  }

  return <section className="ves6999"
    aria-label="Financial Statements">

    <div>
      <button type="button" className="quiet" onClick={onBack}>
        Back to financial reports
      </button>
    </div>

    <div className="ves6999-heading">
      <h2>Financial Statements</h2>
      <p>Green Energy Contracting Corporation</p>
    </div>

    <div className="ves6999-period">
      <label>
        Period start
        <input type="date" value={start} max={today}
          disabled={loading||!calendarReady}
          onChange={event=>setStart(event.target.value)}/>
      </label>

      <label>
        Period end
        <input type="date" value={end} min={start} max={today}
          disabled={loading||!calendarReady}
          onChange={event=>setEnd(event.target.value)}/>
      </label>

      <button type="button" disabled={loading||!calendarReady} onClick={load}>
        View financial statements
      </button>
    </div>

    <p className="ves6999-notice">
      Fictional acceptance records. Approved-ledger reporting
      only. These are not certified company financial statements.
      Recorded cash is not a verified bank balance.
    </p>

    {loading&&<ProcessingBanner6279
      title="Preparing your financial statements..."
      detail="VERIDIAN is checking approved accounting records."
    />}

    {error&&<p role="alert" className="error">{error}</p>}

    {!selection&&!error&&<p>
      Choose a reporting period to view the three financial statements.
    </p>}

    {report&&<>
      <p className="ves6999-dates">
        Reporting period: {dateLabel(report.report.period_start)}
        {' to '}{dateLabel(report.report.period_end)}
      </p>

      <div className="ves6999-metrics">
        {([
          ['Revenue',report.income.revenue],
          ['Net income',report.income.net_income],
          ['Total assets',report.balance.total_assets],
          ['Recorded cash',report.cash.closing_recorded_cash],
        ] as [string,unknown][]).map(([label,value])=>
          <div className="ves6999-metric" key={label}>
            <span>{label}</span>
            <strong>{money(value)}</strong>
          </div>
        )}
      </div>

      <nav className="ves6999-period"
        aria-label="Financial statement selection">

        {tabs.map(([key,label])=>
          <button type="button" key={key}
            aria-pressed={tab===key}
            style={tab===key?{
              background:'#142B3B',
              color:'#FFFFFF',
              borderColor:'#142B3B',
            }:undefined}
            onClick={()=>setTab(key)}>
            {label}
          </button>
        )}
      </nav>

      {tab==='income'&&<>
        <StatementTable title="Income Statement"
          data={report.income} fields={incomeFields}/>

        <p className="ves6999-notice">
          Income tax expense reflects recorded ledger activity.
          Actual tax obligations are not established by this report.
        </p>

        <AccountSchedules
          data={report.income} groups={incomeGroups}/>
      </>}

      {tab==='balance'&&<>
        <p>
          Financial position as of
          {' '}{dateLabel(report.report.period_end)}
        </p>

        <StatementTable title="Balance Sheet"
          data={report.balance} fields={balanceFields}/>

        <div className="ves6999-reconciliation"
          data-reconciled={report.balanced}>
          {report.balanced
            ?'Balance sheet reconciled'
            :'Balance sheet requires reconciliation'}
        </div>

        <AccountSchedules
          data={report.balance} groups={balanceGroups}/>
      </>}

      {tab==='cash'&&<>
        <p>Direct method. Payments are identified as outflows.</p>

        <StatementTable title="Statement of Cash Flows"
          data={report.cash} fields={cashFields}/>

        <p className="ves6999-notice">
          Actual verified bank balance: Not established.
        </p>

        <details className="ves6999-panel">
          <summary>Supporting cash transactions</summary>

          <table className="ves6999-table">
            <thead>
              <tr>
                <th>Date and classification</th>
                <th>Cash movement</th>
              </tr>
            </thead>

            <tbody>
              {report.cashDetails.map((row,index)=>
                <tr key={text(row.journal_digest)+'-'+index}>
                  <th scope="row">
                    {dateLabel(row.accounting_date)}
                    {' - '}
                    {text(row.classification).replaceAll('_',' ')}
                  </th>
                  <td>{money(row.cash_movement)}</td>
                </tr>
              )}
            </tbody>
          </table>
        </details>
      </>}

      {tab==='reconciliation'&&<>
        <section className="ves6999-panel">
          <h3>Financial Statement Reconciliation</h3>

          <div className="ves6999-reconciliation"
            data-reconciled={report.reconciled}>
            {report.reconciled
              ?'Three financial statements reconciled'
              :'Financial statements require reconciliation'}
          </div>

          <p>Approved accounting journals: {report.approved}</p>
          <p>Unapproved journals excluded: {report.unapproved}</p>
          <p>Unclassified cash transactions: {report.unclassified}</p>

          <p>
            Cash classification:
            {' '}{report.classified?'Complete':'Requires review'}
          </p>

          <p>
            Cash reconciliation:
            {' '}{report.cashReconciled?'Verified':'Requires review'}
          </p>
        </section>

        <section className="ves6999-panel">
          <h3>Accounting periods</h3>

          <table className="ves6999-table">
            <thead>
              <tr>
                <th>Accounting period</th>
                <th className="ves6999-text-column">Status</th>
              </tr>
            </thead>

            <tbody>
              {report.periods.map(row=>
                <tr key={text(row.period_digest)}>
                  <th scope="row">
                    {dateLabel(row.period_start)}
                    {' to '}{dateLabel(row.period_end)}
                  </th>
                  <td className="ves6999-text-column">{text(row.state).replaceAll('_',' ')}</td>
                </tr>
              )}
            </tbody>
          </table>

          <p>
            Missing accounting months:
            {' '}
            {(report.report.missing_accounting_months as unknown[]).length}
          </p>
        </section>

        <section className="ves6999-panel">
          <h3>Reporting limitations</h3>
          <p>Historical accounting coverage is not certified.</p>
          <p>Actual bank reconciliation is not established.</p>
          <p>Production accounting policy approval remains outstanding.</p>
          <p>Financial statements are not certified for lender submission.</p>
        </section>
      </>}

      <details className="ves6999-panel">
        <summary>Financial report verification details</summary>

        <p className="ves6999-digest">
          Report fingerprint: {text(report.report.report_digest)}
        </p>

        <p className="ves6999-digest">
          Approved statement source:
          {' '}{text(report.report.approved_statement_source_digest)}
        </p>

        <p className="ves6999-digest">
          Cash flow fingerprint:
          {' '}{text(report.cash.cash_flow_digest)}
        </p>
      </details>
    </>}

    {legacyAvailable&&<details className="ves6999-panel">
      <summary>GECC Internal Statement and earlier project analysis</summary>

      <p>
        Review the earlier project-based financial analysis separately
        from the corporate approved-ledger statements.
      </p>

      <button type="button" className="quiet"
        disabled={loading||!calendarReady}
        onClick={()=>setLegacy(true)}>
        View GECC Internal Statement and earlier project analysis
      </button>
    </details>}
  </section>;
}