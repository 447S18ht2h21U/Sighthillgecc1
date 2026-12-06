import {useEffect,useState} from 'react';
import type {PaymentAction} from './CustomerPaymentActions6311';

type API=<T>(
  path:string,
  method?:string,
  data?:unknown,
)=>Promise<T>;

type Assessment={
  project_id:string;
  project_code:string;
  payment_id:string;
  source_msr_id:string|null;
  source_version:number|null;
  target_msr_id:string|null;
  target_version:number|null;
  payment_reference:string;
  amount:string;
  payment_method_label:string;
  received_date:string;
  original_price:string;
  current_price:string;
  bank_reference:string;
  funds_available_date:string|null;
  eligible_for_review:boolean;
  blockers:string[];
  warnings:string[];
  reconciliation_authorized:boolean;
  receipt_authorized:boolean;
  development_only:boolean;
  existing_reconciliation:{
    id:string;
    amount:string;
    approved_by:string;
    approved_at:string;
    explanation:string;
    evidence_reference:string;
    development_only:boolean;
  }|null;
};

type ResolutionReview={
  project_id:string;
  payment_id:string;
  project_code:string;
  customer_name:string;
  amount:string;
  status:string;
  payment_reference:string;
  discrepancy_reason:string|null;
  matching_reference_records:{
    payment_id:string;
    reference:string;
    amount:string;
    status:string;
    received_date:string;
  }[];
  blockers:string[];
  review_digest:string;
  development_correction_available:boolean;
  eligible_for_rejection:boolean;
  read_only:boolean;
  development_only:boolean;
  payment_verification_authorized:boolean;
  bank_confirmation_authorized:boolean;
  receipt_authorized:boolean;
  financial_posting_authorized:boolean;
};

type Props={
  api:API;
  item:PaymentAction;
  onClose:()=>void;
  onResolved:()=>void;
  onOpenPayments:()=>void;
};

function displayDate(value:string|null){
  if(!value)return 'Not recorded';
  const parts=value.split('T')[0].split('-');
  return parts.length===3
    ?parts[1]+'/'+parts[2]+'/'+parts[0]
    :value;
}

function money(value:string){
  const number=Number(value);
  return value.trim()&&Number.isFinite(number)
    ?number.toLocaleString('en-US',{
        style:'currency',
        currency:'USD',
      })
    :'Requires review';
}

function checkedAssessment(
  data:Assessment,
  item:PaymentAction,
):Assessment{

  if(
    !data||
    data.project_id!==item.project_id||
    data.payment_id!==item.payment_id||
    data.project_code!==item.project_code||
    data.amount!==item.amount||
    data.development_only!==true||
    data.receipt_authorized!==false||
    data.reconciliation_authorized!==false||
    typeof data.eligible_for_review!=='boolean'||
    !Array.isArray(data.blockers)||
    !Array.isArray(data.warnings)||
    data.blockers.some(value=>typeof value!=='string')||
    data.warnings.some(value=>typeof value!=='string')
  ){
    throw new Error(
      'Payment review evidence could not be verified.'
    );
  }

  return data;
}

export function PaymentDiscrepancyReview7153({
  api,
  item,
  onClose,
  onResolved,
  onOpenPayments,
}:Props){

  const [assessment,setAssessment]=
    useState<Assessment|null>(null);

  const [loading,setLoading]=useState(true);
  const [error,setError]=useState('');
  const [revision,setRevision]=useState(0);

  const [resolution,setResolution]=
    useState<ResolutionReview|null>(null);

  const [resolutionLoading,setResolutionLoading]=useState(true);
  const [resolutionError,setResolutionError]=useState('');
  const [reference,setReference]=useState('');
  const [explanation,setExplanation]=useState('');
  const [reviewed,setReviewed]=useState(false);
  const [fictional,setFictional]=useState(false);
  const [submitting,setSubmitting]=useState(false);
  const [submissionUncertain,setSubmissionUncertain]=useState(false);

  useEffect(()=>{
    let active=true;

    setResolutionLoading(true);
    setResolution(null);
    setResolutionError('');
    setReviewed(false);
    setFictional(false);

    void api<ResolutionReview>(
      'customer-payments/discrepancy-review/?payment='+
      encodeURIComponent(item.payment_id)
    ).then(data=>{

      if(
        !data||
        data.project_id!==item.project_id||
        data.payment_id!==item.payment_id||
        data.project_code!==item.project_code||
        data.customer_name!==item.customer_name||
        data.amount!==item.amount||
        data.discrepancy_reason!==item.reason||
        data.read_only!==true||
        data.development_only!==true||
        data.payment_verification_authorized!==false||
        data.bank_confirmation_authorized!==false||
        data.receipt_authorized!==false||
        data.financial_posting_authorized!==false||
        !/^[a-f0-9]{64}$/.test(data.review_digest)||
        !Array.isArray(data.blockers)||
        !Array.isArray(data.matching_reference_records)||
        typeof data.development_correction_available!=='boolean'||
        typeof data.eligible_for_rejection!=='boolean'
      ){
        throw new Error('Payment evidence differs.');
      }

      if(active)setResolution(data);

    }).catch(()=>{
      if(active)setResolutionError(
        'Current correction evidence could not be verified.'
      );
    }).finally(()=>{
      if(active)setResolutionLoading(false);
    });

    return ()=>{active=false;};

  },[api,item.payment_id,item.project_id,item.project_code,
      item.customer_name,item.amount,item.reason,revision]);

  const canReject=
    resolution?.development_correction_available===true&&
    resolution.eligible_for_rejection===true&&
    resolution.status==='PENDING'&&
    resolution.blockers.length===0&&
    reviewed&&fictional&&
    reference.trim().length>0&&
    explanation.trim().length>0&&
    !resolutionLoading&&!submitting&&!submissionUncertain;

  async function rejectPayment(){

    if(!canReject||!resolution)return;

    setSubmitting(true);
    setResolutionError('');

    try{

      const result=await api<{
        project_id:string;
        payment_id:string;
        status:string;
        original_record_retained:boolean;
        development_only:boolean;
        payment_verification_authorized:boolean;
        bank_confirmation_authorized:boolean;
        receipt_authorized:boolean;
        financial_posting_authorized:boolean;
      }>(
        'customer-payments/discrepancy-review/',
        'POST',
        {
          project_id:item.project_id,
          payment_id:item.payment_id,
          review_digest:resolution.review_digest,
          evidence_reference:reference.trim(),
          explanation:explanation.trim(),
          reviewed:true,
          fictional_confirmed:true,
        }
      );

      if(
        result.project_id!==item.project_id||
        result.payment_id!==item.payment_id||
        result.status!=='REJECTED'||
        result.original_record_retained!==true||
        result.development_only!==true||
        result.payment_verification_authorized!==false||
        result.bank_confirmation_authorized!==false||
        result.receipt_authorized!==false||
        result.financial_posting_authorized!==false
      ){
        throw new Error('Correction result requires review.');
      }

      onResolved();

    }catch{

      setResolution(null);
      setSubmissionUncertain(true);
      setReviewed(false);
      setFictional(false);

      setResolutionError(
        'Correction result could not be confirmed. '+
        'Close this review and refresh management actions '+
        'before attempting another correction.'
      );

    }finally{
      setSubmitting(false);
    }
  }

  const historical=
    item.reason===
    'Payment references an earlier approved agreement.';

  useEffect(()=>{

    let active=true;

    setAssessment(null);
    setError('');

    if(!historical){

      setLoading(false);

      return ()=>{active=false;};
    }

    setLoading(true);

    void api<Assessment>(
      'customer-payments/historical-reconciliation/?payment='+
      encodeURIComponent(item.payment_id)
    ).then(data=>{

      const verified=checkedAssessment(data,item);

      if(active)setAssessment(verified);

    }).catch(()=>{

      if(active)setError(
        'Historical payment evidence is unavailable. '+
        'The discrepancy remains unresolved.'
      );

    }).finally(()=>{

      if(active)setLoading(false);

    });

    return ()=>{active=false;};

  },[api,item.payment_id,item.project_id,item.amount,
      item.project_code,historical,revision]);

  return <section
    aria-label="Payment discrepancy review"
    style={{
      border:'1px solid var(--veridian-silver)',
      borderLeft:'6px solid var(--veridian-action-amber)',
      borderRadius:8,
      padding:18,
      marginBottom:18,
      background:'#FFFFFF',
      color:'#142B3B',
    }}>

    <div style={{
      display:'flex',
      justifyContent:'space-between',
      alignItems:'center',
      flexWrap:'wrap',
      gap:12,
    }}>
      <h2 style={{margin:0}}>Review payment discrepancy</h2>
      <button
        type="button"
        className="quiet"
        disabled={submitting}
        onClick={onClose}>
        Close payment review
      </button>
    </div>

    <h3>{item.project_code} - {item.customer_name}</h3>

    <dl>
      <dt>Recorded payment</dt>
      <dd>{money(item.amount)} - {item.payment_type}</dd>
      <dt>Received</dt>
      <dd>{displayDate(item.received_date)}</dd>
      <dt>Reason for review</dt>
      <dd>{item.reason}</dd>
    </dl>

    <p>
      Reviewing this record does not verify funds,
      change the payment, approve a reconciliation,
      or authorize a Receipt.
    </p>

    {loading&&<p role="status">
      Checking original payment and agreement evidence...
    </p>}

    {error&&<div role="alert">
      <p>{error}</p>
      <button
        type="button"
        className="quiet"
        onClick={()=>setRevision(value=>value+1)}>
        Refresh payment evidence
      </button>
    </div>}

    {assessment&&<>

      <h3>Original and current agreements</h3>

      <dl>
        <dt>Payment reference</dt>
        <dd>{assessment.payment_reference||'Not recorded'}</dd>
        <dt>Original agreement</dt>
        <dd>
          Version {assessment.source_version??'Not recorded'}
          {' | '}{money(assessment.original_price)}
        </dd>
        <dt>Current agreement</dt>
        <dd>
          Version {assessment.target_version??'Not recorded'}
          {' | '}{money(assessment.current_price)}
        </dd>
        <dt>Original payment method</dt>
        <dd>{assessment.payment_method_label}</dd>
        <dt>Bank reference</dt>
        <dd>{assessment.bank_reference||'Not recorded'}</dd>
        <dt>Funds available date</dt>
        <dd>{displayDate(assessment.funds_available_date)}</dd>
      </dl>

      {assessment.existing_reconciliation&&<div>
        <h4>Retained reconciliation</h4>
        <p>
          {money(assessment.existing_reconciliation.amount)}
          {' | '}
          {displayDate(assessment.existing_reconciliation.approved_at)}
        </p>
        <p>{assessment.existing_reconciliation.explanation}</p>
        <p>
          Supporting evidence:
          {' '}{assessment.existing_reconciliation.evidence_reference}
        </p>
        <p>Development reconciliation only.</p>
      </div>}

      {assessment.blockers.length>0&&<>
        <h4>Requirements preventing reconciliation</h4>
        <ul>
          {assessment.blockers.map((value,index)=>
            <li key={index}>{value}</li>
          )}
        </ul>
      </>}

      {assessment.warnings.length>0&&<>
        <h4>Additional information required</h4>
        <ul>
          {assessment.warnings.map((value,index)=>
            <li key={index}>{value}</li>
          )}
        </ul>
      </>}

      {assessment.eligible_for_review&&
        <p>
          This historical payment is eligible for review
          through the existing Customer Payments workspace.
          Eligibility is not approval.
        </p>}

    </>}

    {!historical&&<>

      <h3>Required action</h3>

      {item.reason==='Missing or duplicate payment reference.'
        ?<p>
          Compare the original payment records and bank evidence.
          Establish which records represent distinct customer funds.
          Do not confirm duplicate or ambiguous payment references.
        </p>
        :<p>
          Review the original payment evidence and determine
          the appropriate correction before verifying funds.
        </p>}

      <p>
        No automatic correction or financial approval is available
        from this review panel.
      </p>

    </>}

    <h3>Payment correction</h3>

    {resolutionLoading&&<p role="status">
      Checking current payment records...
    </p>}

    {resolutionError&&<div role="alert">
      <p>{resolutionError}</p>
      {!submissionUncertain&&<button
        type="button"
        className="quiet"
        disabled={submitting}
        onClick={()=>setRevision(value=>value+1)}>
        Refresh correction evidence
      </button>}
    </div>}

    {resolution&&<>

      <p>
        Recorded reference:
        {' '}{resolution.payment_reference||'Not recorded'}
      </p>

      {resolution.matching_reference_records.length>0&&<>
        <h4>Matching payment records</h4>

        <div style={{overflowX:'auto'}}>
          <table style={{width:'100%'}}>
            <thead>
              <tr>
                <th>Reference</th>
                <th>Amount</th>
                <th>Received</th>
                <th>Status</th>
              </tr>
            </thead>
            <tbody>
              {resolution.matching_reference_records.map(row=>
                <tr key={row.payment_id}>
                  <td>
                    {row.reference||'Not recorded'}
                    {row.payment_id===item.payment_id
                      ?' (Selected payment)':''}
                  </td>
                  <td>{money(row.amount)}</td>
                  <td>{displayDate(row.received_date)}</td>
                  <td>{row.status}</td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </>}

      {resolution.blockers.length>0&&<>
        <h4>Why this payment cannot be rejected</h4>
        <ul>
          {resolution.blockers.map((value,index)=>
            <li key={index}>{value}</li>
          )}
        </ul>
      </>}

      {resolution.eligible_for_rejection&&
        !resolution.development_correction_available&&
        <p>
          This correction is currently restricted to
          disposable development acceptance.
        </p>}

      {resolution.development_correction_available&&<>

        <h4>Reject incorrectly recorded pending payment</h4>

        <p>
          Reject only a record confirmed to be incorrect.
          This preserves the original payment history.
          It does not record a refund or verify another payment.
        </p>

        <fieldset disabled={submitting}>

          <label>
            Supporting evidence reference
            <input
              value={reference}
              maxLength={250}
              onChange={event=>{
                setReference(event.target.value);
                setReviewed(false);
                setFictional(false);
              }}
            />
          </label>

          <label>
            Explain why this payment record is incorrect
            <textarea
              value={explanation}
              maxLength={2000}
              onChange={event=>{
                setExplanation(event.target.value);
                setReviewed(false);
                setFictional(false);
              }}
            />
          </label>

          <label>
            <input
              type="checkbox"
              checked={reviewed}
              onChange={event=>{
                setReviewed(event.target.checked);
                setFictional(false);
              }}
            />
            I reviewed the original payment and supporting evidence.
          </label>

          <label>
            <input
              type="checkbox"
              checked={fictional}
              disabled={!reviewed}
              onChange={event=>setFictional(event.target.checked)}
            />
            This is a fictional development correction.
          </label>

          <button
            type="button"
            disabled={!canReject}
            onClick={()=>void rejectPayment()}>
            {submitting
              ?'Recording correction...'
              :'Reject pending payment'}
          </button>

        </fieldset>

      </>}

    </>}

    {item.navigation_available
      ?<button type="button" disabled={submitting} onClick={onOpenPayments}>
        Open Customer Payments
      </button>
      :<p role="status">
        The ordinary payment workspace cannot open this project.
        The discrepancy remains outstanding for authorized review.
      </p>}

    <details style={{marginTop:14}}>
      <summary>Payment record references</summary>
      <p>Payment: {item.payment_id}</p>
      <p>Project: {item.project_id}</p>
    </details>

  </section>;
}