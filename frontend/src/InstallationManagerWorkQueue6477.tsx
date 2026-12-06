import { InstallationManagerSchedulingQueue6815 } from './InstallationManagerSchedulingQueue6815';
import {
  FictionalManagerInspection6490,
  type InspectionTaskStatus6583,
} from './FictionalManagerInspection6490';
import { useCallback, useEffect, useState } from 'react';
import type { TechnicianApi6475 } from './TechnicianJobs6475';

type Report = {
  id: string;
  project_code: string;
  project_id: string;
  customer_name: string;
  location: string;
  technician_name: string;
  simulated_work_date: string;
  status: string;
  next_action: string;
  classification: string;
  equipment_received: boolean;
  materials_received: boolean;
  scope_completed: boolean;
  serial_numbers: Record<string, string>;
  discrepancies: string;
  work_notes: string;
  installation_authorized: boolean;
  inspection_approved: boolean;
};

type Queue = {
  classification: string;
  reports: Report[];
  installation_authorized: boolean;
  inspection_approved: boolean;
};

export function InstallationManagerWorkQueue6477({
  api,
  onSchedule,
}: {
  api: TechnicianApi6475;
  onSchedule: (projectId: string) => void;
}) {
  const [reports, setReports] = useState<Report[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [revision, setRevision] = useState(0);

  const [taskStatuses, setTaskStatuses] = useState<
    Record<string, InspectionTaskStatus6583>
  >({});

  const updateTaskStatus = useCallback((
    projectId: string,
    status: InspectionTaskStatus6583
  ) => {

    setTaskStatuses(previous =>
      previous[projectId] === status
        ? previous
        : { ...previous, [projectId]: status }
    );

  }, []);

  useEffect(() => {
    let active = true;

    setLoading(true);
    setReports([]);
    setTaskStatuses({});
    setError('');

    void api<Queue>(
      'fictional-technician-review-queue/'
    ).then(value => {
      if (!active) return;

      if (
        value.classification !== 'FICTIONAL_ACCEPTANCE_ONLY' ||
        value.installation_authorized !== false ||
        value.inspection_approved !== false ||
        !Array.isArray(value.reports) ||
        value.reports.some(report =>
          report.classification !== 'FICTIONAL_ACCEPTANCE_ONLY' ||
          report.installation_authorized !== false ||
          report.inspection_approved !== false
        )
      ) {
        throw new Error('Work review records could not be verified.');
      }

      setReports(value.reports);

    }).catch(err => {
      if (active) setError((err as Error).message);

    }).finally(() => {
      if (active) setLoading(false);
    });

    return () => { active = false; };

  }, [api, revision]);

  const projectIds = Array.from(new Set(
    reports.filter(report =>
      report.status === 'AWAITING_MANAGER_INSPECTION'
    ).map(report => report.project_id)
  ));

  const actionProjects = projectIds.filter(projectId =>
    !taskStatuses[projectId] ||
    taskStatuses[projectId] === 'ACTION_REQUIRED'
  );

  const awaitingProjects = projectIds.filter(projectId =>
    taskStatuses[projectId] === 'AWAITING_OTHERS'
  );

  const completedProjects = projectIds.filter(projectId =>
    taskStatuses[projectId] === 'COMPLETED'
  );

  function projectReference7123(projectId: string) {

    const report = reports.find(item =>
      item.project_id === projectId
    );

    return <article key={'reference:' + projectId}
      style={{padding:'12px 0'}}>

      <strong>
        {report?.project_code || 'Assigned project'}
      </strong>

      {report&&<p>{report.customer_name}</p>}

      {!taskStatuses[projectId]&&
        <p role="status">
          Inspection responsibility is being checked.
        </p>}

      <a
        href={'#inspection-detail-' + projectId}
        onClick={event=>{
          const target=document.getElementById(
            'inspection-detail-' + projectId
          );

          if(target instanceof HTMLDetailsElement){
            event.preventDefault();
            target.open=true;

            target.scrollIntoView({
              block:'start',
              behavior:'auto',
            });

            target.querySelector('summary')?.focus({
              preventScroll:true,
            });
          }
        }}
        style={{color:'#087F75',fontWeight:700}}>
        Review inspection and certification
      </a>

    </article>;
  }

  const issueCards = reports.filter(report =>
    report.status === 'ISSUE_REPORTED'
  ).map(report =>
      <article key={'issue:' + report.id} style={{
        border: '1px solid #C39A58',
        borderRadius: '7px',
        padding: '16px',
        marginTop: '12px',
      }}>

        <div style={{
          background: '#E9B85C',
          color: '#142B3B',
          fontWeight: 700,
          padding: '12px',
          marginBottom: '12px',
          borderRadius: '4px',
        }}>
          TECHNICIAN PROBLEM REPORTED
        </div>

        <strong>{report.next_action} - {report.customer_name}</strong>
        <p>{report.location}</p>
        <p className="muted">{report.project_code}</p>
        <p>Technician: {report.technician_name}</p>
        <p>Simulated work date: {report.simulated_work_date}</p>

        <details>
          <summary>Review technician work report</summary>
          <p>Equipment received: {report.equipment_received ? 'Yes' : 'No'}</p>
          <p>Materials received: {report.materials_received ? 'Yes' : 'No'}</p>
          <p>Scope of Work completed: {report.scope_completed ? 'Yes' : 'No'}</p>

          <strong>Reported equipment serial numbers</strong>

          {Object.entries(report.serial_numbers).map(([id, serial]) =>
            <p key={id}>{id}: <strong>{serial}</strong></p>
          )}

          {report.discrepancies && <p>
            Problem: {report.discrepancies}
          </p>}

          {report.work_notes && <p>
            Work notes: {report.work_notes}
          </p>}

          <p role="status">
            Review this retained problem report with the Technician.
            Separate problem-resolution recording is not yet enabled.
          </p>
        </details>

        <p style={{ color: '#795719' }}>
          Fictional acceptance only. No actual inspection or
          installation approval has been granted.
        </p>
      </article>
  );

  const worklist = <InstallationManagerSchedulingQueue6815
    key="assigned-scheduling-6815"
    api={api}
    onSchedule={onSchedule}
    actionContent={<>
      <h3>Inspection and signing tasks</h3>

      {!loading && !error &&
        actionProjects.length === 0 &&
        issueCards.length === 0 &&
        <p>No fictional inspection or signing tasks require action.</p>}

      {actionProjects.map(projectReference7123)}
      {issueCards}
    </>}
    awaitingContent={
      awaitingProjects.length > 0
        ? <>{awaitingProjects.map(projectReference7123)}</>
        : null
    }
    completedContent={<>
      <h3>Inspection and signing responsibilities</h3>

      {loading&&
        <p role="status">
          Checking completed inspection responsibilities...
        </p>}

      {error&&
        <p role="status">
          Completed inspection responsibilities could not
          be fully checked.
        </p>}

      {!loading&&!error&&
        projectIds.some(projectId=>
          !taskStatuses[projectId]
        )&&
          <p role="status">
            Some inspection responsibility checks remain
            incomplete.
          </p>}

      {!loading&&!error&&
        !projectIds.some(projectId=>
          !taskStatuses[projectId]
        )&&
        completedProjects.length===0&&
          <p>
            No completed inspection or signing
            responsibilities were identified in the
            checked fictional work reports.
          </p>}

      {!loading&&!error&&
        completedProjects.map(projectReference7123)}

      <p className="muted">
        Completed individual responsibilities do not
        establish completed customer projects or actual
        installation authorization. This section covers
        the connected fictional inspection worklist,
        not every historical responsibility.
      </p>
    </>}
  />;

  return <section style={{ marginBottom: '24px' }}>

    <p className="muted">Fictional technician work reports</p>

    <button
      type="button"
      className="quiet"
      disabled={loading}
      onClick={() => setRevision(value => value + 1)}>
      Refresh work reports
    </button>

    {loading && <p role="status">Checking technician reports...</p>}

    {error && <p role="alert" className="error">
      Fictional work report status unavailable: {error}
    </p>}

    {worklist}

    {projectIds.length > 0&&
      <section
        aria-label="Assigned inspection and certification details"
        style={{marginTop:20}}>

        <h2>Inspection and certification details</h2>

        <p className="muted">
          Review the details for each assigned project.
          Responsibility summaries above update as
          inspection and signing requirements are verified.
        </p>

        {projectIds.map(projectId=>
          <details
            key={'stable-inspection:' + projectId}
            id={'inspection-detail-' + projectId}
            className="stable-inspection-details-7130"
            style={{
              scrollMarginTop:20,
              marginBottom:16,
            }}>

            <summary>
              {reports.find(item=>
                item.project_id===projectId
              )?.project_code || 'Assigned project'}
              {' - Inspection and certification'}
            </summary>

            <FictionalManagerInspection6490
              key={'inspection:' + projectId + ':' + revision}
              api={api}
              projectId={projectId}
              onTaskStatus={updateTaskStatus}
            />

          </details>
        )}

      </section>}

  </section>;
}
