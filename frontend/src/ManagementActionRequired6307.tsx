import {useEffect,useState} from 'react';
import {
  PaymentDiscrepancyReview7153,
} from './PaymentDiscrepancyReview7153';
import type {PaymentAction} from './CustomerPaymentActions6311';
import {
  depositExceptionSource7143,
  SharedDepositExceptions7143,
} from './SharedDepositExceptions7143';
import {
  checkResponsibilitySources7115,
  responsibilityTransportRetryable7115,
} from './responsibilitySourceChecks7115';

import {
  executiveCommercialSource6335,
} from './ExecutiveCommercialActions6335';
import {
  customerPaymentSource6311,
} from './CustomerPaymentActions6311';

import {
  compensationSource,
  estimateSource,
  projectSource,
  vendorApprovalSource,
} from './ManagementPendingApprovals6216';

import {
  loadAccountingApprovals6307,
} from './ManagementAccountingApprovals6234';

import {
  ProcessingBanner6279,
} from './ProcessingBanner6279';


type API=<T>(
  path:string,
  method?:string,
  data?:unknown,
)=>Promise<T>;


type Destination=
  'compensationPlans'|
  'forecastEstimateReview'|
  'projectProfitability'|
  'accountsPayable'|
  'financialReports'|
  'customerPayments'|
  'executiveCommercialReview'|
  'depositExceptions'|
  'paymentDiscrepancies'|
  'payrollPreview';


type ActionRow={
  id:string;
  label:string;
  detail:string;
  destination:Destination;
  projectId?:string;
  paymentId?:string;
};


type ActionSource={
  name:string;
  rows:ActionRow[];
  unavailable:boolean;
  note?:string;

  paymentDiscrepancies7153?:PaymentAction[];

  depositInventory7143?:Awaited<
    ReturnType<typeof depositExceptionSource7143>
  >['depositInventory7143'];

  sharedProjectResponsibility?:{
    waitingProjects:{
      projectId:string;
      projectCode:string;
    }[];
    completedCount:number;
  };
};


type Snapshot={
  actorRole:string;
  revision:number;
  refresh:number;
  api:API;
  sources:ActionSource[];
  totalSources7146:number;
  checking7146:boolean;
};


type Props={
  api:API;
  actorRole:string;
  revision:number;
  onChecking:(checking:boolean)=>void;
  onNavigate:(
    destination:Exclude<Destination,'depositExceptions'|'paymentDiscrepancies'>,
    projectId?:string,
  )=>void;
};


function unavailableSource(name:string):ActionSource{
  return {
    name,
    rows:[],
    unavailable:true,
    note:'This source could not be fully checked. Refresh to retry.',
  };
}


function checkedSource(
  name:string,
  source:ActionSource,
):ActionSource{

  const seen=new Set<string>();

  for(const row of source.rows){

    if(
      !row.id||
      !row.label||
      seen.has(row.id)
    ){
      return unavailableSource(name);
    }

    seen.add(row.id);
  }

  return {
    ...source,
    name,
  };
}


async function accountingSource(
  api:API,
  actorRole:string,
):Promise<ActionSource>{

  const pending=await loadAccountingApprovals6307(
    api,
    actorRole,
  );

  const rows:ActionRow[]=pending.map(item=>({
    id:item.kind+':'+item.record_id,
    label:item.label,
    detail:item.reference,
    destination:'financialReports',
    projectId:
      'accounting:'+item.kind+':'+item.record_id,
  }));

  return {
    name:'Corporate Accounting',
    rows,
    unavailable:false,
  };
}


function reviewLabel(destination:Destination){

  switch(destination){

    case 'forecastEstimateReview':
      return 'Review expense estimate';

    case 'accountsPayable':
      return 'Review vendor invoice';

    case 'compensationPlans':
      return 'Open Compensation Plans';

    case 'projectProfitability':
      return 'Open Project Profitability';

    case 'payrollPreview':
      return 'Open Process Payroll';

    case 'financialReports':
      return 'Review for approval';

    case 'customerPayments':
      return 'Review payment records';

    case 'executiveCommercialReview':
      return 'Review commercial documents or assignment';

    case 'paymentDiscrepancies':
      return 'Review payment discrepancy';

    case 'depositExceptions':
      return 'Review deposit exception';
  }
}


export function ManagementActionRequired6307({
  api,
  actorRole,
  revision,
  onChecking,
  onNavigate,
}:Props){

  const [snapshot,setSnapshot]=useState<Snapshot|null>(null);

  const [refresh,setRefresh]=useState(0);
  const [extendedChecks,setExtendedChecks]=useState(false);

  const [showSources,setShowSources]=useState(false);

  const [depositReview7143,setDepositReview7143]=
    useState<string|null>(null);

  const [paymentReview7153,setPaymentReview7153]=
    useState<string|null>(null);

  const [depositChanged7143,setDepositChanged7143]=
    useState(false);

  const authorized=[
    'COMPTROLLER',
    'CEO',
  ].includes(actorRole);


  useEffect(()=>{

    if(!authorized){

      setSnapshot(null);
      onChecking(false);

      return;
    }

    let active=true;

    onChecking(true);

    setSnapshot(null);

    const tasks:[
      string,
      ()=>Promise<ActionSource>,
    ][]=[
      [
        'Customer payments',
        ()=>customerPaymentSource6311(api,actorRole),
      ],
      [
        'Commercial documents',
        ()=>executiveCommercialSource6335(api,actorRole),
      ],
      [
        'Deposit exceptions',
        ()=>depositExceptionSource7143(api,actorRole),
      ],
      [
        'Compensation arrangements',
        ()=>compensationSource(api,actorRole),
      ],
      [
        'Forecast expense estimates',
        ()=>estimateSource(api,actorRole),
      ],
      [
        'Project expense statements',
        ()=>projectSource(api,'expense',actorRole),
      ],
      [
        'Project payroll preparation',
        ()=>projectSource(api,'payroll',actorRole),
      ],
      [
        'Accounts Payable',
        ()=>vendorApprovalSource(api,actorRole),
      ],
      [
        'Corporate Accounting',
        ()=>accountingSource(api,actorRole),
      ],
    ];

    if(!extendedChecks){
      const essential = new Set([
        'Customer payments',
        'Commercial documents',
        'Deposit exceptions',
        'Compensation arrangements',
      ]);

      for(let index=tasks.length-1;index>=0;index--){
        if(!essential.has(tasks[index][0])){
          tasks.splice(index,1);
        }
      }
    }

    // Keep completed checks visible while independent
    // responsibility sources continue loading.

    const settled7146=new Map<string,ActionSource>();

    function publish7146(checking7146:boolean){

      if(!active)return;

      const sources=tasks.flatMap(([name])=>{

        const item=settled7146.get(name);

        return item?[item]:[];
      });

      setSnapshot({
        actorRole,
        revision,
        refresh,
        api,
        sources,
        totalSources7146:tasks.length,
        checking7146,
      });
    }

    publish7146(true);

    void checkResponsibilitySources7115(
      tasks.map(([name,load])=>({name,load})),
      ()=>active,
      responsibilityTransportRetryable7115,
      undefined,
      result=>{

        if(!active)return;

        let verified:ActionSource;

        if(result.status!=='fulfilled'){

          verified=unavailableSource(result.name);

        }else{

          try{

            verified=checkedSource(
              result.name,
              result.value,
            );

          }catch{

            verified=unavailableSource(result.name);
          }
        }

        settled7146.set(result.name,verified);

        publish7146(true);
      },
    ).then(results=>{

      if(!active)return;

      if(results.length!==tasks.length){
        throw new Error('Responsibility inventory incomplete.');
      }

      const sources=results.map(result=>{
        if(result.status!=='fulfilled'){
          return unavailableSource(result.name);
        }

        try{
          return checkedSource(
            result.name,
            result.value,
          );
        }catch{
          return unavailableSource(result.name);
        }
      });

      setSnapshot({
        actorRole,
        revision,
        refresh,
        api,
        sources,
        totalSources7146:tasks.length,
        checking7146:false,
      });

      onChecking(false);

    }).catch(()=>{

      if(!active)return;

      setSnapshot({
        actorRole,
        revision,
        refresh,
        api,
        sources:tasks.map(([name])=>
          settled7146.get(name)||unavailableSource(name)
        ),
        totalSources7146:tasks.length,
        checking7146:false,
      });

      onChecking(false);

    });

    return ()=>{

      active=false;

    };

  },[
    api,
    actorRole,
    authorized,
    revision,
    refresh,
    extendedChecks,
    onChecking,
  ]);


  const currentSnapshot7146=
    snapshot&&
    snapshot.actorRole===actorRole&&
    snapshot.revision===revision&&
    snapshot.refresh===refresh&&
    snapshot.api===api
      ?snapshot
      :null;

  const sources=currentSnapshot7146?.sources||null;

  const loading=
    currentSnapshot7146===null||
    currentSnapshot7146.checking7146;

  const totalSources7146=
    currentSnapshot7146?.totalSources7146||(extendedChecks?9:4);

  const pendingSources7146=
    Math.max(
      0,
      totalSources7146-(sources?.length||0)
    );

  const paymentDiscrepancies7153=sources?.find(
    item=>item.name==='Customer payments'&&!item.unavailable
  )?.paymentDiscrepancies7153;

  const selectedPayment7153=paymentDiscrepancies7153?.find(
    item=>item.payment_id===paymentReview7153
  );

  const depositInventory7143=sources?.find(
    item=>item.name==='Deposit exceptions'&&!item.unavailable
  )?.depositInventory7143;

  function closeDeposit7143(){

    setDepositReview7143(null);

    if(depositChanged7143){
      setDepositChanged7143(false);
      setRefresh(value=>value+1);
    }
  }

  function openDeposit7143(projectId?:string){
    setDepositReview7143(projectId||'');
    setDepositChanged7143(false);
  }

  const rows=sources?.flatMap(
    source=>source.rows
  )||[];

  const unavailable=sources?.filter(
    source=>source.unavailable
  )||[];

  const actionable=sources?.filter(
    source=>source.rows.length>0
  )||[];

  const incomplete=unavailable.length>0;

  const needsAttention=
    rows.length>0||incomplete||loading;


  if(!authorized)return null;


  return <><section
    className="executive-action-required-7235"
    aria-label="Action Required"
    aria-busy={loading}
    style={{
      background:'#F7F8F5',
      color:'#142B3B',
      border:'1px solid var(--veridian-silver)',
      borderLeft:
        '5px solid '+(
          needsAttention?'var(--veridian-action-amber)':'var(--veridian-teal)'
        ),
      borderRadius:8,
      padding:18,
      marginBottom:18,
    }}>

    <div style={{
      display:'flex',
      justifyContent:'space-between',
      alignItems:'center',
      flexWrap:'wrap',
      gap:12,
    }}>

      <h2 style={{
        margin:0,
        color:'#142B3B',
      }}>
        Action Required
      </h2>

      <button
        type="button"
        className="quiet"
        disabled={loading}
        onClick={()=>{

          onChecking(true);

          setSnapshot(null);

          setRefresh(value=>value+1);

        }}>
        Refresh actions
      </button>

    </div>


    {!extendedChecks&&
      <div style={{margin:'12px 0'}}>
        <p className="muted">
          Essential responsibilities are checked automatically.
          Additional financial responsibilities have not yet been checked.
        </p>
        <button type="button"
          onClick={()=>setExtendedChecks(true)}>
          Check additional financial responsibilities
        </button>
      </div>}

    {loading&&
      <ProcessingBanner6279
        title="Checking for outstanding work..."
        detail="VERIDIAN is checking your connected management responsibilities."
      />
    }


    {sources!==null&&<>

      <div aria-live="polite">

        {incomplete
          ?<div role="status" style={{
            marginTop:14,
            padding:12,
            background:'#FFFFFF',
            color:'var(--veridian-navy)',
            border:'2px solid var(--veridian-action-amber)',
            borderRadius:6,
          }}>

            <strong>
              Unable to complete all checks
            </strong>

            <p>
              {rows.length} confirmed action
              {rows.length===1?'':'s'}.
              {' '}
              {unavailable.length} source
              {unavailable.length===1?'':'s'}
              {' '}could not be fully checked.
              {' '}More work may require your attention.
            </p>

          </div>

          :rows.length===0

            ?loading
              ?<div style={{marginTop:14}} role="status">
                No actions identified in the sources checked so far.
                Additional checks are still in progress.
              </div>
              :<div style={{marginTop:14}}>

              <strong style={{color:'#087F75'}}>
                {extendedChecks?'You are up to date':'Essential checks complete'}
              </strong>

              <p>
                {extendedChecks
                  ?'No actions require your attention in the checked workflows.'
                  :'No actions identified in the essential workflows. Additional financial checks remain available.'}
              </p>

            </div>

            :<div style={{marginTop:14}}>

              <strong>
                {rows.length} action
                {rows.length===1?'':'s'}
                {' '}{rows.length===1?'requires':'require'}
                {' '}your attention.
                {loading&&' Additional checks are still in progress.'}
              </strong>

            </div>

        }

      </div>


      {actionable.map(source=>

        <section
          key={source.name}
          style={{
            background:'#FFFFFF',
            color:'#142B3B',
            border:'1px solid var(--veridian-silver)',
            borderRadius:6,
            marginTop:12,
            padding:12,
          }}>

          <h3 style={{marginTop:0}}>
            {source.name}
            {' - '}
            {source.rows.length}
          </h3>

          {source.rows.map(row=>

            <div
              key={row.id}
              style={{
                display:'flex',
                justifyContent:'space-between',
                alignItems:'center',
                flexWrap:'wrap',
                gap:12,
                borderTop:'1px solid var(--veridian-silver)',
                padding:'12px 0',
              }}>

              <div style={{
                flex:'1 1 230px',
                overflowWrap:'anywhere',
              }}>

                <strong>{row.label}</strong>

                <p style={{marginBottom:0}}>
                  {row.detail}
                </p>

              </div>

              <button
                type="button"
                onClick={()=>{
                  if(row.destination==='paymentDiscrepancies'){
                    setPaymentReview7153(row.paymentId||null);
                  }else if(row.destination==='depositExceptions'){
                    openDeposit7143(row.projectId);
                  }else{
                    onNavigate(row.destination,row.projectId);
                  }
                }}>
                {reviewLabel(row.destination)}
              </button>

            </div>

          )}

        </section>

      )}


      {depositInventory7143&&
        depositInventory7143.rows.length>0&&
        <p>
          <button
            type="button"
            className="quiet"
            onClick={()=>openDeposit7143()}>
            View deposit exceptions
          </button>
        </p>}

      {incomplete&&

        <div style={{marginTop:12}}>

          <strong>Sources requiring attention</strong>

          <ul>

            {unavailable.map(source=>

              <li key={source.name}>

                <strong>{source.name}</strong>

                {' - '}

                {source.note||
                  'The approval inventory is incomplete.'}

              </li>

            )}

          </ul>

        </div>

      }


      <p style={{
        color:'#425762',
        fontSize:14,
        marginTop:14,
      }}>

        {sources.length-unavailable.length}
        {' '}of {totalSources7146} connected management
        action sources fully checked.
        {pendingSources7146>0&&
          ' '+pendingSources7146+' source(s) still checking.'}

      </p>









      <button
        type="button"
        className="quiet"
        aria-expanded={showSources}
        onClick={()=>setShowSources(value=>!value)}>

        {showSources
          ?'Hide checked sources'
          :'View checked sources'}

      </button>


      {showSources&&

        <div style={{
          marginTop:10,
          background:'#FFFFFF',
          padding:12,
          border:'1px solid var(--veridian-silver)',
          borderRadius:6,
        }}>

          {sources.map(source=>

            <div
              key={source.name}
              style={{
                borderBottom:'1px solid var(--veridian-silver)',
                padding:'10px 0',
              }}>

              <strong>{source.name}</strong>

              <div>

                {source.unavailable
                  ?'Incomplete check'
                  :source.rows.length>0
                    ?source.rows.length+
                      ' action(s) requiring your attention'
                    :'No actions assigned to you'}

              </div>

              {source.note&&
                <p>{source.note}</p>
              }

            </div>

          )}

        </div>

      }

    </>}


    <details className="executive-responsibility-instructions-7235">
      <summary>About these management responsibilities</summary>

    <p style={{
      color:'#425762',
      fontSize:13,
      marginBottom:0,
    }}>

      Financial approval checks currently use development records.
      Project expense and payroll checks retrieve applicable
      approval records across existing projects.
      Customer payment checks cover authorized
      recorded payments. Commercial checks cover prepared current
      release packages, including Installation Manager assignment.
      Installation scheduling and inspection tasks belong to the assigned
      Installation Manager. Use Installation and completion oversight
      to review progress. Complete executive coverage and completion
      responsibilities remain subject to consolidated acceptance. Opening an action does not approve a record
      or authorize a financial transaction.

    </p>
    </details>

  </section>

    {selectedPayment7153&&
      <PaymentDiscrepancyReview7153
        key={actorRole+':'+selectedPayment7153.payment_id}
        api={api}
        item={selectedPayment7153}
        onClose={()=>setPaymentReview7153(null)}
        onResolved={()=>{
          setPaymentReview7153(null);
          setRefresh(value=>value+1);
        }}
        onOpenPayments={()=>{
          setPaymentReview7153(null);
          onNavigate('customerPayments',selectedPayment7153.project_id);
        }}
      />}

    {depositInventory7143&&depositReview7143!==null&&
      <SharedDepositExceptions7143
        key={actorRole+':'+depositReview7143}
        api={api}
        actorRole={actorRole}
        inventory={depositInventory7143}
        initialProjectId={depositReview7143}
        onClose={closeDeposit7143}
        onChanged={()=>setDepositChanged7143(true)}
      />}

    {depositChanged7143&&
      <p role="status">
        Close deposit exception review to refresh the
        management responsibility inventory.
      </p>}

    {sources!==null&&sources.length>0&&<>

<details
  className="executive-responsibility-disclosure-7235"
  aria-label="Awaiting Others"
  style={{
    border:'1px solid var(--veridian-silver)',
    borderLeft:'6px solid var(--veridian-silver)',
    borderRadius:8,
    padding:14,
    marginTop:12,
    marginBottom:12,
    color:'#142B3B',
    background:'#FFFFFF',
  }}>
  <summary>Awaiting Others</summary>

  <p style={{margin:'0 0 8px'}}>
    Work awaiting another authorized reviewer
    is separate from your own approval actions.
  </p>

  {sources.filter(item=>
    !item.unavailable &&
    item.sharedProjectResponsibility!==undefined
  ).map(item=>(
    <div key={item.name} style={{marginBottom:12}}>
      <strong>{item.name}</strong>
      {item.sharedProjectResponsibility!.waitingProjects.length===0
        ?<p>No shared project approvals awaiting another reviewer.</p>
        :<ul>
          {item.sharedProjectResponsibility!.waitingProjects.map(project=>(
            <li key={project.projectId}>
              {project.projectCode}
              {' - Awaiting independent approval'}
            </li>
          ))}
        </ul>
      }
    </div>
  ))}

  {sources.filter(item=>
    !item.unavailable &&
    item.sharedProjectResponsibility===undefined &&
    typeof item.note==='string' &&
    /\b([1-9]\d*)\s+[^.\r\n]*?\bawaiting another reviewer\b/i.test(item.note)
  ).map(item=>(
    <div key={item.name} style={{marginBottom:8}}>
      <strong>{item.name}</strong>
      <p style={{margin:'4px 0 0'}}>{item.note}</p>
    </div>
  ))}

  {depositInventory7143&&
    depositInventory7143.rows.some(
      row=>row.category==='AWAITING_OTHERS'
    )&&<div>
      <strong>Deposit exceptions</strong>
      <ul>
        {depositInventory7143.rows.filter(
          row=>row.category==='AWAITING_OTHERS'
        ).map(row=>
          <li key={row.project_id}>
            {row.customer_name+' - '+row.project_code}
            {' | '}{row.reason}
          </li>
        )}
      </ul>
    </div>}

  <small>
    Project identities are shown for the validated shared
    expense and payroll approval inventories. Other sources
    may provide notices only. See View checked sources
    for incomplete checks.
  </small>
</details>

<details
  className="executive-responsibility-disclosure-7235"
  aria-label="Completed"
  style={{
    border:'1px solid var(--veridian-silver)',
    borderLeft:'6px solid #087F75',
    borderRadius:8,
    padding:14,
    marginTop:12,
    marginBottom:12,
    color:'#142B3B',
    background:'#FFFFFF',
  }}>
  <summary>Completed</summary>

  {sources.filter(item=>
    !item.unavailable &&
    item.sharedProjectResponsibility!==undefined
  ).map(item=>(
    <p key={item.name} style={{margin:'0 0 8px'}}>
      <strong>{item.name}: </strong>
      {item.sharedProjectResponsibility!.completedCount}
      {' shared project approval record(s) complete.'}
    </p>
  ))}

  {depositInventory7143&&
    <p>
      <strong>Deposit exceptions: </strong>
      {depositInventory7143.counts.COMPLETED}
      {' approved exception record(s) complete.'}
    </p>}

  <small>
    These counts cover validated shared project expense
    and payroll approval records and retained approved
    deposit exceptions, not entire projects
    or every management responsibility. Other completed
    work remains available in its individual workspace.
  </small>
</details>

    </>}
  </>;
}