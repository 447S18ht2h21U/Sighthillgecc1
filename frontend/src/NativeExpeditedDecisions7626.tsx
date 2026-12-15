import {useEffect, useState} from 'react';

type Api = (
  path: string,
  method?: string,
  data?: any
) => Promise<any>;

type Decision = {
  status: 'PENDING' | 'APPROVED' | 'DISAPPROVED';
  decision_id: string | null;
  employee_id?: string;
  decided_at?: string;
  reason?: string;
  employee_initials?: string;
};

type RequestState = {
  project_id: string;
  project_code?: string;
  customer_name?: string;
  location?: string;
  binding_digest: string;
  binding: {
    proposed_installation_date: string;
  };
  status: string;
  installation_manager: Decision;
  comptroller: Decision;
  employee_decision_required: boolean;
  reviewed_pdf_available?: boolean;
  both_independent_decisions_approved: boolean;
  required_decisions_approved: boolean;
  comptroller_decision_required: boolean;
  expedited_request_disapproved: boolean;
  installation_authorized: boolean;
  expedited_authorized: boolean;
  production_authorized: boolean;
};

type Inventory = {
  action_required: RequestState[];
  completed: RequestState[];
  unavailable_projects: number;
};

const endpoint = 'native-expedited-decisions/';

function decisionLabel(value: Decision) {
  if(value.status === 'APPROVED') return 'Approved';
  if(value.status === 'DISAPPROVED') return 'Disapproved';
  return 'Awaiting decision';
}

function requestLabel(value: RequestState) {
  if(value.expedited_request_disapproved) {
    return 'Expedited request disapproved';
  }

  if(value.required_decisions_approved) {
    return value.comptroller_decision_required
      ? 'Both decisions approved' : 'Installation Manager approved';
  }

  return value.comptroller_decision_required
    ? 'Awaiting independent decisions' : 'Awaiting Installation Manager decision';
}

function displayDate(value: string) {
  const parts = value.split('-');

  if(parts.length !== 3) return value;

  return `${parts[1]}/${parts[2]}/${parts[0]}`;
}

export function NativeExpeditedDecisions7626({
  api,
  actorRole,
  embedded = false,
  onSchedule,
}: {
  api: Api;
  actorRole: string;
  embedded?: boolean;
  onSchedule?: (projectId: string, schedulingAvailable?: boolean) => void;
}) {

  const [inventory,setInventory] =
    useState<Inventory|null>(null);

  const [selected,setSelected] =
    useState<RequestState|null>(null);

  const [identity,setIdentity] =
    useState<RequestState|null>(null);

  const [choice,setChoice] =
    useState<'APPROVED'|'DISAPPROVED'|''>('');

  const [reason,setReason] = useState('');
  const [initials,setInitials] = useState('');
  const [reviewed,setReviewed] = useState(false);
  const [consent,setConsent] = useState(false);
  const [opened,setOpened] = useState(false);

  const [loading,setLoading] = useState(true);
  const [busy,setBusy] = useState(false);
  const [openingProject,setOpeningProject] =
    useState('');
  const [error,setError] = useState('');
  const [message,setMessage] = useState('');
  const [revision,setRevision] = useState(0);

  const authorized =
    actorRole === 'INSTALLATION_MANAGER' ||
    actorRole === 'COMPTROLLER';

  useEffect(()=>{

    if(!authorized) return;

    let active = true;

    setLoading(true);
    setError('');

    void api(endpoint,'GET').then(result=>{

      if(!active) return;

      if(
        !Array.isArray(result.action_required) ||
        !Array.isArray(result.completed) ||
        result.installation_authorized !== false
      ) {
        throw new Error(
          'Expedited request information could not be verified.'
        );
      }

      setInventory(result);

    }).catch(failure=>{

      if(active) {
        setError(
          failure instanceof Error
            ? failure.message
            : 'Could not load expedited service requests.'
        );
      }

    }).finally(()=>{

      if(active) setLoading(false);

    });

    return ()=>{active=false;};

  },[api,authorized,revision]);

  function resetSelection(){

    setSelected(null);
    setIdentity(null);
    setChoice('');
    setReason('');
    setInitials('');
    setReviewed(false);
    setConsent(false);
    setOpened(false);
    setMessage('');
    setError('');
  }

  async function openRequest(row:RequestState){

    if(busy) return;

    setOpeningProject(row.project_id);
    setBusy(true);
    setError('');
    setMessage('');

    setChoice('');
    setReason('');
    setInitials('');
    setReviewed(false);
    setConsent(false);
    setOpened(false);

    try {

      const result = await api(
        endpoint+encodeURIComponent(row.project_id)+'/',
        'GET'
      );

      if(
        result.project_id !== row.project_id ||
        result.installation_authorized !== false ||
        result.expedited_authorized !== false
      ) {

        throw new Error(
          'The expedited request requires reconciliation.'
        );
      }

      setIdentity(row);
      setSelected(result);

    } catch(failure){

      setError(
        failure instanceof Error
          ? failure.message
          : 'Could not open the expedited request.'
      );

    } finally {

      setOpeningProject('');
      setBusy(false);
    }
  }

  const validInitials =
    /^[A-Za-z]{1,8}$/.test(initials.trim());

  const canSubmit = Boolean(
    selected &&
    selected.employee_decision_required &&
    choice &&
    opened &&
    reviewed &&
    validInitials &&
    consent &&
    (choice !== 'DISAPPROVED' || reason.trim()) &&
    !busy
  );

  async function submitDecision(){

    if(!selected || !canSubmit) return;

    setBusy(true);
    setError('');
    setMessage('');

    try {

      const result = await api(
        endpoint+
          encodeURIComponent(selected.project_id)+'/',
        'POST',
        {
          binding_digest:selected.binding_digest,
          decision:choice,
          document_reviewed:true,
          reason:reason.trim(),
          employee_initials:initials.trim().toUpperCase(),
          initials_confirmed:true,
        }
      );

      if(
        result.project_id !== selected.project_id ||
        result.employee_decision_required !== false ||
        result.installation_authorized !== false ||
        result.expedited_authorized !== false
      ) {

        throw new Error(
          'Decision response requires reconciliation.'
        );
      }

      setSelected(result);

      setMessage(
        'Your expedited service decision has been recorded.'
      );

      setRevision(value=>value+1);

    } catch(failure){

      setError(
        failure instanceof Error
          ? failure.message
          : 'Could not record your decision. Refresh before retrying.'
      );

    } finally {

      setBusy(false);
    }
  }

  if(!authorized) return null;

  if(
    !loading &&
    !error &&
    !selected &&
    inventory &&
    inventory.action_required.length === 0 &&
    inventory.completed.length === 0
  ) return null;

  return (
    <section
      className={embedded ? undefined : "sales-home-5960b"}
      aria-label="Expedited service decisions">

      <h3>Expedited installation requests</h3>

      {openingProject&&
        <p role="status" aria-live="polite">
          Checking the selected customer's request and retained
          commercial evidence.
        </p>}

      {loading&&<p>Loading expedited service requests...</p>}

      {error&&
        <div className="error" role="alert">{error}</div>
      }

      {message&&
        <p role="status">{message}</p>
      }

      {!selected&&inventory&&<>

        {inventory.action_required.length>0&&<>

          {!embedded&&<h4>Action Required</h4>}

          {inventory.action_required.map(row=>
            <div className="document-row" key={row.project_id}>

              <div>
                <strong>{row.project_code}</strong>
                <span>{row.customer_name}</span>
                <span>
                  Requested installation date:{' '}
                  {displayDate(
                    row.binding.proposed_installation_date
                  )}
                </span>
              </div>

              <button
                type="button"
                disabled={busy}
                onClick={()=>void openRequest(row)}>
                {openingProject===row.project_id
                  ? 'Opening request...'
                  : 'Review expedited request'}
              </button>

            </div>
          )}

        </>}

        {inventory.completed.length>0&&<details>

          <summary>Completed decisions</summary>

          {inventory.completed.map(row=>
            <div className="document-row" key={row.project_id}>

              <div>
                <strong>{row.project_code}</strong>
                <span>{row.customer_name}</span>
                <span>{requestLabel(row)}</span>
              </div>

              <button
                type="button"
                className="quiet"
                disabled={busy}
                onClick={()=>void openRequest(row)}>
                {openingProject===row.project_id
                  ? 'Opening decision...'
                  : 'View decision'}
              </button>

            </div>
          )}

        </details>}

      </>}

      {selected&&<>

        <h3>{identity?.customer_name || 'Expedited request'}</h3>

        <p>
          <strong>Project:</strong> {identity?.project_code}
        </p>

        <p>
          <strong>Requested installation date:</strong>{' '}
          {displayDate(
            selected.binding.proposed_installation_date
          )}
        </p>

        <p>
          <strong>Installation Manager:</strong>{' '}
          {decisionLabel(selected.installation_manager)}
        </p>

        <p>
          <strong>Comptroller:</strong>{' '}
          {selected.comptroller_decision_required
            ? decisionLabel(selected.comptroller) : 'Not required for this expedited request'}
        </p>

        <p role="status">{requestLabel(selected)}</p>

        <p>
          <a
            href={
              '/api/'+endpoint+
              encodeURIComponent(selected.project_id)+
              '/signed-request/'
            }
            target="_blank"
            rel="noopener noreferrer"
            onClick={()=>setOpened(true)}>
            Open customer-signed Request for Expedited Service
          </a>
        </p>

        {selected.reviewed_pdf_available&&
          <p>
            <a
              href={
                '/api/'+endpoint+
                encodeURIComponent(selected.project_id)+
                '/reviewed-request/'
              }
              target="_blank"
              rel="noopener noreferrer">
              Open management-reviewed Request for Expedited Service
            </a>
          </p>
        }

        {actorRole==='INSTALLATION_MANAGER' && onSchedule &&
          selected.comptroller_decision_required===false &&
          selected.required_decisions_approved===true &&
          selected.reviewed_pdf_available===true &&
          !selected.expedited_request_disapproved &&
          <button type="button" disabled={busy}
            onClick={()=>onSchedule(selected.project_id,true)}>
            Continue to scheduling
          </button>}

        {selected.employee_decision_required&&<>

          <fieldset disabled={busy}>

            <legend>Record your decision</legend>

            <label>
              <input
                type="checkbox"
                checked={reviewed}
                disabled={!opened||busy}
                onChange={event=>
                  setReviewed(event.target.checked)
                }
              />
              {' '}I have reviewed the customer-signed request.
            </label>

            <div style={{
              display:'flex',
              flexWrap:'wrap',
              gap:24,
              margin:'16px 0'
            }}>
              <label style={{
                display:'inline-flex',
                alignItems:'center',
                gap:8
              }}>
                <input
                  type="radio"
                  style={{width:'auto',margin:0}}
                  name="expedited-decision-7626"
                  checked={choice==='APPROVED'}
                  onChange={()=>setChoice('APPROVED')}
                />
                Approved
              </label>
              <label style={{
                display:'inline-flex',
                alignItems:'center',
                gap:8
              }}>
                <input
                  type="radio"
                  style={{width:'auto',margin:0}}
                  name="expedited-decision-7626"
                  checked={choice==='DISAPPROVED'}
                  onChange={()=>setChoice('DISAPPROVED')}
                />
                Disapproved
              </label>
            </div>

            <label>
              {choice==='DISAPPROVED'
                ? 'Reason for disapproval (required)'
                : 'Decision notes (optional)'}
              <textarea
                value={reason}
                maxLength={2000}
                onChange={event=>setReason(event.target.value)}
              />
            </label>

            <label>
              Your initials
              <input
                type="text"
                value={initials}
                maxLength={8}
                autoComplete="off"
                onChange={event=>
                  setInitials(event.target.value)
                }
              />
            </label>

            <label>
              <input
                type="checkbox"
                checked={consent}
                onChange={event=>
                  setConsent(event.target.checked)
                }
              />
              {' '}I confirm these are my initials and this is my decision.
            </label>

          </fieldset>

          <p>
            Approval does not authorize installation.
            Installation requirements must still be satisfied.
          </p>

          <button
            type="button"
            disabled={!canSubmit}
            onClick={()=>void submitDecision()}>
            {busy ? 'Recording decision...' : 'Record decision'}
          </button>

        </>}

        <button
          type="button"
          className="quiet"
          disabled={busy}
          onClick={resetSelection}>
          Back to expedited requests
        </button>

      </>}

      <button
        type="button"
        className="quiet"
        disabled={busy||loading}
        onClick={()=>{
          resetSelection();
          setRevision(value=>value+1);
        }}>
        Refresh expedited requests
      </button>

    </section>
  );
}
