import {useEffect,useState} from 'react';

type API=<T>(
  path:string,method?:string,data?:unknown
)=>Promise<T>;

type Destination=
  'compensationPlans'|
  'forecastEstimateReview'|
  'projectProfitability'|
  'accountsPayable'|
  'payrollPreview';

type ApprovalRow={
  id:string;
  label:string;
  detail:string;
  destination:Destination;
  projectId?:string;
};

type Source={
  name:string;
  rows:ApprovalRow[];
  unavailable:boolean;
  note?:string;

  sharedProjectResponsibility?:{
    waitingProjects:{
      projectId:string;
      projectCode:string;
    }[];
    completedCount:number;
  };
};

type RecordData=Record<string,unknown>;

const base='customer-payments/';



function record(value:unknown):RecordData{
  if(
    value===null||
    typeof value!=='object'||
    Array.isArray(value)
  ){
    throw new Error('Approval response requires review.');
  }

  return value as RecordData;
}

function requiredString(value:unknown):string{
  if(typeof value!=='string'||!value.trim()){
    throw new Error('Approval identification requires review.');
  }

  return value;
}

function approvalAvailable(value:unknown):boolean{
  if(typeof value!=='boolean'){
    throw new Error('Approval eligibility is unavailable.');
  }

  return value;
}

function records(value:unknown):RecordData[]{
  if(!Array.isArray(value)){
    throw new Error('Approval records are unavailable.');
  }

  return value.map(record);
}

function verifyDevelopment(data:RecordData){

  if(data.development_only!==true){
    throw new Error('Unexpected approval environment.');
  }

  for(const key of [
    'payroll_authorized',
    'financial_posting_authorized',
    'payment_release_authorized',
  ]){
    if(key in data&&data[key]!==false){
      throw new Error('Unexpected financial authorization.');
    }
  }
}

export async function compensationSource(
  api:API,
  actorRole:string,
):Promise<Source>{

  const data=record(await api<unknown>(
    base+'compensation-arrangements/'
  ));

  verifyDevelopment(data);

  if(data.actor_role!==actorRole){
    throw new Error('Approval reviewer identity differs.');
  }

  const rows:ApprovalRow[]=[];

  for(const item of records(data.arrangements)){

    verifyDevelopment(item);

    if(!approvalAvailable(item.approval_available)){
      continue;
    }

    if(
      item.approval!==null||
      item.disposition!==null||
      item.preparer_role===actorRole||
      item.status!=='AWAITING_INDEPENDENT_APPROVAL'
    ){
      throw new Error('Compensation approval status differs.');
    }

    rows.push({
      id:requiredString(item.arrangement_id),
      label:'Compensation arrangement - Version '+item.version,
      detail:'Effective '+requiredString(item.effective_date),
      destination:'compensationPlans',
      projectId:(()=>{
        const terms=record(item.terms);
        if(!terms.arrangement_scope)return undefined;
        const scope=record(terms.arrangement_scope);
        return scope.scope==='PROJECT_SPECIFIC'
          ?requiredString(scope.project_id)
          :undefined;
      })(),
    });
  }

  return {
    name:'Compensation arrangements',
    rows,
    unavailable:false,
  };
}

export async function estimateSource(api:API,actorRole:string):Promise<Source>{

  const data=record(await api<unknown>(
    base+'forecast-estimates/'
  ));

  verifyDevelopment(data);

  if(data.actor_role!==actorRole){
    throw new Error('Forecast approval reviewer identity differs.');
  }

  for(const key of [
    'actual_expenses_verified',
    'operational_payability_established',
    'payroll_authorized',
    'employee_liability_created',
    'contractor_liability_created',
    'financial_posting_authorized',
    'payment_release_authorized',
  ]){
    if(data[key]!==false){
      throw new Error('Forecast approval safeguards differ.');
    }
  }

  const rows:ApprovalRow[]=[];

  for(const item of records(data.projects)){

    if(!approvalAvailable(item.approval_available)){
      continue;
    }

    const projectId=requiredString(item.project_id);

    rows.push({
      id:projectId,
      label:requiredString(item.project_code),
      detail:'Forecast expense estimate requires independent approval.',
      destination:'forecastEstimateReview',
      projectId,
    });
  }

  const unresolved=Array.isArray(data.review_required)
    ?data.review_required.length
    :null;

  return {
    name:'Forecast expense estimates',
    rows,
    unavailable:unresolved===null||unresolved>0,
    note:unresolved===null
      ?'Estimate review coverage could not be established.'
      :unresolved>0
        ?unresolved+' estimate source record(s) require review.'
        :undefined,
  };
}

export async function projectSource(
  api:API,
  kind:'expense'|'payroll',
  actorRole:string,
):Promise<Source>{

  if(!['CEO','COMPTROLLER'].includes(actorRole)){
    throw new Error('Management approval access required.');
  }

  const name=kind==='expense'
    ?'Project expense statements'
    :'Project payroll preparation';

  const rows:ApprovalRow[]=[];
  const notes:string[]=[];
  let sharedProjectResponsibility:
    Source['sharedProjectResponsibility'];

  let unavailable=false;

  const [shared]=await Promise.allSettled([
    api<unknown>(
      base+'shared-project-approvals/?kind='+kind
    ),
  ]);

  if(shared.status==='rejected'){

    unavailable=true;
    notes.push('Shared project approval coverage is unavailable.');

  }else{

    try{

      const data=record(shared.value);

      verifyDevelopment(data);

      if(
        data.approval_kind!==kind||
        data.actor_role!==actorRole||
        data.payroll_authorized!==false||
        data.financial_posting_authorized!==false||
        data.payment_release_authorized!==false||
        typeof data.approval_inventory_complete!=='boolean'
      ){
        throw new Error('Shared approval safeguards differ.');
      }

      const pending=records(data.pending_approvals);
      const waiting=records(data.awaiting_other_reviewer);
      const unresolved=records(data.review_required);

      const completed=data.completed_count;

      if(
        typeof completed!=='number'||
        !Number.isSafeInteger(completed)||
        completed<0||
        data.candidate_count!==
          pending.length+waiting.length+
          unresolved.length+completed||
        data.approval_inventory_complete!==
          (unresolved.length===0)
      ){
        throw new Error('Shared approval coverage differs.');
      }

      const ids=new Set<string>();

      for(const item of [...pending,...waiting,...unresolved]){

        const id=requiredString(item.project_id);

        requiredString(item.project_code);

        if(ids.has(id)){
          throw new Error('Duplicate shared approval identity.');
        }

        ids.add(id);
      }

      const discovered:ApprovalRow[]=[];

      for(const item of pending){

        verifyDevelopment(item);

        const payrollStages=[
          'GROSS_PREPARATION',
          'GROSS_APPROVAL',
          'NET_PREPARATION',
          'NET_APPROVAL',
          'PAYMENT_PREPARE',
          'PAYMENT_AUTHORIZE',
          'PAYMENT_RECORD',
          'PAYMENT_CONFIRM',
          'SETTLEMENT_PREPARATION',
          'SETTLEMENT_APPROVAL',
        ];

        const currentPayroll=kind==='payroll'&&
          payrollStages.includes(String(item.approval_stage));

        const expensePreparation=
          kind==='expense'&&
          item.approval_stage==='EXPENSE_PREPARATION';

        if(expensePreparation&&(
          actorRole!=='COMPTROLLER'||
          item.responsible_role!=='COMPTROLLER'
        )){
          throw new Error('Expense preparation responsibility differs.');
        }

        if(
          approvalAvailable(item.approval_available)!==true||
          (!currentPayroll&&!expensePreparation&&(
            item.preparer_role===data.actor_role||
            !['CEO','COMPTROLLER'].includes(String(item.preparer_role))
          ))
        ){
          throw new Error('Independent shared approval eligibility differs.');
        }

        requiredString(item.msr_id);

        const projectId=requiredString(item.project_id);

        discovered.push({
          id:projectId+':'+kind,
          label:requiredString(item.project_code),
          detail:kind==='expense'
            ?expensePreparation
              ?'Complete project expenses and review profitability.'
              :'Project expense statement requires independent approval.'
            :({
              GROSS_PREPARATION:'Prepare gross compensation.',
              GROSS_APPROVAL:'Approve gross compensation.',
              NET_PREPARATION:'Prepare net compensation.',
              NET_APPROVAL:'Approve net compensation.',
              PAYMENT_PREPARE:'Prepare recipient payments.',
              PAYMENT_AUTHORIZE:'Authorize recipient payments.',
              PAYMENT_RECORD:'Record payment transactions.',
              PAYMENT_CONFIRM:'Confirm payment settlements.',
              SETTLEMENT_PREPARATION:'Prepare payroll settlement journal.',
              SETTLEMENT_APPROVAL:'Awaiting independent settlement journal approval.',
            } as Record<string,string>)[String(item.approval_stage)]
              ||'Prepared project payroll requires independent approval.',
          destination:currentPayroll
            ?'payrollPreview'
            :'projectProfitability',
          projectId,
        });
      }

      for(const item of waiting){

        verifyDevelopment(item);

        if(approvalAvailable(item.approval_available)!==false){
          throw new Error('Awaiting reviewer status differs.');
        }
      }


      sharedProjectResponsibility={
        waitingProjects:waiting.map(item=>({
          projectId:requiredString(item.project_id),
          projectCode:requiredString(item.project_code),
        })),
        completedCount:completed,
      };

      rows.push(...discovered);

      if(waiting.length){
        notes.push(
          waiting.length+
          ' shared project approval(s) awaiting another reviewer.'
        );
      }

      if(unresolved.length){

        unavailable=true;

        notes.push(
          unresolved.length+
          ' shared project approval source(s) require review.'
        );
      }

    }catch{

      unavailable=true;

      notes.push('Shared project approval coverage requires review.');
    }
  }

  return {
    name,
    rows,
    unavailable,
    sharedProjectResponsibility:
      unavailable ? undefined : sharedProjectResponsibility,
    note:notes.length?notes.join(' '):undefined,
  };
}

async function legacyVendorApprovalSource7944(
  api:API,
  actorRole:string,
):Promise<Source>{

  const data=record(await api<unknown>(
    'accounts-payable-summary/'
  ));

  verifyDevelopment(data);

  if(
    data.report_scope!==
      'COMPANY_WIDE_FICTIONAL_ACCOUNTS_PAYABLE'||
    data.actor_role!==actorRole||
    data.operational_vendor_liability_created!==false||
    data.vendor_payment_authorized!==false||
    data.payment_release_authorized!==false||
    data.financial_posting_authorized!==false||
    data.bank_settlement_verified!==false||
    data.actual_vendor_liabilities!==null||
    data.actual_outstanding_vendor_balance!==null||
    data.actual_vendor_payments!==null
  ){
    throw new Error('Vendor approval safeguards require review.');
  }

  const pending=records(data.pending_approvals);
  const others=records(data.awaiting_other_reviewer);

  if(
    data.pending_approval_count!==pending.length||
    data.awaiting_other_reviewer_count!==others.length||
    typeof data.approval_inventory_complete!=='boolean'
  ){
    throw new Error('Vendor approval counts differ.');
  }

  if(others.some(
    item=>item.approval_available!==false
  )){
    throw new Error('Vendor approval reviewer scope differs.');
  }

  const ids=new Set<string>();

  const rows:ApprovalRow[]=pending.map(item=>{

    if(
      item.approval_available!==true||
      ![
        'VENDOR_OBLIGATION',
        'VENDOR_PAYMENT',
        'VENDOR_SETTLEMENT',
      ].includes(String(item.kind))
    ){
      throw new Error('Vendor approval eligibility differs.');
    }

    const id=requiredString(item.kind)+':'+
      requiredString(item.record_id);

    if(ids.has(id)){
      throw new Error('Duplicate vendor approval record.');
    }

    ids.add(id);

    const amount=requiredString(item.amount);

    if(!/^[0-9]+[.][0-9]{2}$/.test(amount)){
      throw new Error('Vendor approval amount requires review.');
    }

    const display=Number(amount).toLocaleString('en-US',{
      style:'currency',
      currency:'USD',
    });

    return {
      id,
      label:requiredString(item.label),
      detail:
        requiredString(item.distributor_name)+
        ' - '+requiredString(item.invoice_number)+
        ' - '+display+' (fictional)',
      destination:'accountsPayable',
      projectId:requiredString(item.invoice_id),
    };
  });

  return {
    name:'Accounts Payable',
    rows,
    unavailable:data.approval_inventory_complete!==true,
    note:
      others.length+
      ' vendor approval(s) awaiting another reviewer.'+
      (
        data.approval_inventory_complete!==true
          ?' Additional vendor approval sources require review.'
          :''
      ),
  };
}



export async function vendorApprovalSource(
  api:API,
  actorRole:string,
):Promise<Source>{

  const results=await Promise.allSettled([
    legacyVendorApprovalSource7944(api,actorRole),
    api<unknown>(
      base+'shared-project-approvals/?kind=vendor-balances'
    ),
  ]);

  const rows:ApprovalRow[]=[];
  const notes:string[]=[];
  let unavailable=false;

  const legacy=results[0];

  if(legacy.status==='fulfilled'){
    rows.push(...legacy.value.rows);
    unavailable=legacy.value.unavailable;
    if(legacy.value.note)notes.push(legacy.value.note);
  }else{
    unavailable=true;
    notes.push('Existing vendor approval information is unavailable.');
  }

  const shared=results[1];

  if(shared.status==='rejected'){
    unavailable=true;
    notes.push('Vendor reconciliation responsibilities are unavailable.');
  }else{
    try{
      const data=record(shared.value);

      verifyDevelopment(data);

      if(
        data.approval_kind!=='vendor-balances'||
        data.actor_role!==actorRole||
        data.financial_posting_authorized!==false||
        data.payment_release_authorized!==false
      ){
        throw new Error('Vendor responsibility identity differs.');
      }

      const pending=records(data.pending_approvals);
      const waiting=records(data.awaiting_other_reviewer);
      const unresolved=records(data.review_required);
      const completed=data.completed_count;

      if(
        typeof completed!=='number'||
        !Number.isSafeInteger(completed)||
        completed<0||
        data.candidate_count!==
          pending.length+waiting.length+unresolved.length+completed||
        data.approval_inventory_complete!==(unresolved.length===0)
      ){
        throw new Error('Vendor responsibility coverage differs.');
      }

      const ids=new Set<string>();

      for(const item of [...pending,...waiting,...unresolved]){
        const id=requiredString(item.project_id);
        requiredString(item.project_code);
        if(ids.has(id)){
          throw new Error('Duplicate vendor responsibility.');
        }
        ids.add(id);
      }

      const discovered:ApprovalRow[]=[];

      for(const item of pending){

        verifyDevelopment(item);

        if(
          item.approval_available!==true||
          item.responsible_role!==actorRole
        ){
          throw new Error('Vendor responsibility assignment differs.');
        }

        const stage=item.approval_stage;

        if(
          stage!=='VENDOR_BALANCE_PREPARATION'&&
          stage!=='VENDOR_BALANCE_APPROVAL'
        ){
          throw new Error('Unknown vendor reconciliation stage.');
        }

        if(
          stage==='VENDOR_BALANCE_PREPARATION'&&
          actorRole!=='COMPTROLLER'
        ){
          throw new Error('Vendor preparation authority differs.');
        }

        const projectId=requiredString(item.project_id);

        discovered.push({
          id:'vendor-balance:'+projectId,
          label:requiredString(item.project_code),
          detail:stage==='VENDOR_BALANCE_PREPARATION'
            ?'Reconcile vendor balances and previous payments.'
            :'Independently approve reconciled vendor balances.',
          destination:'accountsPayable',
          projectId:'vendor-balances:'+projectId,
        });
      }

      rows.push(...discovered);

      if(waiting.length){
        notes.push(
          waiting.length+
          ' vendor reconciliation(s) awaiting another employee.'
        );
      }

      if(unresolved.length){
        unavailable=true;
        notes.push(
          unresolved.length+
          ' vendor reconciliation record(s) require review.'
        );
      }

    }catch{
      unavailable=true;
      notes.push('Vendor reconciliation responsibilities require review.');
    }
  }

  return {
    name:'Accounts Payable',
    rows,
    unavailable,
    note:notes.length?notes.join(' '):undefined,
  };
}


export function ManagementPendingApprovals6216({
  api,actorRole,revision,onNavigate,
}:{
  api:API;
  actorRole:string;
  revision:number;
  onNavigate:(
    destination:Destination,
    projectId?:string
  )=>void;
}){

  const [sources,setSources]=useState<Source[]|null>(null);
  const [expanded,setExpanded]=useState(false);
  const [refresh,setRefresh]=useState(0);

  useEffect(()=>{

    if(!expanded)return;

    let active=true;

    setSources(null);

    const tasks:[
      string,Promise<Source>
    ][]=[
      [
        'Compensation arrangements',
        compensationSource(api,actorRole),
      ],
      [
        'Forecast expense estimates',
        estimateSource(api,actorRole),
      ],
      [
        'Project expense statements',
        projectSource(api,'expense',actorRole),
      ],
      [
        'Project payroll preparation',
        projectSource(api,'payroll',actorRole),
      ],
      [
        'Accounts Payable',
        vendorApprovalSource(api,actorRole),
      ],
    ];

    void Promise.allSettled(
      tasks.map(task=>task[1])
    ).then(results=>{

      if(!active)return;

      setSources(results.map((result,index)=>

        result.status==='fulfilled'
          ?result.value
          :{
            name:tasks[index][0],
            rows:[],
            unavailable:true,
            note:'Approval availability could not be confirmed.',
          }

      ));
    });

    return ()=>{active=false;};

  },[api,actorRole,revision,refresh,expanded]);

  const rows=sources?.flatMap(source=>source.rows)||[];

  const unavailable=sources?.filter(
    source=>source.unavailable
  ).length||0;

  const loading=expanded&&sources===null;

  return <section
    aria-label="Pending Approvals"
    style={{
      border:'1px solid var(--veridian-silver)',
      borderLeft:'5px solid #087F75',
      borderRadius:8,
      padding:16,
      marginBottom:18,
      background:'#F7F8F5',
    }}>

    <div style={{
      display:'flex',
      justifyContent:'space-between',
      alignItems:'center',
      flexWrap:'wrap',
      gap:12,
    }}>

      <div>
        <h2 style={{margin:'0 0 6px'}}>
          Pending Approvals
        </h2>

        <div aria-live="polite">
          {sources===null&&!expanded
            ?<span>Open pending approvals to check financial records.</span>
            :loading
            ?<span>Checking approval records...</span>
            :unavailable>0
              ?<strong>
                {rows.length} confirmed for your review.
                {' '}Additional sources require attention.
              </strong>
              :rows.length===0
                ?<strong>
                  No approvals requiring your attention
                  in the connected workflows.
                </strong>
                :<strong>
                  {rows.length}
                  {' '}approval{rows.length===1?'':'s'}
                  {' '}requiring your attention.
                </strong>}
        </div>

        <p className="muted" style={{margin:'6px 0'}}>
          Development records - five connected approval sources.
        </p>
      </div>

      <div style={{
        display:'flex',
        flexWrap:'wrap',
        gap:8,
      }}>
        <button type="button"
          aria-expanded={expanded}
          onClick={()=>setExpanded(value=>!value)}>
          {expanded?'Hide approvals':'View pending approvals'}
        </button>

        <button type="button" className="quiet"
          disabled={loading}
          onClick={()=>setRefresh(value=>value+1)}>
          Refresh approvals
        </button>
      </div>
    </div>

    {!loading&&unavailable>0&&
      <p role="status" style={{color:'#795400'}}>
        {unavailable} approval source
        {unavailable===1?'':'s'} could not be fully checked.
        The count may be incomplete.
      </p>
    }

    {expanded&&sources&&<div style={{marginTop:14}}>

      {sources.map(source=>
        <section key={source.name} style={{
          background:'#FFFFFF',
          border:'1px solid var(--veridian-silver)',
          borderRadius:6,
          padding:12,
          marginBottom:10,
        }}>

          <h3 style={{marginTop:0}}>
            {source.name}
            {' - '}
            {source.rows.length}
            {source.unavailable?' confirmed':''}
          </h3>

          {source.rows.length===0&&!source.unavailable&&
            <p>No independent approvals assigned to you.</p>
          }

          {source.note&&
            <p role="status">{source.note}</p>
          }

          {source.rows.map(row=>
            <div key={row.id} style={{
              borderTop:'1px solid var(--veridian-silver)',
              padding:'12px 0',
            }}>

              <strong>{row.label}</strong>
              <p>{row.detail}</p>

              <button type="button"
                onClick={()=>onNavigate(
                  row.destination,row.projectId
                )}>
                {row.destination==='forecastEstimateReview'
                  ?'Review expense estimate'
                  :row.destination==='accountsPayable'
                    ?'Review vendor invoice'
                    :row.destination==='compensationPlans'
                    ?'Open Compensation Plans'
                    :'Open Project Profitability'}
              </button>


            </div>
          )}

        </section>
      )}

      <p className="muted">
        This worklist covers connected fictional financial approvals.
        Customer payments, commercial release, installation,
        and completion review approvals
        are not included yet.
        Opening a record does not authorize or approve it.
      </p>
    </div>}
  </section>;
}
