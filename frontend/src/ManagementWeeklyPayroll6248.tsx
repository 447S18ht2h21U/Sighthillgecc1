import {ProcessingBanner6279} from './ProcessingBanner6279';
import {useState} from 'react';

import type {ReactNode} from 'react';

import './ManagementWeeklyPayroll6248.css';

type CompensationRow={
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

type SourceReport={
  report_scope:string;
  development_only:boolean;
  approved_project_count:number;
  projects:ProjectRow[];
  employee_rows:CompensationRow[];
  contractor_rows:CompensationRow[];
  employee_total:string;
  contractor_total:string;
  combined_total:string;
  actual_payroll_payable:null;
  actual_contractor_payable:null;
  actual_cash_paid:null;
  payroll_authorized:boolean;
  employee_liability_created:boolean;
  contractor_liability_created:boolean;
  financial_posting_authorized:boolean;
  payment_release_authorized:boolean;
  operational_payability_established:boolean;
  review_required:{
    project_id:string;
    project_code:string;
    reason:string;
  }[];
};

type DatedRow=CompensationRow&{
  approvalDate:string;
  approvedBy:string;
  preparedBy:string;
};

type Recipient={
  key:string;
  name:string;
  weekly:bigint;
  ytd:bigint;
  rows:DatedRow[];
};

function cents(value:string):bigint{

  if(
    typeof value!=='string'||
    !/^\d{1,14}\.\d{2}$/.test(value)
  ){

    throw new Error(
      'Compensation amount requires review.'
    );
  }

  return BigInt(value.replace('.',''));
}

function money(value:bigint):string{

  return '$'+
    (value/100n).toLocaleString('en-US')+
    '.'+
    String(value%100n).padStart(2,'0');
}

function easternDate(value:Date):string{

  if(Number.isNaN(value.getTime())){

    throw new Error(
      'Invalid compensation approval date.'
    );
  }

  const parts=new Intl.DateTimeFormat(
    'en-US',
    {
      timeZone:'America/New_York',
      year:'numeric',
      month:'2-digit',
      day:'2-digit',
    }
  ).formatToParts(value);

  const get=(key:string)=>
    parts.find(row=>row.type===key)?.value||'';

  return `${get('year')}-${get('month')}-${get('day')}`;
}

function parseDate(value:string):Date{

  if(!/^\d{4}-\d{2}-\d{2}$/.test(value)){

    throw new Error(
      'Select a valid calendar date.'
    );
  }

  const result=new Date(
    value+'T12:00:00Z'
  );

  if(
    Number.isNaN(result.getTime())||
    result.toISOString().slice(0,10)!==value
  ){

    throw new Error(
      'Select a valid calendar date.'
    );
  }

  return result;
}

function shiftDate(value:string,days:number):string{

  const date=parseDate(value);

  date.setUTCDate(
    date.getUTCDate()+days
  );

  return date.toISOString().slice(0,10);
}

function sunday(value:string):string{

  const date=parseDate(value);

  return shiftDate(
    value,
    (7-date.getUTCDay())%7,
  );
}

function dateLabel(value:string):string{

  return new Intl.DateTimeFormat(
    'en-US',
    {
      timeZone:'UTC',
      month:'short',
      day:'numeric',
      year:'numeric',
    }
  ).format(parseDate(value));
}

function validateSource(report:SourceReport){

  if(
    report.report_scope!==
      'DESIGNATED_FICTIONAL_PROJECT_ONLY'||
    report.development_only!==true||
    report.payroll_authorized!==false||
    report.employee_liability_created!==false||
    report.contractor_liability_created!==false||
    report.financial_posting_authorized!==false||
    report.payment_release_authorized!==false||
    report.operational_payability_established!==false||
    report.actual_payroll_payable!==null||
    report.actual_contractor_payable!==null||
    report.actual_cash_paid!==null||
    !Array.isArray(report.projects)||
    !Array.isArray(report.employee_rows)||
    !Array.isArray(report.contractor_rows)||
    !Array.isArray(report.review_required)
  ){

    throw new Error(
      'Weekly payroll reporting safeguards require review.'
    );
  }

  const approvals=new Map<string,ProjectRow>();

  const today=easternDate(new Date());

  for(const project of report.projects){

    if(project.state!=='APPROVED_FICTIONAL'){
      continue;
    }

    if(
      !project.approval_id||
      !project.approved_at||
      !project.approved_by_role||
      !['CEO','COMPTROLLER'].includes(
        project.prepared_by_role
      )||
      !['CEO','COMPTROLLER'].includes(
        project.approved_by_role
      )||
      project.prepared_by_role===
        project.approved_by_role||
      approvals.has(project.approval_id)
    ){

      throw new Error(
        'Independent compensation approval requires review.'
      );
    }

    if(
      easternDate(
        new Date(project.approved_at)
      )>today
    ){

      throw new Error(
        'A compensation approval date is in the future.'
      );
    }

    approvals.set(
      project.approval_id,
      project,
    );
  }

  if(
    approvals.size!==report.approved_project_count
  ){

    throw new Error(
      'Approved compensation project count differs.'
    );
  }

  const unique=new Set<string>();

  function attach(
    rows:CompensationRow[],
    category:string,
  ):DatedRow[]{

    return rows.map(row=>{

      const project=approvals.get(
        row.approval_id
      );

      if(
        !project||
        row.project_id!==project.project_id||
        row.project_code!==project.project_code||
        row.development_only!==true||
        row.payable!==false||
        !row.identity_id||
        !row.recipient_name||
        cents(row.amount)<0n
      ){

        throw new Error(
          'Approved compensation source requires review.'
        );
      }

      const key=[
        category,
        row.approval_id,
        row.identity_type,
        row.identity_id,
      ].join(':');

      if(unique.has(key)){

        throw new Error(
          'Duplicate compensation source requires review.'
        );
      }

      unique.add(key);

      return {
        ...row,
        approvalDate:easternDate(
          new Date(project.approved_at!)
        ),
        approvedBy:project.approved_by_role!,
        preparedBy:project.prepared_by_role,
      };
    });
  }

  const employees=attach(
    report.employee_rows,
    'EMPLOYEE',
  );

  const contractors=attach(
    report.contractor_rows,
    'CONTRACTOR',
  );

  const sum=(rows:DatedRow[])=>
    rows.reduce(
      (total,row)=>total+cents(row.amount),
      0n,
    );

  if(
    sum(employees)!==cents(report.employee_total)||
    sum(contractors)!==cents(report.contractor_total)||
    sum(employees)+sum(contractors)!==
      cents(report.combined_total)
  ){

    throw new Error(
      'Approved payroll source totals do not reconcile.'
    );
  }

  for(const [id,project] of approvals){

    const employee=sum(
      employees.filter(row=>row.approval_id===id)
    );

    const contractor=sum(
      contractors.filter(row=>row.approval_id===id)
    );

    if(
      employee!==cents(project.employee_total)||
      contractor!==cents(project.contractor_total)||
      employee+contractor!==cents(project.combined_total)
    ){

      throw new Error(
        'Individual project compensation totals differ.'
      );
    }
  }

  return {
    employees,
    contractors,
  };
}

function recipientSchedule(
  rows:DatedRow[],
  start:string,
  end:string,
  ytdStart:string,
  cutoff:string,
):Recipient[]{

  const result=new Map<string,Recipient>();

  for(const row of rows){

    const inWeek=(
      row.approvalDate>=start&&
      row.approvalDate<=cutoff
    );

    const inYear=(
      row.approvalDate>=ytdStart&&
      row.approvalDate<=cutoff
    );

    if(!inWeek&&!inYear)continue;

    const key=
      row.identity_type+':'+row.identity_id;

    let recipient=result.get(key);

    if(!recipient){

      recipient={
        key,
        name:row.recipient_name,
        weekly:0n,
        ytd:0n,
        rows:[],
      };

      result.set(key,recipient);
    }

    if(inWeek){

      recipient.weekly+=cents(row.amount);
      recipient.rows.push(row);
    }

    if(inYear){

      recipient.ytd+=cents(row.amount);
    }
  }

  return Array.from(
    result.values()
  ).sort((a,b)=>
    a.name.localeCompare(b.name)
  );
}

function totals(rows:Recipient[]){

  return rows.reduce(
    (result,row)=>({
      weekly:result.weekly+row.weekly,
      ytd:result.ytd+row.ytd,
    }),
    {
      weekly:0n,
      ytd:0n,
    }
  );
}

function Schedule({
  title,
  rows,
}:{
  title:string;
  rows:Recipient[];
}){

  const total=totals(rows);

  return <section className="vwp-section">

    <h3>{title}</h3>

    <div className="vwp-table-wrap">

      <table className="vwp-table">

        <thead>
          <tr>
            <th scope="col">Recipient</th>
            <th scope="col">Projects this week</th>
            <th scope="col">Approved this week</th>
            <th scope="col">Approved year to date</th>
          </tr>
        </thead>

        <tbody>

          {rows.map(row=>

            <tr key={row.key}>

              <th scope="row">

                {row.name}

                {row.rows.length>0&&
                  <details className="vwp-project-details">

                    <summary>View projects and approvals</summary>

                    {row.rows.map(project=>

                      <div
                        key={
                          project.approval_id+':'+
                          project.identity_id
                        }
                        className="vwp-project">

                        <strong>{project.project_code}</strong>

                        <p>
                          Approved compensation:
                          {' '}{money(cents(project.amount))}
                        </p>

                        <p>
                          Approval date:
                          {' '}{dateLabel(project.approvalDate)}
                        </p>

                        <p>Prepared by: {project.preparedBy}</p>

                        <p>
                          Independently approved by:
                          {' '}{project.approvedBy}
                        </p>

                        <p className="vwp-reference">
                          Approval ID: {project.approval_id}
                        </p>

                      </div>
                    )}

                  </details>
                }

              </th>

              <td>{
                new Set(
                  row.rows.map(
                    item=>item.project_id
                  )
                ).size
              }</td>

              <td>{money(row.weekly)}</td>

              <td>{money(row.ytd)}</td>

            </tr>
          )}

          {rows.length===0&&

            <tr>
              <td colSpan={4}>
                No approved fictional compensation
                records in this reporting selection.
              </td>
            </tr>
          }

        </tbody>

        <tfoot>

          <tr>
            <th scope="row" colSpan={2}>Subtotal</th>
            <td>{money(total.weekly)}</td>
            <td>{money(total.ytd)}</td>
          </tr>

        </tfoot>

      </table>

    </div>

  </section>;
}

export function ManagementWeeklyPayroll6248({
  data,
  loading,
  error,
  onRefresh,
  operationalRegister,
}:{
  data:SourceReport|null;
  loading:boolean;
  error:string;
  onRefresh:()=>void;
  operationalRegister?:ReactNode;
}){

  const today=easternDate(new Date());

  const currentWeek=sunday(today);

  const [weekEnd,setWeekEnd]=useState(
    ()=>currentWeek
  );

  const [dateError,setDateError]=useState('');

  const [printError,setPrintError]=useState('');

  const weekStart=shiftDate(weekEnd,-6);

  const cutoff=weekEnd>today?today:weekEnd;

  const ytdStart=cutoff.slice(0,4)+'-01-01';

  let validated:ReturnType<
    typeof validateSource
  >|null=null;

  let sourceError='';

  if(data){

    try{

      validated=validateSource(data);

    }catch(reason){

      sourceError=reason instanceof Error
        ?reason.message
        :'Compensation evidence requires review.';
    }
  }

  const employees=validated
    ?recipientSchedule(
      validated.employees,
      weekStart,
      weekEnd,
      ytdStart,
      cutoff,
    )
    :[];

  const contractors=validated
    ?recipientSchedule(
      validated.contractors,
      weekStart,
      weekEnd,
      ytdStart,
      cutoff,
    )
    :[];

  const employee=totals(employees);

  const contractor=totals(contractors);

  function chooseWeek(value:string){

    try{

      const ending=sunday(value);

      if(ending>currentWeek){

        throw new Error(
          'Future payroll weeks belong in Payroll Forecast.'
        );
      }

      setWeekEnd(ending);
      setDateError('');
      setPrintError('');

    }catch(reason){

      setDateError(
        reason instanceof Error
          ?reason.message
          :'Select a valid payroll week.'
      );
    }
  }

  function printReport(){

    if(!validated)return;

    setPrintError('');

    const report=document.getElementById(
      'weekly-payroll-document-6248'
    );

    if(!report){

      setPrintError(
        'Weekly payroll report is not available.'
      );

      return;
    }

    const printWindow=window.open(
      '',
      '_blank',
      'width=1100,height=800',
    );

    if(!printWindow){

      setPrintError(
        'Allow pop-ups for VERIDIAN to print this report.'
      );

      return;
    }

    try{

      printWindow.opener=null;

      const doc=printWindow.document;

      doc.title=
        'GECC Weekly Payroll Review - '+weekEnd;

      const style=doc.createElement('style');

      style.textContent=`
        @page {
          size: letter portrait;
          margin: 0.45in;
        }

        * {
          box-sizing: border-box;
        }

        body {
          font: 9pt Arial,sans-serif;
          color: #142B3B;
          margin: 0;
          line-height: 1.25;
        }

        h2 {
          font-size: 15pt;
          margin: 4px 0;
        }

        h3 {
          font-size: 10pt;
          margin: 0 0 5px;
          break-after: avoid;
        }

        p {
          margin: 3px 0;
        }

        .vwp-brand {
          font-size: 22pt;
          color: #142B3B;
          font-weight: bold;
          line-height: 1.2;
          margin-bottom: 5px;
        }

        .vwp-document-heading {
          text-align: center;
          padding: 0 0 6px;
          border-bottom: 1px solid #142B3B;
          margin-bottom: 7px;
        }

        .vwp-notice {
          border: 1px solid #A12626;
          padding: 6px;
          margin: 7px 0;
          font-size: 8pt;
        }

        .vwp-totals {
          display: grid;
          grid-template-columns: repeat(4,1fr);
          gap: 5px;
          margin: 8px 0 10px;
        }

        .vwp-totals > div {
          border: 1px solid #D7E3E7;
          padding: 6px;
        }

        .vwp-totals span,
        .vwp-totals strong {
          display: block;
        }

        .vwp-totals span {
          font-size: 8pt;
        }

        .vwp-totals strong {
          font-size: 12pt;
          margin-top: 3px;
        }

        table {
          width: 100%;
          border-collapse: collapse;
          font-size: 9pt;
        }

        th,td {
          padding: 4px 5px;
          border-bottom: 1px solid #D7E3E7;
          text-align: left;
          vertical-align: top;
        }

        td,th:not(:first-child) {
          text-align: right;
          font-variant-numeric: tabular-nums;
        }

        thead {
          display: table-header-group;
          background: #F7F8F5;
        }

        tfoot {
          font-weight: bold;
        }

        tr {
          break-inside: avoid;
        }

        .vwp-section {
          margin: 10px 0;
        }

        .vwp-muted {
          font-size: 8pt;
        }

        .vwp-document-footer {
          font-size: 7.5pt;
          text-align: center;
          border-top: 1px solid #D7E3E7;
          margin-top: 8px;
          padding-top: 5px;
        }

        .vwp-document-footer p {
          margin: 2px 0;
        }
      `;

      doc.head.appendChild(style);

      const copy=doc.importNode(report,true);

      // Routine management printing excludes expanded
      // project and approval evidence. Browser evidence
      // remains available without modification.
      copy.querySelectorAll('details').forEach(
        item=>item.remove()
      );

      const sections=Array.from(
        copy.querySelectorAll('section')
      );

      for(const section of sections){

        const heading=section.querySelector('h3');

        if(
          heading?.textContent?.trim()===
          'Weekly Compensation Summary'
        ){

          // The summary duplicates the recipient schedules
          // and combined totals already printed above.
          section.remove();
        }
      }

      doc.body.replaceChildren(copy);

      printWindow.focus();

      printWindow.print();

    }catch(reason){

      printWindow.close();

      setPrintError(
        reason instanceof Error
          ?reason.message
          :'Unable to print the payroll report.'
      );
    }
  }

  return <section className="vwp-workspace">

    <h2>Weekly Payroll Report</h2>

    <div className="vwp-controls">

      <button type="button"
        className="quiet"
        onClick={()=>chooseWeek(
          shiftDate(weekEnd,-7)
        )}>
        Previous week
      </button>

      <label>

        Week ending (Sunday)

        <input
          type="date"
          value={weekEnd}
          max={currentWeek}
          onChange={event=>
            chooseWeek(event.target.value)
          }/>

      </label>

      <button type="button"
        className="quiet"
        disabled={weekEnd>=currentWeek}
        onClick={()=>chooseWeek(
          shiftDate(weekEnd,7)
        )}>
        Next week
      </button>

      <button type="button"
        className="quiet"
        onClick={()=>chooseWeek(today)}>
        This week
      </button>

      <button type="button"
        disabled={loading}
        onClick={onRefresh}>
        Refresh payroll report
      </button>

      <button type="button"
        disabled={!validated||loading}
        onClick={printReport}>
        Print / Save as PDF
      </button>

    </div>

    {dateError&&
      <p role="alert" className="vwp-error">
        {dateError}
      </p>
    }

    {printError&&
      <p role="alert" className="vwp-error">
        {printError}
      </p>
    }

    {loading &&
      <ProcessingBanner6279
        title="Preparing your weekly payroll report..."
        detail="VERIDIAN is gathering approved compensation and payroll records."
      />
    }

    {(error||sourceError)&&

      <div role="alert" className="vwp-error">

        <strong>Weekly compensation requires review.</strong>

        <p>{error||sourceError}</p>

      </div>

    }

    {validated&&!loading&&!error&&

      <article id="weekly-payroll-document-6248">

        <header className="vwp-document-heading">

          <div className="vwp-brand">
            Green Energy Contracting Corporation
          </div>

          <h2>Weekly Payroll Report by VERIDIAN</h2>

          <p className="vwp-week">

            {dateLabel(weekStart)}
            {' through '}
            {dateLabel(weekEnd)}

          </p>

          <p>
            Report includes approvals through
            {' '}{dateLabel(cutoff)}.
          </p>

        </header>

        <div className="vwp-notice">

          <strong>
            Fictional development compensation -
            not authorized payroll
          </strong>

          <p>
            Amounts are assigned to reporting weeks using
            the independent compensation approval date.
            They are not actual payroll earnings or payments.
          </p>

        </div>

        <div className="vwp-totals">

          <div>

            <span>Employee compensation</span>

            <strong>{money(employee.weekly)}</strong>

          </div>

          <div>

            <span>Independent contractor compensation</span>

            <strong>{money(contractor.weekly)}</strong>

          </div>

          <div>

            <span>Total approved this week</span>

            <strong>
              {money(employee.weekly+contractor.weekly)}
            </strong>

          </div>

          <div>

            <span>Total approved year to date</span>

            <strong>
              {money(employee.ytd+contractor.ytd)}
            </strong>

          </div>

        </div>

        <Schedule
          title="Employee Compensation"
          rows={employees}
        />

        <p className="vwp-muted">

          The included employee records contain approved
          fictional project compensation. Salary, hourly
          wages, overtime, deductions and payroll taxes
          are not established by these records.

        </p>

        <Schedule
          title="Independent Contractor Compensation"
          rows={contractors}
        />

        <section className="vwp-section">

          <h3>Weekly Compensation Summary</h3>

          <table className="vwp-table">

            <thead>

              <tr>
                <th scope="col">Category</th>
                <th scope="col">This week</th>
                <th scope="col">Year to date</th>
              </tr>

            </thead>

            <tbody>

              <tr>

                <th scope="row">
                  Employee compensation
                </th>

                <td>{money(employee.weekly)}</td>

                <td>{money(employee.ytd)}</td>

              </tr>

              <tr>

                <th scope="row">
                  Independent contractor compensation
                </th>

                <td>{money(contractor.weekly)}</td>

                <td>{money(contractor.ytd)}</td>

              </tr>

            </tbody>

            <tfoot>

              <tr>

                <th scope="row">
                  Total approved fictional compensation
                </th>

                <td>{
                  money(employee.weekly+contractor.weekly)
                }</td>

                <td>{
                  money(employee.ytd+contractor.ytd)
                }</td>

              </tr>

            </tfoot>

          </table>

          <p className="vwp-muted">

            Year-to-date amounts include retained approved
            fictional project compensation from
            {' '}{dateLabel(ytdStart)}{' through '}
            {dateLabel(cutoff)}.
            Complete company payroll history is not established.

          </p>

        </section>

        <section className="vwp-section">

          <h3>Actual Payroll and Payment Status</h3>

          <table className="vwp-table">

            <tbody>

              {[
                'Actual employee earnings',
                'Actual contractor earnings',
                'Actual employee payroll payable',
                'Actual contractor compensation payable',
                'Actual payments made',
                'Actual outstanding payroll',
                'Actual upcoming payroll cash requirements',
              ].map(label=>

                <tr key={label}>

                  <th scope="row">{label}</th>

                  <td>Not established</td>

                </tr>
              )}

            </tbody>

          </table>

          <p>

            Approved fictional compensation is not
            authority to issue payroll or contractor payments.

          </p>

        </section>

        {data&&data.review_required.length>0&&

          <section className="vwp-section">

            <h3>Compensation Sources Requiring Review</h3>

            {data.review_required.map(
              (item,index)=>

                <div key={item.project_id+':'+index}>

                  <strong>{item.project_code}</strong>

                  <p>{item.reason}</p>

                </div>
            )}

          </section>

        }

        <footer className="vwp-document-footer">

          <p>
            Internal review only. Fictional development
            records are not an authorized payroll register.
          </p>

          <p>
            Copyright 2026 Sighthill Associates, Inc.
            {' | '}
            Development by PA -
            VERIDIAN Code Wrangler.
            Powered by ChatGPT.
          </p>

        </footer>

      </article>

    }

    {operationalRegister&&

      <details className="vwp-operational">

        <summary>
          <strong>View recorded payroll obligations</strong>
        </summary>

        <p className="vwp-muted">
          Existing operational register.
          Separate from the fictional compensation report above.
          Its recorded obligations are not filtered by the
          fictional report's selected week.
        </p>

        {operationalRegister}

      </details>

    }

  </section>;
}
