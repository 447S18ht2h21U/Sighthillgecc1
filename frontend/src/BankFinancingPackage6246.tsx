import {useRef,useState} from 'react';
import './BankFinancingPackage6246.css';

type API=<T>(
  path:string,
  method?:string,
  data?:unknown,
)=>Promise<T>;

type Dict=Record<string,unknown>;

function object(value:unknown):Dict{
  if(
    !value||
    typeof value!=='object'||
    Array.isArray(value)
  ){
    throw new Error(
      'Financing package information requires review.'
    );
  }

  return value as Dict;
}

function rows(value:unknown):Dict[]{
  if(!Array.isArray(value)){
    throw new Error(
      'Supporting package records require review.'
    );
  }

  return value.map(object);
}

function text(value:unknown):string{
  if(typeof value!=='string'){
    throw new Error(
      'Financing package text requires review.'
    );
  }

  return value;
}

function money(value:unknown):string{
  if(value===null||value===undefined){
    return 'Not established';
  }

  if(
    typeof value!=='string'||
    !/^-?\d{1,16}\.\d{2}$/.test(value)
  ){
    throw new Error(
      'Financing package amount requires review.'
    );
  }

  const cents=BigInt(value.replace('.',''));
  const absolute=cents<0n?-cents:cents;

  const result='$'+
    (absolute/100n).toLocaleString('en-US')+
    '.'+
    String(absolute%100n).padStart(2,'0');

  return cents<0n?'('+result+')':result;
}

function easternToday(){
  const values=new Intl.DateTimeFormat(
    'en-US',{
      timeZone:'America/New_York',
      year:'numeric',
      month:'2-digit',
      day:'2-digit',
    }
  ).formatToParts(new Date());

  const get=(name:string)=>
    values.find(row=>row.type===name)?.value||'';

  return `${get('year')}-${get('month')}-${get('day')}`;
}

function validate(raw:unknown,start:string,end:string){

  const data=object(raw);

  if(
    data.report_scope!==
      'FICTIONAL_INTERNAL_FINANCING_REVIEW'||
    data.package_status!=='INTERNAL_REVIEW_ONLY'||
    data.company_name!==
      'Green Energy Contracting Corporation'||
    data.package_notice!==
      'DEVELOPMENT ONLY - NOT FOR LENDER SUBMISSION'||
    data.period_start!==start||
    data.period_end!==end||
    data.currency!=='USD'||
    data.development_only!==true||
    data.read_only!==true||
    data.internal_review_available!==true||
    !['CEO','COMPTROLLER'].includes(
      text(data.actor_role)
    )||
    !/^[a-f0-9]{64}$/.test(
      text(data.package_sha256)
    )
  ){
    throw new Error(
      'Financing package safeguards require review.'
    );
  }

  for(const flag of [
    'operational_posting_enabled',
    'financial_posting_authorized',
    'payment_release_authorized',
    'actual_financial_statement_established',
    'accounting_policy_approved',
    'lender_ready',
    'lender_submission_authorized',
    'loan_eligibility_established',
    'actual_financial_data_certified',
    'actual_financing_ratios_established',
    'management_package_approval_established',
  ]){
    if(data[flag]!==false){
      throw new Error(
        'Unexpected financing or certification authority.'
      );
    }
  }

  const requirements=rows(
    data.outstanding_requirements
  );

  if(
    requirements.length!==data.outstanding_requirement_count||
    requirements.length===0||
    requirements.some(row=>
      row.status!=='NOT_ESTABLISHED'||
      row.amount!==null
    )
  ){
    throw new Error(
      'Outstanding financing requirements differ.'
    );
  }

  const sections=rows(data.sections);

  if(
    sections.length!==9||
    sections.some(
      (row,index)=>row.number!==index+1
    )
  ){
    throw new Error(
      'Financing package section inventory differs.'
    );
  }

  const statements=object(
    data.financial_statements
  );

  if(
    statements.development_only!==true||
    statements.actual_financial_statement_established!==false||
    statements.lender_ready!==false||
    statements.period_start!==start||
    statements.period_end!==end||
    statements.approved_journal_count!==
      data.approved_journal_count
  ){
    throw new Error(
      'Financial statement package sources differ.'
    );
  }

  if(
    statements.status===
      'NO_APPROVED_ACCOUNTING_RECORDS'
  ){
    for(const key of [
      'income_statement',
      'balance_sheet',
      'statement_of_cash_flows',
      'internal_statement',
      'reconciliation',
    ]){
      if(statements[key]!==null){
        throw new Error(
          'Missing accounting records cannot establish statement balances.'
        );
      }
    }
  }

  const analysis=object(data.lending_analysis);

  for(const key of [
    'actual_working_capital',
    'actual_current_ratio',
    'actual_debt_service_coverage_ratio',
    'verified_business_debt',
    'proposed_loan_amount',
    'projected_debt_service',
  ]){
    if(analysis[key]!==null){
      throw new Error(
        'Actual financing measures are not established.'
      );
    }
  }

  return data;
}

type Field=[string,string];

const income:Field[]=[
  ['Revenue','revenue'],
  ['Cost of goods sold','cost_of_goods_sold'],
  ['Gross profit','gross_profit'],
  ['Selling expenses','selling_expenses'],
  ['Administrative expenses','administrative_expenses'],
  ['Total operating expenses','total_operating_expenses'],
  ['Earnings before other expenses and taxes',
    'earnings_before_other_expenses_and_tax'],
  ['Income tax expense','income_tax_expense'],
  ['Actual net income','actual_net_income'],
];

const balance:Field[]=[
  ['Cash','cash'],
  ['Accounts receivable','accounts_receivable'],
  ['Inventory','inventory'],
  ['Total assets','total_assets'],
  ['Accounts payable','accounts_payable'],
  ['Customer deposits','customer_deposits'],
  ['Sales commissions payable','sales_commissions_payable'],
  ['Contractor compensation payable',
    'contractor_compensation_payable'],
  ['Other accrued liabilities','other_accrued_liabilities'],
  ['Total liabilities','total_liabilities'],
  ['Cumulative fictional earnings',
    'cumulative_fictional_earnings'],
  ['Total liabilities and equity',
    'total_liabilities_and_equity'],
];

const cash:Field[]=[
  ['Opening fictional cash','opening_fictional_cash'],
  ['Customer cash receipts','customer_cash_receipts'],
  ['Vendor cash payments','vendor_cash_payments'],
  ['Other recorded operating cash payments',
    'other_recorded_operating_cash_payments'],
  ['Net operating cash flow','net_operating_cash_flow'],
  ['Recorded investing cash flow','recorded_investing_cash_flow'],
  ['Recorded financing cash flow','recorded_financing_cash_flow'],
  ['Net cash movement','net_cash_movement'],
  ['Ending fictional cash','ending_fictional_cash'],
];

const internal:Field[]=[
  ['Retail sales','retail_sales'],
  ['Project expenses','project_expenses'],
  ['Gross project profit','gross_project_profit'],
  ['Contractor distributions','contractor_distributions'],
  ['GECC internal Cashflow','internal_cashflow'],
  ['Sales Associate compensation','sales_associate_compensation'],
  ['Company project contribution','company_project_contribution'],
];

function Statement({
  title,
  source,
  fields,
}:{
  title:string;
  source:unknown;
  fields:Field[];
}){
  const data=source===null?null:object(source);

  return <section className="vbp-section">
    <h3>{title}</h3>

    {!data
      ?<p>
        Not established. No independently approved
        accounting records are available for this statement.
      </p>
      :<>
        <p className="vbp-muted">
          Designated fictional project records only.
        </p>

        <table className="vbp-table">
          <tbody>
            {fields.map(([label,key])=>
              <tr key={key}>
                <th scope="row">{label}</th>
                <td>{money(data[key])}</td>
              </tr>
            )}
          </tbody>
        </table>
      </>
    }
  </section>;
}

function PackageDocument({data}:{data:Dict}){

  const statements=object(data.financial_statements);
  const trial=object(data.trial_balance);
  const analysis=object(data.lending_analysis);

  const bridge=statements.reconciliation===null
    ?null:object(statements.reconciliation);

  return <article className="vbp-document">

    <header className="vbp-cover">

      <div className="vbp-brand">VERIDIAN</div>

      <p>Every Record. Every Decision. Every Step.</p>

      <h2>{text(data.company_name)}</h2>

      <h1>Bank &amp; SBA Financing</h1>

      <h2>Internal Review Package</h2>

      <p className="vbp-warning">
        DEVELOPMENT ONLY - NOT FOR LENDER SUBMISSION
      </p>

      <p>
        Reporting period:
        {' '}{text(data.period_start)}
        {' through '}{text(data.period_end)}
      </p>

      <p>Report date: {text(data.report_date)}</p>

    </header>

    <section className="vbp-section">

      <h3>1. Executive Summary</h3>

      <p>
        This package organizes available accounting
        information for internal management review.
        It does not certify actual company financial
        performance, loan eligibility or repayment ability.
      </p>

      <table className="vbp-table">
        <tbody>
          <tr>
            <th scope="row">Package status</th>
            <td>Internal review only</td>
          </tr>
          <tr>
            <th scope="row">Accounting policy</th>
            <td>Approval pending</td>
          </tr>
          <tr>
            <th scope="row">Financial coverage</th>
            <td>Designated fictional project only</td>
          </tr>
          <tr>
            <th scope="row">Approved journals</th>
            <td>{String(data.approved_journal_count)}</td>
          </tr>
          <tr>
            <th scope="row">Pending journals</th>
            <td>{String(data.pending_journal_count)}</td>
          </tr>
          <tr>
            <th scope="row">Outstanding requirements</th>
            <td>
              {String(data.outstanding_requirement_count)}
            </td>
          </tr>
          <tr>
            <th scope="row">Lender readiness</th>
            <td>Not established</td>
          </tr>
        </tbody>
      </table>

    </section>

    <Statement
      title="2. Conventional Income Statement"
      source={statements.income_statement}
      fields={income}
    />

    <Statement
      title="3. Conventional Balance Sheet"
      source={statements.balance_sheet}
      fields={balance}
    />

    <Statement
      title="4. Statement of Cash Flows"
      source={statements.statement_of_cash_flows}
      fields={cash}
    />

    <Statement
      title="5. GECC Internal Statement"
      source={statements.internal_statement}
      fields={internal}
    />

    <section className="vbp-section">

      <h3>6. Financial Statement Reconciliation</h3>

      {!bridge
        ?<p>Financial reconciliation is not established.</p>
        :<>

          <table className="vbp-table">
            <tbody>
              {([
                ['Internal project expenses',
                  'internal_project_expenses'],
                ['Conventional cost of goods sold',
                  'conventional_cost_of_goods_sold'],
                ['Explained classification difference',
                  'explained_classification_difference'],
                ['Internal project contribution',
                  'internal_project_contribution'],
                ['Conventional project earnings',
                  'conventional_project_earnings'],
                ['Unexplained cost difference',
                  'unexplained_cost_difference'],
                ['Unexplained gross profit difference',
                  'unexplained_gross_profit_difference'],
                ['Unexplained operating expense difference',
                  'unexplained_operating_expense_difference'],
                ['Unexplained earnings difference',
                  'unexplained_earnings_difference'],
              ] as Field[]).map(([label,key])=>
                <tr key={key}>
                  <th scope="row">{label}</th>
                  <td>{money(bridge[key])}</td>
                </tr>
              )}
            </tbody>
          </table>

          {rows(
            bridge.classification_explanations
          ).map(row=>
            <div key={text(row.account_code)}
              className="vbp-explanation">

              <strong>
                {text(row.category)}
                {': '}
                {money(row.amount)}
              </strong>

              <p>{text(row.explanation)}</p>

              {rows(row.journal_lines).map(
                (line,index)=>
                  <p key={index}
                    className="vbp-reference">

                    Account: {text(line.account_code)}
                    {' | Journal: '}
                    {text(line.journal_id)}
                    {' | Approval: '}
                    {text(line.journal_approval_id)}

                  </p>
              )}

            </div>
          )}

          <p>
            {bridge.reconciled===true&&
            statements.status!=='UNEXPLAINED_DIFFERENCES'
              ?'No unexplained differences in the included records.'
              :'Financial differences require investigation.'}
          </p>

        </>
      }

    </section>

    <section className="vbp-section">

      <h3>7. Supporting Accounting Schedules</h3>

      <h4>Trial Balance</h4>

      {rows(trial.accounts).length===0
        ?<p>No approved accounting balances established.</p>
        :<table className="vbp-table">

          <thead>
            <tr>
              <th>Account</th>
              <th>Debit</th>
              <th>Credit</th>
            </tr>
          </thead>

          <tbody>
            {rows(trial.accounts).map(row=>
              <tr key={text(row.account_code)}>
                <th scope="row">
                  {text(row.account_code)}
                  {' '}
                  {text(row.account_name)}
                </th>
                <td>{money(row.balance_debit)}</td>
                <td>{money(row.balance_credit)}</td>
              </tr>
            )}
          </tbody>

          <tfoot>
            <tr>
              <th>Total</th>
              <td>{money(trial.trial_balance_debits)}</td>
              <td>{money(trial.trial_balance_credits)}</td>
            </tr>
          </tfoot>

        </table>
      }

      <h4>Approved source journal records</h4>

      {rows(statements.ledger_lines).length===0
        ?<p>No approved source journals established.</p>
        :rows(statements.ledger_lines).map(
          (line,index)=>
            <div key={index}
              className="vbp-source">

              <strong>
                {text(line.accounting_date)}
                {' - '}
                {text(line.account_name)}
              </strong>

              <p>
                Debit: {money(line.debit)}
                {' | Credit: '}
                {money(line.credit)}
              </p>

              <p className="vbp-reference">
                Journal: {text(line.journal_id)}
                {' | Approval: '}
                {text(line.journal_approval_id)}
              </p>

              <p className="vbp-reference">
                Source: {text(line.source_reference)}
              </p>

              <p className="vbp-reference">
                Journal fingerprint:
                {' '}{text(line.journal_digest)}
              </p>

              <p className="vbp-reference">
                Approval fingerprint:
                {' '}{text(line.journal_approval_digest)}
              </p>

            </div>
        )
      }

      <p>
        Other supporting schedules remain subject to
        source verification and independent review.
        See Section 9.
      </p>

    </section>

    <section className="vbp-section">

      <h3>8. Lending and Repayment Analysis</h3>

      <table className="vbp-table">
        <tbody>
          {[
            'Actual working capital',
            'Actual current ratio',
            'Debt service coverage ratio',
            'Verified business debt',
            'Proposed loan amount',
            'Projected debt service',
            '12-month monthly financial projections',
            'Five-year annual financial projections',
          ].map(label=>
            <tr key={label}>
              <th scope="row">{label}</th>
              <td>Not established</td>
            </tr>
          )}
        </tbody>
      </table>

      {analysis.fictional_project_working_capital!==null&&
        <>

          <h4>Designated fictional project illustration</h4>

          <p>
            Working capital:
            {' '}
            {money(
              analysis.fictional_project_working_capital
            )}
          </p>

          <p>
            Current ratio:
            {' '}
            {analysis.fictional_project_current_ratio===null
              ?'Not available'
              :text(
                analysis.fictional_project_current_ratio
              )+' : 1'}
          </p>

          <p>
            These illustrative project measures are not
            company-wide financial ratios and cannot
            establish borrowing capacity.
          </p>

        </>
      }

    </section>

    <section className="vbp-section">

      <h3>9. Outstanding Requirements</h3>

      {rows(data.outstanding_requirements).map(
        (row,index)=>
          <div key={text(row.code)}
            className="vbp-requirement">

            <strong>
              {index+1}. {text(row.title)}
            </strong>

            <p>Status: Not established</p>

            <p>{text(row.required_action)}</p>

          </div>
      )}

    </section>

    <footer className="vbp-document-footer">

      <p>
        Package fingerprint:
        {' '}{text(data.package_sha256)}
      </p>

      <p>
        Internal management review only.
        No actual accounting certification or financing
        submission authorization has been established.
      </p>

      <p>
        Copyright 2026 Sighthill Associates, Inc.
      </p>

      <p>
        Development Assistance by PA -
        VERIDIAN Code Wrangler.
        Powered by ChatGPT.
      </p>

    </footer>

  </article>;
}

export function BankFinancingPackage6246({
  api,
  onBack,
}:{
  api:API;
  onBack:()=>void;
}){

  const today=easternToday();

  const [start,setStart]=useState(
    today.slice(0,4)+'-01-01'
  );

  const [end,setEnd]=useState(today);
  const [data,setData]=useState<Dict|null>(null);
  const [busy,setBusy]=useState(false);
  const [error,setError]=useState('');

  const inProgress=useRef(false);

  async function generate(){

    if(inProgress.current)return;

    setData(null);
    setError('');

    if(!start||!end||start>end||end>today){
      setError('Choose a valid reporting period.');
      return;
    }

    inProgress.current=true;
    setBusy(true);

    try{

      const query=new URLSearchParams({
        start,end,
      });

      const raw=await api<unknown>(
        'bank-financing-package/?'+query.toString()
      );

      setData(validate(raw,start,end));

    }catch(reason){

      setError(
        reason instanceof Error
          ?reason.message
          :'Unable to prepare the financing package.'
      );

    }finally{

      inProgress.current=false;
      setBusy(false);
    }
  }

  function printPackage(){

    if(!data||busy)return;

    // Print the reviewed document in a separate window
    // using DOM nodes, not untrusted HTML strings.

    const documentNode=document.querySelector(
      '.vbp-document'
    );

    if(!documentNode){
      setError('Generate the review package first.');
      return;
    }

    const printWindow=window.open(
      '',
      '_blank',
      'width=1000,height=850',
    );

    if(!printWindow){
      setError(
        'Allow pop-ups for VERIDIAN to print the package.'
      );

      return;
    }

    try{

      printWindow.opener=null;

      const doc=printWindow.document;

      doc.title='GECC - Internal Financing Review';

      const style=doc.createElement('style');

      style.textContent=`
        @page {size:letter; margin:0.65in;}
        body {
          font:11pt Arial,sans-serif;
          color:#142B3B;
          margin:0;
        }
        h1 {font-size:24pt;}
        h2 {font-size:17pt;}
        h3 {font-size:15pt;}
        h4 {font-size:12pt;}
        .vbp-cover {
          text-align:center;
          padding:30px 0;
          border-bottom:2px solid #142B3B;
        }
        .vbp-brand {
          font-size:28pt;
          color:#087F75;
          font-weight:bold;
        }
        .vbp-warning {
          font-weight:bold;
          border:2px solid #922C22;
          padding:12px;
          color:#922C22;
        }
        .vbp-section {
          margin:24px 0;
        }
        h3,h4 {break-after:avoid;}
        table {
          border-collapse:collapse;
          width:100%;
        }
        th,td {
          border-bottom:1px solid #D7E3E7;
          padding:7px;
          text-align:left;
        }
        td {text-align:right;}
        tr {break-inside:avoid;}
        thead {display:table-header-group;}
        .vbp-reference,
        .vbp-document-footer {
          font-size:9pt;
          overflow-wrap:anywhere;
        }
        .vbp-explanation,
        .vbp-source,
        .vbp-requirement {
          break-inside:avoid;
          border-bottom:1px solid #D7E3E7;
          margin:10px 0;
          padding:8px 0;
        }
        .vbp-muted {color:#52656E;}
      `;

      doc.head.appendChild(style);

      doc.body.replaceChildren(
        doc.importNode(documentNode,true)
      );

      printWindow.focus();
      printWindow.print();

    }catch(reason){

      printWindow.close();

      setError(
        reason instanceof Error
          ?reason.message
          :'Unable to open the print dialog.'
      );
    }
  }

  return <section className="vbp-workspace">

    <button type="button"
      className="quiet"
      disabled={busy}
      onClick={onBack}>
      Back to Bank &amp; SBA Financing Center
    </button>

    <h2>Prepare Internal Financing Review Package</h2>

    <div className="vbp-warning">

      <strong>Development records only</strong>

      <p>
        The package is for internal management review.
        It cannot be certified or submitted to a lender
        from this workspace.
      </p>

    </div>

    <form className="vbp-controls"
      onSubmit={event=>{
        event.preventDefault();
        void generate();
      }}>

      <label>
        Start date
        <input type="date"
          required
          disabled={busy}
          value={start}
          max={today}
          onChange={event=>{
            setStart(event.target.value);
            setData(null);
          }}/>
      </label>

      <label>
        End date
        <input type="date"
          required
          disabled={busy}
          value={end}
          max={today}
          onChange={event=>{
            setEnd(event.target.value);
            setData(null);
          }}/>
      </label>

      <button type="submit" disabled={busy}>
        {busy?'Preparing...':'Generate Internal Review Package'}
      </button>

    </form>

    {error&&<p role="alert" className="vbp-error">
      {error}
    </p>}

    {data&&<>

      <div className="vbp-actions">

        <p role="status">
          Internal review package prepared.
          Actual lender readiness is not established.
        </p>

        <button type="button"
          onClick={printPackage}>
          Print / Save as PDF
        </button>

      </div>

      <PackageDocument data={data}/>

    </>}

  </section>;
}
