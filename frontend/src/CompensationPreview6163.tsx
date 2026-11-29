import {useEffect,useState} from 'react';

type API=<T>(
  path:string,method?:string,data?:unknown
)=>Promise<T>;

type Allocation={
  recipient_id:string;
  percentage:string;
  amount:string;
};

type Preview={
  project_id:string;
  msr_id:string;
  expense_statement_id:string;
  scenario:Record<string,string>;
  scenario_labels:Record<string,string>;
  development_only:boolean;
  scenario_only:boolean;
  compensation_plan_selected:boolean;
  employee_identities_verified:boolean;
  independent_expense_approval:boolean;
  payroll_authorized:boolean;
  financial_posting_authorized:boolean;
  payment_release_authorized:boolean;
  calculation:{
    retail_price:string;
    total_expenses:string;
    gross_profit:string;
    gross_profit_allocations:Allocation[]|null;
    cashflow:string|null;
    sales_associate_allocation:Allocation|null;
    company_profit:string|null;
    status:string;
  };
};

function currency(value:string|null){
  return value===null
    ?'Requires review'
    :Number(value).toLocaleString('en-US',{
      style:'currency',currency:'USD',
    });
}

const fields=[
  ['allocation_a_percentage','Doug'],
  ['allocation_b_percentage','Ryan'],
  ['sales_associate_percentage','Sales Associate'],
];

export function CompensationPreview6163({
  api,projectId,msrId,statementId,
}:{
  api:API;
  projectId:string;
  msrId:string;
  statementId:string;
}){
  const [rates,setRates]=useState<Record<string,string>>({
    allocation_a_percentage:'5',
    allocation_b_percentage:'15',
    sales_associate_percentage:'50',
  });

  const [requested,setRequested]=useState(rates);
  const [data,setData]=useState<Preview|null>(null);
  const [loading,setLoading]=useState(false);
  const [error,setError]=useState('');

  useEffect(()=>{
    let active=true;

    setLoading(true);
    setError('');
    setData(null);

    const query=new URLSearchParams({
      project:projectId,
      ...requested,
    });

    void api<Preview>(
      'customer-payments/compensation-preview/?'+query.toString()
    ).then(result=>{
      if(!active)return;

      if(
        result.project_id!==projectId||
        result.msr_id!==msrId||
        result.expense_statement_id!==statementId||
        result.development_only!==true||
        result.scenario_only!==true||
        result.compensation_plan_selected!==false||
        result.employee_identities_verified!==false||
        result.independent_expense_approval!==false||
        result.payroll_authorized!==false||
        result.financial_posting_authorized!==false||
        result.payment_release_authorized!==false
      ){
        throw new Error('Compensation preview requires review.');
      }

      setData(result);
    }).catch(reason=>{
      if(active)setError((reason as Error).message);
    }).finally(()=>{
      if(active)setLoading(false);
    });

    return ()=>{active=false;};
  },[api,projectId,msrId,statementId,requested]);

  const calculation=data?.calculation;

  const changed=fields.some(
    ([key])=>rates[key]!==requested[key]
  );

  const valid=fields.every(([key])=>
    /^[0-9]+([.][0-9]{1,4})?$/.test(rates[key])&&
    Number(rates[key])>=0&&Number(rates[key])<=100
  )&&(
    Number(rates.allocation_a_percentage)+
    Number(rates.allocation_b_percentage)<=100
  );

  return <section style={{
    marginTop:18,
    borderTop:'1px solid #D7E3E7',
    paddingTop:14,
  }}>
    <h3>Compensation Preview</h3>

    <p>
      Review how project profit would be distributed.
    </p>

    <p className="muted">
      Fictional calculation only. Changes to these percentages
      do not change employee compensation plans.
    </p>

    <form onSubmit={event=>{
      event.preventDefault();

      if(!valid||loading)return;

      setRequested({...rates});
    }}>
      <div style={{
        display:'flex',
        flexWrap:'wrap',
        gap:12,
      }}>
        {fields.map(([key,label])=>
          <label key={key} style={{flex:'1 1 150px'}}>
            {label} (%)
            <input
              type="text"
              inputMode="decimal"
              value={rates[key]}
              onChange={event=>setRates(current=>({
                ...current,
                [key]:event.target.value,
              }))}
            />
          </label>
        )}
      </div>

      <p className="muted">
        Doug and Ryan percentages use gross profit.
        The Sales Associate percentage uses remaining Cashflow.
      </p>

      <button type="submit" disabled={!valid||loading}>
        Calculate preview
      </button>

      <button type="button" style={{marginLeft:8}}
        disabled={loading}
        onClick={()=>{
          const defaults={
            allocation_a_percentage:'5',
            allocation_b_percentage:'15',
            sales_associate_percentage:'50',
          };

          setRates(defaults);
          setRequested(defaults);
        }}>
        Reset percentages
      </button>
    </form>

    {loading&&<p>Calculating compensation...</p>}

    {error&&<p role="alert" className="error">{error}</p>}

    {changed&&<p>
      Percentages changed. Click Calculate preview
      to update the amounts.
    </p>}

    {calculation&&!changed&&<>
      <div className="management-summary-6117A"
        style={{marginTop:16}}>
        <div>
          <p>Gross profit</p>
          <strong>{currency(calculation.gross_profit)}</strong>
        </div>
        <div>
          <p>Remaining Cashflow</p>
          <strong>{currency(calculation.cashflow)}</strong>
        </div>
        <div>
          <p>Company profit</p>
          <strong>{currency(calculation.company_profit)}</strong>
        </div>
      </div>

      {calculation.gross_profit_allocations&&
        calculation.sales_associate_allocation?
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
                {['Recipient','Calculation basis','Rate','Amount']
                  .map(label=>
                    <th key={label} style={{
                      padding:8,textAlign:'left',
                    }}>{label}</th>
                  )}
              </tr>
            </thead>
            <tbody>
              {[
                ...calculation.gross_profit_allocations,
                calculation.sales_associate_allocation,
              ].map(row=>
                <tr key={row.recipient_id}
                  style={{borderBottom:'1px solid #D7E3E7'}}>
                  <td style={{padding:8}}>
                    {data?.scenario_labels[row.recipient_id]}
                  </td>
                  <td style={{padding:8}}>
                    {row.recipient_id==='SCENARIO-SA'
                      ?'Remaining Cashflow':'Gross profit'}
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
                <td style={{padding:8}}>
                  <strong>Company profit</strong>
                </td>
                <td style={{padding:8}}>Remaining Cashflow</td>
                <td style={{padding:8}}>
                  {100-Number(data?.scenario.sales_associate_percentage)}%
                </td>
                <td style={{padding:8}}>
                  <strong>{currency(calculation.company_profit)}</strong>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
        :<p>Loss or break-even compensation requires policy review.</p>
      }
    </>}

    <div className="management-review-6117A"
      style={{marginTop:12}}>
      <strong>Payroll not authorized</strong>
      <p>
        Independent expense approval and approved employee
        compensation plans are required before compensation
        can be allocated.
      </p>
    </div>
  </section>;
}
