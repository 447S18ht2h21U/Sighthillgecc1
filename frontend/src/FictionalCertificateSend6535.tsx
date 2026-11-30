import { useEffect, useRef, useState } from 'react';
import type { TechnicianApi6475 } from './TechnicianJobs6475';

type RetainedSignedDocument = {
  document_id: '1' | 'certificate';
  kind: string;
  pdf_sha256: string;
  size_bytes: number;
  pages: number;
};

type CompletedRead = {
  project_id: string;
  envelope_id: string;
  status: string;
  read_available: boolean;
  signed_documents_retained: boolean;
  provider_status_verified: boolean;
  provider_status: string | null;
  record_id: string | null;
  documents: RetainedSignedDocument[];
  read_only: boolean;
  sending_authorized: boolean;
  completion_authorized: boolean;
  financial_posting_authorized: boolean;
};

type SendState = {
  replacement_envelope_id?: string | null;
  completed_read?: CompletedRead;
  classification: string;
  project_id: string;
  envelope_id: string;
  recipient: string;
  document_digest: string;
  review_digest: string;
  status: string;
  send_available: boolean;
  attempt_id: string | null;
  result_id: string | null;
  provider_status: string | null;
  sending_authorized: boolean;
  operational_send_authorized: boolean;
  completion_authorized: boolean;
  automatic_retry_allowed: boolean;
};

function heading(value: SendState) {

  if (value.status === 'SANDBOX_COMPLETED_EVIDENCE_RETAINED') {
    return 'COMPLETION CERTIFICATE - SIGNED DOCUMENTS RETAINED';
  }

  if (value.status === 'DIRECT_SEND_ID_RETAINED') {
    return 'COMPLETION CERTIFICATE - CHECK CUSTOMER SIGNING';
  }

  if (value.status === 'SANDBOX_SEND_OBSERVED') {

    return value.provider_status === 'completed'
      ? 'COMPLETION CERTIFICATE - SIGNED DOCUMENT VERIFICATION REQUIRED'
      : 'COMPLETION CERTIFICATE - AWAITING CUSTOMER SIGNATURE';
  }

  if (value.status === 'SEND_OUTCOME_UNKNOWN') {
    return 'COMPLETION CERTIFICATE - TRANSMISSION REVIEW REQUIRED';
  }

  return 'COMPLETION CERTIFICATE - READY TO SEND';
}

export function FictionalCertificateSend6535({
  api,
  projectId,
  envelopeId,
  onHeading,
}: {
  api: TechnicianApi6475;
  projectId: string;
  envelopeId: string;
  onHeading?: (value: string) => void;
}) {

  const [state, setState] = useState<SendState | null>(null);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [confirmed, setConfirmed] = useState(false);
  const [uncertain, setUncertain] = useState(false);
  const [error, setError] = useState('');
  const [revision, setRevision] = useState(0);

  const locked = useRef(false);
  const confirmRef = useRef<HTMLInputElement>(null);

  const base = 'fictional-certificate-send/' +
    encodeURIComponent(projectId) + '/';

  useEffect(() => {

    let active = true;

    setLoading(true);
    setError('');
    setState(null);
    setConfirmed(false);
    setUncertain(false);

    void api<SendState>(base).then(value => {

      if (
        value.classification !== 'FICTIONAL_ACCEPTANCE_ONLY' ||
        value.project_id !== projectId ||
        value.envelope_id !== envelopeId ||
        value.recipient !== 'doug@sighthill.net' ||
        !value.document_digest ||
        !value.review_digest ||
        value.sending_authorized !== false ||
        value.operational_send_authorized !== false ||
        value.completion_authorized !== false ||
        value.automatic_retry_allowed !== false
      ) {
        throw new Error(
          'The reviewed certificate transmission could not be verified.'
        );
      }

      const ready =
        value.status === 'READY_FOR_PROTECTED_SEND' &&
        value.send_available === true &&
        !value.attempt_id &&
        !value.result_id;

      const unknown =
        value.status === 'SEND_OUTCOME_UNKNOWN' &&
        value.send_available === false &&
        Boolean(value.attempt_id) &&
        !value.result_id;

      const sent =
        value.status === 'SANDBOX_SEND_OBSERVED' &&
        value.send_available === false &&
        Boolean(value.attempt_id) &&
        Boolean(value.result_id) &&
        ['sent', 'delivered', 'signed', 'completed'].includes(
          value.provider_status || ''
        );

      const read = value.completed_read;

      const retainedTransaction =
        ['DIRECT_SEND_ID_RETAINED',
         'SANDBOX_COMPLETED_EVIDENCE_RETAINED'].includes(value.status) &&
        value.send_available === false &&
        Boolean(value.attempt_id) &&
        Boolean(value.result_id) &&
        Boolean(value.replacement_envelope_id) &&
        Boolean(read) &&
        read?.project_id === projectId &&
        read?.envelope_id === value.replacement_envelope_id &&
        read?.read_only === true &&
        read?.sending_authorized === false &&
        read?.completion_authorized === false &&
        read?.financial_posting_authorized === false &&
        (
          (
            value.status === 'DIRECT_SEND_ID_RETAINED' &&
            read?.read_available === true &&
            read?.signed_documents_retained === false &&
            read?.provider_status_verified === false
          ) ||
          (
            value.status === 'SANDBOX_COMPLETED_EVIDENCE_RETAINED' &&
            read?.read_available === false &&
            read?.signed_documents_retained === true &&
            read?.provider_status_verified === true &&
            read?.provider_status === 'completed' &&
            Boolean(read?.record_id) &&
            read?.documents.length === 2 &&
            read.documents.some(item => item.document_id === '1') &&
            read.documents.some(item => item.document_id === 'certificate')
          )
        );

      if (!ready && !unknown && !sent && !retainedTransaction) {
        throw new Error(
          'Transmission status requires reconciliation.'
        );
      }

      if (!active) return;

      setState(value);
      onHeading?.(heading(value));

    }).catch(err => {

      if (active) {

        setError((err as Error).message);

        onHeading?.(
          'COMPLETION CERTIFICATE - TRANSMISSION REVIEW REQUIRED'
        );
      }

    }).finally(() => {

      if (active) setLoading(false);

    });

    return () => { active = false; };

  }, [api, base, projectId, envelopeId, revision, onHeading]);

  async function transmit() {

    if (
      !state ||
      state.status !== 'READY_FOR_PROTECTED_SEND' ||
      !state.send_available ||
      locked.current ||
      busy ||
      uncertain
    ) return;

    if (!confirmed) {

      setError(
        'Confirm the reviewed fictional certificate and test recipient.'
      );

      confirmRef.current?.focus();

      return;
    }

    locked.current = true;
    setBusy(true);
    setError('');

    try {

      const result = await api<{
        authorization_url: string;
        operation: string;
        operational_send_authorized: boolean;
        sending_authorized: boolean;
        completion_authorized: boolean;
      }>(
        base,
        'POST',
        {
          review_digest: state.review_digest,
          document_digest: state.document_digest,
          envelope_id: state.envelope_id,
          recipient: state.recipient,
          fictional_send_confirmation: true,
        }
      );

      const destination = new URL(
        result.authorization_url
      );

      if (
        result.operation !== 'SANDBOX_CERTIFICATE_DIRECT_SEND_6564' ||
        result.operational_send_authorized !== false ||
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

      window.location.assign(
        destination.toString()
      );

    } catch (err) {

      setUncertain(true);

      setError(
        'Transmission authorization could not be confirmed. ' +
        'Check the retained status before continuing. ' +
        (err as Error).message
      );

    } finally {

      locked.current = false;
      setBusy(false);

    }
  }

  async function retrieveSignedDocuments() {

    const read = state?.completed_read;

    if (!read?.read_available ||
        state?.status !== 'DIRECT_SEND_ID_RETAINED' ||
        locked.current || busy) return;

    locked.current = true;
    setBusy(true);
    setError('');

    try {

      const result = await api<{
        authorization_url: string;
        operation: string;
        read_only: boolean;
        sending_authorized: boolean;
        completion_authorized: boolean;
        financial_posting_authorized: boolean;
      }>(base, 'POST', {
        action: 'retrieve_signed_documents',
        envelope_id: read.envelope_id,
        confirmed: true,
      });

      const destination = new URL(result.authorization_url);

      if (
        result.operation !== 'SANDBOX_CERTIFICATE_COMPLETED_READ_6576' ||
        result.read_only !== true ||
        result.sending_authorized !== false ||
        result.completion_authorized !== false ||
        result.financial_posting_authorized !== false ||
        destination.origin !== 'https://account-d.docusign.com' ||
        destination.pathname !== '/oauth/auth' ||
        destination.username ||
        destination.password ||
        destination.hash ||
        destination.searchParams.get('response_type') !== 'code' ||
        !destination.searchParams.get('state')
      ) {
        throw new Error(
          'The secure DocuSign retrieval connection could not be verified.'
        );
      }

      window.location.assign(destination.toString());

    } catch (err) {

      setError((err as Error).message);

    } finally {

      locked.current = false;
      setBusy(false);
    }
  }

  async function downloadSignedDocument(
    document: RetainedSignedDocument
  ) {

    const read = state?.completed_read;

    if (!read?.signed_documents_retained ||
        locked.current || busy) return;

    locked.current = true;
    setBusy(true);
    setError('');

    try {

      const result = await api<RetainedSignedDocument & {
        envelope_id: string;
        record_id: string;
        read_only: boolean;
        pdf_base64: string;
      }>(base, 'POST', {
        action: 'download_signed_document',
        envelope_id: read.envelope_id,
        document_id: document.document_id,
      });

      if (
        result.envelope_id !== read.envelope_id ||
        result.record_id !== read.record_id ||
        result.document_id !== document.document_id ||
        result.pdf_sha256 !== document.pdf_sha256 ||
        result.size_bytes !== document.size_bytes ||
        result.read_only !== true
      ) {
        throw new Error('The retained document identity could not be verified.');
      }

      const binary = window.atob(result.pdf_base64);

      if (binary.length !== document.size_bytes ||
          !binary.startsWith('%PDF-')) {
        throw new Error('The retained PDF is invalid.');
      }

      const bytes = new Uint8Array(binary.length);

      for (let i = 0; i < binary.length; i++) {
        bytes[i] = binary.charCodeAt(i);
      }

      const hash = Array.from(
        new Uint8Array(await window.crypto.subtle.digest(
          'SHA-256', bytes
        ))
      ).map(value => value.toString(16).padStart(2, '0')).join('');

      if (hash !== document.pdf_sha256) {
        throw new Error('The retained document fingerprint differs.');
      }

      const url = URL.createObjectURL(
        new Blob([bytes], { type: 'application/pdf' })
      );

      const link = window.document.createElement('a');

      link.href = url;

      link.download = document.document_id === '1'
        ? 'William-Smith-Signed-Completion-Certificate.pdf'
        : 'William-Smith-DocuSign-Certificate-of-Completion.pdf';

      window.document.body.appendChild(link);
      link.click();
      link.remove();

      window.setTimeout(() => URL.revokeObjectURL(url), 1000);

    } catch (err) {

      setError((err as Error).message);

    } finally {

      locked.current = false;
      setBusy(false);
    }
  }

  return <section style={{
    marginTop: 16,
    paddingTop: 16,
    borderTop: '1px solid #D7E3E7',
  }}>

    <h3>{state?.completed_read
      ? 'Completion Certificate signing'
      : 'Send Completion Certificate'}</h3>

    {loading && <p role="status">
      Checking reviewed certificate and transmission status...
    </p>}

    {state && <>

      <p><strong>Customer:</strong> William Smith</p>

      <p><strong>Customer email:</strong> {state.recipient}</p>

      <div style={{
        background: '#EAF4EF',
        borderRadius: 6,
        padding: 14,
        marginBottom: 14,
      }}>
        <strong style={{ color: '#087F75' }}>
          Completion Certificate and signing layout reviewed
        </strong>
        <p style={{ marginBottom: 0 }}>
          The exact provider document and your saved review
          have been verified.
        </p>
      </div>

      {state.status === 'READY_FOR_PROTECTED_SEND' && <>

        <p>
          The existing reviewed Completion Certificate
          is ready for the controlled fictional signing exercise.
        </p>

        <label style={{
          display: 'flex',
          alignItems: 'flex-start',
          gap: 10,
          marginBottom: 14,
        }}>

          <input
            ref={confirmRef}
            type="checkbox"
            checked={confirmed}
            disabled={busy || uncertain}
            style={{ width: 18, flex: '0 0 18px' }}
            onChange={event => {

              setConfirmed(event.target.checked);
              setError('');

            }}
          />

          <span>
            I authorize sending the reviewed fictional Completion
            Certificate to the designated test email above. *
          </span>

        </label>

        <button
          type="button"
          disabled={busy || uncertain}
          onClick={() => void transmit()}>
          {busy
            ? 'Preparing secure transmission...'
            : 'Send Completion Certificate'}
        </button>

        <p style={{ color: '#795719', fontSize: '0.9rem' }}>
          Fictional sandbox transmission only.
          No actual project completion or payment authorization.
        </p>

      </>}

      {state.status === 'DIRECT_SEND_ID_RETAINED' &&
        state.completed_read && <div style={{
          background: '#D7E3E7',
          color: '#142B3B',
          borderRadius: 6,
          padding: 16,
          marginBottom: 14,
        }}>

          <strong>Signing status</strong>

          <p>
            The existing DocuSign signing request is recorded.
            Check whether the customer has completed signing
            and retrieve the signed documents.
          </p>

          <button
            type="button"
            disabled={busy || !state.completed_read.read_available}
            onClick={() => void retrieveSignedDocuments()}>
            {busy
              ? 'Connecting securely to DocuSign...'
              : 'Retrieve signed documents'}
          </button>

          <p style={{ marginBottom: 0, marginTop: 12 }}>
            No additional signing invitation will be sent.
          </p>

      </div>}

      {state.status === 'SANDBOX_COMPLETED_EVIDENCE_RETAINED' &&
        state.completed_read && <div style={{
          background: '#EAF4EF',
          borderRadius: 6,
          padding: 16,
          marginBottom: 14,
        }}>

          <strong style={{ color: '#087F75' }}>
            Completed - Customer signature verified
          </strong>

          <p>
            Both signed documents were retrieved from DocuSign
            and saved in VERIDIAN.
          </p>

          {state.completed_read.documents.map(document => <p
            key={document.document_id}>
            <button
              type="button"
              disabled={busy}
              onClick={() => void downloadSignedDocument(document)}>
              {document.document_id === '1'
                ? 'Download signed Completion Certificate'
                : 'Download DocuSign Certificate of Completion'}
            </button>
          </p>)}

          <p style={{ marginBottom: 0 }}>
            Fictional signing exercise completed.
            Final payment and project completion remain separate.
          </p>

      </div>}

      {state.status === 'SEND_OUTCOME_UNKNOWN' && <div
        role="alert"
        style={{
          background: '#FFF3D6',
          border: '1px solid #E9B85C',
          borderRadius: 6,
          padding: 14,
        }}>

        <strong>Transmission requires review</strong>

        <p>
          A transmission attempt exists, but its outcome has not
          been confirmed. Do not send another certificate.
        </p>

        <p style={{ marginBottom: 0 }}>
          Management must reconcile the existing DocuSign envelope.
        </p>

      </div>}

      {state.status === 'SANDBOX_SEND_OBSERVED' && <div
        style={{
          background:
            state.provider_status === 'completed'
              ? '#FFF3D6'
              : '#D7E3E7',
          color: '#142B3B',
          borderRadius: 6,
          padding: 14,
        }}>

        <strong>
          {state.provider_status === 'completed'
            ? 'Signed document verification required'
            : 'Awaiting Others'}
        </strong>

        <p>
          Completion Certificate transmission confirmed.
        </p>

        <p>
          {state.provider_status === 'completed'
            ? 'The completed provider documents require verification.'
            : 'Awaiting customer signing completion.'}
        </p>

        <p style={{ marginBottom: 0 }}>
          No additional signing invitation is required.
        </p>

      </div>}

    </>}

    {error && <p role="alert" className="error">{error}</p>}

    {error && <button
      type="button"
      disabled={busy || loading}
      onClick={() => setRevision(value => value + 1)}>
      Check transmission status
    </button>}

  </section>;
}
