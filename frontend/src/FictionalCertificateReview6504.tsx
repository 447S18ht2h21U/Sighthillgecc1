import { SharedCertificateSigning6745 } from './SharedCertificateSigning6745';
import { FictionalCertificateSigning6516 } from './FictionalCertificateSigning6516';
import { useEffect, useRef, useState } from 'react';
import type { TechnicianApi6475 } from './TechnicianJobs6475';

type CertificateState = {
  classification: string;
  project_id: string;
  project_code: string;
  msr_id: string;
  kind: 'COMPLETION_FINANCED' | 'COMPLETION_NON_FINANCED';
  binding_digest: string;
  identity: {
    customer_name: string;
    street_address: string;
    city: string;
    state: string;
    zip: string;
    project_code: string;
  };
  recipient: {
    name: string;
    email: string | null;
    status: string;
    authorized: boolean;
  };
  pdf_base64: string;
  pdf_sha256: string;
  retained: boolean;
  retained_certificate_id: string | null;
  retained_certificate_digest: string | null;
  status: string;
  fictional_preview: boolean;
  signed: boolean;
  installation_authorized: boolean;
  completion_certificate_authorized: boolean;
  certificate_send_authorized: boolean;
  sending_authorized: boolean;
  financial_posting_authorized: boolean;
  completion_authorized: boolean;
};

function validState(
  value: CertificateState,
  projectId: string
) {
  return (
    value.classification === 'FICTIONAL_ACCEPTANCE_ONLY' &&
    value.project_id === projectId &&
    (
      value.kind === 'COMPLETION_FINANCED' ||
      value.kind === 'COMPLETION_NON_FINANCED'
    ) &&
    value.fictional_preview === true &&
    value.signed === false &&
    value.installation_authorized === false &&
    value.completion_certificate_authorized === false &&
    value.certificate_send_authorized === false &&
    value.sending_authorized === false &&
    value.financial_posting_authorized === false &&
    value.completion_authorized === false &&
    value.recipient?.authorized === false &&
    value.identity?.customer_name === value.recipient?.name &&
    value.identity?.project_code === value.project_code &&
    typeof value.pdf_base64 === 'string' &&
    value.pdf_base64.length > 0 &&
    value.pdf_base64.length <= 20 * 1024 * 1024 &&
    /^[a-f0-9]{64}$/i.test(value.pdf_sha256) &&
    /^[a-f0-9]{64}$/i.test(value.binding_digest) &&
    (
      (
        value.retained === true &&
        Boolean(value.retained_certificate_id) &&
        /^[a-f0-9]{64}$/i.test(
          value.retained_certificate_digest || ''
        ) &&
        value.status === 'PREPARED_NOT_AUTHORIZED'
      ) ||
      (
        value.retained === false &&
        value.status === 'CERTIFICATE_REVIEW_REQUIRED'
      )
    )
  );
}

function certificateName(kind: CertificateState['kind']) {
  return kind === 'COMPLETION_FINANCED'
    ? 'Financed Completion Certificate'
    : 'Non-Financed Completion Certificate';
}

async function verifiedPdf(value: CertificateState) {

  const decoded = atob(value.pdf_base64);

  if (
    !decoded.startsWith('%PDF-') ||
    decoded.length > 15 * 1024 * 1024
  ) {
    throw new Error('Certificate PDF could not be verified.');
  }

  const bytes = Uint8Array.from(
    decoded,
    character => character.charCodeAt(0)
  );

  const digest = await crypto.subtle.digest(
    'SHA-256',
    bytes
  );

  const fingerprint = Array.from(
    new Uint8Array(digest),
    byte => byte.toString(16).padStart(2, '0')
  ).join('');

  if (fingerprint !== value.pdf_sha256.toLowerCase()) {
    throw new Error('Certificate PDF fingerprint differs.');
  }

  return new Blob([bytes], {
    type: 'application/pdf',
  });
}

export function FictionalCertificateReview6504({
  api,
  projectId,
  onHeading,
}: {
  api: TechnicianApi6475;
  projectId: string;
  onHeading?: (heading: string) => void;
}) {
  const [open, setOpen] = useState(false);
  const [state, setState] = useState<CertificateState | null>(null);
  const [pdfUrl, setPdfUrl] = useState('');
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [uncertain, setUncertain] = useState(false);
  const [reviewed, setReviewed] = useState(false);
  const [fictional, setFictional] = useState(false);
  const [invalid, setInvalid] = useState<string[]>([]);
  const [error, setError] = useState('');
  const [success, setSuccess] = useState('');
  const [revision, setRevision] = useState(0);

  const locked = useRef(false);
  const formRef = useRef<HTMLDivElement>(null);

  const historical =
    projectId === 'be368760-9d10-4157-8e8c-2eb3a6ade90e' ||
    projectId === '1a7a89c6-213d-459c-b45a-7d1bc5a34586';

  const SigningComponent = historical
    ? FictionalCertificateSigning6516
    : SharedCertificateSigning6745;

  const endpoint = 'fictional-certificate-review/' +
    encodeURIComponent(projectId) + '/';

  useEffect(() => {
    let active = true;

    setLoading(true);
    setError('');
    setState(null);
    setReviewed(false);
    setFictional(false);
    setInvalid([]);
    setUncertain(false);

    void api<CertificateState>(endpoint).then(async value => {

      if (!validState(value, projectId)) {
        throw new Error('Certificate information could not be verified.');
      }

      await verifiedPdf(value);

      if (active) setState(value);

    }).catch(err => {

      if (active) setError((err as Error).message);

    }).finally(() => {

      if (active) setLoading(false);

    });

    return () => { active = false; };

  }, [api, endpoint, projectId, revision]);

  useEffect(() => {

    let active = true;
    let objectUrl = '';

    setPdfUrl('');

    if (!state || !open) {
      return () => { active = false; };
    }

    void verifiedPdf(state).then(blob => {

      if (!active) return;

      objectUrl = URL.createObjectURL(blob);
      setPdfUrl(objectUrl);

    }).catch(err => {

      if (active) setError((err as Error).message);

    });

    return () => {

      active = false;

      if (objectUrl) URL.revokeObjectURL(objectUrl);

    };

  }, [state, open]);

  useEffect(() => {
    if (state && !state.retained) {
      onHeading?.('COMPLETION CERTIFICATE REVIEW REQUIRED');
    }
  }, [state, onHeading]);

  function clear(field: string) {
    setInvalid(current =>
      current.filter(item => item !== field)
    );
  }

  async function retain() {

    if (
      !state ||
      state.retained ||
      busy ||
      uncertain ||
      locked.current
    ) return;

    setError('');
    setSuccess('');

    const missing: string[] = [];

    if (!reviewed) missing.push('reviewed');
    if (!fictional) missing.push('fictional');

    setInvalid(missing);

    if (missing.length) {

      setError(
        'Confirm the certificate review and fictional acceptance.'
      );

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

      const saved = await api<CertificateState>(
        endpoint,
        'POST',
        {
          binding_digest: state.binding_digest,
          reviewed_pdf_base64: state.pdf_base64,
          reviewed_pdf_sha256: state.pdf_sha256,
          review_confirmed: true,
          fictional_confirmation: true,
        }
      );

      if (
        !validState(saved, projectId) ||
        saved.binding_digest !== state.binding_digest ||
        saved.retained !== true
      ) {
        throw new Error('Certificate retention could not be confirmed.');
      }

      await verifiedPdf(saved);

      setState(saved);

      setSuccess(
        'Completion Certificate reviewed and retained successfully.'
      );

    } catch (err) {

      setUncertain(true);

      setError(
        'Certificate retention was not confirmed. Refresh the certificate ' +
        'before trying again. ' + (err as Error).message
      );

    } finally {

      locked.current = false;
      setBusy(false);

    }
  }

  return <section ref={formRef} style={{ marginTop: '18px' }}>

    {loading && <p role="status">
      Preparing Completion Certificate...
    </p>}

    {state && <>

      <div style={{
        padding: '14px',
        background: '#F7F8F5',
        borderRadius: '6px',
      }}>
        <p style={{ marginTop: 0 }}>
          <strong>Certificate:</strong>{' '}
          {certificateName(state.kind)}
        </p>

        <p>
          <strong>Customer:</strong>{' '}
          {state.identity.customer_name}
        </p>

        <p>
          <strong>Installation address:</strong>{' '}
          {state.identity.street_address},{' '}
          {state.identity.city},{' '}
          {state.identity.state} {state.identity.zip}
        </p>

        <p style={{ marginBottom: 0 }}>
          <strong>Customer email:</strong>{' '}
          {state.recipient.email || 'Customer email requires review'}
        </p>
      </div>

      {state.retained && <div style={{
        background: '#EAF4EF',
        borderRadius: '6px',
        padding: '14px',
        marginTop: '14px',
      }}>
        <strong style={{ color: '#087F75' }}>
          Completion Certificate reviewed and retained
        </strong>

        <p>The reviewed certificate is permanently retained.</p>

        {state.retained_certificate_id &&
          state.retained_certificate_digest &&
          <SigningComponent
            key={projectId + ':' + state.retained_certificate_id}
            api={api}
            projectId={projectId}
            certificateId={state.retained_certificate_id}
            certificateDigest={state.retained_certificate_digest}
            onHeading={onHeading}
          />
        }
      </div>}

      <button
        type="button"
        style={{ marginTop: '16px' }}
        aria-expanded={open}
        onClick={() => setOpen(value => !value)}>
        {open
          ? 'Hide Completion Certificate'
          : state.retained
            ? 'View retained Completion Certificate'
            : 'Review Completion Certificate'}
      </button>

      {open && <div style={{ marginTop: '16px' }}>

        {pdfUrl ? <>

          <p>
            <a
              href={pdfUrl}
              target="_blank"
              rel="noopener noreferrer">
              Open certificate in a new tab
            </a>
            {' | '}
            <a
              href={pdfUrl}
              download={state.project_code + '-fictional-certificate.pdf'}>
              Download certificate
            </a>
          </p>

          <iframe
            title={certificateName(state.kind)}
            src={pdfUrl}
            style={{
              display: 'block',
              width: '100%',
              height: 'min(78vh, 900px)',
              minHeight: '420px',
              border: '1px solid #829DAA',
              borderRadius: '6px',
              background: '#F7F8F5',
            }}
          />

        </> : <p role="status">
          Verifying certificate PDF...
        </p>}

        {!state.retained && <fieldset
          disabled={busy || uncertain || !pdfUrl}
          style={{
            border: 0,
            padding: 0,
            margin: '18px 0 0',
          }}>

          <h3>Completion Certificate review</h3>

          <label style={{
            display: 'flex',
            alignItems: 'flex-start',
            gap: '10px',
            margin: '14px 0',
            color: invalid.includes('reviewed')
              ? '#B42318' : undefined,
          }}>
            <input
              type="checkbox"
              style={{
                width: '18px',
                flex: '0 0 18px',
                margin: '2px 0 0',
              }}
              checked={reviewed}
              aria-invalid={invalid.includes('reviewed')}
              onChange={event => {
                setReviewed(event.target.checked);
                clear('reviewed');
              }}
            />
            <span>
              I reviewed the Completion Certificate and confirm
              the certificate type, customer name, installation
              address and project code are correct.
            </span>
          </label>

          <label style={{
            display: 'flex',
            alignItems: 'flex-start',
            gap: '10px',
            margin: '14px 0',
            color: invalid.includes('fictional')
              ? '#B42318' : undefined,
          }}>
            <input
              type="checkbox"
              style={{
                width: '18px',
                flex: '0 0 18px',
                margin: '2px 0 0',
              }}
              checked={fictional}
              aria-invalid={invalid.includes('fictional')}
              onChange={event => {
                setFictional(event.target.checked);
                clear('fictional');
              }}
            />
            <span>
              I confirm this is a fictional certificate
              for development acceptance only.
            </span>
          </label>

          {error && !uncertain &&
            <p role="alert" className="error">{error}</p>
          }

          <button
            type="button"
            onClick={() => void retain()}>
            {busy ? 'Saving...' : 'Confirm certificate review'}
          </button>

        </fieldset>}

      </div>}

      <p style={{ color: '#795719' }}>
        Fictional acceptance only. Certificate signing,
        sending, customer document release and actual
        project completion are not authorized.
      </p>

    </>}

    {success && <p
      role="status"
      style={{ color: '#087F75', fontWeight: 700 }}>
      {success}
    </p>}

    {error && (uncertain || !state || state.retained) && <>
      <p role="alert" className="error">{error}</p>

      <button
        type="button"
        disabled={busy}
        onClick={() => {
          setSuccess('');
          setRevision(value => value + 1);
        }}>
        Refresh certificate
      </button>
    </>}

  </section>;
}
