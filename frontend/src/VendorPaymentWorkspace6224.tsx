import {useEffect,useState} from 'react';

import {
  ActionConfirmation6191,
  type ActionMessage6191,
} from './ActionConfirmation6191';

type API=<T>(
  path:string,method?:string,data?:unknown
)=>Promise<T>;

type Flags={
  development_only:boolean;
  operational_vendor_liability_created:boolean;
  vendor_payment_authorized:boolean;
  payment_release_authorized:boolean;
  financial_posting_authorized:boolean;
  bank_settlement_verified:boolean;
};

type Payment=Flags&{
  obligation_id:string;
  preparation_id:string;
  preparation_digest:string;
  amount:string;
  payment_method:string;
  proposed_payment_date:string;
  preparation_reference:string;
  explanation:string;
  preparer_role:string;
  status:string;
  approval_available:boolean;
  approval:{
    reviewer_role:string;
    approved_at:string;
    evidence_digest:string;
  }|null;
};

type Transaction=Flags&{
  transaction_id:string;
  transaction_digest:string;
  preparation_id:string;
  amount:string;
  payment_method:string;
  payment_date:string;
  transaction_reference:string;
  supporting_reference:string;
  recorder_role:string;
  status:string;
  settlement_confirmation_available:boolean;
  settlement:{
    settlement_id:string;
    amount:string;
    bank_reference:string;
    supporting_reference:string;
    settlement_date:string;
    reviewer_role:string;
  }|null;
};

type SettlementRow={
  preparation_id:string;
  preparation_reference:string;
  amount:string;
  payment_method:string;
  payment_approved:boolean;
  payment_approval_digest:string|null;
  transaction_recording_available:boolean;
  transaction:Transaction|null;
};

type Report=Flags&{
  preparation:Flags&{
    obligation_id:string;
    invoice_id:string;
    invoice_number:string;
    actor_role:string;
    approved_fictional_obligation_amount:string;
    prepared_payment_total:string;
    independently_approved_payment_total:string;
    awaiting_approval_total:string;
    available_to_prepare:string;
    actual_vendor_payment_total:null;
    actual_outstanding_vendor_balance:null;
    payments:Payment[];
  };
  settlement:Flags&{
    obligation_id:string;
    invoice_id:string;
    invoice_number:string;
    actor_role:string;
    approved_fictional_obligation:string;
    prepared_payment_total:string;
    approved_payment_total:string;
    recorded_fictional_payment_total:string;
    confirmed_fictional_settlement_total:string;
    awaiting_settlement_total:string;
    approved_not_recorded_total:string;
    fictional_outstanding_balance:string;
    available_to_prepare:string;
    actual_vendor_payment_total:null;
    actual_outstanding_vendor_balance:null;
    payments:SettlementRow[];
  };
};

type Operation='prepare'|'approve'|'record'|'confirm';

type Selection={
  operation:Operation;
  preparationId?:string;
};

const endpoint='vendor-payments/';

const methods=[
  ['CHECK','Check'],
  ['ACH','ACH'],
  ['WIRE','Wire transfer'],
  ['CREDIT_CARD','Credit card'],
  ['DEBIT_CARD','Debit card'],
  ['OTHER','Other'],
];

function safe(data:Flags){

  if(
    data.development_only!==true||
    data.operational_vendor_liability_created!==false||
    data.vendor_payment_authorized!==false||
    data.payment_release_authorized!==false||
    data.financial_posting_authorized!==false||
    data.bank_settlement_verified!==false
  ){
    throw new Error('Vendor payment safeguards require review.');
  }
}

function cents(value:string){

  if(!/^[0-9]+[.][0-9]{2}$/.test(value)){
    throw new Error('Vendor payment amount requires review.');
  }

  const [whole,fraction]=value.split('.');
  const result=Number(whole)*100+Number(fraction);

  if(!Number.isSafeInteger(result)){
    throw new Error('Vendor payment exceeds supported range.');
  }

  return result;
}

function money(value:string){

  return (cents(value)/100).toLocaleString('en-US',{
    style:'currency',
    currency:'USD',
  });
}

function today(){

  const parts=new Intl.DateTimeFormat('en-US',{
    timeZone:'America/New_York',
    year:'numeric',
    month:'2-digit',
    day:'2-digit',
  }).formatToParts(new Date());

  const get=(key:string)=>
    parts.find(part=>part.type===key)?.value||'';

  return get('year')+'-'+get('month')+'-'+get('day');
}

function validate(
  data:Report,
  obligationId:string,
  invoiceId:string,
  invoiceAmount:string,
){

  safe(data);

  const p=data.preparation;
  const s=data.settlement;

  safe(p);
  safe(s);

  if(
    p.obligation_id!==obligationId||
    s.obligation_id!==obligationId||
    p.invoice_id!==invoiceId||
    s.invoice_id!==invoiceId||
    p.invoice_number!==s.invoice_number||
    p.actor_role!==s.actor_role||
    !['CEO','COMPTROLLER'].includes(p.actor_role)||
    p.actual_vendor_payment_total!==null||
    p.actual_outstanding_vendor_balance!==null||
    s.actual_vendor_payment_total!==null||
    s.actual_outstanding_vendor_balance!==null||
    !Array.isArray(p.payments)||
    !Array.isArray(s.payments)||
    p.payments.length!==s.payments.length
  ){
    throw new Error('Vendor payment source identity differs.');
  }

  const ids=new Set<string>();

  let prepared=0;
  let approved=0;
  let recorded=0;
  let settled=0;

  for(const item of p.payments){

    safe(item);

    const row=s.payments.find(
      value=>value.preparation_id===item.preparation_id
    );

    if(
      !row||
      ids.has(item.preparation_id)||
      item.obligation_id!==obligationId||
      row.amount!==item.amount||
      row.payment_method!==item.payment_method||
      row.preparation_reference!==item.preparation_reference||
      row.payment_approved!==Boolean(item.approval)||
      row.payment_approval_digest!==
        (item.approval?.evidence_digest||null)||
      item.status!==(item.approval
        ?'APPROVED_FICTIONAL'
        :'AWAITING_INDEPENDENT_APPROVAL')||
      typeof item.approval_available!=='boolean'||
      (item.approval&&item.approval_available)
    ){
      throw new Error('Payment preparation evidence differs.');
    }

    ids.add(item.preparation_id);

    prepared+=cents(item.amount);

    if(item.approval)approved+=cents(item.amount);

    if(row.transaction){

      const tx=row.transaction;

      safe(tx);

      if(
        !item.approval||
        tx.preparation_id!==item.preparation_id||
        tx.amount!==item.amount||
        tx.payment_method!==item.payment_method||
        row.transaction_recording_available||
        tx.status!==(tx.settlement
          ?'SETTLEMENT_CONFIRMED_FICTIONAL'
          :'AWAITING_INDEPENDENT_SETTLEMENT')
      ){
        throw new Error('Recorded vendor transaction differs.');
      }

      recorded+=cents(tx.amount);

      if(tx.settlement){

        if(
          tx.settlement.amount!==tx.amount||
          tx.settlement_confirmation_available
        ){
          throw new Error('Settlement evidence differs.');
        }

        settled+=cents(tx.settlement.amount);
      }
    }
  }

  const total=cents(p.approved_fictional_obligation_amount);

  if(
    total!==cents(invoiceAmount)||
    total!==cents(s.approved_fictional_obligation)||
    prepared!==cents(p.prepared_payment_total)||
    prepared!==cents(s.prepared_payment_total)||
    approved!==cents(p.independently_approved_payment_total)||
    approved!==cents(s.approved_payment_total)||
    recorded!==cents(s.recorded_fictional_payment_total)||
    settled!==cents(s.confirmed_fictional_settlement_total)||
    prepared-approved!==cents(p.awaiting_approval_total)||
    recorded-settled!==cents(s.awaiting_settlement_total)||
    approved-recorded!==cents(s.approved_not_recorded_total)||
    total-prepared!==cents(p.available_to_prepare)||
    total-prepared!==cents(s.available_to_prepare)||
    total-settled!==cents(s.fictional_outstanding_balance)||
    settled>recorded||
    recorded>approved||
    approved>prepared||
    prepared>total
  ){
    throw new Error('Vendor payment totals do not reconcile.');
  }

  return data;
}

const actionTitles:Record<Operation,string>={
  prepare:'Prepare payment',
  approve:'Approve payment preparation',
  record:'Record payment transaction',
  confirm:'Confirm bank settlement',
};

export function VendorPaymentWorkspace6224({
  api,obligationId,invoiceId,invoiceNumber,invoiceAmount,onChanged,
}:{
  api:API;
  obligationId:string;
  invoiceId:string;
  invoiceNumber:string;
  invoiceAmount:string;
  onChanged?:()=>void;
}){

  const [data,setData]=useState<Report|null>(null);
  const [error,setError]=useState('');
  const [loading,setLoading]=useState(true);
  const [busy,setBusy]=useState(false);
  const [revision,setRevision]=useState(0);

  const [selection,setSelection]=useState<Selection|null>(null);
  const [amount,setAmount]=useState('');
  const [method,setMethod]=useState('');
  const [date,setDate]=useState('');
  const [reference,setReference]=useState('');
  const [support,setSupport]=useState('');
  const [explanation,setExplanation]=useState('');
  const [reviewed,setReviewed]=useState(false);
  const [fictional,setFictional]=useState(false);

  const [message,setMessage]=useState<ActionMessage6191|null>(
    null
  );

  useEffect(()=>{

    let active=true;

    setLoading(true);
    setData(null);
    setSelection(null);
    setError('');

    void api<Report>(
      endpoint+'?obligation='+encodeURIComponent(obligationId)
    ).then(result=>{

      if(active)setData(validate(
        result,obligationId,invoiceId,invoiceAmount
      ));

    }).catch(reason=>{

      if(active)setError((reason as Error).message);

    }).finally(()=>{

      if(active)setLoading(false);
    });

    return ()=>{active=false;};

  },[api,obligationId,invoiceId,invoiceAmount,revision]);

  function begin(
    operation:Operation,
    payment?:Payment,
  ){

    if(busy||!data)return;

    setSelection({
      operation,
      preparationId:payment?.preparation_id,
    });

    setAmount(
      payment?.amount||
      data.preparation.available_to_prepare
    );

    setMethod(payment?.payment_method||'');
    setDate(today());
    setReference('');
    setSupport('');
    setExplanation('');
    setReviewed(false);
    setFictional(false);
    setError('');
  }

  const payment=data?.preparation.payments.find(
    row=>row.preparation_id===selection?.preparationId
  );

  const settlementRow=data?.settlement.payments.find(
    row=>row.preparation_id===selection?.preparationId
  );

  const tx=settlementRow?.transaction;

  const operation=selection?.operation;

  const available=Boolean(
    data&&(
      operation==='prepare'
        ?cents(data.preparation.available_to_prepare)>0
        :operation==='approve'
          ?payment?.approval_available
          :operation==='record'
            ?settlementRow?.transaction_recording_available
            :operation==='confirm'
              ?tx?.settlement_confirmation_available
              :false
    )
  );

  async function submit(){

    if(
      !data||
      !operation||
      !available||
      !reviewed||
      !fictional||
      busy
    )return;

    let payload:Record<string,unknown>;

    if(operation==='prepare'){

      payload={
        operation,
        obligation_id:obligationId,
        amount:amount.trim(),
        payment_method:method,
        proposed_payment_date:date,
        preparation_reference:reference.trim(),
        explanation:explanation.trim(),
        reviewed:true,
        fictional_confirmed:true,
      };

    }else if(operation==='approve'&&payment){

      payload={
        operation,
        preparation_id:payment.preparation_id,
        expected_preparation_digest:payment.preparation_digest,
        reviewed:true,
        fictional_confirmed:true,
      };

    }else if(
      operation==='record'&&
      payment&&
      settlementRow?.payment_approval_digest
    ){

      payload={
        operation,
        preparation_id:payment.preparation_id,
        expected_payment_approval_digest:
          settlementRow.payment_approval_digest,
        amount:payment.amount,
        payment_method:payment.payment_method,
        payment_date:date,
        transaction_reference:reference.trim(),
        supporting_reference:support.trim(),
        explanation:explanation.trim(),
        transaction_reviewed:true,
        fictional_confirmed:true,
      };

    }else if(operation==='confirm'&&tx){

      payload={
        operation,
        transaction_id:tx.transaction_id,
        expected_transaction_digest:tx.transaction_digest,
        amount:tx.amount,
        settlement_date:date,
        bank_reference:reference.trim(),
        supporting_reference:support.trim(),
        bank_evidence_examined:true,
        fictional_confirmed:true,
      };

    }else{

      return;
    }

    setBusy(true);

    setMessage({
      kind:'pending',
      title:'Saving vendor payment record',
      project:invoiceNumber,
      detail:'Checking approval authority and financial evidence.',
      next:'Keep this workspace open until the result appears.',
    });

    try{

      const result=await api<
        Flags&{
          status:string;
          obligation_id?:string;
          preparation_id?:string;
          transaction_id?:string;
        }
      >(endpoint,'POST',payload);

      safe(result);

      const expected:Record<Operation,string>={
        prepare:'AWAITING_INDEPENDENT_APPROVAL',
        approve:'APPROVED_FICTIONAL',
        record:'AWAITING_INDEPENDENT_SETTLEMENT',
        confirm:'SETTLEMENT_CONFIRMED_FICTIONAL',
      };

      if(
        result.status!==expected[operation]||
        (
          operation==='prepare'
          &&result.obligation_id!==obligationId
        )||
        (
          operation!=='prepare'
          &&result.preparation_id!==payment?.preparation_id
        )||
        (
          operation==='confirm'
          &&result.transaction_id!==tx?.transaction_id
        )
      ){
        throw new Error('Saved payment record requires review.');
      }

      const next:Record<Operation,string>={
        prepare:'The other management officer must approve this preparation.',
        approve:'Record the fictional transaction when its evidence is available.',
        record:'The other management officer must confirm settlement.',
        confirm:'The fictional outstanding balance has been updated.',
      };

      setMessage({
        kind:'success',
        title:actionTitles[operation]+' - completed',
        project:invoiceNumber,
        detail:'The fictional financial record was retained.',
        next:next[operation],
      });

      onChanged?.();

    }catch(reason){

      setMessage({
        kind:'error',
        title:'Vendor payment action could not be completed',
        project:invoiceNumber,
        detail:(reason as Error).message,
        next:'Review the refreshed record before trying again.',
      });

    }finally{

      setBusy(false);
      setSelection(null);
      setRevision(value=>value+1);
    }
  }

  return <section
    className="management-section-6113"
    style={{marginTop:18}}>

    <ActionConfirmation6191
      message={message}
      onDismiss={()=>setMessage(null)}
    />

    <h3>Vendor payments</h3>

    <p><strong>Invoice {invoiceNumber}</strong></p>

    <p className="muted">
      Fictional acceptance records only.
      No actual payment or bank transaction will be performed.
    </p>

    <button type="button" className="quiet"
      disabled={loading||busy}
      onClick={()=>setRevision(value=>value+1)}>
      Refresh vendor payments
    </button>

    {loading&&<p role="status">
      Checking vendor payment records...
    </p>}

    {error&&<p role="alert" className="error">{error}</p>}

    {data&&<>

      <div className="management-summary-6117A">
        {[
          [
            'Approved fictional obligation',
            data.settlement.approved_fictional_obligation,
          ],
          [
            'Approved payment preparations',
            data.settlement.approved_payment_total,
          ],
          [
            'Confirmed fictional settlements',
            data.settlement.confirmed_fictional_settlement_total,
          ],
          [
            'Fictional outstanding balance',
            data.settlement.fictional_outstanding_balance,
          ],
        ].map(([label,value])=>
          <div key={label}>
            <span>{label}</span>
            <strong>{money(value)}</strong>
          </div>
        )}
      </div>

      <p>
        Available to prepare:
        {' '}<strong>
          {money(data.preparation.available_to_prepare)}
        </strong>
      </p>

      <p>
        Awaiting independent payment approval:
        {' '}{money(data.preparation.awaiting_approval_total)}
      </p>

      <p>
        Recorded transactions awaiting settlement:
        {' '}{money(data.settlement.awaiting_settlement_total)}
      </p>

      <p>Actual vendor payments: Not established.</p>
      <p>Actual outstanding balance: Not established.</p>

      {cents(data.preparation.available_to_prepare)>0&&
        <button type="button" disabled={busy}
          onClick={()=>begin('prepare')}>
          Prepare payment
        </button>
      }

      {data.preparation.payments.map(item=>{

        const row=data.settlement.payments.find(
          value=>value.preparation_id===item.preparation_id
        )!;

        const transaction=row.transaction;

        return <section key={item.preparation_id}
          style={{
            border:'1px solid #829DAA',
            borderRadius:8,
            marginTop:14,
            padding:16,
          }}>

          <h3>
            {item.preparation_reference}
            {' - '+money(item.amount)}
          </h3>

          <p>
            {methods.find(
              method=>method[0]===item.payment_method
            )?.[1]||item.payment_method}
            {' | Proposed date: '+item.proposed_payment_date}
          </p>

          <div
          className={
            transaction?.settlement
              ?'veridian-notification--completed'
              :item.approval_available||
                row.transaction_recording_available||
                transaction?.settlement_confirmation_available
                ?'veridian-notification--action-required'
                :'veridian-notification--awaiting-others'
          }>
          <strong>{
            transaction?.settlement
              ?'Completed - Fictional settlement confirmed'
              :item.approval_available
                ?'Action Required - Review payment preparation'
                :row.transaction_recording_available
                  ?'Action Required - Record payment transaction'
                  :transaction?.settlement_confirmation_available
                    ?'Action Required - Review bank settlement'
                    :!item.approval
                      ?'Awaiting Others - Independent payment approval'
                      :transaction
                        ?'Awaiting Others - Independent settlement confirmation'
                        :'Awaiting Others - Authorized transaction recording'
          }</strong>
        </div>

        <p>Prepared by {item.preparer_role}.</p>
          <p>{item.explanation}</p>

          {item.approval
            ?<p>
              Independently approved by
              {' '+item.approval.reviewer_role}.
            </p>
            :<p>Awaiting independent payment approval.</p>
          }

          {item.approval_available&&
            <button type="button" disabled={busy}
              onClick={()=>begin('approve',item)}>
              Review payment preparation
            </button>
          }

          {row.transaction_recording_available&&
            <button type="button" disabled={busy}
              onClick={()=>begin('record',item)}>
              Record payment transaction
            </button>
          }

          {transaction&&<div
            className="management-review-6117A">

            <strong>Recorded fictional transaction</strong>

            <p>
              Reference: {transaction.transaction_reference}
            </p>

            <p>
              Payment date: {transaction.payment_date}
            </p>

            <p>
              Evidence reference: {transaction.supporting_reference}
            </p>

            <p>
              Recorded by {transaction.recorder_role}.
            </p>

            {transaction.settlement
              ?<>
                <p>
                  <strong>Fictional settlement confirmed.</strong>
                </p>

                <p>
                  Confirmed by
                  {' '+transaction.settlement.reviewer_role}.
                </p>

                <p>
                  Settlement date:
                  {' '+transaction.settlement.settlement_date}
                </p>

                <p>
                  Bank reference:
                  {' '+transaction.settlement.bank_reference}
                </p>

                <p>
                  Evidence reference:
                  {' '+transaction.settlement.supporting_reference}
                </p>
              </>
              :<p>
                Awaiting independent settlement confirmation.
              </p>
            }

            {transaction.settlement_confirmation_available&&
              <button type="button" disabled={busy}
                onClick={()=>begin('confirm',item)}>
                Review bank settlement
              </button>
            }

          </div>}

        </section>;
      })}

      {operation&&available&&<form
        key={operation+':'+(selection?.preparationId||'')}
        style={{
          border:'2px solid #087F75',
          borderRadius:8,
          padding:16,
          marginTop:18,
        }}
        onSubmit={event=>{
          event.preventDefault();
          void submit();
        }}>

        <h3>{actionTitles[operation]}</h3>

        <p><strong>Invoice {invoiceNumber}</strong></p>

        {payment&&<>
          <p>
            Payment reference: {payment.preparation_reference}
          </p>

          <p>
            Amount: <strong>{money(payment.amount)}</strong>
          </p>

          <p>Payment method: {payment.payment_method}</p>

          <p>Proposed date: {payment.proposed_payment_date}</p>

          <p>Prepared by {payment.preparer_role}.</p>

          <p>{payment.explanation}</p>
        </>}

        {operation==='prepare'&&<>

          <label>
            Payment amount
            <input type="number"
              min="0.01"
              max={data.preparation.available_to_prepare}
              step="0.01"
              required
              disabled={busy}
              value={amount}
              onChange={event=>setAmount(event.target.value)}
            />
          </label>

          <label>
            Payment method
            <select required
              value={method}
              disabled={busy}
              onChange={event=>setMethod(event.target.value)}>

              <option value="">Select payment method</option>

              {methods.map(([value,label])=>
                <option key={value} value={value}>
                  {label}
                </option>
              )}

            </select>
          </label>

        </>}

        {operation!=='approve'&&<>

          <label>
            {operation==='prepare'
              ?'Proposed payment date'
              :operation==='record'
                ?'Payment transaction date'
                :'Bank settlement date'}

            <input type="date"
              required
              value={date}
              min={operation==='prepare'
                ?today()
                :operation==='record'
                  ?payment?.proposed_payment_date
                  :tx?.payment_date}
              max={operation==='prepare'?undefined:today()}
              disabled={busy}
              onChange={event=>setDate(event.target.value)}
            />
          </label>

          <label>
            {operation==='prepare'
              ?'Payment preparation reference'
              :operation==='record'
                ?'Transaction reference'
                :'Bank transaction reference'}

            <input required maxLength={150}
              value={reference}
              disabled={busy}
              onChange={event=>setReference(event.target.value)}
            />
          </label>

        </>}

        {(operation==='record'||operation==='confirm')&&
          <label>
            Supporting evidence reference
            <input required maxLength={250}
              value={support}
              disabled={busy}
              onChange={event=>setSupport(event.target.value)}
            />
          </label>
        }

        {operation==='confirm'&&tx&&<>

          <p>Recorded by {tx.recorder_role}.</p>
          <p>Transaction: {tx.transaction_reference}</p>
          <p>Transaction date: {tx.payment_date}</p>
          <p>Transaction evidence: {tx.supporting_reference}</p>

        </>}

        {(operation==='prepare'||operation==='record')&&
          <label>
            Explanation
            <textarea required maxLength={2000}
              value={explanation}
              disabled={busy}
              onChange={event=>setExplanation(event.target.value)}
            />
          </label>
        }

        <label style={{
          display:'flex',
          flexDirection:'row',
          alignItems:'flex-start',
          gap:8,
          justifyContent:'flex-start',
        }}>
          <input type="checkbox"
            style={{width:16,minWidth:16,flexShrink:0}}
            checked={reviewed}
            disabled={busy}
            onChange={event=>setReviewed(event.target.checked)}
          />
          {operation==='confirm'
            ?'I examined the fictional bank evidence and confirm this transaction.'
            :'I reviewed the invoice and confirm the payment details.'}
        </label>

        <label style={{
          display:'flex',
          flexDirection:'row',
          alignItems:'flex-start',
          gap:8,
          justifyContent:'flex-start',
        }}>
          <input type="checkbox"
            style={{width:16,minWidth:16,flexShrink:0}}
            checked={fictional}
            disabled={busy}
            onChange={event=>setFictional(event.target.checked)}
          />
          This action is for fictional acceptance testing only.
        </label>

        <div style={{
          display:'flex',
          gap:10,
          flexWrap:'wrap',
          marginTop:12,
        }}>

          <button type="submit"
            disabled={
              busy||
              !reviewed||
              !fictional||
              (
                operation!=='approve'&&
                (!date||!reference.trim())
              )||
              (
                operation==='prepare'&&
                (!amount||!method||!explanation.trim())
              )||
              (
                operation==='record'&&
                (!support.trim()||!explanation.trim())
              )||
              (
                operation==='confirm'&&!support.trim()
              )
            }>
            {actionTitles[operation]}
          </button>

          <button type="button" className="quiet"
            disabled={busy}
            onClick={()=>setSelection(null)}>
            Cancel
          </button>

        </div>

      </form>}

    </>}

  </section>;
}
