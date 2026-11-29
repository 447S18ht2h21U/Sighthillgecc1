import {ProcessingBanner6279} from './ProcessingBanner6279';
import React, {
  useEffect,
  useRef,
  useState,
} from 'react';

import './IntegratedFinancialStatements6244.css';

type API = <T>(
  path:string,
  method?:string,
  data?:unknown,
)=>Promise<T>;

type Dict = Record<string,unknown>;

type Tab =
  'overview' |
  'income' |
  'balance' |
  'cash' |
  'internal' |
  'reconciliation';

type Period =
  'week' |
  'month' |
  'quarter' |
  'year' |
  'custom';

type MoneyRow = {
  label:string;
  key:string;
  emphasis?:boolean;
  schedule?:string;
};

const tabs:readonly [Tab,string][]=[
  ['overview','Financial Overview'],
  ['income','Income Statement'],
  ['balance','Balance Sheet'],
  ['cash','Statement of Cash Flows'],
  ['internal','GECC Internal Statement'],
  ['reconciliation','Financial Statement Reconciliation'],
];

const requiredFalseFlags=[
  'operational_posting_enabled',
  'financial_posting_authorized',
  'payment_release_authorized',
  'actual_financial_statement_established',
  'actual_bank_balance_established',
  'actual_company_profit_established',
  'historical_coverage_complete',
  'company_wide_coverage_complete',
  'bank_reconciliation_established',
  'tax_liability_established',
  'accounting_policy_approved',
  'lender_ready',
];

const moneyPattern=/^-?\d{1,16}\.\d{2}$/;

function object(value:unknown):Dict{
  if(
    !value ||
    typeof value!=='object' ||
    Array.isArray(value)
  ){
    throw new Error(
      'Financial report details require review.'
    );
  }

  return value as Dict;
}

function array(value:unknown):Dict[]{
  if(!Array.isArray(value)){
    throw new Error(
      'Supporting financial records require review.'
    );
  }

  return value.map(object);
}

function text(value:unknown):string{
  if(typeof value!=='string' || !value.trim()){
    throw new Error(
      'A financial report field is missing.'
    );
  }

  return value;
}

function cents(value:unknown):bigint{
  if(
    typeof value!=='string' ||
    !moneyPattern.test(value)
  ){
    throw new Error(
      'An accounting amount has an invalid format.'
    );
  }

  return BigInt(value.replace('.',''));
}

function amount(value:unknown):string{
  if(value===null || value===undefined){
    return 'Not established';
  }

  const total=cents(value);
  const negative=total<0n;
  const absolute=negative?-total:total;
  const whole=(absolute/100n).toLocaleString('en-US');
  const fraction=(absolute%100n)
    .toString().padStart(2,'0');

  const formatted='$'+whole+'.'+fraction;

  return negative?'('+formatted+')':formatted;
}

function percent(value:unknown):string{
  return value===null || value===undefined
    ?'Not available'
    :text(value)+'%';
}

function dateString(value:Date):string{
  const year=value.getFullYear();
  const month=String(value.getMonth()+1)
    .padStart(2,'0');
  const day=String(value.getDate())
    .padStart(2,'0');

  return `${year}-${month}-${day}`;
}

function easternToday():string{
  const parts=new Intl.DateTimeFormat(
    'en-US',
    {
      timeZone:'America/New_York',
      year:'numeric',
      month:'2-digit',
      day:'2-digit',
    }
  ).formatToParts(new Date());

  const get=(key:string)=>
    parts.find(part=>part.type===key)?.value||'';

  return `${get('year')}-${get('month')}-${get('day')}`;
}

function periodDates(
  period:Exclude<Period,'custom'>,
  end:string,
){
  const parts=end.split('-').map(Number);

  const date=new Date(
    parts[0],
    parts[1]-1,
    parts[2],
    12,
  );

  const start=new Date(date);

  if(period==='week'){
    const day=(start.getDay()+6)%7;
    start.setDate(start.getDate()-day);
  }

  if(period==='month'){
    start.setDate(1);
  }

  if(period==='quarter'){
    start.setDate(1);
    start.setMonth(
      Math.floor(start.getMonth()/3)*3
    );
  }

  if(period==='year'){
    start.setMonth(0,1);
  }

  return {
    start:dateString(start),
    end,
  };
}

function validateReport(
  raw:unknown,
  start:string,
  end:string,
):Dict{
  const report=object(raw);

  if(
    report.report_scope!==
      'DESIGNATED_FICTIONAL_PROJECT_FINANCIAL_STATEMENTS' ||
    report.development_only!==true ||
    report.read_only!==true ||
    !['CEO','COMPTROLLER'].includes(
      text(report.actor_role)
    ) ||
    report.period_start!==start ||
    report.period_end!==end ||
    report.balance_sheet_as_of!==end ||
    report.currency!=='USD' ||
    requiredFalseFlags.some(
      flag=>report[flag]!==false
    )
  ){
    throw new Error(
      'Financial reporting safeguards require review.'
    );
  }

  const validStatuses=[
    'NO_APPROVED_ACCOUNTING_RECORDS',
    'PARTIAL_FICTIONAL_ACCOUNTING',
    'RECONCILED_FICTIONAL_PROJECT',
    'UNEXPLAINED_DIFFERENCES',
  ];

  if(!validStatuses.includes(text(report.status))){
    throw new Error(
      'The financial report status requires review.'
    );
  }

  const approved=report.approved_journal_count;
  const pending=report.pending_journal_count;

  if(
    typeof approved!=='number' ||
    !Number.isSafeInteger(approved) ||
    approved<0 ||
    typeof pending!=='number' ||
    !Number.isSafeInteger(pending) ||
    pending<0 ||
    array(report.pending_journals).length!==pending
  ){
    throw new Error(
      'Accounting journal counts require review.'
    );
  }

  const lines=array(report.ledger_lines);

  const uniqueJournals=new Set(
    lines.map(line=>text(line.journal_id))
  );

  if(uniqueJournals.size!==approved){
    throw new Error(
      'Financial report source counts do not reconcile.'
    );
  }

  for(const line of lines){
    const debit=cents(line.debit);
    const credit=cents(line.credit);

    if(
      debit<0n ||
      credit<0n ||
      (debit===0n)===(credit===0n) ||
      !/^[a-f0-9]{64}$/.test(
        text(line.journal_digest)
      ) ||
      !/^[a-f0-9]{64}$/.test(
        text(line.journal_approval_digest)
      ) ||
      line.prepared_by===line.approved_by ||
      line.preparer_role===line.reviewer_role ||
      !['CEO','COMPTROLLER'].includes(
        text(line.preparer_role)
      ) ||
      !['CEO','COMPTROLLER'].includes(
        text(line.reviewer_role)
      ) ||
      text(line.accounting_date)>end
    ){
      throw new Error(
        'Financial source evidence requires review.'
      );
    }
  }

  if(report.status==='NO_APPROVED_ACCOUNTING_RECORDS'){
    if(
      approved!==0 ||
      lines.length!==0 ||
      report.income_statement!==null ||
      report.balance_sheet!==null ||
      report.statement_of_cash_flows!==null ||
      report.internal_statement!==null ||
      report.reconciliation!==null
    ){
      throw new Error(
        'Missing accounting records cannot establish balances.'
      );
    }

    return report;
  }

  if(approved===0){
    throw new Error(
      'Financial totals require approved accounting records.'
    );
  }

  const income=object(report.income_statement);
  const balance=object(report.balance_sheet);
  const cash=object(report.statement_of_cash_flows);
  const internal=object(report.internal_statement);
  const bridge=object(report.reconciliation);

  if(
    cents(income.revenue)
      -cents(income.cost_of_goods_sold)
      !==cents(income.gross_profit) ||
    cents(income.selling_expenses)
      +cents(income.administrative_expenses)
      !==cents(income.total_operating_expenses) ||
    cents(income.gross_profit)
      -cents(income.total_operating_expenses)
      !==cents(
        income.earnings_before_other_expenses_and_tax
      ) ||
    cents(balance.total_assets)
      !==cents(balance.total_liabilities_and_equity) ||
    cents(balance.total_liabilities)
      +cents(balance.cumulative_fictional_earnings)
      !==cents(balance.total_liabilities_and_equity) ||
    balance.balanced!==true ||
    cents(cash.opening_fictional_cash)
      +cents(cash.net_cash_movement)
      !==cents(cash.ending_fictional_cash) ||
    cents(cash.ending_fictional_cash)
      !==cents(balance.cash) ||
    internal.internal_cashflow_is_not_bank_cash!==true
  ){
    throw new Error(
      'Financial statement totals do not reconcile.'
    );
  }

  const explanations=array(
    bridge.classification_explanations
  );

  const explained=explanations.reduce(
    (total,row)=>total+cents(row.amount),
    0n,
  );

  if(
    explained!==cents(
      bridge.explained_classification_difference
    )
  ){
    throw new Error(
      'The classification schedule does not reconcile.'
    );
  }

  if(bridge.reconciled===true){
    for(const key of [
      'unexplained_cost_difference',
      'unexplained_gross_profit_difference',
      'unexplained_operating_expense_difference',
      'unexplained_earnings_difference',
    ]){
      if(cents(bridge[key])!==0n){
        throw new Error(
          'An unexplained financial difference remains.'
        );
      }
    }
  }

  const baseJournalIds=new Set(
    lines
      .filter(line=>line.stage!=='PAYROLL_SETTLEMENT')
      .map(line=>text(line.journal_id))
  );

  const payrollJournalIds=new Set(
    lines
      .filter(line=>line.stage==='PAYROLL_SETTLEMENT')
      .map(line=>text(line.journal_id))
  );

  for(const line of lines){
    if(line.stage==='PAYROLL_SETTLEMENT'){
      if(
        baseJournalIds.has(text(line.journal_id)) ||
        !/^TEST-PAYROLL-SETTLEMENT-[A-F0-9]{64}$/.test(
          text(line.source_reference)
        ) ||
        !/^PAYROLL-SETTLEMENT-SHA256:[a-f0-9]{64}$/.test(
          text(line.evidence_reference)
        )
      ){
        throw new Error(
          'Payroll settlement source evidence requires review.'
        );
      }
    }
  }

  const payrollCashLines=lines.filter(line=>
    line.stage==='PAYROLL_SETTLEMENT' &&
    line.account_code==='1010' &&
    text(line.accounting_date)>=start
  );

  const payrollCash=payrollCashLines.reduce(
    (total,line)=>{
      if(cents(line.debit)!==0n || cents(line.credit)<=0n){
        throw new Error(
          'Payroll cash movement requires review.'
        );
      }

      return total+cents(line.credit);
    },
    0n,
  );

  if(
    cents(cash.payroll_cash_payments)!==payrollCash ||
    cents(cash.other_recorded_operating_cash_payments)!==payrollCash ||
    cents(cash.customer_cash_receipts)
      -cents(cash.vendor_cash_payments)
      -payrollCash
      !==cents(cash.net_operating_cash_flow)
  ){
    throw new Error(
      'Payroll cash payments do not reconcile.'
    );
  }

  if(
    report.status==='RECONCILED_FICTIONAL_PROJECT' &&
    (
      report.all_ten_journals_included_as_of!==true ||
      baseJournalIds.size!==10 ||
      payrollJournalIds.size>1 ||
      approved!==baseJournalIds.size+payrollJournalIds.size ||
      pending!==0 ||
      bridge.reconciled!==true
    )
  ){
    throw new Error(
      'The complete financial reconciliation requires review.'
    );
  }

  return report;
}

function JournalEvidence({
  records,
}:{records:unknown}){
  const rows=array(records);

  if(rows.length===0){
    return <p className="vfs-muted">
      No approved accounting lines in this selection.
    </p>;
  }

  return <div className="vfs-evidence">
    {rows.map((row,index)=>
      <details key={
        text(row.journal_id)+'-'+
        text(row.account_code)+'-'+index
      }>
        <summary>
          {text(row.accounting_date)}
          {' - '}
          {text(row.account_name)}
          {' - '}
          {cents(row.debit)>0n
            ?'Debit '+amount(row.debit)
            :'Credit '+amount(row.credit)}
        </summary>
        <dl className="vfs-evidence-grid">
          <dt>Description</dt>
          <dd>{text(row.description)}</dd>
          <dt>Account</dt>
          <dd>
            {text(row.account_code)}
            {' - '}
            {text(row.account_name)}
          </dd>
          <dt>Journal reference</dt>
          <dd>{text(row.source_reference)}</dd>
          <dt>Accounting journal ID</dt>
          <dd>{text(row.journal_id)}</dd>
          <dt>Journal fingerprint</dt>
          <dd className="vfs-fingerprint">
            {text(row.journal_digest)}
          </dd>
          <dt>Prepared by</dt>
          <dd>{text(row.preparer_role)}</dd>
          <dt>Independently approved by</dt>
          <dd>{text(row.reviewer_role)}</dd>
          <dt>Independent approval ID</dt>
          <dd>{text(row.journal_approval_id)}</dd>
          <dt>Approval fingerprint</dt>
          <dd className="vfs-fingerprint">
            {text(row.journal_approval_digest)}
          </dd>
          <dt>Source evidence reference</dt>
          <dd className="vfs-fingerprint">
            {text(row.evidence_reference)}
          </dd>
        </dl>
      </details>
    )}
  </div>;
}

function AccountSchedule({
  records,
}:{records:unknown}){
  const rows=array(records);

  return <div className="vfs-schedule">
    {rows.map(row=>
      <details key={text(row.account_code)}>
        <summary>
          <span>
            {text(row.account_code)}
            {' - '}
            {text(row.account_name)}
          </span>
          <strong>{amount(row.amount)}</strong>
        </summary>
        <JournalEvidence records={row.journal_lines}/>
      </details>
    )}
  </div>;
}

function Statement({
  title,
  data,
  rows,
}:{
  title:string;
  data:Dict;
  rows:MoneyRow[];
}){
  return <section className="vfs-statement">
    <h3>{title}</h3>

    <div className="vfs-statement-body">
      {rows.map(row=>
        <div
          key={row.key}
          className={
            'vfs-statement-row'+
            (row.emphasis?' vfs-total':'')
          }
        >
          <div className="vfs-value-row">
            <span>{row.label}</span>
            <span>{amount(data[row.key])}</span>
          </div>

          {row.schedule &&
            <details className="vfs-support">
              <summary>View supporting records</summary>
              <AccountSchedule
                records={data[row.schedule]}
              />
            </details>
          }
        </div>
      )}
    </div>
  </section>;
}

function Overview({
  report,
  onSelect,
}:{
  report:Dict;
  onSelect:(tab:Tab)=>void;
}){
  const income=object(report.income_statement);
  const balance=object(report.balance_sheet);
  const cash=object(report.statement_of_cash_flows);
  const bridge=object(report.reconciliation);

  const cards:[
    string,
    unknown,
    string,
    Tab,
  ][]=[
    [
      'Sales revenue',
      income.revenue,
      'Revenue recognized in the selected period.',
      'income',
    ],
    [
      'Project earnings contribution',
      income.earnings_before_other_expenses_and_tax,
      'Before additional company expenses and taxes.',
      'income',
    ],
    [
      'Cash balance',
      balance.cash,
      'Recorded fictional cash through the end date.',
      'balance',
    ],
    [
      'Outstanding liabilities',
      balance.total_liabilities,
      'Recorded obligations through the end date.',
      'balance',
    ],
    [
      'Net cash movement',
      cash.net_cash_movement,
      'Cash received less recorded cash payments.',
      'cash',
    ],
    [
      'Unexplained earnings difference',
      bridge.unexplained_earnings_difference,
      'Difference between the two reporting methods.',
      'reconciliation',
    ],
  ];

  return <>
    <div className="vfs-overview-grid">
      {cards.map(([label,value,description,target])=>
        <button
          type="button"
          key={label}
          className="vfs-overview-card"
          onClick={()=>onSelect(target)}
        >
          <span>{label}</span>
          <strong>{amount(value)}</strong>
          <small>{description}</small>
          <small className="vfs-link">
            View financial details
          </small>
        </button>
      )}
    </div>

    <section className="vfs-statement">
      <h3>Financial reporting reconciliation</h3>

      <p>
        GECC's internal project costs and conventional
        accounting costs can differ because some expenses
        belong in different reporting categories.
      </p>

      <div className="vfs-value-row">
        <span>Explained classification difference</span>
        <strong>
          {amount(
            bridge.explained_classification_difference
          )}
        </strong>
      </div>

      <button
        type="button"
        className="vfs-action"
        onClick={()=>onSelect('reconciliation')}
      >
        Explain financial differences
      </button>
    </section>
  </>;
}

function Comparison({report}:{report:Dict}){
  const income=object(report.income_statement);
  const internal=object(report.internal_statement);
  const bridge=object(report.reconciliation);

  const comparisons=[
    [
      'Sales revenue',
      internal.retail_sales,
      income.revenue,
    ],
    [
      'Project expenses / Cost of goods sold',
      internal.project_expenses,
      income.cost_of_goods_sold,
    ],
    [
      'Gross profit',
      internal.gross_project_profit,
      income.gross_profit,
    ],
    [
      'Project earnings contribution',
      internal.company_project_contribution,
      income.earnings_before_other_expenses_and_tax,
    ],
  ];

  const unexplained=[
    [
      'Project cost difference',
      bridge.unexplained_cost_difference,
    ],
    [
      'Gross profit difference',
      bridge.unexplained_gross_profit_difference,
    ],
    [
      'Operating expense difference',
      bridge.unexplained_operating_expense_difference,
    ],
    [
      'Earnings difference',
      bridge.unexplained_earnings_difference,
    ],
  ];

  return <>
    <section className="vfs-statement">
      <h3>One business, two financial perspectives</h3>

      <p>
        Both reports use the same independently approved
        accounting records and reporting dates.
      </p>

      <div className="vfs-table-wrap">
        <table className="vfs-table">
          <thead>
            <tr>
              <th scope="col">Financial component</th>
              <th scope="col">GECC Internal</th>
              <th scope="col">Conventional</th>
            </tr>
          </thead>
          <tbody>
            {comparisons.map(([label,left,right])=>
              <tr key={String(label)}>
                <th scope="row">{String(label)}</th>
                <td>{amount(left)}</td>
                <td>{amount(right)}</td>
              </tr>
            )}

            <tr>
              <th scope="row">Gross profit margin</th>
              <td>
                {percent(
                  internal.gross_project_margin_percent
                )}
              </td>
              <td>
                {percent(
                  income.gross_profit_margin_percent
                )}
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </section>

    <section className="vfs-statement">
      <h3>Why are project costs different?</h3>

      <div className="vfs-value-row">
        <span>GECC internal project expenses</span>
        <strong>
          {amount(bridge.internal_project_expenses)}
        </strong>
      </div>

      {array(
        bridge.classification_explanations
      ).map(row=>
        <details
          className="vfs-classification"
          key={text(row.account_code)}
        >
          <summary>
            <span>{text(row.category)}</span>
            <strong>{amount(row.amount)}</strong>
          </summary>

          <p>{text(row.explanation)}</p>

          <dl className="vfs-evidence-grid">
            <dt>GECC internal classification</dt>
            <dd>
              {text(row.internal_classification)}
            </dd>
            <dt>Conventional classification</dt>
            <dd>
              {text(row.conventional_classification)}
            </dd>
            <dt>Accounting account</dt>
            <dd>
              {text(row.account_code)}
              {' - '}
              {text(row.account_name)}
            </dd>
          </dl>

          <h4>Supporting accounting records</h4>

          <JournalEvidence
            records={row.journal_lines}
          />
        </details>
      )}

      <div className="vfs-value-row">
        <span>Total explained classification difference</span>
        <strong>
          {amount(
            bridge.explained_classification_difference
          )}
        </strong>
      </div>

      <div className="vfs-value-row vfs-total">
        <span>Conventional cost of goods sold</span>
        <strong>
          {amount(
            bridge.conventional_cost_of_goods_sold
          )}
        </strong>
      </div>

      <p className="vfs-muted">
        The expenses have not disappeared.
        Their reporting classifications have changed.
      </p>
    </section>

    <section className="vfs-statement">
      <h3>Reconciliation of earnings</h3>

      <div className="vfs-value-row">
        <span>GECC internal project contribution</span>
        <strong>
          {amount(
            bridge.internal_project_contribution
          )}
        </strong>
      </div>

      <div className="vfs-value-row">
        <span>Conventional project earnings</span>
        <strong>
          {amount(
            bridge.conventional_project_earnings
          )}
        </strong>
      </div>

      <h4>Unexplained differences</h4>

      {unexplained.map(([label,value])=>
        <div className="vfs-value-row" key={String(label)}>
          <span>{String(label)}</span>
          <strong>{amount(value)}</strong>
        </div>
      )}

      <p
        className={
          report.status==='UNEXPLAINED_DIFFERENCES' ||
          bridge.reconciled!==true
            ?'vfs-error'
            :'vfs-success'
        }
        role="status"
      >
        {report.status==='UNEXPLAINED_DIFFERENCES' ||
        bridge.reconciled!==true
          ?'Financial differences require investigation.'
          :'No unexplained differences in the included accounting records.'}
      </p>

      {report.independent_business_source_reconciled===true &&
        <p>
          The included accounting results also reconcile
          to the independently approved project calculation.
        </p>
      }

      {report.independent_business_source_reconciled===null &&
        <p className="vfs-muted">
          Full project source reconciliation is not
          established for this reporting selection.
        </p>
      }
    </section>
  </>;
}

const incomeRows:MoneyRow[]=[
  {
    label:'Sales revenue',
    key:'revenue',
    schedule:'revenue_schedule',
  },
  {
    label:'Cost of goods sold',
    key:'cost_of_goods_sold',
    schedule:'cost_of_goods_sold_schedule',
  },
  {
    label:'Gross profit',
    key:'gross_profit',
    emphasis:true,
  },
  {
    label:'Selling expenses',
    key:'selling_expenses',
    schedule:'selling_expense_schedule',
  },
  {
    label:'Administrative expenses',
    key:'administrative_expenses',
    schedule:'administrative_expense_schedule',
  },
  {
    label:'Total operating expenses',
    key:'total_operating_expenses',
    emphasis:true,
  },
  {
    label:'Earnings before additional expenses and taxes',
    key:'earnings_before_other_expenses_and_tax',
    emphasis:true,
  },
  {
    label:'Income tax expense',
    key:'income_tax_expense',
  },
  {
    label:'Actual company net income',
    key:'actual_net_income',
  },
];

const balanceRows:MoneyRow[]=[
  {label:'Cash',key:'cash'},
  {
    label:'Accounts receivable',
    key:'accounts_receivable',
  },
  {label:'Inventory',key:'inventory'},
  {
    label:'Total assets',
    key:'total_assets',
    emphasis:true,
    schedule:'asset_schedule',
  },
  {label:'Accounts Payable',key:'accounts_payable'},
  {label:'Customer deposits',key:'customer_deposits'},
  {
    label:'Sales commissions payable',
    key:'sales_commissions_payable',
  },
  {
    label:'Contractor compensation payable',
    key:'contractor_compensation_payable',
  },
  {
    label:'Other accrued liabilities',
    key:'other_accrued_liabilities',
  },
  {
    label:'Total liabilities',
    key:'total_liabilities',
    emphasis:true,
    schedule:'liability_schedule',
  },
  {
    label:'Cumulative fictional earnings',
    key:'cumulative_fictional_earnings',
  },
  {
    label:'Total liabilities and equity',
    key:'total_liabilities_and_equity',
    emphasis:true,
  },
  {
    label:'Unbalanced amount',
    key:'balance_sheet_difference',
  },
];

const cashRows:MoneyRow[]=[
  {
    label:'Opening fictional cash',
    key:'opening_fictional_cash',
  },
  {
    label:'Customer cash receipts',
    key:'customer_cash_receipts',
  },
  {
    label:'Vendor cash payments',
    key:'vendor_cash_payments',
  },
  {
    label:'Payroll cash payments',
    key:'payroll_cash_payments',
  },
  {
    label:'Net operating cash flow',
    key:'net_operating_cash_flow',
    emphasis:true,
  },
  {
    label:'Recorded investing cash flow',
    key:'recorded_investing_cash_flow',
  },
  {
    label:'Recorded financing cash flow',
    key:'recorded_financing_cash_flow',
  },
  {
    label:'Net cash movement',
    key:'net_cash_movement',
    emphasis:true,
  },
  {
    label:'Ending fictional cash',
    key:'ending_fictional_cash',
    emphasis:true,
  },
  {
    label:'Actual bank cash',
    key:'actual_bank_cash',
  },
];

const internalRows:MoneyRow[]=[
  {label:'Retail sales',key:'retail_sales'},
  {
    label:'Project expenses',
    key:'project_expenses',
    schedule:'project_expense_schedule',
  },
  {
    label:'Gross project profit',
    key:'gross_project_profit',
    emphasis:true,
  },
  {
    label:'Contractor distributions',
    key:'contractor_distributions',
    schedule:'contractor_schedule',
  },
  {
    label:'GECC internal Cashflow',
    key:'internal_cashflow',
    emphasis:true,
  },
  {
    label:'Sales Associate compensation',
    key:'sales_associate_compensation',
    schedule:'sales_associate_schedule',
  },
  {
    label:'Company project contribution',
    key:'company_project_contribution',
    emphasis:true,
  },
  {
    label:'Actual company profit',
    key:'actual_company_profit',
  },
];

export function IntegratedFinancialStatements6244({
  api,
  onBack,
}:{
  api:API;
  onBack:()=>void;
}){
  const today=easternToday();
  const [period,setPeriod]=useState<Period>('month');
  const [start,setStart]=useState(
    ()=>periodDates('month',today).start
  );
  const [end,setEnd]=useState(today);

  const [selection,setSelection]=useState(
    ()=>periodDates('month',today)
  );

  const [tab,setTab]=useState<Tab>('overview');
  const [report,setReport]=useState<Dict|null>(null);
  const [loading,setLoading]=useState(true);
  const [error,setError]=useState('');
  const [inputError,setInputError]=useState('');
  const [refresh,setRefresh]=useState(0);

  const requestId=useRef(0);
  const apiRef=useRef(api);

  apiRef.current=api;

  useEffect(()=>{
    const request=++requestId.current;
    let active=true;

    setReport(null);
    setLoading(true);
    setError('');

    const query=new URLSearchParams({
      start:selection.start,
      end:selection.end,
    });

    apiRef.current<unknown>(
      'integrated-financial-statements/?'+
      query.toString()
    )
      .then(raw=>{
        if(!active || request!==requestId.current){
          return;
        }

        setReport(
          validateReport(
            raw,
            selection.start,
            selection.end,
          )
        );
      })
      .catch(reason=>{
        if(active && request===requestId.current){
          setReport(null);
          setError(
            reason instanceof Error
              ?reason.message
              :'Unable to load financial statements.'
          );
        }
      })
      .finally(()=>{
        if(active && request===requestId.current){
          setLoading(false);
        }
      });

    return ()=>{active=false;};

  },[
    selection.start,
    selection.end,
    refresh,
  ]);

  function changePeriod(next:Period){
    if(loading)return;
    setPeriod(next);
    setInputError('');

    if(next==='custom'){
      return;
    }

    const dates=periodDates(next,today);

    setStart(dates.start);
    setEnd(dates.end);
    setReport(null);
    setLoading(true);
    setSelection(dates);
    setRefresh(value=>value+1);
  }

  function applyDates(){
    if(loading)return;
    if(
      !start ||
      !end ||
      start>end ||
      end>today
    ){
      setInputError(
        'Choose valid dates. The end date cannot be in the future.'
      );

      return;
    }

    setInputError('');
    setReport(null);
    setLoading(true);
    setSelection({start,end});
    setRefresh(value=>value+1);
  }

  function selectTab(next:Tab){
    setTab(next);
  }

  const hasStatements=(
    report!==null &&
    report.status!=='NO_APPROVED_ACCOUNTING_RECORDS'
  );

  const statusText=report?.status===
    'RECONCILED_FICTIONAL_PROJECT'
      ?'Reconciled fictional project records'
      :report?.status==='PARTIAL_FICTIONAL_ACCOUNTING'
        ?'Partial fictional accounting records'
        :report?.status==='UNEXPLAINED_DIFFERENCES'
          ?'Financial differences require review'
          :'No approved accounting records';

  return <section className="vfs-workspace">
    <div className="vfs-heading">
      <button type="button"
        className="vfs-secondary"
        onClick={onBack}>
        Back to Corporate Financial Reports
      </button>

      <h2>Financial Statements</h2>

      <p>
        Review both GECC management reporting and
        conventional financial statements.
      </p>
    </div>

    <div className="vfs-development-notice">
      <strong>Development records only</strong>
      <p>
        This reporting workspace covers the designated
        fictional acceptance project. It does not establish
        actual company balances, verified bank cash,
        tax liabilities or lender readiness.
      </p>
    </div>

    <section className="vfs-filters"
      aria-label="Financial reporting period">

      <label>
        Reporting period
        <select disabled={loading} value={period}
          onChange={event=>
            changePeriod(event.target.value as Period)
          }>
          <option value="week">This week</option>
          <option value="month">This month</option>
          <option value="quarter">This quarter</option>
          <option value="year">Year to date</option>
          <option value="custom">Custom dates</option>
        </select>
      </label>

      <label>
        Start date
        <input
          type="date"
          value={start}
          max={today}
          onChange={event=>{
            setPeriod('custom');
            setStart(event.target.value);
          }}
        />
      </label>

      <label>
        End date
        <input
          type="date"
          value={end}
          max={today}
          onChange={event=>{
            setPeriod('custom');
            setEnd(event.target.value);
          }}
        />
      </label>

      <button type="button"
        className="vfs-action" disabled={loading}
        onClick={applyDates}>
        Update financial statements
      </button>
    </section>

    {inputError &&
      <p className="vfs-error" role="alert">
        {inputError}
      </p>
    }

    <p className="vfs-muted">
      Displayed reporting period:
      {' '}{selection.start}{' through '}{selection.end}.
      {' '}Balance Sheet as of {selection.end}.
    </p>

    {loading &&
      <ProcessingBanner6279
        title="Preparing your financial statements..."
        detail="VERIDIAN is gathering and reconciling your financial records."
      />
    }

    {error &&
      <div className="vfs-error" role="alert">
        <strong>Financial statements could not be loaded.</strong>
        <p>{error}</p>
        <button type="button"
          className="vfs-secondary"
          onClick={()=>setRefresh(value=>value+1)}>
          Try again
        </button>
      </div>
    }

    {report &&
      <>
        <section className="vfs-report-status">
          <strong>{statusText}</strong>

          <p>
            Project: {text(report.project_code)}
            {' | '}
            Approved journals: {
              String(report.approved_journal_count)
            }
            {' | '}
            Pending journals: {
              String(report.pending_journal_count)
            }
          </p>

          {Array.isArray(report.review_required) &&
            report.review_required.map(
              (item,index)=>
                <p key={index}
                  className="vfs-review-note">
                  {String(item)}
                </p>
            )
          }
        </section>

        {!hasStatements &&
          <section className="vfs-statement">
            <h3>Financial statements are not yet established</h3>
            <p>
              There are no independently approved accounting
              journals through this reporting date.
            </p>
            <p>
              VERIDIAN does not substitute zero balances
              for missing accounting records.
            </p>
            <p>
              Review Corporate Accounting to establish
              the required accounting records.
            </p>

            <button type="button"
              className="vfs-secondary"
              onClick={onBack}>
              Return to financial administration
            </button>
          </section>
        }

        {hasStatements &&
          <>
            <nav className="vfs-tabs"
              aria-label="Financial statement views">
              {tabs.map(([key,label])=>
                <button
                  key={key}
                  type="button"
                  aria-pressed={tab===key}
                  className={
                    tab===key
                      ?'vfs-tab vfs-tab-active'
                      :'vfs-tab'
                  }
                  onClick={()=>selectTab(key)}
                >
                  {label}
                </button>
              )}
            </nav>

            {tab==='overview' &&
              <Overview
                report={report}
                onSelect={selectTab}
              />
            }

            {tab==='income' &&
              <>
                <Statement
                  title="Conventional Income Statement"
                  data={object(report.income_statement)}
                  rows={incomeRows}
                />
                <p>
                  Gross profit margin:
                  {' '}
                  <strong>
                    {percent(
                      object(report.income_statement)
                        .gross_profit_margin_percent
                    )}
                  </strong>
                </p>
                <button type="button"
                  className="vfs-secondary"
                  onClick={()=>selectTab('reconciliation')}>
                  Explain differences from the GECC Internal Statement
                </button>
              </>
            }

            {tab==='balance' &&
              <Statement
                title="Conventional Balance Sheet"
                data={object(report.balance_sheet)}
                rows={balanceRows}
              />
            }

            {tab==='cash' &&
              <>
                <Statement
                  title="Statement of Cash Flows"
                  data={
                    object(report.statement_of_cash_flows)
                  }
                  rows={cashRows}
                />

                <section className="vfs-statement">
                  <h3>Supporting cash transactions</h3>
                  <JournalEvidence
                    records={
                      object(report.statement_of_cash_flows)
                        .cash_movement_schedule
                    }
                  />
                </section>

                <p className="vfs-muted">
                  Recorded fictional cash movement is not
                  independently verified bank cash.
                  Unrecorded company activities are excluded.
                </p>
              </>
            }

            {tab==='internal' &&
              <>
                <Statement
                  title="GECC Internal Financial Statement"
                  data={object(report.internal_statement)}
                  rows={internalRows}
                />

                <p>
                  Gross project margin:
                  {' '}
                  <strong>
                    {percent(
                      object(report.internal_statement)
                        .gross_project_margin_percent
                    )}
                  </strong>
                </p>

                <p className="vfs-muted">
                  GECC internal Cashflow is the remaining
                  project profitability amount before
                  Sales Associate compensation.
                  It is not the company's bank cash balance.
                </p>

                <button type="button"
                  className="vfs-secondary"
                  onClick={()=>selectTab('reconciliation')}>
                  Explain differences from the conventional Income Statement
                </button>
              </>
            }

            {tab==='reconciliation' &&
              <Comparison report={report}/>
            }

            <details className="vfs-source-details">
              <summary>Underlying accounting and approval evidence</summary>

              <p>
                Retained references for independently
                approved accounting records through the
                selected end date.
              </p>

              <JournalEvidence
                records={report.ledger_lines}
              />

              <h4>Project source records</h4>

              <dl className="vfs-evidence-grid">
                {[
                  [
                    'Approved MSR',
                    'msr_id',
                  ],
                  [
                    'Receipt evidence',
                    'receipt_evidence_id',
                  ],
                  [
                    'Distributor invoice',
                    'distributor_invoice_id',
                  ],
                  [
                    'Independent project expense approval',
                    'expense_approval_id',
                  ],
                  [
                    'Independent compensation approval',
                    'payroll_approval_id',
                  ],
                ].map(([label,key])=>
                  <React.Fragment key={key}>
                    <dt>{label}</dt>
                    <dd>
                      {String(
                        object(report.source_evidence)[key]
                      )}
                    </dd>
                  </React.Fragment>
                )}
              </dl>

              <h4>General ledger fingerprint</h4>
              <p className="vfs-fingerprint">
                {text(report.ledger_source_digest)}
              </p>
            </details>
          </>
        }
      </>
    }

    <footer className="vfs-footer">
      Financial reporting is read-only.
      No payment, payroll release, tax certification
      or lender-ready financial package is authorized
      by this workspace.
    </footer>
  </section>;
}
