import {useEffect,useState} from 'react';
import {FictionalExpenseWorkspace6662} from './FictionalExpenseWorkspace6662';
import {FictionalCompletionReview6594} from './FictionalCompletionReview6594';

import {
  ProjectCompletionReview6144,
} from './ProjectCompletionReview6144';

import {
  ProjectProfitability6161,
} from './ProjectProfitability6161';

type API=<T>(
  path:string,method?:string,data?:unknown
)=>Promise<T>;

type Project={
  id:string;
  code:string;
  customer_name:string;
  location:string;
  msr_id:string;
  approved_total:string;
};

type Workspace=
  'projectCompletionReview'|
  'projectProfitability';

const acceptanceProjectId=
  'be368760-9d10-4157-8e8c-2eb3a6ade90e';

const acceptanceProjectCode=
  '101-SA-2026-10-05';

export function ManagementProjectFinance6214({
  api,workspace,initialProjectId='',
  sharedProjectId,
}:{
  api:API;
  workspace:Workspace;
  initialProjectId?:string;
  sharedProjectId?:string;
}){
  const [projects,setProjects]=useState<Project[]>([]);
  const [projectId,setProjectId]=useState(initialProjectId);
  const [loading,setLoading]=useState(true);
  const [error,setError]=useState('');
  const [revision,setRevision]=useState(0);

  useEffect(()=>{
    let active=true;

    setLoading(true);
    setError('');
    setProjects([]);

    void api<Project[]>('customer-payments/projects/')
      .then(rows=>{
        if(!active)return;

        if(!Array.isArray(rows)){
          throw new Error('Project records are unavailable.');
        }

        const ids=new Set<string>();

        for(const row of rows){
          if(
            !row.id||!row.code||!row.msr_id||
            ids.has(row.id)
          ){
            throw new Error(
              'Project identification requires review.'
            );
          }

          ids.add(row.id);
        }

        setProjects(rows);

        setProjectId(previous=>
          rows.some(row=>row.id===previous)
            ?previous:''
        );
      })
      .catch(reason=>{
        if(active)setError((reason as Error).message);
      })
      .finally(()=>{
        if(active)setLoading(false);
      });

    return ()=>{active=false;};
  },[api,revision]);

  const effectiveProjectId=
    sharedProjectId===undefined
      ?projectId:sharedProjectId;

  const project=loading||error
    ?undefined
    :projects.find(
      row=>row.id===effectiveProjectId
    );

  const supported=Boolean(
    project&&
    project.id===acceptanceProjectId&&
    project.code===acceptanceProjectCode
  );

  const completion=workspace==='projectCompletionReview';

  // Preserve the original Project 101 evidence pathway.
  // All other valid selections use the shared services.
  // The backend determines actual workflow eligibility.
  const sharedProject=Boolean(
    project &&
    project.id!==acceptanceProjectId &&
    project.code!==acceptanceProjectCode &&
    project.msr_id
  );

  const sharedCompletion=completion && sharedProject;

  return <section className="management-section-6113">
    <p>
      {completion
        ?'Review installation completion evidence and the final customer Receipt.'
        :'Review project expenses, gross profit and compensation calculations.'}
    </p>

    <p className="muted">
      Fictional acceptance records only.
      Operational financial and completion authorization
      remain subject to existing safeguards.
    </p>

    {sharedProjectId!==undefined&&
      <p className="ves6999-notice">
        Project selection is shared with Project Financial Results above.
        Operational eligibility is checked independently.
      </p>
    }

    <div style={{
      display:'flex',
      flexWrap:'wrap',
      alignItems:'flex-end',
      gap:12,
    }}>
      <label style={{flex:'1 1 320px'}}>
        Select project

        <select value={effectiveProjectId}
          disabled={loading||Boolean(error)||sharedProjectId!==undefined}
          onChange={event=>{
            if(sharedProjectId===undefined){
              setProjectId(event.target.value);
            }
          }}>
          <option value="">Select project</option>

          {projects.map(row=>
            <option key={row.id} value={row.id}>
              {row.code}
              {' - '+row.customer_name}
            </option>
          )}
        </select>
      </label>

      <button type="button" className="quiet"
        disabled={loading}
        onClick={()=>setRevision(value=>value+1)}>
        Refresh projects
      </button>
    </div>

    {loading&&<p role="status">Loading projects...</p>}

    {error&&<div role="alert" className="error">
      <strong>Project records could not be loaded.</strong>
      <p>{error}</p>
      <p>Next: Refresh projects.</p>
    </div>}

    {!loading&&!error&&projects.length===0&&
      <p>No authorized approved project records are available.</p>
    }

    {!loading&&!error&&project&&<>
      <div style={{
        padding:14,
        marginTop:16,
        marginBottom:16,
        background:'#F7F8F5',
        border:'1px solid #829DAA',
        borderRadius:6,
      }}>
        <h2>{project.code}</h2>
        <strong>{project.customer_name}</strong>
        <p>{project.location}</p>

        <p>
          Approved project selling price:
          {' '}
          <strong>
            {Number(project.approved_total).toLocaleString(
              'en-US',{
                style:'currency',
                currency:'USD',
              }
            )}
          </strong>
        </p>
      </div>

      {sharedCompletion
        ?<FictionalCompletionReview6594
          key={project.id+':'+project.msr_id+':'+revision}
          api={api}
          projectId={project.id}
          msrId={project.msr_id}
        />
        :!completion && sharedProject
        ?<FictionalExpenseWorkspace6662
          key={project.id+':'+project.msr_id+':'+revision}
          api={api}
          projectId={project.id}
          msrId={project.msr_id}
        />
        :supported
        ?completion
          ?<ProjectCompletionReview6144
            key={project.id+':'+project.msr_id}
            api={api}
            projectId={project.id}
            msrId={project.msr_id}
            initiallyExpanded={true}
          />
          :<ProjectProfitability6161
            key={project.id+':'+project.msr_id}
            api={api}
            projectId={project.id}
            msrId={project.msr_id}
            initiallyExpanded={true}
          />
        :<div role="status" style={{
          background:'#FFF2D8',
          padding:14,
          borderRadius:6,
        }}>
          <strong>
            {completion
              ?'Completion review not yet connected for this project'
              :'Final profitability review not yet connected for this project'}
          </strong>

          <p>
            This development workflow currently supports
            the designated fictional acceptance project.
            Other project records remain available for selection,
            but cannot be processed through this workflow yet.
          </p>

          <p>
            {completion
              ?'Use the existing authorized installation and customer payment workspaces to review available evidence.'
              :'Use Payroll Forecast to manage approved project expense estimates.'}
          </p>

          <p>No financial or completion action has been authorized.</p>
        </div>
      }
    </>}
  </section>;
}
