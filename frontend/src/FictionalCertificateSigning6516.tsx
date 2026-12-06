import { FictionalCertificateSend6535 } from './FictionalCertificateSend6535';
import { FictionalCertificateLayout6528 } from './FictionalCertificateLayout6528';
import { useEffect, useRef, useState } from 'react';
import type { TechnicianApi6475 } from './TechnicianJobs6475';

type Workspace = {
  classification: string;
  project_id: string;
  certificate_id: string;
  certificate_digest: string;
  recipient: string;
  package_digest: string | null;
  binding_digest: string | null;
  package_retained: boolean;
  reservation_retained: boolean;
  prepare_available: boolean;
  connect_available: boolean;
  envelope_id: string | null;
  status: string;
  signed_documents_retained?: boolean;
  provider_status_verified?: boolean;
  provider_metadata_verified?: boolean;
  provider_status?: string;
  record_id?: string;
  read_only?: boolean;
  financial_posting_authorized?: boolean;
  blockers: string[];
  sending_authorized: boolean;
  completion_authorized: boolean;
  automatic_retry_allowed: boolean;
};

type DraftStatus = {
  classification: string;
  project_id: string;
  envelope_id: string | null;
  status: string;
  provider_metadata_verified: boolean;
  sending_authorized: boolean;
  completion_authorized: boolean;
  automatic_retry_allowed: boolean;
};

function heading(status: string) {
  switch (status) {
    case 'SANDBOX_COMPLETED_EVIDENCE_RETAINED':
      return 'COMPLETION CERTIFICATE - SIGNED DOCUMENTS RETAINED';
    case 'SIGNING_PREPARATION_REQUIRED':
      return 'COMPLETION CERTIFICATE SIGNING PREPARATION REQUIRED';
    case 'LOCAL_SIGNING_PREPARED':
      return 'COMPLETION CERTIFICATE - SIGNING PREPARED';
    case 'REQUEST_NOT_CLAIMED':
      return 'COMPLETION CERTIFICATE - DOCUSIGN CONNECTION REQUIRED';
    case 'DOCUMENT_REVIEW_RECONCILIATION_REQUIRED':
      return 'COMPLETION CERTIFICATE - NEW DOCUMENT REVIEW REQUIRED';
    case 'READY_FOR_PROTECTED_SEND':
      return 'COMPLETION CERTIFICATE - READY TO SEND';
    case 'SEND_OUTCOME_UNKNOWN':
      return 'COMPLETION CERTIFICATE - TRANSMISSION REVIEW REQUIRED';
    case 'SANDBOX_SEND_OBSERVED':
      return 'COMPLETION CERTIFICATE - AWAITING CUSTOMER SIGNATURE';
    case 'DRAFT_METADATA_VALIDATED':
      return 'COMPLETION CERTIFICATE - SIGNING LAYOUT REVIEW REQUIRED';
    case 'DRAFT_ID_RECORDED_UNVERIFIED':
    case 'REQUEST_OUTCOME_REQUIRES_RECONCILIATION':
    case 'EXISTING_PROVIDER_REQUEST_REVIEW_REQUIRED':
      return 'COMPLETION CERTIFICATE - PROVIDER REVIEW REQUIRED';
    default:
      return 'COMPLETION CERTIFICATE - SIGNING REQUIRES ATTENTION';
  }
}

export function FictionalCertificateSigning6516({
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
  const [state, setState] = useState<Workspace | null>(null);
  const [draft, setDraft] = useState<DraftStatus | null>(null);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [uncertain, setUncertain] = useState(false);
  const [confirmed, setConfirmed] = useState(false);
  const [error, setError] = useState('');
  const [revision, setRevision] = useState(0);

  const locked = useRef(false);
  const confirmationRef = useRef<HTMLInputElement>(null);

  const base = 'fictional-certificate-signing/' +
    encodeURIComponent(projectId) + '/';

  const workspace = 'fictional-certificate-workspace/' +
    encodeURIComponent(projectId) + '/';

  useEffect(() => {

    let active = true;

    setLoading(true);
    setError('');
    setState(null);
    setDraft(null);
    setConfirmed(false);
    setUncertain(false);

    void api<Workspace>(workspace).then(async value => {

      if (
        value.classification !== 'FICTIONAL_ACCEPTANCE_ONLY' ||
        value.project_id !== projectId ||
        value.certificate_id !== certificateId ||
        value.certificate_digest !== certificateDigest ||
        value.recipient !== 'doug@sighthill.net' ||
        value.sending_authorized !== false ||
        value.completion_authorized !== false ||
        value.automatic_retry_allowed !== false ||
        !Array.isArray(value.blockers)
      ) {
        throw new Error(
          'Certificate signing information could not be verified.'
        );
      }

      if (!active) return;

      if (value.status === 'SANDBOX_COMPLETED_EVIDENCE_RETAINED' &&
        (
          value.signed_documents_retained !== true ||
          value.provider_status_verified !== true ||
          value.provider_metadata_verified !== true ||
          value.provider_status !== 'completed' ||
          value.read_only !== true ||
          value.financial_posting_authorized !== false ||
          value.package_retained !== true ||
          value.reservation_retained !== true ||
          value.prepare_available !== false ||
          value.connect_available !== false ||
          !value.record_id ||
          !value.envelope_id ||
          value.blockers.length !== 0
        )
      ) {
        throw new Error(
          'Retained signed certificate evidence requires review.'
        );
      }

      setState(value);
      onHeading?.(heading(value.status));

      if (value.status === 'DRAFT_ID_RECORDED_UNVERIFIED') {

        const observed = await api<DraftStatus>(
          base + 'connect/'
        );

        if (
          observed.classification !== 'FICTIONAL_ACCEPTANCE_ONLY' ||
          observed.project_id !== projectId ||
          observed.envelope_id !== value.envelope_id ||
          observed.sending_authorized !== false ||
          observed.completion_authorized !== false ||
          observed.automatic_retry_allowed !== false
        ) {
          throw new Error(
            'Retained DocuSign draft could not be verified.'
          );
        }

        if (!active) return;

        setDraft(observed);
        onHeading?.(heading(observed.status));
      }

    }).catch(err => {

      if (active) {

        setError((err as Error).message);

        onHeading?.(
          'COMPLETION CERTIFICATE - SIGNING REQUIRES ATTENTION'
        );
      }

    }).finally(() => {

      if (active) setLoading(false);

    });

    return () => { active = false; };

  }, [
    api,
    projectId,
    certificateId,
    certificateDigest,
    workspace,
    base,
    revision,
    onHeading,
  ]);

  async function advance() {

    if (!state || locked.current || busy || uncertain) return;

    if (!confirmed) {

      setError(
        'Confirm that this is a fictional DocuSign acceptance exercise.'
      );

      confirmationRef.current?.focus();

      return;
    }

    setError('');
    locked.current = true;
    setBusy(true);

    try {

      if (state.prepare_available) {

        if (!state.package_digest) {
          throw new Error('Signing preparation binding unavailable.');
        }

        const result = await api<{
          package: {
            project_id: string;
            certificate_id: string;
            certificate_digest: string;
            package_retained: boolean;
          };
          reservation: {
            reservation_retained: boolean;
          };
          sending_authorized: boolean;
          completion_authorized: boolean;
        }>(
          base,
          'POST',
          {
            fictional_confirmation: true,
            package_digest: state.package_digest,
          }
        );

        if (
          result.package.project_id !== projectId ||
          result.package.certificate_id !== certificateId ||
          result.package.certificate_digest !== certificateDigest ||
          result.package.package_retained !== true ||
          result.reservation.reservation_retained !== true ||
          result.sending_authorized !== false ||
          result.completion_authorized !== false
        ) {
          throw new Error(
            'Signing preparation could not be confirmed.'
          );
        }

        setRevision(value => value + 1);

      } else if (state.connect_available) {

        if (
          state.status !== 'REQUEST_NOT_CLAIMED' ||
          !state.binding_digest
        ) {
          throw new Error(
            'Current protected draft authorization required.'
          );
        }

        const result = await api<{
          authorization_url: string;
          operation: string;
          sending_authorized: boolean;
          completion_authorized: boolean;
        }>(
          base + 'connect/',
          'POST',
          {
            binding_digest: state.binding_digest,
            fictional_confirmation: true,
          }
        );

        const destination = new URL(
          result.authorization_url
        );

        if (
          result.operation !== 'SANDBOX_CERTIFICATE_106_DRAFT_6515' ||
          result.sending_authorized !== false ||
          result.completion_authorized !== false ||
          destination.origin !== 'https://account-d.docusign.com' ||
          destination.pathname !== '/oauth/auth' ||
          destination.username ||
          destination.password ||
          destination.hash ||
          destination.searchParams.get('response_type') !== 'code' ||
          !destination.searchParams.get('state')
        ) {
          throw new Error(
            'Unexpected DocuSign authorization destination.'
          );
        }

        // Preserve the authenticated GECC browser session.
        // Provider authorization continues in this tab.

        window.location.assign(destination.toString());

      }

    } catch (err) {

      setUncertain(true);

      setError(
        'The operation was not confirmed. Refresh the signing ' +
        'status before continuing. ' + (err as Error).message
      );

    } finally {

      locked.current = false;
      setBusy(false);

    }

  }

  if (
    state?.envelope_id &&
    state.status === 'DOCUMENT_REVIEW_RECONCILIATION_REQUIRED'
  ) {
    return <FictionalCertificateLayout6528
      api={api}
      projectId={projectId}
      certificateDigest={certificateDigest}
      envelopeId={state.envelope_id}
      onHeading={onHeading}
      replacementReview={true}
    />;
  }

  if (
    state?.envelope_id &&
    [
      'READY_FOR_PROTECTED_SEND',
      'SEND_OUTCOME_UNKNOWN',
      'SANDBOX_SEND_OBSERVED',
    ].includes(state.status)
  ) {
    return <FictionalCertificateSend6535
      api={api}
      projectId={projectId}
      envelopeId={state.envelope_id}
      onHeading={onHeading}
    />;
  }

  return <section style={{
    marginTop: '16px',
    paddingTop: '16px',
    borderTop: '1px solid #829DAA',
  }}>

    {loading && <p role="status">
      Checking Completion Certificate signing requirements...
    </p>}

    {state && <>

      <h3 style={{ marginTop: 0 }}>
        Completion Certificate signing
      </h3>

      <p><strong>Customer email:</strong> {state.recipient}</p>

      {state.status === 'SANDBOX_COMPLETED_EVIDENCE_RETAINED' &&
        <div style={{
          background: '#EAF4EF',
          color: '#087F75',
          border: '1px solid #087F75',
          borderRadius: 6,
          padding: 14,
          marginBottom: 14,
        }}>
          <strong>Completed - Customer signature evidence retained</strong>
          <p>Both completed sandbox documents are retained in VERIDIAN.</p>
          <p>Management can review the retained signed documents in
            Project Completion Review.</p>
          <p>Payment and administrative project completion remain separate.</p>
        </div>}

      {state.reservation_retained &&
        state.status !== 'SANDBOX_COMPLETED_EVIDENCE_RETAINED' && <p style={{
        color: '#087F75',
        fontWeight: 700,
      }}>
        Signing preparation saved
      </p>}

      {draft?.status === 'DRAFT_METADATA_VALIDATED' ? <div
        style={{
          background: '#EAF4EF',
          padding: '14px',
          borderRadius: '6px',
        }}>

        <strong style={{ color: '#087F75' }}>
          Unsigned DocuSign draft created and checked
        </strong>

        <p>
          Customer, document and signing-field metadata verified.
        </p>

        {draft.envelope_id && <FictionalCertificateLayout6528
          api={api}
          projectId={projectId}
          certificateDigest={certificateDigest}
          envelopeId={draft.envelope_id}
          onHeading={onHeading}
        />}

        <p style={{ marginBottom: 0 }}>
          No signing invitation has been sent.
        </p>

      </div> : <>

        {state.envelope_id &&
          state.status !== 'SANDBOX_COMPLETED_EVIDENCE_RETAINED' && <p>
          An existing DocuSign draft is retained.
          Do not create another copy.
        </p>}

        {state.blockers.map((message, index) =>
          <p key={index} style={{ color: '#795719' }}>
            {message}
          </p>
        )}

      </>}

      {state.status !== 'SANDBOX_COMPLETED_EVIDENCE_RETAINED' &&
        (state.prepare_available || state.connect_available) &&
        <fieldset
          disabled={busy || uncertain}
          style={{
            border: 0,
            padding: 0,
            margin: '14px 0',
          }}>

          <label style={{
            display: 'flex',
            alignItems: 'flex-start',
            gap: '10px',
          }}>
            <input
              ref={confirmationRef}
              type="checkbox"
              checked={confirmed}
              style={{
                width: '18px',
                flex: '0 0 18px',
                margin: '2px 0 0',
              }}
              onChange={event => {
                setConfirmed(event.target.checked);
                setError('');
              }}
            />
            <span>
              I confirm this is a fictional certificate
              signing exercise using the designated test email.
            </span>
          </label>

          <button
            type="button"
            style={{ marginTop: '14px' }}
            onClick={() => void advance()}>
            {busy
              ? 'Processing...'
              : state.prepare_available
                ? 'Prepare Completion Certificate signing'
                : 'Connect to DocuSign'}
          </button>

        </fieldset>
      }

    </>}

    {error && <p role="alert" className="error">{error}</p>}

    <button
      type="button"
      disabled={busy || loading}
      onClick={() => setRevision(value => value + 1)}>
      Refresh signing status
    </button>

  </section>;
}
