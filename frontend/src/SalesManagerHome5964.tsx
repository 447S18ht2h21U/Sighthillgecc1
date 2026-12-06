import { useEffect, useState } from 'react';

import {
  SalesManagerCorrectionActions6331,
} from './SalesManagerCorrections6331';

type API = <T>(
  path: string,
  method?: string,
  data?: unknown
) => Promise<T>;

type Project = {
  id: string;
  code: string;
  location: string;
  customer: string;
  customer_name?: string;
  state: string;
  reviewer?: string;
  pending?: {
    status: string;
    snapshot?: { customer?: string };
  } | null;
};

type ProjectPage = {
  results: Project[];
  next: string | null;
};

type Props = {
  api: API;
  actorId: string;
  customerNames: Record<string, string>;
  onManageSales: () => void;
  onProjectStatus: () => void;
  onCustomers: () => void;

  onPayroll: () => void;
  onOpenProject: (id: string) => void;
};

export function SalesManagerHome5964({
  api,
  actorId,
  customerNames,
  onManageSales,
  onProjectStatus,
  onCustomers,

  onPayroll,
  onOpenProject,
}: Props) {
  const [projects, setProjects] = useState<Project[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [revision, setRevision] = useState(0);
  const [reviewOnly, setReviewOnly] = useState(false);

  useEffect(() => {
    let active = true;

    setLoading(true);
    setError('');
    setProjects([]);

    async function loadProjects() {
      try {
        const found: Project[] = [];
        const seen = new Set<string>();
        let page = 1;

        while (true) {
          if (page > 100) {
            throw new Error(
              'The project list exceeds the current review limit. Use Manage sales.'
            );
          }

          const result = await api<ProjectPage>(
            'projects/?sort=NEWEST&page=' + page
          );

          if (!active) return;

          if (
            !result ||
            !Array.isArray(result.results) ||
            (
              result.next !== null &&
              typeof result.next !== 'string'
            )
          ) {
            throw new Error(
              'The sales review inventory could not be verified.'
            );
          }

          for (const project of result.results) {
            if (
              !project ||
              !project.id ||
              !project.code ||
              typeof project.state !== 'string' ||
              seen.has(project.id)
            ) {
              throw new Error(
                'The sales review inventory requires reconciliation.'
              );
            }

            seen.add(project.id);
            found.push(project);
          }

          if (result.next === null) break;
          page++;
        }

        if (active) setProjects(found);
      } catch (err) {
        if (active) {
          setError((err as Error).message);
          setProjects([]);
        }
      } finally {
        if (active) setLoading(false);
      }
    }

    void loadProjects();

    return () => { active = false; };
  }, [api, revision, actorId]);

  const awaitingReview = projects.filter(project =>
    project.state !== 'CANCELLED' &&
    project.reviewer === actorId &&
    (
      project.pending?.status === 'SUBMITTED' ||
      project.state === 'SUBMITTED'
    )
  );

  const visibleProjects = reviewOnly
    ? awaitingReview
    : projects.slice(0, 5);

  const actions = [
    {
      title: 'Sales awaiting review',
      detail: loading
        ? 'Loading submitted sales...'
        : error
          ? 'Review list unavailable. Use Manage sales.'
          : awaitingReview.length + ' assigned sales awaiting review.',
      action: () => setReviewOnly(true),
    },
    {
      title: 'Manage sales',
      detail: 'Find and review existing sales projects.',
      action: onManageSales,
    },
    {
      title: 'Project status',
      detail: 'Check project progress and outstanding tasks.',
      action: onProjectStatus,
    },
    {
      title: 'Manage customers',
      detail: 'Review and update customer information.',
      action: onCustomers,
    },

    {
      title: 'Payroll',
      detail: 'Review your Payroll and assigned Sales Associate Payroll records.',
      action: onPayroll,
    },
  ];

  return (
    <section className="sales-home-5960b manager-home-5964 sales-manager-home-7232"
      aria-label="Sales Manager Home">

      <section
        aria-label="Action Required"
        className="veridian-notification--action-required"
        style={{marginBottom:16}}>

        <div className="sales-responsibility-header-7232">
          <h2>Action Required</h2>
          <button type="button" className="quiet"
            disabled={loading}
            onClick={()=>setRevision(value=>value+1)}>
            Refresh sales reviews
          </button>
        </div>

        <section
          aria-label="Submitted sales requiring review"
          aria-busy={loading}>

        <h3>Submitted sales</h3>

        <p>
          Review the customer information, equipment and
          pricing in submitted Master Sales Records
          assigned to you.
        </p>

        {loading&&
          <p role="status">Checking assigned sales reviews...</p>}

        {error&&<div role="alert">
          <strong>Assigned sales review status unavailable.</strong>
          <p>
            The review inventory could not be fully checked.
            Additional sales may require your attention.
          </p>
        </div>}

        {!loading&&!error&&awaitingReview.length===0&&
          <p>No assigned submitted sales require review.</p>}

        {!loading&&!error&&awaitingReview.map(project=>
          <article key={project.id}
            className="sales-recent-project-5960b">

            <div>
              <strong>{project.code}</strong>
              <p>
                {customerNames[project.customer]||
                 project.customer_name||
                 project.pending?.snapshot?.customer||
                 'Customer name unavailable'}
              </p>
              <p>{project.location}</p>
            </div>

            <button type="button"
              onClick={()=>onOpenProject(project.id)}>
              Review submitted sale
            </button>
          </article>
        )}

        </section>

        <div style={{
          borderTop:'1px solid #829DAA',
          marginTop:16,
          paddingTop:16,
        }}>

          <SalesManagerCorrectionActions6331
            api={api}
            actorId={actorId}
            onOpenProject={onOpenProject}
            embedded7130/>

        </div>

      </section>

      <h2>What would you like to do?</h2>

      <div className="sales-home-grid-5960b">
        {actions.map(item => (
          <button type="button"
            className="sales-home-card-5960b"
            key={item.title}
            onClick={item.action}
            aria-pressed={
              item.title === 'Sales awaiting review'
                ? reviewOnly : undefined
            }>
            <strong>{item.title}</strong>
            <span>{item.detail}</span>
          </button>
        ))}
      </div>

      <details className="sales-secondary-projects-7232"
        key={reviewOnly ? 'sales-review-list' : 'sales-recent-list'}
        open={reviewOnly ? true : undefined}>
        <summary>{reviewOnly
          ? 'Sales awaiting review'
          : 'Recent sales projects'}</summary>

      <div className="sales-recent-heading-5960b">
        <h2>{reviewOnly
          ? 'Sales awaiting review'
          : 'Recent sales projects'}</h2>

        <div className="manager-list-actions-5964">
          <button type="button" className="quiet"
            onClick={() => setReviewOnly(value => !value)}>
            {reviewOnly
              ? 'Show recent projects'
              : 'Show Action Required'}
          </button>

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
      </div>

      {loading && <p role="status">Loading sales projects...</p>}

      {error && <p role="alert" className="error">{error}</p>}

      {!loading && !error && visibleProjects.length === 0 &&
        <p>{reviewOnly
          ? 'No assigned submitted sales found in the available project list.'
          : 'No projects to display.'}</p>}

      {!loading && !error && visibleProjects.map(project => (
        <div className="sales-recent-project-5960b"
          key={project.id}>
          <div>
            <h3>{
              customerNames[project.customer] ||
              project.customer_name ||
              project.pending?.snapshot?.customer ||
              'Customer name unavailable'
            }</h3>

            <p>{project.location}</p>
            <p className="muted">{project.code}</p>


<p className="sales-status-5960b"
  style={(project.pending?.status === 'SUBMITTED' ||
                project.state === 'SUBMITTED') ? {
    borderLeft:'6px solid var(--veridian-action-amber, #D97706)',
    background:'#FFFFFF',
    color:'#142B3B',
    padding:'8px 12px',
    borderRadius:6,
  } : undefined}>
  {(project.pending?.status === 'SUBMITTED' ||
                project.state === 'SUBMITTED')
    ? 'Action Required - Review submitted sale'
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
    </section>
  );
}
