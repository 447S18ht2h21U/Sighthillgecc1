import {useEffect,useState} from 'react';

type API=<T>(
  path:string,
  method?:string,
  data?:unknown
)=>Promise<T>;

type Props={
  api:API;
  projectId:string;
  msrId:string;
  receiptEvidenceId:string;
  pdfSha256:string;
};

type Dispatch={
  evidence_id:string;
  project_id:string;
  msr_id:string;
  receipt_evidence_id:string;
  pdf_sha256:string;
  recipient:string;
  test_reference:string;
  recorded_at:string;
  recorded_by:string;
  status:string;
  test_submission:boolean;
  development_only:boolean;
  network_email_sent:boolean;
  provider_authenticated:boolean;
  customer_delivery_verified:boolean;
  receipt_issuance_authorized:boolean;
  financial_posting_authorized:boolean;
  project_completion_authorized:boolean;
};

type DeliveryReview={
  project_id:string;
  msr_id:string;
  receipt_evidence_id:string;
  pdf_sha256:string;
  recipient:string;
  attachment_name:string;
  attachment_size:number;
  approved_customer_email_verified:boolean;
  test_dispatch_available:boolean;
  retained_dispatch:Dispatch|null;
  development_only:boolean;
  live_dispatch_enabled:boolean;
  customer_delivery_verified:boolean;
  project_completion_authorized:boolean;
};

export function ReceiptDelivery6155({
  api,projectId,msrId,receiptEvidenceId,pdfSha256,
}:Props){
  const [data,setData]=useState<DeliveryReview|null>(null);
  const [error,setError]=useState('');
  const [loading,setLoading]=useState(false);
  const [saving,setSaving]=useState(false);
  const [confirmed,setConfirmed]=useState(false);
  const [revision,setRevision]=useState(0);

  function validateDispatch(result:Dispatch){
    if(
      result.project_id!==projectId ||
      result.msr_id!==msrId ||
      result.receipt_evidence_id!==receiptEvidenceId ||
      result.pdf_sha256!==pdfSha256 ||
      result.recipient!=='doug@sighthill.net' ||
      result.status!=='MEMORY_TEST_SUBMISSION_RECORDED' ||
      result.test_submission!==true ||
      result.development_only!==true ||
      result.network_email_sent!==false ||
      result.provider_authenticated!==false ||
      result.customer_delivery_verified!==false ||
      result.receipt_issuance_authorized!==false ||
      result.financial_posting_authorized!==false ||
      result.project_completion_authorized!==false ||
      !result.evidence_id
    ){
      throw new Error('Test dispatch evidence requires review.');
    }
  }

  useEffect(()=>{
    let active=true;

    setData(null);
    setError('');
    setLoading(true);
    setConfirmed(false);

    void api<DeliveryReview>(
      'customer-payments/fictional-receipt-delivery/?project='+
      encodeURIComponent(projectId)
    ).then(result=>{
      if(!active)return;

      if(
        result.project_id!==projectId ||
        result.msr_id!==msrId ||
        result.receipt_evidence_id!==receiptEvidenceId ||
        result.pdf_sha256!==pdfSha256 ||
        result.recipient!=='doug@sighthill.net' ||
        result.approved_customer_email_verified!==false ||
        result.development_only!==true ||
        result.live_dispatch_enabled!==false ||
        result.customer_delivery_verified!==false ||
        result.project_completion_authorized!==false ||
        result.test_dispatch_available!==
          (result.retained_dispatch===null)
      ){
        throw new Error('Receipt delivery information requires review.');
      }

      if(result.retained_dispatch){
        validateDispatch(result.retained_dispatch);
      }

      setData(result);

    }).catch(reason=>{
      if(active)setError((reason as Error).message);
    }).finally(()=>{
      if(active)setLoading(false);
    });

    return ()=>{active=false;};

  },[api,projectId,msrId,receiptEvidenceId,pdfSha256,revision]);

  return <section style={{
    marginTop:16,
    paddingTop:12,
    borderTop:'1px solid #D7E3E7',
  }}>
    <h3>Receipt Delivery</h3>

    <p>
      Test the email process using the exact retained Receipt.
    </p>

    <p className="muted">
      Simulation only. No actual email will be transmitted.
    </p>

    {loading&&<p>Loading delivery information...</p>}

    {error&&<>
      <p role="alert" className="error">{error}</p>
      <button type="button"
        disabled={saving}
        onClick={()=>setRevision(current=>current+1)}>
        Refresh delivery information
      </button>
    </>}

    {data&&<>
      <div style={{
        background:'#F7F8F5',
        border:'1px solid #D7E3E7',
        borderRadius:6,
        padding:12,
        marginBottom:12,
      }}>
        <p>Authorized test recipient</p>
        <strong>{data.recipient}</strong>

        <p>Attachment: {data.attachment_name}</p>
        <p>Exact approved Receipt retained for this project.</p>
      </div>

      {data.retained_dispatch?
        <div className="historical-review-retained-6131">
          <h3>Test email submission recorded</h3>

          <p>
            The in-memory test transport accepted the
            exact retained Receipt attachment.
          </p>

          <p>
            Recorded on:
            {' '}{data.retained_dispatch.recorded_at.slice(0,10)}
          </p>

          <details>
            <summary>Test submission evidence</summary>
            <p>Reference: {data.retained_dispatch.test_reference}</p>
            <p>Reviewer: {data.retained_dispatch.recorded_by}</p>
            <p style={{overflowWrap:'anywhere'}}>
              PDF fingerprint: {data.pdf_sha256}
            </p>
          </details>

          <p>No additional test submission is permitted.</p>
        </div>
        :<form className="historical-review-form-6131"
          onSubmit={event=>{
            event.preventDefault();

            if(
              saving ||
              !confirmed ||
              !data.test_dispatch_available
            )return;

            setSaving(true);
            setError('');

            void api<Dispatch>(
              'customer-payments/fictional-receipt-delivery/',
              'POST',
              {
                project_id:projectId,
                msr_id:msrId,
                receipt_evidence_id:receiptEvidenceId,
                expected_pdf_sha256:pdfSha256,
                recipient:data.recipient,
                test_recipient_confirmed:true,
              }
            ).then(result=>{
              validateDispatch(result);
              setRevision(current=>current+1);
            }).catch(reason=>{
              setError((reason as Error).message);
            }).finally(()=>{
              setSaving(false);
            });
          }}>

          <label className="customer-payment-confirm">
            <input type="checkbox"
              disabled={saving}
              checked={confirmed}
              onChange={event=>
                setConfirmed(event.target.checked)
              }
            />
            I confirm the authorized fictional test recipient.
          </label>

          <button type="submit"
            disabled={saving||!confirmed}>
            {saving
              ?'Recording test submission...'
              :'Test Receipt email'}
          </button>
        </form>
      }
    </>}

    <div className="management-review-6117A">
      <strong>Actual customer delivery not verified</strong>
      <p>
        Live email transmission remains disabled.
        A verified customer email address and authorized
        email provider are required for actual delivery.
      </p>
    </div>
  </section>;
}
