import {useEffect,useState} from 'react';
import {
  PayrollEligibilityStairway8200,
  type EligibilityStep,
} from './PayrollEligibilityStairway8200';

type API=<T>(path:string,method?:string,data?:unknown)=>Promise<T>;

export type ReadinessProject={
  project_id:string;
  project_code:string;
};

export type PayrollReadiness={
  project_id:string;
  project_code:string;
  items:EligibilityStep[];
  eligible:boolean;
  comment:string;
  next_responsibility?:string|null;
  payroll_status?:string;
  eligible_on?:string|null;
};

export function PayrollReadinessDisplay({
  readiness,
}:{
  readiness:PayrollReadiness;
}){
  const existing=readiness.payroll_status &&
    readiness.payroll_status!=='Not yet included in payroll';

  return <PayrollEligibilityStairway8200
    projectCode={readiness.project_code}
    items={readiness.items}
    eligible={readiness.eligible}
    comment={existing
      ? readiness.payroll_status+'. Project requirements are shown for reference. '+readiness.comment
      : readiness.comment}
    nextResponsibility={readiness.next_responsibility||undefined}
    payrollStatus={existing?readiness.payroll_status:undefined}
  />;
}

export function PersonalPayrollReadiness({
  api,
  selected,
  onSelect,
}:{
  api:API;
  selected:ReadinessProject|null;
  onSelect:(project:ReadinessProject|null)=>void;
}){
  const [projects,setProjects]=useState<ReadinessProject[]>([]);
  const [readiness,setReadiness]=useState<PayrollReadiness|null>(null);
  const [busy,setBusy]=useState(false);
  const [error,setError]=useState('');

  useEffect(()=>{
    let active=true;

    void api<{projects:ReadinessProject[]}>('payroll-readiness/')
      .then(result=>{if(active)setProjects(result.projects);})
      .catch(e=>{if(active)setError(String(e.message||e));});

    return ()=>{active=false;};
  },[api]);

  useEffect(()=>{
    let active=true;
    setReadiness(null);
    setError('');

    if(!selected){
      setBusy(false);
      return ()=>{active=false;};
    }

    setBusy(true);

    void api<PayrollReadiness>(
      'payroll-readiness/?project_id='+encodeURIComponent(selected.project_id)
    )
      .then(result=>{if(active)setReadiness(result);})
      .catch(e=>{if(active)setError(String(e.message||e));})
      .finally(()=>{if(active)setBusy(false);});

    return ()=>{active=false;};
  },[api,selected]);

  const options=selected&&!projects.some(
    project=>project.project_id===selected.project_id
  )?[selected,...projects]:projects;

  if(!options.length&&!error)return null;

  return <section aria-label="Project payroll readiness">
    <label>Check project payroll readiness
      <select value={selected?.project_id||''}
        onChange={e=>onSelect(options.find(
          project=>project.project_id===e.target.value
        )||null)}>
        <option value="">Select a project</option>
        {options.map(project=><option
          key={project.project_id}
          value={project.project_id}
        >{project.project_code}</option>)}
      </select>
    </label>

    {busy&&<p role="status">Checking retained project records…</p>}
    {error&&<p role="alert">{error}</p>}
    {readiness&&<PayrollReadinessDisplay readiness={readiness}/>}
  </section>;
}
