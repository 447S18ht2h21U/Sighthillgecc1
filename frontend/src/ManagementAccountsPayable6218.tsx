import {InvoiceCorrection8049} from './InvoiceCorrection8049';
import {VendorBalanceReconciliation7945} from './VendorBalanceReconciliation7945';
import { AccountsPayableSummary6225 } from './AccountsPayableSummary6225';
import { VendorObligationReview6221 } from './VendorObligationReview6221';
import {useEffect,useState} from 'react';
import { InvoiceReview, DistributorInvoiceWorkspace6007 } from './DistributorInvoiceWorkspace6007';

type API=<T>(
  path:string,method?:string,data?:unknown
)=>Promise<T>;

type Allocation={
  allocation_id:string;
  project_id:string;
  project_code:string;
  equipment_amount:string;
  materials_amount:string;
  other_amount:string;
  allocated_amount:string;
  current_approved_msr:boolean;
  allocation_verified:boolean;
  original_verification_independent:boolean;
  msr_id:string;
  verification_available:boolean;
  verification_message:string;
  verification_status:string;
};

type Invoice={
  invoice_id:string;
  distributor_name:string;
  invoice_number:string;
  invoice_date:string;
  invoice_total:string;
  currency:string;
  invoice_sha256:string;
  original_document_verified:boolean;
  allocated_total:string;
  verified_allocation_total:string;
  allocations_reconcile:boolean;
  allocations:Allocation[];
  review_messages:string[];
  review_required:boolean;
  payable_status:string;
  payment_due_date:null;
  recognized_payable:null;
  confirmed_vendor_payment:null;
  outstanding_payable:null;
};

type Report={
  report_scope:string;
  development_only:boolean;
  invoice_count:number;
  review_required_count:number;
  inventory_complete:boolean;
  recorded_invoice_total:string|null;
  readable_usd_invoice_subtotal:string;
  recognized_payable_total:null;
  confirmed_vendor_payment_total:null;
  outstanding_payable_total:null;
  vendor_liability_created:boolean;
  vendor_payment_authorized:boolean;
  financial_posting_authorized:boolean;
  payment_release_authorized:boolean;
  settlement_verification_included:boolean;
  invoices:Invoice[];
  unavailable:{
    invoice_id:string;
    invoice_number:string;
    reason:string;
  }[];
};

function cents(value:string):number{

  if(!/^[0-9]+[.][0-9]{2}$/.test(value)){
    throw new Error('Invoice amount requires review.');
  }

  const [whole,fraction]=value.split('.');

  const amount=Number(whole)*100+Number(fraction);

  if(!Number.isSafeInteger(amount)){
    throw new Error('Invoice amount exceeds supported range.');
  }

  return amount;
}

function money(value:string|null){

  if(value===null)return 'Not established';

  try{

    return (cents(value)/100).toLocaleString('en-US',{
      style:'currency',
      currency:'USD',
    });

  }catch{

    return 'Requires review';
  }
}

function dateLabel(value:string|null){

  if(!value)return 'Not established';

  const parts=value.split('-');

  return parts.length===3
    ?parts[1]+'/'+parts[2]+'/'+parts[0]
    :value;
}

function validate(report:Report):Report{

  if(
    report.report_scope!=='DISTRIBUTOR_INVOICE_INVENTORY'||
    report.development_only!==true||
    report.vendor_liability_created!==false||
    report.vendor_payment_authorized!==false||
    report.financial_posting_authorized!==false||
    report.payment_release_authorized!==false||
    report.settlement_verification_included!==false||
    report.recognized_payable_total!==null||
    report.confirmed_vendor_payment_total!==null||
    report.outstanding_payable_total!==null||
    !Array.isArray(report.invoices)||
    !Array.isArray(report.unavailable)
  ){
    throw new Error('Accounts Payable source requires review.');
  }

  const ids=new Set<string>();
  let subtotal=0;
  let reviewCount=report.unavailable.length;

  for(const invoice of report.invoices){

    if(
      !invoice.invoice_id||
      ids.has(invoice.invoice_id)||
      invoice.payable_status!=='NOT_ESTABLISHED'||
      invoice.recognized_payable!==null||
      invoice.outstanding_payable!==null||
      invoice.confirmed_vendor_payment!==null||
      invoice.payment_due_date!==null||
      !Array.isArray(invoice.allocations)||
      !Array.isArray(invoice.review_messages)
    ){
      throw new Error('Invoice identification requires review.');
    }

    ids.add(invoice.invoice_id);

    if(invoice.currency==='USD'){
      subtotal+=cents(invoice.invoice_total);
    }

    if(invoice.review_required)reviewCount++;

    const allocationTotal=invoice.allocations.reduce(
      (sum,item)=>sum+cents(item.allocated_amount),
      0
    );

    if(
      allocationTotal!==cents(invoice.allocated_total)
    ){
      throw new Error('Invoice allocation totals differ.');
    }
  }

  for(const item of report.unavailable){

    if(!item.invoice_id||ids.has(item.invoice_id)){
      throw new Error('Unavailable invoice identification differs.');
    }

    ids.add(item.invoice_id);
  }

  if(
    !Number.isSafeInteger(subtotal)||
    subtotal!==cents(report.readable_usd_invoice_subtotal)||
    report.invoice_count!==ids.size||
    report.review_required_count!==reviewCount||
    (
      report.inventory_complete
      &&(
        report.recorded_invoice_total===null||
        cents(report.recorded_invoice_total)!==subtotal
      )
    )||
    (
      !report.inventory_complete
      &&report.recorded_invoice_total!==null
    )
  ){
    throw new Error('Accounts Payable totals do not reconcile.');
  }

  return report;
}

export function ManagementAccountsPayable6218({
  api,initialInvoiceId='',actorId,actorRole,csrfToken,
}:{
  api:API;
  initialInvoiceId?:string;
  actorId:string;
  actorRole:string;
  csrfToken:string;
}){

  const [uploadOpen,setUploadOpen]=useState(false);

  if(uploadOpen){
    return <section className="management-section-6113">
      <button type="button" className="quiet"
        onClick={()=>setUploadOpen(false)}>
        Back to Accounts Payable
      </button>
      <DistributorInvoiceWorkspace6007
        api={api}
        csrfToken={csrfToken}
        actorId={actorId}
        actorRole={actorRole}
      />
    </section>;
  }

  const projectPrefix='vendor-balances:';

  if(initialInvoiceId.startsWith(projectPrefix)){

    const projectId=initialInvoiceId.slice(
      projectPrefix.length
    );

    if(!/^[a-f0-9]{8}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{12}$/i.test(projectId)){
      return <p role="alert">
        Vendor reconciliation project identification requires review.
      </p>;
    }

    return <VendorBalanceReconciliation7945
      key={projectId}
      api={api}
      projectId={projectId}
    />;
  }

  return <>
    {actorRole==='COMPTROLLER'&&
      <div style={{marginBottom:16}}>
        <button type="button"
          onClick={()=>setUploadOpen(true)}>
          Upload Distributor Invoice
        </button>
      </div>}
    <InvoiceAccountsPayable7945
      api={api}
      initialInvoiceId={initialInvoiceId}
      actorId={actorId}
      actorRole={actorRole}
      csrfToken={csrfToken}
    />
  </>;
}


function InvoiceAccountsPayable7945({
  api,initialInvoiceId='',actorId,actorRole,csrfToken,
}:{
  api:API;
  initialInvoiceId?:string;
  actorId:string;
  actorRole:string;
  csrfToken:string;
}){

  const [report,setReport]=useState<Report|null>(null);
  const [loading,setLoading]=useState(true);
  const [error,setError]=useState('');
  const [revision,setRevision]=useState(0);
  const [summaryRevision,setSummaryRevision]=useState(0);
  const [selectedId,setSelectedId]=useState(initialInvoiceId);
  const [evidenceOpen,setEvidenceOpen]=useState(false);
  const needsEvidence=Boolean(selectedId)||evidenceOpen;
  const [filter,setFilter]=useState('');
  const [reviewingAllocation,setReviewingAllocation]=useState('');
  const [verificationBusy,setVerificationBusy]=useState(false);
  const [verificationMessage,setVerificationMessage]=useState('');

  useEffect(()=>{

    if(!needsEvidence)return;

    let active=true;

    setLoading(true);
    setReport(null);
    setError('');

    void api<Report>('accounts-payable/')
      .then(result=>{

        if(active)setReport(validate(result));
      })
      .catch(reason=>{

        if(active)setError((reason as Error).message);
      })
      .finally(()=>{

        if(active)setLoading(false);
      });

    return ()=>{active=false;};

  },[api,revision,needsEvidence]);

  const rows=report?.invoices.filter(invoice=>
    [
      invoice.distributor_name,
      invoice.invoice_number,
      ...invoice.allocations.map(row=>row.project_code),
    ].join(' ').toLowerCase().includes(
      filter.trim().toLowerCase()
    )
  )||[];

  const selected=rows.find(
    invoice=>invoice.invoice_id===selectedId
  );

  useEffect(()=>{

    if(!selectedId||!selected)return;

    const frame=requestAnimationFrame(()=>{

      document.getElementById(
        'vendor-invoice-details-6225'
      )?.scrollIntoView({
        behavior:'smooth',
        block:'start',
      });

    });

    return ()=>cancelAnimationFrame(frame);

  },[selectedId,selected?.invoice_id]);

  return <section className="management-section-6113">

    {!needsEvidence&&
      <AccountsPayableSummary6225
        api={api}
        externalRevision={revision+summaryRevision}
        onInvoice={invoiceId=>{
          setFilter('');
          setSelectedId(invoiceId);
        }}
      />}

    {!needsEvidence&&
      <button type="button"
        onClick={()=>setEvidenceOpen(true)}>
        Search Distributor Invoices
      </button>}

    {needsEvidence&&
      <button type="button"
        className="quiet"
        onClick={()=>{
          setEvidenceOpen(false);
          setSelectedId('');
          setFilter('');
          setReport(null);
          setError('');
        }}>
        Back to Accounts Payable Summary
      </button>}

    {needsEvidence&&<>

    <div className="management-period-heading-6117A">
      <div>
        <h2>Distributor invoices</h2>
        <p>
          Review company purchase invoices and their project allocations.
        </p>
      </div>

      <button type="button" className="quiet"
        disabled={loading}
        onClick={()=>setRevision(value=>value+1)}>
        Refresh invoices
      </button>
    </div>

    <p className="muted">
      Fictional development records.
      An invoice is not proof of an unpaid balance
      or a completed vendor payment.
    </p>

    {loading&&<p role="status">
      Loading distributor invoices...
    </p>}

    {error&&<div role="alert" className="error">
      <strong>Invoice information unavailable.</strong>
      <p>{error}</p>
      <p>Next: Refresh invoices.</p>
    </div>}

    {report&&<>

      <div className="management-summary-6117A">

        {[
          ['Recorded invoice value',money(report.recorded_invoice_total)],
          ['Outstanding vendor balances',money(report.outstanding_payable_total)],
          ['Confirmed vendor payments',money(report.confirmed_vendor_payment_total)],
          ['Invoices requiring review',String(report.review_required_count)],
        ].map(([label,value])=>
          <div key={label}>
            <span>{label}</span>
            <strong>{value}</strong>
          </div>
        )}

      </div>

      {!report.inventory_complete&&
        <div role="status" className="management-review-6117A">
          <strong>Invoice inventory is incomplete.</strong>
          <p>
            Readable USD invoice subtotal:
            {' '}{money(report.readable_usd_invoice_subtotal)}
          </p>
        </div>
      }

      <p>
        {report.invoice_count} distributor invoice(s) recorded.
        Each original invoice is counted only once.
      </p>

      <label>
        Search distributor, invoice number or project

        <input
          value={filter}
          onChange={event=>setFilter(event.target.value)}
          placeholder="Search invoices"
        />
      </label>

      {evidenceOpen&&<div className="management-table-6113">

        <table>
          <thead>
            <tr>
              <th scope="col">Distributor and invoice</th>
              <th scope="col">Invoice date</th>
              <th scope="col">Invoice amount</th>
              <th scope="col">Review status</th>
              <th scope="col">Action</th>
            </tr>
          </thead>

          <tbody>
            {rows.map(invoice=>
              <tr key={invoice.invoice_id}>
                <td>
                  <strong>{invoice.distributor_name}</strong>
                  <div>{invoice.invoice_number}</div>
                </td>

                <td>{dateLabel(invoice.invoice_date)}</td>

                <td>
                  {invoice.currency==='USD'
                    ?money(invoice.invoice_total)
                    :invoice.currency+' '+invoice.invoice_total}
                </td>

                <td>
                  {invoice.review_required
                    ?'Requires review'
                    :'Invoice evidence checked'}
                </td>

                <td>
                  <button type="button" className="quiet"
                    aria-expanded={
                      selectedId===invoice.invoice_id
                    }
                    onClick={()=>setSelectedId(
                      selectedId===invoice.invoice_id
                        ?'':invoice.invoice_id
                    )}>
                    {selectedId===invoice.invoice_id
                      ?'Close invoice details'
                      :'View invoice details'}
                  </button>
                </td>
              </tr>
            )}

            {rows.length===0&&
              <tr>
                <td colSpan={5}>No matching invoices.</td>
              </tr>
            }
          </tbody>
        </table>

      </div>}

      {selected&&<section
        id="vendor-invoice-details-6225"
        className="management-section-6113"
        style={{marginTop:18}}>

        <h3>{selected.distributor_name}</h3>

        <strong>Invoice {selected.invoice_number}</strong>

        <p>Invoice date: {dateLabel(selected.invoice_date)}</p>

        <p>
          Invoice amount:
          {' '}{money(selected.invoice_total)}
        </p>

        <p>
          Original document:
          {' '}{selected.original_document_verified
            ?'Integrity checked'
            :'Requires review'}
        </p>

        <p>
          Payment due date:
          {' '}{dateLabel(selected.payment_due_date)}
        </p>

        <p>
          Outstanding vendor balance:
          {' '}{money(selected.outstanding_payable)}
        </p>

        <InvoiceCorrection8049
          key={selected.invoice_id}
          api={api}
          invoiceId={selected.invoice_id}
          actorRole={actorRole}
          onChanged={()=>setRevision(value=>value+1)}
        />

        <h3>Project allocations</h3>

        <div className="management-table-6113">
          <table>
            <thead>
              <tr>
                <th scope="col">Project</th>
                <th scope="col">Equipment</th>
                <th scope="col">Materials</th>
                <th scope="col">Other</th>
                <th scope="col">Total</th>
              </tr>
            </thead>

            <tbody>
              {selected.allocations.map(row=>
                <tr key={row.allocation_id}>
                  <td>
                    <strong>{row.project_code}</strong>
                    <div>
                      {row.allocation_verified
                        ?'Allocation verified'
                        :'Requires review'}
                    </div>
                    {row.allocation_verified&&
                      !row.original_verification_independent&&
                      <small>
                        Original review was not independent.
                      </small>}
                    {!row.allocation_verified&&
                      <small>{row.verification_message}</small>}
                  </td>

                  <td>{money(row.equipment_amount)}</td>
                  <td>{money(row.materials_amount)}</td>
                  <td>{money(row.other_amount)}</td>
                  <td>{money(row.allocated_amount)}</td>
                </tr>
              )}
            </tbody>
          </table>
        </div>

        <p>
          Total project allocations:
          {' '}<strong>{money(selected.allocated_total)}</strong>
        </p>

        <p>
          {selected.allocations_reconcile
            ?'Project allocations reconcile to the invoice.'
            :'Project allocations do not reconcile to the invoice.'}
        </p>

        {selected.review_messages.length>0&&
          <div className="management-review-6117A">
            <strong>Items requiring review</strong>
            <ul>
              {selected.review_messages.map(message=>
                <li key={message}>{message}</li>
              )}
            </ul>
          </div>
        }

        {verificationMessage&&
          <p role="status">{verificationMessage}</p>}

        {selected.allocations.some(
          row=>!row.original_verification_independent
        )&&
          <section className="management-review-6117A">

            <h3>Action Required - Independent invoice verification</h3>

            <p>
              Review the original invoice and confirm the
              costs assigned to each project before financial approval.
            </p>

            {selected.allocations.filter(
              row=>!row.original_verification_independent
            ).map(row=>
              <div key={row.allocation_id}
                style={{marginBottom:16}}>

                <strong>{row.project_code}</strong>

                <p>{row.verification_message}</p>

                {row.verification_available&&
                  <>

                    <a
                      href={
                        '/api/distributor-invoices/'+
                        row.project_id+'/'+
                        row.allocation_id+'/original/'
                      }
                      target="_blank"
                      rel="noopener noreferrer">
                      Download original invoice for review
                    </a>

                    <div style={{marginTop:10}}>

                      <button type="button"
                        disabled={verificationBusy}
                        onClick={()=>{

                          setVerificationMessage('');

                          setReviewingAllocation(
                            reviewingAllocation===row.allocation_id
                              ?'':row.allocation_id
                          );
                        }}>

                        {reviewingAllocation===row.allocation_id
                          ?'Close verification'
                          :'Review and verify invoice'}

                      </button>

                    </div>

                    {reviewingAllocation===row.allocation_id&&
                      <InvoiceReview
                        key={row.allocation_id}
                        invoice={{
                          allocation_id:row.allocation_id,
                        }}
                        workspace={{
                          project_id:row.project_id,
                          msr_id:row.msr_id,
                        }}
                        api={api}
                        disabled={loading}
                        onBusy={setVerificationBusy}
                        onChanged={()=>{

                          setReviewingAllocation('');

                          setVerificationMessage(
                            'Invoice review recorded. Financial records refreshed.'
                          );

                          setRevision(value=>value+1);
                        }}
                      />}

                  </>}

              </div>
            )}

          </section>}

        <VendorObligationReview6221
          key={selected.invoice_id}
          api={api}
          invoice={selected}
          onChanged={()=>setSummaryRevision(value=>value+1)}
        />

        <button type="button" className="quiet"
          onClick={()=>setSelectedId('')}>
          Close details
        </button>

      </section>}

      {report.unavailable.map(item=>
        <p key={item.invoice_id} role="status">
          Invoice {item.invoice_number}: {item.reason}
        </p>
      )}

      <p className="muted">
        Vendor obligations, due dates and payment confirmations
        require separate financial approval and evidence.
        No vendor payment is authorized from this register.
      </p>

    </>}
    </>}
  </section>;
}