import { RetainedProjectCompensation6187 } from './RetainedProjectCompensation6187';
import {useEffect,useState} from 'react';

type API=<T>(
  path:string,method?:string,data?:unknown
)=>Promise<T>;

type Calculation={
  project_id:string;
  msr_id:string;
  expense_statement_id:string;
  calculation_digest:string;
  arrangement_version:number;
  arrangement_effective_date:string;
  reference_date:string;
  reference_date_is_fictional:boolean;
  development_only:boolean;
  approved_arrangement_selected:boolean;
  fictional_expenses_independently_approved:boolean;
  recipient_identities_resolved:boolean;
  calculation_retained:boolean;
  contract_execution_date_verified:boolean;
  actual_expenses_verified:boolean;
  operational_payability_established:boolean;
  payroll_authorized:boolean;
  financial_posting_authorized:boolean;
  payment_release_authorized:boolean;
  project_completion_authorized:boolean;
  retail_price:string;
  total_expenses:string;
  gross_profit:string;
  remaining_cashflow:string;
  compensation_total:string;
  company_profit:string;
  allocations:{
    identity_type:string;
    identity_id:string;
    recipient_name:string;
    basis:string;
    percentage:string;
    amount:string;
  }[];
};

function currency(value:string){
  return Number(value).toLocaleString('en-US',{
    style:'currency',currency:'USD',
  });
}

export function ApprovedProjectCompensation6182({
  api,projectId,msrId,statementId,
}:{
  api:API;
  projectId:string;
  msrId:string;
  statementId:string;
}){
  const [data,setData]=useState<Calculation|null>(null);
  const [loading,setLoading]=useState(true);
  const [error,setError]=useState('');
  const [revision,setRevision]=useState(0);

  useEffect(()=>{
    let active=true;

    setData(null);
    setLoading(true);
    setError('');

    void api<Calculation>(
      'customer-payments/approved-project-compensation/?project='+
      encodeURIComponent(projectId)
    ).then(result=>{
      if(!active)return;

      if(
        result.project_id!==projectId||
        result.msr_id!==msrId||
        result.expense_statement_id!==statementId||
        result.development_only!==true||
        result.reference_date_is_fictional!==true||
        result.approved_arrangement_selected!==true||
        result.fictional_expenses_independently_approved!==true||
        result.recipient_identities_resolved!==true||
        result.calculation_retained!==false||
        result.contract_execution_date_verified!==false||
        result.actual_expenses_verified!==false||
        result.operational_payability_established!==false||
        result.payroll_authorized!==false||
        result.financial_posting_authorized!==false||
        result.payment_release_authorized!==false||
        result.project_completion_authorized!==false
      ){
        throw new Error(
          'Approved compensation evidence requires review.'
        );
      }

      setData(result);
    }).catch(reason=>{
      if(active)setError((reason as Error).message);
    }).finally(()=>{
      if(active)setLoading(false);
    });

    return ()=>{active=false;};
  },[api,projectId,msrId,statementId,revision]);

  return <section style={{
    marginTop:16,
    padding:14,
    border:'1px solid #D7E3E7',
    borderRadius:6,
  }}>
    <h3>Approved Arrangement Calculation</h3>

    <p>
      Calculate compensation using independently approved
      fictional expenses and retained compensation terms.
    </p>

    <button type="button" disabled={loading}
      onClick={()=>setRevision(value=>value+1)}>
      Refresh approved calculation
    </button>

    {loading&&<p>Loading approved compensation...</p>}

    {error&&<p role="alert" className="error">{error}</p>}

    {data&&<>
      <p>
        <strong>
          Compensation Arrangement {data.arrangement_version}
        </strong>
        {' - Effective '+data.arrangement_effective_date}
      </p>

      <p>
        Fictional reference date: {data.reference_date}.
        Actual Contract execution date is not verified
        by this calculation.
      </p>

      <div className="management-summary-6117A">
        {[
          ['Retail price',data.retail_price],
          ['Approved fictional expenses',data.total_expenses],
          ['Gross profit',data.gross_profit],
          ['Remaining Cashflow',data.remaining_cashflow],
        ].map(([label,value])=>
          <div key={label}>
            <p>{label}</p>
            <strong>{currency(value)}</strong>
          </div>
        )}
      </div>

      <div style={{overflowX:'auto',marginTop:12}}>
        <table style={{
          width:'100%',
          borderCollapse:'collapse',
        }}>
          <thead>
            <tr style={{
              background:'#142B3B',
              color:'white',
            }}>
              {['Recipient','Classification','Basis','Rate','Amount']
                .map(label=>
                  <th key={label} style={{
                    padding:8,textAlign:'left',
                  }}>{label}</th>
                )}
            </tr>
          </thead>
          <tbody>
            {data.allocations.map(row=>
              <tr key={row.identity_type+':'+row.identity_id}
                style={{borderBottom:'1px solid #D7E3E7'}}>
                <td style={{padding:8}}>{row.recipient_name}</td>
                <td style={{padding:8}}>
                  {row.identity_type==='EMPLOYEE'
                    ?'Employee':'Independent contractor'}
                </td>
                <td style={{padding:8}}>
                  {row.basis==='GROSS_PROFIT'
                    ?'Gross profit':'Remaining Cashflow'}
                </td>
                <td style={{padding:8}}>
                  {Number(row.percentage)}%
                </td>
                <td style={{padding:8}}>
                  {currency(row.amount)}
                </td>
              </tr>
            )}
            <tr>
              <td colSpan={4} style={{padding:8}}>
                <strong>Total proposed compensation</strong>
              </td>
              <td style={{padding:8}}>
                <strong>{currency(data.compensation_total)}</strong>
              </td>
            </tr>
            <tr>
              <td colSpan={4} style={{padding:8}}>
                <strong>Company profit</strong>
              </td>
              <td style={{padding:8}}>
                <strong>{currency(data.company_profit)}</strong>
              </td>
            </tr>
          </tbody>
        </table>
      </div>

      <p>
        Approved terms used directly. No manually entered
        preview percentages were used.
      </p>

      <RetainedProjectCompensation6187
        key={data.calculation_digest}
        api={api}
        projectId={projectId}
        msrId={msrId}
        calculationDigest={data.calculation_digest}
      />

      <div className="management-review-6117A"
        style={{marginTop:12}}>
        <strong>Payroll not authorized</strong>
        <p>
          This calculation uses approved fictional records.
          Verified Contract execution, operational project
          completion and separate payroll approval remain required.
        </p>
        <p>No payroll liability has been created.</p>
      </div>
    </>}
  </section>;
}
