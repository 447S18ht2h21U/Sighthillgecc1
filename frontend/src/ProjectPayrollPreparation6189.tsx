import { IndependentPayrollApproval6191 } from './IndependentPayrollApproval6191';
import {useEffect,useState} from 'react';

type API=<T>(
  path:string,method?:string,data?:unknown
)=>Promise<T>;

type Row={
  identity_type:string;
  identity_id:string;
  recipient_name:string;
  amount:string;
  payable:boolean;
};

type Snapshot={
  project_id:string;
  msr_id:string;
  retained_calculation_id:string;
  arrangement_version:number;
  employee_rows:Row[];
  contractor_rows:Row[];
  employee_total:string;
  contractor_total:string;
  combined_total:string;
  company_profit:string;
  development_only:boolean;
};

type Review={
  project_id:string;
  msr_id:string;
  snapshot:Snapshot;
  preparation_digest:string;
  preparation_available:boolean;
  current_sources_match_retained:boolean;
  retained_preparation:{
    evidence_id:string;
    preparer_role:string;
    prepared_at:string;
    status:string;
  }|null;
  blockers:string[];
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
};

const endpoint='customer-payments/project-payroll-preparation/';

function money(value:string){
  return Number(value).toLocaleString('en-US',{
    style:'currency',currency:'USD',
  });
}

export function ProjectPayrollPreparation6189({
  api,projectId,msrId,retainedId,
}:{
  api:API;
  projectId:string;
  msrId:string;
  retainedId:string;
}){
  const [data,setData]=useState<Review|null>(null);
  const [confirmed,setConfirmed]=useState(false);
  const [busy,setBusy]=useState(false);
  const [error,setError]=useState('');

  function validate(result:Review){
    if(
      result.project_id!==projectId||
      result.msr_id!==msrId||
      result.snapshot.project_id!==projectId||
      result.snapshot.msr_id!==msrId||
      result.snapshot.retained_calculation_id!==retainedId||
      result.development_only!==true||
      result.snapshot.development_only!==true||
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
      [...result.snapshot.employee_rows,
       ...result.snapshot.contractor_rows]
        .some(row=>row.payable!==false)
    ){
      throw new Error('Payroll preparation requires review.');
    }

    return result;
  }

  useEffect(()=>{
    let active=true;

    setData(null);
    setConfirmed(false);
    setError('');

    void api<Review>(
      endpoint+'?project='+encodeURIComponent(projectId)
    ).then(result=>{
      if(active)setData(validate(result));
    }).catch(reason=>{
      if(active)setError((reason as Error).message);
    });

    return ()=>{active=false;};
  },[api,projectId,msrId,retainedId]);

  async function prepare(){
    if(!data||!confirmed||busy||!data.preparation_available)return;

    setBusy(true);
    setError('');

    try{
      const result=validate(await api<Review>(
        endpoint,'POST',{
          project_id:projectId,
          msr_id:msrId,
          expected_preparation_digest:data.preparation_digest,
          fictional_confirmed:true,
        }
      ));

      if(!result.retained_preparation){
        throw new Error(
          'Preparation not confirmed. Refresh before retrying.'
        );
      }

      setData(result);
      setConfirmed(false);
    }catch(reason){
      setError((reason as Error).message);
    }finally{
      setBusy(false);
    }
  }

  return <section style={{
    marginTop:16,
    padding:14,
    border:'1px solid #829DAA',
    borderRadius:6,
  }}>
    <h3>Project Payroll Preparation</h3>

      {data&&!error&&<div
        className={
          data.current_sources_match_retained!==true||
          typeof data.preparation_available!=='boolean'||
          (data.retained_preparation&&data.preparation_available)
            ?'veridian-notification--action-required'
            :data.retained_preparation
              ?'veridian-notification--completed'
              :'veridian-notification--action-required'
        }
        style={{margin:'12px 0'}}>
        <strong>{
          data.current_sources_match_retained!==true||
          typeof data.preparation_available!=='boolean'||
          (data.retained_preparation&&data.preparation_available)
            ?'Review Required - Payroll preparation evidence'
            :data.retained_preparation
              ?'Completed - Fictional payroll preparation retained'
              :data.preparation_available
                ?'Action Required - Prepare project payroll'
                :'Review Required - Payroll preparation unavailable'
        }</strong>
        <p>
          Preparation does not authorize payroll payment.
          Independent payroll review remains a separate responsibility.
        </p>
      </div>}

    <p>
      Prepare project-based employee and independent contractor
      compensation for fictional financial review.
    </p>

    {error&&<p role="alert" className="error">{error}</p>}

    {!data&&!error&&<p>Loading payroll preparation...</p>}

    {data&&<>
      {[
        {
          title:'Employee compensation',
          rows:data.snapshot.employee_rows,
          total:data.snapshot.employee_total,
        },
        {
          title:'Independent contractor compensation',
          rows:data.snapshot.contractor_rows,
          total:data.snapshot.contractor_total,
        },
      ].map(group=>
        <div key={group.title} style={{marginBottom:16}}>
          <h4>{group.title}</h4>
          <table style={{
            width:'100%',
            borderCollapse:'collapse',
          }}>
            <thead>
              <tr style={{
                background:'#142B3B',
                color:'white',
              }}>
                <th style={{padding:8,textAlign:'left'}}>
                  Recipient
                </th>
                <th style={{padding:8,textAlign:'right'}}>
                  Proposed amount
                </th>
              </tr>
            </thead>
            <tbody>
              {group.rows.map(row=>
                <tr key={row.identity_id}
                  style={{borderBottom:'1px solid #829DAA'}}>
                  <td style={{padding:8}}>
                    {row.recipient_name}
                  </td>
                  <td style={{padding:8,textAlign:'right'}}>
                    {money(row.amount)}
                  </td>
                </tr>
              )}
              <tr>
                <td style={{padding:8}}>
                  <strong>Subtotal</strong>
                </td>
                <td style={{padding:8,textAlign:'right'}}>
                  <strong>{money(group.total)}</strong>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      )}

      <p>
        <strong>
          Total proposed compensation: {money(data.snapshot.combined_total)}
        </strong>
      </p>

      {!data.current_sources_match_retained&&
        <p role="alert">
          Current financial evidence requires review.
          Retained records remain preserved.
        </p>
      }

      {data.retained_preparation?
        <div style={{
          padding:12,
          borderLeft:'3px solid #087F75',
          background:'#F7F8F5',
        }}>
          <strong>Payroll preparation retained</strong>
          <p>
            Prepared by {data.retained_preparation.preparer_role}
            {' on '}
            {data.retained_preparation.prepared_at.slice(0,10)}.
          </p>
          <IndependentPayrollApproval6191
            api={api}
            projectId={projectId}
            msrId={msrId}
            preparationId={data.retained_preparation.evidence_id}
          />
        </div>
        :data.preparation_available?
          <>
            <label className="customer-payment-confirm">
              <input type="checkbox"
                checked={confirmed}
                disabled={busy}
                onChange={event=>setConfirmed(event.target.checked)}
              />
              I confirm these compensation amounts are
              for fictional payroll preparation only.
            </label>

            <button type="button"
              disabled={!confirmed||busy}
              onClick={()=>void prepare()}>
              Prepare project payroll
            </button>
          </>
          :<p>Payroll preparation requires review.</p>
      }

      <details style={{marginTop:12}}>
        <summary>Why payment is not authorized</summary>
        <ul>
          {data.blockers.map(blocker=>
            <li key={blocker}>{blocker}</li>
          )}
        </ul>
      </details>

      <p className="muted">
        Fictional preparation only. No employee payroll liability,
        contractor payable or payment authorization has been created.
      </p>
    </>}
  </section>;
}
