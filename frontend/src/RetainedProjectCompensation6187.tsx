import { ProjectPayrollPreparation6189 } from './ProjectPayrollPreparation6189';
import {useEffect,useState} from 'react';

type API=<T>(
  path:string,method?:string,data?:unknown
)=>Promise<T>;

type Retained={
  evidence_id:string;
  evidence_digest:string;
  retained_by_role:string;
  retained_at:string;
  development_only:boolean;
  payroll_authorized:boolean;
  calculation:{
    calculation_digest:string;
    arrangement_version:number;
    compensation_total:string;
    company_profit:string;
  };
};

type Review={
  project_id:string;
  msr_id:string;
  development_only:boolean;
  retention_available:boolean;
  current_calculation_digest:string|null;
  retained_calculation:Retained|null;
  current_sources_match_retained:boolean;
  review_blocker:string|null;
  payroll_preparation_authorized:boolean;
  payroll_authorized:boolean;
  financial_posting_authorized:boolean;
  payment_release_authorized:boolean;
  operational_payability_established:boolean;
  project_completion_authorized:boolean;
  actual_expenses_verified:boolean;
  contract_execution_date_verified:boolean;
};

const endpoint='customer-payments/retain-project-compensation/';

export function RetainedProjectCompensation6187({
  api,projectId,msrId,calculationDigest,
}:{
  api:API;
  projectId:string;
  msrId:string;
  calculationDigest:string;
}){
  const [data,setData]=useState<Review|null>(null);
  const [confirmed,setConfirmed]=useState(false);
  const [busy,setBusy]=useState(false);
  const [error,setError]=useState('');

  function validate(result:Review){
    if(
      result.project_id!==projectId||
      result.msr_id!==msrId||
      result.development_only!==true||
      result.payroll_preparation_authorized!==false||
      result.payroll_authorized!==false||
      result.financial_posting_authorized!==false||
      result.payment_release_authorized!==false||
      result.operational_payability_established!==false||
      result.project_completion_authorized!==false||
      result.actual_expenses_verified!==false||
      result.contract_execution_date_verified!==false
    ){
      throw new Error('Compensation evidence requires review.');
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
  },[api,projectId,msrId,calculationDigest]);

  async function retain(){
    if(
      !data||!confirmed||busy||
      !data.retention_available||
      data.current_calculation_digest!==calculationDigest
    )return;

    setBusy(true);
    setError('');

    try{
      const result=validate(await api<Review>(
        endpoint,'POST',{
          project_id:projectId,
          msr_id:msrId,
          expected_calculation_digest:calculationDigest,
          fictional_confirmed:true,
        }
      ));

      if(!result.retained_calculation){
        throw new Error(
          'Retention not confirmed. Refresh before retrying.'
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
    border:'1px solid #D7E3E7',
    borderRadius:6,
  }}>
    <h3>Retain Project Compensation Calculation</h3>

    {error&&<p role="alert" className="error">{error}</p>}

    {!data&&!error&&<p>Loading retention status...</p>}

    {data&&<>
      {data.retained_calculation?
        <div style={{
          padding:12,
          borderLeft:'3px solid #087F75',
          background:'#F7F8F5',
        }}>
          <strong>Project compensation calculation retained</strong>
          <p>
            Retained by {data.retained_calculation.retained_by_role}
            {' on '}
            {data.retained_calculation.retained_at.slice(0,10)}.
          </p>
          <p>
            Compensation Arrangement
            {' '+data.retained_calculation.calculation.arrangement_version}
          </p>
          <p>
            Retained compensation: $
            {data.retained_calculation.calculation.compensation_total}
          </p>
          <p>
            Retained company profit: $
            {data.retained_calculation.calculation.company_profit}
          </p>
          <p>Original calculation permanently preserved.</p>

          <ProjectPayrollPreparation6189
            api={api}
            projectId={projectId}
            msrId={msrId}
            retainedId={data.retained_calculation.evidence_id}
          />


          {!data.current_sources_match_retained&&
            <p role="alert">
              Current sources differ from the retained calculation.
              Review required before payroll preparation.
            </p>
          }

          {data.review_blocker&&
            <p role="alert">{data.review_blocker}</p>
          }
        </div>
        :data.retention_available&&
          data.current_calculation_digest===calculationDigest?
          <>
            <p>
              Preserve these exact compensation amounts,
              approved terms and expense records.
            </p>
            <label className="customer-payment-confirm">
              <input type="checkbox"
                checked={confirmed}
                disabled={busy}
                onChange={event=>setConfirmed(event.target.checked)}
              />
              I confirm retention of this exact calculation
              for fictional acceptance only.
            </label>

            <button type="button"
              disabled={!confirmed||busy}
              onClick={()=>void retain()}>
              Retain compensation calculation
            </button>
          </>
          :<p>
            Refresh the approved calculation before retaining it.
          </p>
      }

      <p className="muted">
        Retention does not create an employee or contractor
        payroll liability or authorize payment.
      </p>
    </>}
  </section>;
}
