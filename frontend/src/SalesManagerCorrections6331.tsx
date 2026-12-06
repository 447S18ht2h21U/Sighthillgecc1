import { useEffect, useRef, useState } from 'react';

import {
  useRequiredInformation6325,
  RequiredInformationSummary6325,
  RequiredInformationError6325,
  RequiredMarker6325,
} from './RequiredInformation6325';


type API = <T>(
  path:string,
  method?:string,
  data?:unknown
)=>Promise<T>;


type Reason={
  decision_id:string;
  returned_package_id:string;
  reason:string;
  returned_at:string;
};


type CorrectionAction={
  project_id:string;
  project_code:string;
  customer_name:string;
  reasons:Reason[];
  blocker:string;
};


type Inventory={
  report_scope:string;
  actor_role:string;
  read_only:boolean;
  inventory_complete:boolean;
  action_count:number;
  actions:CorrectionAction[];
  approval_granted:boolean;
  sending_authorized:boolean;
};


type Confirmation={
  package_id:string;
  project_id:string;
  correction_required:boolean;
  confirmed:boolean;
  confirmation_available:boolean;
  approval_granted:boolean;
  sending_authorized:boolean;
  reasons:Reason[];
  blocker:string;
};


function validReasons(reasons:Reason[]){

  return Array.isArray(reasons)&&reasons.every(
    item=>Boolean(
      item&&
      typeof item.decision_id==='string'&&
      typeof item.reason==='string'&&
      item.reason.trim()&&
      typeof item.returned_package_id==='string'
    )
  );

}


function checkInventory(value:Inventory){

  if(
    !value||
    value.report_scope!=='ASSIGNED_COMMERCIAL_CORRECTIONS'||
    value.actor_role!=='SALES_MANAGER'||
    value.read_only!==true||
    value.inventory_complete!==true||
    value.approval_granted!==false||
    value.sending_authorized!==false||
    !Array.isArray(value.actions)||
    value.action_count!==value.actions.length||
    new Set(value.actions.map(a=>a.project_id)).size
      !==value.actions.length||
    value.actions.some(a=>
      !a.project_id||
      !a.project_code||
      !a.customer_name||
      !validReasons(a.reasons)||
      a.reasons.length===0||
      typeof a.blocker!=='string'
    )
  ){

    throw new Error(
      'Commercial corrections could not be verified.'
    );

  }

  return value.actions;

}


function checkConfirmation(
  value:Confirmation,
  packageId:string
){

  if(
    !value||
    value.package_id!==packageId||
    value.approval_granted!==false||
    value.sending_authorized!==false||
    typeof value.correction_required!=='boolean'||
    typeof value.confirmed!=='boolean'||
    typeof value.confirmation_available!=='boolean'||
    typeof value.blocker!=='string'||
    !validReasons(value.reasons)||
    value.correction_required!==(value.reasons.length>0)||
    (value.confirmed&&value.confirmation_available)||
    (
      !value.correction_required&&
      (value.confirmed||value.confirmation_available)
    )
  ){

    throw new Error(
      'Correction confirmation could not be verified.'
    );

  }

  return value;

}


export function SalesManagerCorrectionActions6331({
  api,actorId,onOpenProject,embedded7130=false,
}:{
  api:API;
  actorId:string;
  onOpenProject:(id:string)=>void;
  embedded7130?:boolean;
}){

  const [actions,setActions]=
    useState<CorrectionAction[]>([]);

  const [loading,setLoading]=useState(true);

  const [error,setError]=useState('');

  const [revision,setRevision]=useState(0);


  useEffect(()=>{

    let active=true;

    setLoading(true);
    setError('');
    setActions([]);

    api<Inventory>('commercial-correction-actions/')
      .then(checkInventory)
      .then(rows=>{
        if(active)setActions(rows);
      })
      .catch(cause=>{
        if(active)setError(
          cause instanceof Error
            ?cause.message:String(cause)
        );
      })
      .finally(()=>{
        if(active)setLoading(false);
      });

    return ()=>{active=false;};

  },[api,actorId,revision]);


  return <section
    className={embedded7130 ? undefined : 'sandbox-package'}
    aria-label="Outstanding commercial corrections">

    <div className="actions">

      {embedded7130
        ? <h3>Commercial document corrections</h3>
        : <h2 style={{
      borderLeft:'6px solid var(--veridian-action-amber, #D97706)',
      background:'#FFFFFF',
      color:'#142B3B',
      padding:'10px 12px',
      borderRadius:6,
    }}>Action Required</h2>}

      <button type="button"
        className="quiet"
        disabled={loading}
        onClick={()=>setRevision(value=>value+1)}>
        Refresh actions
      </button>

    </div>

    {loading&&<p role="status">
      Checking commercial correction requirements...
    </p>}

    {error&&<div role="alert" style={{
      border:'1px solid #C39A58',
      borderRadius:8,
      padding:14,
      color:'#77501C',
      background:'#FFF7E6',
    }}>

      <strong>Unable to verify commercial corrections</strong>

      <p>{error}</p>

      <p>Refresh actions before relying on this list.</p>

    </div>}

    {!loading&&!error&&actions.length===0&&
      <p>No assigned commercial corrections require your attention.</p>
    }

    {!loading&&!error&&actions.length>0&&<>

      <p><strong>
        {actions.length===1
          ?'1 project requires commercial correction.'
          :actions.length+' projects require commercial correction.'}
      </strong></p>

      {actions.map(action=>

        <div key={action.project_id}
          style={{
            border:'1px solid #C39A58',
            borderRadius:8,
            padding:14,
            margin:'10px 0',
            color:'#77501C',
            background:'#FFF7E6',
          }}>

          <strong>
            Commercial documents require correction
          </strong>

          <h3>{action.customer_name}</h3>

          <p>{action.project_code}</p>

          <strong>Reason returned by management</strong>

          {action.reasons.map(item=>
            <p key={item.decision_id}
              style={{whiteSpace:'pre-wrap'}}>
              {item.reason}
            </p>
          )}

          <p>{action.blocker}</p>

          <button type="button"
            onClick={()=>onOpenProject(action.project_id)}>
            Review and correct
          </button>

        </div>

      )}

    </>}

    <p className="muted">
      This section currently checks commercial document
      corrections only.
    </p>

  </section>;

}


export function SalesManagerCorrectionConfirmation6331({
  packageId,api,busy,onConfirmed,
}:{
  packageId:string;
  api:API;
  busy:boolean;
  onConfirmed:()=>Promise<void>;
}){

  const [state,setState]=
    useState<Confirmation|null>(null);

  const [checked,setChecked]=useState(false);

  const [loading,setLoading]=useState(true);

  const [working,setWorking]=useState(false);

  const [error,setError]=useState('');

  const [revision,setRevision]=useState(0);

  const inFlight=useRef(false);

  const validation=useRequiredInformation6325();

  const fieldId='commercial-corrections-reviewed-'+packageId;

  const path=
    'commercial-correction-confirmation/'+packageId+'/';


  useEffect(()=>{

    let active=true;

    setState(null);
    setLoading(true);
    setChecked(false);
    setError('');
    validation.reset();

    api<Confirmation>(path)
      .then(value=>checkConfirmation(value,packageId))
      .then(value=>{
        if(active)setState(value);
      })
      .catch(cause=>{
        if(active)setError(
          cause instanceof Error
            ?cause.message:String(cause)
        );
      })
      .finally(()=>{
        if(active)setLoading(false);
      });

    return ()=>{active=false;};

  },[api,path,packageId,revision]);


  async function submit(){

    if(
      inFlight.current||
      busy||
      loading||
      !state?.confirmation_available||
      state.package_id!==packageId
    )return;

    if(!validation.validate(
      checked?[]:[{
        fieldId,
        message:
          'Confirm that you addressed the requested corrections and reviewed the corrected documents.',
      }]
    ))return;

    inFlight.current=true;

    setWorking(true);
    setError('');

    try{

      const result=checkConfirmation(
        await api<Confirmation>(path,'POST',{
          corrections_reviewed:true,
        }),
        packageId
      );

      if(!result.confirmed){
        throw new Error(
          'Correction confirmation was not verified.'
        );
      }

      setState(result);
      setChecked(false);
      validation.reset();

      await onConfirmed();

    }catch(cause){

      setError(
        cause instanceof Error
          ?cause.message:String(cause)
      );

    }finally{

      inFlight.current=false;

      setWorking(false);

    }

  }


  if(loading){

    return <p role="status">
      Checking correction confirmation...
    </p>;

  }


  if(!state){

    return <div role="alert">

      <p>{error||'Correction confirmation is unavailable.'}</p>

      <button type="button"
        className="quiet"
        disabled={busy||working}
        onClick={()=>setRevision(value=>value+1)}>
        Retry correction check
      </button>

    </div>;

  }


  if(!state.correction_required)return null;


  return <section className="sandbox-package">

    <h4>Commercial corrections</h4>

    {error&&<p role="alert" className="error">{error}</p>}

    <strong>Requested corrections</strong>

    {state.reasons.map(item=>
      <p key={item.decision_id}
        style={{whiteSpace:'pre-wrap'}}>
        {item.reason}
      </p>
    )}

    {state.confirmed?<p role="status"
      style={{color:'#087F75',fontWeight:600}}>
      Correction confirmation recorded.
      Independent management review is required before release.
    </p>:

    state.confirmation_available?<>

      <h4>Return for management review</h4>

      <p>Corrected commercial information detected.</p>

      <RequiredInformationSummary6325
        issues={validation.issues}/>

      <div className={
        validation.message(fieldId)
          ?'veridian-required-field--invalid'
          :undefined
      }>

        <label style={{
          display:'flex',
          alignItems:'flex-start',
          gap:10,
        }}>

          <input type="checkbox"
            {...validation.attributes(fieldId)}
            aria-required="true"
            checked={checked}
            disabled={busy||working}
            style={{
              width:'auto',
              flex:'0 0 auto',
              margin:'3px 0 0',
            }}
            onChange={event=>{

              setChecked(event.target.checked);

              if(event.target.checked){
                validation.clearField(fieldId);
              }

            }}/>

          <span>
            I confirm that I have addressed the
            corrections requested by management and
            reviewed the corrected Contract and Invoice.
            <RequiredMarker6325/>
          </span>

        </label>

        <RequiredInformationError6325
          fieldId={fieldId}
          message={validation.message(fieldId)}/>

      </div>

      <button type="button"
        disabled={busy||working}
        onClick={()=>void submit()}>
        {working
          ?'Recording confirmation...'
          :'Submit for management review'}
      </button>

      <p className="muted">
        Submitting corrected documents does not approve
        or send them.
      </p>

    </>:<div role="status"
      style={{
        border:'1px solid #C39A58',
        background:'#FFF7E6',
        color:'#77501C',
        borderRadius:8,
        padding:12,
      }}>

        <strong>Outstanding requirement</strong>

        <p>
          {state.blocker||
            'Correction confirmation is not available.'}
        </p>

    </div>}

  </section>;

}
