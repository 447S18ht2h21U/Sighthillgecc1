import {useEffect,useState} from 'react';

import {
  ActionConfirmation6191,
  type ActionMessage6191,
} from './ActionConfirmation6191';

type API=<T>(
  path:string,method?:string,data?:unknown
)=>Promise<T>;

type Review={
  project_id:string;
  project_code:string;
  msr_id:string;
  preparation_id:string;
  preparer_role:string;
  review_digest:string;
  approval_available:boolean;
  current_sources_match_retained:boolean;
  fictional_payroll_review_approved:boolean;
  development_only:boolean;
  contract_execution_date_verified:boolean;
  actual_expenses_verified:boolean;
  operational_payability_established:boolean;
  independent_payroll_approval:boolean;
  payroll_authorized:boolean;
  employee_liability_created:boolean;
  contractor_liability_created:boolean;
  financial_posting_authorized:boolean;
  payment_release_authorized:boolean;
  project_completion_authorized:boolean;
  snapshot:{
    employee_total:string;
    contractor_total:string;
    combined_total:string;
  };
  retained_approval:{
    evidence_id:string;
    reviewer_role:string;
    approved_at:string;
  }|null;
};

const endpoint='customer-payments/project-payroll-approval/';

function money(value:string){
  return Number(value).toLocaleString('en-US',{
    style:'currency',currency:'USD',
  });
}


function payrollResponsibility7030(
  data:Pick<Review,
    'current_sources_match_retained'|
    'fictional_payroll_review_approved'|
    'retained_approval'|
    'approval_available'
  >
){
  if(
    data.current_sources_match_retained!==true ||
    typeof data.approval_available!=='boolean' ||
    typeof data.fictional_payroll_review_approved!=='boolean' ||
    data.fictional_payroll_review_approved!==
      Boolean(data.retained_approval) ||
    (data.approval_available && data.retained_approval)
  ){
    return {
      className:'veridian-notification--action-required',
      label:'Review Required - Payroll evidence requires reconciliation',
    };
  }

  if(
    data.fictional_payroll_review_approved===true &&
    data.retained_approval
  ){
    return {
      className:'veridian-notification--completed',
      label:'Completed - Fictional independent payroll review',
    };
  }

  if(data.approval_available===true){
    return {
      className:'veridian-notification--action-required',
      label:'Action Required - Review prepared project payroll',
    };
  }

  return {
    className:'veridian-notification--awaiting-others',
    label:'Awaiting Others - Independent payroll reviewer',
  };
}

export function IndependentPayrollApproval6191({
  api,projectId,msrId,preparationId,
}:{
  api:API;
  projectId:string;
  msrId:string;
  preparationId:string;
}){
  const [data,setData]=useState<Review|null>(null);
  const [reviewed,setReviewed]=useState(false);
  const [busy,setBusy]=useState(false);
  const [error,setError]=useState('');
  const [message,setMessage]=useState<ActionMessage6191|null>(null);

  function validate(result:Review){
    if(
      result.project_id!==projectId||
      result.msr_id!==msrId||
      result.preparation_id!==preparationId||
      result.development_only!==true||
      result.contract_execution_date_verified!==false||
      result.actual_expenses_verified!==false||
      result.operational_payability_established!==false||
      result.independent_payroll_approval!==false||
      result.payroll_authorized!==false||
      result.employee_liability_created!==false||
      result.contractor_liability_created!==false||
      result.financial_posting_authorized!==false||
      result.payment_release_authorized!==false||
      result.project_completion_authorized!==false||
      result.fictional_payroll_review_approved!==
        Boolean(result.retained_approval)
    ){
      throw new Error('Payroll approval evidence requires review.');
    }

    return result;
  }

  useEffect(()=>{
    let active=true;

    setData(null);
    setReviewed(false);
    setError('');
    setMessage(null);

    void api<Review>(
      endpoint+'?project='+encodeURIComponent(projectId)
    ).then(result=>{
      if(active)setData(validate(result));
    }).catch(reason=>{
      if(active)setError((reason as Error).message);
    });

    return ()=>{active=false;};
  },[api,projectId,msrId,preparationId]);

  async function approve(){
    if(!data||!reviewed||busy||!data.approval_available)return;

    setBusy(true);
    setError('');
    setMessage(null);

    try{
      const result=validate(await api<Review>(
        endpoint,'POST',{
          project_id:projectId,
          msr_id:msrId,
          expected_review_digest:data.review_digest,
          reviewed:true,
          fictional_confirmed:true,
        }
      ));

      if(!result.retained_approval){
        throw new Error(
          'Approval not confirmed. Refresh before retrying.'
        );
      }

      setData(result);
      setReviewed(false);

      setMessage({
        kind:'success',
        title:'Fictional payroll review approved successfully',
        project:result.project_code,
        detail:'Total compensation reviewed: '+
          money(result.snapshot.combined_total)+
          '. Approved by '+result.retained_approval.reviewer_role+'.',
        next:'Review the approved preparation in Payroll when integrated. Actual payments remain blocked.',
      });
    }catch(reason){
      const detail=(reason as Error).message;

      setError(detail);

      setMessage({
        kind:'error',
        title:'Payroll review could not be confirmed',
        project:data.project_code,
        detail,
        next:'Refresh the project and review its approval status before retrying.',
      });
    }finally{
      setBusy(false);
    }
  }

  return <section style={{
    marginTop:16,
    padding:14,
    background:'#FFFFFF',
    border:'1px solid #829DAA',
    borderRadius:6,
  }}>
    {data&&!error&&(()=>{
      const responsibility=payrollResponsibility7030(data);

      return <div
        aria-label="Payroll review responsibility"
        className={responsibility.className}
        style={{margin:'12px 0'}}>
        <strong>{responsibility.label}</strong>
        <p style={{margin:'6px 0 0'}}>
          This status describes fictional payroll review only.
          It does not authorize payroll payment or financial posting.
        </p>
      </div>;
    })()}


    <ActionConfirmation6191
      message={message}
      onDismiss={()=>setMessage(null)}
    />

    <h3>Independent Payroll Approval</h3>

    {error&&<p role="alert" className="error">{error}</p>}

    {!data&&!error&&<p>Loading independent payroll review...</p>}

    {data&&<>
      <p>Prepared by: {data.preparer_role}</p>

      <p>
        Employee compensation: {money(data.snapshot.employee_total)}
      </p>

      <p>
        Independent contractor compensation:
        {' '+money(data.snapshot.contractor_total)}
      </p>

      <p>
        <strong>
          Total proposed compensation:
          {' '+money(data.snapshot.combined_total)}
        </strong>
      </p>

      {data.retained_approval?
        <div style={{
          padding:14,
          background:'#F7F8F5',
          borderLeft:'4px solid #087F75',
        }}>
          <strong>Fictional payroll independently approved</strong>

          <p>
            Approved by {data.retained_approval.reviewer_role}
            {' on '}
            {data.retained_approval.approved_at.slice(0,10)}.
          </p>

          <p>Original payroll preparation permanently preserved.</p>
        </div>
        :!data.current_sources_match_retained?
          <div style={{
            background:'#FFF2D8',
            color:'#142B3B',
            padding:12,
          }}>
            Financial sources require review before approval.
          </div>
          :data.approval_available?
            <>
              <label className="customer-payment-confirm">
                <input type="checkbox"
                  checked={reviewed}
                  disabled={busy}
                  onChange={event=>setReviewed(event.target.checked)}
                />
                I independently reviewed these exact compensation
                amounts and approve them for fictional acceptance only.
              </label>

              <button type="button"
                disabled={!reviewed||busy}
                onClick={()=>void approve()}>
                Approve fictional payroll
              </button>
            </>
            :<div style={{
              background:'#FFF2D8',
              color:'#142B3B',
              padding:12,
              borderRadius:5,
            }}>
              Awaiting independent approval by
              {' '+(data.preparer_role==='CEO'?'Comptroller':'CEO')}.
              You cannot approve your own preparation.
            </div>
      }

      {data.retained_approval&&!data.current_sources_match_retained&&
        <p role="alert">
          Current financial sources differ from the approved preparation.
          Further review is required.
        </p>
      }

      <p className="muted">
        Fictional review only. No actual payroll, contractor payment
        or financial posting is authorized.
      </p>
    </>}
  </section>;
}
