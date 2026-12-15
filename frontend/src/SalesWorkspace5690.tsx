import { useEffect, useState } from 'react';
import { NativeCommercialSigning7396 }
  from './NativeCommercialSigning7396';
import {loadSalesProjectInventory7119}
  from './salesProjectInventory7119';

type API = <T>(
  path: string,
  method?: string,
  data?: unknown
) => Promise<T>;

type Project = {
  id: string;
  code: string;
  location: string;
  state: string;
  customer: string;
  pending?: {status:string}|null;
  current_approved?: {status:string}|null;
};

type Props = {
  api: API;
  customerNames: Record<string, string>;
  onStartNew: () => void;
  onFindProjects: () => void;
  onOpenProject: (id: string) => void;
  onCustomers: () => void;
  onProjectStatus: () => void;
  onPayroll: () => void;
};

export function SalesWorkspace5690({
  api, customerNames, onStartNew, onFindProjects,
  onOpenProject, onCustomers, onProjectStatus, onPayroll,
}: Props) {
  const [projects, setProjects] = useState<Project[]>([]);
  const [signingFocused7513,setSigningFocused7513]=useState(false);
  const [revision, setRevision] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    let active = true;

    setLoading(true);
    setError('');
    setProjects([]);

    loadSalesProjectInventory7119<Project>(
      api,
      ()=>active,
    ).then(result=>{
      if(active&&result!==null)setProjects(result);
    })
      .catch(err => {
        if (active) setError((err as Error).message);
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => { active = false; };
  }, [api, revision]);

  const actions = [
    {
      title: 'Start new sale',
      detail: 'Find or add a customer and create a project.',
      action: onStartNew,
      primary: true,
    },
    {
      title: 'Continue existing sale',
      detail: 'Find a project or resume unfinished work.',
      action: onFindProjects,
    },
    {
      title: 'Project status',
      detail: 'Check the progress of your projects.',
      action: onProjectStatus,
    },
    {
      title: 'Manage customers',
      detail: 'Find and update customer information.',
      action: onCustomers,
    },
    {
      title: 'Payroll',
      detail: 'Review your personal Payroll records.',
      action: onPayroll,
    },
  ];

  const statusLabel = (state: string) => {
    if (state === 'DRAFT') return 'Draft - continue preparation';
    if (state === 'SUBMITTED') return 'Submitted - review pending';
    if (state === 'APPROVED') return 'Approved MSR';
    return state.replaceAll('_', ' ');
  };

  const assignedDrafts=projects.filter(project=>
    project.state!=='CANCELLED'&&(
      project.pending!==undefined
        ? ['DRAFT','REJECTED'].includes(
            project.pending?.status??''
          )
        : ['DRAFT','REJECTED'].includes(project.state)
    )
  );

  const assignedSubmitted=projects.filter(project=>
    project.state!=='CANCELLED'&&(
      project.pending!==undefined
        ? project.pending?.status==='SUBMITTED'
        : project.state==='SUBMITTED'
    )
  );

  const assignedApproved=projects.filter(project=>
    project.state!=='CANCELLED'&&
    !project.pending&&(
      project.current_approved!==undefined
        ? project.current_approved?.status==='APPROVED'
        : project.state==='APPROVED'
    )
  );

  const recentGroups=[
    {
      title:'Action Required',
      className:'veridian-notification--action-required',
      description:'Drafts and returned MSRs awaiting sales preparation.',
      rows:assignedDrafts,
      action:'Continue sale',
    },
    {
      title:'Awaiting Others',
      className:'veridian-notification--awaiting-others',
      description:'Sales submitted for review.',
      rows:assignedSubmitted,
      action:'Open project',
    },
    {
      title:'Approved MSRs',
      className:'veridian-notification--awaiting-others',
      description:'Approved MSR records. Commercial approval, signing and distribution are separate responsibilities.',
      rows:assignedApproved,
      action:'Open project',
    },
  ];

  return (
    <section className="sales-home-5960b sales-associate-home-7232" aria-label="Sales Home">

      <NativeCommercialSigning7396
        api={api}
        embedded7513
        preparationTasks7514={<>
          <h3>Sales preparation ({assignedDrafts.length})</h3>

          {loading&&
            <p role="status">Checking assigned sales preparation...</p>}

          {error&&
            <p role="alert" className="error">
              Sales preparation responsibilities could not be checked.
            </p>}

          {!loading&&!error&&assignedDrafts.length===0&&
            <p>No sales preparation requires your attention.</p>}

          {!loading&&!error&&assignedDrafts.map(project=>
            <article key={project.id}
              className="sales-recent-project-5960b">
              <div>
                <strong>
                  {customerNames[project.customer]||
                    'Customer name unavailable'}
                </strong>
                <p>{project.location}</p>
                <p className="muted">{project.code}</p>
              </div>
              <button type="button"
                onClick={()=>onOpenProject(project.id)}>
                Continue sale
              </button>
            </article>
          )}
        </>}
        onFocusChange7513={setSigningFocused7513}
        projectIdentity7513={Object.fromEntries(
          projects.map(project=>[
            project.id,
            {
              customer:
                customerNames[project.customer]||
                'Customer name unavailable',
              location:project.location,
            }
          ])
        )}
      />

      {!signingFocused7513&&<>

      <details className="sales-summary-instructions-7232">
        <summary>About your sales responsibilities</summary>
        <p className="muted">
          These summaries cover your authorized sales preparation
          and review records, not every downstream project responsibility.
        </p>
      </details>

      {loading&&
        <p role="status">Checking assigned sales responsibilities...</p>}

      {error&&<p role="alert" className="error">
        Assigned sales responsibilities could not be fully checked.
      </p>}

      {!loading&&!error&&recentGroups
        .filter(group=>group.title!=='Action Required')
        .map(group=>{
        const records = <>
          <p>{group.description}</p>

          {group.rows.length===0
            ? <p>No matching records in the checked project inventory.</p>
            : group.rows.map(project=>
                <article key={project.id}
                  className="sales-recent-project-5960b">
                  <div>
                    <strong>
                      {customerNames[project.customer]||
                       'Customer name unavailable'}
                    </strong>
                    <p>{project.location}</p>
                    <p className="muted">{project.code}</p>
                  </div>

                  <button type="button" className="quiet"
                    onClick={()=>onOpenProject(project.id)}>
                    {group.action}
                  </button>
                </article>
              )}
        </>;

        return group.title==='Action Required'
          ? <section key={group.title}
              aria-label={group.title}
              className={group.className}>
              <h2>{group.title} ({group.rows.length})</h2>
              {records}
            </section>
          : <details key={group.title}
              aria-label={group.title}
              className={
                group.className+' sales-responsibility-disclosure-7232'
              }>
              <summary>
                {group.title} ({group.rows.length})
              </summary>
              {records}
            </details>;
      })}

<h2>What would you like to do?</h2>

      <div className="sales-home-grid-5960b">
        {actions.map(item => (
          <button
            type="button"
            key={item.title}
            className={
              'sales-home-card-5960b' +
              (item.primary ? ' primary' : '')
            }
            onClick={item.action}
          >
            <strong>{item.title}</strong>
            <span>{item.detail}</span>
          </button>
        ))}
      </div>

      <details className="sales-secondary-projects-7232">
        <summary>My recent projects</summary>

      <div className="sales-recent-heading-5960b">
        <h2>Recent project details</h2>
        <button type="button" className="quiet"
          disabled={loading}
          onClick={() => {
            setLoading(true);
            setError('');
            setRevision(value => value + 1);
          }}>
          Refresh
        </button>
      </div>

      {loading && <p role="status">Loading projects...</p>}
      {error && <p role="alert" className="error">{error}</p>}

      {!loading && !error && projects.length === 0 &&
        <p>No projects to display.</p>}

      {!loading && !error && projects.slice(0, 5).map(project => (
        <div className="sales-recent-project-5960b"
          key={project.id}>
          <div>
            <h3>{customerNames[project.customer] ||
              'Customer name unavailable'}</h3>
            <p>{project.location}</p>
            <p className="muted">{project.code}</p>

<p className="sales-status-5960b"
  style={project.state==='SUBMITTED' ? {
    borderLeft:'6px solid var(--veridian-silver)',
    background:'#FFFFFF',
    color:'#142B3B',
    padding:'8px 12px',
    borderRadius:6,
  } : undefined}>
  {project.state==='SUBMITTED'
    ? 'Awaiting Others - Submitted for review'
    : project.state.replaceAll('_', ' ')}
</p>
          </div>
          <button type="button" className="quiet"
            onClick={() => onOpenProject(project.id)}>
            Open project
          </button>
        </div>
      ))}
    </details>
      </>}
    </section>
  );
}
