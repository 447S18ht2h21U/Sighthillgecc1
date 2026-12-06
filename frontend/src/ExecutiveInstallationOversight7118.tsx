import {useEffect,useState} from 'react';

import {
  InstallationCoverageReview7158,
} from './SignedCommercialReview6355';

import {
  validateDevelopmentLifecycle7099,
} from './DevelopmentLifecycleReview7099';

import type {
  DevelopmentLifecycle7099,
} from './DevelopmentLifecycleReview7099';

type API=<T>(
  path:string,
  method?:string,
  data?:unknown,
)=>Promise<T>;

type ProjectIdentity7118={
  id:string;
};

type DashboardResponse7118={
  stages:{
    key:string;
    count:number;
    projects:ProjectIdentity7118[];
  }[];
  needs_attention:ProjectIdentity7118[];
  development_lifecycle?:unknown;
};

type Props={
  api:API;
  actorRole:string;
  onDashboard:()=>void;
  onInstallation:()=>void;
  onCompletionReview:()=>void;
  revision:number;
};

// Use the already accepted lifecycle validator.
// No new business classification or approval authority.

export function validateExecutiveOversight7118(
  value:DashboardResponse7118,
):DevelopmentLifecycle7099|null {

  if(
    !value||
    !Array.isArray(value.stages)||
    !Array.isArray(value.needs_attention)
  ){
    throw new Error(
      'Project oversight inventory could not be verified.'
    );
  }

  const ids=new Set<string>();
  const stageKeys=new Set<string>();

  for(const stage of value.stages){

    if(
      !stage||
      typeof stage.key!=='string'||
      !stage.key||
      stageKeys.has(stage.key)||
      !Array.isArray(stage.projects)||
      stage.count!==stage.projects.length
    ){
      throw new Error(
        'Project milestone inventory requires review.'
      );
    }

    stageKeys.add(stage.key);

    const stageIds=new Set<string>();

    for(const project of stage.projects){

      if(
        !project||
        typeof project.id!=='string'||
        !project.id||
        stageIds.has(project.id)
      ){
        throw new Error(
          'Project milestone identity requires review.'
        );
      }

      stageIds.add(project.id);
      ids.add(project.id);
    }
  }

  const attentionIds=new Set<string>();

  for(const project of value.needs_attention){

    if(
      !project||
      typeof project.id!=='string'||
      !project.id||
      attentionIds.has(project.id)||
      ids.has(project.id)
    ){
      throw new Error(
        'Project attention inventory requires review.'
      );
    }

    attentionIds.add(project.id);
    ids.add(project.id);
  }

  return validateDevelopmentLifecycle7099(
    value.development_lifecycle,
    ids,
  );
}



type CoverageAssignment7187={
  assignment_id:string;
  project_id:string;
  project_code:string;
  customer_name:string;
  permanent_manager:{
    id:string;
    name:string;
    username:string;
  };
};

type CoverageDirectory7187={
  report_scope:string;
  actor_role:string;
  available:boolean;
  assignments:CoverageAssignment7187[];
  review_required_count:number;
  read_only:boolean;
  sandbox_only:boolean;
  installation_authorized:boolean;
};

function TemporaryCoverageDirectory7187({
  api,actorRole,revision,
}:{
  api:API;
  actorRole:string;
  revision:number;
}){

  const [open,setOpen]=useState(false);
  const [refresh,setRefresh]=useState(0);
  const [loading,setLoading]=useState(false);
  const [error,setError]=useState('');
  const [selected,setSelected]=useState('');

  const [snapshot,setSnapshot]=useState<{
    actorRole:string;
    revision:number;
    refresh:number;
    api:API;
    value:CoverageDirectory7187;
  }|null>(null);

  const authorized=
    ['CEO','COMPTROLLER'].includes(actorRole);

  useEffect(()=>{

    setSelected('');
    setSnapshot(null);
    setError('');

    if(!open||!authorized){

      setLoading(false);

      return;
    }

    let active=true;

    setLoading(true);

    const uuid=
      /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

    void api<CoverageDirectory7187>(
      'installation-manager-coverage-assignments/'
    ).then(value=>{

      if(
        !value||
        value.report_scope!=='TEMPORARY_COVERAGE_ASSIGNMENTS'||
        value.actor_role!==actorRole||
        value.read_only!==true||
        value.sandbox_only!==true||
        value.installation_authorized!==false||
        typeof value.available!=='boolean'||
        !Array.isArray(value.assignments)||
        !Number.isSafeInteger(value.review_required_count)||
        value.review_required_count<0||
        (!value.available&&value.assignments.length!==0)||
        new Set(value.assignments.map(row=>row.assignment_id)).size
          !==value.assignments.length||
        new Set(value.assignments.map(row=>row.project_id)).size
          !==value.assignments.length||
        !value.assignments.every(row=>
          row&&
          uuid.test(row.assignment_id)&&
          uuid.test(row.project_id)&&
          typeof row.project_code==='string'&&
          row.project_code.trim()&&
          typeof row.customer_name==='string'&&
          row.customer_name.trim()&&
          row.permanent_manager&&
          uuid.test(row.permanent_manager.id)&&
          typeof row.permanent_manager.name==='string'&&
          row.permanent_manager.name.trim()
        )
      ){
        throw new Error('Assignment information requires review.');
      }

      if(active)setSnapshot({
        actorRole,revision,refresh,api,value,
      });

    }).catch(()=>{

      if(active)setError(
        'Current Installation Manager assignments could not be verified.'
      );

    }).finally(()=>{

      if(active)setLoading(false);
    });

    return ()=>{active=false;};

  },[api,actorRole,revision,refresh,open,authorized]);

  if(!authorized)return null;

  const current=
    snapshot&&
    snapshot.actorRole===actorRole&&
    snapshot.revision===revision&&
    snapshot.refresh===refresh&&
    snapshot.api===api
      ?snapshot.value
      :null;

  const assignment=current?.assignments.find(
    row=>row.assignment_id===selected
  );

  return <section
    aria-label="Temporary Installation Manager coverage"
    style={{marginTop:16}}>

    <button type="button" className="quiet"
      aria-expanded={open}
      onClick={()=>{

        setSelected('');
        setSnapshot(null);
        setError('');
        setLoading(!open);
        setOpen(value=>!value);

      }}>
      {open
        ?'Hide temporary coverage management'
        :'Manage temporary coverage'}
    </button>

    {open&&<div style={{marginTop:12}}>

      <h3>Temporary Installation Manager coverage</h3>

      <p>
        Select an existing project to arrange temporary coverage.
        The permanent Installation Manager remains assigned.
      </p>

      {(loading||(!current&&!error))&&
        <p role="status">Checking current assignments...</p>}

      {error&&<p role="alert">{error}</p>}

      {current&&!current.available&&
        <p role="status">
          Temporary coverage is not enabled in this environment.
        </p>}

      {current?.available&&<>

        {current.review_required_count>0&&
          <p role="status">
            {current.review_required_count}
            {' '}assignment(s) require reconciliation
            before coverage can be arranged.
          </p>}

        {current.assignments.length===0
          ?<p>No eligible current assignments were identified.</p>
          :<label>
            Select project for temporary coverage
            <select
              value={selected}
              onChange={event=>setSelected(event.target.value)}>
              <option value="">Select a project</option>
              {current.assignments.map(row=>
                <option
                  key={row.assignment_id}
                  value={row.assignment_id}>
                  {row.customer_name}
                  {' | '}{row.project_code}
                  {' | '}{row.permanent_manager.name}
                </option>
              )}
            </select>
          </label>}

        {assignment&&<div style={{marginTop:16}}>

          <h4>{assignment.customer_name}</h4>
          <p>{assignment.project_code}</p>
          <p>
            Permanent Installation Manager:
            {' '}{assignment.permanent_manager.name}
          </p>

          <InstallationCoverageReview7158
            key={assignment.assignment_id}
            api={api}
            assignmentId={assignment.assignment_id}
            projectId={assignment.project_id}
          />

        </div>}

      </>}

      <button type="button" className="quiet"
        disabled={loading}
        onClick={()=>{

          setSelected('');
          setSnapshot(null);
          setError('');
          setLoading(true);
          setRefresh(value=>value+1);

        }}>
        Refresh assignments
      </button>

    </div>}

  </section>;
}


export function ExecutiveInstallationOversight7118({
  api,
  actorRole,
  onDashboard,
  onInstallation,
  onCompletionReview,
  revision,
}:Props){

  const authorized=
    actorRole==='CEO'||
    actorRole==='COMPTROLLER';

  const [expanded,setExpanded]=useState(false);
  const [refresh,setRefresh]=useState(0);

  const [loading,setLoading]=useState(false);
  const [error,setError]=useState('');

  const [snapshot,setSnapshot]=useState<{
    actorRole:string;
    revision:number;
    refresh:number;
    api:API;
    lifecycle:DevelopmentLifecycle7099|null;
  }|null>(null);

  useEffect(()=>{

    if(!authorized||!expanded){

      setSnapshot(null);
      setError('');
      setLoading(false);

      return;
    }

    let active=true;

    setSnapshot(null);
    setError('');
    setLoading(true);

    void api<DashboardResponse7118>(
      'project-dashboard/',
    ).then(value=>{

      if(!active)return;

      const lifecycle=
        validateExecutiveOversight7118(value);

      setSnapshot({
        actorRole,
        revision,
        refresh,
        api,
        lifecycle,
      });

    }).catch(()=>{

      if(active)setError(
        'Installation and completion evidence could not be fully checked.'
      );

    }).finally(()=>{

      if(active)setLoading(false);

    });

    return ()=>{active=false;};

  },[
    api,
    authorized,
    expanded,
    actorRole,
    revision,
    refresh,
  ]);

  if(!authorized)return null;

  const current=
    snapshot&&
    snapshot.actorRole===actorRole&&
    snapshot.revision===revision&&
    snapshot.refresh===refresh&&
    snapshot.api===api
      ?snapshot
      :null;

  const lifecycle=current?.lifecycle;

  return <section
    className="management-section-6113"
    aria-label="Installation and completion oversight">

    <div className="management-period-heading-6117A">

      <div>
        <h2>Installation and completion oversight</h2>

        <p className="muted">
          Review project progress and retained completion
          evidence. Assigned employees remain responsible
          for their installation and inspection tasks.
        </p>
      </div>

      <button type="button" className="quiet"
        onClick={onDashboard}>
        Project Status Dashboard
      </button>

    </div>

    <div style={{
      display:'flex',
      flexWrap:'wrap',
      gap:10,
      marginBottom:12,
    }}>
      <button type="button" className="quiet"
        onClick={onInstallation}>
        Installation scheduling
      </button>
      <button type="button" className="quiet"
        onClick={onCompletionReview}>
        Project Completion Review
      </button>
    </div>

    <p>
      Installation Manager assignment requests appear
      under Commercial documents in Action Required.
      Customer funds requiring independent verification
      appear under Customer payments.
    </p>

    <p>
      Management visibility does not authorize installation,
      customer document issuance or project completion.
    </p>

    <button type="button" className="quiet"
      aria-expanded={expanded}
      onClick={()=>{

        setSnapshot(null);
        setError('');
        setLoading(!expanded);
        setExpanded(value=>!value);

      }}>
      {expanded
        ?'Hide development completion evidence'
        :'Review development completion evidence'}
    </button>

    {expanded&&<div style={{marginTop:14}}>

      <p className="muted">
        Fictional development acceptance evidence only.
        These records are not actual completed installations
        or issued customer Receipts.
      </p>

      {(loading||(!current&&!error))&&
        <p role="status">Checking project evidence...</p>}

      {error&&
        <p role="alert" className="error">{error}</p>}

      {!loading&&!error&&current&&!lifecycle&&
        <p role="status">
          Verified development completion evidence is not
          available in this environment.
        </p>}

      {!loading&&!error&&lifecycle&&<>

        <div className="management-summary-6117A">

          <div>
            <span>Projects reviewed</span>
            <strong>{lifecycle.summary.projects_reviewed}</strong>
          </div>

          <div>
            <span>Verified fictional completion evidence</span>
            <strong>
              {lifecycle.summary.completion_evidence_verified}
            </strong>
          </div>

          <div>
            <span>Verified retained fictional Receipts</span>
            <strong>
              {lifecycle.summary.retained_receipts_verified}
            </strong>
          </div>

          <div>
            <span>Completion evidence unavailable</span>
            <strong>
              {lifecycle.summary.completion_evidence_unavailable}
            </strong>
          </div>

        </div>

        <p className="muted">
          Open Project Status Dashboard to review individual
          projects and their evidence.
        </p>

      </>}

      <button type="button" className="quiet"
        disabled={loading}
        onClick={()=>{

          setSnapshot(null);
          setError('');
          setLoading(true);
          setRefresh(value=>value+1);

        }}>
        Refresh completion evidence
      </button>

    </div>}

    <TemporaryCoverageDirectory7187
      api={api}
      actorRole={actorRole}
      revision={revision}
    />

    <small>
      Scheduling, inspection and certification remain the
      assigned employees' responsibilities. Temporary coverage
      is reviewed with the permanent assignment record.
      This overview does not establish a complete inventory
      of executive approval tasks.
    </small>

  </section>;
}