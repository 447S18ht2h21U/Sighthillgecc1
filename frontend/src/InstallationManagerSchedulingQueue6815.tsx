import { useEffect, useState } from 'react';
import type { ReactNode } from 'react';
import type {
  TechnicianApi6475,
} from './TechnicianJobs6475';

type Task = {
  project_id: string;
  project_code: string;
  customer_name: string;
  location: string;
  assignment_id: string;
  classification: 'FICTIONAL_ACCEPTANCE_ONLY';
  status:
    | 'ACTION_REQUIRED'
    | 'REVIEW_REQUIRED'
    | 'AWAITING_OTHERS'
    | 'SCHEDULED_REVIEW_REQUIRED';
  message: string;
  earliest_installation_date: string | null;
  payment_ready: boolean | null;
  scheduling_available: boolean;
  installation_authorized: false;
};

type Queue = {
  classification: 'FICTIONAL_ACCEPTANCE_ONLY';
  installation_authorized: false;
  tasks: Task[];
};

export function InstallationManagerSchedulingQueue6815({
  api,
  onSchedule,
  actionContent,
  awaitingContent,
  completedContent,
  headerContent,
}: {
  api: TechnicianApi6475;
  onSchedule: (projectId: string, schedulingAvailable?: boolean) => void;
  actionContent?: ReactNode;
  awaitingContent?: ReactNode;
  completedContent?: ReactNode;
  headerContent?: ReactNode;
}) {
  const [tasks, setTasks] = useState<Task[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [revision, setRevision] = useState(0);

  useEffect(() => {
    let active = true;

    setLoading(true);
    setTasks([]);
    setError('');

    void api<Queue>(
      'operational-projects/manager-scheduling-queue/'
    ).then(result => {
      if (!active) return;

      if (
        result.classification !== 'FICTIONAL_ACCEPTANCE_ONLY' ||
        result.installation_authorized !== false ||
        !Array.isArray(result.tasks) ||
        result.tasks.some(task =>
          task.classification !== 'FICTIONAL_ACCEPTANCE_ONLY' ||
          task.installation_authorized !== false ||
          !task.project_id ||
          !task.assignment_id ||
          ![
            'ACTION_REQUIRED',
            'REVIEW_REQUIRED',
            'AWAITING_OTHERS',
            'SCHEDULED_REVIEW_REQUIRED',
          ].includes(task.status) ||
          (
            ['AWAITING_OTHERS', 'SCHEDULED_REVIEW_REQUIRED']
              .includes(task.status) &&
            task.scheduling_available !== false
          ) ||
          (
            task.status === 'AWAITING_OTHERS' &&
            task.payment_ready !== false
          )
        ) ||
        new Set(
          result.tasks.map(task => task.project_id)
        ).size !== result.tasks.length
      ) {
        throw new Error(
          'Assigned project records could not be verified.'
        );
      }

      setTasks(result.tasks);

    }).catch(err => {
      if (active) setError((err as Error).message);

    }).finally(() => {
      if (active) setLoading(false);
    });

    return () => { active = false; };

  }, [api, revision]);

  const schedulingTasks = tasks.filter(task =>
    task.status === 'ACTION_REQUIRED' ||
    task.status === 'REVIEW_REQUIRED'
  );

  const scheduledReviewTasks = tasks.filter(task =>
    task.status === 'SCHEDULED_REVIEW_REQUIRED'
  );

  const waitingTasks = tasks.filter(task =>
    task.status === 'AWAITING_OTHERS'
  );

  return <div aria-label="Assigned installation projects"
    style={{display:'grid',gap:12}}>

    <section aria-label="Action Required"
      className="veridian-notification--action-required">

      <div className="im-section-header-7228">
        <h2>Action Required</h2>
        {headerContent}
      </div>

    <h3>Assigned projects awaiting scheduling</h3>

    {loading &&
      <p role="status">Checking assigned projects...</p>}

    {error &&
      <div role="alert" className="error">
        <p>Assigned project status is unavailable.</p>
        <button type="button" className="quiet"
          onClick={() => setRevision(value => value + 1)}>
          Refresh assigned projects
        </button>
      </div>}

    {!loading && !error && schedulingTasks.length === 0 &&
      <p>No newly assigned projects await scheduling.</p>}

    {!loading && !error && schedulingTasks.map(task =>
      <article key={task.assignment_id}
        style={{
          border: '1px solid #C39A58',
          borderRadius: 7,
          padding: 16,
          marginTop: 12,
          marginBottom: 12,
        }}>

        <div>
          <strong>{task.customer_name}</strong>
          <p>{task.location}</p>
          <p className="muted">{task.project_code}</p>
        </div>

        <h4>{
          task.scheduling_available
            ? 'Schedule installation'
            : 'Review installation readiness'
        }</h4>
        <p>{
          !task.scheduling_available &&
          task.message.includes(
            'Native cancellation and scheduling verification'
          )
            ? 'Review the outstanding installation requirements.'
            : task.message
        }</p>

        {task.earliest_installation_date &&
          <p>
            Earliest fictional installation date:
            {' '}
            {new Date(
              task.earliest_installation_date + 'T12:00:00Z'
            ).toLocaleDateString('en-US', {
              month: 'long',
              day: 'numeric',
              year: 'numeric',
              timeZone: 'UTC',
            })}
          </p>}

        {task.payment_ready !== null &&
          <p>
            Customer payment requirements:
            {' '}
            {task.payment_ready ? 'Satisfied' : 'Outstanding'}
          </p>}

        <button type="button"
          onClick={() => onSchedule(
            task.project_id,
            task.scheduling_available
          )}>
          {task.scheduling_available
            ? 'Schedule and assign work'
            : 'Review installation readiness'}
        </button>

        <p className="muted">
          Fictional development acceptance only.
          Installation is not authorized.
        </p>

      </article>
    )}

    {!loading && !error && scheduledReviewTasks.length > 0 &&
      <section aria-label="Scheduled installation review">

        <h3>Scheduled installation review</h3>

        {scheduledReviewTasks.map(task =>
          <article key={task.assignment_id} style={{
            background: '#FFFFFF',
            color: '#142B3B',
            border: '1px solid #C39A58',
            borderLeft: '6px solid #D97706',
            borderRadius: 7,
            padding: 16,
            margin: '12px 0',
          }}>
            <strong>Scheduled installation requires review</strong>
            <p>{task.customer_name}</p>
            <p className="muted">{task.project_code}</p>
            <p>{task.message}</p>
            <p className="muted">
              Installation is not authorized.
            </p>
          </article>
        )}
      </section>}


      {actionContent}
    </section>

    <section aria-label="Awaiting Others"
      className="veridian-notification--awaiting-others">

      <details style={{margin:0,padding:0,background:'transparent'}}>
        <summary style={{
          fontWeight:700,
          fontSize:'1.15rem',
          color:'#142B3B',
        }}>
          Awaiting Others
        </summary>

      {loading &&
        <p role="status">Checking waiting installation tasks...</p>}

      {error &&
        <p>Waiting installation tasks could not be fully checked.</p>}

      {!loading && !error && waitingTasks.length === 0 &&
        <p>No assigned installation projects are awaiting others.</p>}

      {!loading && !error && <>
        {waitingTasks.map(task =>
          <article key={task.assignment_id} style={{
            background: '#FFFFFF',
            color: '#142B3B',
            border: '1px solid #829DAA',
            borderLeft: '6px solid #829DAA',
            borderRadius: 7,
            padding: 16,
            margin: '12px 0',
          }}>
            <strong>Installation readiness outstanding</strong>
            <p>{task.customer_name}</p>
            <p className="muted">{task.project_code}</p>
            <p>{task.location}</p>
            <p>{task.message}</p>
            <p className="muted">
              Fictional development acceptance only.
              Installation is not authorized.
            </p>
          </article>
        )}
      </>}

      {awaitingContent}
      </details>
    </section>

    {completedContent != null &&
      <section aria-label="Completed"
        className="veridian-notification--completed">

        <details style={{margin:0,padding:0,background:'transparent'}}>
          <summary style={{
            fontWeight:700,
            fontSize:'1.15rem',
            color:'#142B3B',
          }}>
            Completed
          </summary>
          {completedContent}
        </details>
      </section>}

    {!loading && !error &&
      (waitingTasks.length > 0 || scheduledReviewTasks.length > 0) &&
      <button type="button" className="quiet"
        onClick={() => setRevision(value => value + 1)}>
        Refresh assigned projects
      </button>}

  </div>;
}
