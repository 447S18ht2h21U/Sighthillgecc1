import { useRef, useState } from 'react';

type Api = <T,>(
  path: string,
  method?: string,
  data?: unknown
) => Promise<T>;

type Technician = {
  id: string;
  username?: string;
  name?: string;
  display_name?: string;
  first_name?: string;
  last_name?: string;
};

type Appointment = {
  scheduled_date: string;
  technician_ids: string[];
  technicians: Technician[];
  installation_authorized: false;
  installation_started: false;
};

type UpcomingAppointment = {
  project_id: string;
  project_code: string;
  customer_name: string;
  location: string;
  appointment_id: string;
  scheduled_date: string;
  deposit_due_date: string;
  earliest_installation_date: string;
  payment_ready: boolean;
  appointment: Appointment;
  installation_authorized: false;
};

type ReviewRequired = {
  project_id: string;
  project_code: string;
  customer_name: string;
  message: string;
  installation_authorized: false;
};

export type AppointmentInventory7697 = {
  classification: 'FICTIONAL_ACCEPTANCE_ONLY';
  upcoming: UpcomingAppointment[];
  review_required: ReviewRequired[];
  installation_authorized: false;
  production_authorized: false;
};

type RevisionState = {
  classification: 'FICTIONAL_ACCEPTANCE_ONLY';
  project_id: string;
  project_code: string;
  customer_name: string;
  appointment_id: string;
  appointment_digest: string;
  appointment: Appointment;
  readiness_digest: string;
  earliest_installation_date: string;
  deposit_due_date: string;
  available_technicians: Technician[];
  work_evidence_exists: boolean;
  appointment_revision_available: boolean;
  installation_authorized: false;
  production_authorized: false;
};

type RevisionResult = {
  classification: 'FICTIONAL_ACCEPTANCE_ONLY';
  project_id: string;
  appointment_id: string;
  appointment_digest: string;
  previous_appointment_id: string;
  scheduled_date: string;
  deposit_due_date: string;
  technician_ids: string[];
  installation_authorized: false;
  production_authorized: false;
};

function technicianName(value: Technician) {

  return value.name ||
    value.display_name ||
    [value.first_name, value.last_name]
      .filter(Boolean).join(' ').trim() ||
    value.username ||
    'Technician details unavailable';
}

function displayDate(value: string) {

  if (!/^\d{4}-\d{2}-\d{2}$/.test(value)) {
    return 'Date unavailable';
  }

  return new Date(
    value + 'T12:00:00Z'
  ).toLocaleDateString('en-US', {
    month: 'long',
    day: 'numeric',
    year: 'numeric',
    timeZone: 'UTC',
  });
}

function depositDate(value: string) {

  if (!/^\d{4}-\d{2}-\d{2}$/.test(value)) {
    return '';
  }

  const date = new Date(
    value + 'T12:00:00Z'
  );

  if (Number.isNaN(date.getTime())) return '';

  date.setUTCDate(date.getUTCDate() - 1);

  return date.toISOString().slice(0, 10);
}

export function verifyAppointmentInventory7697(
  result: AppointmentInventory7697
) {

  if (
    !result ||
    result.classification !== 'FICTIONAL_ACCEPTANCE_ONLY' ||
    result.installation_authorized !== false ||
    result.production_authorized !== false ||
    !Array.isArray(result.upcoming) ||
    !Array.isArray(result.review_required)
  ) {
    throw new Error(
      'Current installation appointments could not be verified.'
    );
  }

  const identifiers = new Set<string>();

  for (const row of result.upcoming) {

    if (
      !row.project_id ||
      !row.appointment_id ||
      identifiers.has(row.project_id) ||
      row.installation_authorized !== false ||
      !row.appointment ||
      row.appointment.installation_authorized !== false ||
      row.appointment.installation_started !== false ||
      row.scheduled_date !== row.appointment.scheduled_date ||
      depositDate(row.scheduled_date) !== row.deposit_due_date ||
      !Array.isArray(row.appointment.technicians) ||
      !Array.isArray(row.appointment.technician_ids)
    ) {
      throw new Error(
        'Retained appointment information could not be verified.'
      );
    }

    identifiers.add(row.project_id);
  }

  for (const row of result.review_required) {

    if (
      !row.project_id ||
      identifiers.has(row.project_id) ||
      row.installation_authorized !== false
    ) {
      throw new Error(
        'Appointment review information could not be verified.'
      );
    }

    identifiers.add(row.project_id);
  }

  return result;
}

export function InstallationAppointmentManagement7697({
  api,
  inventory,
  onRefresh,
  readOnly = false,
}: {
  api: Api;
  inventory: AppointmentInventory7697;
  onRefresh: () => Promise<void>;
  readOnly?: boolean;
}) {

  const [selected, setSelected] =
    useState<RevisionState | null>(null);

  const [opening, setOpening] = useState('');
  const [date, setDate] = useState('');
  const [technicians, setTechnicians] = useState<string[]>([]);
  const [reason, setReason] = useState('');
  const [confirmed, setConfirmed] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [success, setSuccess] = useState('');
  const [uncertain, setUncertain] = useState(false);

  const inFlight = useRef(false);

  async function open(row: UpcomingAppointment) {

    if (readOnly || inFlight.current || uncertain) return;

    inFlight.current = true;
    setOpening(row.project_id);
    setSelected(null);
    setError('');
    setSuccess('');

    try {

      const state = await api<RevisionState>(
        'installation-appointments/' +
        encodeURIComponent(row.project_id) +
        '/revision/'
      );

      if (
        state.classification !== 'FICTIONAL_ACCEPTANCE_ONLY' ||
        state.project_id !== row.project_id ||
        state.appointment_id !== row.appointment_id ||
        !/^[a-fA-F0-9]{64}$/.test(state.appointment_digest) ||
        !/^[a-fA-F0-9]{64}$/.test(state.readiness_digest) ||
        state.installation_authorized !== false ||
        state.production_authorized !== false ||
        !state.appointment ||
        state.appointment.installation_authorized !== false ||
        state.appointment.installation_started !== false ||
        !Array.isArray(state.available_technicians) ||
        !Array.isArray(state.appointment.technician_ids) ||
        typeof state.work_evidence_exists !== 'boolean' ||
        typeof state.appointment_revision_available !== 'boolean'
      ) {
        throw new Error(
          'Current appointment information changed. Refresh and review.'
        );
      }

      setSelected(state);
      setDate(state.appointment.scheduled_date);
      setTechnicians([...state.appointment.technician_ids]);
      setReason('');
      setConfirmed(false);

    } catch (failure) {

      setError((failure as Error).message);

    } finally {

      setOpening('');
      inFlight.current = false;
    }
  }

  function toggle(id: string) {

    setTechnicians(current =>
      current.includes(id)
        ? current.filter(value => value !== id)
        : [...current, id]
    );

    setConfirmed(false);
  }

  const changed = Boolean(selected) && (
    date !== selected?.appointment.scheduled_date ||
    [...technicians].sort().join(',') !==
      [...(selected?.appointment.technician_ids || [])]
        .sort().join(',')
  );

  const canSubmit = Boolean(
    !readOnly &&
    selected &&
    selected.appointment_revision_available === true &&
    selected.work_evidence_exists === false &&
    changed &&
    date &&
    depositDate(date) &&
    date >= selected.earliest_installation_date &&
    technicians.length >= 1 &&
    technicians.length <= 25 &&
    technicians.every(id =>
      selected.available_technicians.some(
        technician => technician.id === id
      )
    ) &&
    reason.trim().length > 0 &&
    reason.trim().length <= 2000 &&
    confirmed &&
    !busy &&
    !uncertain &&
    !opening
  );

  async function save() {

    if (!selected || !canSubmit || inFlight.current) return;

    const current = selected;
    const requestedDate = date;
    const requestedTechnicians = [...technicians].sort();

    inFlight.current = true;
    setBusy(true);
    setError('');
    setSuccess('');
    let saved = false;

    try {

      const result = await api<RevisionResult>(
        'installation-appointments/' +
        encodeURIComponent(current.project_id) +
        '/revision/',
        'POST',
        {
          appointment_id: current.appointment_id,
          appointment_digest: current.appointment_digest,
          readiness_digest: current.readiness_digest,
          scheduled_date: requestedDate,
          technician_ids: requestedTechnicians,
          reason: reason.trim(),
          confirmed: true,
        }
      );

      if (
        result.classification !== 'FICTIONAL_ACCEPTANCE_ONLY' ||
        result.project_id !== current.project_id ||
        result.previous_appointment_id !== current.appointment_id ||
        !result.appointment_id ||
        result.appointment_id === current.appointment_id ||
        !/^[a-fA-F0-9]{64}$/.test(result.appointment_digest) ||
        result.scheduled_date !== requestedDate ||
        result.deposit_due_date !== depositDate(requestedDate) ||
        !Array.isArray(result.technician_ids) ||
        [...result.technician_ids].sort().join(',') !==
          requestedTechnicians.join(',') ||
        result.installation_authorized !== false ||
        result.production_authorized !== false
      ) {
        throw new Error(
          'The revised appointment response could not be verified.'
        );
      }

      saved = true;
      setSuccess(
        current.customer_name +
        ': appointment revised to ' +
        displayDate(result.scheduled_date) +
        '. Deposit collection is due ' +
        displayDate(result.deposit_due_date) +
        '. The previous appointment remains in the audit history.'
      );

      setSelected(null);
      setConfirmed(false);

      await onRefresh();

    } catch (failure) {

      setUncertain(true);

      setError(
        (saved
          ? 'Appointment saved, but current records could not be refreshed. ' 
          : 'The revision was not confirmed. Review current records before submitting another change. ') +
        (failure as Error).message
      );

      // Keep changes blocked until a fresh inventory is retrieved.

    } finally {

      setBusy(false);
      inFlight.current = false;
    }
  }

  return <div aria-label="Current fictional appointments">

    {success &&
      <p role="status"
        style={{
          color:'#087F75',
          fontWeight:700,
          padding:12,
        }}>
        {success}
      </p>}

    {error &&
      <p role="alert" className="error">{error}</p>}

    {uncertain &&
      <div>
        <p>
          Review the current appointment information below.
          Do not repeat an unconfirmed transaction.
        </p>

        <button type="button"
          className="quiet"
          disabled={busy || readOnly}
          onClick={async () => {
            if (inFlight.current || readOnly) return;
            inFlight.current = true;
            setBusy(true);
            try {
              await onRefresh();
              setSelected(null);
              setConfirmed(false);
              setError('');
              setUncertain(false);
            } catch (failure) {
              setError('Current records could not be refreshed. ' + (failure as Error).message);
            } finally {
              setBusy(false);
              inFlight.current = false;
            }
          }}>
          Reopen current appointment records
        </button>
      </div>}

    {inventory.upcoming.length === 0 &&
      <p>No verified fictional appointments to display.</p>}

    {inventory.upcoming.map(row =>
      <article key={row.appointment_id}
        style={{
          border:'1px solid #829DAA',
          borderLeft:'6px solid #087F75',
          borderRadius:7,
          padding:16,
          margin:'12px 0',
        }}>

        <h3>{row.customer_name}</h3>

        <p>{row.location}</p>

        <p className="muted">{row.project_code}</p>

        <p>
          <strong>Installation date:</strong>
          {' '}{displayDate(row.scheduled_date)}
        </p>

        <p>
          <strong>Deposit collection date:</strong>
          {' '}{displayDate(row.deposit_due_date)}
        </p>

        <p>
          <strong>Assigned Technicians:</strong>
          {' '}
          {row.appointment.technicians.map(
            technicianName
          ).join(', ')}
        </p>

        <p>
          <strong>Customer payment requirements:</strong>
          {' '}{row.payment_ready ? 'Satisfied' : 'Outstanding'}
        </p>

        <button type="button"
          disabled={readOnly || Boolean(opening) || busy || uncertain}
          onClick={() => void open(row)}>
          {opening === row.project_id
            ? 'Opening appointment...'
            : 'Review or revise appointment'}
        </button>

        <p className="muted">
          Fictional development acceptance only.
          Installation is not authorized.
        </p>

      </article>
    )}

    {inventory.review_required.map(row =>
      <article key={row.project_id}
        style={{
          border:'1px solid #C39A58',
          borderLeft:'6px solid #D97706',
          borderRadius:7,
          padding:16,
          margin:'12px 0',
        }}>

        <strong>{row.customer_name}</strong>

        <p className="muted">{row.project_code}</p>

        <p>{row.message}</p>

        <p>
          Appointment revision is unavailable until
          the supporting evidence is reconciled.
        </p>

      </article>
    )}

    {selected &&
      <section aria-label="Revise installation appointment"
        style={{
          border:'2px solid #087F75',
          borderRadius:7,
          padding:16,
          margin:'18px 0',
        }}>

        <h2>Review installation appointment</h2>

        <h3>{selected.customer_name}</h3>

        <p className="muted">{selected.project_code}</p>

        <p>
          Current appointment:
          {' '}{displayDate(selected.appointment.scheduled_date)}
        </p>

        <p>
          Earliest eligible installation date:
          {' '}{displayDate(selected.earliest_installation_date)}
        </p>

        {selected.appointment_revision_available !== true ||
         selected.work_evidence_exists !== false
          ? <p role="status">
              Ordinary appointment revision is unavailable.
              Existing work or appointment history must be preserved.
            </p>
          : <fieldset disabled={readOnly || busy || uncertain}>

              <label>
                Revised installation date
                <input type="date"
                  min={selected.earliest_installation_date}
                  value={date}
                  onChange={event => {
                    setDate(event.target.value);
                    setConfirmed(false);
                  }}/>
              </label>

              {depositDate(date) &&
                <p>
                  <strong>Revised deposit collection date:</strong>
                  {' '}{displayDate(depositDate(date))}
                </p>}

              <h3>Assign Technicians</h3>

              {selected.available_technicians.map(technician =>
                <label key={technician.id}
                  style={{
                    display:'flex',
                    alignItems:'center',
                    gap:10,
                    margin:'8px 0',
                  }}>

                  <input type="checkbox"
                    style={{width:'auto',margin:0}}
                    checked={technicians.includes(technician.id)}
                    onChange={() => toggle(technician.id)}/>

                  {technicianName(technician)}

                </label>
              )}

              <label>
                Reason for revising appointment
                <textarea
                  value={reason}
                  maxLength={2000}
                  rows={3}
                  onChange={event => {
                    setReason(event.target.value);
                    setConfirmed(false);
                  }}/>
              </label>

              <label style={{
                display:'flex',
                alignItems:'flex-start',
                gap:10,
                margin:'12px 0',
              }}>

                <input type="checkbox"
                  style={{width:'auto'}}
                  checked={confirmed}
                  onChange={event =>
                    setConfirmed(event.target.checked)
                  }/>

                I confirm equipment and Technician availability
                and this fictional appointment revision.

              </label>

              <button type="button"
                disabled={!canSubmit}
                onClick={() => void save()}>
                {busy
                  ? 'Checking requirements and saving...'
                  : 'Save revised appointment'}
              </button>

              <p className="muted">
                The original appointment is preserved.
                The server independently checks all current
                scheduling and payment requirements.
              </p>

            </fieldset>}

        <button type="button"
          className="quiet"
          disabled={busy}
          onClick={() => {
            setSelected(null);
            setConfirmed(false);
          }}>
          Close appointment review
        </button>

      </section>}

  </div>;
}
