import { ManagerFinalReceipt8304 } from './ManagerFinalReceipt8304';
import { useEffect, useRef, useState } from 'react';

import {
  NativeSignaturePad7339,
} from './NativeSignaturePad7339';

import type {
  SignatureData,
} from './NativeSignaturePad7339';

import type {
  TechnicianApi6475,
} from './TechnicianJobs6475';

import './NativeSigning7339.css';
import './NativeDocumentSigning7346.css';

type Answer = 'Yes' | 'No';

type CertificateWorkspace = {
  classification: string;
  project_id: string;
  msr_id: string;
  kind: string;
  identity: {
    customer_name: string;
    street_address: string;
    city: string;
    state: string;
    zip: string;
    project_code: string;
    installation_manager: string;
  };
  context_digest: string;
  answer_fields: string[];
  consent_text: string;
  status:
    | 'CUSTOMER_ANSWERS_REQUIRED'
    | 'CUSTOMER_SIGNATURE_REQUIRED'
    | 'COMPLETED';
  document_id: string | null;
  pdf_base64: string | null;
  pdf_sha256: string | null;
  answers: Record<string, Answer> | null;
  customer_signed: boolean;
  production_authorized: boolean;
  actual_email_transmitted: boolean;
};

const questions: Record<string, string> = {
  customer_cleanup:
    'Are you satisfied with the cleanup following installation?',
  customer_professionalism:
    'Are you satisfied with the professionalism of the installation team?',
  customer_referral:
    'Would you recommend GECC to others?',
};

function errorMessage(error: unknown): string {
  return error instanceof Error
    ? error.message
    : 'Unable to complete the certificate action.';
}

async function checkedPdf(
  state: CertificateWorkspace
): Promise<Blob> {
  if (!state.pdf_base64 || !state.pdf_sha256) {
    throw new Error('Certificate PDF is unavailable.');
  }

  const decoded = atob(state.pdf_base64);

  if (
    !decoded.startsWith('%PDF-') ||
    decoded.length > 15 * 1024 * 1024
  ) {
    throw new Error('Invalid certificate PDF.');
  }

  const bytes = Uint8Array.from(
    decoded,
    value => value.charCodeAt(0)
  );

  const digest = await crypto.subtle.digest(
    'SHA-256',
    bytes
  );

  const actual = Array.from(
    new Uint8Array(digest),
    value => value.toString(16).padStart(2, '0')
  ).join('');

  if (actual !== state.pdf_sha256.toLowerCase()) {
    throw new Error('Certificate fingerprint differs.');
  }

  return new Blob(
    [bytes],
    {type: 'application/pdf'}
  );
}

function validateWorkspace(
  state: CertificateWorkspace,
  projectId: string
) {
  if (
    state.classification !== 'FICTIONAL_ACCEPTANCE_ONLY' ||
    state.project_id !== projectId ||
    state.production_authorized !== false ||
    state.actual_email_transmitted !== false ||
    !state.identity?.customer_name ||
    !state.consent_text ||
    !/^[a-f0-9]{64}$/i.test(state.context_digest) ||
    !Array.isArray(state.answer_fields) ||
    state.answer_fields.length !== 3 ||
    new Set(state.answer_fields).size !== 3 ||
    !state.answer_fields.every(
      field => Object.prototype.hasOwnProperty.call(
        questions, field
      )
    ) ||
    ![
      'CUSTOMER_ANSWERS_REQUIRED',
      'CUSTOMER_SIGNATURE_REQUIRED',
      'COMPLETED',
    ].includes(state.status) ||
    state.customer_signed !== (state.status === 'COMPLETED')
  ) {
    throw new Error(
      'Native certificate information could not be verified.'
    );
  }

  return state;
}

export function NativeCertificateSigning7996({
  api,
  projectId,
  onHeading,
}: {
  api: TechnicianApi6475;
  projectId: string;
  certificateId: string;
  certificateDigest: string;
  onHeading?: (heading: string) => void;
}) {
  const endpoint =
    'native-certificate/' +
    encodeURIComponent(projectId) + '/';

  const [state, setState] =
    useState<CertificateWorkspace | null>(null);

  const [answers, setAnswers] =
    useState<Record<string, Answer>>({});

  const [signature, setSignature] =
    useState<SignatureData | null>(null);

  const [reviewed, setReviewed] = useState(false);
  const [consent, setConsent] = useState(false);
  const [pdfUrl, setPdfUrl] = useState('');
  const [pdfLoaded, setPdfLoaded] = useState(false);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [uncertain, setUncertain] = useState(false);
  const [error, setError] = useState('');
  const [revision, setRevision] = useState(0);

  const inFlight = useRef(false);

  useEffect(() => {
    let active = true;

    setLoading(true);
    setError('');
    setState(null);
    setUncertain(false);
    setSignature(null);
    setReviewed(false);
    setConsent(false);

    void api<CertificateWorkspace>(endpoint)
      .then(value => {
        const next = validateWorkspace(value, projectId);

        if (active) {
          setState(next);
          setAnswers(next.answers || {});
        }
      })
      .catch(failure => {
        if (active) setError(errorMessage(failure));
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {
      active = false;
    };
  }, [api, endpoint, projectId, revision]);

  useEffect(() => {
    let active = true;
    let objectUrl = '';

    setPdfUrl('');
    setPdfLoaded(false);
    setReviewed(false);
    setConsent(false);
    setSignature(null);

    if (state?.pdf_base64) {
      void checkedPdf(state)
        .then(blob => {
          if (!active) return;

          objectUrl = URL.createObjectURL(blob);
          setPdfUrl(objectUrl);
        })
        .catch(failure => {
          if (active) setError(errorMessage(failure));
        });
    }

    return () => {
      active = false;

      if (objectUrl) {
        URL.revokeObjectURL(objectUrl);
      }
    };
  }, [state]);

  useEffect(() => {
    if (!state) return;

    onHeading?.(
      state.status === 'COMPLETED'
        ? 'COMPLETION CERTIFICATE SIGNED'
        : 'CUSTOMER SIGNATURE REQUIRED'
    );
  }, [state, onHeading]);

  async function perform(
    action: 'PREPARE' | 'SIGN',
    fields: Record<string, unknown>
  ) {
    if (!state || inFlight.current || uncertain) return;

    inFlight.current = true;

    setBusy(true);
    setError('');

    try {
      const value = await api<CertificateWorkspace>(
        endpoint,
        'POST',
        {
          action,
          context_digest: state.context_digest,
          ...fields,
        }
      );

      const next = validateWorkspace(value, projectId);

      if (
        (action === 'PREPARE' &&
          next.status !== 'CUSTOMER_SIGNATURE_REQUIRED') ||
        (action === 'SIGN' &&
          next.status !== 'COMPLETED')
      ) {
        throw new Error(
          'Certificate action requires confirmation.'
        );
      }

      setState(next);
      setAnswers(next.answers || {});
    } catch (failure) {
      setUncertain(true);
      setError(errorMessage(failure));
    } finally {
      inFlight.current = false;
      setBusy(false);
    }
  }

  const allAnswered = Boolean(
    state &&
    state.answer_fields.every(
      field =>
        answers[field] === 'Yes' ||
        answers[field] === 'No'
    )
  );

  const disabled = busy || uncertain || loading;

  return <section aria-label="Native Completion Certificate">

    <h3>Customer Completion Certificate</h3>

    {loading && <p role="status">
      Loading certificate signing...
    </p>}

    {error && <p role="alert" className="error">
      {error}
    </p>}

    {(uncertain || (!loading && !state)) && <button
      type="button"
      disabled={busy}
      onClick={() => setRevision(value => value + 1)}>
      Refresh certificate signing
    </button>}

    {state && <>

      <p><strong>Customer:</strong>{' '}
        {state.identity.customer_name}
      </p>

      <p><strong>Installation Manager:</strong>{' '}
        {state.identity.installation_manager}
      </p>

      <p><strong>Project:</strong>{' '}
        {state.identity.project_code}
      </p>

      {state.status === 'CUSTOMER_ANSWERS_REQUIRED' &&
        <fieldset disabled={disabled}>

          <legend>Customer satisfaction questions</legend>

          <p>Please ask the customer to answer each question.</p>

          {state.answer_fields.map(field =>
            <fieldset key={field} style={{
              margin: '12px 0',
              padding: '12px',
            }}>
              <legend>{questions[field]}</legend>

              {(['Yes', 'No'] as const).map(answer =>
                <label key={answer} style={{
                  display: 'inline-flex',
                  gap: '8px',
                  marginRight: '24px',
                }}>
                  <input
                    type="radio"
                    name={projectId + '-' + field}
                    value={answer}
                    checked={answers[field] === answer}
                    onChange={() => setAnswers(current => ({
                      ...current,
                      [field]: answer,
                    }))}
                  />
                  {answer}
                </label>
              )}
            </fieldset>
          )}

          <button
            type="button"
            disabled={disabled || !allAnswered}
            onClick={() => void perform('PREPARE', {
              answers,
            })}>
            {busy
              ? 'Preparing...'
              : 'Prepare Certificate for Signature'}
          </button>

        </fieldset>
      }

      {state.status === 'CUSTOMER_SIGNATURE_REQUIRED' &&
        <div className="veridian-guide-banner veridian-guide-banner--info">
          <strong>Action Required: Customer Signature</strong>
          <p>Review the certificate below, then complete the customer
             signature and consent section immediately after the PDF.</p>
        </div>
      }

      {state.status === 'COMPLETED' &&
        state.customer_signed && <div
          className="veridian-notification--completed">

          <h3>Completion Certificate Signed</h3>

          <ManagerFinalReceipt8304
            key={projectId}
            api={api}
            projectId={projectId}
          />


          <p>The customer's signature and completed
             certificate have been permanently retained.</p>

          <p>Development acceptance only.
             No actual email has been transmitted.</p>

        </div>
      }

      {state.pdf_base64 && <>
        {pdfUrl ? <>
          <p>
            <a
              href={pdfUrl}
              target="_blank"
              rel="noopener noreferrer">
              Open Completion Certificate
            </a>
            {' | '}
            <a
              href={pdfUrl}
              download={
                state.identity.project_code +
                '-Completion-Certificate.pdf'
              }>
              Download Completion Certificate
            </a>
          </p>

          <iframe
            title="Customer Completion Certificate"
            src={pdfUrl}
            onLoad={() => setPdfLoaded(true)}
            style={{
              display: 'block',
              width: '100%',
              height: 'min(78vh, 900px)',
              minHeight: '420px',
              border: '1px solid #829DAA',
            }}
          />
        </> : <p role="status">
          Preparing certificate display...
        </p>}
      </>}

      {state.status === 'CUSTOMER_SIGNATURE_REQUIRED' &&
        pdfUrl && <fieldset disabled={disabled}>

          <legend>Customer signature</legend>

          <p>The customer must personally review and sign
             the populated Completion Certificate.</p>

          <label style={{
            display: 'flex',
            gap: '10px',
            margin: '16px 0',
          }}>
            <input
              type="checkbox"
              checked={reviewed}
              disabled={!pdfLoaded || disabled}
              onChange={event =>
                setReviewed(event.target.checked)
              }
            />
            I have reviewed the Completion Certificate
            and confirm my recorded answers.
          </label>

          <NativeSignaturePad7339
            key={state.document_id || projectId}
            label="Customer Signature"
            disabled={disabled || !reviewed}
            onChange={setSignature}
          />

          <label style={{
            display: 'flex',
            gap: '10px',
            margin: '16px 0',
          }}>
            <input
              type="checkbox"
              checked={consent}
              disabled={disabled || !reviewed}
              onChange={event =>
                setConsent(event.target.checked)
              }
            />
            {state.consent_text}
          </label>

          <button
            type="button"
            disabled={
              disabled ||
              !pdfLoaded ||
              !reviewed ||
              !consent ||
              !signature ||
              !state.document_id ||
              !state.pdf_sha256
            }
            onClick={() => void perform('SIGN', {
              document_id: state.document_id,
              reviewed_pdf_sha256: state.pdf_sha256,
              review_confirmed: reviewed,
              consent,
              signature,
            })}>
            {busy ? 'Saving signature...' : 'Sign Document'}
          </button>

        </fieldset>
      }



    </>}

  </section>;
}