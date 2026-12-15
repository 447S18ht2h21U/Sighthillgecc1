import {useEffect,useRef,useState} from 'react';

type API=<T>(
  path:string,method?:string,data?:unknown
)=>Promise<T>;

type PreviousPayment={
  amount:string;
  payment_reference:string;
  payment_date:string;
  supporting_reference:string;
  fictional_confirmed:boolean;
};

type Entry={
  source_reference:string;
  source_digest:string;
  vendor_identity:string;
  vendor_identity_evidence:string;
  previous_payments:PreviousPayment[];
  payment_history_reference:string;
  payment_history_reviewed:boolean;
  payment_due_date:string|null;
  payment_terms_reference:string|null;
};

type SourceRow={
  source_reference:string;
  source_digest:string;
  approved_expense_amount:string;
  source_binding:{
    vendor:string|null;
    vendor_reference:string;
    source_kind:string;
    document_sha256:string;
  };
};

type BalanceRow={
  source_reference:string;
  vendor_identity:string;
  vendor_reference:string;
  approved_expense_amount:string;
  previously_paid_fictional:string;
  outstanding_fictional:string;
  payment_due_date:string|null;
  payment_terms_reference:string|null;
  vendor_identity_evidence:string;
  payment_history_reference:string;
  previous_payments:PreviousPayment[];
};

type Review={
  project_id:string;
  msr_id:string;
  prepared:boolean;
  approved:boolean;
  preparation_digest:string|null;
  approval_available:boolean;
  inventory:{
    rows:BalanceRow[];
    approved_expenses:string;
    previously_paid_fictional:string;
    outstanding_fictional:string;
  }|null;
  development_only:boolean;
  financial_posting_authorized:boolean;
};

type Report={
  actor_role:string;
  project_id:string;
  project_code:string;
  msr_id:string;
  source:{
    project_id:string;
    msr_id:string;
    accounts_payable_source_digest:string;
    approved_noncompensation_expenses:string;
    source_rows:SourceRow[];
  };
  review:Review;
  development_only:boolean;
  financial_posting_authorized:boolean;
  actual_payment_authorized:boolean;
};

const endpoint=
  'shared-financial-reporting/vendor-balances/';

function cents(value:string):bigint{

  if(!/^\d{1,16}\.\d{2}$/.test(value)){
    throw new Error('Enter a valid amount with two decimal places.');
  }

  return BigInt(value.replace('.',''));
}

function money(value:string):string{

  const total=cents(value);

  return '$'+(total/100n).toLocaleString('en-US')+
    '.'+(total%100n).toString().padStart(2,'0');
}

function digest(value:string|null):boolean{
  return typeof value==='string'&&
    /^[a-f0-9]{64}$/.test(value);
}

function validate(
  report:Report,
  projectId:string,
):Report{

  if(
    report.project_id!==projectId||
    !['CEO','COMPTROLLER'].includes(report.actor_role)||
    report.development_only!==true||
    report.financial_posting_authorized!==false||
    report.actual_payment_authorized!==false||
    report.source.project_id!==projectId||
    report.source.msr_id!==report.msr_id||
    report.review.project_id!==projectId||
    report.review.msr_id!==report.msr_id||
    report.review.development_only!==true||
    report.review.financial_posting_authorized!==false||
    !digest(report.source.accounts_payable_source_digest)||
    !Array.isArray(report.source.source_rows)||
    report.source.source_rows.length===0||
    typeof report.review.prepared!=='boolean'||
    typeof report.review.approved!=='boolean'||
    typeof report.review.approval_available!=='boolean'
  ){
    throw new Error('Vendor reconciliation source requires review.');
  }

  const seen=new Set<string>();

  let total=0n;

  for(const row of report.source.source_rows){

    if(
      !row.source_reference||
      seen.has(row.source_reference)||
      !digest(row.source_digest)||
      !digest(row.source_binding.document_sha256)
    ){
      throw new Error('Vendor source identification differs.');
    }

    seen.add(row.source_reference);

    total+=cents(row.approved_expense_amount);
  }

  if(total!==cents(
    report.source.approved_noncompensation_expenses
  )){
    throw new Error('Approved vendor expenses do not reconcile.');
  }

  const review=report.review;

  if(review.approved&&!review.prepared){
    throw new Error('Vendor approval lacks preparation.');
  }

  if(review.prepared){

    if(
      !review.inventory||
      !digest(review.preparation_digest)||
      !Array.isArray(review.inventory.rows)
    ){
      throw new Error('Prepared reconciliation requires review.');
    }

    const inventory=review.inventory;

    if(
      cents(inventory.approved_expenses)!==total||
      cents(inventory.previously_paid_fictional)+
        cents(inventory.outstanding_fictional)!==total
    ){
      throw new Error('Prepared vendor balances do not reconcile.');
    }

  }else if(
    review.inventory!==null||
    review.approval_available
  ){
    throw new Error('Unexpected vendor approval status.');
  }

  return report;
}

function initialEntry(row:SourceRow):Entry{

  return {
    source_reference:row.source_reference,
    source_digest:row.source_digest,
    vendor_identity:row.source_binding.vendor||'',
    vendor_identity_evidence:'',
    previous_payments:[],
    payment_history_reference:'',
    payment_history_reviewed:false,
    payment_due_date:null,
    payment_terms_reference:null,
  };
}

function outstanding(row:SourceRow,entry:Entry):bigint|null{

  try{

    const total=cents(row.approved_expense_amount);

    const paid=entry.previous_payments.reduce(
      (sum,payment)=>sum+cents(payment.amount),
      0n,
    );

    if(paid>total)return null;

    return total-paid;

  }catch{

    return null;
  }
}

function decimal(value:bigint):string{

  return (value/100n).toString()+
    '.'+(value%100n).toString().padStart(2,'0');
}

export function VendorBalanceReconciliation7945({
  api,projectId,
}:{
  api:API;
  projectId:string;
}){

  const apiRef=useRef(api);
  apiRef.current=api;

  const busyRef=useRef(false);

  const [report,setReport]=useState<Report|null>(null);
  const [entries,setEntries]=useState<Entry[]>([]);
  const [loading,setLoading]=useState(true);
  const [busy,setBusy]=useState(false);
  const [reviewed,setReviewed]=useState(false);
  const [confirmed,setConfirmed]=useState(false);
  const [error,setError]=useState('');
  const [message,setMessage]=useState('');
  const [revision,setRevision]=useState(0);

  useEffect(()=>{

    let active=true;

    setLoading(true);
    setReport(null);
    setEntries([]);
    setReviewed(false);
    setConfirmed(false);
    setError('');

    const query=new URLSearchParams({
      project_id:projectId,
    });

    void apiRef.current<Report>(
      endpoint+'?'+query.toString()
    ).then(raw=>{

      const result=validate(raw,projectId);

      if(active){
        setReport(result);
        setEntries(
          result.source.source_rows.map(initialEntry)
        );
      }

    }).catch(reason=>{

      if(active)setError(
        reason instanceof Error
          ?reason.message
          :'Unable to retrieve vendor reconciliation.'
      );

    }).finally(()=>{

      if(active)setLoading(false);

    });

    return ()=>{active=false;};

  },[projectId,revision]);

  function update(index:number,values:Partial<Entry>){

    setEntries(previous=>previous.map(
      (entry,i)=>i===index
        ?{...entry,...values}
        :entry
    ));

    setReviewed(false);
    setConfirmed(false);
  }

  function updatePayment(
    index:number,
    paymentIndex:number,
    values:Partial<PreviousPayment>,
  ){

    const payments=entries[index].previous_payments.map(
      (payment,i)=>i===paymentIndex
        ?{...payment,...values}
        :payment
    );

    update(index,{previous_payments:payments});
  }

  async function submit(operation:'prepare'|'approve'){

    if(
      !report||
      busyRef.current||
      !reviewed||
      !confirmed
    )return;

    setError('');
    setMessage('');

    const common={
      operation,
      project_id:projectId,
      reviewed:true,
      fictional_confirmed:true,
    };

    let payload:Record<string,unknown>;

    try{

      if(operation==='prepare'){

        if(
          report.actor_role!=='COMPTROLLER'||
          report.review.prepared
        ){
          throw new Error(
            'Vendor balance preparation is not available.'
          );
        }

        const preparedEntries=entries.map((entry,index)=>{

          const remaining=outstanding(
            report.source.source_rows[index],
            entry,
          );

          if(
            remaining===null||
            !entry.vendor_identity.trim()||
            !entry.vendor_identity_evidence.trim()||
            !entry.payment_history_reference.trim()||
            !entry.payment_history_reviewed
          ){
            throw new Error(
              'Complete each vendor identity and payment history review.'
            );
          }

          for(const payment of entry.previous_payments){

            if(
              cents(payment.amount)<=0n||
              !payment.payment_reference.trim()||
              !payment.payment_date||
              !payment.supporting_reference.trim()||
              payment.fictional_confirmed!==true
            ){
              throw new Error(
                'Complete the supporting evidence for each previous payment.'
              );
            }
          }

          if(
            remaining>0n&&
            (
              !entry.payment_due_date||
              !entry.payment_terms_reference?.trim()
            )
          ){
            throw new Error(
              'Outstanding balances require a due date and payment terms.'
            );
          }

          return {
            ...entry,
            payment_due_date:
              remaining===0n?null:entry.payment_due_date,
            payment_terms_reference:
              remaining===0n?null:entry.payment_terms_reference,
          };
        });

        payload={
          ...common,
          expected_source_digest:
            report.source.accounts_payable_source_digest,
          entries:preparedEntries,
        };

      }else{

        if(
          report.review.approval_available!==true||
          !digest(report.review.preparation_digest)
        ){
          throw new Error(
            'Independent vendor approval is not available.'
          );
        }

        payload={
          ...common,
          expected_preparation_digest:
            report.review.preparation_digest,
        };
      }

    }catch(reason){

      setError((reason as Error).message);
      return;
    }

    busyRef.current=true;
    setBusy(true);

    try{

      const result=await apiRef.current<{
        actor_role:string;
        project_id:string;
        review:Review;
        development_only:boolean;
        financial_posting_authorized:boolean;
        actual_payment_authorized:boolean;
      }>(endpoint,'POST',payload);

      if(
        result.project_id!==projectId||
        result.actor_role!==report.actor_role||
        result.development_only!==true||
        result.financial_posting_authorized!==false||
        result.actual_payment_authorized!==false||
        result.review.project_id!==projectId||
        result.review.msr_id!==report.msr_id||
        result.review.prepared!==true||
        result.review.approved!==(operation==='approve')
      ){
        throw new Error(
          'Transaction response requires review. Refresh before retrying.'
        );
      }

      setMessage(operation==='prepare'
        ?'Vendor balances recorded. Independent approval is now required.'
        :'Vendor balances independently approved.');

      setRevision(value=>value+1);

    }catch(reason){

      setError(
        reason instanceof Error
          ?reason.message
          :'Vendor reconciliation could not be completed.'
      );

    }finally{

      busyRef.current=false;
      setBusy(false);
    }
  }

  const canPrepare=Boolean(
    report&&
    report.actor_role==='COMPTROLLER'&&
    !report.review.prepared
  );

  return <section
    className="management-section-6113"
    aria-label="Project vendor reconciliation">

    <h2>Vendor Balance Reconciliation</h2>

    <p>
      Establish previous payments, remaining balances and
      payment terms using approved project expense records.
    </p>

    <p className="muted">
      Fictional development records. Reconciliation does
      not authorize a vendor payment or financial posting.
    </p>

    {loading&&<p role="status">
      Retrieving approved vendor expense information...
    </p>}

    {error&&<p role="alert" className="error">
      {error}
    </p>}

    {message&&<p role="status">{message}</p>}

    <button type="button" className="quiet"
      disabled={loading||busy}
      onClick={()=>setRevision(value=>value+1)}>
      Refresh reconciliation
    </button>

    {report&&<>

      <h3>{report.project_code}</h3>

      <p>
        Approved vendor expenses:
        {' '}<strong>{money(
          report.source.approved_noncompensation_expenses
        )}</strong>
      </p>

      {canPrepare&&
        <fieldset disabled={busy}>
          <legend>Reconcile vendor expense documents</legend>

          {report.source.source_rows.map((row,index)=>{

            const entry=entries[index];

            if(!entry)return null;

            const remaining=outstanding(row,entry);

            return <section
              key={row.source_reference}
              className="management-section-6113">

              <h4>{row.source_binding.vendor_reference}</h4>

              <p>
                Approved expense:
                {' '}{money(row.approved_expense_amount)}
              </p>

              <label>
                Vendor name
                <input value={entry.vendor_identity}
                  readOnly={Boolean(row.source_binding.vendor)}
                  onChange={event=>update(index,{
                    vendor_identity:event.target.value,
                  })}/>
              </label>

              <label>
                Vendor identity evidence
                <input value={entry.vendor_identity_evidence}
                  onChange={event=>update(index,{
                    vendor_identity_evidence:event.target.value,
                  })}/>
              </label>

              <label>
                Payment history reference
                <input value={entry.payment_history_reference}
                  onChange={event=>update(index,{
                    payment_history_reference:event.target.value,
                  })}/>
              </label>

              <h4>Previous payments</h4>

              {entry.previous_payments.length===0&&
                <p>No previous payments entered.</p>}

              {entry.previous_payments.map((payment,paymentIndex)=>
                <fieldset key={paymentIndex}>

                  <legend>
                    Previous payment {paymentIndex+1}
                  </legend>

                  <label>
                    Amount
                    <input inputMode="decimal"
                      value={payment.amount}
                      onChange={event=>updatePayment(
                        index,paymentIndex,{
                          amount:event.target.value,
                        }
                      )}/>
                  </label>

                  <label>
                    Payment reference
                    <input value={payment.payment_reference}
                      onChange={event=>updatePayment(
                        index,paymentIndex,{
                          payment_reference:event.target.value,
                        }
                      )}/>
                  </label>

                  <label>
                    Payment date
                    <input type="date"
                      value={payment.payment_date}
                      onChange={event=>updatePayment(
                        index,paymentIndex,{
                          payment_date:event.target.value,
                        }
                      )}/>
                  </label>

                  <label>
                    Supporting evidence reference
                    <input value={payment.supporting_reference}
                      onChange={event=>updatePayment(
                        index,paymentIndex,{
                          supporting_reference:event.target.value,
                        }
                      )}/>
                  </label>

                  <label>
                    <input type="checkbox"
                      checked={payment.fictional_confirmed}
                      onChange={event=>updatePayment(
                        index,paymentIndex,{
                          fictional_confirmed:event.target.checked,
                        }
                      )}/>
                    I confirm this fictional payment evidence.
                  </label>

                  <button type="button" className="quiet"
                    onClick={()=>update(index,{
                      previous_payments:
                        entry.previous_payments.filter(
                          (_,i)=>i!==paymentIndex
                        ),
                    })}>
                    Remove payment
                  </button>

                </fieldset>
              )}

              <button type="button" className="quiet"
                onClick={()=>update(index,{
                  previous_payments:[
                    ...entry.previous_payments,
                    {
                      amount:'',
                      payment_reference:'',
                      payment_date:'',
                      supporting_reference:'',
                      fictional_confirmed:false,
                    },
                  ],
                })}>
                Add previous payment
              </button>

              <label>
                <input type="checkbox"
                  checked={entry.payment_history_reviewed}
                  onChange={event=>update(index,{
                    payment_history_reviewed:event.target.checked,
                  })}/>
                I reviewed the complete payment history,
                including whether previous payments exist.
              </label>

              <p>
                Calculated remaining balance:
                {' '}<strong>{
                  remaining===null
                    ?'Requires review'
                    :money(decimal(remaining))
                }</strong>
              </p>

              {remaining!==null&&remaining>0n&&<>

                <label>
                  Payment due date
                  <input type="date"
                    value={entry.payment_due_date||''}
                    onChange={event=>update(index,{
                      payment_due_date:event.target.value,
                    })}/>
                </label>

                <label>
                  Payment terms reference
                  <input value={entry.payment_terms_reference||''}
                    onChange={event=>update(index,{
                      payment_terms_reference:event.target.value,
                    })}/>
                </label>

              </>}

            </section>;
          })}

        </fieldset>
      }

      {report.review.inventory&&
        <section>

          <h3>Prepared vendor balances</h3>

          <p>
            Status: {report.review.approved
              ?'Independently approved'
              :'Awaiting independent approval'}
          </p>

          {report.review.inventory.rows.map(row=>
            <section key={row.source_reference}
              className="management-section-6113">

              <h4>{row.vendor_identity}</h4>

              <p>Reference: {row.vendor_reference}</p>
              <p>Approved expense: {money(row.approved_expense_amount)}</p>
              <p>Previous payments: {money(row.previously_paid_fictional)}</p>
              <p>Remaining balance: {money(row.outstanding_fictional)}</p>
              <p>Due date: {row.payment_due_date||'Not applicable'}</p>
              <p>Payment terms: {row.payment_terms_reference||'Not applicable'}</p>
              <p>Vendor evidence: {row.vendor_identity_evidence}</p>
              <p>Payment history evidence: {row.payment_history_reference}</p>

              {row.previous_payments.map(payment=>
                <p key={payment.payment_reference}>
                  {money(payment.amount)}
                  {' - '}{payment.payment_date}
                  {' - '}{payment.payment_reference}
                  {' - '}{payment.supporting_reference}
                </p>
              )}

            </section>
          )}

          <p>
            Total outstanding:
            {' '}<strong>{money(
              report.review.inventory.outstanding_fictional
            )}</strong>
          </p>

        </section>
      }

      {(canPrepare||report.review.approval_available)&&
        <fieldset disabled={busy}>

          <legend>Confirm reconciliation</legend>

          <label>
            <input type="checkbox"
              checked={reviewed}
              onChange={event=>setReviewed(event.target.checked)}/>
            I reviewed the vendor balances and supporting information.
          </label>

          <label>
            <input type="checkbox"
              checked={confirmed}
              onChange={event=>setConfirmed(event.target.checked)}/>
            I confirm these are fictional development records.
          </label>

          <button type="button"
            disabled={!reviewed||!confirmed||busy}
            onClick={()=>void submit(
              canPrepare?'prepare':'approve'
            )}>
            {busy?'Recording reconciliation...':
              canPrepare
                ?'Submit for independent approval'
                :'Approve reconciled vendor balances'}
          </button>

        </fieldset>
      }

      {!canPrepare&&
        !report.review.approval_available&&
        !report.review.approved&&
        <p role="status">
          Awaiting the responsible management officer.
        </p>
      }

    </>}

  </section>;
}