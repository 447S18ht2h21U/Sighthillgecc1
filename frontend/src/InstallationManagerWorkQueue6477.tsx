import {NativeExpeditedDecisions7626} from './NativeExpeditedDecisions7626';
import { InstallationManagerSchedulingQueue6815 } from './InstallationManagerSchedulingQueue6815';
import {
  FictionalManagerInspection6490,
  type InspectionTaskStatus6583,
} from './FictionalManagerInspection6490';
import { useCallback, useEffect, useMemo, useState } from 'react';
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
  queue_status?: 'ACTION_REQUIRED' | 'AWAITING_OTHERS' | 'COMPLETED';
  action_required?: boolean;
  fictional_inspection_approved?: boolean;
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

type BlockedProject7668 = {
  project_id: string;
  project_code: string;
  customer_name: string;
  status: 'INSTALLATION_REVIEW_REQUIRED';
  action_required: true;
  message: string;
  installation_authorized: false;
  inspection_approved: false;
};

type Queue = {
  classification: string;
  reports: Report[];
  blocked_projects?: BlockedProject7668[];
  installation_authorized: boolean;
  inspection_approved: boolean;
};

type CollectionTask7641 = {
  project_id: string;
  project_code: string;
  customer_name: string;
  kind: string;
  status: string;
  title: string;
  message: string;
  scheduled_date: string | null;
  due_date: string | null;
  required_amount: string | null;
  bank_confirmed_amount: string | null;
  unconfirmed_amount: string | null;
  remaining_amount: string | null;
  navigation_available: boolean;
  installation_authorized: boolean;
};

type CollectionInventory7641 = {
  classification: string;
  tasks: CollectionTask7641[];
  installation_authorized: boolean;
  bank_confirmation_authorized: boolean;
  receipt_authorized: boolean;
};


type ConsolidatedInstallation7686 = {
  classification: string;
  installation_authorized: boolean;
  production_authorized: boolean;
  scheduling: unknown;
  work: unknown;
  collections: unknown;
};

function sharedInstallationApi7686(
  original: TechnicianApi6475
): TechnicianApi6475 {

  let pending: Promise<ConsolidatedInstallation7686> | null = null;

  const sections: Record<string, 'scheduling' | 'work' | 'collections'> = {
    'operational-projects/manager-scheduling-queue/': 'scheduling',
    'fictional-technician-review-queue/': 'work',
    'installation-manager-collections/': 'collections',
  };

  function load() {

    if (!pending) {

      const request = original<ConsolidatedInstallation7686>(
        'consolidated-installation-inventory/'
      ).then(result => {

        if (
          !result ||
          result.classification !== 'FICTIONAL_ACCEPTANCE_ONLY' ||
          result.installation_authorized !== false ||
          result.production_authorized !== false ||
          !result.scheduling ||
          !result.work ||
          !result.collections
        ) {
          throw new Error(
            'Installation responsibilities could not be verified.'
          );
        }

        return result;
      });

      pending = request;

      void request.then(
        () => {
          if (pending === request) pending = null;
        },
        () => {
          if (pending === request) pending = null;
        }
      );
    }

    return pending;
  }

  return async <T,>(
    path: string,
    method?: string,
    data?: unknown
  ): Promise<T> => {

    const section = Object.prototype.hasOwnProperty.call(
      sections, path
    ) ? sections[path] : undefined;

    if (
      !section ||
      (method !== undefined && method.toUpperCase() !== 'GET') ||
      data !== undefined
    ) {
      return original<T>(path, method, data);
    }

    const result = await load();

    // Existing workspace validators continue checking
    // each individual service response.
    return result[section] as T;
  };
}

export function InstallationManagerWorkQueue6477({
  api: originalApi,
  onSchedule,
  onInspect,
  onPayments,
  inspectionOnly = false,
  initialProjectId = '',
}: {
  api: TechnicianApi6475;
  onSchedule: (projectId: string, schedulingAvailable?: boolean) => void;
  onInspect?: (projectId: string) => void;
  onPayments?: (projectId: string) => void;
  inspectionOnly?: boolean;
  initialProjectId?: string;
}) {
  const api = useMemo(
    () => inspectionOnly
      ? originalApi
      : sharedInstallationApi7686(originalApi),
    [originalApi, inspectionOnly]
  );

  const [collections, setCollections] =
    useState<CollectionTask7641[]>([]);
  const [collectionError, setCollectionError] = useState('');
  const [collectionLoading, setCollectionLoading] = useState(false);

  const [reports, setReports] = useState<Report[]>([]);
  const [blockedProjects, setBlockedProjects] =
    useState<BlockedProject7668[]>([]);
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
    setBlockedProjects([]);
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

      const blocked = value.blocked_projects ?? [];

      if (
        !Array.isArray(blocked) ||
        blocked.some(item =>
          !item ||
          typeof item.project_id !== 'string' ||
          !item.project_id.trim() ||
          typeof item.project_code !== 'string' ||
          !item.project_code.trim() ||
          typeof item.customer_name !== 'string' ||
          typeof item.message !== 'string' ||
          item.status !== 'INSTALLATION_REVIEW_REQUIRED' ||
          item.action_required !== true ||
          item.installation_authorized !== false ||
          item.inspection_approved !== false
        ) ||
        new Set(blocked.map(item => item.project_id)).size
          !== blocked.length ||
        blocked.some(item =>
          value.reports.some(report =>
            report.project_id === item.project_id
          )
        ) ||
        value.reports.some(report =>
          report.queue_status !== undefined &&
          (
            !['ACTION_REQUIRED', 'AWAITING_OTHERS', 'COMPLETED']
              .includes(report.queue_status) ||
            report.action_required !==
              (report.queue_status === 'ACTION_REQUIRED')
          )
        )
      ) {
        throw new Error('Installation work queue requires review.');
      }

      setBlockedProjects(blocked);
      setReports(value.reports);

    }).catch(err => {
      if (active) setError((err as Error).message);

    }).finally(() => {
      if (active) setLoading(false);
    });

    return () => { active = false; };

  }, [api, revision]);

  useEffect(()=>{
    if(inspectionOnly || !onPayments) return;
    let active=true;
    setCollections([]);
    setCollectionError('');
    setCollectionLoading(true);

    void api<CollectionInventory7641>(
      'installation-manager-collections/'
    ).then(result=>{
      if(!active)return;

      if(result.classification!=='FICTIONAL_ACCEPTANCE_ONLY' ||
         result.installation_authorized!==false ||
         result.bank_confirmation_authorized!==false ||
         result.receipt_authorized!==false ||
         !Array.isArray(result.tasks) ||
         result.tasks.some(row=>
           row.installation_authorized!==false ||
           !['ACTION_REQUIRED','AWAITING_OTHERS','COMPLETED']
             .includes(row.status)
         )){
        throw new Error('Collection responsibilities require review.');
      }

      setCollections(result.tasks);
    }).catch(()=>{
      if(active)setCollectionError(
        'Customer payment responsibilities could not be checked.'
      );
    }).finally(()=>{
      if(active)setCollectionLoading(false);
    });

    return ()=>{active=false;};
  },[api,revision,inspectionOnly,Boolean(onPayments)]);

  function collectionCards7641(status:string){
    return collections.filter(row=>row.status===status).map(row=>
      <article key={'collection:'+row.project_id+':'+row.kind}
        style={{padding:'12px 0',borderBottom:'1px solid #829DAA'}}>
        <strong>{row.title} - {row.customer_name}</strong>
        <p className="muted">{row.project_code}</p>
        {row.due_date&&<p>Deposit collection date: {row.due_date}</p>}
        {row.required_amount!==null&&
          <p>{row.kind==='FINAL'?'Approved project total':'Required deposit'}: ${Number(row.required_amount).toLocaleString('en-US',{
            minimumFractionDigits:2,maximumFractionDigits:2
          })}</p>}
        {row.unconfirmed_amount!==null&&
          Number(row.unconfirmed_amount)>0&&
          <p>Recorded funds awaiting confirmation: ${Number(row.unconfirmed_amount).toLocaleString('en-US',{
            minimumFractionDigits:2,maximumFractionDigits:2
          })}</p>}
        {row.kind==='FINAL'&&row.bank_confirmed_amount!==null&&
          <p>Bank-confirmed funds: ${Number(row.bank_confirmed_amount).toLocaleString('en-US',{
            minimumFractionDigits:2,maximumFractionDigits:2
          })}</p>}
        {row.kind==='FINAL'&&row.remaining_amount!==null&&
          <p>Remaining amount to collect: ${Number(row.remaining_amount).toLocaleString('en-US',{
            minimumFractionDigits:2,maximumFractionDigits:2
          })}</p>}
        <p>{row.message}</p>
        {row.navigation_available&&onPayments&&
          <button type="button"
            className={status==='ACTION_REQUIRED'?'':'quiet'}
            onClick={()=>onPayments(row.project_id)}>
            {row.title==='Collect customer deposit'
              ?'Record customer deposit'
              :row.title==='Collect final customer payment'
                ?'Record final customer payment'
                :'Review customer payments'}
          </button>}
      </article>
    );
  }

  const projectIds = Array.from(new Set(
    reports.filter(report =>
      report.status === 'AWAITING_MANAGER_INSPECTION'
    ).map(report => report.project_id)
  ));

  function effectiveTaskStatus7668(projectId: string) {
    const projectReports = reports.filter(report =>
      report.project_id === projectId &&
      report.status === 'AWAITING_MANAGER_INSPECTION'
    );

    if (projectReports.some(report =>
      report.queue_status === 'ACTION_REQUIRED'
    )) return 'ACTION_REQUIRED';

    if (projectReports.some(report =>
      report.queue_status === 'AWAITING_OTHERS'
    )) return 'AWAITING_OTHERS';

    // Approved inspection still requires the separate
    // existing certificate lifecycle classification.
    return taskStatuses[projectId];
  }

  const actionProjects = projectIds.filter(projectId =>
    !effectiveTaskStatus7668(projectId) ||
    effectiveTaskStatus7668(projectId) === 'ACTION_REQUIRED'
  );

  const awaitingProjects = projectIds.filter(projectId =>
    effectiveTaskStatus7668(projectId) === 'AWAITING_OTHERS'
  );

  const completedProjects = projectIds.filter(projectId =>
    effectiveTaskStatus7668(projectId) === 'COMPLETED'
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

      {!inspectionOnly && onInspect ?
        <button type="button"
          onClick={() => onInspect(projectId)}>
          Review inspection and certification
        </button> :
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
      </a>}

    </article>;
  }

  const issueCards = reports.filter(report =>
    report.status === 'ISSUE_REPORTED' &&
    report.queue_status !== 'COMPLETED'
  ).map(report =>
      <article key={'issue:' + report.id}
        id={'inspection-issue-' + report.project_id}
        style={{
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

        {!inspectionOnly && onInspect ?
          <button type="button"
            onClick={() => onInspect(report.project_id)}>
            Review technician work report
          </button> :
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
        </details>}

        <p style={{ color: '#795719' }}>
          Fictional acceptance only. No actual inspection or
          installation approval has been granted.
        </p>
      </article>
  );

  const blockedCards7668 = blockedProjects.map(item =>
    <article key={'blocked:' + item.project_id}
      className="veridian-notification--action-required"
      style={{padding:12,marginBottom:12}}>
      <strong>Installation review required - {item.customer_name}</strong>
      <p className="muted">{item.project_code}</p>
      <p>{item.message}</p>
      <p>Do not begin work or create a duplicate appointment.</p>
      {!inspectionOnly &&
        <button type="button" className="quiet"
          onClick={() => onSchedule(item.project_id, false)}>
          Review appointment requirements
        </button>}
    </article>
  );

  const refreshReports7228 = <button
    type="button"
    className="quiet"
    disabled={loading}
    onClick={() => setRevision(value => value + 1)}>
    Refresh work reports
  </button>;

  const worklist = <InstallationManagerSchedulingQueue6815
    key="assigned-scheduling-6815"
    api={api}
    onSchedule={onSchedule}
    headerContent={refreshReports7228}
    actionContent={<>
      <NativeExpeditedDecisions7626
        api={api}
        actorRole="INSTALLATION_MANAGER"
        onSchedule={onSchedule}
        embedded
      />

      <h3>Customer payment responsibilities</h3>
      {collectionLoading&&<p role="status">Checking customer payments...</p>}
      {collectionError&&<p role="alert">{collectionError}</p>}
      {collectionCards7641('ACTION_REQUIRED')}
      <h3>Inspection and signing tasks</h3>

      {blockedCards7668}

      {!loading && !error &&
        blockedProjects.length === 0 &&
        actionProjects.length === 0 &&
        issueCards.length === 0 &&
        <p>No fictional inspection or signing tasks require action.</p>}

      {actionProjects.map(projectReference7123)}
      {issueCards}
    </>}
    awaitingContent={<>
      {collectionCards7641('AWAITING_OTHERS')}
      {awaitingProjects.map(projectReference7123)}
    </>}
    completedContent={<>
      {collectionCards7641('COMPLETED')}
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

  useEffect(() => {
    if (!inspectionOnly || !initialProjectId || loading || error) return;

    const target = document.getElementById(
      'inspection-detail-' + initialProjectId
    ) || document.getElementById(
      'inspection-issue-' + initialProjectId
    );

    if (!target) return;

    if (target instanceof HTMLDetailsElement) {
      target.open = true;
    } else {
      const detail = target.querySelector('details');
      if (detail) detail.open = true;
    }

    target.scrollIntoView({block:'start', behavior:'auto'});
    target.querySelector('summary')?.focus({preventScroll:true});
  }, [inspectionOnly, initialProjectId, loading, error, reports]);

  return <section
    className={inspectionOnly
      ? 'im-inspection-workspace-7228'
      : 'im-home-responsibilities-7228'}>

    {inspectionOnly &&
      <div className="im-section-header-7228">
        <h2>Technician work and inspection records</h2>
        {refreshReports7228}
      </div>}

    {loading && <p role="status">Checking technician reports...</p>}

    {error && <p role="alert" className="error">
      Fictional work report status unavailable: {error}
    </p>}

    {!inspectionOnly && worklist}

    {inspectionOnly && <>
      <p className="muted">
        Review assigned Technician reports, inspection results
        and retained Completion Certificates.
        These records are for fictional development acceptance.
      </p>

      {!loading && !error &&
        projectIds.length === 0 && issueCards.length === 0 &&
        <p>No assigned inspection or technician problem reports were found.</p>}

      {blockedCards7668}
      {issueCards}
    </>}

    <div
      hidden={!inspectionOnly}
      style={!inspectionOnly ? {display:'none'} : undefined}>

    {projectIds.length > 0&&
      <section
        aria-label="Assigned inspection and certification details"
        style={{marginTop:20}}>

        <h2>Assigned project inspection records</h2>

        <p className="muted">
          Review the details for each assigned project.
          Expand a project to review its inspection
          and signing requirements.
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
              <span className="im-project-name-7228">
                {reports.find(item=>
                  item.project_id===projectId
                )?.customer_name || 'Assigned project'}
              </span>
              <span className="im-project-code-7228">
                {reports.find(item=>
                  item.project_id===projectId
                )?.project_code || 'Project'}
              </span>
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

    </div>

  </section>;
}
