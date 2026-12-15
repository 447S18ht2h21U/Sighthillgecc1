import { RetainedCompletionReview8001 } from './RetainedCompletionReview8001';
import {useEffect,useState} from 'react';

type API=<T>(
  path:string,method?:string,data?:unknown
)=>Promise<T>;

type Document={
  document_id:string;
  pdf_sha256:string;
  size_bytes:number;
};

type Equipment={
  unit_id:string;
  quantity:number;
  brand:string;
  description:string;
  model_number:string;
  serial_number:string;
};

type Review={
  classification:string;
  project_id:string;
  project_code:string;
  msr_id:string;
  approved_total:string;
  payment_total:string;
  remaining_balance:string;
  payment_rows:{
    payment_id:string;
    received_date:string;
    payment_method:string;
    payment_reference:string;
    amount:string;
  }[];
  inspection_approved:boolean;
  equipment_rows:Equipment[];
  certificate:{
    record_id:string;
    envelope_id:string;
    provider_status:string;
    provider_authenticated:boolean;
    signed_documents_retained:boolean;
    documents:Document[];
  };
  invoice_count:number;
  distributor_reviews:{
    allocation_id:string;
    invoice_number:string;
    original_verification_independent:boolean;
    current_reviewer_independent:boolean;
  }[];
  purchased_equipment_matches_installed:boolean;
  distributor_review_available:boolean;
  blockers:string[];
  review_digest:string;
  development_only:boolean;
  read_only:boolean;
  receipt_review_approved:boolean;
  receipt_retention_authorized:boolean;
  operational_signature_verified:boolean;
  receipt_issuance_authorized:boolean;
  customer_delivery_verified:boolean;
  financial_posting_authorized:boolean;
  project_completion_authorized:boolean;
};

type ReceiptState={
  project_id:string;
  msr_id:string;
  review_digest:string;
  approval_available:boolean;
  receipt_evidence_approved:boolean;
  preview_available:boolean;
  retained_pdf_available:boolean;
  receipt_issuance_authorized:boolean;
  customer_delivery_verified:boolean;
  project_completion_authorized:boolean;
  financial_posting_authorized:boolean;
  development_only:boolean;
  pdf_sha256:string|null;
};

const receiptConfirmations=[
  ['payments_examined','I reviewed the confirmed customer payments.'],
  ['installation_examined','I reviewed the installed equipment and inspection.'],
  ['signed_documents_examined','I reviewed both signed Completion Certificate documents.'],
  ['distributor_examined','I reviewed the verified distributor invoice evidence.'],
  ['fictional_acceptance_confirmed','I confirm this is a fictional acceptance project.'],
] as const;

function money(value:string){
  return Number(value).toLocaleString('en-US',{
    style:'currency',currency:'USD',
  });
}

function localDate(value:string){
  const [year,month,day]=value.slice(0,10).split('-');
  return `${month}/${day}/${year}`;
}

function LegacyCompletionReview6594({
  api,projectId,msrId,
}:{
  api:API;
  projectId:string;
  msrId:string;
}){
  const [review,setReview]=useState<Review|null>(null);
  const [loading,setLoading]=useState(true);
  const [error,setError]=useState('');
  const [busy,setBusy]=useState(false);
  const [revision,setRevision]=useState(0);
  const [receipt,setReceipt]=useState<ReceiptState|null>(null);
  const [checks,setChecks]=useState<Record<string,boolean>>({});
  const [pdfUrl,setPdfUrl]=useState('');
  const [pdfHash,setPdfHash]=useState('');
  const [visualApproved,setVisualApproved]=useState(false);
  const [receiptError,setReceiptError]=useState('');
  const [receiptBusy,setReceiptBusy]=useState(false);

  const receiptEndpoint='fictional-receipt-workspace/'
    +encodeURIComponent(projectId)+'/';

  function validateReceipt(value:ReceiptState){
    if(
      value.project_id!==projectId ||
      value.msr_id!==msrId ||
      value.development_only!==true ||
      value.receipt_issuance_authorized!==false ||
      value.customer_delivery_verified!==false ||
      value.financial_posting_authorized!==false ||
      value.project_completion_authorized!==false
    ){
      throw new Error('Receipt workspace binding differs.');
    }
    return value;
  }

  useEffect(()=>{
    let active=true;
    setReceipt(null);
    setChecks({});
    setPdfUrl('');
    setPdfHash('');
    setVisualApproved(false);
    setReceiptError('');

    void api<ReceiptState>(receiptEndpoint).then(value=>{
      if(active)setReceipt(validateReceipt(value));
    }).catch(reason=>{
      if(active)setReceiptError((reason as Error).message);
    });

    return ()=>{active=false;};
  },[api,receiptEndpoint,projectId,msrId,revision]);

  useEffect(()=>{
    return ()=>{
      if(pdfUrl)URL.revokeObjectURL(pdfUrl);
    };
  },[pdfUrl]);

  async function approveReceipt(){
    if(!receipt || receiptBusy || !receipt.approval_available)return;
    if(!receiptConfirmations.every(([key])=>checks[key]===true))return;
    setReceiptBusy(true);
    setReceiptError('');

    try{
      const result=await api<ReceiptState>(
        receiptEndpoint,'POST',{
          action:'approve',
          review_digest:receipt.review_digest,
          confirmations:Object.fromEntries(
            receiptConfirmations.map(([key])=>[key,true])
          ),
        }
      );
      setReceipt(validateReceipt(result));
      setChecks({});
    }catch(reason){
      setReceiptError((reason as Error).message);
    }finally{
      setReceiptBusy(false);
    }
  }

  async function openReceipt(){
    if(!receipt || receiptBusy)return;
    setReceiptBusy(true);
    setReceiptError('');
    setPdfUrl('');
    setPdfHash('');
    setVisualApproved(false);

    try{
      const result=await api<{
        project_id:string;
        msr_id:string;
        pdf_base64:string;
        pdf_sha256:string;
        size_bytes:number;
        retained:boolean;
        receipt_issuance_authorized:boolean;
      }>(receiptEndpoint+'document/');

      if(
        result.project_id!==projectId ||
        result.msr_id!==msrId ||
        result.receipt_issuance_authorized!==false ||
        result.retained!==receipt.retained_pdf_available
      ){
        throw new Error('Receipt document binding differs.');
      }

      const binary=atob(result.pdf_base64);
      if(
        !binary.startsWith('%PDF-') ||
        binary.length!==result.size_bytes
      ){
        throw new Error('Receipt PDF is invalid.');
      }

      const bytes=Uint8Array.from(
        binary,character=>character.charCodeAt(0)
      );

      const hash=Array.from(
        new Uint8Array(await crypto.subtle.digest('SHA-256',bytes))
      ).map(value=>value.toString(16).padStart(2,'0')).join('');

      if(
        hash!==result.pdf_sha256 ||
        (receipt.retained_pdf_available && hash!==receipt.pdf_sha256)
      ){
        throw new Error('Receipt PDF fingerprint differs.');
      }

      setPdfHash(hash);
      setPdfUrl(URL.createObjectURL(
        new Blob([bytes],{type:'application/pdf'})
      ));
    }catch(reason){
      setReceiptError((reason as Error).message);
    }finally{
      setReceiptBusy(false);
    }
  }

  async function retainReceipt(){
    if(
      !receipt || receiptBusy ||
      !receipt.preview_available ||
      !pdfUrl || !pdfHash || !visualApproved
    )return;

    setReceiptBusy(true);
    setReceiptError('');

    try{
      const result=validateReceipt(await api<ReceiptState>(
        receiptEndpoint,'POST',{
          action:'retain',
          pdf_sha256:pdfHash,
          visual_review_confirmed:true,
          fictional_acceptance_confirmed:true,
        }
      ));

      if(
        !result.retained_pdf_available ||
        result.pdf_sha256!==pdfHash
      ){
        throw new Error('Retained Receipt fingerprint differs.');
      }

      setReceipt(result);
      setVisualApproved(false);
    }catch(reason){
      setReceiptError((reason as Error).message);
    }finally{
      setReceiptBusy(false);
    }
  }

  const endpoint='fictional-project-completion-review/'
    +encodeURIComponent(projectId)+'/';

  useEffect(()=>{
    let active=true;

    setReview(null);
    setLoading(true);
    setError('');

    void api<Review>(endpoint).then(value=>{

      if(
        value.classification!=='FICTIONAL_ACCEPTANCE_ONLY' ||
        value.project_id!==projectId ||
        value.msr_id!==msrId ||
        value.development_only!==true ||
        value.read_only!==true ||
        value.inspection_approved!==true ||
        value.certificate.provider_status!=='completed' ||
        value.certificate.provider_authenticated!==true ||
        value.certificate.signed_documents_retained!==true ||
        value.receipt_review_approved!==false ||
        value.receipt_retention_authorized!==false ||
        value.operational_signature_verified!==false ||
        value.receipt_issuance_authorized!==false ||
        value.customer_delivery_verified!==false ||
        value.financial_posting_authorized!==false ||
        value.project_completion_authorized!==false ||
        !Array.isArray(value.blockers) ||
        !Array.isArray(value.payment_rows) ||
        !Array.isArray(value.equipment_rows) ||
        !Array.isArray(value.distributor_reviews) ||
        !Array.isArray(value.certificate.documents) ||
        value.certificate.documents.length!==2 ||
        !value.certificate.documents.some(
          item=>item.document_id==='1'
        ) ||
        !value.certificate.documents.some(
          item=>item.document_id==='certificate'
        )
      ){
        throw new Error(
          'Completion evidence binding could not be verified.'
        );
      }

      if(active)setReview(value);

    }).catch(reason=>{
      if(active)setError((reason as Error).message);
    }).finally(()=>{
      if(active)setLoading(false);
    });

    return ()=>{active=false;};

  },[api,endpoint,projectId,msrId,revision]);

  async function download(item:Document){

    if(!review || busy)return;

    setBusy(true);
    setError('');

    try{

      const result=await api<Document & {
        project_id:string;
        msr_id:string;
        record_id:string;
        pdf_base64:string;
        read_only:boolean;
        receipt_issuance_authorized:boolean;
        project_completion_authorized:boolean;
      }>(
        endpoint+'documents/'
        +encodeURIComponent(item.document_id)+'/'
      );

      if(
        result.project_id!==projectId ||
        result.msr_id!==msrId ||
        result.record_id!==review.certificate.record_id ||
        result.document_id!==item.document_id ||
        result.pdf_sha256!==item.pdf_sha256 ||
        result.size_bytes!==item.size_bytes ||
        result.read_only!==true ||
        result.receipt_issuance_authorized!==false ||
        result.project_completion_authorized!==false
      ){
        throw new Error(
          'Retained signed document identity differs.'
        );
      }

      const binary=atob(result.pdf_base64);

      if(
        !binary.startsWith('%PDF-') ||
        binary.length!==item.size_bytes
      ){
        throw new Error('Retained PDF is invalid.');
      }

      const bytes=Uint8Array.from(
        binary,character=>character.charCodeAt(0)
      );

      const hash=Array.from(
        new Uint8Array(
          await crypto.subtle.digest('SHA-256',bytes)
        )
      ).map(value=>
        value.toString(16).padStart(2,'0')
      ).join('');

      if(hash!==item.pdf_sha256){
        throw new Error('Retained PDF fingerprint differs.');
      }

      const url=URL.createObjectURL(
        new Blob([bytes],{type:'application/pdf'})
      );

      const link=document.createElement('a');

      link.href=url;

      link.download=review.project_code+
        (item.document_id==='1'
          ?'-Signed-Completion-Certificate.pdf'
          :'-DocuSign-Certificate-of-Completion.pdf');

      document.body.appendChild(link);
      link.click();
      link.remove();

      window.setTimeout(
        ()=>URL.revokeObjectURL(url),1000
      );

    }catch(reason){
      setError((reason as Error).message);
    }finally{
      setBusy(false);
    }
  }

  return <section className="historical-review-workspace-6131">

    <h2>Completion evidence</h2>

    <button type="button" className="quiet"
      disabled={loading||busy}
      onClick={()=>setRevision(value=>value+1)}>
      Refresh completion evidence
    </button>

    {loading&&<p role="status">
      Checking payments, inspection and signed documents...
    </p>}

    {error&&<p role="alert" className="error">
      {error}
    </p>}

    {review&&<>

      <div style={{
        background:'#EAF4EF',
        border:'1px solid #087F75',
        borderRadius:6,
        padding:16,
        marginTop:16,
      }}>
        <strong style={{color:'#087F75'}}>
          Customer payments confirmed
        </strong>

        <p>Approved selling price: {money(review.approved_total)}</p>
        <p>Bank-confirmed funds: {money(review.payment_total)}</p>
        <p>Remaining balance: {money(review.remaining_balance)}</p>
      </div>

      <h3>Customer payments</h3>

      <div style={{overflowX:'auto'}}>
        <table style={{width:'100%',textAlign:'left'}}>
          <thead>
            <tr>
              <th>Date received</th>
              <th>Payment method</th>
              <th>Reference</th>
              <th>Amount</th>
            </tr>
          </thead>
          <tbody>
            {review.payment_rows.map(payment=>
              <tr key={payment.payment_id}>
                <td>{localDate(payment.received_date)}</td>
                <td>{payment.payment_method}</td>
                <td>{payment.payment_reference}</td>
                <td>{money(payment.amount)}</td>
              </tr>
            )}
          </tbody>
        </table>
      </div>

      <h3>Installed equipment</h3>

      <p style={{color:'#087F75',fontWeight:700}}>
        Installation Manager inspection approved
      </p>

      <div style={{overflowX:'auto'}}>
        <table style={{width:'100%',textAlign:'left'}}>
          <thead>
            <tr>
              <th>Quantity</th>
              <th>Equipment</th>
              <th>Model number</th>
              <th>Serial number</th>
            </tr>
          </thead>
          <tbody>
            {review.equipment_rows.map(item=>
              <tr key={item.unit_id}>
                <td>{item.quantity}</td>
                <td>{item.brand} {item.description}</td>
                <td>{item.model_number}</td>
                <td>{item.serial_number}</td>
              </tr>
            )}
          </tbody>
        </table>
      </div>

      <h3>Signed Completion Certificate</h3>

      <div style={{
        background:'#EAF4EF',
        borderRadius:6,
        padding:16,
      }}>
        <strong style={{color:'#087F75'}}>
          DocuSign completion evidence retained
        </strong>

        <p>Both signed documents are available for independent review.</p>

        {review.certificate.documents.map(item=>
          <p key={item.document_id}>
            <button type="button"
              disabled={busy}
              onClick={()=>void download(item)}>
              {item.document_id==='1'
                ?'Download signed Completion Certificate'
                :'Download DocuSign Certificate of Completion'}
            </button>
          </p>
        )}
      </div>

      <h3>Distributor invoice evidence</h3>

      <p>Project-linked invoices: {review.invoice_count}</p>

      {review.distributor_reviews.map(item=>
        <div key={item.allocation_id}
          style={{
            borderBottom:'1px solid #829DAA',
            padding:'10px 0',
          }}>
          <strong>{item.invoice_number}</strong>
          <p>
            {item.original_verification_independent
              ?'Independent original verification recorded.'
              :item.current_reviewer_independent
                ?'Independent management review required.'
                :'A different authorized reviewer is required.'}
          </p>
        </div>
      )}

      {review.purchased_equipment_matches_installed&&
        <p style={{color:'#087F75',fontWeight:700}}>
          Purchased and installed equipment identities match.
        </p>
      }

      <div style={{
        background:receipt?.retained_pdf_available
          ?'#EAF4EF':'#FFF2D8',
        padding:16,
        borderRadius:6,
        marginTop:16,
      }}>
        <strong>
          {receipt?.retained_pdf_available
            ?'Completed - Exact fictional Receipt retained'
            :receipt?.receipt_evidence_approved
              ?'Action Required - Review and retain Receipt'
              :'Action Required - Final Receipt review'}
        </strong>

        {review.blockers.map(message=>
          <p key={message}>{message}</p>
        )}

        {receiptError&&<p role="alert" className="error">
          {receiptError}
        </p>}

        {receiptBusy&&<p role="status">
          Processing Receipt evidence...
        </p>}

        {receipt&&!receipt.receipt_evidence_approved&&<>
          {receipt.approval_available?<>
            <p>Review the completion evidence above.</p>

            {receiptConfirmations.map(([key,label])=>
              <p key={key}>
                <label>
                  <input type="checkbox"
                    checked={checks[key]===true}
                    disabled={receiptBusy}
                    onChange={event=>setChecks(previous=>({
                      ...previous,[key]:event.target.checked,
                    }))}/>
                  {' '}{label}
                </label>
              </p>
            )}

            <button type="button"
              disabled={receiptBusy||
                !receiptConfirmations.every(([key])=>checks[key]===true)}
              onClick={()=>void approveReceipt()}>
              Approve Receipt evidence
            </button>
          </>:<p>
            An eligible independent management officer must
            approve the Receipt evidence.
          </p>}
        </>}

        {receipt?.receipt_evidence_approved&&<>
          <p>Independent Receipt evidence approval recorded.</p>

          <button type="button"
            disabled={receiptBusy}
            onClick={()=>void openReceipt()}>
            {receipt.retained_pdf_available
              ?'View retained Receipt'
              :'Review Receipt PDF'}
          </button>
        </>}

        {pdfUrl&&<>
          <div style={{marginTop:16}}>
            <iframe title="Receipt PDF"
              src={pdfUrl}
              style={{
                width:'100%',
                height:720,
                border:'1px solid #829DAA',
              }}/>
          </div>

          <p>
            <a href={pdfUrl}
              download={review.project_code+'-Fictional-Receipt.pdf'}>
              Download Receipt PDF
            </a>
          </p>

          {!receipt?.retained_pdf_available&&<>
            <p>
              <label>
                <input type="checkbox"
                  checked={visualApproved}
                  disabled={receiptBusy}
                  onChange={event=>setVisualApproved(event.target.checked)}/>
                {' '}I reviewed this exact Receipt PDF and approve
                its contents and layout for fictional retention.
              </label>
            </p>

            <button type="button"
              disabled={receiptBusy||!visualApproved}
              onClick={()=>void retainReceipt()}>
              Confirm and retain Receipt
            </button>
          </>}
        </>}

        {receipt?.retained_pdf_available&&
          <p style={{color:'#087F75',fontWeight:700}}>
            Exact reviewed PDF retained and fingerprint verified.
          </p>
        }

        <p style={{marginBottom:0}}>
          No commercial Receipt has been issued. Customer email
          delivery, project completion and financial posting remain
          protected.
        </p>
      </div>

    </>}

  </section>;
}


export function FictionalCompletionReview6594(props: {
  api: API;
  projectId: string;
  msrId: string;
}) {

  const historical =
    props.projectId === 'be368760-9d10-4157-8e8c-2eb3a6ade90e' ||
    props.projectId === '1a7a89c6-213d-459c-b45a-7d1bc5a34586';

  return historical
    ? <LegacyCompletionReview6594
        key={props.projectId}
        {...props}
      />
    : <RetainedCompletionReview8001
        key={props.projectId}
        {...props}
      />;
}