import { ReceiptDelivery6155 } from './ReceiptDelivery6155';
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
};

type Receipt={
  project_id:string;
  msr_id:string;
  pdf_sha256:string;
  pdf_base64:string;
  retained:boolean;
  evidence_id?:string;
  retained_at?:string;
  retained_by?:string;
  preview_number:string;
  approved_total:string;
  payment_total:string;
  remaining_balance:string;
  development_only:boolean;
  receipt_issuance_authorized:boolean;
  customer_delivery_verified:boolean;
  financial_posting_authorized:boolean;
  project_completion_authorized:boolean;
};

function money(value:string){
  return Number(value).toLocaleString('en-US',{
    style:'currency',
    currency:'USD',
  });
}

export function RetainedReceipt6152({
  api,projectId,msrId,
}:Props){
  const [receipt,setReceipt]=useState<Receipt|null>(null);
  const [pdfUrl,setPdfUrl]=useState('');
  const [view,setView]=useState(false);
  const [accepted,setAccepted]=useState(false);
  const [loading,setLoading]=useState(false);
  const [saving,setSaving]=useState(false);
  const [error,setError]=useState('');
  const [revision,setRevision]=useState(0);

  useEffect(()=>{
    let active=true;
    let localUrl='';

    setReceipt(null);
    setPdfUrl('');
    setLoading(true);
    setView(false);
    setAccepted(false);
    setError('');

    void api<Receipt>(
      'customer-payments/fictional-receipt/?project='+
      encodeURIComponent(projectId)
    ).then(async result=>{
      if(!active)return;

      if(
        result.project_id!==projectId ||
        result.msr_id!==msrId ||
        result.development_only!==true ||
        result.receipt_issuance_authorized!==false ||
        result.customer_delivery_verified!==false ||
        result.financial_posting_authorized!==false ||
        result.project_completion_authorized!==false ||
        (result.retained&&!result.evidence_id)
      ){
        throw new Error('Receipt evidence requires review.');
      }

      const content=atob(result.pdf_base64);

      const bytes=Uint8Array.from(
        content,
        character=>character.charCodeAt(0)
      );

      const digest=await crypto.subtle.digest(
        'SHA-256',bytes
      );

      const actual=Array.from(
        new Uint8Array(digest),
        byte=>byte.toString(16).padStart(2,'0')
      ).join('');

      if(actual!==result.pdf_sha256){
        throw new Error('Receipt PDF fingerprint differs.');
      }

      if(!active)return;

      localUrl=URL.createObjectURL(
        new Blob([bytes],{type:'application/pdf'})
      );

      setPdfUrl(localUrl);
      setReceipt(result);

    }).catch(reason=>{
      if(active)setError((reason as Error).message);
    }).finally(()=>{
      if(active)setLoading(false);
    });

    return ()=>{
      active=false;
      if(localUrl)URL.revokeObjectURL(localUrl);
    };
  },[api,projectId,msrId,revision]);

  return <section className="historical-review-card-6131">
    <h3>Final Customer Receipt</h3>

    <p className="muted">
      Fictional acceptance only. No commercial Receipt
      has been issued or delivered.
    </p>

    {loading&&<p>Preparing Receipt information...</p>}

    {error&&<p role="alert" className="error">{error}</p>}

    {receipt&&<>
      <strong>
        {receipt.retained
          ?'Approved Receipt retained'
          :'Approved Receipt ready for retention'}
      </strong>

      <p>Receipt number: {receipt.preview_number}</p>

      <div className="management-summary-6117A">
        <div>
          <p>Customer price</p>
          <strong>{money(receipt.approved_total)}</strong>
        </div>
        <div>
          <p>Total fictional payments</p>
          <strong>{money(receipt.payment_total)}</strong>
        </div>
        <div>
          <p>Remaining test balance</p>
          <strong>{money(receipt.remaining_balance)}</strong>
        </div>
      </div>

      <button type="button"
        onClick={()=>setView(current=>!current)}>
        {view?'Close Receipt':
          receipt.retained
            ?'View retained Receipt'
            :'View Receipt preview'}
      </button>

      {view&&pdfUrl&&
        <div style={{marginTop:12}}>
          <iframe
            src={pdfUrl}
            title="Approved fictional customer Receipt"
            style={{
              width:'100%',
              height:620,
              border:'1px solid #829DAA',
            }}
          />

          <p>
            <a href={pdfUrl}
              download="Project-101-Fictional-Receipt.pdf">
              Download fictional Receipt PDF
            </a>
          </p>
        </div>
      }

      {receipt.retained?
        <div className="historical-review-retained-6131">
          <p>Exact approved PDF permanently retained.</p>
          <p>
            Retained on:
            {' '}{receipt.retained_at?.slice(0,10)}
          </p>
          <details>
            <summary>Receipt evidence information</summary>
            <p>Reviewer: {receipt.retained_by}</p>
            <p>Evidence: {receipt.evidence_id}</p>
            <p style={{overflowWrap:'anywhere'}}>
              PDF fingerprint: {receipt.pdf_sha256}
            </p>
          </details>
          <ReceiptDelivery6155
            key={projectId+':'+msrId}
            api={api}
            projectId={projectId}
            msrId={msrId}
            receiptEvidenceId={receipt.evidence_id!}
            pdfSha256={receipt.pdf_sha256}
          />
        </div>
        :<form className="historical-review-form-6131"
          onSubmit={event=>{
            event.preventDefault();

            if(!accepted||saving||!view)return;

            setSaving(true);
            setError('');

            void api<Receipt>(
              'customer-payments/fictional-receipt/',
              'POST',
              {
                project_id:projectId,
                msr_id:msrId,
                expected_pdf_sha256:receipt.pdf_sha256,
                visual_acceptance_confirmed:true,
              }
            ).then(result=>{
              if(
                !result.evidence_id ||
                result.project_id!==projectId ||
                result.msr_id!==msrId ||
                result.pdf_sha256!==receipt.pdf_sha256 ||
                result.development_only!==true ||
                result.receipt_issuance_authorized!==false ||
                result.customer_delivery_verified!==false ||
                result.financial_posting_authorized!==false ||
                result.project_completion_authorized!==false
              ){
                throw new Error(
                  'Retention response requires review. Refresh before retrying.'
                );
              }

              setRevision(current=>current+1);

            }).catch(reason=>{
              setError((reason as Error).message);
            }).finally(()=>{
              setSaving(false);
            });
          }}>

          <p>
            Open the Receipt preview and confirm its
            appearance before retaining the exact document.
          </p>

          <label className="customer-payment-confirm">
            <input type="checkbox"
              checked={accepted}
              disabled={!view||saving}
              onChange={event=>
                setAccepted(event.target.checked)
              }
            />
            I approve this Receipt for fictional acceptance
            retention only.
          </label>

          <button type="submit"
            disabled={!view||!accepted||saving}>
            {saving
              ?'Retaining Receipt...'
              :'Retain approved Receipt'}
          </button>
        </form>
      }
    </>}
  </section>;
}
