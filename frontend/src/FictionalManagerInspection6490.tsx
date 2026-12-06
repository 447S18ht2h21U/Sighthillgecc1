import { FictionalCertificateReview6504 } from './FictionalCertificateReview6504';
import { useEffect, useRef, useState } from 'react';
import type { TechnicianApi6475 } from './TechnicianJobs6475';

type Requirement = {
  key: string;
  label: string;
};

type Equipment = {
  unit_id: string;
  brand: string;
  model_number: string;
  description: string;
  reported_serial_number: string;
};

type InspectionDecision = {
  id: string;
  decision: string;
  confirmations: Record<string, boolean>;
  notes: string;
  recorded_at: string;
};

type Report = {
  id: string;
  technician_name: string;
  simulated_work_date: string;
  equipment_received: boolean;
  materials_received: boolean;
  scope_completed: boolean;
  equipment: Equipment[];
  materials: {
    description?: string;
    quantity?: string | number;
  }[];
  scope: string;
  work_notes: string;
  work_report_digest: string;
  latest_revision: boolean;
  inspection_status: string;
  inspection_decision_available: boolean;
  inspection_decision: InspectionDecision | null;
  next_action: string;
};

type InspectionState = {
  classification: string;
  project_id: string;
  project_code: string;
  customer_name: string;
  location: string;
  appointment_digest: string;
  simulated_inspection_date: string;
  required_confirmations: Requirement[];
  reports: Report[];
  actual_inspection_approved: boolean;
  installation_authorized: boolean;
  completion_certificate_authorized: boolean;
  sending_authorized: boolean;
  financial_posting_authorized: boolean;
};

function dateLabel(value: string) {
  return new Date(value + 'T12:00:00').toLocaleDateString(
    'en-US',
    { weekday: 'long', month: 'long', day: 'numeric', year: 'numeric' }
  );
}

function InspectionForm({
  api,
  state,
  report,
  onSaved,
  onRefresh,
}: {
  api: TechnicianApi6475;
  state: InspectionState;
  report: Report;
  onSaved: (state: InspectionState) => void;
  onRefresh: () => void;
}) {
  const [open, setOpen] = useState(false);
  const [checks, setChecks] = useState<Record<string, boolean>>({});
  const [notes, setNotes] = useState('');
  const [confirmed, setConfirmed] = useState(false);
  const [invalid, setInvalid] = useState<string[]>([]);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const [uncertain, setUncertain] = useState(false);
  const locked = useRef(false);
  const formRef = useRef<HTMLDivElement>(null);

  const endpoint = 'fictional-manager-inspection/' +
    encodeURIComponent(state.project_id) + '/';

  function clear(key: string) {
    setInvalid(current => current.filter(item => item !== key));
  }

  async function submit(
    decision: 'APPROVED' | 'CORRECTIVE_WORK_REQUIRED'
  ) {
    if (busy || uncertain || locked.current) return;

    setError('');

    const missing: string[] = [];
    const messages: string[] = [];

    if (decision === 'APPROVED') {
      for (const requirement of state.required_confirmations) {
        if (checks[requirement.key] !== true) {
          missing.push(requirement.key);
          messages.push(requirement.label);
        }
      }
    }

    if (decision === 'CORRECTIVE_WORK_REQUIRED' && !notes.trim()) {
      missing.push('notes');
      messages.push('Explain the corrective work required.');
    }

    if (!confirmed) {
      missing.push('confirmed');
      messages.push('Confirm that this is a fictional inspection.');
    }

    setInvalid(missing);

    if (missing.length) {
      setError('Complete the highlighted requirements: ' + messages.join(' '));

      requestAnimationFrame(() => {
        const first = formRef.current?.querySelector<HTMLElement>(
          '[aria-invalid="true"]'
        );

        first?.scrollIntoView({ block: 'center', behavior: 'smooth' });
        first?.focus();
      });

      return;
    }

    locked.current = true;
    setBusy(true);

    try {
      const saved = await api<InspectionState>(
        endpoint,
        'POST',
        {
          work_report_id: report.id,
          work_report_digest: report.work_report_digest,
          appointment_digest: state.appointment_digest,
          decision,
          confirmations: Object.fromEntries(
            state.required_confirmations.map(requirement => [
              requirement.key,
              checks[requirement.key] === true,
            ])
          ),
          notes: notes.trim(),
          fictional_confirmation: true,
        }
      );

      if (
        !validState(saved, state.project_id) ||
        saved.appointment_digest !== state.appointment_digest ||
        !saved.reports.some(item =>
          item.id === report.id &&
          item.inspection_status === decision &&
          item.inspection_decision_available === false
        )
      ) {
        throw new Error('The inspection decision could not be confirmed.');
      }

      onSaved(saved);

    } catch (err) {
      setUncertain(true);
      setError(
        'The decision was not confirmed. Refresh the inspection ' +
        'before trying again. ' + (err as Error).message
      );

    } finally {
      locked.current = false;
      setBusy(false);
    }
  }

  return <article style={{
    border: '2px solid #B77920',
    borderRadius: '8px',
    overflow: 'hidden',
    marginBottom: '16px',
  }}>

    <div style={{
      background: '#E9B85C',
      color: '#142B3B',
      fontWeight: 700,
      padding: '14px 18px',
      fontSize: '1.05rem',
    }}>
      INSTALLATION INSPECTION REQUIRED
    </div>

    <div style={{ padding: '18px' }}>

      <h3 style={{ marginTop: 0 }}>{state.customer_name}</h3>

      <p>{state.location}</p>

      <p className="muted">{state.project_code}</p>

      <p><strong>Technician:</strong> {report.technician_name}</p>

      <p>
        <strong>Installation date:</strong>{' '}
        {dateLabel(state.simulated_inspection_date)}
      </p>

      <p>Technician has submitted completed work. Your inspection is required.</p>

      <button
        type="button"
        aria-expanded={open}
        onClick={() => setOpen(value => !value)}>
        {open ? 'Hide inspection details' : 'Review completed work'}
      </button>

      {open && <div ref={formRef} style={{ marginTop: '20px' }}>

        <h3>Technician's report</h3>

        <p>Equipment received: {report.equipment_received ? 'Yes' : 'No'}</p>
        <p>Materials received: {report.materials_received ? 'Yes' : 'No'}</p>
        <p>Scope of Work completed: {report.scope_completed ? 'Yes' : 'No'}</p>

        {report.work_notes && <p><strong>Work notes:</strong> {report.work_notes}</p>}

        <h3>Approved Scope of Work</h3>
        <p>{report.scope}</p>

        <h3>Installed equipment</h3>

        <div style={{ overflowX: 'auto' }}>
          <table style={{ width: '100%' }}>
            <thead>
              <tr>
                <th>Approved equipment</th>
                <th>Reported serial number</th>
              </tr>
            </thead>
            <tbody>
              {report.equipment.map(unit =>
                <tr key={unit.unit_id}>
                  <td>
                    <strong>{unit.brand} {unit.model_number}</strong>
                    <div>{unit.description}</div>
                  </td>
                  <td><strong>{unit.reported_serial_number}</strong></td>
                </tr>
              )}
            </tbody>
          </table>
        </div>

        <h3>Required materials</h3>

        {report.materials.map((item, index) =>
          <div key={index}>
            {item.description}: <strong>{item.quantity}</strong>
          </div>
        )}

        <h3>Installation Manager inspection</h3>

        <p>Confirm each requirement before approving the inspection.</p>

        <fieldset
          disabled={busy || uncertain}
          style={{ border: 0, padding: 0, margin: 0 }}>

          {state.required_confirmations.map(requirement =>
            <label key={requirement.key} style={{
              display: 'flex',
              alignItems: 'flex-start',
              gap: '10px',
              margin: '12px 0',
              color: invalid.includes(requirement.key) ? '#B42318' : undefined,
            }}>
              <input
                type="checkbox"
                style={{ width: '18px', flex: '0 0 18px', margin: '2px 0 0' }}
                checked={checks[requirement.key] === true}
                aria-invalid={invalid.includes(requirement.key)}
                onChange={event => {
                  const value = event.target.checked;
                  setChecks(current => ({
                    ...current,
                    [requirement.key]: value,
                  }));
                  clear(requirement.key);
                }}
              />
              <span>{requirement.label}</span>
            </label>
          )}

          <label>
            Inspection notes (required when returning work for correction)
            <textarea
              rows={3}
              maxLength={2000}
              value={notes}
              aria-invalid={invalid.includes('notes')}
              style={{
                borderColor: invalid.includes('notes') ? '#B42318' : undefined,
              }}
              onChange={event => {
                setNotes(event.target.value);
                clear('notes');
              }}
            />
          </label>

          <label style={{
            display: 'flex',
            gap: '10px',
            alignItems: 'flex-start',
            margin: '16px 0',
            color: invalid.includes('confirmed') ? '#B42318' : undefined,
          }}>
            <input
              type="checkbox"
              style={{ width: '18px', flex: '0 0 18px', margin: '2px 0 0' }}
              checked={confirmed}
              aria-invalid={invalid.includes('confirmed')}
              onChange={event => {
                setConfirmed(event.target.checked);
                clear('confirmed');
              }}
            />
            <span>I confirm this is a fictional inspection for development acceptance only.</span>
          </label>

          {error && <p role="alert" className="error">{error}</p>}

          <div style={{
            display: 'flex',
            flexWrap: 'wrap',
            gap: '12px',
            marginTop: '16px',
          }}>

            <button
              type="button"
              onClick={() => void submit('APPROVED')}>
              {busy ? 'Saving...' : 'Approve installation inspection'}
            </button>

            <button
              type="button"
              className="quiet"
              style={{ color: '#B42318', borderColor: '#B42318' }}
              onClick={() => void submit('CORRECTIVE_WORK_REQUIRED')}>
              Return for corrective work
            </button>

          </div>

        </fieldset>

        {uncertain && <>
          <p role="alert" className="error">{error}</p>
          <button type="button" onClick={onRefresh}>
            Refresh inspection
          </button>
        </>}

      </div>}

      <p style={{ color: '#795719' }}>
        Fictional acceptance only. Actual installation and inspection
        authorization remain blocked.
      </p>

    </div>

  </article>;
}

function validState(value: InspectionState, projectId: string) {
  return (
    value.classification === 'FICTIONAL_ACCEPTANCE_ONLY' &&
    value.project_id === projectId &&
    value.actual_inspection_approved === false &&
    value.installation_authorized === false &&
    value.completion_certificate_authorized === false &&
    value.sending_authorized === false &&
    value.financial_posting_authorized === false &&
    Array.isArray(value.reports) &&
    Array.isArray(value.required_confirmations) &&
    value.required_confirmations.length === 6 &&
    new Set(value.required_confirmations.map(item => item.key)).size === 6
  );
}

export type InspectionTaskStatus6583 =
  'ACTION_REQUIRED' |
  'AWAITING_OTHERS' |
  'COMPLETED';

export function classifyInspectionTask6583(
  reports: {
    inspection_decision_available: boolean;
    inspection_status: string;
  }[],
  certificateHeading: string,
  verified: boolean
): InspectionTaskStatus6583 {

  if (!verified || reports.length === 0) {
    return 'ACTION_REQUIRED';
  }

  if (reports.some(report =>
    report.inspection_decision_available ||
    !['APPROVED', 'CORRECTIVE_WORK_REQUIRED'].includes(
      report.inspection_status
    )
  )) {
    return 'ACTION_REQUIRED';
  }

  if (reports.every(report =>
    report.inspection_status === 'APPROVED'
  )) {

    if (
      certificateHeading ===
      'COMPLETION CERTIFICATE - SIGNED DOCUMENTS RETAINED'
    ) {
      return 'COMPLETED';
    }

    if (
      certificateHeading ===
      'COMPLETION CERTIFICATE - AWAITING CUSTOMER SIGNATURE'
    ) {
      return 'AWAITING_OTHERS';
    }

    return 'ACTION_REQUIRED';
  }

  return 'AWAITING_OTHERS';
}

export function FictionalManagerInspection6490({
  api,
  projectId,
  onTaskStatus,
}: {
  api: TechnicianApi6475;
  projectId: string;
  onTaskStatus?: (
    projectId: string,
    status: InspectionTaskStatus6583
  ) => void;
}) {
  const [state, setState] = useState<InspectionState | null>(null);
  const [certificateHeading, setCertificateHeading] = useState(
    'COMPLETION CERTIFICATE - CHECKING REQUIREMENTS'
  );
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [revision, setRevision] = useState(0);

  useEffect(() => {
    let active = true;

    setLoading(true);
    setError('');
    setState(null);
    setCertificateHeading(
      'COMPLETION CERTIFICATE - CHECKING REQUIREMENTS'
    );

    void api<InspectionState>(
      'fictional-manager-inspection/' +
      encodeURIComponent(projectId) + '/'
    ).then(value => {
      if (!active) return;

      if (!validState(value, projectId)) {
        throw new Error('Inspection information could not be verified.');
      }

      setState(value);

    }).catch(err => {
      if (active) setError((err as Error).message);

    }).finally(() => {
      if (active) setLoading(false);
    });

    return () => { active = false; };

  }, [api, projectId, revision]);

  const latest = state?.reports.filter(item => item.latest_revision) || [];

  const history = state?.reports.filter(item =>
    !item.latest_revision || item.inspection_decision !== null
  ) || [];

  const taskStatus = classifyInspectionTask6583(
    latest,
    certificateHeading,
    Boolean(state) && !loading && !error
  );

  useEffect(() => {
    onTaskStatus?.(projectId, taskStatus);
  }, [onTaskStatus, projectId, taskStatus]);

  return <section>

    {loading && <p role="status">Checking inspection requirements...</p>}

    {error && <p role="alert" className="error">{error}</p>}

    {state && latest.map(report => {

      if (report.inspection_decision_available) {
        return <InspectionForm
          key={report.id}
          api={api}
          state={state}
          report={report}
          onSaved={setState}
          onRefresh={() => setRevision(value => value + 1)}
        />;
      }

      if (report.inspection_status === 'CORRECTIVE_WORK_REQUIRED') {
        return <article key={report.id} style={{
          border: '1px solid #829DAA',
          background: '#F7F8F5',
          borderRadius: '8px',
          padding: '16px',
          marginBottom: '14px',
        }}>
          <strong>Awaiting Technician corrective work - {state.customer_name}</strong>
          <p>Technician: {report.technician_name}</p>
          <p>{report.inspection_decision?.notes}</p>
          <p>Corrective work must be resubmitted before inspection can advance.</p>
        </article>;
      }

      if (report.inspection_status === 'APPROVED') {

        const allApproved = latest.every(item =>
          item.inspection_status === 'APPROVED'
        );

        const completed = allApproved &&
          taskStatus === 'COMPLETED';

        const awaiting = !allApproved ||
          taskStatus === 'AWAITING_OTHERS';

        return <article key={report.id} style={{
          border: completed
            ? '2px solid #087F75'
            : awaiting
              ? '1px solid #829DAA'
              : '2px solid #B77920',
          borderRadius: '8px',
          overflow: 'hidden',
          marginBottom: '14px',
        }}>
          <div style={{
            background: completed
              ? '#087F75'
              : awaiting
                ? '#829DAA'
                : '#E9B85C',
            color: completed ? '#FFFFFF' : '#142B3B',
            fontWeight: 700,
            padding: '14px 18px',
          }}>
            {allApproved
              ? certificateHeading
              : 'INSPECTION APPROVED - OTHER WORK PENDING'}
          </div>

          <div style={{ padding: '18px' }}>
            <h3>{state.customer_name}</h3>
            <p>{state.project_code}</p>
            <p style={{ color: '#087F75', fontWeight: 700 }}>
              Fictional inspection approved
            </p>
            <p>{report.technician_name}</p>

            {allApproved &&
              latest[0]?.id === report.id &&
              <FictionalCertificateReview6504
                api={api}
                projectId={state.project_id}
                onHeading={setCertificateHeading}
              />
            }

            {!allApproved && <p>
              Other Technician inspections remain outstanding.
            </p>}

            <p className="muted">
              {completed
                ? 'Fictional signing task completed. Payment and project completion remain separate.'
                : 'Fictional acceptance only. Operational authority remains blocked.'}
            </p>
          </div>
        </article>;
      }

      return <p key={report.id} role="alert">
        Inspection status requires reconciliation.
      </p>;
    })}

    {history.length > 0 && <details style={{ margin: '16px 0' }}>
      <summary>Inspection history</summary>

      {history.map(report =>
        <article key={report.id} style={{
          padding: '12px',
          borderBottom: '1px solid #829DAA',
        }}>
          <strong>{report.technician_name}</strong>
          <p>{report.inspection_status === 'APPROVED'
            ? 'Inspection approved'
            : 'Returned for corrective work'}</p>

          {report.inspection_decision &&
            <p>Recorded: {new Date(
              report.inspection_decision.recorded_at
            ).toLocaleString('en-US')}</p>
          }

          {report.inspection_decision?.notes &&
            <p>{report.inspection_decision.notes}</p>
          }
        </article>
      )}

    </details>}

  </section>;
}
