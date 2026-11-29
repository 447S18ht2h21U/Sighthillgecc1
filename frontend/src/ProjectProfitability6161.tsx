import { ApprovedProjectCompensation6182 } from './ApprovedProjectCompensation6182';
import { ExpenseApproval6180 } from './ExpenseApproval6180';
import { CompensationPlans6170 } from './CompensationPlans6170';
import { CompensationPreview6163 } from './CompensationPreview6163';
import {useEffect,useState} from 'react';

type API=<T>(
  path:string,method?:string,data?:unknown
)=>Promise<T>;

type ExpenseRow={
  category:string;
  label:string;
  amount:string|null;
  source:string|null;
  editable:boolean;
};

type Entry={
  amount:string;
  reference:string;
};

type Statement={
  evidence_id:string;
  recorded_by:string;
  recorded_at:string;
  entered_expenses:Record<string,Entry>;
  calculation:{
    expenses:Record<string,string>;
    total_expenses:string;
    gross_profit:string;
  };
};

type Review={
  source:{
    project_id:string;
    project_code:string;
    customer_name:string;
    msr_id:string;
    preparation_digest:string;
    retail_price:string;
    established_expenses:string;
    expense_rows:ExpenseRow[];
    development_only:boolean;
    payroll_authorized:boolean;
    financial_posting_authorized:boolean;
    payment_release_authorized:boolean;
  };
  retained_statement:Statement|null;
  entry_available:boolean;
  development_only:boolean;
  actual_expenses_verified:boolean;
  independent_expense_approval:boolean;
  payroll_authorized:boolean;
  financial_posting_authorized:boolean;
  payment_release_authorized:boolean;
};

function dollars(value:number|string){
  return Number(value).toLocaleString('en-US',{
    style:'currency',currency:'USD',
  });
}

function cents(value:string):number|null{
  if(!/^[0-9]+([.][0-9]{1,2})?$/.test(value))return null;
  const [whole,fraction='']=value.split('.');
  const result=Number(whole)*100+
    Number(fraction.padEnd(2,'0'));
  return Number.isSafeInteger(result)&&
    result>=0&&result<=999999999999?result:null;
}

export function ProjectProfitability6161({
  api,projectId,msrId,initiallyExpanded=false,
}:{
  api:API;projectId:string;msrId:string;
  initiallyExpanded?:boolean;
}){
  const [expanded,setExpanded]=useState(initiallyExpanded);
  const [data,setData]=useState<Review|null>(null);
  const [entries,setEntries]=useState<Record<string,Entry>>({});
  const [confirmed,setConfirmed]=useState(false);
  const [busy,setBusy]=useState(false);
  const [loading,setLoading]=useState(false);
  const [error,setError]=useState('');
  const [revision,setRevision]=useState(0);

  useEffect(()=>{
    if(!expanded)return;
    let active=true;

    setLoading(true);
    setError('');
    setData(null);

    void api<Review>(
      'customer-payments/project-expense-statement/?project='+
      encodeURIComponent(projectId)
    ).then(result=>{
      if(!active)return;

      if(
        result.source.project_id!==projectId||
        result.source.msr_id!==msrId||
        result.development_only!==true||
        result.actual_expenses_verified!==false||
        result.independent_expense_approval!==false||
        result.payroll_authorized!==false||
        result.financial_posting_authorized!==false||
        result.payment_release_authorized!==false||
        result.entry_available!==(result.retained_statement===null)
      ){
        throw new Error('Expense information requires review.');
      }

      setData(result);

      const initial:Record<string,Entry>={};

      for(const row of result.source.expense_rows){
        if(row.editable){
          initial[row.category]=
            result.retained_statement?.entered_expenses[row.category]||
            {amount:'',reference:''};
        }
      }

      setEntries(initial);
      setConfirmed(false);
    }).catch(reason=>{
      if(active)setError((reason as Error).message);
    }).finally(()=>{
      if(active)setLoading(false);
    });

    return ()=>{active=false;};
  },[api,projectId,msrId,expanded,revision]);

  const rows=data?.source.expense_rows||[];
  const editable=rows.filter(row=>row.editable);

  const amounts=rows.map(row=>
    cents(row.editable
      ?entries[row.category]?.amount||''
      :row.amount||'')
  );

  const complete=rows.length===7&&
    amounts.every(value=>value!==null);

  const referencesComplete=editable.length===5&&
    editable.every(row=>
      Boolean(entries[row.category]?.reference.trim())
    );

  const total=complete
    ?amounts.reduce<number>((sum,value)=>sum+(value??0),0)
    :null;

  const retail=cents(data?.source.retail_price||'');

  const gross=total!==null&&retail!==null
    ?retail-total:null;

  const retained=data?.retained_statement;

  function update(key:string,field:keyof Entry,value:string){
    setConfirmed(false);
    setEntries(current=>({
      ...current,
      [key]:{
        ...(current[key]||{amount:'',reference:''}),
        [field]:value,
      },
    }));
  }

  return <section className="historical-review-workspace-6131">
    <h2>Project Profitability</h2>

    <p>Review expenses and prepare the project profit calculation.</p>

    <button type="button"
      disabled={busy}
      onClick={()=>setExpanded(value=>!value)}>
      {expanded?'Close profitability':'Open profitability'}
    </button>

    {expanded&&<>
      {loading&&<p>Loading project expenses...</p>}
      {error&&<p role="alert" className="error">{error}</p>}

      {data&&<div className="historical-review-card-6131">
        <h3>{data.source.customer_name}</h3>
        <p>{data.source.project_code}</p>

        <p className="muted">
          Fictional acceptance only. These figures do not
          authorize payroll or establish actual expenses.
        </p>

        <div className="management-summary-6117A">
          <div>
            <p>Retail price</p>
            <strong>{dollars(data.source.retail_price)}</strong>
          </div>
          <div>
            <p>Established invoice expenses</p>
            <strong>{dollars(data.source.established_expenses)}</strong>
          </div>
        </div>

        <h3>Project expenses</h3>

        {rows.map(row=><div key={row.category}
          style={{
            padding:'12px 0',
            borderBottom:'1px solid #D7E3E7',
          }}>
          <strong>{row.label}</strong>

          {!row.editable?
            <p>
              {dollars(row.amount||'0.00')}
              {' - Distributor invoice'}
            </p>
            :retained?
              <>
                <p>{dollars(entries[row.category]?.amount||'')}</p>
                <p className="muted">
                  {entries[row.category]?.reference}
                </p>
              </>
              :<div style={{
                display:'flex',
                flexWrap:'wrap',
                gap:12,
                marginTop:6,
              }}>
                <label style={{flex:'1 1 150px'}}>
                  Amount ($)
                  <input
                    type="text"
                    inputMode="decimal"
                    value={entries[row.category]?.amount||''}
                    disabled={busy}
                    placeholder="Enter amount"
                    onChange={event=>update(
                      row.category,'amount',event.target.value
                    )}
                  />
                </label>

                <label style={{flex:'2 1 260px'}}>
                  Fictional expense reference
                  <input
                    type="text"
                    maxLength={250}
                    disabled={busy}
                    value={entries[row.category]?.reference||''}
                    placeholder="Test reference or no-cost explanation"
                    onChange={event=>update(
                      row.category,'reference',event.target.value
                    )}
                  />
                </label>
              </div>
          }
        </div>)}

        <div className="management-summary-6117A"
          style={{marginTop:16}}>
          <div>
            <p>Total project expenses</p>
            <strong>{total===null
              ?'Not yet established':dollars(total/100)}</strong>
          </div>
          <div>
            <p>Proposed gross profit</p>
            <strong>{gross===null
              ?'Not yet calculated':dollars(gross/100)}</strong>
          </div>
        </div>

        {gross!==null&&gross<=0&&<p role="alert">
          Loss or break-even compensation requires policy review.
        </p>}

        {retained?
          <div className="historical-review-retained-6131">
            <h3>Fictional expense statement saved</h3>
            <p>Awaiting independent financial review.</p>
            <p>
              Recorded on: {retained.recorded_at.slice(0,10)}
            </p>
            <p>No compensation has been allocated.</p>
            <ExpenseApproval6180
              key={'expense-approval-'+retained.evidence_id}
              api={api}
              projectId={projectId}
              msrId={msrId}
              statementId={retained.evidence_id}
            />
            <ApprovedProjectCompensation6182
              key={'approved-calculation-'+retained.evidence_id}
              api={api}
              projectId={projectId}
              msrId={msrId}
              statementId={retained.evidence_id}
            />
            <CompensationPreview6163
              key={retained.evidence_id}
              api={api}
              projectId={projectId}
              msrId={msrId}
              statementId={retained.evidence_id}
            />
            <CompensationPlans6170 api={api} />

          </div>
          :<form className="historical-review-form-6131"
            onSubmit={event=>{
              event.preventDefault();

              if(
                busy||!complete||!referencesComplete||!confirmed
              )return;

              setBusy(true);
              setError('');

              void api<Review>(
                'customer-payments/project-expense-statement/',
                'POST',
                {
                  project_id:projectId,
                  msr_id:msrId,
                  preparation_digest:data.source.preparation_digest,
                  entered_expenses:entries,
                  fictional_confirmed:true,
                }
              ).then(result=>{
                if(
                  !result.retained_statement?.evidence_id||
                  result.source.project_id!==projectId||
                  result.source.msr_id!==msrId||
                  result.payroll_authorized!==false||
                  result.financial_posting_authorized!==false||
                  result.payment_release_authorized!==false
                ){
                  throw new Error(
                    'Save response requires review. Refresh before retrying.'
                  );
                }

                setRevision(value=>value+1);
              }).catch(reason=>{
                setError((reason as Error).message);
              }).finally(()=>{
                setBusy(false);
              });
            }}>

            <p>
              Enter zero explicitly if a category has no
              expense. Do not leave the amount blank.
            </p>

            <label className="customer-payment-confirm">
              <input type="checkbox"
                disabled={!complete||!referencesComplete||busy}
                checked={confirmed}
                onChange={event=>setConfirmed(event.target.checked)}
              />
              I confirm these are fictional acceptance expenses,
              not actual company expenses.
            </label>

            <button type="submit"
              disabled={
                busy||!complete||!referencesComplete||!confirmed
              }>
              {busy?'Saving expenses...':'Save and Continue'}
            </button>
          </form>
        }
      </div>}
    </>}
  </section>;
}
