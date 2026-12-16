import {useEffect,useState} from 'react';
import {
  ApprovedRecipientSearch8072,
  type ApprovedRecipient8072,
} from './ApprovedRecipientSearch8072';

type API=<T>(
  path:string,method?:string,data?:unknown
)=>Promise<T>;

type Recipient=ApprovedRecipient8072;

type Row={
  identity_type:string;
  identity_id:string;
  basis:string;
  value:string;
  expense_category:string|null;
};

type Term=Row&Recipient;

type Arrangement={
  arrangement_id:string;
  version:number;
  effective_date:string;
  terms_digest:string;
  explanation:string;
  preparer_role:string;
  status:string;
  approval_available:boolean;
  withdrawal_available:boolean;
  return_available:boolean;
  disposition:{
    action:string;
    reason:string;
    actor_role:string;
    recorded_at:string;
  }|null;
  development_only:boolean;
  payroll_authorized:boolean;
  financial_posting_authorized:boolean;
  payment_release_authorized:boolean;
  terms:{
    rows:Term[];
    arrangement_scope?:{scope:string;project_id:string|null};
    expense_terms_format?:string;
    additional_expense_categories?:{category:string;label:string}[];
    gross_profit_percentage_total:string;
    cashflow_percentage_total:string;
  };
  approval:{
    reviewer_role:string;
    approved_at:string;
    approved_terms_digest:string;
  }|null;
};

type ProjectContext={
  project_id:string;
  project_code:string;
  customer_name:string;
  msr_id:string;
  assigned_sales_associate:{
    user_id:string;
    name:string;
    username:string;
    recipient_identity_id:string|null;
    recipient_name:string|null;
  }|null;
  contract_signed_date:string|null;
  applicable_arrangement:Arrangement|null;
  preparation_available:boolean;
  review_reasons:string[];
  development_only:boolean;
  payroll_authorized:boolean;
  financial_posting_authorized:boolean;
  payment_release_authorized:boolean;
};

type Data={
  actor_role:string;
  recipients:Recipient[];
  projects:{project_id:string;project_code:string;customer_name:string}[];
  expense_categories:{category:string;label:string}[];
  arrangements:Arrangement[];
  development_only:boolean;
  payroll_authorized:boolean;
  financial_posting_authorized:boolean;
  payment_release_authorized:boolean;
};

const endpoint='customer-payments/compensation-arrangements/';

const bases=[
  ['GROSS_PROFIT','Percentage of gross profit'],
  ['REMAINING_CASHFLOW','Percentage of remaining Cashflow'],
  ['FIXED_PROJECT_AMOUNT','Fixed project amount'],
  ['FIXED','Fixed project amount'],
  ['RETAIL_PRICE','Percentage of retail price'],
];

const categories=[
  ['marketing','Marketing'],
  ['master_electrician','Master Electrician'],
  ['installation_manager','Installation Manager'],
  ['installation','Installation'],
  ['back_office','Back Office'],
];

function emptyRow():Row{
  return {
    identity_type:'',
    identity_id:'',
    basis:'GROSS_PROFIT',
    value:'',
    expense_category:null,
  };
}

function basisLabel(basis:string){
  return bases.find(item=>item[0]===basis)?.[1]||basis;
}

function termValue(row:Row){
  return ['FIXED_PROJECT_AMOUNT','FIXED'].includes(row.basis)
    ?Number(row.value).toLocaleString('en-US',{
      style:'currency',currency:'USD',
    })
    :row.value+'%';
}

export function CompensationPlans6170({
  api,initiallyExpanded=false,initialProjectId='',
}:{api:API;initiallyExpanded?:boolean;initialProjectId?:string}){
  const [expanded,setExpanded]=useState(initiallyExpanded);
  const [data,setData]=useState<Data|null>(null);
  const [rows,setRows]=useState<Row[]>([emptyRow()]);
  const [scope,setScope]=useState(
    initialProjectId?'PROJECT_SPECIFIC':'STANDARD'
  );
  const [projectId,setProjectId]=useState(initialProjectId);
  const [additional,setAdditional]=useState<{category:string;label:string}[]>([]);
  const categorized=scope==='PROJECT_SPECIFIC';
  const [projectContext,setProjectContext]=
    useState<ProjectContext|null>(null);
  const [contextLoading,setContextLoading]=useState(false);
  const [contextError,setContextError]=useState('');
  const [contextRevision,setContextRevision]=useState(0);
  const [effectiveDate,setEffectiveDate]=useState('');
  const [explanation,setExplanation]=useState('');
  const [confirmed,setConfirmed]=useState(false);
  const [reviewed,setReviewed]=useState<Record<string,boolean>>({});
  const [correctionReasons,setCorrectionReasons]=
    useState<Record<string,string>>({});
  const [busy,setBusy]=useState(false);
  const [loading,setLoading]=useState(false);
  const [revision,setRevision]=useState(0);
  const [error,setError]=useState('');
  const [message,setMessage]=useState('');

  useEffect(()=>{
    if(!expanded)return;

    let active=true;

    setLoading(true);
    setData(null);
    setError('');

    void api<Data>(endpoint).then(result=>{
      if(!active)return;

      if(
        !['CEO','COMPTROLLER'].includes(result.actor_role)||
        result.development_only!==true||
        result.payroll_authorized!==false||
        result.financial_posting_authorized!==false||
        result.payment_release_authorized!==false||
        result.arrangements.some(item=>
          item.development_only!==true||
          item.payroll_authorized!==false||
          item.financial_posting_authorized!==false||
          item.payment_release_authorized!==false
        )
      ){
        throw new Error(
          'Compensation information requires review.'
        );
      }

      setData(result);
      setReviewed({});
    }).catch(reason=>{
      if(active)setError((reason as Error).message);
    }).finally(()=>{
      if(active)setLoading(false);
    });

    return ()=>{active=false;};
  },[api,expanded,revision]);

  useEffect(()=>{
    if(!categorized||!projectId||!expanded){
      setProjectContext(null);
      setContextLoading(false);
      return;
    }

    let active=true;

    setContextLoading(true);
    setContextError('');
    setProjectContext(null);
    setEffectiveDate('');
    setConfirmed(false);

    void api<ProjectContext>(
      endpoint+'?project='+encodeURIComponent(projectId)
    ).then(result=>{
      if(!active)return;

      if(
        result.project_id!==projectId||
        result.development_only!==true||
        result.payroll_authorized!==false||
        result.financial_posting_authorized!==false||
        result.payment_release_authorized!==false
      ){
        throw new Error('Project compensation information requires review.');
      }

      setProjectContext(result);
      setEffectiveDate(result.contract_signed_date||'');

      const associate=result.assigned_sales_associate;

      if(associate?.recipient_identity_id){
        const assignedRow:Row={
          identity_type:'EMPLOYEE',
          identity_id:associate.recipient_identity_id,
          basis:'REMAINING_CASHFLOW',
          value:'',
          expense_category:'sales_commission',
        };

        setRows(previous=>{
          const existing=previous.find(row=>
            row.expense_category==='sales_commission'
          );

          const remaining=previous.filter(row=>
            row.expense_category!=='sales_commission'&&
            Boolean(row.identity_id||row.value)
          );

          return [
            ...remaining,
            {
              ...assignedRow,
              value:existing?.value||'',
            },
          ];
        });
      }
    }).catch(reason=>{
      if(active)setContextError((reason as Error).message);
    }).finally(()=>{
      if(active)setContextLoading(false);
    });

    return ()=>{active=false;};
  },[api,categorized,projectId,expanded,contextRevision]);

  function update(index:number,patch:Partial<Row>){
    setConfirmed(false);
    setRows(current=>current.map((row,i)=>
      i===index?{...row,...patch}:row
    ));
  }

  const rowsValid=rows.length>0&&rows.every(row=>
    row.identity_id&&row.identity_type&&
    /^[0-9]+([.][0-9]{1,4})?$/.test(row.value)&&
    (
      ['FIXED_PROJECT_AMOUNT','FIXED'].includes(row.basis)
        ?row.expense_category!==null&&
          /^[0-9]+([.][0-9]{1,2})?$/.test(row.value)
        :Number(row.value)<=100
    )
  );

  const grossTotal=rows.filter(
    row=>row.basis==='GROSS_PROFIT'
  ).reduce((sum,row)=>sum+(Number(row.value)||0),0);

  const cashflowTotal=rows.filter(
    row=>row.basis==='REMAINING_CASHFLOW'
  ).reduce((sum,row)=>sum+(Number(row.value)||0),0);

  const assigned=projectContext?.assigned_sales_associate;

  const salesRows=rows.filter(
    row=>row.expense_category==='sales_commission'
  );

  const assignedSalesValid=!categorized||(
    salesRows.length===1&&
    salesRows[0].identity_type==='EMPLOYEE'&&
    salesRows[0].identity_id===assigned?.recipient_identity_id
  );

  const blockingReasons:string[]=[];

  if(categorized){
    if(!projectId)blockingReasons.push('Select a customer project.');
    else if(contextLoading)blockingReasons.push('Retrieving project information.');
    else if(contextError)blockingReasons.push(contextError);
    else if(!projectContext?.preparation_available){
      blockingReasons.push(
        ...(projectContext?.review_reasons.length
          ?projectContext.review_reasons
          :['Project compensation preparation is not available.'])
      );
    }

    if(!assignedSalesValid)
      blockingReasons.push('Confirm the automatically assigned Sales Associate.');

    if(rows.some(row=>!row.expense_category))
      blockingReasons.push('Select an expense category for every recipient.');
  }

  if(!rowsValid)
    blockingReasons.push('Complete each recipient and valid compensation amount.');

  if(grossTotal>100||cashflowTotal>100)
    blockingReasons.push('Compensation percentages cannot exceed 100%.');

  if(!effectiveDate)
    blockingReasons.push(categorized
      ?'Verified Contract signed date is required.'
      :'Select the standard compensation effective date.');

  if(!explanation.trim())
    blockingReasons.push('Enter the reason for the arrangement.');

  if(!confirmed)
    blockingReasons.push('Confirm fictional acceptance.');

  const ready=blockingReasons.length===0&&!busy;

  async function save(payload:unknown,success:string){
    if(busy)return;

    setBusy(true);
    setError('');
    setMessage('');

    try{
      const result=await api<Arrangement>(
        endpoint,'POST',payload
      );

      if(
        !result.arrangement_id||
        result.development_only!==true||
        result.payroll_authorized!==false||
        result.financial_posting_authorized!==false||
        result.payment_release_authorized!==false
      ){
        throw new Error(
          'Save response requires review. Refresh before retrying.'
        );
      }

      setMessage(success);
      setConfirmed(false);
      setRevision(value=>value+1);

    }catch(reason){
      setError((reason as Error).message);
    }finally{
      setBusy(false);
    }
  }

  return <section className="historical-review-workspace-6131">
    <h2>Compensation Plans</h2>

    <p>
      Manage project compensation amounts, percentages
      and effective dates.
    </p>

    <button type="button" disabled={busy}
      onClick={()=>setExpanded(value=>!value)}>
      {expanded?'Close compensation plans':'Open compensation plans'}
    </button>

    {expanded&&<>
      {loading&&<p>Loading compensation plans...</p>}
      {error&&<p role="alert" className="error">{error}</p>}
      {message&&<p role="status">{message}</p>}

      {data&&<>
        <p className="muted">
          Fictional acceptance only. These arrangements do not
          authorize actual payroll or payment.
        </p>

        <h3>Existing compensation arrangements</h3>

        <p>Review approved plans and outstanding approvals before preparing new terms.</p>

        <button type="button" onClick={()=>
          document.getElementById('compensation-preparation-6175')
            ?.scrollIntoView({behavior:'smooth'})
        }>
          Prepare new arrangement
        </button>

        {data.arrangements.length===0&&
          <p>No project compensation arrangements recorded.</p>
        }

        {data.arrangements.map(item=>
          <article key={item.arrangement_id}
            className="historical-review-card-6131"
            style={{marginTop:12}}>

            <h4>Arrangement {item.version}</h4>

            <p>{item.terms.arrangement_scope?.scope==='PROJECT_SPECIFIC'
              ?'Project: '+(data.projects.find(project=>project.project_id===item.terms.arrangement_scope?.project_id)?.project_code||item.terms.arrangement_scope.project_id)
              :'Standard compensation'}</p>
            <p>
              {item.terms.arrangement_scope?.scope==='PROJECT_SPECIFIC'
                ?'Arrangement reference date: '
                :'Effective date: '}
              {item.effective_date}
            </p>
            <p>Prepared by: {item.preparer_role}</p>
            <p>{item.explanation}</p>

            <p><strong>
              {item.approval
                ?'Approved for fictional acceptance'
                :item.disposition
                  ?item.disposition.action==='WITHDRAWN'
                    ?'Withdrawn'
                    :'Returned for correction'
                  :'Awaiting independent approval'}
            </strong></p>

            <div style={{overflowX:'auto'}}>
              <table style={{
                width:'100%',
                borderCollapse:'collapse',
              }}>
                <thead>
                  <tr>
                    {['Recipient','Calculation basis','Rate or amount']
                      .map(label=>
                        <th key={label} style={{
                          padding:8,
                          textAlign:'left',
                          background:'#142B3B',
                          color:'white',
                        }}>{label}</th>
                      )}
                  </tr>
                </thead>
                <tbody>
                  {item.terms.rows.map((row,index)=>
                    <tr key={index}
                      style={{borderBottom:'1px solid #829DAA'}}>
                      <td style={{padding:8}}>
                        {row.recipient_name}
                      </td>
                      <td style={{padding:8}}>
                        {basisLabel(row.basis)}
                        {row.expense_category&&
                          <div>
                            {categories.find(category=>
                              category[0]===row.expense_category
                            )?.[1]}
                          </div>
                        }
                      </td>
                      <td style={{padding:8}}>
                        {termValue(row)}
                      </td>
                    </tr>
                  )}
                </tbody>
              </table>
            </div>

            {item.disposition?
              <div style={{
                padding:12,
                background:'#F7F8F5',
                border:'1px solid #829DAA',
                marginTop:12,
              }}>
                <p><strong>Reason for correction</strong></p>
                <p>{item.disposition.reason}</p>
                <p>
                  Recorded by {item.disposition.actor_role}
                  {' on '}
                  {item.disposition.recorded_at.slice(0,10)}
                </p>
                <p>
                  Original terms retained. This arrangement
                  cannot be approved.
                </p>
                <button type="button" disabled={busy||item.terms.arrangement_scope?.scope==='PROJECT_SPECIFIC'}
                  onClick={()=>{
                    setScope('STANDARD');setProjectId('');setAdditional([]);
                    setRows(item.terms.rows.map(row=>({
                      identity_type:row.identity_type,
                      identity_id:row.identity_id,
                      basis:row.basis,
                      value:row.value,
                      expense_category:row.expense_category,
                    })));
                    setEffectiveDate(item.effective_date);
                    setExplanation(
                      'Correction of arrangement '+item.version+': '
                      +item.disposition?.reason
                    );
                    setConfirmed(false);
                    setMessage(
                      'Original terms copied. Review and correct them before submitting.'
                    );
                    window.requestAnimationFrame(()=>{
                      document.getElementById(
                        'compensation-preparation-6175'
                      )?.scrollIntoView({behavior:'smooth'});
                    });
                  }}>
                  Prepare corrected arrangement
                </button>
              </div>
              :item.approval?
              <p>
                Approved by {item.approval.reviewer_role}
                {' on '}{item.approval.approved_at.slice(0,10)}.
              </p>
              :item.approval_available?
                <>
                  <label className="customer-payment-confirm">
                    <input type="checkbox" disabled={busy}
                      checked={
                        reviewed[item.arrangement_id]===true
                      }
                      onChange={event=>setReviewed(current=>({
                        ...current,
                        [item.arrangement_id]:event.target.checked,
                      }))}
                    />
                    I independently reviewed these exact
                    terms and approve them for fictional
                    acceptance only.
                  </label>

                  <button type="button"
                    disabled={
                      busy||!reviewed[item.arrangement_id]
                    }
                    onClick={()=>void save({
                      operation:'approve',
                      arrangement_id:item.arrangement_id,
                      expected_terms_digest:item.terms_digest,
                      reviewed:true,
                      fictional_confirmed:true,
                    },'Independent compensation approval recorded.')}>
                    Approve compensation arrangement
                  </button>
                </>
                :<p>
                  Approval by the other financial role is required.
                </p>
            }
            {!item.disposition&&!item.approval&&
              (item.withdrawal_available||item.return_available)&&
              <div style={{
                marginTop:12,
                borderTop:'1px solid #829DAA',
                paddingTop:12,
              }}>
                <h4>Correct submitted arrangement</h4>
                <label>
                  Reason for correction
                  <textarea
                    maxLength={2000}
                    disabled={busy}
                    value={
                      correctionReasons[item.arrangement_id]||''
                    }
                    onChange={event=>setCorrectionReasons(current=>({
                      ...current,
                      [item.arrangement_id]:event.target.value,
                    }))}
                  />
                </label>
                <p>
                  The original record will be preserved
                  and permanently blocked from approval.
                </p>
                <button type="button"
                  disabled={
                    busy||
                    !correctionReasons[item.arrangement_id]?.trim()
                  }
                  onClick={()=>{
                    if(!window.confirm(
                      'Close this fictional arrangement permanently?'
                    ))return;
                    void save({
                      operation:item.withdrawal_available
                        ?'withdraw':'return',
                      arrangement_id:item.arrangement_id,
                      expected_terms_digest:item.terms_digest,
                      reason:correctionReasons[item.arrangement_id],
                      fictional_confirmed:true,
                    },'Compensation correction recorded.');
                  }}>
                  {item.withdrawal_available
                    ?'Withdraw arrangement'
                    :'Return for correction'}
                </button>
              </div>
            }
          </article>
        )}

        <h3 id="compensation-preparation-6175">
          Prepare compensation arrangement
        </h3>

        <p>
          Enter the complete proposed arrangement, including all
          applicable compensation recipients.
        </p>

        <form className="historical-review-form-6131"
          onSubmit={event=>{
            event.preventDefault();

            if(!ready)return;

            void save({
              operation:'submit',
              ...(categorized?{scope,project_id:projectId,terms_format:'CATEGORIZED_COMPENSATION_6849',additional_categories:additional}:{}),
              effective_date:effectiveDate,
              rows,
              explanation,
              fictional_confirmed:true,
            },'Compensation arrangement submitted for independent approval.');
          }}>

          <fieldset disabled={busy}>
            <label>Arrangement type
              <select value={scope} onChange={event=>{
                setScope(event.target.value);setProjectId('');setAdditional([]);
                setProjectContext(null);setContextError('');
                setEffectiveDate('');setRows([emptyRow()]);setConfirmed(false);
              }}>
                <option value="STANDARD">Standard compensation</option>
                {data.actor_role==='COMPTROLLER'&&<option value="PROJECT_SPECIFIC">Project-specific compensation</option>}
              </select>
            </label>
            {categorized&&<>
              <label>Customer project
                <select required value={projectId} onChange={event=>{
                  setProjectId(event.target.value);
                  setRows([emptyRow()]);
                  setEffectiveDate('');
                  setProjectContext(null);
                  setConfirmed(false);
                }}>
                  <option value="">Select project</option>
                  {data.projects.map(project=><option key={project.project_id} value={project.project_id}>
                    {project.customer_name} - {project.project_code}
                  </option>)}
                </select>
              </label>
              {contextLoading&&<p role="status">
                Retrieving verified project information...
              </p>}

              {contextError&&<p role="alert" className="error">
                {contextError}
              </p>}

              {projectContext&&<div style={{
                padding:14,
                border:'1px solid #829DAA',
                borderRadius:6,
                background:'#F7F8F5',
                color:'#142B3B',
              }}>
                <p>Contract signed date: <strong>
                  {projectContext.contract_signed_date||'Not verified'}
                </strong></p>

                <p>Assigned Sales Associate: <strong>
                  {assigned?.name||'Not established'}
                </strong></p>

                {assigned?.recipient_name&&<small>
                  Approved recipient: {assigned.recipient_name}
                </small>}

                <p>
                  {projectContext.applicable_arrangement
                    ?'Applicable approved compensation arrangement: '+projectContext.applicable_arrangement.version
                    :'No applicable approved compensation arrangement.'}
                </p>

                {projectContext.review_reasons.map(reason=>
                  <p key={reason} role="alert">{reason}</p>
                )}

                <button type="button"
                  onClick={()=>setContextRevision(value=>value+1)}>
                  Refresh project information
                </button>
              </div>}

              <p>CEO approval is required for project-specific compensation.</p>
            </>}

            {!categorized&&<label>
              Effective date
              <input type="date" required
                value={effectiveDate}
                onChange={event=>{
                  setEffectiveDate(event.target.value);
                  setConfirmed(false);
                }}
              />
            </label>}

            {rows.map((row,index)=>
              <div key={index} style={{
                border:'1px solid #829DAA',
                borderRadius:6,
                padding:12,
                marginTop:12,
              }}>
                <h4>Compensation recipient {index+1}</h4>

                <ApprovedRecipientSearch8072
                  recipients={data.recipients}
                  value={row.identity_type+':'+row.identity_id}
                  disabled={busy||(
                    categorized&&row.expense_category==='sales_commission'
                  )}
                  onChange={recipient=>update(index,{
                    identity_type:recipient?.identity_type||'',
                    identity_id:recipient?.identity_id||'',
                  })}
                />

                {categorized&&row.expense_category==='sales_commission'&&
                  <p className="muted">
                    Assigned Sales Associate retrieved automatically
                    from this project.
                  </p>
                }

                <label>
                  Calculation basis
                  <select value={row.basis}
                    onChange={event=>update(index,{
                      basis:event.target.value,
                      expense_category:categorized
                        ?row.expense_category:null,
                      value:'',
                    })}>
                    {bases.filter(([value])=>categorized?value!=='FIXED_PROJECT_AMOUNT':!['FIXED','RETAIL_PRICE'].includes(value)).map(([value,label])=>
                      <option key={value} value={value}>
                        {label}
                      </option>
                    )}
                  </select>
                </label>

                <label>
                  {['FIXED_PROJECT_AMOUNT','FIXED'].includes(row.basis)
                    ?'Amount ($)':'Percentage (%)'}
                  <input type="text" inputMode="decimal"
                    required value={row.value}
                    onChange={event=>update(index,{
                      value:event.target.value,
                    })}
                  />
                </label>

                {(categorized||['FIXED_PROJECT_AMOUNT','FIXED'].includes(row.basis))&&
                  <label>
                    Project expense category
                    <select required
                      value={row.expense_category||''}
                      disabled={categorized&&row.expense_category==='sales_commission'}
                      onChange={event=>update(index,{
                        expense_category:event.target.value||null,
                      })}>
                      <option value="">Select category</option>
                      {(categorized?[...data.expense_categories,...additional].map(item=>[item.category,item.label]):categories).map(([value,label])=>
                        <option key={value} value={value}>
                          {label}
                        </option>
                      )}
                    </select>
                  </label>
                }

                {rows.length>1&&
                  <button type="button" onClick={()=>{
                    setRows(current=>current.filter(
                      (_,i)=>i!==index
                    ));
                    setConfirmed(false);
                  }}>
                    Remove recipient
                  </button>
                }
              </div>
            )}

            <button type="button" disabled={rows.length>=100}
              onClick={()=>{
                setRows(current=>[...current,emptyRow()]);
                setConfirmed(false);
              }}>
              Add recipient
            </button>

            <div style={{
              padding:12,
              background:'#F7F8F5',
              border:'1px solid #829DAA',
              borderRadius:6,
              marginTop:12,
            }}>
              <strong>Review compensation calculation</strong>
              <p>
                Gross profit percentages are applied first.
                Cashflow percentages are applied only to the
                remaining profit.
              </p>
              {rows.map((row,index)=>
                <p key={index}>
                  {data.recipients.find(person=>
                    person.identity_type===row.identity_type&&
                    person.identity_id===row.identity_id
                  )?.recipient_name||'Select recipient'}
                  {' - '}{termValue(row)}
                  {' - '}{basisLabel(row.basis)}
                </p>
              )}
            </div>

            <p>Gross profit percentages: {grossTotal}%</p>
            <p>Cashflow percentages: {cashflowTotal}%</p>

            <label>
              Reason for arrangement
              <textarea required maxLength={2000}
                value={explanation}
                onChange={event=>{
                  setExplanation(event.target.value);
                  setConfirmed(false);
                }}
              />
            </label>

            <label className="customer-payment-confirm">
              <input type="checkbox" checked={confirmed}
                onChange={event=>setConfirmed(event.target.checked)}
              />
              I confirm this complete arrangement is for
              fictional acceptance only.
            </label>

            {!ready&&!busy&&blockingReasons.length>0&&
              <div role="status" style={{margin:'12px 0'}}>
                <strong>Before submitting:</strong>
                <ul>
                  {blockingReasons.map((reason,index)=>
                    <li key={index}>{reason}</li>
                  )}
                </ul>
              </div>
            }

            <button type="submit" disabled={!ready}>
              Submit for independent approval
            </button>

            {error&&<p role="alert" className="error">{error}</p>}
            {message&&<p role="status">{message}</p>
          }</fieldset>
        </form>

      </>}
    </>}
  </section>;
}
