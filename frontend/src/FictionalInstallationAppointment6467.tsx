import { useEffect, useRef, useState } from 'react';

type Api = <T,>(
  path: string,
  method?: string,
  data?: unknown
) => Promise<T>;

type Technician = {
  id: string;
  name: string;
};

type Appointment = {
  id: string;
  scheduled_date: string;
  technician_ids: string[];
  technicians: Technician[];
  installation_manager_id: string;
  classification: string;
  operational_schedule_created: boolean;
  installation_authorized: boolean;
};

type State = {
  classification: string;
  fictional_acceptance_only: boolean;
  readiness: {
    project_id: string;
    project_code: string;
    installation_manager_id: string;
    evidence_digest: string;
    earliest_fictional_installation_date: string;
    payment_ready: boolean;
    fictional_scheduling_candidate: boolean;
  };
  scheduling_payment: {
    scheduling_available: boolean;
    payment_ready: boolean;
    payment_explanation: string;
    installation_authorized: false;
  };
  appointment: Appointment | null;
  available_technicians: Technician[];
  appointment_creation_available: boolean;
  operational_schedule_created: boolean;
  operational_technicians_assigned: boolean;
  installation_authorized: boolean;
  installation_started: boolean;
};

export const FICTIONAL_PROJECT_6467 =
  '1a7a89c6-213d-459c-b45a-7d1bc5a34586';

function validState(value: State, projectId: string) {
  return (
    value.classification === 'FICTIONAL_ACCEPTANCE_ONLY' &&
    value.fictional_acceptance_only === true &&
    value.readiness?.project_id === projectId &&
    value.operational_schedule_created === false &&
    value.operational_technicians_assigned === false &&
    value.installation_authorized === false &&
    value.installation_started === false &&
    value.scheduling_payment != null &&
    value.scheduling_payment.installation_authorized === false &&
    typeof value.scheduling_payment.payment_ready === 'boolean' &&
    typeof value.scheduling_payment.scheduling_available === 'boolean' &&
    typeof value.scheduling_payment.payment_explanation === 'string' &&
    value.scheduling_payment.payment_ready ===
      value.readiness.payment_ready &&
    Array.isArray(value.available_technicians) &&
    typeof value.readiness.evidence_digest === 'string' &&
    value.readiness.evidence_digest.length === 64 &&
    (
      value.appointment === null ||
      (
        value.appointment.classification ===
          'FICTIONAL_ACCEPTANCE_ONLY' &&
        value.appointment.operational_schedule_created === false &&
        value.appointment.installation_authorized === false &&
        Array.isArray(value.appointment.technicians)
      )
    )
  );
}

function displayDate(value: string) {
  return new Date(value + 'T12:00:00').toLocaleDateString(
    'en-US',
    { month: 'long', day: 'numeric', year: 'numeric' }
  );
}

export function FictionalInstallationAppointment6467({
  api,
  actorId,
  projectId,
}: {
  api: Api;
  actorId: string;
  projectId: string;
}) {
  const [state, setState] = useState<State | null>(null);
  const [date, setDate] = useState('');
  const [selected, setSelected] = useState<string[]>([]);
  const [confirmed, setConfirmed] = useState(false);
  const [busy, setBusy] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [success, setSuccess] = useState('');
  const [revision, setRevision] = useState(0);
  const [uncertain, setUncertain] = useState(false);
  const locked = useRef(false);

  const endpoint =
    'fictional-installation-appointment/' +
    encodeURIComponent(projectId) + '/';

  useEffect(() => {
    let active = true;

    setLoading(true);
    setError('');
    setState(null);

    void api<State>(endpoint).then(value => {
      if (!active) return;

      if (!validState(value, projectId)) {
        throw new Error(
          'The fictional appointment information could not be verified.'
        );
      }

      setState(value);
      setUncertain(false);

      setDate(current => current ||
        value.readiness.earliest_fictional_installation_date
      );

    }).catch(err => {
      if (active) setError((err as Error).message);

    }).finally(() => {
      if (active) setLoading(false);
    });

    return () => { active = false; };

  }, [api, endpoint, projectId, revision]);

  async function save() {
    if (locked.current || busy || uncertain || loading || !state) {
      return;
    }

    setError('');
    setSuccess('');

    if (
      !state.appointment_creation_available ||
      state.readiness.installation_manager_id !== actorId
    ) {
      setError('The appointment is not available for recording.');
      return;
    }

    const missing: string[] = [];

    if (!date ||
        date < state.readiness.earliest_fictional_installation_date) {
      missing.push('Choose an eligible installation date.');
    }

    if (
      selected.length === 0 ||
      selected.length > 25 ||
      !selected.every(id =>
        state.available_technicians.some(item => item.id === id)
      )
    ) {
      missing.push('Select at least one available technician.');
    }

    if (!confirmed) {
      missing.push('Confirm that this is a fictional appointment.');
    }

    if (missing.length) {
      setError(missing.join(' '));
      return;
    }

    locked.current = true;
    setBusy(true);

    try {
      const saved = await api<State>(
        endpoint,
        'POST',
        {
          scheduled_date: date,
          technician_ids: selected,
          readiness_digest: state.readiness.evidence_digest,
          confirmed: true,
        }
      );

      if (
        !validState(saved, projectId) ||
        !saved.appointment ||
        saved.appointment.scheduled_date !== date ||
        saved.appointment.installation_manager_id !== actorId ||
        saved.appointment.technician_ids.length !== selected.length ||
        !selected.every(id =>
          saved.appointment?.technician_ids.includes(id)
        )
      ) {
        throw new Error(
          'The saved appointment could not be independently confirmed.'
        );
      }

      setState(saved);
      setSelected([]);
      setConfirmed(false);

      setSuccess(
        'Fictional appointment and technician selection saved.'
      );

    } catch (err) {

      setUncertain(true);
      setError(
        'The appointment save was not confirmed. ' +
        'Refresh the appointment before trying again. ' +
        (err as Error).message
      );

    } finally {

      locked.current = false;
      setBusy(false);
    }
  }

  return <div
    style={{
      border: '1px solid #C39A58',
      borderRadius: '7px',
      padding: '18px',
      margin: '16px 0',
    }}>

    <h3>Fictional installation appointment</h3>

    <p>
      Development acceptance only. This appointment does not
      authorize actual installation.
    </p>

    <button
      type="button"
      className="quiet"
      disabled={busy || loading}
      onClick={() => setRevision(value => value + 1)}>
      Refresh appointment
    </button>

    {loading && <p role="status">
      Checking fictional installation requirements...
    </p>}

    {state && <>

      <p>
        <strong>Earliest fictional installation date: </strong>
        {displayDate(
          state.readiness.earliest_fictional_installation_date
        )}
      </p>

      <p>
        <strong>Deposit requirement: </strong>
        {state.readiness.payment_ready ? 'Satisfied' : 'Outstanding'}
      </p>

      {!state.readiness.payment_ready &&
        <p role="status">
          {state.scheduling_payment.payment_explanation}
        </p>}

      {state.appointment ? <div
        style={{
          background: '#EDF6F3',
          borderRadius: '6px',
          color: '#142B3B',
          padding: '16px',
        }}>

        <h4>Fictional appointment saved</h4>

        <p>
          <strong>
            {displayDate(state.appointment.scheduled_date)}
          </strong>
        </p>

        <strong>Selected technicians</strong>

        {state.appointment.technicians.map(item =>
          <p key={item.id}>{item.name}</p>
        )}

        <p>
          This test appointment is not an operational schedule
          or authorization to begin installation.
        </p>

      </div> : state.appointment_creation_available ?

        <fieldset disabled={busy || uncertain || loading}
          style={{ border: 0, padding: 0, margin: 0 }}>

          <p>
            <label>
              Installation date *
              <input
                type="date"
                value={date}
                min={
                  state.readiness.earliest_fictional_installation_date
                }
                onChange={event => {
                  setDate(event.target.value);
                  setError('');
                }}
              />
            </label>
          </p>

          <strong>Select technicians *</strong>

          {state.available_technicians.map(item =>
            <p key={item.id}>
              <label>
                <input
                  type="checkbox"
                  checked={selected.includes(item.id)}
                  onChange={() => {
                    setSelected(current =>
                      current.includes(item.id)
                        ? current.filter(id => id !== item.id)
                        : [...current, item.id]
                    );
                    setError('');
                  }}
                />
                {' '}{item.name}
              </label>
            </p>
          )}

          <p className="muted">
            Confirm technician availability before saving.
          </p>

          <p>
            <label>
              <input
                type="checkbox"
                checked={confirmed}
                onChange={event =>
                  setConfirmed(event.target.checked)
                }
              />
              {' '}I confirm that this is a fictional appointment only.
            </label>
          </p>

          <button
            type="button"
            onClick={() => void save()}>
            {busy ? 'Saving...' :
              'Save fictional appointment and technicians'}
          </button>

        </fieldset> :

        <p role="status">
          Fictional appointment recording is unavailable.
          Review the outstanding requirements.
        </p>
      }

    </>}

    {error && <p role="alert" className="error">
      {error}
    </p>}

    {success && <p role="status" style={{ color: '#087F75' }}>
      {success}
    </p>}

  </div>;
}
