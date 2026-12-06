import { VendorPaymentWorkspace6224 } from './VendorPaymentWorkspace6224';
import {useEffect,useState} from 'react';

import {
  ActionConfirmation6191,
  type ActionMessage6191,
} from './ActionConfirmation6191';

type API=<T>(
  path:string,method?:string,data?:unknown
)=>Promise<T>;

type Invoice={
  invoice_id:string;
  invoice_number:string;
  distributor_name:string;
  invoice_date:string;
  invoice_total:string;
  invoice_sha256:string;
  original_document_verified:boolean;
  allocations_reconcile:boolean;
  allocations:{
    allocation_verified:boolean;
    current_approved_msr:boolean;
  }[];
};

type SafeFlags={
  development_only:boolean;
  operational_vendor_liability_created:boolean;
  vendor_payment_authorized:boolean;
  payment_release_authorized:boolean;
  financial_posting_authorized:boolean;
  bank_settlement_verified:boolean;
};

type Obligation=SafeFlags&{
  obligation_id:string;
  invoice_id:string;
  amount:string;
  currency:string;
  invoice_sha256:string;
  payment_terms:string;
  payment_due_date:string;
  source_reference:string;
  review_explanation:string;
  source_digest:string;
  preparer_role:string;
  prepared_at:string;
  status:string;
  approval_available:boolean;
  approval:{
    approval_id:string;
    reviewer_role:string;
    approved_at:string;
    evidence_digest:string;
  }|null;
  approved_fictional_obligation_amount:string|null;
  actual_outstanding_vendor_balance:null;
  actual_vendor_payment_total:null;
};

type Directory=SafeFlags&{
  actor_role:string;
  obligations:Obligation[];
  review_required:{
    obligation_id:string;
    invoice_id:string;
    reason:string;
  }[];
};

type Original={
  invoice_id:string;
  invoice_number:string;
  content_type:string;
  content_sha256:string;
  content_base64:string;
  development_only:boolean;
  vendor_payment_authorized:boolean;
};

const endpoint='vendor-obligations/';

function validateFlags(data:SafeFlags){

  if(
    data.development_only!==true||
    data.operational_vendor_liability_created!==false||
    data.vendor_payment_authorized!==false||
    data.payment_release_authorized!==false||
    data.financial_posting_authorized!==false||
    data.bank_settlement_verified!==false
  ){
    throw new Error('Vendor financial safeguards require review.');
  }
}

function validateObligation(data:Obligation){

  validateFlags(data);

  if(
    !data.obligation_id||
    !data.invoice_id||
    !/^[a-f0-9]{64}$/.test(data.source_digest)||
    data.currency!=='USD'||
    data.actual_outstanding_vendor_balance!==null||
    data.actual_vendor_payment_total!==null||
    typeof data.approval_available!=='boolean'||
    ![
      'APPROVED_FICTIONAL',
      'AWAITING_INDEPENDENT_APPROVAL',
    ].includes(data.status)
  ){
    throw new Error('Vendor obligation evidence requires review.');
  }

  if(
    data.status==='APPROVED_FICTIONAL'
    ?(
      !data.approval||
      data.approval_available||
      data.approved_fictional_obligation_amount!==data.amount
    )
    :(
      data.approval!==null||
      data.approved_fictional_obligation_amount!==null
    )
  ){
    throw new Error('Vendor approval evidence differs.');
  }

  return data;
}

function dateLabel(value:string){

  const parts=value.slice(0,10).split('-');

  return parts.length===3
    ?parts[1]+'/'+parts[2]+'/'+parts[0]
    :value;
}

function money(value:string){

  if(!/^[0-9]+[.][0-9]{2}$/.test(value)){
    return 'Requires review';
  }

  return Number(value).toLocaleString('en-US',{
    style:'currency',
    currency:'USD',
  });
}

const checkboxStyle={
  width:16,
  minWidth:16,
  height:16,
  margin:'2px 0 0',
  flexShrink:0,
};

const labelStyle={
  display:'flex',
  flexDirection:'row' as const,
  alignItems:'flex-start',
  justifyContent:'flex-start',
  gap:8,
  marginBottom:12,
};

export function VendorObligationReview6221({
  api,invoice,onChanged,
}:{
  api:API;
  invoice:Invoice;
  onChanged?:()=>void;
}){

  const [directory,setDirectory]=useState<Directory|null>(null);
  const [loading,setLoading]=useState(true);
  const [busy,setBusy]=useState(false);
  const [error,setError]=useState('');
  const [revision,setRevision]=useState(0);

  const [documentUrl,setDocumentUrl]=useState('');
  const [documentType,setDocumentType]=useState('');
  const [documentBusy,setDocumentBusy]=useState(false);
  const [documentError,setDocumentError]=useState('');

  const [terms,setTerms]=useState('');
  const [dueDate,setDueDate]=useState('');
  const [reference,setReference]=useState('');
  const [explanation,setExplanation]=useState('');

  const [examined,setExamined]=useState(false);
  const [confirmed,setConfirmed]=useState(false);
  const [fictional,setFictional]=useState(false);

  const [message,setMessage]=useState<ActionMessage6191|null>(
    null
  );

  useEffect(()=>{

    let active=true;

    setLoading(true);
    setDirectory(null);
    setError('');

    void api<Directory>(endpoint)
      .then(result=>{

        if(!active)return;

        validateFlags(result);

        if(
          !['CEO','COMPTROLLER'].includes(result.actor_role)||
          !Array.isArray(result.obligations)||
          !Array.isArray(result.review_required)
        ){
          throw new Error('Vendor obligation directory requires review.');
        }

        const ids=new Set<string>();

        for(const row of result.obligations){

          validateObligation(row);

          if(ids.has(row.invoice_id)){
            throw new Error('Duplicate vendor obligation detected.');
          }

          ids.add(row.invoice_id);
        }

        setDirectory(result);
      })
      .catch(reason=>{

        if(active)setError((reason as Error).message);
      })
      .finally(()=>{

        if(active)setLoading(false);
      });

    return ()=>{active=false;};

  },[api,revision]);

  useEffect(()=>{

    return ()=>{

      if(documentUrl)URL.revokeObjectURL(documentUrl);
    };

  },[documentUrl]);

  async function openOriginal(){

    setDocumentBusy(true);
    setDocumentError('');
    setExamined(false);

    try{

      const result=await api<Original>(
        'vendor-original-invoices/'+
        encodeURIComponent(invoice.invoice_id)+'/'
      );

      if(
        result.invoice_id!==invoice.invoice_id||
        result.invoice_number!==invoice.invoice_number||
        result.content_sha256!==invoice.invoice_sha256||
        result.development_only!==true||
        result.vendor_payment_authorized!==false||
        ![
          'application/pdf','image/jpeg','image/png',
        ].includes(result.content_type)
      ){
        throw new Error('Original invoice evidence differs.');
      }

      const binary=atob(result.content_base64);

      const bytes=Uint8Array.from(
        binary,value=>value.charCodeAt(0)
      );

      const digest=Array.from(
        new Uint8Array(
          await crypto.subtle.digest('SHA-256',bytes)
        )
      ).map(
        value=>value.toString(16).padStart(2,'0')
      ).join('');

      if(digest!==invoice.invoice_sha256){
        throw new Error('Original invoice fingerprint differs.');
      }

      setDocumentType(result.content_type);

      setDocumentUrl(
        URL.createObjectURL(
          new Blob([bytes],{type:result.content_type})
        )
      );

    }catch(reason){

      setDocumentUrl('');
      setDocumentError((reason as Error).message);

    }finally{

      setDocumentBusy(false);
    }
  }

  const obligation=directory?.obligations.find(
    row=>row.invoice_id===invoice.invoice_id
  );

  const retainedIssue=directory?.review_required.some(
    row=>row.invoice_id===invoice.invoice_id
  );

  const sourceReady=(
    invoice.original_document_verified===true&&
    invoice.allocations_reconcile===true&&
    invoice.allocations.length>0&&
    invoice.allocations.every(
      row=>row.allocation_verified===true&&
      row.current_approved_msr===true
    )
  );

  const bindingMatches=(
    !obligation||
    (
      obligation.invoice_sha256===invoice.invoice_sha256&&
      obligation.amount===invoice.invoice_total
    )
  );

  const canPrepare=Boolean(
    directory&&
    !obligation&&
    !retainedIssue&&
    sourceReady&&
    bindingMatches
  );

  const canApprove=Boolean(
    obligation&&
    obligation.approval_available&&
    !retainedIssue&&
    bindingMatches&&
    sourceReady
  );

  async function submit(operation:'prepare'|'approve'){

    if(
      busy||
      !examined||
      !confirmed||
      !fictional||
      !documentUrl||
      (operation==='prepare'&&!canPrepare)||
      (operation==='approve'&&!canApprove)
    )return;

    setBusy(true);
    setError('');

    setMessage({
      kind:'pending',
      title:'Saving vendor financial review',
      project:invoice.invoice_number,
      detail:'Checking the retained invoice and review authority.',
      next:'Keep this workspace open until the result appears.',
    });

    try{

      const payload=operation==='prepare'
        ?{
          operation,
          invoice_id:invoice.invoice_id,
          payment_terms:terms.trim(),
          payment_due_date:dueDate,
          source_reference:reference.trim(),
          review_explanation:explanation.trim(),
          invoice_examined:true,
          financial_details_confirmed:true,
          fictional_confirmed:true,
        }
        :{
          operation,
          obligation_id:obligation!.obligation_id,
          expected_source_digest:obligation!.source_digest,
          invoice_examined:true,
          reviewed:true,
          fictional_confirmed:true,
        };

      const result=validateObligation(
        await api<Obligation>(endpoint,'POST',payload)
      );

      if(
        result.invoice_id!==invoice.invoice_id||
        result.amount!==invoice.invoice_total||
        result.invoice_sha256!==invoice.invoice_sha256
      ){
        throw new Error('Saved vendor obligation identity differs.');
      }

      setExamined(false);
      setConfirmed(false);
      setFictional(false);

      setMessage({
        kind:'success',
        title:operation==='prepare'
          ?'Vendor obligation prepared'
          :'Vendor obligation independently approved',
        project:invoice.invoice_number,
        detail:operation==='prepare'
          ?'The fictional financial review has been retained.'
          :'The exact fictional obligation terms have been approved.',
        next:operation==='prepare'
          ?'The other management officer must independently review this obligation.'
          :'Payment preparation will follow. No actual payment is authorized.',
      });

      setRevision(value=>value+1);

      onChanged?.();

    }catch(reason){

      setMessage({
        kind:'error',
        title:'Vendor financial review could not be completed',
        project:invoice.invoice_number,
        detail:(reason as Error).message,
        next:'Refresh the record and review the outstanding requirements.',
      });

      setRevision(value=>value+1);

    }finally{

      setBusy(false);
    }
  }

  return <section
    className="management-section-6113"
    style={{marginTop:18}}>

    <ActionConfirmation6191
      message={message}
      onDismiss={()=>setMessage(null)}
    />

    <h3>Vendor financial review</h3>

      {directory&&!loading&&!error&&<div
        className={
          retainedIssue||!bindingMatches||!sourceReady
            ?'veridian-notification--action-required'
            :obligation?.approval
              ?'veridian-notification--completed'
              :canPrepare||canApprove
                ?'veridian-notification--action-required'
                :'veridian-notification--awaiting-others'
        }
        style={{margin:'12px 0'}}>
        <strong>{
          retainedIssue||!bindingMatches||!sourceReady
            ?'Review Required - Reconcile vendor evidence'
            :obligation?.approval
              ?'Completed - Fictional obligation approval'
              :canPrepare
                ?'Action Required - Prepare vendor obligation'
                :canApprove
                  ?'Action Required - Approve vendor obligation'
                  :'Awaiting Others - Independent obligation reviewer'
        }</strong>
        <p>
          Obligation approval is separate from payment
          preparation and settlement confirmation.
        </p>
      </div>}

    <p>
      <strong>{invoice.distributor_name}</strong>
      {' - Invoice '+invoice.invoice_number}
    </p>

    <p>
      Invoice amount:
      {' '}<strong>{money(invoice.invoice_total)}</strong>
    </p>

    <p className="muted">
      Fictional acceptance records only.
      Financial review does not authorize vendor payment.
    </p>

    <button type="button" className="quiet"
      disabled={documentBusy||busy}
      onClick={()=>void openOriginal()}>
      {documentBusy
        ?'Checking original invoice...'
        :'View original invoice'}
    </button>

    {documentError&&
      <p role="alert" className="error">{documentError}</p>
    }

    {documentUrl&&<div style={{marginTop:12}}>

      <p>
        <strong>Original invoice fingerprint verified.</strong>
      </p>

      {documentType==='application/pdf'
        ?<iframe
          title="Original distributor invoice"
          src={documentUrl}
          style={{
            width:'100%',
            height:540,
            border:'1px solid #829DAA',
          }}
        />
        :<img
          src={documentUrl}
          alt="Original distributor invoice"
          style={{maxWidth:'100%'}}
        />
      }

      <div style={{
        display:'flex',
        gap:12,
        alignItems:'center',
        marginTop:8,
      }}>
        <a href={documentUrl}
          download={'Distributor-Invoice-'+invoice.invoice_number+
            (documentType==='application/pdf'
              ?'.pdf'
              :documentType==='image/png'?'.png':'.jpg'
            )}>
          Download original invoice
        </a>

        <button type="button" className="quiet"
          disabled={busy}
          onClick={()=>{
            setDocumentUrl('');
            setExamined(false);
          }}>
          Close original invoice
        </button>
      </div>

    </div>}

    {loading&&<p role="status">
      Checking vendor financial records...
    </p>}

    {error&&<div role="alert" className="error">
      <p>{error}</p>

      <button type="button" className="quiet"
        onClick={()=>setRevision(value=>value+1)}>
        Refresh financial review
      </button>
    </div>}

    {retainedIssue&&<p role="alert" className="error">
      Existing vendor obligation evidence requires review.
      Do not create a replacement obligation.
    </p>}

    {!bindingMatches&&<p role="alert" className="error">
      Retained obligation does not match the original invoice.
    </p>}

    {!sourceReady&&<p role="status">
      Complete the original invoice and project allocation
      reconciliation before financial approval.
    </p>}

    {obligation&&bindingMatches&&<div
      className="management-review-6117A">

      <h3>Retained vendor obligation</h3>

      <p>
        Amount: <strong>{money(obligation.amount)}</strong>
      </p>

      <p>Payment terms: {obligation.payment_terms}</p>

      <p>
        Payment due date:
        {' '}{dateLabel(obligation.payment_due_date)}
      </p>

      <p>Terms reference: {obligation.source_reference}</p>

      <p>Financial review: {obligation.review_explanation}</p>

      <p>
        Prepared by {obligation.preparer_role}
        {' on '+dateLabel(obligation.prepared_at)}.
      </p>

      {obligation.approval
        ?<>
          <p>
            <strong>Independently approved - fictional.</strong>
          </p>

          <p>
            Approved by {obligation.approval.reviewer_role}
            {' on '+dateLabel(obligation.approval.approved_at)}.
          </p>

          <p>Actual outstanding vendor balance: Not established.</p>
          <p>Actual vendor payments: Not established.</p>
        </>
        :<p>
          {canApprove
            ?'Your independent approval is required.'
            :'Awaiting approval by the other management officer.'}
        </p>
      }

    </div>}

    {obligation?.status==='APPROVED_FICTIONAL'&&
      obligation.approval&&
      bindingMatches&&
      sourceReady&&
      !retainedIssue&&
      <VendorPaymentWorkspace6224
        key={obligation.obligation_id}
        api={api}
        obligationId={obligation.obligation_id}
        invoiceId={invoice.invoice_id}
        invoiceNumber={invoice.invoice_number}
        invoiceAmount={invoice.invoice_total}
        onChanged={onChanged}
      />
    }

    {(canPrepare||canApprove)&&<form
      onSubmit={event=>{
        event.preventDefault();
        void submit(canPrepare?'prepare':'approve');
      }}>

      {canPrepare&&<>

        <label>
          Payment terms
          <input
            value={terms}
            maxLength={250}
            required
            disabled={busy}
            onChange={event=>setTerms(event.target.value)}
            placeholder="Enter the documented payment terms"
          />
        </label>

        <label>
          Payment due date
          <input type="date"
            value={dueDate}
            min={invoice.invoice_date}
            required
            disabled={busy}
            onChange={event=>setDueDate(event.target.value)}
          />
        </label>

        <label>
          Payment terms reference
          <input
            value={reference}
            required
            maxLength={250}
            disabled={busy}
            onChange={event=>setReference(event.target.value)}
          />
        </label>

        <label>
          Financial review explanation
          <textarea
            value={explanation}
            required
            maxLength={2000}
            disabled={busy}
            onChange={event=>setExplanation(event.target.value)}
          />
        </label>

      </>}

      <label style={labelStyle}>
        <input type="checkbox"
          style={checkboxStyle}
          checked={examined}
          disabled={busy||!documentUrl}
          onChange={event=>setExamined(event.target.checked)}
        />
        I examined the original distributor invoice.
      </label>

      <label style={labelStyle}>
        <input type="checkbox"
          style={checkboxStyle}
          checked={confirmed}
          disabled={busy}
          onChange={event=>setConfirmed(event.target.checked)}
        />
        I confirm the invoice amount, project allocations,
        payment terms and payment due date.
      </label>

      <label style={labelStyle}>
        <input type="checkbox"
          style={checkboxStyle}
          checked={fictional}
          disabled={busy}
          onChange={event=>setFictional(event.target.checked)}
        />
        This review is for fictional acceptance testing only.
      </label>

      <button type="submit"
        disabled={
          busy||
          !examined||
          !confirmed||
          !fictional||
          !documentUrl||
          (
            canPrepare&&
            (
              !terms.trim()||
              !dueDate||
              !reference.trim()||
              !explanation.trim()
            )
          )
        }>
        {canPrepare
          ?'Prepare vendor obligation'
          :'Approve vendor obligation'}
      </button>

    </form>}

  </section>;
}
