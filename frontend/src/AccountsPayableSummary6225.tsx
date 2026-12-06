import {useEffect,useState} from 'react';

type API=<T>(
  path:string,method?:string,data?:unknown
)=>Promise<T>;

type Amount=string|null;

type Approval={
  kind:string;
  invoice_id:string;
  invoice_number:string;
  distributor_name:string;
  record_id:string;
  amount:string;
  label:string;
  approval_available:boolean;
};

type Invoice={
  invoice_id:string;
  invoice_number:string;
  distributor_name:string;
  invoice_date:string;
  invoice_total:string;
  payment_due_date:string|null;
  payment_terms:string|null;
  status:string;
  approved_fictional_obligation:Amount;
  confirmed_fictional_settlements:Amount;
  fictional_outstanding_balance:Amount;
  aging_bucket:string|null;
  days_past_due:number|null;
  review_message:string|null;
};

type Report={
  report_scope:string;
  report_date:string;
  actor_role:string;
  invoice_count:number;
  approved_obligation_count:number;
  unrecognized_invoice_count:number;
  awaiting_obligation_approval_count:number;
  review_required_count:number;
  coverage_complete:boolean;
  totals_available:boolean;
  recorded_invoice_total:Amount;
  fictional_totals:Record<string,Amount>;
  aging:Record<string,Amount>;
  pending_approval_count:number;
  awaiting_other_reviewer_count:number;
  pending_approvals:Approval[];
  awaiting_other_reviewer:Approval[];
  approval_inventory_complete:boolean;
  invoices:Invoice[];
  review_required:{
    invoice_id:string;
    invoice_number:string;
    reason:string;
  }[];
  actual_vendor_liabilities:null;
  actual_outstanding_vendor_balance:null;
  actual_vendor_payments:null;
  development_only:boolean;
  operational_vendor_liability_created:boolean;
  vendor_payment_authorized:boolean;
  payment_release_authorized:boolean;
  financial_posting_authorized:boolean;
  bank_settlement_verified:boolean;
};

const agingKeys=[
  ['CURRENT','Current - not past due'],
  ['PAST_DUE_1_30','1-30 days past due'],
  ['PAST_DUE_31_60','31-60 days past due'],
  ['PAST_DUE_61_90','61-90 days past due'],
  ['PAST_DUE_OVER_90','Over 90 days past due'],
];

const statusLabels:Record<string,string>={
  OBLIGATION_NOT_ESTABLISHED:'Financial review needed',
  AWAITING_OBLIGATION_APPROVAL:'Awaiting obligation approval',
  FINANCIAL_REVIEW_REQUIRED:'Requires review',
  SETTLED_FICTIONAL:'Settled - fictional',
  PAST_DUE_FICTIONAL:'Past due - fictional',
  OUTSTANDING_FICTIONAL:'Outstanding - fictional',
};

function cents(value:Amount){

  if(
    value===null||
    !/^[0-9]+[.][0-9]{2}$/.test(value)
  ){
    throw new Error('Financial amount requires review.');
  }

  const [whole,fraction]=value.split('.');

  const result=Number(whole)*100+Number(fraction);

  if(!Number.isSafeInteger(result)){
    throw new Error('Financial amount exceeds supported range.');
  }

  return result;
}

function money(value:Amount|undefined){

  if(value===null||value===undefined){
    return 'Not established';
  }

  return (cents(value)/100).toLocaleString('en-US',{
    style:'currency',
    currency:'USD',
  });
}

function dateLabel(value:string|null){

  if(!value)return 'Not established';

  const parts=value.split('-');

  return parts.length===3
    ?parts[1]+'/'+parts[2]+'/'+parts[0]
    :value;
}

function validate(report:Report){

  if(
    report.report_scope!==
      'COMPANY_WIDE_FICTIONAL_ACCOUNTS_PAYABLE'||
    report.development_only!==true||
    report.operational_vendor_liability_created!==false||
    report.vendor_payment_authorized!==false||
    report.payment_release_authorized!==false||
    report.financial_posting_authorized!==false||
    report.bank_settlement_verified!==false||
    report.actual_vendor_liabilities!==null||
    report.actual_outstanding_vendor_balance!==null||
    report.actual_vendor_payments!==null||
    !['CEO','COMPTROLLER'].includes(report.actor_role)||
    !Array.isArray(report.invoices)||
    !Array.isArray(report.pending_approvals)||
    !Array.isArray(report.awaiting_other_reviewer)||
    !Array.isArray(report.review_required)||
    report.pending_approval_count!==
      report.pending_approvals.length||
    report.awaiting_other_reviewer_count!==
      report.awaiting_other_reviewer.length||
    report.review_required_count!==report.review_required.length
  ){
    throw new Error('Accounts Payable report requires review.');
  }

  if(
    report.pending_approvals.some(
      row=>row.approval_available!==true
    )||
    report.awaiting_other_reviewer.some(
      row=>row.approval_available!==false
    )
  ){
    throw new Error('Approval reviewer scope differs.');
  }

  const ids=new Set<string>();

  let obligationTotal=0;
  let settlementTotal=0;
  let outstandingTotal=0;
  let approvedCount=0;

  for(const row of report.invoices){

    if(ids.has(row.invoice_id)){
      throw new Error('Duplicate distributor invoice.');
    }

    ids.add(row.invoice_id);

    if(row.approved_fictional_obligation!==null){

      const amount=cents(row.approved_fictional_obligation);
      const settled=cents(row.confirmed_fictional_settlements);
      const outstanding=cents(row.fictional_outstanding_balance);

      if(amount-settled!==outstanding){
        throw new Error('Vendor invoice balance differs.');
      }

      obligationTotal+=amount;
      settlementTotal+=settled;
      outstandingTotal+=outstanding;
      approvedCount++;
    }
  }

  if(approvedCount!==report.approved_obligation_count){
    throw new Error('Approved obligation count differs.');
  }

  if(report.totals_available){

    const totals=report.fictional_totals;

    const agingTotal=agingKeys.reduce(
      (sum,[key])=>sum+cents(report.aging[key]),
      0
    );

    if(
      cents(totals.approved_obligations)!==obligationTotal||
      cents(totals.confirmed_settlements)!==settlementTotal||
      cents(totals.outstanding_balance)!==outstandingTotal||
      agingTotal!==outstandingTotal
    ){
      throw new Error('Company-wide vendor balances differ.');
    }

  }else if(
    Object.values(report.fictional_totals).some(
      value=>value!==null
    )||
    Object.values(report.aging).some(
      value=>value!==null
    )
  ){
    throw new Error('Unestablished financial totals require review.');
  }

  return report;
}

export function AccountsPayableSummary6225({
  api,onInvoice,externalRevision=0,
}:{
  api:API;
  onInvoice:(invoiceId:string)=>void;
  externalRevision?:number;
}){

  const [report,setReport]=useState<Report|null>(null);
  const [loading,setLoading]=useState(true);
  const [error,setError]=useState('');
  const [revision,setRevision]=useState(0);
  const [horizon,setHorizon]=useState('30');
  const [tab,setTab]=useState<
    'balances'|'aging'|'approvals'|'history'
  >('balances');

  useEffect(()=>{

    let active=true;

    setLoading(true);
    setReport(null);
    setError('');

    void api<Report>('accounts-payable-summary/')
      .then(result=>{

        if(active)setReport(validate(result));

      }).catch(reason=>{

        if(active)setError((reason as Error).message);

      }).finally(()=>{

        if(active)setLoading(false);
      });

    return ()=>{active=false;};

  },[api,revision,externalRevision]);

  const totals=report?.fictional_totals;

  const rows=report?.invoices.filter(row=>
    tab==='history'
      ?row.status==='SETTLED_FICTIONAL'
      :row.status!=='SETTLED_FICTIONAL'
  )||[];

  return <section
    className="management-section-6113"
    style={{marginBottom:20}}>

    <div className="management-period-heading-6117A">
      <div>
        <h2>Accounts Payable Summary</h2>
        <p className="muted">
          Fictional acceptance records only.
        </p>
      </div>

      <button type="button" className="quiet"
        disabled={loading}
        onClick={()=>setRevision(value=>value+1)}>
        Refresh Accounts Payable
      </button>
    </div>

    {loading&&<p role="status">
      Checking vendor obligations and payments...
    </p>}

    {error&&<p role="alert" className="error">
      {error}
    </p>}

    {report&&totals&&<>

      <p>As of {dateLabel(report.report_date)}</p>

      <div className="management-summary-6117A">
        {[
          [
            'Approved fictional outstanding balance',
            money(totals.outstanding_balance),
          ],
          [
            'Past due - fictional',
            money(totals.past_due),
          ],
          [
            'Confirmed fictional settlements',
            money(totals.confirmed_settlements),
          ],
          [
            'Approvals requiring your attention',
            report.approval_inventory_complete
              ?String(report.pending_approval_count)
              :report.pending_approval_count+' confirmed - incomplete',
          ],
        ].map(([label,value])=>
          <div key={label}>
            <span>{label}</span>
            <strong>{value}</strong>
          </div>
        )}
      </div>

      {!report.coverage_complete&&<div
        className="management-review-6117A"
        role="status">

        <strong>Accounts Payable coverage is incomplete.</strong>

        <p>
          {report.unrecognized_invoice_count}
          {' '}invoice(s) need financial obligation review.
        </p>

        <p>
          {report.awaiting_obligation_approval_count}
          {' '}obligation(s) await independent approval.
        </p>

        {report.review_required_count>0&&<p>
          {report.review_required_count}
          {' '}financial source record(s) require attention.
        </p>}

        <p>
          Displayed financial amounts include approved
          and reconciled fictional obligations only.
        </p>

      </div>}

      <h3>Upcoming vendor obligations</h3>

      <label>
        Payment due-date period
        <select value={horizon}
          onChange={event=>setHorizon(event.target.value)}>

          {['7','30','60','90'].map(days=>
            <option key={days} value={days}>
              Next {days} days
            </option>
          )}

        </select>
      </label>

      <div className="management-summary-6117A">

        {[
          ['Past due',money(totals.past_due)],
          ['Due today',money(totals.due_today)],
          [
            'Due within '+horizon+' days',
            money(totals['due_next_'+horizon+'_days']),
          ],
        ].map(([label,value])=>
          <div key={label}>
            <span>{label}</span>
            <strong>{value}</strong>
          </div>
        )}

      </div>

      <p className="muted">
        Upcoming obligations are based on invoice due dates.
        They include amounts due today but exclude past-due
        amounts, which are displayed separately.
        These figures are not actual cash disbursements.
      </p>

      <div style={{
        display:'flex',
        gap:8,
        flexWrap:'wrap',
        margin:'18px 0',
      }}>

        {([
          ['balances','Outstanding invoices'],
          ['aging','Accounts Payable aging'],
          ['approvals','Pending approvals'],
          ['history','Settled invoices'],
        ] as const).map(([key,label])=>
          <button key={key} type="button"
            className={tab===key?'':'quiet'}
            aria-pressed={tab===key}
            onClick={()=>setTab(key)}>
            {label}
          </button>
        )}

      </div>

      {tab==='aging'&&<>

        <h3>Accounts Payable aging</h3>

        <table>
          <thead>
            <tr>
              <th scope="col">Age of obligation</th>
              <th scope="col">Fictional outstanding amount</th>
            </tr>
          </thead>

          <tbody>
            {agingKeys.map(([key,label])=>
              <tr key={key}>
                <td>{label}</td>
                <td>{money(report.aging[key])}</td>
              </tr>
            )}
          </tbody>

          <tfoot>
            <tr>
              <th scope="row">Total outstanding</th>
              <td>
                <strong>{money(totals.outstanding_balance)}</strong>
              </td>
            </tr>
          </tfoot>
        </table>

      </>}

      {tab==='approvals'&&<>

        <h3 className="veridian-notification--action-required">
          Action Required - Approvals requiring your attention
        </h3>

        {!report.approval_inventory_complete&&<p role="status">
          Some approval sources require review.
          The displayed approval count may be incomplete.
        </p>}

        {report.pending_approvals.length===0&&<p>
          No independent approvals assigned to you
          in the checked vendor records.
        </p>}

        {report.pending_approvals.map(item=>
          <div key={item.kind+':'+item.record_id}
            style={{
              borderBottom:'1px solid #829DAA',
              padding:'12px 0',
            }}>

            <strong>{item.label}</strong>

            <p>
              {item.distributor_name}
              {' - '+item.invoice_number}
              {' - '+money(item.amount)}
            </p>

            <button type="button"
              onClick={()=>onInvoice(item.invoice_id)}>
              Open invoice for review
            </button>

          </div>
        )}

        <h3 className="veridian-notification--awaiting-others">
          Awaiting Others - Independent reviewer
        </h3>

        <p>
          {report.awaiting_other_reviewer_count}
          {' '}approval(s) require the other management officer.
        </p>

        {report.awaiting_other_reviewer.map(item=>
          <p key={item.kind+':'+item.record_id}>
            {item.label}
            {' - '+item.invoice_number}
            {' - '+money(item.amount)}
          </p>
        )}

      </>}

      {(tab==='balances'||tab==='history')&&<>

        {tab==='history'&&<div
          className="veridian-notification--completed">
          <strong>Completed - Fictional vendor settlements</strong>
          <p>
            These are retained fictional settlement records,
            not actual bank disbursements.
          </p>
        </div>}

        <div className="management-table-6113">
          <table>
            <thead>
              <tr>
                <th scope="col">Distributor and invoice</th>
                <th scope="col">Due date</th>
                <th scope="col">Invoice amount</th>
                <th scope="col">Confirmed fictional settlements</th>
                <th scope="col">Fictional balance</th>
                <th scope="col">Status</th>
                <th scope="col">Action</th>
              </tr>
            </thead>

            <tbody>

              {rows.map(row=>
                <tr key={row.invoice_id}>

                  <td>
                    <strong>{row.distributor_name}</strong>
                    <div>{row.invoice_number}</div>
                  </td>

                  <td>{dateLabel(row.payment_due_date)}</td>
                  <td>{money(row.invoice_total)}</td>
                  <td>{money(row.confirmed_fictional_settlements)}</td>
                  <td>{money(row.fictional_outstanding_balance)}</td>

                  <td>
                    {statusLabels[row.status]||'Requires review'}

                    {row.review_message&&
                      <div className="muted">
                        {row.review_message}
                      </div>
                    }
                  </td>

                  <td>
                    <button type="button" className="quiet"
                      onClick={()=>onInvoice(row.invoice_id)}>
                      Open invoice
                    </button>
                  </td>

                </tr>
              )}

              {rows.length===0&&<tr>
                <td colSpan={7}>No matching vendor records.</td>
              </tr>}

            </tbody>
          </table>
        </div>

      </>}

      {report.review_required.map(item=>
        <p key={item.invoice_id} role="status">
          Invoice {item.invoice_number}: {item.reason}
        </p>
      )}

      <p className="muted">
        Actual vendor liabilities, outstanding balances
        and cash disbursements remain unestablished.
      </p>

    </>}

  </section>;
}
