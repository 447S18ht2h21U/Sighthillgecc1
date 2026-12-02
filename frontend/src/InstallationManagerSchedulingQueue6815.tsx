import { useEffect, useState } from 'react';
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
  status: 'ACTION_REQUIRED' | 'REVIEW_REQUIRED';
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
}: {
  api: TechnicianApi6475;
  onSchedule: (projectId: string) => void;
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
          !['ACTION_REQUIRED', 'REVIEW_REQUIRED'].includes(
            task.status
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

  return <section aria-label="Assigned installation projects">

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

    {!loading && !error && tasks.length === 0 &&
      <p>No newly assigned fictional projects await scheduling.</p>}

    {!loading && !error && tasks.map(task =>
      <article key={task.assignment_id}
        style={{
          border: '1px solid #C39A58',
          borderRadius: 7,
          padding: 16,
          marginTop: 12,
          marginBottom: 12,
        }}>

        <div style={{
          background: '#E9B85C',
          color: '#142B3B',
          fontWeight: 700,
          padding: 12,
          marginBottom: 12,
          borderRadius: 4,
        }}>
          ACTION REQUIRED
        </div>

        <strong>
          Schedule installation - {task.customer_name}
        </strong>

        <p>{task.location}</p>
        <p className="muted">{task.project_code}</p>
        <p>{task.message}</p>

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
          onClick={() => onSchedule(task.project_id)}>
          {task.scheduling_available
            ? 'Schedule and assign work'
            : 'Review scheduling requirements'}
        </button>

        <p className="muted">
          Fictional development acceptance only.
          Installation is not authorized.
        </p>

      </article>
    )}

  </section>;
}
