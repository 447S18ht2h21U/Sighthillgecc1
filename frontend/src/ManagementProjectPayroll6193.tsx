import {ExecutivePayrollHistory7076} from './ExecutivePayrollHistory7076';
import {ManagementWeeklyPayroll6248} from './ManagementWeeklyPayroll6248';
import {ManagementProcessPayroll6262} from './ManagementProcessPayroll6262';
import { ManagementPayrollForecast6201 } from './ManagementPayrollForecast6201';
import { ForecastEstimateManagement6200 } from './ForecastEstimateManagement6200';
import {useEffect,useState} from 'react';
import type {ReactNode} from 'react';

type API=<T>(
  path:string,method?:string,data?:unknown
)=>Promise<T>;

type Row={
  identity_type:string;
  identity_id:string;
  recipient_name:string;
  project_id:string;
  project_code:string;
  approval_id:string;
  amount:string;
  payable:boolean;
  development_only:boolean;
};

type ProjectRow={
  project_id:string;
  project_code:string;
  approval_id:string|null;
  prepared_by_role:string;
  approved_by_role:string|null;
  approved_at:string|null;
  employee_total:string;
  contractor_total:string;
  combined_total:string;
  state:string;
};

type Report={
  report_scope:string;
  development_only:boolean;
  approved_project_count:number;
  projects:ProjectRow[];
  employee_rows:Row[];
  contractor_rows:Row[];
  employee_total:string;
  contractor_total:string;
  combined_total:string;
  review_required:{
    project_id:string;
    project_code:string;
    reason:string;
  }[];
  actual_payroll_payable:null;
  actual_contractor_payable:null;
  actual_cash_paid:null;
  payroll_authorized:boolean;
  employee_liability_created:boolean;
  contractor_liability_created:boolean;
  financial_posting_authorized:boolean;
  payment_release_authorized:boolean;
  operational_payability_established:boolean;
};

type Period=
  'This week'|
  'Last week'|
  'This month'|
  'Last month'|
  'This quarter'|
  'Last quarter'|
  'This year'|
  'Last year'|
  'Year to date'|
  'All records'|
  'Custom dates';

type Tab=
  'Payroll History'|
  'Period Summary'|
  'Project Schedule'|
  'Payroll Forecast'|
  'Weekly Payroll'|
  'Process Payroll';

const periods:Period[]=[
  'This week','Last week',
  'This month','Last month',
  'This quarter','Last quarter',
  'This year','Last year',
  'Year to date','All records',
  'Custom dates',
];

function easternDate(value:Date){
  const parts=new Intl.DateTimeFormat('en-US',{
    timeZone:'America/New_York',
    year:'numeric',
    month:'2-digit',
    day:'2-digit',
  }).formatToParts(value);

  const part=(kind:string)=>
    parts.find(item=>item.type===kind)?.value||'';

  return part('year')+'-'+part('month')+'-'+part('day');
}

function dateKey(value:Date){
  return value.toISOString().slice(0,10);
}

function utcDate(year:number,month:number,day:number){
  return new Date(Date.UTC(year,month,day));
}

function shiftDay(date:Date,days:number){
  const value=new Date(date.getTime());
  value.setUTCDate(value.getUTCDate()+days);
  return value;
}

function periodRange(
  period:Period,
  customStart:string,
  customEnd:string,
){
  const today=new Date(
    easternDate(new Date())+'T00:00:00Z'
  );

  const year=today.getUTCFullYear();
  const month=today.getUTCMonth();
  const quarter=Math.floor(month/3)*3;

  const monday=shiftDay(
    today,-((today.getUTCDay()+6)%7)
  );

  let start=today;
  let end=today;

  switch(period){
    case 'This week':
      start=monday;
      end=shiftDay(monday,6);
      break;

    case 'Last week':
      start=shiftDay(monday,-7);
      end=shiftDay(monday,-1);
      break;

    case 'This month':
      start=utcDate(year,month,1);
      end=utcDate(year,month+1,0);
      break;

    case 'Last month':
      start=utcDate(year,month-1,1);
      end=utcDate(year,month,0);
      break;

    case 'This quarter':
      start=utcDate(year,quarter,1);
      end=utcDate(year,quarter+3,0);
      break;

    case 'Last quarter':
      start=utcDate(year,quarter-3,1);
      end=utcDate(year,quarter,0);
      break;

    case 'This year':
      start=utcDate(year,0,1);
      end=utcDate(year,11,31);
      break;

    case 'Last year':
      start=utcDate(year-1,0,1);
      end=utcDate(year-1,11,31);
      break;

    case 'Year to date':
      start=utcDate(year,0,1);
      end=today;
      break;

    case 'All records':
      return {start:'0001-01-01',end:'9999-12-31'};

    case 'Custom dates':
      return {start:customStart,end:customEnd};
  }

  return {
    start:dateKey(start),
    end:dateKey(end),
  };
}

function cents(value:string){
  if(!/^\d+\.\d{2}$/.test(value)){
    throw new Error(
      'Compensation amount requires review.'
    );
  }

  const result=Number(value.replace('.',''));

  if(!Number.isSafeInteger(result)||result<0){
    throw new Error(
      'Compensation amount requires review.'
    );
  }

  return result;
}

function money(value:number){
  return (value/100).toLocaleString('en-US',{
    style:'currency',
    currency:'USD',
  });
}

function sumRows(rows:Row[]){
  return rows.reduce(
    (total,row)=>total+cents(row.amount),0
  );
}

function validateReport(report:Report){
  if(
    report.report_scope!=='DESIGNATED_FICTIONAL_PROJECT_ONLY'||
    report.development_only!==true||
    report.payroll_authorized!==false||
    report.employee_liability_created!==false||
    report.contractor_liability_created!==false||
    report.financial_posting_authorized!==false||
    report.payment_release_authorized!==false||
    report.operational_payability_established!==false||
    report.actual_payroll_payable!==null||
    report.actual_contractor_payable!==null||
    report.actual_cash_paid!==null
  ){
    throw new Error(
      'Payroll reporting evidence requires review.'
    );
  }

  const projects=report.projects.filter(
    item=>item.state==='APPROVED_FICTIONAL'
  );

  const rows=[
    ...report.employee_rows,
    ...report.contractor_rows,
  ];

  if(rows.some(row=>
    row.payable!==false||
    row.development_only!==true||
    !projects.some(project=>
      project.project_id===row.project_id&&
      project.approval_id===row.approval_id
    )
  )){
    throw new Error(
      'Compensation source records require review.'
    );
  }

  if(
    projects.some(item=>
      !item.approved_at||
      !Number.isFinite(
        new Date(item.approved_at).getTime()
      )
    )||
    projects.length!==report.approved_project_count||
    sumRows(report.employee_rows)!==
      cents(report.employee_total)||
    sumRows(report.contractor_rows)!==
      cents(report.contractor_total)||
    sumRows(rows)!==cents(report.combined_total)
  ){
    throw new Error(
      'Compensation totals require reconciliation.'
    );
  }

  for(const project of projects){
    const employees=report.employee_rows.filter(
      row=>row.project_id===project.project_id
    );

    const contractors=report.contractor_rows.filter(
      row=>row.project_id===project.project_id
    );

    if(
      sumRows(employees)!==cents(project.employee_total)||
      sumRows(contractors)!==cents(project.contractor_total)||
      sumRows([...employees,...contractors])!==
        cents(project.combined_total)
    ){
      throw new Error(
        'Project compensation schedule does not reconcile.'
      );
    }
  }

  return report;
}

const tableStyle={
  width:'100%',
  borderCollapse:'collapse' as const,
};

const headerStyle={
  background:'#142B3B',
  color:'#FFFFFF',
  textAlign:'left' as const,
  padding:10,
};

const cellStyle={
  padding:10,
  borderBottom:'1px solid #829DAA',
};

const amountStyle={
  ...cellStyle,
  textAlign:'right' as const,
};

export function ManagementProjectPayroll6193({
  api,weeklyRegister,initialProjectId='',
}:{
  api:API;
  weeklyRegister?:ReactNode;
  initialProjectId?:string;
}){
  const [data,setData]=useState<Report|null>(null);
  const [error,setError]=useState('');
  const [loading,setLoading]=useState(true);
  const [revision,setRevision]=useState(0);

  const [tab,setTab]=useState<Tab>(
    initialProjectId?'Process Payroll':'Payroll History'
  );

  const legacyReportRequired7162=
    tab==='Period Summary'||
    tab==='Project Schedule'||
    tab==='Payroll Forecast';

  const [period,setPeriod]=
    useState<Period>('This month');

  const [customStart,setCustomStart]=useState(
    easternDate(new Date()).slice(0,7)+'-01'
  );

  const [customEnd,setCustomEnd]=useState(
    easternDate(new Date())
  );

  const [openProject,setOpenProject]=
    useState<string|null>(null);

  useEffect(()=>{

    if(!legacyReportRequired7162){
      setLoading(false);
      setData(null);
      setError('');
      return;
    }

    let active=true;

    setLoading(true);
    setData(null);
    setError('');

    void api<Report>(
      'customer-payments/management-project-payroll/'
    ).then(result=>{
      if(active)setData(validateReport(result));
    }).catch(reason=>{
      if(active)setError((reason as Error).message);
    }).finally(()=>{
      if(active)setLoading(false);
    });

    return ()=>{active=false;};
  },[api,revision,legacyReportRequired7162]);

  const range=periodRange(
    period,customStart,customEnd
  );

  const validRange=Boolean(
    range.start&&range.end&&range.start<=range.end
  );

  const projects=(
    validRange?data?.projects||[]:[]
  ).filter(project=>{
    if(
      project.state!=='APPROVED_FICTIONAL'||
      !project.approved_at
    )return false;

    const date=easternDate(
      new Date(project.approved_at)
    );

    return date>=range.start&&date<=range.end;
  });

  const projectIds=new Set(
    projects.map(project=>project.project_id)
  );

  const employees=(
    data?.employee_rows||[]
  ).filter(row=>projectIds.has(row.project_id));

  const contractors=(
    data?.contractor_rows||[]
  ).filter(row=>projectIds.has(row.project_id));

  const employeeTotal=sumRows(employees);
  const contractorTotal=sumRows(contractors);
  const combined=employeeTotal+contractorTotal;

  const recipients=new Map<string,{
    name:string;
    category:string;
    projectIds:Set<string>;
    total:number;
  }>();

  for(const row of [...employees,...contractors]){
    const key=row.identity_type+':'+row.identity_id;

    const recipient=recipients.get(key)||{
      name:row.recipient_name,
      category:row.identity_type==='EMPLOYEE'
        ?'Employee'
        :'Independent contractor',
      projectIds:new Set<string>(),
      total:0,
    };

    recipient.projectIds.add(row.project_id);
    recipient.total+=cents(row.amount);

    recipients.set(key,recipient);
  }

  const tabs:Tab[]=[
    'Payroll History',
    'Period Summary',
    'Project Schedule',
    'Payroll Forecast',
  ];

  tabs.push('Weekly Payroll','Process Payroll');

  return <section style={{
    padding:18,
    border:'1px solid #829DAA',
    borderRadius:6,
    background:'#FFFFFF',
  }}>
    <nav aria-label="Payroll views"
      style={{
        display:'flex',
        flexWrap:'wrap',
        gap:8,
        marginBottom:18,
      }}>
      {tabs.map(item=>
        <button type="button"
          key={item}
          aria-pressed={tab===item}
          className={tab===item?'':'quiet'}
          onClick={()=>{
            setTab(item);
            setOpenProject(null);
          }}>
          {item}
        </button>
      )}
    </nav>

    {tab==='Payroll History'&&<ExecutivePayrollHistory7076 api={api}/>}

    {(tab==='Period Summary'||
      tab==='Project Schedule')&&<>
      <h2>{tab}</h2>

      <div style={{
        display:'flex',
        alignItems:'flex-end',
        flexWrap:'wrap',
        gap:12,
      }}>
        <label>
          Reporting period
          <select value={period}
            onChange={event=>{
              setPeriod(event.target.value as Period);
              setOpenProject(null);
            }}>
            {periods.map(item=>
              <option key={item}>{item}</option>
            )}
          </select>
        </label>

        {period==='Custom dates'&&<>
          <label>
            From
            <input type="date"
              value={customStart}
              onChange={event=>
                setCustomStart(event.target.value)
              }/>
          </label>
          <label>
            To
            <input type="date"
              value={customEnd}
              onChange={event=>
                setCustomEnd(event.target.value)
              }/>
          </label>
        </>}

        <button type="button"
          className="quiet"
          disabled={loading}
          onClick={()=>setRevision(value=>value+1)}>
          Refresh project compensation
        </button>
      </div>

      {period!=='All records'&&validRange&&
        <p>{range.start} through {range.end}</p>
      }

      {!validRange&&
        <p role="alert">
          Select a valid start and end date.
        </p>
      }

      <p className="muted">
        Fictional acceptance report. The reporting date
        is the independent fictional approval date,
        not an operational earnings date.
        Eastern time is used.
      </p>

      {loading&&<p>Loading project compensation...</p>}

      {error&&
        <div role="alert" style={{
          padding:14,
          background:'#A12626',
          color:'#FFFFFF',
          borderRadius:6,
        }}>
          <strong>Project compensation could not be loaded</strong>
          <p>{error}</p>
          <p>Next: Refresh project compensation.</p>
        </div>
      }

      {data&&validRange&&<>
        <div className="management-summary-6117A">
          {[
            [
              'Approved fictional projects',
              String(projects.length),
            ],
            [
              'Employee project compensation',
              money(employeeTotal),
            ],
            [
              'Independent contractor compensation',
              money(contractorTotal),
            ],
            [
              'Total approved fictional compensation',
              money(combined),
            ],
          ].map(([label,value])=>
            <div key={label}>
              <p>{label}</p>
              <strong>{value}</strong>
            </div>
          )}
        </div>

        {projects.length===0&&
          <p>
            No independently approved fictional project
            compensation falls within this reporting period.
          </p>
        }

        {tab==='Period Summary'&&
          projects.length>0&&<>
          <h3>Compensation by recipient</h3>

          <div style={{overflowX:'auto'}}>
            <table style={tableStyle}>
              <thead>
                <tr>
                  <th style={headerStyle}>Recipient</th>
                  <th style={headerStyle}>Category</th>
                  <th style={headerStyle}>Projects</th>
                  <th style={{
                    ...headerStyle,textAlign:'right',
                  }}>Total</th>
                </tr>
              </thead>
              <tbody>
                {[...recipients.entries()].map(
                  ([key,recipient])=>
                    <tr key={key}>
                      <td style={cellStyle}>
                        {recipient.name}
                      </td>
                      <td style={cellStyle}>
                        {recipient.category}
                      </td>
                      <td style={cellStyle}>
                        {recipient.projectIds.size}
                      </td>
                      <td style={amountStyle}>
                        {money(recipient.total)}
                      </td>
                    </tr>
                )}

                <tr>
                  <td colSpan={3} style={cellStyle}>
                    <strong>Total</strong>
                  </td>
                  <td style={amountStyle}>
                    <strong>{money(combined)}</strong>
                  </td>
                </tr>
              </tbody>
            </table>
          </div>

          <button type="button"
            style={{marginTop:14}}
            onClick={()=>setTab('Project Schedule')}>
            View project schedule
          </button>
        </>}

        {tab==='Project Schedule'&&<>
          <h3>Project compensation schedule</h3>

          <div style={{overflowX:'auto'}}>
            <table style={tableStyle}>
              <thead>
                <tr>
                  <th style={headerStyle}>Project</th>
                  <th style={headerStyle}>Employees</th>
                  <th style={headerStyle}>Contractors</th>
                  <th style={headerStyle}>Total</th>
                </tr>
              </thead>
              <tbody>
                {projects.map(project=>
                  <tr key={project.project_id}>
                    <td style={cellStyle}>
                      <button type="button"
                        className="quiet"
                        aria-expanded={
                          openProject===project.project_id
                        }
                        onClick={()=>setOpenProject(value=>
                          value===project.project_id
                            ?null
                            :project.project_id
                        )}>
                        {project.project_code}
                      </button>
                    </td>
                    <td style={amountStyle}>
                      {money(cents(project.employee_total))}
                    </td>
                    <td style={amountStyle}>
                      {money(cents(project.contractor_total))}
                    </td>
                    <td style={amountStyle}>
                      {money(cents(project.combined_total))}
                    </td>
                  </tr>
                )}

                <tr>
                  <td style={cellStyle}>
                    <strong>Total</strong>
                  </td>
                  <td style={amountStyle}>
                    <strong>{money(employeeTotal)}</strong>
                  </td>
                  <td style={amountStyle}>
                    <strong>{money(contractorTotal)}</strong>
                  </td>
                  <td style={amountStyle}>
                    <strong>{money(combined)}</strong>
                  </td>
                </tr>
              </tbody>
            </table>
          </div>

          {projects.filter(project=>
            project.project_id===openProject
          ).map(project=>
            <section key={project.project_id}>
              <h3>{project.project_code}</h3>
              <p>Prepared by: {project.prepared_by_role}</p>
              <p>Approved by: {project.approved_by_role}</p>
              <p>
                Approval date: {
                  easternDate(new Date(project.approved_at!))
                }
              </p>

              <table style={tableStyle}>
                <thead>
                  <tr>
                    <th style={headerStyle}>Recipient</th>
                    <th style={headerStyle}>Amount</th>
                  </tr>
                </thead>
                <tbody>
                  {[...employees,...contractors]
                    .filter(row=>
                      row.project_id===project.project_id
                    )
                    .map(row=>
                      <tr key={
                        row.identity_type+':'+row.identity_id
                      }>
                        <td style={cellStyle}>
                          {row.recipient_name}
                        </td>
                        <td style={amountStyle}>
                          {money(cents(row.amount))}
                        </td>
                      </tr>
                    )}
                </tbody>
              </table>
            </section>
          )}
        </>}

        {data.review_required.length>0&&
          <details>
            <summary>
              Records requiring review
              {' ('+data.review_required.length+')'}
            </summary>
            {data.review_required.map(item=>
              <p key={item.project_id}>
                <strong>{item.project_code}</strong>
                {': '+item.reason}
              </p>
            )}
          </details>
        }

        <p style={{
          background:'#FFF2D8',
          padding:12,
          borderRadius:5,
        }}>
          Fictional project compensation only.
          Actual earnings, payroll liabilities,
          amounts paid and outstanding balances
          are not established by this report.
        </p>
      </>}
    </>}

    {tab==='Payroll Forecast'&&<>
      <ManagementPayrollForecast6201 api={api}/>

      <details style={{
        border:'1px solid #829DAA',
        borderRadius:6,
        padding:14,
      }}>
        <summary>
          <strong>Manage Expense Estimates</strong>
        </summary>
        <ForecastEstimateManagement6200 api={api}/>
      </details>
    </>}

    {tab==='Process Payroll'&&
      <ManagementProcessPayroll6262
        api={api}
        initialProjectId={initialProjectId}
      />
    }

    {tab==='Weekly Payroll'&&
      <ManagementWeeklyPayroll6248
        data={data}
        loading={loading}
        error={error}
        onRefresh={()=>setRevision(value=>value+1)}
        operationalRegister={weeklyRegister}
      />
    }
  </section>;
}
