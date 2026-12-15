import {useEffect,useRef,useState} from 'react';

type API=<T>(
  path:string,
  method?:string,
  data?:unknown
)=>Promise<T>;

type Manager={
  id:string;
  name:string;
  username:string;
};

type Assignment={
  id:string;
  manager:Manager;
  manager_active:boolean;
  assigned_by:string;
  assigned_at:string;
  msr_id:string;
  sandbox_only:boolean;
};

type State={
  project_id:string;
  package_id:string;
  binding_digest:string;
  commercial_signing_verified:boolean;
  assignment_current:boolean;
  assignment_required:boolean;
  assignment:Assignment|null;
  available_managers:Manager[];
  installation_authorized:boolean;
  development_only:boolean;
};

type ProjectRow=State&{
  project_code:string;
  customer_name:string;
  location:string;
};

type Inventory={
  action_required:ProjectRow[];
  completed:ProjectRow[];
  unavailable_projects:number;
  development_only:boolean;
  installation_authorized:boolean;
};

const endpoint='native-installation-handoff/';
const uuid=/^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;
const digest=/^[0-9a-f]{64}$/i;

function managerValid(value:Manager){
  return Boolean(
    value&&uuid.test(value.id)&&
    typeof value.name==='string'&&value.name.trim()&&
    typeof value.username==='string'&&value.username.trim()
  );
}

function verifyState(value:State,projectId?:string){

  if(
    !value||
    !uuid.test(value.project_id)||
    (projectId&&value.project_id!==projectId)||
    !uuid.test(value.package_id)||
    !digest.test(value.binding_digest)||
    value.development_only!==true||
    value.installation_authorized!==false||
    value.commercial_signing_verified!==true||
    typeof value.assignment_current!=='boolean'||
    typeof value.assignment_required!=='boolean'||
    value.assignment_current===value.assignment_required||
    !Array.isArray(value.available_managers)||
    !value.available_managers.every(managerValid)||
    new Set(value.available_managers.map(row=>row.id)).size
      !==value.available_managers.length||
    (
      value.assignment!==null&&(
        !value.assignment||
        !uuid.test(value.assignment.id)||
        !managerValid(value.assignment.manager)||
        typeof value.assignment.manager_active!=='boolean'||
        !uuid.test(value.assignment.msr_id)||
        value.assignment.sandbox_only!==true||
        typeof value.assignment.assigned_by!=='string'||
        !Number.isFinite(Date.parse(value.assignment.assigned_at))
      )
    )||
    (
      value.assignment_current&&(
        !value.assignment||
        !value.assignment.manager_active
      )
    )
  ){
    throw new Error(
      'Current assignment information could not be verified.'
    );
  }

  return value;
}

function verifyInventory(value:Inventory){

  if(
    !value||
    value.development_only!==true||
    value.installation_authorized!==false||
    !Array.isArray(value.action_required)||
    !Array.isArray(value.completed)||
    !Number.isInteger(value.unavailable_projects)||
    value.unavailable_projects<0
  ){
    throw new Error(
      'Installation Manager responsibilities could not be verified.'
    );
  }

  const seen=new Set<string>();

  for(const row of [...value.action_required,...value.completed]){

    verifyState(row);

    if(
      seen.has(row.project_id)||
      typeof row.project_code!=='string'||
      !row.project_code.trim()||
      typeof row.customer_name!=='string'||
      typeof row.location!=='string'
    ){
      throw new Error('Project assignment inventory requires review.');
    }

    seen.add(row.project_id);
  }

  if(
    value.action_required.some(row=>!row.assignment_required)||
    value.completed.some(row=>!row.assignment_current)
  ){
    throw new Error('Assignment responsibility status is inconsistent.');
  }

  return value;
}

export function NativeInstallationAssignment7424({
  api,
  actorRole,
}:{
  api:API;
  actorRole:string;
}){

  const authorized=['CEO','COMPTROLLER'].includes(actorRole);

  const [inventory,setInventory]=useState<Inventory|null>(null);
  const [selected,setSelected]=useState<ProjectRow|null>(null);
  const [managerId,setManagerId]=useState('');
  const [reason,setReason]=useState('');
  const [loading,setLoading]=useState(true);
  const [busy,setBusy]=useState(false);
  const [error,setError]=useState('');
  const [message,setMessage]=useState('');
  const [revision,setRevision]=useState(0);
  const [showCompleted,setShowCompleted]=useState(false);

  const locked=useRef(false);
  const mounted=useRef(true);

  useEffect(()=>{
    mounted.current=true;
    return ()=>{mounted.current=false;};
  },[]);

  useEffect(()=>{

    if(!authorized)return;

    let active=true;

    setLoading(true);
    setInventory(null);
    setError('');

    void api<Inventory>(endpoint)
      .then(result=>{
        const verified=verifyInventory(result);
        if(active)setInventory(verified);
      })
      .catch(cause=>{
        if(active)setError(
          cause instanceof Error
            ?cause.message
            :'Assignment responsibilities could not be loaded.'
        );
      })
      .finally(()=>{
        if(active)setLoading(false);
      });

    return ()=>{active=false;};

  },[api,authorized,revision]);

  function refresh(){

    if(locked.current)return;

    setSelected(null);
    setManagerId('');
    setReason('');
    setInventory(null);
    setRevision(value=>value+1);
  }

  async function open(row:ProjectRow){

    if(locked.current||busy||loading)return;

    locked.current=true;
    setBusy(true);
    setError('');
    setMessage('');
    setSelected(null);
    setManagerId('');
    setReason('');

    try{

      const result=verifyState(
        await api<State>(endpoint+row.project_id+'/'),
        row.project_id
      );

      if(
        result.package_id!==row.package_id||
        result.binding_digest!==row.binding_digest||
        result.assignment?.id!==row.assignment?.id
      ){
        throw new Error(
          'Project assignment information changed. Refresh responsibilities.'
        );
      }

      if(mounted.current)setSelected({...row,...result});

    }catch(cause){

      if(mounted.current)setError(
        cause instanceof Error?cause.message:'Assignment unavailable.'
      );

    }finally{

      locked.current=false;
      if(mounted.current)setBusy(false);
    }
  }

  const canSubmit=Boolean(
    selected&&
    selected.available_managers.some(row=>row.id===managerId)&&
    (
      !selected.assignment_current||
      selected.assignment?.manager.id!==managerId
    )&&
    (
      !selected.assignment||
      (reason.trim().length>0&&reason.trim().length<=2000)
    )&&
    !busy&&!loading
  );

  async function submit(){

    if(!selected||!canSubmit||locked.current)return;

    const current=selected;
    const requestedManager=managerId;

    locked.current=true;
    setBusy(true);
    setError('');
    setMessage('');

    try{

      const result=await api<State&{
        assignment_newly_recorded:boolean;
      }>(
        endpoint+current.project_id+'/',
        'POST',
        {
          binding_digest:current.binding_digest,
          installation_manager_id:requestedManager,
          expected_assignment_id:current.assignment?.id??null,
          reassignment_reason:current.assignment?reason.trim():'',
        }
      );

      const verified=verifyState(result,current.project_id);

      if(
        verified.package_id!==current.package_id||
        verified.binding_digest!==current.binding_digest||
        !verified.assignment_current||
        verified.assignment?.manager.id!==requestedManager||
        typeof result.assignment_newly_recorded!=='boolean'
      ){
        throw new Error(
          'The recorded assignment requires reconciliation.'
        );
      }

      if(mounted.current){

        setSelected(null);
        setManagerId('');
        setReason('');
        setInventory(null);
        setShowCompleted(true);
        setMessage(
          'Installation Manager assigned: '+
          verified.assignment.manager.name+
          '. Project responsibility transferred.'
        );
        setRevision(value=>value+1);
      }

    }catch(cause){

      if(mounted.current){

        setSelected(null);
        setManagerId('');
        setReason('');
        setInventory(null);
        setError(
          'Assignment status could not be confirmed. '+
          'Refresh responsibilities before trying again. '+
          (cause instanceof Error?cause.message:String(cause))
        );
      }

    }finally{

      locked.current=false;
      if(mounted.current)setBusy(false);
    }
  }

  if(!authorized)return null;

  function projectIdentity(row:ProjectRow){

    return <>
      <h4 style={{margin:'0 0 6px'}}>
        {row.customer_name||'Customer name unavailable'}
      </h4>
      <p style={{margin:'4px 0'}}>{row.location}</p>
      <p className="muted" style={{margin:'4px 0'}}>
        {row.project_code}
      </p>
    </>;
  }

  function projectRow(row:ProjectRow){

    return <article
      key={row.project_id}
      style={{
        border:'1px solid #829DAA',
        borderRadius:6,
        padding:14,
        margin:'10px 0',
        background:'#FFFFFF',
      }}
    >
      {projectIdentity(row)}

      <p style={{color:'#087F75',fontWeight:700}}>
        Commercial signing complete
      </p>

      {row.assignment&&<p>
        Current Installation Manager:
        {' '}<strong>{row.assignment.manager.name}</strong>
      </p>}

      <button
        type="button"
        disabled={busy||loading}
        onClick={()=>void open(row)}
      >
        {row.assignment
          ?'Review or change assignment'
          :'Assign Installation Manager'}
      </button>
    </article>;
  }

  return <section
    aria-label="Installation Manager assignment"
    style={{
      border:'1px solid #829DAA',
      borderRadius:8,
      padding:18,
      margin:'18px 0',
      background:'#F7F8F5',
      color:'#142B3B',
    }}
  >

    <h2 style={{marginTop:0}}>Installation Manager Assignment</h2>

    {message&&<p role="status"
      style={{color:'#087F75',fontWeight:700}}>
      {message}
    </p>}

    {error&&<p role="alert" className="error">{error}</p>}

    {loading&&<p role="status">
      Checking assignment responsibilities...
    </p>}

    {busy&&<p role="status">
      Checking or recording project assignment...
    </p>}

    {selected?<>

      {projectIdentity(selected)}

      <p style={{color:'#087F75',fontWeight:700}}>
        Commercial signing complete
      </p>

      {selected.assignment&&<p>
        Current Installation Manager:
        {' '}<strong>{selected.assignment.manager.name}</strong>
      </p>}

      <fieldset disabled={busy}>

        <label htmlFor={'native-manager-'+selected.project_id}>
          Installation Manager
        </label>

        <select
          id={'native-manager-'+selected.project_id}
          value={managerId}
          required
          onChange={event=>setManagerId(event.target.value)}
        >
          <option value="">Select Installation Manager</option>
          {selected.available_managers.map(manager=>
            <option
              key={manager.id}
              value={manager.id}
              disabled={
                selected.assignment_current&&
                selected.assignment?.manager.id===manager.id
              }
            >
              {manager.name} ({manager.username})
            </option>
          )}
        </select>

        {selected.available_managers.length===0&&
          <p role="alert">
            No eligible Installation Manager is available.
          </p>}

        {selected.assignment&&<label>
          Reason for changing the assignment
          <textarea
            value={reason}
            maxLength={2000}
            required
            rows={3}
            onChange={event=>setReason(event.target.value)}
          />
        </label>}

      </fieldset>

      <p>
        Assignment transfers project responsibility.
        It does not authorize installation.
      </p>

      <div className="actions">
        <button
          type="button"
          disabled={!canSubmit}
          onClick={()=>void submit()}
        >
          {selected.assignment
            ?'Save reassignment'
            :'Assign Installation Manager'}
        </button>

        <button
          type="button"
          className="quiet"
          disabled={busy}
          onClick={()=>{
            setSelected(null);
            setManagerId('');
            setReason('');
          }}
        >
          Cancel
        </button>
      </div>

    </>:<>

      {inventory&&<>

        <h3 style={{
          background:'#C39A58',
          color:'#142B3B',
          padding:'10px 14px',
          borderRadius:5,
        }}>
          Assignments required ({inventory.action_required.length})
        </h3>

        {inventory.action_required.length===0
          ?<p>No Installation Manager assignments are required.</p>
          :inventory.action_required.map(projectRow)}

        <button
          type="button"
          className="quiet"
          aria-expanded={showCompleted}
          disabled={busy}
          onClick={()=>setShowCompleted(value=>!value)}
        >
          {showCompleted?'Hide completed assignments':'Completed assignments'}
          {' ('}{inventory.completed.length}{')'}
        </button>

        {showCompleted&&<>

          <h3 style={{
            background:'#087F75',
            color:'#FFFFFF',
            padding:'10px 14px',
            borderRadius:5,
          }}>
            Completed
          </h3>

          {inventory.completed.length===0
            ?<p>No completed assignments.</p>
            :inventory.completed.map(projectRow)}

        </>}

        {inventory.unavailable_projects>0&&
          <p className="muted">
            {inventory.unavailable_projects}
            {' '}project(s) are not available for assignment.
            Commercial requirements must be satisfied first.
          </p>}

      </>}

      <p className="muted">
        Development exercise only. Installation readiness
        requirements remain separate.
      </p>

      <button
        type="button"
        className="quiet"
        disabled={loading||busy}
        onClick={refresh}
      >
        Refresh responsibilities
      </button>

    </>}

  </section>;
}
