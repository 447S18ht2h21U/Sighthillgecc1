import {useEffect,useState} from 'react';

import {
  ActionConfirmation6191,
  type ActionMessage6191,
} from './ActionConfirmation6191';

type API=<T>(
  path:string,method?:string,data?:unknown
)=>Promise<T>;

const categories=[
  ['equipment','Equipment'],
  ['materials','Materials'],
  ['marketing','Marketing'],
  ['master_electrician','Master electrician'],
  ['installation_manager','Installation Manager'],
  ['installation','Installation'],
  ['back_office','Back office'],
] as const;

type Category=string;

type Expenses=Record<Category,{
  amount:string;
  reference:string;
}>;

type Estimate={
  estimate_id:string;
  estimate_digest:string;
  version:number;
  expenses:Expenses;
  retail_price:string;
  estimated_total_expenses:string;
  estimated_gross_profit:string;
  expected_eligibility_date:string|null;
  explanation:string;
  preparer_role:string;
  prepared_at:string;
  approval:{
    approval_id:string;
    reviewer_role:string;
    approved_at:string;
  }|null;
};

type SafeReport={
  development_only:boolean;
  actual_expenses_verified:boolean;
  operational_payability_established:boolean;
  payroll_authorized:boolean;
  employee_liability_created:boolean;
  contractor_liability_created:boolean;
  financial_posting_authorized:boolean;
  payment_release_authorized:boolean;
};

type History=SafeReport&{
  project_id:string;
  project_code:string;
  msr_id:string;
  retail_price:string;
  estimate_category_inventory?:{category:string;label:string}[];
  latest_estimate:Estimate|null;
  current_approved_estimate:Estimate|null;
  approval_available:boolean;
  history:Estimate[];
  newer_estimate_awaiting_approval:boolean;
};

type Directory=SafeReport&{
  actor_role:string;
  projects:{
    project_id:string;
    project_code:string;
    customer_name:string;
    msr_id:string;
    retail_price:string;
    latest_version:number|null;
    approved_version:number|null;
    approval_available:boolean;
    newer_estimate_awaiting_approval:boolean;
  }[];
  review_required:{
    project_id:string;
    project_code:string;
    reason:string;
  }[];
};

const endpoint='customer-payments/forecast-estimates/';

function validate<T extends SafeReport>(value:T):T{
  if(
    value.development_only!==true||
    value.actual_expenses_verified!==false||
    value.operational_payability_established!==false||
    value.payroll_authorized!==false||
    value.employee_liability_created!==false||
    value.contractor_liability_created!==false||
    value.financial_posting_authorized!==false||
    value.payment_release_authorized!==false
  ){
    throw new Error('Forecast source evidence requires review.');
  }

  return value;
}

function emptyExpenses():Expenses{
  return Object.fromEntries(
    categories.map(([key])=>[
      key,{amount:'',reference:''},
    ])
  ) as Expenses;
}

function money(value:string){
  return Number(value).toLocaleString('en-US',{
    style:'currency',currency:'USD',
  });
}

export function ForecastEstimateManagement6200({
  api,
  initialProjectId='',
}:{
  api:API;
  initialProjectId?:string;
}){
  const [directory,setDirectory]=useState<Directory|null>(null);
  const [projectId,setProjectId]=useState(initialProjectId);
  const [data,setData]=useState<History|null>(null);
  const [expenses,setExpenses]=useState<Expenses>(emptyExpenses);
  const [expected,setExpected]=useState('');
  const [explanation,setExplanation]=useState('');
  const [editing,setEditing]=useState(false);
  const [confirmed,setConfirmed]=useState(false);
  const [reviewed,setReviewed]=useState(false);
  const [busy,setBusy]=useState(false);
  const [error,setError]=useState('');
  const [message,setMessage]=useState<ActionMessage6191|null>(null);
  const [revision,setRevision]=useState(0);

  useEffect(()=>{
    let active=true;

    void api<Directory>(endpoint)
      .then(result=>{
        if(active)setDirectory(validate(result));
      })
      .catch(reason=>{
        if(active)setError((reason as Error).message);
      });

    return ()=>{active=false;};
  },[api,revision]);

  useEffect(()=>{
    let active=true;

    setData(null);
    setEditing(false);
    setConfirmed(false);
    setReviewed(false);
    setError('');

    if(projectId){
      void api<History>(
        endpoint+'?project='+encodeURIComponent(projectId)
      ).then(result=>{
        if(!active)return;

        if(result.project_id!==projectId){
          throw new Error('Selected project differs.');
        }

        setData(validate(result));
      }).catch(reason=>{
        if(active)setError((reason as Error).message);
      });
    }

    return ()=>{active=false;};
  },[api,projectId,revision]);

  const entryCategories:readonly (readonly [string,string])[]=data?.estimate_category_inventory?.map(row=>[row.category,row.label] as const)||categories;

  function prepare(){
    if(!data)return;

    const source=data.latest_estimate;

    setExpenses(Object.fromEntries(entryCategories.map(([key])=>[
      key, source?.expenses[key] ? {...source.expenses[key]} : {amount:'',reference:''},
    ])));

    setExpected(source?.expected_eligibility_date||'');
    setExplanation('');
    setConfirmed(false);
    setEditing(true);
  }

  function changeExpense(
    key:Category,
    field:'amount'|'reference',
    value:string,
  ){
    setExpenses(previous=>({
      ...previous,
      [key]:{
        ...previous[key],
        [field]:value,
      },
    }));
  }

  const entryValid=entryCategories.every(([key])=>
    /^\d+(?:\.\d{1,2})?$/.test(
      (expenses[key]?.amount||'').trim()
    )&&Boolean(expenses[key]?.reference?.trim())
  )&&Boolean(explanation.trim());

  async function submit(operation:'submit'|'approve'){
    if(!data||busy)return;

    const latest=data.latest_estimate;

    if(operation==='submit'&&(!confirmed||!entryValid))return;

    if(operation==='approve'&&(
      !latest||!reviewed||!data.approval_available
    ))return;

    setBusy(true);
    setError('');
    setMessage(null);

    try{
      const payload={
        operation,
        project_id:projectId,
        msr_id:data.msr_id,
        fictional_confirmed:true,
        ...(operation==='submit'
          ?{
            expenses:Object.fromEntries(
              entryCategories.map(([key])=>[
                key,{
                  amount:expenses[key].amount.trim(),
                  reference:expenses[key].reference.trim(),
                },
              ])
            ),
            expected_eligibility_date:expected||null,
            explanation,
          }
          :{
            estimate_id:latest!.estimate_id,
            expected_estimate_digest:latest!.estimate_digest,
            reviewed:true,
          }
        ),
      };

      const result=validate(await api<History>(
        endpoint,'POST',payload
      ));

      if(
        result.project_id!==projectId||
        result.msr_id!==data.msr_id||
        !result.latest_estimate||
        (
          operation==='approve'&&
          (
            !result.latest_estimate.approval||
            result.latest_estimate.estimate_id!==
              latest?.estimate_id
          )
        )||
        (
          operation==='submit'&&
          (
            result.latest_estimate.approval!==null||
            result.latest_estimate.version<=
              (latest?.version||0)
          )
        )
      ){
        throw new Error(
          'Action could not be confirmed. Refresh before retrying.'
        );
      }

      setData(result);
      setEditing(false);
      setReviewed(false);
      setConfirmed(false);

      setMessage({
        kind:'success',
        title:operation==='submit'
          ?'Forecast estimate saved successfully'
          :'Forecast estimate approved successfully',
        project:result.project_code,
        detail:'Estimated project expenses: '+
          money(result.latest_estimate.estimated_total_expenses)+
          '. Version '+result.latest_estimate.version+'.',
        next:operation==='submit'
          ?'Await independent approval by the other financial role.'
          :'Approved estimates are available for fictional forecasting.',
      });

      setRevision(value=>value+1);

    }catch(reason){
      const detail=(reason as Error).message;

      setError(detail);

      setMessage({
        kind:'error',
        title:'Forecast action could not be confirmed',
        project:data.project_code,
        detail,
        next:'Refresh the project and review its retained records before retrying.',
      });

    }finally{
      setBusy(false);
    }
  }

  const latest=data?.latest_estimate;
  const approved=data?.current_approved_estimate;

  return <section style={{marginTop:16}}>
    <ActionConfirmation6191
      message={message}
      onDismiss={()=>setMessage(null)}
    />

    <h3>Manage Expense Estimates</h3>

    <p className="muted">
      Prepare expense estimates before project completion.
      These estimates do not establish actual expenses
      or authorize payments.
    </p>

    <div style={{
      display:'flex',
      flexWrap:'wrap',
      gap:12,
      alignItems:'flex-end',
    }}>
      <label>
        Select project
        <select value={projectId}
          disabled={busy||!directory}
          onChange={event=>{
            setProjectId(event.target.value);
            setMessage(null);
          }}>
          <option value="">Select project</option>
          {directory?.projects.map(project=>
            <option
              key={project.project_id}
              value={project.project_id}>
              {project.project_code}
              {' - '+project.customer_name}
              {project.approval_available
                ?' - Approval required'
                :project.newer_estimate_awaiting_approval
                  ?' - Awaiting approval'
                  :project.approved_version
                    ?' - Estimate approved'
                    :' - No estimate'}
            </option>
          )}
        </select>
      </label>

      <button type="button"
        className="quiet"
        disabled={busy}
        onClick={()=>setRevision(value=>value+1)}>
        Refresh estimates
      </button>
    </div>

    {error&&<div role="alert" style={{
      padding:12,
      marginTop:12,
      background:'#A12626',
      color:'#FFFFFF',
      borderRadius:5,
    }}>
      <strong>Estimate records require attention</strong>
      <p>{error}</p>
      <p>Next: Review or refresh the selected project.</p>
    </div>}

    {directory?.review_required.map(item=>
      <p key={item.project_id} role="status">
        {item.project_code}: {item.reason}
      </p>
    )}

    {projectId&&!data&&!error&&
      <p>Loading project estimates...</p>
    }

    {data&&<>
      <h3>{data.project_code}</h3>

      <p>
        <strong>Approved project selling price:</strong>
        {' '+money(data.retail_price)}
      </p>

      {approved&&
        <div style={{
          borderLeft:'4px solid #087F75',
          background:'#F7F8F5',
          padding:12,
          marginBottom:12,
        }}>
          <strong>
            Current approved forecast estimate
            {' - Version '+approved.version}
          </strong>
          <p>
            Estimated expenses:
            {' '+money(approved.estimated_total_expenses)}
          </p>
          <p>
            Estimated gross profit:
            {' '+money(approved.estimated_gross_profit)}
          </p>
          <p>
            Expected eligibility date:
            {' '+(
              approved.expected_eligibility_date||
              'Not yet established'
            )}
          </p>
        </div>
      }

      {latest&&<>
        <h4>Latest estimate - Version {latest.version}</h4>

        <p>Prepared by: {latest.preparer_role}</p>
        <p>
          Expected eligibility date:
          {' '+(
            latest.expected_eligibility_date||
            'Not yet established'
          )}
        </p>

        <div style={{overflowX:'auto'}}>
          <table style={{
            width:'100%',
            borderCollapse:'collapse',
          }}>
            <thead>
              <tr style={{
                background:'#142B3B',
                color:'#FFFFFF',
              }}>
                <th style={{textAlign:'left',padding:10}}>
                  Expense
                </th>
                <th style={{textAlign:'left',padding:10}}>
                  Estimate reference
                </th>
                <th style={{textAlign:'right',padding:10}}>
                  Amount
                </th>
              </tr>
            </thead>
            <tbody>
              {Object.keys(latest.expenses).map(key=>{ const label=entryCategories.find(item=>item[0]===key)?.[1]||key.replace(/_/g,' '); return <tr key={key}
                  style={{borderBottom:'1px solid #829DAA'}}>
                  <td style={{padding:10}}>{label}</td>
                  <td style={{padding:10}}>
                    {latest.expenses[key].reference}
                  </td>
                  <td style={{
                    padding:10,textAlign:'right',
                  }}>
                    {money(latest.expenses[key].amount)}
                  </td>
                </tr>;
              })}
              <tr>
                <td colSpan={2} style={{padding:10}}>
                  <strong>Total estimated expenses</strong>
                </td>
                <td style={{padding:10,textAlign:'right'}}>
                  <strong>
                    {money(latest.estimated_total_expenses)}
                  </strong>
                </td>
              </tr>
            </tbody>
          </table>
        </div>

        <p>Estimate basis: {latest.explanation}</p>

        {latest.approval?
          <p>
            Independently approved by
            {' '+latest.approval.reviewer_role}.
          </p>
          :data.approval_available?
            <div style={{
              background:'#FFF2D8',
              padding:14,
              marginTop:12,
            }}>
              <label style={{display:'flex',flexDirection:'row',alignItems:'flex-start',justifyContent:'flex-start',gap:8,marginBottom:12}}>
                <input type="checkbox"
                  checked={reviewed}
                  style={{width:16,minWidth:16,height:16,margin:'2px 0 0 0',flexShrink:0}}
                  disabled={busy||editing}
                  onChange={event=>
                    setReviewed(event.target.checked)
                  }/>
                I independently reviewed these expense
                estimates and approve them for fictional
                forecasting only.
              </label>

              <button type="button"
                disabled={!reviewed||busy||editing}
                onClick={()=>void submit('approve')}>
                Approve forecast estimate
              </button>
            </div>
            :<p>
              Awaiting independent approval by
              {' '+(
                latest.preparer_role==='CEO'
                  ?'Comptroller':'CEO'
              )}.
            </p>
        }
      </>}

      {!editing&&
        <button type="button"
          disabled={busy}
          onClick={prepare}>
          {latest
            ?'Prepare revised estimate'
            :'Prepare expense estimate'}
        </button>
      }

      {editing&&
        <section style={{
          marginTop:16,
          padding:16,
          border:'1px solid #829DAA',
          borderRadius:6,
        }}>
          <h3>
            {latest
              ?'Revise project expense estimates'
              :'Enter project expense estimates'}
          </h3>

          <p>
            Enter an amount and estimate reference for every
            remaining expense. Approved compensation categories are calculated separately. Enter zero explicitly when applicable.
          </p>

          <div style={{
            display:'grid',
            gridTemplateColumns:
              'repeat(auto-fit,minmax(240px,1fr))',
            gap:12,
          }}>
            {entryCategories.map(([key,label])=>
              <fieldset key={key} style={{
                border:'1px solid #829DAA',
                padding:12,
                borderRadius:5,
              }}>
                <legend><strong>{label}</strong></legend>

                <label>
                  Estimated amount ($)
                  <input
                    inputMode="decimal"
                    value={expenses[key].amount}
                    disabled={busy}
                    onChange={event=>
                      changeExpense(
                        key,'amount',event.target.value
                      )
                    }/>
                </label>

                <label>
                  Estimate reference
                  <input
                    maxLength={2000}
                    value={expenses[key].reference}
                    disabled={busy}
                    onChange={event=>
                      changeExpense(
                        key,'reference',event.target.value
                      )
                    }/>
                </label>
              </fieldset>
            )}
          </div>

          <label>
            Expected compensation eligibility date
            <input type="date"
              value={expected}
              disabled={busy}
              onChange={event=>
                setExpected(event.target.value)
              }/>
          </label>

          <p className="muted">
            Leave the date blank if it is not yet known.
          </p>

          <label>
            Basis for these estimates
            <textarea
              value={explanation}
              disabled={busy}
              maxLength={2000}
              onChange={event=>
                setExplanation(event.target.value)
              }/>
          </label>

          <label style={{display:'flex',flexDirection:'row',alignItems:'flex-start',justifyContent:'flex-start',gap:8,marginBottom:12}}>
                <input type="checkbox"
              checked={confirmed}
                  style={{width:16,minWidth:16,height:16,margin:'2px 0 0 0',flexShrink:0}}
              disabled={busy}
              onChange={event=>
                setConfirmed(event.target.checked)
              }/>
            I confirm these are fictional expense estimates,
            not verified actual expenses.
          </label>

          <div style={{
            display:'flex',
            gap:8,
            flexWrap:'wrap',
          }}>
            <button type="button"
              disabled={!confirmed||!entryValid||busy}
              onClick={()=>void submit('submit')}>
              Submit estimate for independent approval
            </button>

            <button type="button"
              className="quiet"
              disabled={busy}
              onClick={()=>setEditing(false)}>
              Cancel
            </button>
          </div>
        </section>
      }

      {data.history.length>0&&
        <details style={{marginTop:16}}>
          <summary>Estimate history</summary>

          {data.history.map(item=>
            <div key={item.estimate_id} style={{
              borderBottom:'1px solid #829DAA',
              padding:12,
            }}>
              <strong>Version {item.version}</strong>
              <p>
                Estimated expenses:
                {' '+money(item.estimated_total_expenses)}
              </p>
              <p>
                Prepared by {item.preparer_role}.
                {' '+(
                  item.approval
                    ?'Approved by '+item.approval.reviewer_role
                    :'Not approved'
                )}
              </p>
            </div>
          )}
        </details>
      }
    </>}
  </section>;
}
