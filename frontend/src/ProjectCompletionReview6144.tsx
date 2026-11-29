import { RetainedReceipt6152 } from './RetainedReceipt6152';
import { useEffect, useState } from 'react';

type API = <T>(
  path:string,
  method?:string,
  data?:unknown
)=>Promise<T>;

type Props={
  api:API;
  projectId:string;
  msrId:string;
  initiallyExpanded?:boolean;
};

type Equipment={
  quantity:number;
  model_number:string;
  serial_number:string;
};

type Payment={
  payment_id:string;
  received_date:string;
  amount:string;
  payment_method:string;
};

type Distributor={
  allocation_id:string;
  invoice_number:string;
  original_verification_independent:boolean;
  current_reviewer_independent:boolean;
};

type Review={
  project_id:string;
  project_code:string;
  msr_id:string;
  msr_version:number;
  review_digest:string;
  payment_total:string;
  payment_rows:Payment[];
  equipment_rows:Equipment[];
  distributor_reviews:Distributor[];
  certificate_comparison:{
    provision_count:number;
    numbered_provisions_match:boolean;
    customer_identity_matches:boolean;
    provider_completion_matches:boolean;
    layout_exception:string;
    disclosure_exception:string;
  };
  eligible:boolean;
  existing_approval_id:string|null;
  development_only:boolean;
  receipt_issuance_authorized:boolean;
  project_completion_authorized:boolean;
};

type Retained={
  id:string;
  digest:string;
  reviewed_at:string;
  reviewed_by:string;
  status:string;
};

type ReviewResponse={
  review:Review;
  retained_approval:Retained|null;
  development_only:boolean;
  receipt_issuance_authorized:boolean;
  project_completion_authorized:boolean;
};

type ApprovalResponse={
  approval_id:string;
  approval_digest:string;
  development_only:boolean;
  receipt_issuance_authorized:boolean;
  project_completion_authorized:boolean;
};

const confirmations=[
  'I examined the original distributor invoice and confirmed the equipment identification.',
  'I compared the original and signed Completion Certificates and the DocuSign completion record.',
  'I acknowledge the sandbox header overlap and outdated disclosure email.',
  'I approve this evidence for fictional acceptance testing only.',
];

function money(value:string){
  return Number(value).toLocaleString('en-US',{
    style:'currency',
    currency:'USD',
  });
}

function localDate(value:string){
  const [year,month,day]=value.slice(0,10).split('-');
  return `${month}/${day}/${year}`;
}

export function ProjectCompletionReview6144({
  api,
  projectId,
  msrId,
  initiallyExpanded=false,
}:Props){
  const [expanded,setExpanded]=useState(initiallyExpanded);
  const [data,setData]=useState<ReviewResponse|null>(null);
  const [error,setError]=useState('');
  const [loading,setLoading]=useState(false);
  const [saving,setSaving]=useState(false);
  const [revision,setRevision]=useState(0);

  const [checked,setChecked]=useState<boolean[]>(
    confirmations.map(()=>false)
  );

  useEffect(()=>{
    setExpanded(false);
    setData(null);
    setError('');
    setChecked(confirmations.map(()=>false));
  },[projectId,msrId]);

  useEffect(()=>{
    if(!expanded)return;

    let active=true;

    setLoading(true);
    setData(null);
    setError('');

    void api<ReviewResponse>(
      'customer-payments/project-completion-review/?project='
      +encodeURIComponent(projectId)
    ).then(result=>{
      if(!active)return;

      if(
        result.review.project_id!==projectId ||
        result.review.msr_id!==msrId ||
        result.development_only!==true ||
        result.review.development_only!==true ||
        result.receipt_issuance_authorized!==false ||
        result.project_completion_authorized!==false ||
        result.review.receipt_issuance_authorized!==false ||
        result.review.project_completion_authorized!==false
      ){
        throw new Error(
          'Project completion review binding requires attention.'
        );
      }

      setData(result);
    }).catch(reason=>{
      if(active)setError((reason as Error).message);
    }).finally(()=>{
      if(active)setLoading(false);
    });

    return ()=>{active=false;};
  },[api,projectId,msrId,expanded,revision]);

  const review=data?.review;

  return <section className="historical-review-workspace-6131">
    <h2>Project Completion Review</h2>

    <p>
      Review the completed work, customer payments and
      supporting documents.
    </p>

    <button type="button"
      onClick={()=>setExpanded(value=>!value)}>
      {expanded
        ?'Close completion review'
        :'Open completion review'}
    </button>

    {expanded&&<>
      <p className="muted">
        Fictional acceptance test only.
        This review does not issue a Receipt or complete the project.
      </p>

      {loading&&<p>Loading project evidence...</p>}

      {error&&<p role="alert" className="error">{error}</p>}

      {review&&<div className="historical-review-card-6131">
        <strong>{review.project_code}</strong>

        <p>Approved MSR version {review.msr_version}</p>

        <h3>Customer payments</h3>

        <table style={{
      width:'100%',
      borderCollapse:'collapse',
      textAlign:'left',
    }}>
          <thead>
            <tr>
              <th style={{padding:"9px 12px",background:"#142B3B",color:"white"}}>Received</th>
              <th style={{padding:"9px 12px",background:"#142B3B",color:"white"}}>Payment method</th>
              <th style={{padding:"9px 12px",background:"#142B3B",color:"white"}}>Amount</th>
            </tr>
          </thead>
          <tbody>
            {review.payment_rows.map(payment=>
              <tr key={payment.payment_id}>
                <td style={{padding:"8px 12px",borderBottom:"1px solid #D7E3E7"}}>{localDate(payment.received_date)}</td>
                <td style={{padding:"8px 12px",borderBottom:"1px solid #D7E3E7"}}>{payment.payment_method}</td>
                <td style={{padding:"8px 12px",borderBottom:"1px solid #D7E3E7"}}>{money(payment.amount)}</td>
              </tr>
            )}
            <tr>
              <th colSpan={2}>Total fictional payments</th>
              <th style={{padding:"9px 12px",background:"#142B3B",color:"white"}}>{money(review.payment_total)}</th>
            </tr>
          </tbody>
        </table>

        <h3>Installed equipment</h3>

        <table style={{
      width:'100%',
      borderCollapse:'collapse',
      textAlign:'left',
    }}>
          <thead>
            <tr>
              <th style={{padding:"9px 12px",background:"#142B3B",color:"white"}}>Quantity</th>
              <th style={{padding:"9px 12px",background:"#142B3B",color:"white"}}>Model number</th>
              <th style={{padding:"9px 12px",background:"#142B3B",color:"white"}}>Serial number</th>
            </tr>
          </thead>
          <tbody>
            {review.equipment_rows.map(unit=>
              <tr key={unit.serial_number}>
                <td style={{padding:"8px 12px",borderBottom:"1px solid #D7E3E7"}}>{unit.quantity}</td>
                <td style={{padding:"8px 12px",borderBottom:"1px solid #D7E3E7"}}>{unit.model_number}</td>
                <td style={{padding:"8px 12px",borderBottom:"1px solid #D7E3E7"}}>{unit.serial_number}</td>
              </tr>
            )}
          </tbody>
        </table>

        <h3>Independent distributor invoice review</h3>

        {review.distributor_reviews.map(invoice=>
          <div key={invoice.allocation_id}>
            <p>Invoice: {invoice.invoice_number}</p>

            {!invoice.original_verification_independent&&
              <p>
                Original verification was performed by a
                participant in recording the invoice.
              </p>
            }

            <p>
              {invoice.current_reviewer_independent
                ?'You qualify as an independent reviewer.'
                :'A different authorized reviewer is required.'}
            </p>
          </div>
        )}

        <h3>Completion Certificate review</h3>

        <p>
          {review.certificate_comparison.provision_count}
          {' numbered agreement provisions match.'}
        </p>

        <p>Customer and project information matches.</p>
        <p>DocuSign sandbox completion evidence matches.</p>

        <div className="management-review-6117A">
          <strong>Known sandbox exceptions</strong>

          <p>
            {review.certificate_comparison.layout_exception}
          </p>

          <p>
            {review.certificate_comparison.disclosure_exception}
          </p>
        </div>

        <p>
          Examine the original distributor invoice, original
          and signed Certificates, and DocuSign Certificate of
          Completion before confirming your review.
        </p>

        <p className="muted">
          Source documents are retained internally.
          Distributor purchase costs must not be included
          in customer documents.
        </p>

        {data?.retained_approval?
          <div className="historical-review-retained-6131">
            <h3>Retained independent approval</h3>

            <p>Accepted with sandbox exceptions.</p>

            <p>
              Approved on {localDate(
                data.retained_approval.reviewed_at
              )}
            </p>

            <p>
              Reviewer record:
              {' '}{data.retained_approval.reviewed_by}
            </p>

            <p>
              No customer Receipt or project completion
              has been authorized.
            </p>
          </div>
          :review.eligible?
            <form className="historical-review-form-6131"
              onSubmit={event=>{
                event.preventDefault();

                if(
                  saving ||
                  !checked.every(Boolean)
                )return;

                setSaving(true);
                setError('');

                void api<ApprovalResponse>(
                  'customer-payments/project-completion-review/',
                  'POST',
                  {
                    project_id:projectId,
                    review_digest:review.review_digest,
                    distributor_examined:checked[0],
                    certificate_examined:checked[1],
                    exceptions_acknowledged:checked[2],
                    fictional_acceptance_confirmed:checked[3],
                  }
                ).then(result=>{
                  if(
                    !result.approval_id ||
                    !result.approval_digest ||
                    result.development_only!==true ||
                    result.receipt_issuance_authorized!==false ||
                    result.project_completion_authorized!==false
                  ){
                    throw new Error(
                      'Approval response requires review. Refresh before retrying.'
                    );
                  }

                  setChecked(confirmations.map(()=>false));

                  setRevision(value=>value+1);

                }).catch(reason=>{
                  setError((reason as Error).message);
                }).finally(()=>{
                  setSaving(false);
                });
              }}>

              <h3>Confirm independent review</h3>

              {confirmations.map((label,index)=>
                <label key={label}
                  className="customer-payment-confirm">
                  <input type="checkbox"
                    disabled={saving}
                    checked={checked[index]}
                    onChange={event=>{
                      const value=event.target.checked;

                      setChecked(current=>
                        current.map((item,position)=>
                          position===index?value:item
                        )
                      );
                    }}
                  />
                  {label}
                </label>
              )}

              <button type="submit"
                disabled={
                  saving ||
                  !checked.every(Boolean)
                }>
                {saving
                  ?'Saving approval...'
                  :'Approve independent evidence review'}
              </button>
            </form>
            :<p>
              Independent approval is not available
              to this reviewer.
            </p>
        }

        {data?.retained_approval?
          <RetainedReceipt6152
            key={projectId+':'+msrId}
            api={api}
            projectId={projectId}
            msrId={msrId}
          />
          :<>
            <h3>Final Customer Receipt</h3>
            <p>Independent evidence approval is required first.</p>
          </>
        }
      </div>}
    </>}
  </section>;
}
