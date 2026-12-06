import { useEffect, useRef, useState } from 'react';
import type { TechnicianApi6475 } from './TechnicianJobs6475';

type Package = {
  classification: string;
  project_id: string;
  msr_id: string;
  certificate_id: string;
  certificate_digest: string;
  package_digest: string;
  package_retained: boolean;
  recipient: {
    name: string;
    email: string;
    operational_customer_authority: boolean;
  };
  sending_authorized: boolean;
  completion_authorized: boolean;
  financial_posting_authorized: boolean;
  automatic_retry_allowed: boolean;
};

type Transaction = {
  project_id: string;
  msr_id: string;
  certificate_id: string;
  certificate_digest: string;
  package_digest: string;
  binding_digest: string;
  status: string;
  send_available: boolean;
  reservation_available: boolean;
  reservation_id: string | null;
  envelope_id: string | null;
  completed_read: {
    project_id: string;
    envelope_id: string;
    read_available: boolean;
    signed_documents_retained: boolean;
    provider_status_verified: boolean;
    provider_status: string | null;
    record_id: string | null;
    read_only: boolean;
    sending_authorized: boolean;
    completion_authorized: boolean;
    financial_posting_authorized: boolean;
  } | null;
  sending_authorized: boolean;
  completion_authorized: boolean;
  financial_posting_authorized: boolean;
  automatic_retry_allowed: boolean;
};

const digest = (value: unknown) =>
  typeof value === 'string' && /^[a-f0-9]{64}$/i.test(value);

function requireValue(condition: unknown, message: string) {
  if (!condition) throw new Error(message);
}

function verifyPackage(
  value: Package,
  projectId: string,
  certificateId: string,
  certificateDigest: string
) {
  requireValue(
    value.classification === 'FICTIONAL_ACCEPTANCE_ONLY' &&
    value.project_id === projectId &&
    Boolean(value.msr_id) &&
    value.certificate_id === certificateId &&
    value.certificate_digest === certificateDigest &&
    digest(value.package_digest) &&
    typeof value.package_retained === 'boolean' &&
    value.recipient?.email === 'doug@sighthill.net' &&
    value.recipient?.operational_customer_authority === false &&
    value.sending_authorized === false &&
    value.completion_authorized === false &&
    value.financial_posting_authorized === false &&
    value.automatic_retry_allowed === false,
    'Signing package identity requires review.'
  );
}

function verifyTransaction(value: Transaction, pkg: Package) {
  requireValue(
    value.project_id === pkg.project_id &&
    value.msr_id === pkg.msr_id &&
    value.certificate_id === pkg.certificate_id &&
    value.certificate_digest === pkg.certificate_digest &&
    value.package_digest === pkg.package_digest &&
    digest(value.binding_digest) &&
    value.sending_authorized === false &&
    value.completion_authorized === false &&
    value.financial_posting_authorized === false &&
    value.automatic_retry_allowed === false,
    'Certificate transaction identity requires review.'
  );

  const read = value.completed_read;

  switch (value.status) {
    case 'RESERVATION_REQUIRED':
      requireValue(
        value.reservation_available === true &&
        value.reservation_id === null &&
        value.send_available === false &&
        value.envelope_id === null && read === null,
        'Reservation status requires review.'
      );
      break;

    case 'RESERVED_NOT_TRANSMITTED':
      requireValue(
        Boolean(value.reservation_id) &&
        value.reservation_available === false &&
        typeof value.send_available === 'boolean' &&
        value.envelope_id === null && read === null,
        'Reserved transaction requires review.'
      );
      break;

    case 'SEND_OUTCOME_UNKNOWN':
    case 'EXISTING_TRANSACTION_REQUIRES_RECONCILIATION':
      requireValue(
        value.send_available === false &&
        value.reservation_available === false &&
        read === null,
        'Uncertain transaction requires reconciliation.'
      );
      break;

    case 'ENVELOPE_ID_RETAINED':
    case 'SANDBOX_COMPLETED_EVIDENCE_RETAINED':
      requireValue(
        value.send_available === false &&
        value.reservation_available === false &&
        Boolean(value.reservation_id) &&
        Boolean(value.envelope_id) &&
        read !== null &&
        read.project_id === value.project_id &&
        read.envelope_id === value.envelope_id &&
        read.read_only === true &&
        read.sending_authorized === false &&
        read.completion_authorized === false &&
        read.financial_posting_authorized === false,
        'Retained transmission identity requires review.'
      );
      if (value.status === 'SANDBOX_COMPLETED_EVIDENCE_RETAINED') {
        requireValue(
          read?.signed_documents_retained === true &&
          read.provider_status_verified === true &&
          read.provider_status === 'completed' &&
          read.read_available === false &&
          Boolean(read.record_id),
          'Completed Certificate evidence requires review.'
        );
      } else {
        requireValue(
          read?.signed_documents_retained === false &&
          read.provider_status_verified === false &&
          typeof read.read_available === 'boolean',
          'Existing envelope status requires review.'
        );
      }
      break;

    default:
      throw new Error('Unknown Certificate transaction status.');
  }
}

function secureDestination(
  value: {
    operation: string;
    authorization_url: string;
    sending_authorized: boolean;
    completion_authorized: boolean;
    financial_posting_authorized: boolean;
    read_only?: boolean;
  },
  operation: string,
  readOnly: boolean
) {
  const destination = new URL(value.authorization_url);

  requireValue(
    value.operation === operation &&
    value.sending_authorized === false &&
    value.completion_authorized === false &&
    value.financial_posting_authorized === false &&
    (!readOnly || value.read_only === true) &&
    destination.origin === 'https://account-d.docusign.com' &&
    destination.pathname === '/oauth/auth' &&
    !destination.username &&
    !destination.password &&
    !destination.hash &&
    destination.searchParams.get('response_type') === 'code' &&
    Boolean(destination.searchParams.get('state')),
    'Secure sandbox authorization could not be verified.'
  );

  return destination.toString();
}

function taskHeading(pkg: Package, state: Transaction | null) {
  if (!pkg.package_retained) {
    return 'COMPLETION CERTIFICATE SIGNING PREPARATION REQUIRED';
  }

  switch (state?.status) {
    case 'SANDBOX_COMPLETED_EVIDENCE_RETAINED':
      return 'COMPLETION CERTIFICATE - SIGNED DOCUMENTS RETAINED';
    case 'ENVELOPE_ID_RETAINED':
      return 'COMPLETION CERTIFICATE - AWAITING CUSTOMER SIGNATURE';
    case 'RESERVATION_REQUIRED':
      return 'COMPLETION CERTIFICATE - TRANSACTION RESERVATION REQUIRED';
    case 'RESERVED_NOT_TRANSMITTED':
      return 'COMPLETION CERTIFICATE - READY TO SEND';
    default:
      return 'COMPLETION CERTIFICATE - TRANSMISSION REVIEW REQUIRED';
  }
}

export function SharedCertificateSigning6745({
  api,
  projectId,
  certificateId,
  certificateDigest,
  onHeading,
}: {
  api: TechnicianApi6475;
  projectId: string;
  certificateId: string;
  certificateDigest: string;
  onHeading?: (heading: string) => void;
}) {
  const [pkg, setPackage] = useState<Package | null>(null);
  const [state, setState] = useState<Transaction | null>(null);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [confirmed, setConfirmed] = useState(false);
  const [uncertain, setUncertain] = useState(false);
  const [error, setError] = useState('');
  const [revision, setRevision] = useState(0);

  const locked = useRef(false);
  const confirmationRef = useRef<HTMLInputElement>(null);
  const base = 'shared-certificate/' + encodeURIComponent(projectId) + '/';

  useEffect(() => {
    let active = true;

    setLoading(true);
    setPackage(null);
    setState(null);
    setConfirmed(false);
    setError('');
    setUncertain(false);

    onHeading?.('COMPLETION CERTIFICATE - CHECKING REQUIREMENTS');

    void (async () => {
      try {
        const value = await api<Package>(base + 'signing/');

        verifyPackage(
          value, projectId, certificateId, certificateDigest
        );

        let transaction: Transaction | null = null;

        if (value.package_retained) {
          transaction = await api<Transaction>(base + 'transaction/');
          verifyTransaction(transaction, value);
        }

        if (!active) return;

        setPackage(value);
        setState(transaction);
        onHeading?.(taskHeading(value, transaction));

      } catch (err) {
        if (!active) return;

        setError((err as Error).message);
        onHeading?.(
          'COMPLETION CERTIFICATE - TRANSMISSION REVIEW REQUIRED'
        );
      } finally {
        if (active) setLoading(false);
      }
    })();

    return () => { active = false; };
  }, [api, base, projectId, certificateId, certificateDigest,
      revision, onHeading]);

  const action =
    !pkg ? null :
    !pkg.package_retained ? 'prepare' :
    state?.status === 'RESERVATION_REQUIRED' &&
      state.reservation_available ? 'reserve' :
    state?.status === 'RESERVED_NOT_TRANSMITTED' &&
      state.send_available ? 'send' :
    state?.status === 'ENVELOPE_ID_RETAINED' &&
      state.completed_read?.read_available ? 'read' :
    null;

  async function advance() {
    if (!pkg || !action || busy || loading ||
        uncertain || locked.current) return;

    if (!confirmed) {
      setError('Complete the required confirmation before continuing.');
      confirmationRef.current?.focus();
      return;
    }

    locked.current = true;
    setBusy(true);
    setError('');

    try {
      if (action === 'prepare') {
        const saved = await api<Package>(
          base + 'signing/', 'POST', {
            certificate_id: certificateId,
            certificate_digest: certificateDigest,
            package_digest: pkg.package_digest,
            fictional_confirmation: true,
          }
        );

        verifyPackage(
          saved, projectId, certificateId, certificateDigest
        );

        requireValue(
          saved.package_retained === true &&
          saved.package_digest === pkg.package_digest &&
          saved.msr_id === pkg.msr_id,
          'Signing preparation could not be confirmed.'
        );

      } else if (action === 'reserve' && state) {
        const saved = await api<{
          project_id: string;
          msr_id: string;
          binding_digest: string;
          status: string;
          reservation_id: string;
          sending_authorized: boolean;
          completion_authorized: boolean;
        }>(base + 'reservation/', 'POST', {
          binding_digest: state.binding_digest,
          fictional_confirmation: true,
        });

        requireValue(
          saved.project_id === projectId &&
          saved.msr_id === pkg.msr_id &&
          saved.binding_digest === state.binding_digest &&
          saved.status === 'RESERVED_NOT_TRANSMITTED' &&
          Boolean(saved.reservation_id) &&
          saved.sending_authorized === false &&
          saved.completion_authorized === false,
          'Transaction reservation could not be confirmed.'
        );

      } else if (action === 'send' && state) {
        const result = await api<Parameters<typeof secureDestination>[0]>(
          base + 'send/', 'POST', {
            binding_digest: state.binding_digest,
            fictional_send_confirmation: true,
          }
        );

        window.location.assign(secureDestination(
          result, 'SANDBOX_SHARED_CERTIFICATE_SEND_6734', false
        ));

        return;

      } else if (action === 'read' && state?.envelope_id) {
        const result = await api<Parameters<typeof secureDestination>[0]>(
          base + 'read/', 'POST', {
            envelope_id: state.envelope_id,
            confirmed: true,
          }
        );

        window.location.assign(secureDestination(
          result, 'SANDBOX_SHARED_CERTIFICATE_READ_6738', true
        ));

        return;

      } else {
        throw new Error('The current Certificate action is unavailable.');
      }

      setRevision(value => value + 1);

    } catch (err) {
      setUncertain(true);
      setError(
        'The action was not confirmed. Refresh the retained status ' +
        'before continuing. ' + (err as Error).message
      );
      onHeading?.(
        'COMPLETION CERTIFICATE - TRANSMISSION REVIEW REQUIRED'
      );
    } finally {
      setConfirmed(false);
      locked.current = false;
      setBusy(false);
    }
  }

  const labels = {
    prepare: 'Prepare Completion Certificate signing',
    reserve: 'Reserve Certificate transaction',
    send: 'Send Completion Certificate',
    read: 'Retrieve signed documents',
  };

  return <section style={{
    marginTop: 16,
    paddingTop: 16,
    borderTop: '1px solid #829DAA',
  }}>
    <h3>Completion Certificate signing</h3>

    {loading && <p role="status">Checking Certificate status...</p>}

    {pkg && <>
      <p><strong>Customer:</strong> {pkg.recipient.name}</p>
      <p><strong>Sandbox test email:</strong> {pkg.recipient.email}</p>

      {pkg.package_retained && <p style={{ color: '#087F75' }}>
        Signing preparation saved.
      </p>}

      {state?.status === 'RESERVED_NOT_TRANSMITTED' && <p>
        The protected transaction is reserved.
        No signing invitation has been confirmed.
      </p>}

      {state?.status === 'RESERVED_NOT_TRANSMITTED' &&
        !state.send_available && <p role="status">
          Sandbox transmission is unavailable.
          Contact the authorized administrator.
        </p>}

      {state?.status === 'ENVELOPE_ID_RETAINED' &&
        <div style={{
          background: '#829DAA',
          color: '#142B3B',
          padding: 14,
          borderRadius: 6,
        }}>
          <strong>Awaiting Others</strong>
          <p>The existing sandbox envelope is recorded.
            Retrieve the signed documents after customer signing.
            Do not send another invitation.</p>
          {!state.completed_read?.read_available && <p>
            Sandbox retrieval is currently unavailable.
          </p>}
        </div>}

      {state?.status === 'SANDBOX_COMPLETED_EVIDENCE_RETAINED' &&
        <div style={{
          background: '#EAF4EF',
          color: '#087F75',
          padding: 14,
          borderRadius: 6,
        }}>
          <strong>Completed - Customer signature evidence retained</strong>
          <p>Management can review the retained signed documents
            in Project Completion Review.</p>
          <p>Payment and administrative project completion remain separate.</p>
        </div>}

      {state && [
        'SEND_OUTCOME_UNKNOWN',
        'EXISTING_TRANSACTION_REQUIRES_RECONCILIATION',
      ].includes(state.status) &&
        <div role="alert" style={{
          background: '#FFF3D6',
          padding: 14,
          border: '2px solid #B77920',
          borderRadius: 6,
        }}>
          <strong>Action Required - Transmission reconciliation</strong>
          <p>Management must review the existing transaction.
            Do not send another Certificate.</p>
        </div>}

      {action && <fieldset disabled={busy || loading || uncertain}
        style={{ border: 0, padding: 0, marginTop: 16 }}>

        <label style={{
          display: 'flex',
          alignItems: 'flex-start',
          gap: 10,
        }}>
          <input
            ref={confirmationRef}
            type="checkbox"
            checked={confirmed}
            onChange={event => {
              setConfirmed(event.target.checked);
              setError('');
            }}
          />
          <span>
            {action === 'read'
              ? 'I confirm retrieval of the existing sandbox Certificate.'
              : action === 'send'
                ? 'I authorize sending the reviewed fictional Certificate to the designated sandbox test email.'
                : 'I confirm this fictional Certificate preparation action.'}
            {' *'}
          </span>
        </label>

        <button type="button" style={{ marginTop: 12 }}
          onClick={() => void advance()}>
          {busy ? 'Processing...' : labels[action]}
        </button>
      </fieldset>}

      <p className="muted">
        Fictional development acceptance only.
        Operational signature and financial authority remain blocked.
      </p>
    </>}

    {error && <p role="alert" className="error">{error}</p>}

    <button type="button" className="quiet"
      disabled={busy || loading}
      onClick={() => setRevision(value => value + 1)}>
      Refresh signing status
    </button>
  </section>;
}
