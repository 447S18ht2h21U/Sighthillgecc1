import { useState } from 'react';

type API = <T>(
  path:string,
  method?:string,
  data?:unknown
)=>Promise<T>;

type Correction = {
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

type Props = {
  api:API;
  paymentId:string;
  reconciliationId:string;
  available:boolean;
  correction:Correction|null;
  onRefresh:()=>void;
};

type Result = {
  correction_id:string;
  payment_id:string;
  reconciliation_id:string;
  corrected_method:string;
  development_only:boolean;
  receipt_authorized:boolean;
};

const methods=[
  ['CHECK','Check'],
  ['CREDIT_CARD','Credit card'],
  ['DEBIT_CARD','Debit card'],
  ['ACH','ACH / Bank transfer'],
  ['LENDING_PARTNER','Lending partner'],
  ['CASH','Cash'],
];

export function HistoricalPaymentMethod6136({
  api,
  paymentId,
  reconciliationId,
  available,
  correction,
  onRefresh,
}:Props){
  const [method,setMethod]=useState('');
  const [reference,setReference]=useState('');
  const [explanation,setExplanation]=useState('');
  const [reviewed,setReviewed]=useState(false);
  const [busy,setBusy]=useState(false);
  const [error,setError]=useState('');

  if(correction){
    if(!correction.valid || !correction.development_only){
      return <div className="management-review-6117A">
        <strong>Payment method correction requires review</strong>
        <p>The retained correction cannot establish payment details.</p>
      </div>;
    }

    return <section className="historical-review-card-6131">
      <h3>Retained payment method correction</h3>

      <p>Original payment method: Not recorded</p>

      <p>
        Corrected fictional payment method:
        {' '}<strong>{correction.method_label}</strong>
      </p>

      <p>Evidence reference: {correction.evidence_reference}</p>
      <p>{correction.explanation}</p>

      <p className="muted">
        Original payment record preserved.
        Fictional acceptance correction only.
      </p>
    </section>;
  }

  if(!available)return null;

  return <section className="historical-review-card-6131">
    <h3>Complete historical payment information</h3>

    <p>Original payment method: Not recorded</p>

    <p>
      Record the supported payment method without changing
      the original payment record.
    </p>

    <form className="historical-review-form-6131"
      onSubmit={event=>{
        event.preventDefault();

        if(
          busy ||
          !method ||
          !reference.trim() ||
          !explanation.trim() ||
          !reviewed
        )return;

        setBusy(true);
        setError('');

        void api<Result>(
          'customer-payments/historical-payment-method/',
          'POST',
          {
            payment_id:paymentId,
            reconciliation_id:reconciliationId,
            corrected_method:method,
            evidence_reference:reference.trim(),
            explanation:explanation.trim(),
            reviewed:true,
          }
        )
          .then(result=>{
            if(
              !result.correction_id ||
              result.payment_id!==paymentId ||
              result.reconciliation_id!==reconciliationId ||
              result.corrected_method!==method ||
              result.development_only!==true ||
              result.receipt_authorized!==false
            ){
              throw new Error(
                'Correction response requires review. Refresh before retrying.'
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
        Fictional acceptance information only.
        No actual payment evidence is established.
      </p>

      <label>Corrected payment method
        <select required value={method} disabled={busy}
          onChange={event=>setMethod(event.target.value)}>
          <option value="">Choose payment method</option>
          {methods.map(([value,label])=>
            <option key={value} value={value}>{label}</option>
          )}
        </select>
      </label>

      <label>Supporting evidence reference
        <input required value={reference}
          maxLength={250} disabled={busy}
          onChange={event=>setReference(event.target.value)}
        />
      </label>

      <label>Reason for correction
        <textarea required rows={3} maxLength={2000}
          value={explanation} disabled={busy}
          onChange={event=>setExplanation(event.target.value)}
        />
      </label>

      <label className="customer-payment-confirm">
        <input type="checkbox" required checked={reviewed}
          disabled={busy}
          onChange={event=>setReviewed(event.target.checked)}
        />
        I confirm the supporting fictional payment information.
      </label>

      {error&&<p role="alert" className="error">{error}</p>}

      <button type="submit" disabled={
        busy ||
        !method ||
        !reference.trim() ||
        !explanation.trim() ||
        !reviewed
      }>
        {busy
          ?'Saving correction...'
          :'Approve payment method correction'}
      </button>

      <p className="muted">
        This correction does not create another payment
        or authorize a final Receipt.
      </p>
    </form>
  </section>;
}
