import {useEffect,useRef,useState} from 'react';

type API=<T>(
  path:string,
  method?:string,
  data?:unknown,
)=>Promise<T>;

const endpoint7143='shared-deposit-exceptions/';

const uuid7143=
  /^[a-f0-9]{8}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{12}$/i;

const categories7143=[
  'ACTION_REQUIRED',
  'AWAITING_OTHERS',
  'COMPLETED',
  'REQUIRES_REVIEW',
] as const;

type Category=typeof categories7143[number];

type Operation='request'|'approve'|'reject'|'revoke';

type Responsibility={
  project_id:string;
  project_code:string;
  customer_name:string;
  msr_id:string;
  exception_id:string|null;
  exception_status:string|null;
  category:Category;
  responsibility:string;
  reason:string;
};

type Record7143={
  id:string;
  status:string;
  request_reason:string;
  decision_reason:string;
  revocation_reason:string;
  requested_by_id:string;
  decided_by_id:string|null;
  decided_at:string|null;
  revoked_at:string|null;
};

type Detail7143={
  report_scope:string;
  actor_id:string;
  actor_role:string;
  project_id:string;
  project_code:string;
  customer_name:string;
  msr_id:string;
  category:Category;
  responsibility:string;
  reason:string;
  exception:Record7143|null;
  valid_approved_exception:boolean;
  development_only:boolean;
};

type Inventory7143={
  report_scope:string;
  actor_id:string;
  actor_role:string;
  read_only:boolean;
  projects_checked:number;
  exception_responsibility_count:number;
  counts:Record<Category,number>;
  rows:Responsibility[];
};

function text7143(value:unknown):value is string{
  return typeof value==='string'&&value.trim().length>0;
}

function id7143(value:unknown):value is string{
  return typeof value==='string'&&uuid7143.test(value);
}

function count7143(value:unknown):value is number{
  return typeof value==='number'&&
    Number.isSafeInteger(value)&&value>=0;
}

function noAuthority7143(value:unknown){
  if(!value||typeof value!=='object'){
    throw new Error('Deposit exception evidence is unavailable.');
  }

  const data=value as Record<string,unknown>;

  for(const key of [
    'payment_verification_authorized',
    'bank_confirmation_authorized',
    'commercial_release_authorized',
    'installation_authorized',
    'receipt_authorized',
    'financial_posting_authorized',
  ]){
    if(data[key]!==false){
      throw new Error('Unexpected deposit exception authority.');
    }
  }
}

export function validateDepositInventory7143(
  data:Inventory7143,
  actorRole:string,
){
  noAuthority7143(data);

  if(
    data.report_scope!=='AUTHORIZED_DEPOSIT_EXCEPTION_RESPONSIBILITIES'||
    data.actor_role!==actorRole||
    !id7143(data.actor_id)||
    data.read_only!==true||
    (data as unknown as Record<string,unknown>)
      .exception_decision_authorized!==false||
    !count7143(data.projects_checked)||
    !count7143(data.exception_responsibility_count)||
    !Array.isArray(data.rows)||
    data.rows.length!==data.exception_responsibility_count||
    data.rows.length>data.projects_checked||
    !data.counts
  ){
    throw new Error('Deposit exception inventory requires review.');
  }

  const seen=new Set<string>();

  for(const row of data.rows){

    if(
      !row||
      !id7143(row.project_id)||
      !id7143(row.msr_id)||
      seen.has(row.project_id)||
      !text7143(row.project_code)||
      !text7143(row.customer_name)||
      !text7143(row.reason)||
      !text7143(row.responsibility)||
      !categories7143.includes(row.category)||
      (row.exception_id!==null&&!id7143(row.exception_id))||
      (row.exception_status!==null&&
        !text7143(row.exception_status))
    ){
      throw new Error('Deposit exception project identity requires review.');
    }

    seen.add(row.project_id);

    if(row.category==='ACTION_REQUIRED'){
      const permitted=
        actorRole==='COMPTROLLER'
          ?row.responsibility==='REQUEST_DEPOSIT_EXCEPTION'&&
            row.exception_id===null&&row.exception_status===null
          :actorRole==='CEO'&&
            row.responsibility==='DECIDE_DEPOSIT_EXCEPTION'&&
            id7143(row.exception_id)&&
            row.exception_status==='REQUESTED';

      if(!permitted){
        throw new Error('Unexpected deposit exception responsibility.');
      }
    }

    if(row.category==='COMPLETED'&&(
      row.responsibility!=='DEPOSIT_EXCEPTION_APPROVED'||
      row.exception_status!=='APPROVED'||
      !id7143(row.exception_id)
    )){
      throw new Error('Completed deposit exception requires review.');
    }
  }

  for(const category of categories7143){
    if(
      !count7143(data.counts[category])||
      data.counts[category]!==data.rows.filter(
        row=>row.category===category
      ).length
    ){
      throw new Error('Deposit exception totals do not reconcile.');
    }
  }

  return data;
}

export async function depositExceptionSource7143(
  api:API,
  actorRole:string,
){
  const data=validateDepositInventory7143(
    await api<Inventory7143>(endpoint7143),
    actorRole,
  );

  const rows=data.rows.filter(row=>
    row.category==='ACTION_REQUIRED'||
    row.category==='REQUIRES_REVIEW'
  ).map(row=>({
    id:'deposit-exception:'+row.project_id,
    label:
      (row.category==='REQUIRES_REVIEW'
        ?'Review deposit exception'
        :row.responsibility==='REQUEST_DEPOSIT_EXCEPTION'
          ?'Request deposit exception'
          :'Decide deposit exception')+
      ' - '+row.customer_name,
    detail:row.project_code+' | '+row.reason,
    destination:'depositExceptions' as const,
    projectId:row.project_id,
  }));

  return {
    name:'Deposit exceptions',
    rows,
    unavailable:false,
    depositInventory7143:data,
  };
}

function validateDetail7143(
  detail:Detail7143,
  actorRole:string,
  inventory:Inventory7143,
  selected:Responsibility,
){
  noAuthority7143(detail);

  if(
    detail.report_scope!=='AUTHORIZED_DEPOSIT_EXCEPTION_DETAIL'||
    detail.actor_role!==actorRole||
    detail.actor_id!==inventory.actor_id||
    detail.project_id!==selected.project_id||
    detail.msr_id!==selected.msr_id||
    detail.project_code!==selected.project_code||
    detail.customer_name!==selected.customer_name||
    detail.development_only!==true||
    !categories7143.includes(detail.category)||
    !text7143(detail.reason)||
    !text7143(detail.responsibility)||
    typeof detail.valid_approved_exception!=='boolean'
  ){
    throw new Error(
      'The agreement or exception evidence changed. Refresh actions.'
    );
  }

  if(detail.exception!==null){
    const record=detail.exception;

    if(
      !record||
      !id7143(record.id)||
      !id7143(record.requested_by_id)||
      !text7143(record.status)||
      !text7143(record.request_reason)||
      typeof record.decision_reason!=='string'||
      typeof record.revocation_reason!=='string'||
      (record.decided_by_id!==null&&
        !id7143(record.decided_by_id))
    ){
      throw new Error('Retained deposit exception evidence requires review.');
    }
  }

  if(
    detail.valid_approved_exception&&
    detail.exception?.status!=='APPROVED'
  ){
    throw new Error('Approved exception status is inconsistent.');
  }

  return detail;
}

function operations7143(
  detail:Detail7143|null,
  actorRole:string,
):Operation[]{
  if(!detail)return [];

  if(
    actorRole==='COMPTROLLER'&&
    detail.category==='ACTION_REQUIRED'&&
    detail.responsibility==='REQUEST_DEPOSIT_EXCEPTION'&&
    detail.exception===null
  ){
    return ['request'];
  }

  if(
    actorRole==='CEO'&&
    detail.category==='ACTION_REQUIRED'&&
    detail.responsibility==='DECIDE_DEPOSIT_EXCEPTION'&&
    detail.exception?.status==='REQUESTED'&&
    detail.exception.requested_by_id!==detail.actor_id
  ){
    return ['approve','reject'];
  }

  if(
    actorRole==='CEO'&&
    detail.exception?.status==='APPROVED'
  ){
    return ['revoke'];
  }

  return [];
}

const operationLabels7143:Record<Operation,string>={
  request:'Submit exception request',
  approve:'Approve payment exception',
  reject:'Reject payment exception',
  revoke:'Revoke payment exception',
};

export function SharedDepositExceptions7143({
  api,
  actorRole,
  inventory,
  initialProjectId,
  onClose,
  onChanged,
}:{
  api:API;
  actorRole:string;
  inventory:Inventory7143;
  initialProjectId:string;
  onClose:()=>void;
  onChanged:()=>void;
}){
  const [projectId,setProjectId]=useState(initialProjectId);
  const [detail,setDetail]=useState<Detail7143|null>(null);
  const [loading,setLoading]=useState(true);
  const [busy,setBusy]=useState(false);
  const [error,setError]=useState('');
  const [reason,setReason]=useState('');
  const [reviewed,setReviewed]=useState(false);
  const [fictional,setFictional]=useState(false);
  const [operation,setOperation]=useState<Operation|null>(null);
  const [reload,setReload]=useState(0);
  const [success,setSuccess]=useState('');
  const submitting=useRef(false);
  const active=useRef(true);

  const selected=inventory.rows.find(
    row=>row.project_id===projectId
  );

  useEffect(()=>{
    active.current=true;
    return ()=>{active.current=false;};
  },[]);

  useEffect(()=>{
    let current=true;

    setDetail(null);
    setError('');
    setReason('');
    setReviewed(false);
    setFictional(false);
    setOperation(null);

    if(!selected){
      setLoading(false);
      return;
    }

    setLoading(true);

    void api<Detail7143>(
      endpoint7143+'?project='+encodeURIComponent(projectId)
    ).then(result=>{
      const verified=validateDetail7143(
        result,actorRole,inventory,selected
      );

      if(current)setDetail(verified);

    }).catch(err=>{
      if(current)setError(
        err instanceof Error?err.message:String(err)
      );

    }).finally(()=>{
      if(current)setLoading(false);
    });

    return ()=>{current=false;};

  },[api,actorRole,inventory,projectId,selected,reload]);

  const allowed=operations7143(detail,actorRole);

  const canSubmit=Boolean(
    detail&&selected&&operation&&
    allowed.includes(operation)&&
    reason.trim()&&reviewed&&fictional&&
    !busy&&!loading
  );

  async function submit(){
    if(
      !canSubmit||!detail||!selected||!operation||
      submitting.current
    )return;

    submitting.current=true;
    setBusy(true);
    setError('');
    setSuccess('');

    const completedOperation=operation;

    try{
      const payload={
        operation,
        project_id:detail.project_id,
        msr_id:detail.msr_id,
        reason:reason.trim(),
        reviewed:true,
        fictional_confirmed:true,
        ...(operation==='request'
          ?{}
          :{exception_id:detail.exception?.id}),
      };

      const result=validateDetail7143(
        await api<Detail7143>(
          endpoint7143,'POST',payload
        ),
        actorRole,inventory,selected
      );

      const expectedStatus:Record<Operation,string>={
        request:'REQUESTED',
        approve:'APPROVED',
        reject:'REJECTED',
        revoke:'REVOKED',
      };

      if(result.exception?.status!==
        expectedStatus[completedOperation]){
        throw new Error(
          'The returned exception status requires review.'
        );
      }

      if(
        operation!=='request'&&
        result.exception?.id!==detail.exception?.id
      ){
        throw new Error(
          'The returned exception identity requires review.'
        );
      }

      if(!active.current)return;

      setDetail(result);
      setReason('');
      setReviewed(false);
      setFictional(false);
      setOperation(null);
      setSuccess('Deposit exception decision recorded.');
      onChanged();

    }catch(err){

      if(!active.current)return;

      setDetail(null);
      setReviewed(false);
      setFictional(false);
      setOperation(null);

      setError(
        (err instanceof Error?err.message:String(err))+
        ' Refresh the exception before attempting another operation.'
      );

    }finally{
      submitting.current=false;
      if(active.current)setBusy(false);
    }
  }

  return <section
    aria-label="Deposit exception review"
    className="management-section-6113">

    <h3>Deposit exception review</h3>

    <p>
      Payment after completion requires the retained
      CEO exception. Other commercial and installation
      requirements remain in effect.
    </p>

    <p className="muted">
      Fictional software acceptance only.
      Operational decisions are not enabled.
    </p>

    <label>
      Project and customer
      <select
        value={projectId}
        disabled={busy}
        onChange={event=>{
          setDetail(null);
          setSuccess('');
          setProjectId(event.target.value);
        }}>
        <option value="">Select a project</option>
        {inventory.rows.map(row=>
          <option
            key={row.project_id}
            value={row.project_id}>
            {row.project_code+' - '+row.customer_name}
          </option>
        )}
      </select>
    </label>

    {loading&&<p role="status">
      Loading verified deposit exception evidence...
    </p>}

    {error&&<p role="alert" className="error">
      {error}
    </p>}

    {success&&<p role="status">{success}</p>}

    {detail&&detail.project_id===projectId&&<>

      <h4>
        {detail.project_code} - {detail.customer_name}
      </h4>

      <p><strong>Payment terms:</strong> 100% upon completion</p>

      <p><strong>Exception status:</strong>{' '}
        {detail.exception?.status==='REQUESTED'
          ?'Awaiting CEO decision'
          :detail.exception?.status||'Not requested'}
      </p>

      <p>{detail.reason}</p>

      {detail.exception&&<>
        <p><strong>Request reason:</strong>{' '}
          {detail.exception.request_reason}
        </p>
        {detail.exception.decision_reason&&
          <p><strong>Decision reason:</strong>{' '}
            {detail.exception.decision_reason}
          </p>}
        {detail.exception.revocation_reason&&
          <p><strong>Revocation reason:</strong>{' '}
            {detail.exception.revocation_reason}
          </p>}
      </>}

      {allowed.length>0&&<>

        <label>
          Select an operation
          <select
            disabled={busy}
            value={operation||''}
            onChange={event=>{
              const value=event.target.value as Operation;
              setOperation(allowed.includes(value)?value:null);
              setReviewed(false);
              setFictional(false);
            }}>
            <option value="">Select an operation</option>
            {allowed.map(item=>
              <option key={item} value={item}>
                {operationLabels7143[item]}
              </option>
            )}
          </select>
        </label>

        {operation&&<>
          <label>
            Written reason
            <textarea
              value={reason}
              maxLength={2000}
              disabled={busy}
              onChange={event=>{
                setReason(event.target.value);
                setReviewed(false);
                setFictional(false);
              }}/>
          </label>

          <label style={{display:'flex',gap:8,alignItems:'center'}}>
            <input
              type="checkbox"
              style={{width:'auto'}}
              checked={reviewed}
              disabled={busy}
              onChange={event=>setReviewed(event.target.checked)}/>
            I reviewed the customer, project, current agreement
            and exception evidence.
          </label>

          <label style={{display:'flex',gap:8,alignItems:'center'}}>
            <input
              type="checkbox"
              style={{width:'auto'}}
              checked={fictional}
              disabled={busy}
              onChange={event=>setFictional(event.target.checked)}/>
            I confirm this operation is for fictional
            software acceptance only.
          </label>

          <button
            type="button"
            disabled={!canSubmit}
            onClick={()=>void submit()}>
            {busy?'Recording...':operationLabels7143[operation]}
          </button>
        </>}
      </>}

      {allowed.length===0&&<p>
        No exception decision is available to your role
        for this record.
      </p>}

    </>}

    <div className="actions">
      <button
        type="button"
        className="quiet"
        disabled={busy||loading||!selected}
        onClick={()=>setReload(value=>value+1)}>
        Refresh deposit exception
      </button>

      <button
        type="button"
        className="quiet"
        disabled={busy}
        onClick={onClose}>
        Close deposit exception review
      </button>
    </div>
  </section>;
}