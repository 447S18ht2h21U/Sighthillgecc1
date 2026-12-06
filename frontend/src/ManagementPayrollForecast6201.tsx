import {useEffect,useState} from 'react';

type API=<T>(
  path:string,method?:string,data?:unknown
)=>Promise<T>;

type Recipient={
  identity_type:string;
  identity_id:string;
  recipient_name:string;
  amount:string;
  payable:boolean;
  forecast_only:boolean;
};

type ProjectRow={
  project_id:string;
  project_code:string;
  customer_name:string;
  project_stage:string;
  commercial_status:string;
  fictional_contract_execution_date?:string;
  retail_price:string|null;
  fictional_outstanding_balance?:string|null;
  outstanding_customer_balance?:string|null;
  estimated_total_expenses:string|null;
  expected_eligibility_date:string|null;
  estimate_version:number|null;
  arrangement_version?:number;
  employee_total?:string;
  contractor_total?:string;
  combined_total?:string;
  company_profit?:string;
  employee_rows?:Recipient[];
  contractor_rows?:Recipient[];
  newer_estimate_awaiting_approval:boolean;
  blockers:string[];
  development_only:boolean;
};

type ScheduleKey=
  'signed_projects'|
  'awaiting_completion'|
  'undated'|
  'overdue'|
  'outside_period'|
  'requires_verification'|
  'contract_not_established'|
  'already_reported';

type Report={
  as_of:string;
  through:string|null;
  horizon_days:number|null;
  development_only:boolean;
  forecast_only:boolean;
  contract_source_integration_complete:boolean;
  operational_contract_integration_complete:boolean;
  forecast_totals_established:boolean;
  forecast_is_complete:boolean;
  eligible_forecast_project_count:number;
  selected_project_count:number;
  employee_forecast_total:string|null;
  contractor_forecast_total:string|null;
  combined_forecast_total:string|null;
  review_required_count:number;
  contract_not_established_count:number;
  already_reported_count:number;
  source_project_count:number;
  forecast_is_earned_compensation:boolean;
  payroll_authorized:boolean;
  employee_liability_created:boolean;
  contractor_liability_created:boolean;
  financial_posting_authorized:boolean;
  payment_release_authorized:boolean;
  schedules:Record<ScheduleKey,ProjectRow[]>;
};

function cents(value:string){
  if(!/^\d+\.\d{2}$/.test(value)){
    throw new Error('Invalid forecast compensation amount.');
  }

  const amount=Number(value.replace('.',''));

  if(!Number.isSafeInteger(amount)||amount<0){
    throw new Error('Invalid forecast compensation amount.');
  }

  return amount;
}

function money(value:string|null|undefined){
  return value===null||value===undefined
    ?'Not established'
    :Number(value).toLocaleString('en-US',{
      style:'currency',
      currency:'USD',
    });
}

const calculatedKeys:ScheduleKey[]=[
  'signed_projects',
  'awaiting_completion',
  'undated',
  'overdue',
  'outside_period',
];

function validate(report:Report){
  if(
    report.development_only!==true||
    report.forecast_only!==true||
    report.contract_source_integration_complete!==true||
    report.operational_contract_integration_complete!==false||
    report.forecast_is_earned_compensation!==false||
    report.payroll_authorized!==false||
    report.employee_liability_created!==false||
    report.contractor_liability_created!==false||
    report.financial_posting_authorized!==false||
    report.payment_release_authorized!==false
  ){
    throw new Error('Forecast reporting evidence requires review.');
  }

  const rows=Object.values(report.schedules).flat();

  if(
    rows.length!==report.source_project_count||
    new Set(rows.map(row=>row.project_id)).size!==rows.length||
    rows.some(row=>row.development_only!==true)
  ){
    throw new Error('Forecast project inventory does not reconcile.');
  }

  const calculated=calculatedKeys.flatMap(
    key=>report.schedules[key]
  );

  if(calculated.length!==report.eligible_forecast_project_count){
    throw new Error('Calculated forecast inventory does not reconcile.');
  }

  for(const row of calculated){
    if(
      !row.employee_rows||
      !row.contractor_rows||
      row.employee_total===undefined||
      row.contractor_total===undefined||
      row.combined_total===undefined
    ){
      throw new Error('Forecast recipient schedule is incomplete.');
    }

    const recipients=[
      ...row.employee_rows,
      ...row.contractor_rows,
    ];

    if(recipients.some(item=>
      item.payable!==false||item.forecast_only!==true
    )){
      throw new Error('Unexpected forecast payment authority.');
    }

    const employee=row.employee_rows.reduce(
      (total,item)=>total+cents(item.amount),0
    );

    const contractor=row.contractor_rows.reduce(
      (total,item)=>total+cents(item.amount),0
    );

    if(
      employee!==cents(row.employee_total)||
      contractor!==cents(row.contractor_total)||
      employee+contractor!==cents(row.combined_total)
    ){
      throw new Error('Project forecast totals do not reconcile.');
    }
  }

  const selected=report.horizon_days===null
    ?calculated
    :[
      ...report.schedules.signed_projects,
      ...report.schedules.awaiting_completion,
    ];

  if(selected.length!==report.selected_project_count){
    throw new Error('Selected forecast period does not reconcile.');
  }

  if(report.forecast_totals_established){
    if(
      !calculated.length||
      report.employee_forecast_total===null||
      report.contractor_forecast_total===null||
      report.combined_forecast_total===null
    ){
      throw new Error('Forecast totals are incomplete.');
    }

    const employee=selected.reduce(
      (total,row)=>total+cents(row.employee_total!),0
    );

    const contractor=selected.reduce(
      (total,row)=>total+cents(row.contractor_total!),0
    );

    if(
      employee!==cents(report.employee_forecast_total)||
      contractor!==cents(report.contractor_forecast_total)||
      employee+contractor!==cents(report.combined_forecast_total)
    ){
      throw new Error('Consolidated forecast totals do not reconcile.');
    }
  }else if(
    calculated.length>0||
    report.employee_forecast_total!==null||
    report.contractor_forecast_total!==null||
    report.combined_forecast_total!==null
  ){
    throw new Error('Unestablished forecast contains financial totals.');
  }

  return report;
}

const cell={
  padding:9,
  borderBottom:'1px solid #829DAA',
};

export function ManagementPayrollForecast6201({
  api,
}:{
  api:API;
}){
  const [days,setDays]=useState('30');
  const [data,setData]=useState<Report|null>(null);
  const [error,setError]=useState('');
  const [revision,setRevision]=useState(0);
  const [loading,setLoading]=useState(true);

  useEffect(()=>{
    let active=true;

    setData(null);
    setLoading(true);
    setError('');

    void api<Report>(
      'customer-payments/management-payroll-forecast/'
      +'?days='+encodeURIComponent(days)
    ).then(result=>{
      if(active)setData(validate(result));
    }).catch(reason=>{
      if(active)setError((reason as Error).message);
    }).finally(()=>{
      if(active)setLoading(false);
    });

    return ()=>{active=false;};

  },[api,days,revision]);

  function schedule(
    title:string,
    rows:ProjectRow[],
    expanded=false,
  ){
    return <details open={expanded||undefined}
      style={{
        border:'1px solid #829DAA',
        borderRadius:6,
        padding:14,
        marginTop:12,
      }}>
      <summary>
        <strong>{title} ({rows.length})</strong>
      </summary>

      {rows.length===0&&<p>No records in this category.</p>}

      {rows.map(row=>
        <details key={row.project_id}
          style={{
            padding:12,
            marginTop:8,
            borderBottom:'1px solid #829DAA',
          }}>
          <summary>
            <strong>{row.project_code}</strong>
            {' - '+row.customer_name}
            {row.combined_total!==undefined
              ?' - '+money(row.combined_total)
              :' - Not calculated'}
          </summary>

          {row.project_stage&&
            <p>Operational project status: {row.project_stage}</p>
          }

          <p>{row.commercial_status}</p>

          <table style={{
            width:'100%',
            borderCollapse:'collapse',
          }}>
            <tbody>
              {[
                ['Sandbox Contract execution date',
                  row.fictional_contract_execution_date||
                    'Not established'],
                ['Approved selling price',money(row.retail_price)],
                ['Fictional outstanding balance',
                  money(row.outstanding_customer_balance??
                    row.fictional_outstanding_balance)],
                ['Approved estimated expenses',
                  money(row.estimated_total_expenses)],
                ['Expected eligibility date',
                  row.expected_eligibility_date||
                    'Not established'],
                ['Employee compensation',
                  money(row.employee_total)],
                ['Independent contractor compensation',
                  money(row.contractor_total)],
                ['Total forecast compensation',
                  money(row.combined_total)],
                ['Estimated company project profit',
                  money(row.company_profit)],
              ].map(([label,value])=>
                <tr key={label}>
                  <td style={cell}>{label}</td>
                  <td style={{
                    ...cell,textAlign:'right',
                  }}>{value}</td>
                </tr>
              )}
            </tbody>
          </table>

          {row.arrangement_version!==undefined&&
            <p>
              Applicable compensation arrangement:
              {' Version '+row.arrangement_version}
            </p>
          }

          {row.estimate_version!==null&&
            row.estimate_version!==undefined&&
            <p>Approved estimate version: {row.estimate_version}</p>
          }

          {row.newer_estimate_awaiting_approval&&
            <p>Revised estimate awaiting independent approval.</p>
          }

          {row.employee_rows&&row.contractor_rows&&<>
            <h4>Compensation by recipient</h4>

            <table style={{
              width:'100%',
              borderCollapse:'collapse',
            }}>
              <tbody>
                {[
                  ...row.employee_rows,
                  ...row.contractor_rows,
                ].map(recipient=>
                  <tr key={
                    recipient.identity_type+':'+recipient.identity_id
                  }>
                    <td style={cell}>
                      {recipient.recipient_name}
                    </td>
                    <td style={{...cell,textAlign:'right'}}>
                      {money(recipient.amount)}
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </>}

          {row.blockers.length>0&&<>
            <strong>What requires attention</strong>
            <ul>
              {[...new Set(row.blockers)].map(blocker=>
                <li key={blocker}>{blocker}</li>
              )}
            </ul>
          </>}
        </details>
      )}
    </details>;
  }

  return <section style={{marginBottom:20}}>
    <h2>Payroll Forecast</h2>

    <div style={{
      display:'flex',
      alignItems:'flex-end',
      flexWrap:'wrap',
      gap:12,
    }}>
      <label>
        Forecast period
        <select value={days}
          onChange={event=>setDays(event.target.value)}>
          <option value="7">Next 7 days</option>
          <option value="30">Next 30 days</option>
          <option value="60">Next 60 days</option>
          <option value="90">Next 90 days</option>
          <option value="all">All outstanding projects</option>
        </select>
      </label>

      <button type="button" className="quiet"
        disabled={loading}
        onClick={()=>setRevision(value=>value+1)}>
        Refresh forecast
      </button>
    </div>

    {loading&&<p>Loading forecast sources...</p>}

    {error&&<div role="alert" style={{
      background:'#A12626',
      color:'#FFFFFF',
      padding:14,
      borderRadius:6,
    }}>
      <strong>Forecast records could not be loaded</strong>
      <p>{error}</p>
      <p>Next: Refresh forecast.</p>
    </div>}

    {data&&<>
      <p>
        Reporting date: {data.as_of}
        {data.through?' through '+data.through:''}
      </p>

      <div className="management-summary-6117A">
        {[
          ['Forecast projects in selected period',
            String(data.selected_project_count)],
          ['Employee compensation',
            money(data.employee_forecast_total)],
          ['Independent contractor compensation',
            money(data.contractor_forecast_total)],
          ['Total forecast compensation',
            money(data.combined_forecast_total)],
        ].map(([label,value])=>
          <div key={label}>
            <p>{label}</p>
            <strong>{value}</strong>
          </div>
        )}
      </div>

      <p className="muted">
        Fictional forecast amounts are estimates,
        not earned compensation or authorized payments.
      </p>

      {!data.forecast_totals_established?
        <div style={{
          padding:14,
          background:'#FFF2D8',
          color:'#142B3B',
          borderRadius:6,
        }}>
          <strong>Forecast totals are not yet established</strong>
          <p>
            No project currently has all the required
            forecast sources. Review the projects below.
          </p>
        </div>
        :!data.forecast_is_complete&&
          <div style={{
            padding:14,
            background:'#FFF2D8',
            color:'#142B3B',
            borderRadius:6,
          }}>
            <strong>Partial forecast</strong>
            <p>
              Totals include calculable projects only.
              {' '+data.review_required_count}
              {' project(s) require verification and '}
              {data.contract_not_established_count}
              {' have no established signed Contract.'}
            </p>
          </div>
      }

      {schedule(
        'Signed projects awaiting customer payments',
        data.schedules.signed_projects,
        true,
      )}

      {schedule(
        'Fully paid - awaiting completion requirements',
        data.schedules.awaiting_completion,
      )}

      {schedule(
        'Expected eligibility date not established',
        data.schedules.undated,
      )}

      {schedule(
        'Past expected eligibility date',
        data.schedules.overdue,
      )}

      {schedule(
        'Outside selected forecast period',
        data.schedules.outside_period,
      )}

      {schedule(
        'Projects requiring verification',
        data.schedules.requires_verification,
        true,
      )}

      {schedule(
        'Signed Contract not established',
        data.schedules.contract_not_established,
      )}

      {schedule(
        'Already reported in fictional Payroll',
        data.schedules.already_reported,
      )}

      <p className="muted">
        Review schedules are retained regardless of forecast period.
        Sandbox Contract evidence does not authorize operational
        signatures, installation or payroll.
      </p>
    </>}
  </section>;
}
