import { HistoricalPaymentMethod6136 } from './HistoricalPaymentMethod6136';
import { useEffect, useState } from 'react';

type API = <T>(
  path:string,
  method?:string,
  data?:unknown
)=>Promise<T>;

type ExistingApproval = {
  id:string;
  amount:string;
  approved_by:string;
  approved_at:string;
  development_only:boolean;
  explanation:string;
  evidence_reference:string;
};

type MethodCorrection = {
  id:string;
  original_method:string;
  corrected_method:string;
  effective_method:string;
  method_label:string;
  approved_at:string;
  approved_by:string;
  evidence_reference:string;
  explanation:string;
  valid:boolean;
  development_only:boolean;
};

type Review = {
  method_correction:MethodCorrection|null;
  method_correction_available:boolean;
  project_id:string;
  project_code:string;
  payment_id:string;
  source_msr_id:string;
  source_version:number;
  target_msr_id:string;
  target_version:number;
  payment_reference:string;
  amount:string;
  payment_method_label:string;
  received_date:string;
  original_price:string;
  current_price:string;
  original_payment_option:string;
  current_payment_option:string;
  bank_confirmation_id:string|null;
  bank_reference:string;
  funds_available_date:string|null;
  eligible_for_review:boolean;
  blockers:string[];
  warnings:string[];
  review_digest:string;
  existing_reconciliation:ExistingApproval|null;
  development_only:boolean;
  receipt_authorized:boolean;
};

type FinancialAssessment = {
  approved_total:string;
  qualifying_funds:string;
  historical_reconciled_funds:string;
  outstanding_balance:string;
  simulated_full_payment:boolean;
  payment_details_complete:boolean;
  financial_integrity_blockers:string[];
  payment_information_warnings:string[];
  receipt_authorized:boolean;
  installation_authorized:boolean;
  project_completion_authorized:boolean;
};

type ReviewList = {
  financial_assessment:FinancialAssessment;
  project_id:string;
  current_msr_id:string;
  reviews:Review[];
  development_only:boolean;
  receipt_authorized:boolean;
};

type ApprovalResult = {
  reconciliation_id:string;
  payment_id:string;
  target_msr_id:string;
  development_only:boolean;
  receipt_authorized:boolean;
};

type Props = {
  api:API;
  projectId:string;
  customerName:string;
  projectCode:string;
  currentMsrId:string;
};

const endpoint =
  'customer-payments/historical-reconciliation/';

function currency(value:string){
  if(!/^[0-9]+([.][0-9]{1,2})?$/.test(value)){
    return 'Requires review';
  }

  const amount=Number(value);

  return Number.isFinite(amount)
    ?amount.toLocaleString('en-US',{
        style:'currency',
        currency:'USD',
      })
    :'Requires review';
}

function displayDate(value:string|null){
  if(!value)return 'Not recorded';

  const parts=value.split('T')[0].split('-');

  return parts.length===3
    ?`${parts[1]}/${parts[2]}/${parts[0]}`
    :value;
}

function paymentTerms(value:string){
  if(value==='50_PERCENT_DEPOSIT'){
    return '50% deposit';
  }

  if(value==='100_PERCENT_COMPLETION'){
    return '100% upon completion';
  }

  return 'Requires review';
}

function ReviewCard({
  api,
  review,
  customerName,
  onRefresh,
}:{
  api:API;
  review:Review;
  customerName:string;
  onRefresh:()=>void;
}){
  const [expanded,setExpanded]=useState(false);
  const [reference,setReference]=useState('');
  const [explanation,setExplanation]=useState('');
  const [reviewed,setReviewed]=useState(false);
  const [busy,setBusy]=useState(false);
  const [error,setError]=useState('');

  const existing=review.existing_reconciliation;

  return <article className="historical-review-card-6131">
    <div className="management-period-heading-6117A">
      <div>
        <strong>
          {currency(review.amount)} - Earlier agreement
        </strong>

        <p>
          MSR version {review.source_version}
          {' to version '}
          {review.target_version}
        </p>
      </div>

      <button type="button" className="quiet"
        aria-expanded={expanded}
        disabled={busy}
        onClick={()=>setExpanded(value=>!value)}>
        {expanded
          ?'Close review'
          :existing
            ?'View reconciliation'
            :'Review historical payment'}
      </button>
    </div>

    {existing
      ?<p>
        Reconciliation approved on
        {' '}{displayDate(existing.approved_at)}.
        {' '}Development record only.
      </p>
      :<p>
        {review.eligible_for_review
          ?'Independent reconciliation required.'
          :'Additional evidence required.'}
      </p>}

    {expanded&&<>
      <div className="payment-project-6093">
        <strong>{customerName}</strong>
        <span>{review.project_code}</span>
        <strong>{currency(review.amount)}</strong>
      </div>

      <div className="management-table-6113">
        <table>
          <thead>
            <tr>
              <th scope="col">Supporting information</th>
              <th scope="col">Recorded value</th>
            </tr>
          </thead>

          <tbody>
            {[
              [
                'Original approved MSR',
                'Version '+review.source_version,
              ],
              [
                'Original approved price',
                currency(review.original_price),
              ],
              [
                'Original payment terms',
                paymentTerms(review.original_payment_option),
              ],
              [
                'Current approved MSR',
                'Version '+review.target_version,
              ],
              [
                'Current approved price',
                currency(review.current_price),
              ],
              [
                'Current payment terms',
                paymentTerms(review.current_payment_option),
              ],
              ['Payment reference',review.payment_reference],
              ['Payment received',displayDate(review.received_date)],
              ['Original payment method',review.payment_method_label],
              ...(review.method_correction?.valid
                ?[[
                    'Corrected fictional payment method',
                    review.method_correction.method_label,
                  ]]
                :[]),
              ['Bank reference',review.bank_reference||'Not recorded'],
              [
                'Funds available',
                displayDate(review.funds_available_date),
              ],
            ].map(([label,value])=>
              <tr key={label}>
                <td>{label}</td>
                <td>{value}</td>
              </tr>
            )}
          </tbody>
        </table>
      </div>

      {review.warnings.length>0&&
        <div className="management-review-6117A">
          <strong>Payment information requiring attention</strong>
          {review.warnings.map(warning=>
            <p key={warning}>{warning}</p>
          )}
        </div>}

      {existing
        ?<div className="historical-review-retained-6131">
          <strong>Retained approval</strong>

          <p>
            Evidence reference:
            {' '}{existing.evidence_reference}
          </p>

          <p>{existing.explanation}</p>

          <p>
            Reviewer record: {existing.approved_by}
          </p>

          <p>
            This approval does not create an additional payment.
          </p>

          <HistoricalPaymentMethod6136
            api={api}
            paymentId={review.payment_id}
            reconciliationId={existing.id}
            available={review.method_correction_available}
            correction={review.method_correction}
            onRefresh={onRefresh}
          />
        </div>
        :review.eligible_for_review
          ?<form
            className="historical-review-form-6131"
            onSubmit={event=>{
              event.preventDefault();

              if(
                busy ||
                !reviewed ||
                !reference.trim() ||
                !explanation.trim()
              )return;

              setBusy(true);
              setError('');

              void api<ApprovalResult>(
                endpoint,
                'POST',
                {
                  payment_id:review.payment_id,
                  target_msr_id:review.target_msr_id,
                  review_digest:review.review_digest,
                  evidence_reference:reference.trim(),
                  explanation:explanation.trim(),
                  reviewed:true,
                }
              )
                .then(result=>{
                  if(
                    result.payment_id!==review.payment_id ||
                    result.target_msr_id!==review.target_msr_id ||
                    result.receipt_authorized!==false ||
                    result.development_only!==true
                  ){
                    throw new Error(
                      'Approval response requires review. Refresh before retrying.'
                    );
                  }

                  onRefresh();
                })
                .catch(reason=>{
                  setError((reason as Error).message);
                })
                .finally(()=>setBusy(false));
            }}>

            <p className="muted">
              Fictional development reconciliation only.
              No actual funds or production authority established.
            </p>

            <label>Supporting evidence reference
              <input
                required
                value={reference}
                maxLength={250}
                disabled={busy}
                onChange={event=>setReference(event.target.value)}
              />
            </label>

            <label>Reason for reconciliation
              <textarea
                required
                rows={3}
                maxLength={2000}
                value={explanation}
                disabled={busy}
                onChange={event=>setExplanation(event.target.value)}
              />
            </label>

            <label className="customer-payment-confirm">
              <input
                type="checkbox"
                required
                checked={reviewed}
                disabled={busy}
                onChange={event=>setReviewed(event.target.checked)}
              />
              I reviewed the original payment and both
              approved agreements.
            </label>

            {error&&<p role="alert" className="error">{error}</p>}

            <button
              type="submit"
              disabled={
                busy ||
                !reviewed ||
                !reference.trim() ||
                !explanation.trim()
              }>
              {busy
                ?'Saving reconciliation...'
                :'Approve payment reconciliation'}
            </button>

            <p className="muted">
              Approval does not create another payment
              or authorize a final Receipt.
            </p>
          </form>
          :<div className="management-review-6117A">
            <strong>Reconciliation cannot be approved</strong>

            {review.blockers.map(blocker=>
              <p key={blocker}>{blocker}</p>
            )}
          </div>}
    </>}
  </article>;
}

export function HistoricalPaymentReview6131({
  api,
  projectId,
  customerName,
  projectCode,
  currentMsrId,
}:Props){
  const [result,setResult]=useState<ReviewList|null>(null);
  const [error,setError]=useState('');
  const [revision,setRevision]=useState(0);

  useEffect(()=>{
    let active=true;

    setResult(null);
    setError('');

    void api<ReviewList>(
      endpoint+'?project='+encodeURIComponent(projectId)
    )
      .then(response=>{
        if(!active)return;

        if(
          response.project_id!==projectId ||
          response.current_msr_id!==currentMsrId ||
          response.development_only!==true ||
          response.receipt_authorized!==false ||
          !Array.isArray(response.reviews) ||
          !response.financial_assessment ||
          response.financial_assessment.receipt_authorized!==false ||
          response.financial_assessment.installation_authorized!==false ||
          response.financial_assessment.project_completion_authorized!==false
        ){
          throw new Error(
            'Historical payment records require review.'
          );
        }

        if(response.reviews.some(review=>
          review.project_id!==projectId ||
          review.target_msr_id!==currentMsrId ||
          review.development_only!==true ||
          review.receipt_authorized!==false
        )){
          throw new Error(
            'Historical payment evidence does not match this project.'
          );
        }

        setResult(response);
      })
      .catch(reason=>{
        if(active)setError((reason as Error).message);
      });

    return ()=>{active=false;};
  },[api,projectId,currentMsrId,revision]);

  if(error)return <section className="management-review-6117A">
    <strong>Historical payment review unavailable</strong>
    <p>{error}</p>

    <button type="button" className="quiet"
      onClick={()=>setRevision(value=>value+1)}>
      Refresh review
    </button>
  </section>;

  if(
    !result ||
    result.project_id!==projectId ||
    result.current_msr_id!==currentMsrId ||
    result.reviews.length===0
  )return null;

  const financial=result.financial_assessment;

  return <section className="historical-review-workspace-6131">
    <h2>Historical payment reconciliation</h2>

    <p>{projectCode}</p>

    <p className="muted">
      Review payments retained under earlier approved agreements.
      Original payment records remain unchanged.
    </p>

    <div className="management-summary-6117A">
      <div>
        <span>Approved customer price</span>
        <strong>{currency(financial.approved_total)}</strong>
      </div>

      <div>
        <span>Qualifying test funds</span>
        <strong>{currency(financial.qualifying_funds)}</strong>
      </div>

      <div>
        <span>Historical reconciled funds</span>
        <strong>
          {currency(financial.historical_reconciled_funds)}
        </strong>
      </div>

      <div>
        <span>Remaining test balance</span>
        <strong>{currency(financial.outstanding_balance)}</strong>
      </div>
    </div>

    <p className="muted">
      Fictional acceptance assessment only.
      These funds are not additional payments.
    </p>

    {financial.simulated_full_payment
      ?<p><strong>Full fictional payment reconciled.</strong></p>
      :<p><strong>Financial reconciliation remains incomplete.</strong></p>}

    {financial.financial_integrity_blockers.length>0&&
      <div className="management-review-6117A">
        <strong>Financial evidence requiring review</strong>

        {financial.financial_integrity_blockers.map(blocker=>
          <p key={blocker}>{blocker}</p>
        )}
      </div>}

    {!financial.payment_details_complete&&
      <div className="management-review-6117A">
        <strong>Payment details requiring review</strong>

        {financial.payment_information_warnings.map(warning=>
          <p key={warning}>{warning}</p>
        )}
      </div>}

    <p className="muted">
      This assessment does not authorize a final Receipt,
      installation, or project completion.
    </p>

    {result.reviews.map(review=>
      <ReviewCard
        key={review.payment_id+':'+review.review_digest}
        api={api}
        review={review}
        customerName={customerName}
        onRefresh={()=>setRevision(value=>value+1)}
      />
    )}
  </section>;
}
