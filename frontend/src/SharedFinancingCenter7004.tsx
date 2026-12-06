import {useEffect,useRef,useState} from 'react';
import {ProcessingBanner6279} from './ProcessingBanner6279';
import {BankFinancingCenter6234} from './BankFinancingCenter6234';
import './SharedExecutiveFinancialSummary6999.css';

type API=<T>(
  path:string,method?:string,data?:unknown
)=>Promise<T>;

type Dict=Record<string,unknown>;
type Period={start:string;end:string};

const sectionTitles=[
  'Executive Summary',
  'Approved-Ledger Financial Statements',
  '13-Week Cash Forecast',
  '12-Month Cash Forecast',
  'Vendor and Compensation Cash Requirements',
  'Existing Financing Review Package',
  'Outstanding Financing Requirements',
] as const;

const requiredFalseFlags=[
  'actual_financial_statements_established',
  'actual_cash_forecast_established',
  'accounting_policy_approved',
  'opening_balances_established',
  'bank_reconciliation_established',
  'routine_arithmetic_approval_required',
  'lender_ready',
  'lender_submission_authorized',
  'loan_application_authorized',
  'external_financial_transmission_authorized',
  'financial_posting_authorized',
  'payment_release_authorized',
  'operational_posting_enabled',
] as const;

const actualFields=[
  ['Actual verified bank balance','actual_bank_balance'],
  ['Actual working capital','actual_working_capital'],
  ['Actual current ratio','actual_current_ratio'],
  ['Actual debt service coverage ratio','actual_debt_service_coverage_ratio'],
  ['Verified business debt','verified_business_debt'],
  ['Proposed loan amount','proposed_loan_amount'],
  ['Projected debt service','projected_debt_service'],
  ['Actual financing requirement','actual_financing_requirement'],
] as const;

const requirementCodes=[
  'ACCOUNTING_POLICY',
  'OPENING_BALANCES',
  'GENERAL_LEDGER',
  'BANK_RECONCILIATION',
  'HISTORICAL_STATEMENTS',
  'RECEIVABLES_AGING',
  'PAYABLES_AGING',
  'DEBT_SCHEDULE',
  'FIXED_ASSETS',
  'INVENTORY',
  'EQUITY',
  'TAX_RETURNS',
  'DEBT_COVERAGE',
  'PROJECTIONS',
  'BACKLOG',
  'LOAN_PROCEEDS',
  'LENDER_REVIEW',
] as const;

function object(value:unknown):Dict{
  if(!value||typeof value!=='object'||Array.isArray(value)){
    throw new Error('Financing review information requires review.');
  }

  return value as Dict;
}

function text(value:unknown):string{
  if(typeof value!=='string'||!value.trim()){
    throw new Error('Required financing information is unavailable.');
  }

  return value;
}

function records(value:unknown):Dict[]{
  if(!Array.isArray(value)){
    throw new Error('Supporting financing records require review.');
  }

  return value.map(object);
}

function count(value:unknown):number{
  if(typeof value!=='number'||!Number.isSafeInteger(value)||value<0){
    throw new Error('Financing record count requires review.');
  }

  return value;
}

function digest(value:unknown){
  return /^[a-f0-9]{64}$/.test(text(value));
}

function cents(value:unknown):bigint{
  if(typeof value!=='string'||!/^-?\d{1,16}\.\d{2}$/.test(value)){
    throw new Error('Financing amount requires review.');
  }

  return BigInt(value.replace('.',''));
}

function money(value:unknown):string{
  if(value===null)return 'Not established';

  const total=cents(value);
  const absolute=total<0n?-total:total;

  const formatted=
    '$'+(absolute/100n).toLocaleString('en-US')+
    '.'+(absolute%100n).toString().padStart(2,'0');

  return total<0n?'('+formatted+')':formatted;
}

function isDate(value:string){
  return /^\d{4}-\d{2}-\d{2}$/.test(value)
    && !Number.isNaN(Date.parse(value))
    && new Date(value).toISOString().slice(0,10)===value;
}

function dateLabel(value:unknown){
  const date=text(value);

  if(!isDate(date)){
    throw new Error('Financing report date requires review.');
  }

  const [year,month,day]=date.split('-');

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

function verifyNestedSafety(value:unknown){
  if(Array.isArray(value)){
    for(const item of value)verifyNestedSafety(item);
    return;
  }

  if(value&&typeof value==='object'){
    const row=value as Dict;

    for(const [key,item] of Object.entries(row)){
      if(
        [
          'financial_posting_authorized',
          'payment_release_authorized',
          'lender_submission_authorized',
          'loan_application_authorized',
          'external_financial_transmission_authorized',
          'operational_posting_enabled',
          'lender_ready',
          'actual_financial_statement_established',
          'actual_financial_statements_established',
          'actual_cash_forecast_established',
          'actual_bank_balance_established',
        ].includes(key)&&item!==false
      ){
        throw new Error('Unsupported financing authorization or readiness claim.');
      }

      if(
        ['development_only','read_only'].includes(key)&&
        item!==true
      ){
        throw new Error('Unexpected financing review environment.');
      }

      if(
        ['actual_bank_balance','actual_verified_bank_balance'].includes(key)&&
        item!==null
      ){
        throw new Error('Unsupported actual bank balance.');
      }

      verifyNestedSafety(item);
    }
  }
}

function validateRequirements(raw:unknown){
  const rows=records(raw);
  const seen=new Set<string>();

  for(const row of rows){
    const code=text(row.code);

    if(
      !requirementCodes.some(expected=>expected===code)||
      seen.has(code)||
      row.status!=='NOT_ESTABLISHED'||
      row.actual_evidence_established!==false||
      row.amount!==null
    ){
      throw new Error('Financing requirement evidence requires review.');
    }

    seen.add(code);
    text(row.title);
    text(row.required_action);
  }

  if(seen.size!==requirementCodes.length){
    throw new Error('Outstanding financing requirements are incomplete.');
  }

  return rows;
}

function validateReport(raw:unknown,period:Period){
  const report=object(raw);

  if(
    report.policy_version!=='SHARED_EXECUTIVE_FINANCING_6964'||
    report.report_scope!=='INTERNAL_FICTIONAL_FINANCING_REVIEW'||
    report.development_only!==true||
    report.read_only!==true||
    report.management_review_required!==true||
    requiredFalseFlags.some(key=>report[key]!==false)||
    actualFields.some(([,key])=>report[key]!==null)||
    !digest(report.financing_review_digest)||
    !digest(report.approved_financial_statement_digest)||
    !digest(report.combined_cash_forecast_digest)||
    !digest(report.original_financing_package_digest)
  ){
    throw new Error('Shared financing review safeguards require review.');
  }

  verifyNestedSafety(report);
  dateLabel(report.forecast_as_of);

  const sections=records(report.sections);

  if(
    sections.length!==sectionTitles.length||
    count(report.section_count)!==sectionTitles.length
  ){
    throw new Error('Financing review section count differs.');
  }

  const byTitle=new Map<string,Dict>();

  for(const section of sections){
    const title=text(section.title);

    if(
      !sectionTitles.some(expected=>expected===title)||
      byTitle.has(title)
    ){
      throw new Error('Financing review section identity differs.');
    }

    text(section.status);
    byTitle.set(title,section);
  }

  function data(title:string){
    const section=byTitle.get(title);

    if(!section){
      throw new Error('Required financing review section missing.');
    }

    return object(section.data);
  }

  const summary=data('Executive Summary');
  const statements=data('Approved-Ledger Financial Statements');
  const weekly=data('13-Week Cash Forecast');
  const monthly=data('12-Month Cash Forecast');
  const cashSources=data('Vendor and Compensation Cash Requirements');
  const originalPackage=data('Existing Financing Review Package');

  if(
    summary.policy_version!=='EXECUTIVE_FINANCIAL_SUMMARY_6927'||
    statements.policy_version!=='APPROVED_LEDGER_CASH_FLOW_6926'||
    summary.financial_statement_digest!==report.approved_financial_statement_digest||
    statements.report_digest!==report.approved_financial_statement_digest||
    originalPackage.approved_financial_statement_digest!==report.approved_financial_statement_digest||
    !digest(originalPackage.package_sha256)||
    !digest(summary.summary_digest)
  ){
    throw new Error('Common financing statement evidence differs.');
  }

  for(const item of [summary,statements,originalPackage]){
    if(
      item.period_start!==period.start||
      item.period_end!==period.end
    ){
      throw new Error('Financing review reporting period differs.');
    }
  }

  const performance=object(summary.performance);
  const position=object(summary.financial_position);
  const summaryCash=object(summary.cash_position);

  const income=object(statements.income_statement);
  const balance=object(statements.balance_sheet);
  const cash=object(statements.cash_flow_statement);

  for(const key of [
    'revenue','gross_profit','operating_profit','net_income'
  ]){
    if(cents(performance[key])!==cents(income[key])){
      throw new Error('Executive performance and statement amounts differ.');
    }
  }

  for(const key of [
    'total_assets','total_liabilities','total_equity'
  ]){
    if(cents(position[key])!==cents(balance[key])){
      throw new Error('Executive financial position and statement amounts differ.');
    }
  }

  if(
    cents(summaryCash.closing_recorded_cash)!==
      cents(cash.closing_recorded_cash)||
    summaryCash.actual_verified_bank_balance!==null||
    cash.actual_bank_balance!==null
  ){
    throw new Error('Financing cash position requires reconciliation.');
  }

  for(const [forecast,horizon,periodCount] of [
    [weekly,'13_WEEK',13],
    [monthly,'12_MONTH',12],
  ] as const){
    if(
      forecast.policy_version!=='SHARED_CASH_FORECAST_6961'||
      forecast.horizon!==horizon||
      forecast.as_of!==report.forecast_as_of||
      count(forecast.period_count)!==periodCount||
      records(forecast.periods).length!==periodCount||
      forecast.expected_receipts_are_guaranteed!==false||
      !digest(forecast.forecast_digest)||
      !digest(forecast.source_inventory_digest)||
      typeof forecast.forecast_complete!=='boolean'||
      typeof forecast.scenario_projection_available!=='boolean'
    ){
      throw new Error('Supporting financing cash forecast differs.');
    }

    for(const key of [
      'known_expected_inflows',
      'known_expected_outflows',
      'undated_expected_inflows',
      'undated_cash_requirements',
    ]){
      cents(forecast[key]);
    }

    money(forecast.projected_closing_cash);

    if(
      forecast.scenario_projection_available===false&&
      forecast.projected_closing_cash!==null
    ){
      throw new Error('Unsupported financing cash projection.');
    }

    if(!Array.isArray(forecast.unresolved_requirements)){
      throw new Error('Supporting cash forecast requirements missing.');
    }
  }

  if(
    weekly.source_inventory_digest!==monthly.source_inventory_digest
  ){
    throw new Error('Cash forecast source fingerprints differ.');
  }

  object(cashSources.vendor_source_summary);
  object(cashSources.compensation_source_summary);

  if(!Array.isArray(cashSources.unresolved_requirements)){
    throw new Error('Cash source requirements missing.');
  }

  const requirements=validateRequirements(
    report.financing_requirements
  );

  const requirementSection=byTitle.get(
    'Outstanding Financing Requirements'
  );

  const sectionRequirements=validateRequirements(
    requirementSection?.data
  );

  const sectionByCode=new Map(
    sectionRequirements.map(row=>[text(row.code),row])
  );

  for(const row of requirements){
    const matching=sectionByCode.get(text(row.code));

    if(
      !matching||
      matching.title!==row.title||
      matching.required_action!==row.required_action||
      matching.status!==row.status||
      matching.amount!==row.amount||
      matching.actual_evidence_established!==row.actual_evidence_established
    ){
      throw new Error('Financing requirement sections differ.');
    }
  }

  if(
    count(report.financing_requirement_count)!==requirements.length||
    count(report.outstanding_financing_requirement_count)!==requirements.length
  ){
    throw new Error('Outstanding financing requirement count differs.');
  }

  return {
    report,sections,requirements,
    summary,statements,weekly,monthly,cashSources,
    originalPackage,performance,position,summaryCash,
  };
}

type ValidatedReport=ReturnType<typeof validateReport>;

function MoneyRows({
  title,rows,
}:{
  title:string;
  rows:[string,unknown][];
}){
  return <section className="ves6999-panel">
    <h3>{title}</h3>

    <table className="ves6999-table">
      <tbody>
        {rows.map(([label,value])=>
          <tr key={label}>
            <th scope="row">{label}</th>
            <td>{money(value)}</td>
          </tr>
        )}
      </tbody>
    </table>
  </section>;
}

function readable(value:unknown){
  return text(value).toLowerCase()
    .replaceAll('_',' ')
    .replace(/^./,character=>character.toUpperCase());
}

export function SharedFinancingCenter7004({
  api,onBack,onAccounting,
}:{
  api:API;
  onBack:()=>void;
  onAccounting:()=>void;
}){
  const today=easternToday();

  const [start,setStart]=useState(today.slice(0,7)+'-01');
  const [end,setEnd]=useState(today);
  const [selection,setSelection]=useState<Period|null>(null);
  const [report,setReport]=useState<ValidatedReport|null>(null);
  const [loading,setLoading]=useState(false);
  const [error,setError]=useState('');
  const [revision,setRevision]=useState(0);
  const [legacy,setLegacy]=useState(false);

  const apiRef=useRef(api);
  apiRef.current=api;

  useEffect(()=>{
    if(!selection)return;

    let active=true;

    setReport(null);
    setLoading(true);
    setError('');

    const query=new URLSearchParams({
      period_start:selection.start,
      period_end:selection.end,
    });

    void apiRef.current<unknown>(
      'shared-financial-reporting/financing/?'+
      query.toString()
    ).then(raw=>{
      if(active)setReport(validateReport(raw,selection));
    }).catch(reason=>{
      if(active){
        setReport(null);
        setError(reason instanceof Error
          ?reason.message
          :'Unable to load the financing review.');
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

  if(legacy){
    return <>
      <p className="ves6999-notice">
        Earlier internal financing workspace.
        The shared financing review remains the current
        approved-ledger reporting presentation.
      </p>

      <BankFinancingCenter6234
        api={api}
        onBack={()=>setLegacy(false)}
        onAccounting={onAccounting}
      />
    </>;
  }

  return <section className="ves6999"
    aria-label="Bank and SBA Financing Center">

    <div className="ves6999-period">
      <button type="button" className="quiet"
        onClick={onBack}>
        Back to financial reports
      </button>

      <button type="button" className="quiet"
        disabled={loading}
        onClick={onAccounting}>
        Corporate Accounting
      </button>
    </div>

    <div className="ves6999-heading">
      <h2>Bank &amp; SBA Financing Center</h2>
      <p>Green Energy Contracting Corporation</p>
    </div>

    <p className="ves6999-notice">
      Internal financing preparation using fictional acceptance
      records. These records are not certified actual financial
      statements, a loan application, or evidence of lender approval.
    </p>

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
        View financing review
      </button>
    </div>

    {loading&&<ProcessingBanner6279
      title="Preparing your financing review..."
      detail="VERIDIAN is checking financial statements, expected cash requirements and outstanding financing information."
    />}

    {error&&<p role="alert" className="error">{error}</p>}

    {!selection&&!error&&<p>
      Choose a reporting period to review the financial preparation
      and outstanding information.
    </p>}

    {report&&<>
      <p className="ves6999-dates">
        Financial reporting period:
        {' '}{dateLabel(report.summary.period_start)}
        {' to '}{dateLabel(report.summary.period_end)}
      </p>

      <p>
        Cash forecast as of:
        {' '}{dateLabel(report.report.forecast_as_of)}
      </p>

      <section className="ves6999-panel"
        style={{borderLeft:'4px solid #D97706'}}>
        <h3>Financing preparation incomplete</h3>

        <p>
          <strong>Not ready for lender submission.</strong>
        </p>

        <p>
          Management review, actual financial evidence and
          independent reconciliation remain necessary.
        </p>
      </section>

      <div className="ves6999-metrics">
        <div className="ves6999-metric">
          <span>Internal review sections</span>
          <strong>{report.sections.length}</strong>
        </div>

        <div className="ves6999-metric">
          <span>Outstanding financing requirements</span>
          <strong>{report.requirements.length}</strong>
        </div>
      </div>

      <section className="ves6999-panel">
        <h3>Financial preparation overview</h3>

        {report.sections.map(section=>
          <div key={text(section.title)}
            style={{
              padding:'12px 0',
              borderBottom:'1px solid #829DAA',
            }}>
            <strong>{text(section.title)}</strong>
            <div>{readable(section.status)}</div>
          </div>
        )}
      </section>

      <MoneyRows title="Approved fictional ledger performance"
        rows={[
          ['Revenue',report.performance.revenue],
          ['Gross profit',report.performance.gross_profit],
          ['Operating profit',report.performance.operating_profit],
          ['Net income',report.performance.net_income],
        ]}/>

      <MoneyRows title="Approved fictional financial position"
        rows={[
          ['Total assets',report.position.total_assets],
          ['Total liabilities',report.position.total_liabilities],
          ['Total equity',report.position.total_equity],
          ['Closing recorded cash',
            report.summaryCash.closing_recorded_cash],
        ]}/>

      <section className="ves6999-panel">
        <h3>Supporting cash forecasts</h3>

        <p>
          Expected collections are not guaranteed receipts.
          Missing dates and balances prevent complete projections.
        </p>

        {([
          ['13-Week Cash Forecast',report.weekly],
          ['12-Month Cash Forecast',report.monthly],
        ] as [string,Dict][]).map(([title,data])=>
          <details key={title}>
            <summary>{title}</summary>

            <MoneyRows title="Known amounts and cash projections"
              rows={[
                ['Known dated collections',
                  data.known_expected_inflows],
                ['Known dated cash requirements',
                  data.known_expected_outflows],
                ['Collections without established dates',
                  data.undated_expected_inflows],
                ['Requirements without established dates',
                  data.undated_cash_requirements],
                ['Projected closing cash',
                  data.projected_closing_cash],
              ]}/>

            <p>
              Forecast requirements remaining:
              {' '}
              {(data.unresolved_requirements as unknown[]).length}
            </p>
          </details>
        )}

        <p>
          Review the Cash Forecasts workspace for detailed
          periods, source events and outstanding timing requirements.
        </p>
      </section>

      <section className="ves6999-panel">
        <h3>Actual financing information</h3>

        <table className="ves6999-table">
          <tbody>
            {actualFields.map(([label,key])=>
              <tr key={key}>
                <th scope="row">{label}</th>
                <td>Not established</td>
              </tr>
            )}
          </tbody>
        </table>

        <p>
          Fictional ledger values are not substituted for
          verified actual financing amounts or ratios.
        </p>
      </section>

      <section className="ves6999-panel">
        <h3>Outstanding financing requirements</h3>

        <p>
          These requirements identify the actual financial
          evidence and management reviews still needed.
          Requirements may vary by lender.
        </p>

        {report.requirements.map(row=>
          <div key={text(row.code)}
            style={{
              borderBottom:'1px solid #829DAA',
              padding:'12px 0',
            }}>
            <strong>{text(row.title)}</strong>

            <p style={{margin:'6px 0'}}>
              {text(row.required_action)}
            </p>

            <span style={{
              color:'#142B3B',
              fontWeight:600,
            }}>
              Not established
            </span>
          </div>
        )}
      </section>

      <section className="ves6999-panel">
        <h3>Next steps</h3>

        <p>
          Review and reconcile the outstanding accounting records.
          No routine arithmetic approval is required.
          Independent management review of actual financial
          evidence remains outstanding.
        </p>

        <button type="button" onClick={onAccounting}>
          Open Corporate Accounting
        </button>
      </section>

      <details className="ves6999-panel">
        <summary>Financial report verification details</summary>

        {([
          ['Financing review fingerprint',
            report.report.financing_review_digest],
          ['Approved financial statement fingerprint',
            report.report.approved_financial_statement_digest],
          ['Combined cash forecast fingerprint',
            report.report.combined_cash_forecast_digest],
          ['Original financing package fingerprint',
            report.report.original_financing_package_digest],
          ['Embedded financing package fingerprint',
            report.originalPackage.package_sha256],
        ] as [string,unknown][]).map(([label,value])=>
          <p key={label} className="ves6999-digest">
            {label}: {text(value)}
          </p>
        )}
      </details>

      <p className="ves6999-notice">
        No lender submission, loan application, external
        financial transmission, financial posting or
        payment release is authorized.
      </p>
    </>}

    <details className="ves6999-panel">
      <summary>Earlier internal financing workspace</summary>

      <p>
        Existing financing review functions remain available
        separately during the shared reporting transition.
      </p>

      <button type="button" className="quiet"
        disabled={loading}
        onClick={()=>setLegacy(true)}>
        Open earlier financing workspace
      </button>
    </details>
  </section>;
}