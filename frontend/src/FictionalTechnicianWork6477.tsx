import { useEffect, useRef, useState } from 'react';
import type { TechnicianApi6475 } from './TechnicianJobs6475';

type Unit = {
  unit_id: string;
  brand: string;
  model_number: string;
  description: string;
};

type Report = {
  id: string;
  status: string;
  recorded_at: string;
  equipment_received: boolean;
  materials_received: boolean;
  scope_completed: boolean;
  serial_numbers: Record<string, string>;
  discrepancies: string;
  work_notes: string;
  simulated_work_date: string;
};

type WorkState = {
  classification: string;
  project_id: string;
  technician_id: string;
  appointment_id: string;
  appointment_digest: string;
  simulated_work_date: string;
  equipment_units: Unit[];
  reports: Report[];
  status: string;
  correction?: {
    decision_id: string;
    decision_digest: string;
    work_report_id: string;
    work_report_digest: string;
    notes: string;
    confirmations: Record<string, boolean>;
    previous_serial_numbers: Record<string, string>;
  } | null;
  completion_submission_available: boolean;
  issue_submission_available: boolean;
  installation_authorized: boolean;
  actual_work_completed: boolean;
  operational_inspection_created: boolean;
};

export function FictionalTechnicianWork6477({
  api,
  actorId,
  projectId,
  onSaved,
}: {
  api: TechnicianApi6475;
  actorId: string;
  projectId: string;
  onSaved: (status: string) => void;
}) {
  const [state, setState] = useState<WorkState | null>(null);
  const [equipment, setEquipment] = useState(false);
  const [materials, setMaterials] = useState(false);
  const [scope, setScope] = useState(false);
  const [confirmed, setConfirmed] = useState(false);
  const [serials, setSerials] = useState<Record<string, string>>({});
  const [notes, setNotes] = useState('');
  const [problem, setProblem] = useState('');
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [success, setSuccess] = useState('');
  const [revision, setRevision] = useState(0);
  const [uncertain, setUncertain] = useState(false);
  const [invalid, setInvalid] = useState<string[]>([]);
  const locked = useRef(false);
  const correctionLoaded = useRef('');
  const formRef = useRef<HTMLDivElement>(null);

  const endpoint =
    'fictional-technician-work/' +
    encodeURIComponent(projectId) + '/';

  function valid(value: WorkState) {
    return (
      value.classification === 'FICTIONAL_ACCEPTANCE_ONLY' &&
      value.project_id === projectId &&
      value.technician_id === actorId &&
      value.installation_authorized === false &&
      value.actual_work_completed === false &&
      value.operational_inspection_created === false &&
      Array.isArray(value.equipment_units) &&
      value.equipment_units.length > 0 &&
      Array.isArray(value.reports) &&
      typeof value.appointment_digest === 'string' &&
      value.appointment_digest.length === 64
    );
  }

  useEffect(() => {
    let active = true;

    setLoading(true);
    setError('');

    void api<WorkState>(endpoint).then(value => {
      if (!active) return;

      if (!valid(value)) {
        throw new Error('Work information could not be verified.');
      }

      setState(value);
      setUncertain(false);

      if (
        value.status === 'CORRECTIVE_WORK_REQUIRED' &&
        value.correction &&
        correctionLoaded.current !== value.correction.decision_id
      ) {
        correctionLoaded.current = value.correction.decision_id;
        setSerials({ ...value.correction.previous_serial_numbers });
        setEquipment(false);
        setMaterials(false);
        setScope(false);
        setConfirmed(false);
        setNotes('');
        setProblem('');
        setInvalid([]);
      }

    }).catch(err => {
      if (active) setError((err as Error).message);

    }).finally(() => {
      if (active) setLoading(false);
    });

    return () => { active = false; };

  }, [api, endpoint, actorId, revision]);

  function clear(field: string) {
    setInvalid(current =>
      current.filter(item => item !== field)
    );
  }

  async function submit(kind: 'COMPLETED' | 'ISSUE') {
    if (
      !state || loading || busy ||
      uncertain || locked.current
    ) return;

    setError('');
    setSuccess('');

    if (
      kind === 'COMPLETED' &&
      !state.completion_submission_available
    ) return;

    if (
      kind === 'ISSUE' &&
      !state.issue_submission_available
    ) return;

    const missing: string[] = [];
    const messages: string[] = [];

    if (!confirmed) {
      missing.push('confirmed');
      messages.push('Confirm fictional work.');
    }

    if (kind === 'COMPLETED') {
      if (!equipment) {
        missing.push('equipment');
        messages.push('Confirm equipment received.');
      }

      if (!materials) {
        missing.push('materials');
        messages.push('Confirm materials received.');
      }

      if (!scope) {
        missing.push('scope');
        messages.push('Confirm the approved work completed.');
      }

      for (const unit of state.equipment_units) {
        const serial =
          (serials[unit.unit_id] || '').trim().toUpperCase();

        if (!/^[A-Z0-9][A-Z0-9._/-]{0,79}$/.test(serial)) {
          missing.push(unit.unit_id);
          messages.push(
            'Enter a valid serial number for ' +
            unit.model_number + '.'
          );
        }
      }

      const values = state.equipment_units.map(unit =>
        (serials[unit.unit_id] || '').trim().toUpperCase()
      ).filter(Boolean);

      if (new Set(values).size !== values.length) {
        messages.push('Each equipment serial number must be unique.');
      }

      if (problem.trim()) {
        missing.push('problem');
        messages.push('Report unresolved problems before completion.');
      }
    }

    if (kind === 'ISSUE' && !problem.trim()) {
      missing.push('problem');
      messages.push('Describe the problem.');
    }

    if (
      state.status === 'CORRECTIVE_WORK_REQUIRED' &&
      !notes.trim()
    ) {
      missing.push('notes');
      messages.push('Describe the corrective work performed.');
    }

    setInvalid(missing);

    if (messages.length) {
      setError(messages.join(' '));

      requestAnimationFrame(() => {
        const first = formRef.current?.querySelector<HTMLElement>(
          '[aria-invalid="true"]'
        );

        first?.scrollIntoView({
          block: 'center',
          behavior: 'smooth',
        });

        first?.focus();
      });

      return;
    }

    locked.current = true;
    setBusy(true);

    try {
      const saved = await api<WorkState>(
        endpoint,
        'POST',
        {
          appointment_digest: state.appointment_digest,
          report_type: kind,
          equipment_received: equipment,
          materials_received: materials,
          scope_completed: scope,
          serial_numbers: Object.fromEntries(
            Object.entries(serials).filter(
              ([, value]) => value.trim()
            )
          ),
          discrepancies: problem.trim(),
          work_notes: notes.trim(),
          fictional_confirmation: true,
          ...(state.correction ? {
            correction_decision_id: state.correction.decision_id,
            correction_decision_digest: state.correction.decision_digest,
          } : {}),
        }
      );

      const expected = kind === 'COMPLETED'
        ? 'AWAITING_MANAGER_INSPECTION'
        : 'ISSUE_REPORTED';

      if (
        !valid(saved) ||
        saved.appointment_id !== state.appointment_id ||
        saved.status !== expected
      ) {
        throw new Error('The retained work report could not be confirmed.');
      }

      setState(saved);
      setConfirmed(false);

      setSuccess(kind === 'COMPLETED'
        ? 'Fictional work submitted. Awaiting Installation Manager inspection.'
        : 'Problem report saved for Installation Manager review.'
      );

      onSaved(saved.status);

    } catch (err) {
      setUncertain(true);
      setError(
        'The submission was not confirmed. Refresh the work report ' +
        'before trying again. ' + (err as Error).message
      );

    } finally {
      setBusy(false);
      locked.current = false;
    }
  }

  function confirmation(
    field: string,
    checked: boolean,
    change: (value: boolean) => void,
    label: string
  ) {
    return <label style={{
      display: 'flex',
      alignItems: 'flex-start',
      gap: '10px',
      margin: '12px 0',
      color: invalid.includes(field) ? '#A12626' : undefined,
    }}>
      <input
        type="checkbox"
        style={{ width: '18px', flex: '0 0 18px', margin: '2px 0 0' }}
        checked={checked}
        aria-invalid={invalid.includes(field)}
        onChange={event => {
          change(event.target.checked);
          clear(field);
        }}
      />
      <span>{label}</span>
    </label>;
  }

  return <div ref={formRef} style={{
    border: '1px solid #829DAA',
    borderRadius: '8px',
    padding: '18px',
    marginTop: '20px',
  }}>

    <h3>Installation and work completion</h3>

    <p style={{ color: '#795719' }}>
      Fictional acceptance exercise only. Do not perform actual work
      based on this test appointment.
    </p>

    <button
      type="button"
      className="quiet"
      disabled={busy || loading}
      onClick={() => setRevision(value => value + 1)}>
      Refresh work report
    </button>

    {loading && <p role="status">
      Checking work requirements...
    </p>}

    {state && <>

      {state.status === 'CORRECTIVE_WORK_REQUIRED' &&
        state.correction &&
        <div style={{
          border: '2px solid #B77920',
          borderRadius: '8px',
          overflow: 'hidden',
          margin: '14px 0',
        }}>
          <div style={{
            background: '#E9B85C',
            color: '#142B3B',
            fontWeight: 700,
            padding: '14px',
          }}>
            CORRECTIVE WORK REQUIRED
          </div>
          <div style={{ padding: '14px' }}>
            <strong>Installation Manager instructions</strong>
            <p>{state.correction.notes}</p>
            <p>Review the instructions, complete the corrections,
            confirm the work and resubmit.</p>
            <p>Previously reported serial numbers have been carried forward.</p>
          </div>
        </div>
      }

      {state.status === 'INSPECTION_APPROVED' &&
        <div style={{
          background: '#EDF6F3',
          padding: '14px',
          borderRadius: '6px',
        }}>
          <strong>Installation Manager inspection accepted</strong>
          <p>No further Technician work is required for this fictional report.</p>
        </div>
      }

      {state.status === 'AWAITING_MANAGER_INSPECTION' &&
        <div style={{
          background: '#EDF6F3',
          padding: '14px',
          borderRadius: '6px',
        }}>
          <strong>Awaiting Installation Manager inspection</strong>
          <p>Your fictional work report has been saved.</p>
          <p>No further completion submission is required.</p>
        </div>
      }

      {state.reports.map(report =>
        <details key={report.id} style={{ margin: '12px 0' }}>
          <summary>
            {report.status === 'ISSUE_REPORTED'
              ? 'Retained problem report'
              : 'Submitted completed work'}
          </summary>
          <p>Simulated work date: {report.simulated_work_date}</p>
          {Object.entries(report.serial_numbers).map(([id, serial]) =>
            <p key={id}>
              {state.equipment_units.find(unit =>
                unit.unit_id === id
              )?.model_number || id}: <strong>{serial}</strong>
            </p>
          )}
          {report.discrepancies && <p>{report.discrepancies}</p>}
          {report.work_notes && <p>{report.work_notes}</p>}
        </details>
      )}

      {state.completion_submission_available &&
        <fieldset
          disabled={busy || loading || uncertain}
          style={{ border: 0, margin: 0, padding: 0 }}>

          <h4>1. Equipment and materials</h4>

          {confirmation(
            'equipment', equipment, setEquipment,
            'Required equipment received.'
          )}

          {confirmation(
            'materials', materials, setMaterials,
            'Required materials received.'
          )}

          <h4>2. Installed equipment</h4>

          {state.equipment_units.map(unit =>
            <div key={unit.unit_id} style={{ marginBottom: '14px' }}>

              <strong>{unit.brand} {unit.model_number}</strong>

              <p>{unit.description}</p>

              <label>
                Serial number *
                <input
                  type="text"
                  autoComplete="off"
                  maxLength={80}
                  value={serials[unit.unit_id] || ''}
                  aria-invalid={invalid.includes(unit.unit_id)}
                  style={{
                    width: '100%',
                    borderColor: invalid.includes(unit.unit_id)
                      ? '#A12626' : undefined,
                  }}
                  onChange={event => {
                    const value = event.target.value;
                    setSerials(current => ({
                      ...current,
                      [unit.unit_id]: value,
                    }));
                    clear(unit.unit_id);
                  }}
                />
              </label>

              {invalid.includes(unit.unit_id) &&
                <p className="error">Valid serial number required.</p>
              }

            </div>
          )}

          <h4>3. Work completion</h4>

          {confirmation(
            'scope', scope, setScope,
            'Approved Scope of Work completed.'
          )}

          <label>
            {state.correction
              ? 'Describe corrective work performed *'
              : 'Work notes (optional)'}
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

          <h4>4. Problems or discrepancies</h4>

          <label>
            Describe any unresolved problem
            <textarea
              rows={3}
              maxLength={2000}
              value={problem}
              aria-invalid={invalid.includes('problem')}
              onChange={event => {
                setProblem(event.target.value);
                clear('problem');
              }}
            />
          </label>

          <p className="muted">
            Do not enter “None” or “N/A”. Enter only unresolved issues. If there are no unresolved issues, leave this box blank.
          </p>

          {confirmation(
            'confirmed', confirmed, setConfirmed,
            'I confirm this is fictional work for development acceptance only.'
          )}

          <div style={{
            display: 'flex',
            flexWrap: 'wrap',
            gap: '12px',
            marginTop: '16px',
          }}>

            <button
              type="button"
              onClick={() => void submit('COMPLETED')}>
              {busy ? 'Submitting...' :
                state.correction
                  ? 'Submit corrected work'
                  : 'Submit completed work'}
            </button>

            {state.issue_submission_available &&
              <button
                type="button"
                className="quiet"
                onClick={() => void submit('ISSUE')}>
                Report a problem
              </button>
            }

          </div>

        </fieldset>
      }

    </>}

    {error && <p role="alert" className="error">{error}</p>}

    {success && <p role="status" style={{ color: '#087F75' }}>
      {success}
    </p>}

  </div>;
}
