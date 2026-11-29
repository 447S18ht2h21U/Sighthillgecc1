import {useEffect,useState} from 'react';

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
  'executiveCommercialReview';


type ActionRow={
  id:string;
  label:string;
  detail:string;
  destination:Destination;
  projectId?:string;
};


type ActionSource={
  name:string;
  rows:ActionRow[];
  unavailable:boolean;
  note?:string;
};


type Snapshot={
  actorRole:string;
  revision:number;
  refresh:number;
  api:API;
  sources:ActionSource[];
};


type Props={
  api:API;
  actorRole:string;
  revision:number;
  onChecking:(checking:boolean)=>void;
  onNavigate:(
    destination:Destination,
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

    case 'financialReports':
      return 'Review for approval';

    case 'customerPayments':
      return 'Review payment records';

    case 'executiveCommercialReview':
      return 'Review commercial documents';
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

  const [showSources,setShowSources]=useState(false);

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
      Promise<ActionSource>,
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
        projectSource(api,'expense'),
      ],
      [
        'Project payroll preparation',
        projectSource(api,'payroll'),
      ],
      [
        'Accounts Payable',
        vendorApprovalSource(api,actorRole),
      ],
      [
        'Corporate Accounting',
        accountingSource(api,actorRole),
      ],
      [
        'Customer payments',
        customerPaymentSource6311(api,actorRole),
      ],
      [
        'Commercial documents',
        executiveCommercialSource6335(api,actorRole),
      ],
    ];

    void Promise.allSettled(
      tasks.map(task=>task[1])
    ).then(results=>{

      if(!active)return;

      const sources=results.map((result,index)=>
        result.status==='fulfilled'
          ?checkedSource(
            tasks[index][0],
            result.value,
          )
          :unavailableSource(tasks[index][0])
      );

      setSnapshot({
        actorRole,
        revision,
        refresh,
        api,
        sources,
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
    onChecking,
  ]);


  const sources=
    snapshot&&
    snapshot.actorRole===actorRole&&
    snapshot.revision===revision&&
    snapshot.refresh===refresh&&
    snapshot.api===api
      ?snapshot.sources
      :null;

  const loading=sources===null;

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
    rows.length>0||incomplete;


  if(!authorized)return null;


  return <section
    aria-label="Action Required"
    aria-busy={loading}
    style={{
      background:'#F7F8F5',
      color:'#142B3B',
      border:'1px solid #D7E3E7',
      borderLeft:
        '5px solid '+(
          needsAttention?'#C39A58':'#087F75'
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


    {loading&&
      <ProcessingBanner6279
        title="Checking for outstanding work..."
        detail="VERIDIAN is checking your connected management responsibilities."
      />
    }


    {!loading&&<>

      <div aria-live="polite">

        {incomplete
          ?<div role="status" style={{
            marginTop:14,
            padding:12,
            background:'#FFF4DE',
            color:'#704B10',
            border:'1px solid #C39A58',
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

            ?<div style={{marginTop:14}}>

              <strong style={{color:'#087F75'}}>
                You're up to date
              </strong>

              <p>
                No actions require your attention
                in the connected workflows.
              </p>

            </div>

            :<div style={{marginTop:14}}>

              <strong>
                {rows.length} action
                {rows.length===1?'':'s'}
                {' '}{rows.length===1?'requires':'require'}
                {' '}your attention.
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
            border:'1px solid #D7E3E7',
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
                borderTop:'1px solid #D7E3E7',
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
                onClick={()=>onNavigate(
                  row.destination,
                  row.projectId,
                )}>
                {reviewLabel(row.destination)}
              </button>

            </div>

          )}

        </section>

      )}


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
        {' '}of {sources.length} connected management
        action sources fully checked.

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
          border:'1px solid #D7E3E7',
          borderRadius:6,
        }}>

          {sources.map(source=>

            <div
              key={source.name}
              style={{
                borderBottom:'1px solid #D7E3E7',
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


    <p style={{
      color:'#425762',
      fontSize:13,
      marginBottom:0,
    }}>

      Financial approval checks currently use development records.
      Project expense and payroll checks cover one designated
      fictional project. Customer payment checks cover authorized
      recorded payments. Commercial checks cover prepared current
      release packages. Installation and project completion checks
      are not yet connected. Opening an action does not approve a record
      or authorize a financial transaction.

    </p>

  </section>;

}
