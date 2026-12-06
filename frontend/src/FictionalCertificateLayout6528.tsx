import { useEffect, useRef, useState } from 'react';
import type { TechnicianApi6475 } from './TechnicianJobs6475';

type Marker = {
  label: string;
  name: string;
  x: number;
  y: number;
};

type LayoutState = {
  classification: string;
  project_id: string;
  certificate_digest: string;
  envelope_id: string;
  observation_digest: string;
  recipient: string;
  document_digest: string | null;
  pdf_sha256: string | null;
  provider_pdf_content_verified: boolean;
  employee_visual_review_confirmed: boolean;
  retrieve_available: boolean;
  review_available: boolean;
  sending_authorized: boolean;
  completion_authorized: boolean;
  status: string;
  preview?: {
    pdf_base64: string;
    preview_png_base64: string;
    page_width: number;
    page_height: number;
    markers: Marker[];
  };
};

const questions = [
  ['document_reviewed', 'I reviewed the actual retrieved Completion Certificate.'],
  ['signature_position_reviewed', 'The customer signature is correctly positioned.'],
  ['customer_date_position_reviewed', 'The customer signature date is correctly positioned.'],
  ['acknowledgment_date_position_reviewed', 'The acknowledgment date is correctly positioned.'],
  ['fictional_confirmation', 'I confirm this is a fictional signing exercise.'],
] as const;

export function FictionalCertificateLayout6528({
  api,
  projectId,
  certificateDigest,
  envelopeId,
  onHeading,
  replacementReview = false,
}: {
  api: TechnicianApi6475;
  projectId: string;
  certificateDigest: string;
  envelopeId: string;
  onHeading?: (value: string) => void;
  replacementReview?: boolean;
}) {

  const [state, setState] = useState<LayoutState | null>(null);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [confirmed, setConfirmed] = useState(false);
  const [answers, setAnswers] = useState<Record<string, boolean>>({});
  const [revision, setRevision] = useState(0);
  const [pdfUrl, setPdfUrl] = useState('');
  const [showMarkers, setShowMarkers] = useState(true);
  const [missing, setMissing] = useState(false);

  const locked = useRef(false);
  const confirmRef = useRef<HTMLInputElement>(null);
  const formRef = useRef<HTMLDivElement>(null);

  const base = (
    replacementReview
      ? 'fictional-certificate-reconciliation/'
      : 'fictional-certificate-layout/'
  ) + encodeURIComponent(projectId) + '/';

  function validate(value: LayoutState) {

    if (
      value.classification !== 'FICTIONAL_ACCEPTANCE_ONLY' ||
      value.project_id !== projectId ||
      value.certificate_digest !== certificateDigest ||
      value.envelope_id !== envelopeId ||
      value.recipient !== 'doug@sighthill.net' ||
      value.sending_authorized !== false ||
      value.completion_authorized !== false
    ) {
      throw new Error('The current certificate review could not be verified.');
    }

    if (value.provider_pdf_content_verified) {

      if (
        !value.document_digest ||
        !value.pdf_sha256 ||
        !value.preview ||
        value.preview.markers.length !== 3 ||
        value.preview.page_width <= 0 ||
        value.preview.page_height <= 0
      ) {
        throw new Error('The retained provider PDF is incomplete.');
      }
    }
  }

  useEffect(() => {

    let active = true;

    setLoading(true);
    setError('');
    setState(null);
    setAnswers({});
    setConfirmed(false);
    setMissing(false);

    void api<LayoutState>(base).then(value => {

      validate(value);

      if (active) {
        setState(value);
      }

    }).catch(err => {

      if (active) setError((err as Error).message);

    }).finally(() => {

      if (active) setLoading(false);

    });

    return () => { active = false; };

  }, [api, base, projectId, envelopeId, certificateDigest, revision]);

  useEffect(() => {

    let active = true;
    let url = '';

    setPdfUrl('');

    if (state?.preview && state.pdf_sha256) {

      void (async () => {

        const bytes = Uint8Array.from(
          atob(state.preview!.pdf_base64),
          character => character.charCodeAt(0)
        );

        const digest = Array.from(
          new Uint8Array(
            await crypto.subtle.digest('SHA-256', bytes)
          )
        ).map(value =>
          value.toString(16).padStart(2, '0')
        ).join('');

        if (digest !== state.pdf_sha256) {
          throw new Error('The downloaded PDF fingerprint differs.');
        }

        if (!active) return;

        url = URL.createObjectURL(
          new Blob([bytes], { type: 'application/pdf' })
        );

        setPdfUrl(url);

      })().catch(err => {

        if (active) setError((err as Error).message);

      });
    }

    return () => {

      active = false;

      if (url) URL.revokeObjectURL(url);

    };

  }, [state]);

  useEffect(() => {

    if (state?.employee_visual_review_confirmed) {

      onHeading?.(
        replacementReview
          ? 'COMPLETION CERTIFICATE - REPLACEMENT REVIEW SAVED'
          : 'COMPLETION CERTIFICATE - SIGNING REVIEW SAVED'
      );
    }

  }, [state, onHeading, replacementReview]);

  async function retrieve() {

    if (
      replacementReview ||
      !state?.retrieve_available ||
      locked.current
    ) return;

    if (!confirmed) {

      setError('Confirm the fictional document retrieval first.');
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
        sending_authorized: boolean;
        completion_authorized: boolean;
      }>(
        base + 'connect/',
        'POST',
        {
          observation_digest: state.observation_digest,
          fictional_confirmation: true,
        }
      );

      const destination = new URL(result.authorization_url);

      if (
        result.operation !== 'SANDBOX_CERTIFICATE_106_DOCUMENT_6527' ||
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
        throw new Error('Unexpected DocuSign authorization destination.');
      }

      window.location.assign(destination.toString());

    } catch (err) {

      setError((err as Error).message);

    } finally {

      locked.current = false;
      setBusy(false);

    }
  }

  async function save() {

    if (
      !state?.review_available ||
      !pdfUrl ||
      locked.current
    ) return;

    if (questions.some(([name]) => answers[name] !== true)) {

      setMissing(true);
      setError('Complete all five review confirmations.');

      formRef.current?.querySelector<HTMLInputElement>(
        'input:not(:checked)'
      )?.focus();

      return;
    }

    locked.current = true;
    setBusy(true);
    setError('');

    try {

      const result = await api<LayoutState>(
        base,
        'POST',
        {
          document_digest: state.document_digest,
          pdf_sha256: state.pdf_sha256,
          ...Object.fromEntries(
            questions.map(([name]) => [name, true])
          ),
        }
      );

      validate(result);

      if (
        result.employee_visual_review_confirmed !== true ||
        result.document_digest !== state.document_digest ||
        result.pdf_sha256 !== state.pdf_sha256
      ) {
        throw new Error('The saved visual review could not be confirmed.');
      }

      setState(result);
      setMissing(false);

    } catch (err) {

      setError((err as Error).message);

    } finally {

      locked.current = false;
      setBusy(false);

    }
  }

  return <section style={{
    marginTop: 18,
    paddingTop: 16,
    borderTop: '1px solid #829DAA',
  }}>

    <h3>
      {replacementReview
        ? 'Review current Completion Certificate'
        : 'Review Completion Certificate signing layout'}
    </h3>

    {replacementReview && <div style={{
      background: '#FFF3D6',
      border: '1px solid #E9B85C',
      borderRadius: 6,
      padding: 14,
    }}>
      <strong>New document review required</strong>
      <p>
        DocuSign returned a document that could not be
        automatically matched to your previous review.
      </p>
      <p>
        Your previous review has been preserved.
        Review the current certificate and its signing positions.
      </p>
      <p style={{ marginBottom: 0 }}>
        No signing invitation has been sent.
      </p>
    </div>}

    {loading && <p role="status">
      Checking the retained DocuSign document...
    </p>}

    {!replacementReview && state?.retrieve_available && <>

      <p>
        Retrieve the actual unsigned document from the
        existing DocuSign draft. No invitation will be sent.
      </p>

      <label style={{
        display: 'flex',
        gap: 10,
        alignItems: 'flex-start',
      }}>
        <input
          ref={confirmRef}
          type="checkbox"
          style={{ width: 18, flex: '0 0 18px' }}
          checked={confirmed}
          disabled={busy}
          onChange={event => {
            setConfirmed(event.target.checked);
            setError('');
          }}
        />
        I confirm retrieval of this fictional certificate
        from the existing DocuSign draft.
      </label>

      <button
        type="button"
        style={{ marginTop: 12 }}
        disabled={busy}
        onClick={() => void retrieve()}>
        {busy ? 'Connecting securely...' : 'Retrieve DocuSign document'}
      </button>

    </>}

    {state?.provider_pdf_content_verified && state.preview && <>

      <p style={{ color: '#087F75', fontWeight: 700 }}>
        Actual DocuSign document retrieved and verified
      </p>

      <p>
        Review the document below. Numbered markers identify
        the verified signing-field origins.
      </p>

      <p style={{ color: '#56656D', fontSize: '0.9rem' }}>
        These markers show field positions, not the exact
        appearance of a completed DocuSign signature.
      </p>

      {pdfUrl && <p>
        <a href={pdfUrl} target="_blank" rel="noopener noreferrer">
          Open actual DocuSign PDF
        </a>
      </p>}

      <label style={{
        display: 'flex',
        gap: 10,
        alignItems: 'center',
        marginBottom: 10,
      }}>
        <input
          type="checkbox"
          style={{ width: 18 }}
          checked={showMarkers}
          onChange={event => setShowMarkers(event.target.checked)}
        />
        Show signing-field position markers
      </label>

      <div style={{
        position: 'relative',
        width: '100%',
        maxWidth: 850,
        border: '1px solid #829DAA',
        background: '#FFFFFF',
      }}>

        <img
          alt="Actual retrieved unsigned Completion Certificate"
          src={'data:image/png;base64,' + state.preview.preview_png_base64}
          style={{ display: 'block', width: '100%', height: 'auto' }}
        />

        {showMarkers && <svg
          viewBox={
            '0 0 ' +
            state.preview.page_width + ' ' +
            state.preview.page_height
          }
          style={{
            position: 'absolute',
            inset: 0,
            width: '100%',
            height: '100%',
            pointerEvents: 'none',
          }}>

          {state.preview.markers.map((marker, index) =>
            <g key={marker.name}>
              <circle
                cx={marker.x}
                cy={marker.y}
                r={4}
                fill="#FFFFFF"
                stroke="#087F75"
                strokeWidth={2}
              />
              <path
                d={
                  'M ' + marker.x + ' ' + marker.y +
                  ' l -12 -18'
                }
                stroke="#087F75"
                strokeWidth={1.5}
                fill="none"
              />
              <circle
                cx={marker.x - 12}
                cy={marker.y - 18}
                r={9}
                fill="#087F75"
                stroke="#FFFFFF"
                strokeWidth={1}
              />
              <text
                x={marker.x - 12}
                y={marker.y - 18}
                textAnchor="middle"
                dominantBaseline="central"
                fill="#FFFFFF"
                fontSize={11}
                fontWeight={700}>
                {index + 1}
              </text>
            </g>
          )}

        </svg>}

      </div>

      <ol>
        {state.preview.markers.map(marker =>
          <li key={marker.name}>{marker.label}</li>
        )}
      </ol>

      {state.review_available && <div ref={formRef}>

        <h4>Required review confirmations</h4>

        {questions.map(([name, label]) =>
          <label key={name} style={{
            display: 'flex',
            alignItems: 'flex-start',
            gap: 10,
            marginBottom: 10,
            padding: 6,
            border: missing && !answers[name]
              ? '1px solid #B42318'
              : '1px solid transparent',
          }}>
            <input
              type="checkbox"
              style={{ width: 18, flex: '0 0 18px' }}
              checked={answers[name] === true}
              disabled={busy}
              onChange={event => {
                setAnswers(previous => ({
                  ...previous,
                  [name]: event.target.checked,
                }));
                setError('');
              }}
            />
            <span>{label} *</span>
          </label>
        )}

        <button
          type="button"
          disabled={busy || !pdfUrl}
          onClick={() => void save()}>
          {busy
            ? 'Saving review...'
            : replacementReview
              ? 'Save current certificate review'
              : 'Save signing layout review'}
        </button>

        {!pdfUrl && <p role="status">
          Verifying the retained PDF before review...
        </p>}

      </div>}

      {state.employee_visual_review_confirmed && <div style={{
        background: '#EAF4EF',
        padding: 14,
        borderRadius: 6,
      }}>
        <strong style={{ color: '#087F75' }}>
          {replacementReview
            ? 'Current certificate review saved'
            : 'Signing layout review saved'}
        </strong>
        <p style={{ marginBottom: 0 }}>
          {replacementReview
            ? 'Your current review and the previous review are retained. Sending remains blocked until protected authorization is available.'
            : 'Your review is complete. Protected sending is not yet enabled.'}
        </p>
      </div>}

    </>}

    {error && <p role="alert" className="error">{error}</p>}

    {error && <button
      type="button"
      disabled={busy}
      onClick={() => setRevision(value => value + 1)}>
      Check document status
    </button>}

  </section>;
}
