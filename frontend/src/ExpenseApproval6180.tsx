import { DistributorInvoiceViewer6184 } from './DistributorInvoiceViewer6184';
import {useEffect,useState} from 'react';

type API=<T>(
  path:string,method?:string,data?:unknown
)=>Promise<T>;

type Review={
  project_id:string;
  msr_id:string;
  statement_id:string;
  preparer_role:string;
  review_digest:string;
  approval_available:boolean;
  development_only:boolean;
  actual_expenses_verified:boolean;
  payroll_authorized:boolean;
  financial_posting_authorized:boolean;
  payment_release_authorized:boolean;
  project_completion_authorized:boolean;
  fictional_expenses_independently_approved:boolean;
  calculation:{
    retail_price:string;
    total_expenses:string;
    gross_profit:string;
    expenses:Record<string,string>;
  };
  retained_approval:{
    reviewer_role:string;
    approved_at:string;
    evidence_id:string;
  }|null;
};

const endpoint='customer-payments/project-expense-approval/';

const labels:Record<string,string>={
  equipment:'Equipment',
  materials:'Materials',
  marketing:'Marketing',
  master_electrician:'Master Electrician',
  installation_manager:'Installation Manager',
  installation:'Installation',
  back_office:'Back Office',
};

function money(value:string){
  return Number(value).toLocaleString('en-US',{
    style:'currency',currency:'USD',
  });
}

export function ExpenseApproval6180({
  api,projectId,msrId,statementId,
}:{
  api:API;
  projectId:string;
  msrId:string;
  statementId:string;
}){
  const [data,setData]=useState<Review|null>(null);
  const [reviewed,setReviewed]=useState(false);
  const [busy,setBusy]=useState(false);
  const [error,setError]=useState('');

  function validate(result:Review){
    if(
      result.project_id!==projectId||
      result.msr_id!==msrId||
      result.statement_id!==statementId||
      result.development_only!==true||
      result.actual_expenses_verified!==false||
      result.payroll_authorized!==false||
      result.financial_posting_authorized!==false||
      result.payment_release_authorized!==false||
      result.project_completion_authorized!==false
    ){
      throw new Error(
        'Expense approval evidence requires review.'
      );
    }

    return result;
  }

  useEffect(()=>{
    let active=true;

    setData(null);
    setReviewed(false);
    setError('');

    void api<Review>(
      endpoint+'?project='+encodeURIComponent(projectId)
    ).then(result=>{
      if(active)setData(validate(result));
    }).catch(reason=>{
      if(active)setError((reason as Error).message);
    });

    return ()=>{active=false;};
  },[api,projectId,msrId,statementId]);

  async function approve(){
    if(!data||!reviewed||busy||!data.approval_available)return;

    setBusy(true);
    setError('');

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
    <h3>Independent Expense Approval</h3>

    {error&&<p role="alert" className="error">{error}</p>}

    {!data&&!error&&<p>Loading expense review...</p>}

    {data&&<>
      <div
          className={
            typeof data.approval_available!=='boolean'||
            typeof data.fictional_expenses_independently_approved!=='boolean'||
            data.fictional_expenses_independently_approved!==
              Boolean(data.retained_approval)||
            (data.retained_approval&&data.approval_available)
              ?'veridian-notification--action-required'
              :data.retained_approval
                ?'veridian-notification--completed'
                :data.approval_available
                  ?'veridian-notification--action-required'
                  :'veridian-notification--awaiting-others'
          }>
          <strong>{
            typeof data.approval_available!=='boolean'||
            typeof data.fictional_expenses_independently_approved!=='boolean'||
            data.fictional_expenses_independently_approved!==
              Boolean(data.retained_approval)||
            (data.retained_approval&&data.approval_available)
              ?'Review Required - Expense approval evidence'
              :data.retained_approval
                ?'Completed - Fictional independent expense approval'
                :data.approval_available
                  ?'Action Required - Review project expenses'
                  :'Awaiting Others - Independent expense reviewer'
          }</strong>
        </div>

        <p>Prepared by: {data.preparer_role}</p>

      <table style={{width:'100%',borderCollapse:'collapse'}}>
        <thead>
          <tr style={{background:'#142B3B',color:'white'}}>
            <th style={{padding:8,textAlign:'left'}}>
              Project expense
            </th>
            <th style={{padding:8,textAlign:'right'}}>
              Amount
            </th>
          </tr>
        </thead>
        <tbody>
          {Object.entries(data.calculation.expenses).map(
            ([key,value])=>
              <tr key={key} style={{
                borderBottom:'1px solid #829DAA',
              }}>
                <td style={{padding:8}}>{labels[key]||key}</td>
                <td style={{padding:8,textAlign:'right'}}>
                  {money(value)}
                </td>
              </tr>
          )}
          <tr>
            <td style={{padding:8}}>
              <strong>Total project expenses</strong>
            </td>
            <td style={{padding:8,textAlign:'right'}}>
              <strong>{money(data.calculation.total_expenses)}</strong>
            </td>
          </tr>
        </tbody>
      </table>

      <DistributorInvoiceViewer6184
        api={api}
        projectId={projectId}
        msrId={msrId}
      />

      <p>
        Retail price: {money(data.calculation.retail_price)}
      </p>

      <p>
        <strong>
          Gross profit: {money(data.calculation.gross_profit)}
        </strong>
      </p>

      {data.retained_approval?
        <div style={{
          padding:12,
          borderLeft:'3px solid #087F75',
          background:'#F7F8F5',
        }}>
          <strong>Fictional expenses independently approved</strong>
          <p>
            Approved by {data.retained_approval.reviewer_role}
            {' on '}{data.retained_approval.approved_at.slice(0,10)}.
          </p>
          <p>Original expense statement preserved.</p>
        </div>
        :data.approval_available?
          <>
            <label className="customer-payment-confirm">
              <input type="checkbox"
                checked={reviewed}
                disabled={busy}
                onChange={event=>setReviewed(event.target.checked)}
              />
              I independently reviewed these exact expenses
              and approve them for fictional acceptance only.
            </label>

            <button type="button"
              disabled={!reviewed||busy}
              onClick={()=>void approve()}>
              Approve project expenses
            </button>
          </>
          :<p>
            Independent approval by the other financial role
            is required.
          </p>
      }

      <p className="muted">
        Fictional expense approval does not establish actual
        company expenses, authorize payroll or release payments.
      </p>
    </>}
  </section>;
}
