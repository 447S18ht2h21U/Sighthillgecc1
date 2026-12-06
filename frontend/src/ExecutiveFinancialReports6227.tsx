import {ProcessingBanner6279} from './ProcessingBanner6279';
import {useEffect,useState} from 'react';

type API=<T>(
  path:string,method?:string,data?:unknown
)=>Promise<T>;

type Amount=string|null;

type Period='week'|'month'|'quarter'|'year';

type Measure={
  key:string;
  label:string;
  schedule:string|null;
  selected_period:Amount;
  year_to_date:Amount;
  status:string;
  explanation:string;
};

type Schedule={
  key:string;
  title:string;
  basis:string;
  status:string;
  explanation:string;
  totals:{
    label:string;
    amount:Amount;
  }[];
  sections:{
    title:string;
    columns:string[];
    rows:(string|null)[][];
  }[];
};

type Report={
  report_scope:string;
  currency:string;
  period:Period;
  period_start:string;
  period_end:string;
  year_start:string;
  report_date:string;
  actor_role:string;
  statement_complete:boolean;
  summary:Measure[];
  schedules:Schedule[];
  actual_net_profit_before_tax:null;
  actual_cash_balance:null;
  development_only:boolean;
  actual_financial_statement_established:boolean;
  financial_posting_authorized:boolean;
  payment_release_authorized:boolean;
  vendor_payment_authorized:boolean;
  payroll_authorized:boolean;
  review_required:{
    source:string;
    reference:string;
    reason:string;
  }[];
};

const labels:Record<Period,string>={
  week:'This week',
  month:'This month',
  quarter:'This quarter',
  year:'Year to date',
};

const statuses:Record<string,string>={
  NOT_ESTABLISHED:'Not established',
  PARTIAL_FICTIONAL:'Incomplete - fictional records',
  RECONCILED_FICTIONAL:'Reconciled fictional records',
};

const bases:Record<string,string>={
  PERIOD_AND_YTD:'Selected period and year to date',
  APPROVAL_DATE_PERIOD_AND_YTD:'Based on financial approval dates',
  CURRENT_BALANCE:'Current balance - as of report date',
  FORWARD_LOOKING:'Forward-looking forecast',
};

function money(value:Amount){

  if(value===null)return 'Not established';

  if(!/^-?[0-9]+[.][0-9]{2}$/.test(value)){
    throw new Error('Financial amount requires review.');
  }

  const amount=Number(value);

  if(!Number.isSafeInteger(
    Math.round(amount*100)
  )){
    throw new Error('Financial amount exceeds supported range.');
  }

  return amount.toLocaleString('en-US',{
    style:'currency',
    currency:'USD',
  });
}

function dateLabel(value:string){

  const parts=value.split('-');

  return parts.length===3
    ?parts[1]+'/'+parts[2]+'/'+parts[0]
    :value;
}

function validate(data:Report,period:Period){

  if(
    data.report_scope!==
      'EXECUTIVE_DEVELOPMENT_FINANCIAL_REPORT'||
    data.currency!=='USD'||
    data.period!==period||
    data.development_only!==true||
    data.statement_complete!==false||
    data.actual_financial_statement_established!==false||
    data.financial_posting_authorized!==false||
    data.payment_release_authorized!==false||
    data.vendor_payment_authorized!==false||
    data.payroll_authorized!==false||
    data.actual_net_profit_before_tax!==null||
    data.actual_cash_balance!==null||
    !['CEO','COMPTROLLER'].includes(data.actor_role)||
    !Array.isArray(data.summary)||
    !Array.isArray(data.schedules)||
    !Array.isArray(data.review_required)||
    data.schedules.map(row=>row.key).join('')!=='ABCDEFGHI'
  ){
    throw new Error('Executive financial report requires review.');
  }

  for(const row of data.summary){

    if(
      row.selected_period!==null||
      row.year_to_date!==null||
      row.status!=='NOT_ESTABLISHED'
    ){
      throw new Error('Incomplete income statement amounts differ.');
    }
  }

  for(const schedule of data.schedules){

    if(
      !statuses[schedule.status]||
      !bases[schedule.basis]||
      !Array.isArray(schedule.totals)||
      !Array.isArray(schedule.sections)
    ){
      throw new Error('Financial schedule requires review.');
    }

    for(const total of schedule.totals){

      money(total.amount);
    }

    for(const section of schedule.sections){

      if(
        !Array.isArray(section.columns)||
        !Array.isArray(section.rows)||
        section.rows.some(
          row=>row.length!==section.columns.length
        )
      ){
        throw new Error('Financial schedule columns differ.');
      }
    }
  }

  return data;
}

function detailValue(value:string|null){

  if(value===null)return 'Not established';

  return /^-?[0-9]+[.][0-9]{2}$/.test(value)
    ?money(value)
    :value;
}

export function ExecutiveFinancialReports6227({
  api,
}:{
  api:API;
}){

  const [period,setPeriod]=useState<Period>('month');
  const [report,setReport]=useState<Report|null>(null);
  const [loading,setLoading]=useState(true);
  const [error,setError]=useState('');
  const [revision,setRevision]=useState(0);
  const [selected,setSelected]=useState<string|null>(null);

  useEffect(()=>{

    let active=true;

    setLoading(true);
    setReport(null);
    setError('');
    setSelected(null);

    void api<Report>(
      'executive-financial-reports/?period='+period
    ).then(result=>{

      if(active)setReport(validate(result,period));

    }).catch(reason=>{

      if(active)setError((reason as Error).message);

    }).finally(()=>{

      if(active)setLoading(false);
    });

    return ()=>{active=false;};

  },[api,period,revision]);

  useEffect(()=>{

    if(!selected)return;

    const frame=requestAnimationFrame(()=>{

      document.getElementById(
        'executive-schedule-6227'
      )?.scrollIntoView({
        behavior:'smooth',
        block:'start',
      });

    });

    return ()=>cancelAnimationFrame(frame);

  },[selected]);

  const schedule=report?.schedules.find(
    row=>row.key===selected
  );

  return <section className="management-section-6113">

    <div className="management-period-heading-6117A">

      <div>
        <h2>Executive Financial Summary</h2>
        <p className="muted">
          Green Energy Contracting Corporation
        </p>
      </div>

      <button type="button" className="quiet"
        disabled={loading}
        onClick={()=>setRevision(value=>value+1)}>
        Refresh financial reports
      </button>

    </div>

    <label>
      Reporting period
      <select value={period} disabled={loading}
        onChange={event=>setPeriod(
          event.target.value as Period
        )}>

        {Object.entries(labels).map(([value,label])=>
          <option key={value} value={value}>
            {label}
          </option>
        )}

      </select>
    </label>

    <div className="management-review-6117A">

      <strong>Fictional financial reporting preview</strong>

      <p>
        This report is not an actual company financial statement.
        Some financial sources are not connected.
        Missing financial amounts are not treated as zero.
      </p>

    </div>

    {loading &&
      <ProcessingBanner6279
        title="Preparing your executive financial summary..."
        detail="VERIDIAN is checking the available corporate financial records."
      />
    }

    {error&&<p role="alert" className="error">
      {error}
    </p>}

    {report&&<>

      <p>
        Reporting period:
        {' '+dateLabel(report.period_start)}
        {' - '+dateLabel(report.period_end)}
      </p>

      <h3>Income statement summary</h3>

      <div className="management-table-6113">

        <table>

          <thead>
            <tr>
              <th scope="col">Financial measure</th>
              <th scope="col">{labels[period]}</th>
              <th scope="col">Year to date</th>
              <th scope="col">Schedule</th>
            </tr>
          </thead>

          <tbody>

            {report.summary.map(row=>{

              const subtotal=[
                'gross_profit',
                'compensation_cashflow',
                'company_project_profit',
                'net_profit_before_tax',
              ].includes(row.key);

              return <tr key={row.key}
                style={subtotal
                  ?{
                    fontWeight:700,
                    borderTop:'2px solid #829DAA',
                  }
                  :undefined}>

                <td>
                  {row.label}
                </td>

                <td>{money(row.selected_period)}</td>
                <td>{money(row.year_to_date)}</td>

                <td>

                  {row.schedule
                    ?<button type="button"
                      className="management-money-link-6119"
                      onClick={()=>setSelected(row.schedule)}>
                      Schedule {row.schedule}
                    </button>
                    :<span className="muted">Calculated</span>
                  }

                </td>

              </tr>;
            })}

          </tbody>

        </table>

      </div>

      <p className="muted">
        Cashflow in the income statement is the GECC compensation
        calculation, not bank cash movement.
        See Schedule H for retained cash receipt records.
      </p>

      <h3>Supporting financial schedules</h3>

      <div className="sales-home-grid-5960b">

        {report.schedules.map(item=>
          <button type="button"
            key={item.key}
            className="sales-home-card-5960b"
            aria-pressed={selected===item.key}
            onClick={()=>setSelected(item.key)}>

            <strong>
              Schedule {item.key} - {item.title}
            </strong>

            <span>{statuses[item.status]}</span>

          </button>
        )}

      </div>

      {schedule&&<section
        id="executive-schedule-6227"
        className="management-section-6113"
        style={{marginTop:20}}>

        <div className="management-period-heading-6117A">

          <h3>
            Schedule {schedule.key} - {schedule.title}
          </h3>

          <button type="button" className="quiet"
            onClick={()=>setSelected(null)}>
            Close schedule
          </button>

        </div>

        <p><strong>{statuses[schedule.status]}</strong></p>

        <p>{bases[schedule.basis]}</p>

        <p>{schedule.explanation}</p>

        {schedule.totals.length>0&&
          <div className="management-table-6113">

            <table>

              <thead>
                <tr>
                  <th scope="col">Financial measure</th>
                  <th scope="col">Amount</th>
                </tr>
              </thead>

              <tbody>

                {schedule.totals.map(item=>
                  <tr key={item.label}>

                    <td>{item.label}</td>

                    <td>
                      <strong>{money(item.amount)}</strong>
                    </td>

                  </tr>
                )}

              </tbody>

            </table>

          </div>
        }

        {schedule.sections.map(item=>
          <section key={item.title}
            style={{marginTop:18}}>

            <h4>{item.title}</h4>

            <div className="management-table-6113">

              <table>

                <thead>
                  <tr>

                    {item.columns.map((label,index)=>
                      <th scope="col" key={index}>
                        {label}
                      </th>
                    )}

                  </tr>
                </thead>

                <tbody>

                  {item.rows.map((row,index)=>
                    <tr key={index}>

                      {row.map((value,column)=>
                        <td key={column}>
                          {detailValue(value)}
                        </td>
                      )}

                    </tr>
                  )}

                  {item.rows.length===0&&<tr>
                    <td colSpan={item.columns.length}>
                      No qualifying source records in this schedule.
                    </td>
                  </tr>}

                </tbody>

              </table>

            </div>

          </section>
        )}

      </section>}

      {report.review_required.length>0&&
        <details className="management-review-6117A">

          <summary>
            Financial source records requiring review
            {' ('+report.review_required.length+')'}
          </summary>

          {report.review_required.map((row,index)=>
            <p key={index}>
              {row.source} - {row.reference}: {row.reason}
            </p>
          )}

        </details>
      }

      <p className="muted">
        Financial statement approval, financial posting and
        complete report export are not enabled in this preview.
      </p>

    </>}

  </section>;
}
