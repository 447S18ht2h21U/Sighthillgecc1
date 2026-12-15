import { FictionalTechnicianWork6477 } from './FictionalTechnicianWork6477';
import { useEffect, useState } from 'react';

export type TechnicianApi6475 = <T,>(
  path: string,
  method?: string,
  data?: unknown
) => Promise<T>;

type Equipment = {
  brand?: string;
  model_number?: string;
  description?: string;
  quantity?: number;
  category_of_work?: string;
};

type Material = {
  description?: string;
  quantity?: string;
};

type Job = {
  job_id: string;
  project_id: string;
  project_code: string;
  customer_name: string;
  location: string;
  classification: string;
  scheduled_date: string;
  manager_name: string;
  status: string;
  action_required: boolean;
  next_action: string;
  approved_task_available: boolean;
  scope: string;
  equipment: Equipment[];
  materials: Material[];
  installation_authorized: boolean;
  work_submission_available: boolean;
};

type BlockedAssignment7043 = {
  project_id: string;
  project_code?: string;
  message?: string;
  status:
    | 'AWAITING_INSTALLATION_READINESS'
    | 'APPOINTMENT_REVIEW_REQUIRED'
    | 'WORK_EVIDENCE_REVIEW_REQUIRED';
  action_required: false;
  installation_authorized: false;
  work_submission_available: false;
};

type Result = {
  report_scope: string;
  technician_id: string;
  jobs: Job[];
  blocked_assignments: BlockedAssignment7043[];
  action_required_count: number;
  installation_authorized: boolean;
};

function dateLabel(value: string) {
  if (!value) return 'Date not confirmed';

  return new Date(value + 'T12:00:00').toLocaleDateString(
    'en-US',
    {
      weekday: 'long',
      month: 'long',
      day: 'numeric',
      year: 'numeric',
    }
  );
}

function statusLabel(job: Job) {
  if (job.status === 'CORRECTIVE_WORK_REQUIRED') {
    return 'Corrective work required';
  }

  if (job.status === 'INSPECTION_APPROVED') {
    return 'Installation Manager inspection accepted';
  }

  if (job.status === 'AWAITING_MANAGER_INSPECTION') {
    return 'Awaiting Installation Manager inspection';
  }

  if (job.status === 'ISSUE_REPORTED') {
    return 'Problem reported';
  }

  if (job.status === 'FICTIONAL_SCHEDULED') {
    return 'Fictional appointment scheduled';
  }

  if (job.status === 'COMPLETED') {
    return 'Installation record completed';
  }

  if (job.status === 'SCHEDULED') {
    return 'Scheduled';
  }

  return 'Schedule requires manager review';
}

export function TechnicianJobs6475({
  api,
  actorId,
  summary = false,
  onOpenJobs,
  workMode = false,
}: {
  api: TechnicianApi6475;
  actorId: string;
  summary?: boolean;
  onOpenJobs?: () => void;
  workMode?: boolean;
}) {
  const [result, setResult] = useState<Result | null>(null);
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(true);
  const [revision, setRevision] = useState(0);
  const [expanded, setExpanded] = useState<string[]>([]);

  useEffect(() => {
    let active = true;

    setLoading(true);
    setError('');
    setResult(null);

    void api<Result>('technician-jobs/').then(value => {
      if (!active) return;

      if (
        value.report_scope !== 'TECHNICIAN_ASSIGNED_JOBS' ||
        value.technician_id !== actorId ||
        value.installation_authorized !== false ||
        !Array.isArray(value.jobs) ||
        !Array.isArray(value.blocked_assignments) ||
        value.blocked_assignments.some(item =>
          !item ||
          typeof item.project_id !== 'string' ||
          !item.project_id.trim() ||
          (
            item.project_code !== undefined &&
            (
              typeof item.project_code !== 'string' ||
              !item.project_code.trim()
            )
          ) ||
          (
            item.status === 'AWAITING_INSTALLATION_READINESS' &&
            !item.project_code
          ) ||
          (
            item.message !== undefined &&
            typeof item.message !== 'string'
          ) ||
          ![
            'AWAITING_INSTALLATION_READINESS',
            'APPOINTMENT_REVIEW_REQUIRED',
            'WORK_EVIDENCE_REVIEW_REQUIRED'
          ].includes(item.status) ||
          item.action_required !== false ||
          item.installation_authorized !== false ||
          item.work_submission_available !== false
        ) ||
        new Set(
          value.blocked_assignments.map(item => item.project_id)
        ).size !== value.blocked_assignments.length ||
        value.blocked_assignments.some(item =>
          value.jobs.some(job => job.project_id === item.project_id)
        ) ||
        value.jobs.some(job =>
          job.installation_authorized !== false
        )
      ) {
        throw new Error(
          'The assigned job information could not be verified.'
        );
      }

      setResult(value);

    }).catch(err => {
      if (active) setError((err as Error).message);

    }).finally(() => {
      if (active) setLoading(false);
    });

    return () => { active = false; };

  }, [api, actorId, revision]);

  const jobs = result?.jobs || [];

  const displayed = summary
    ? jobs.filter(job => job.action_required)
    : jobs;

  return <section aria-label={
    summary ? 'Action Required' :
    workMode ? 'Installation and work completion' :
    'My assigned jobs'
  }>

    <div style={{
      display: 'flex',
      justifyContent: 'space-between',
      alignItems: 'center',
      gap: '12px',
      flexWrap: 'wrap',
    }}>

      <h2>{
        summary ? 'Action Required' :
        workMode ? 'Assigned installation work' :
        'Assigned jobs'
      }</h2>

      <button
        type="button"
        className="quiet"
        disabled={loading}
        onClick={() => setRevision(value => value + 1)}>
        Refresh jobs
      </button>

    </div>

    {loading && <p role="status">
      Checking your assigned jobs...
    </p>}

    {error && <p role="alert" className="error">
      Assigned job information is unavailable: {error}
    </p>}

    {!loading && !error && result &&
      displayed.length === 0 && <p role="status">
        {summary
          ? 'No jobs requiring attention were identified in the checked assigned-job records.'
          : 'You have no assigned jobs to display.'}
      </p>
    }

    {!loading && !error && result &&
      result.blocked_assignments.length > 0 && (
        <section aria-label="Awaiting Others">
          <h3 className="veridian-notification--awaiting-others">
            Awaiting Others
          </h3>
          {result.blocked_assignments.map(item => (
            <div key={item.project_id}
              className="veridian-notification--awaiting-others">
              <strong>{item.project_code || 'Assigned project'}</strong>
              <p>{
                item.message ||
                'Installation readiness requirements are incomplete.'
              }</p>
              <p>Do not begin work. Contact your Installation Manager.</p>
            </div>
          ))}
        </section>
      )
    }

    {displayed.map(job => {
      const fictional =
        job.classification === 'FICTIONAL_ACCEPTANCE_ONLY';

      const open =
        workMode || expanded.includes(job.job_id);

      return <article
        key={job.job_id}
        style={{
          border: '1px solid #829DAA',
          borderRadius: '8px',
          padding: '18px',
          marginBottom: '14px',
        }}>

        <div style={{
          display: 'flex',
          justifyContent: 'space-between',
          gap: '12px',
          flexWrap: 'wrap',
        }}>

          <strong>{job.customer_name}</strong>

          <strong style={{
            color: job.action_required
              ? '#795719'
              : job.status === 'INSPECTION_APPROVED' ||
                job.status === 'COMPLETED'
                ? '#087F75'
                : '#142B3B'
          }}>
            {statusLabel(job)}
          </strong>

        </div>

        <p>{job.location}</p>

        <p className="muted">{job.project_code}</p>

        <p>
          <strong>Installation date: </strong>
          {dateLabel(job.scheduled_date)}
        </p>

        {job.manager_name && <p>
          <strong>Installation Manager: </strong>
          {job.manager_name}
        </p>}

        {fictional && <p style={{ color: '#795719' }}>
          Fictional acceptance only. Actual installation is not authorized.
        </p>}

        {!fictional && job.status !== 'COMPLETED' && <p>
          Confirm authorization with your Installation Manager
          before beginning work.
        </p>}

        {summary ? <>

          <p>{job.next_action}</p>

          <button
            type="button"
            onClick={onOpenJobs}>
            View job details
          </button>

        </> : <>

          {!workMode && <button
            type="button"
            aria-expanded={open}
            onClick={() => setExpanded(current =>
              current.includes(job.job_id)
                ? current.filter(id => id !== job.job_id)
                : [...current, job.job_id]
            )}>
            {open ? 'Hide job details' : 'View job details'}
          </button>}

          {open && <div style={{ marginTop: '18px' }}>

            {!job.approved_task_available ? <p role="status">
              Approved work information is not available.
              Contact your Installation Manager.
            </p> : <>

              <h3>Scope of Work</h3>

              <p style={{ whiteSpace: 'pre-wrap' }}>
                {job.scope || 'No Scope of Work recorded.'}
              </p>

              <h3>Required equipment</h3>

              {job.equipment.length === 0 && <p>
                No equipment listed.
              </p>}

              {job.equipment.map((item, index) =>
                <div key={index} style={{
                  borderBottom: '1px solid #829DAA',
                  padding: '8px 0',
                }}>

                  <strong>
                    {item.brand} {item.model_number}
                  </strong>

                  <p>{item.description}</p>

                  <p>Quantity: {item.quantity}</p>

                  {item.category_of_work &&
                    <p>{item.category_of_work}</p>}

                </div>
              )}

              <h3>Required materials</h3>

              {job.materials.length === 0 && <p>
                No materials listed.
              </p>}

              {job.materials.map((item, index) =>
                <p key={index}>
                  {item.description}: <strong>{item.quantity}</strong>
                </p>
              )}

            </>}

            {workMode && fictional &&
              <FictionalTechnicianWork6477
                key={job.job_id}
                api={api}
                actorId={actorId}
                projectId={job.project_id}
                onSaved={status => {
                  setResult(current => current ? {
                    ...current,
                    jobs: current.jobs.map(item =>
                      item.job_id !== job.job_id ? item : {
                        ...item,
                        status,
                        action_required: status === 'ISSUE_REPORTED',
                        work_submission_available: status === 'ISSUE_REPORTED',
                        next_action: status === 'ISSUE_REPORTED'
                          ? 'Resolve the reported problem with your Installation Manager.'
                          : 'Awaiting Installation Manager inspection.',
                      }
                    ),
                  } : current);
                }}
              />
            }

            {workMode && !fictional &&
              job.status !== 'COMPLETED' && <div style={{
              background: '#F7F8F5',
              padding: '14px',
              borderRadius: '6px',
            }}>

              <h3>Before submitting completed work</h3>

              <p>Confirm equipment and materials received.</p>
              <p>Record installed equipment serial numbers.</p>
              <p>Report incomplete work or discrepancies.</p>
              <p>Submit completed work for manager inspection.</p>

              <p role="status">
                Work completion recording is not enabled yet.
              </p>

            </div>}

          </div>}

        </>}

      </article>;

    })}

  </section>;
}
