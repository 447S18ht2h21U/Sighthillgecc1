import {useEffect,useState} from 'react';

type API=<T>(
  path:string,method?:string,data?:unknown
)=>Promise<T>;

type Pending={
  kind:string;
  record_id:string;
  label:string;
  reference:string;
  display_reference?:string;
  approval_available:boolean;
};

type Source={
  report_scope:string;
  read_only:boolean;
  approval_summary_only:boolean;
  trial_balance_calculated:boolean;
  actor_role:string;
  development_only:boolean;
  operational_posting_enabled:boolean;
  financial_posting_authorized:boolean;
  accounting_policy_approved:boolean;
  lender_ready:boolean;
  pending_approval_count:number;
  pending_approvals:Pending[];
};

const kinds=[
  'ACCOUNTING_PERIOD_OPENING',
  'ACCOUNTING_PERIOD_CLOSING',
  'CORPORATE_JOURNAL',
];

function validate(result:Source,actorRole:string){

  if(
    result.report_scope!==
      'FICTIONAL_ACCOUNTING_APPROVAL_SUMMARY'||
    result.actor_role!==actorRole||
    result.read_only!==true||
    result.approval_summary_only!==true||
    result.trial_balance_calculated!==false||
    result.development_only!==true||
    result.operational_posting_enabled!==false||
    result.financial_posting_authorized!==false||
    result.accounting_policy_approved!==false||
    result.lender_ready!==false||
    !Array.isArray(result.pending_approvals)||
    result.pending_approval_count!==
      result.pending_approvals.length
  ){
    throw new Error(
      'Accounting approval information requires review.'
    );
  }

  const seen=new Set<string>();

  for(const item of result.pending_approvals){

    const key=item.kind+':'+item.record_id;

    if(
      !kinds.includes(item.kind)||
      item.approval_available!==true||
      !/^[a-f0-9]{8}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{12}$/i.test(
        item.record_id
      )||
      !item.label||
      !item.reference||
      seen.has(key)
    ){
      throw new Error(
        'Accounting approval record requires review.'
      );
    }

    seen.add(key);
  }

  return result.pending_approvals;
}

export async function loadAccountingApprovals6307(
  api:API,
  actorRole:string,
){
  return validate(
    await api<Source>('accounting-approvals/'),
    actorRole,
  );
}


export function ManagementAccountingApprovals6234({
  api,actorRole,revision,onOpen,
}:{
  api:API;
  actorRole:string;
  revision:number;
  onOpen:(target:string)=>void;
}){

  const [rows,setRows]=useState<Pending[]|null>(null);
  const [error,setError]=useState('');
  const [refresh,setRefresh]=useState(0);
  const [expanded,setExpanded]=useState(false);

  useEffect(()=>{

    let active=true;

    setRows(null);
    setError('');

    void api<Source>('accounting-approvals/')
      .then(result=>{

        if(active)setRows(
          validate(result,actorRole)
        );

      }).catch(()=>{

        if(active)setError(
          'Accounting approvals are unavailable. Refresh to retry.'
        );

      });

    return ()=>{active=false;};

  },[api,actorRole,revision,refresh]);

  return <section className="management-section-6113">

    <div className="management-period-heading-6117A">

      <h3>Pending Accounting Approvals</h3>

      <button type="button" className="quiet"
        disabled={rows===null&&!error}
        onClick={()=>setRefresh(value=>value+1)}>
        Refresh accounting approvals
      </button>

    </div>

    {error&&<p role="alert" className="error">
      {error}
    </p>}

    {!error&&rows===null&&<p role="status">
      Checking accounting approvals...
    </p>}

    {rows!==null&&<>

      <p>
        <strong>{rows.length}</strong>
        {' '}accounting approvals require your attention.
      </p>

      {rows.length>0&&
        <button type="button" className="quiet"
          aria-expanded={expanded}
          onClick={()=>setExpanded(value=>!value)}>
          {expanded
            ?'Hide accounting approvals'
            :'View accounting approvals'}
        </button>
      }

      {expanded&&rows.map(item=>
        <div key={item.kind+item.record_id}
          style={{
            marginTop:12,
            padding:12,
            border:'1px solid #829DAA',
            borderRadius:6,
          }}>

          <strong>{item.label}</strong>

          <p>{item.display_reference||item.reference}</p>

          <button type="button"
            onClick={()=>onOpen(
              'accounting:'+item.kind+':'+item.record_id
            )}>
            Review for approval
          </button>

        </div>
      )}

    </>}

    <p className="muted">
      Fictional accounting records only.
      These approvals do not authorize actual financial posting.
    </p>

  </section>;
}
