import { useEffect, useState } from 'react';
import { NativeSignaturePad7339 } from './NativeSignaturePad7339';
import type { SignatureData } from './NativeSignaturePad7339';
import './NativeSigning7339.css';
import './NativeDocumentSigning7346.css';

export type ReviewDocument = {
  documentId: string;
  documentName: string;
  version: string;
  projectNumber: string;
  customerName: string;
  installationAddress: string;
  geccSignerName: string;
  pdfUrl: string;
  sha256: string;
  pages: {
    number: number;
    url: string;
  }[];
  fictional: boolean;
};

export type CapturedSigning = {
  documentId: string;
  documentSha256: string;
  documentVersion: string;
  presentedAt: string;
  customer: {
    name: string;
    signature: SignatureData;
    signedAt: string;
    consent: true;
  };
  gecc: {
    name: string;
    signature: SignatureData;
    signedAt: string;
    consent: true;
  };
};

type Props = {
  document: ReviewDocument;
  onComplete: (capture: CapturedSigning) => void;
};

type Stage = 'review' | 'customer' | 'gecc' | 'complete';

type CustomerCapture = CapturedSigning['customer'];

function easternDate(): string {
  return new Intl.DateTimeFormat('en-US', {
    dateStyle: 'long',
    timeZone: 'America/New_York',
  }).format(new Date());
}

export function NativeDocumentSigning7346({
  document,
  onComplete,
}: Props) {
  const [stage, setStage] = useState<Stage>('review');
  const [loadedPages, setLoadedPages] = useState<number[]>([]);
  const [reviewed, setReviewed] = useState(false);
  const [consent, setConsent] = useState(false);
  const [signature, setSignature] = useState<SignatureData | null>(null);
  const [customer, setCustomer] = useState<CustomerCapture | null>(null);
  const [presentedAt, setPresentedAt] = useState<string | null>(null);
  const [error, setError] = useState('');
  const [generation, setGeneration] = useState(0);

  const allPagesLoaded =
    document.pages.length > 0 &&
    document.pages.every(page => loadedPages.includes(page.number));

  useEffect(() => {
    if (allPagesLoaded && !presentedAt) {
      setPresentedAt(new Date().toISOString());
    }
  }, [allPagesLoaded, presentedAt]);

  useEffect(() => {
    window.scrollTo(0, 0);
  }, [stage]);

  function returnToReview() {
    setSignature(null);
    setCustomer(null);
    setConsent(false);
    setReviewed(false);
    setPresentedAt(null);
    setLoadedPages([]);
    setGeneration(value => value + 1);
    setStage('review');
  }

  function beginSigning() {
    if (!allPagesLoaded || !reviewed || !presentedAt || error) return;

    setSignature(null);
    setConsent(false);
    setStage('customer');
  }

  function confirmSignature() {
    if (!signature || !consent || !presentedAt) return;

    const signedAt = new Date().toISOString();

    if (stage === 'customer') {
      setCustomer({
        name: document.customerName,
        signature,
        signedAt,
        consent: true,
      });

      setSignature(null);
      setConsent(false);
      setGeneration(value => value + 1);
      setStage('gecc');
      return;
    }

    if (stage === 'gecc' && customer) {
      onComplete({
        documentId: document.documentId,
        documentSha256: document.sha256,
        documentVersion: document.version,
        presentedAt,
        customer,
        gecc: {
          name: document.geccSignerName,
          signature,
          signedAt,
          consent: true,
        },
      });

      setStage('complete');
    }
  }

  return (
    <main className="native-signing-page">
      <header className="native-brand">
        <h1>VERIDIAN</h1>
        <p>Every Record. Every Decision. Every Step.</p>
      </header>

      {document.fictional && (
        <div className="native-test-notice">
          DEVELOPMENT TEST - FICTIONAL DOCUMENT
        </div>
      )}

      <section className="native-document">
        <h2>
          {stage === 'review'
            ? 'Review Document'
            : stage === 'complete'
            ? 'Signing Complete'
            : 'Sign Document'}
        </h2>

        <dl className="native-document-identity">
          <dt>Document</dt>
          <dd>{document.documentName}</dd>

          <dt>Project number</dt>
          <dd>{document.projectNumber}</dd>

          <dt>Customer</dt>
          <dd>{document.customerName}</dd>

          <dt>Installation address</dt>
          <dd>{document.installationAddress}</dd>

          <dt>Date</dt>
          <dd>{easternDate()}</dd>

          <dt>Document version</dt>
          <dd>{document.version}</dd>
        </dl>
      </section>

      {stage === 'review' && (
        <>
          <section className="native-document">
            <h2>Actual document</h2>

            <p>
              Please review every page before signing.
              Tap a page to view it at full size.
            </p>

            {document.pages.map(page => (
              <div
                key={`${generation}-${page.number}`}
                className="native-review-page"
              >
                <a
                  href={page.url}
                  target="_blank"
                  rel="noopener noreferrer"
                >
                  <img
                    src={page.url}
                    alt={`Actual document page ${page.number}`}
                    onLoad={() => setLoadedPages(previous =>
                      previous.includes(page.number)
                        ? previous
                        : [...previous, page.number]
                    )}
                    onError={() =>
                      setError('Document page failed to load.')
                    }
                  />
                </a>

                <p>
                  Page {page.number} of {document.pages.length}
                </p>
              </div>
            ))}

            <a
              className="native-pdf-link"
              href={document.pdfUrl}
              target="_blank"
              rel="noopener noreferrer"
            >
              Open Actual PDF
            </a>

            <p>
              Review the PDF directly if you need to enlarge
              the document or read its text.
            </p>
          </section>

          <section className="native-confirmations">
            <label>
              <input
                type="checkbox"
                checked={reviewed}
                disabled={!allPagesLoaded || !!error}
                onChange={event =>
                  setReviewed(event.target.checked)
                }
              />
              I have reviewed this document.
            </label>
          </section>

          <button
            type="button"
            className="native-primary"
            disabled={!reviewed || !allPagesLoaded ||
              !presentedAt || !!error}
            onClick={beginSigning}
          >
            Sign Document
          </button>
        </>
      )}

      {(stage === 'customer' || stage === 'gecc') && (
        <>
          <button
            type="button"
            className="native-secondary native-full-width"
            onClick={returnToReview}
          >
            Review Document Again
          </button>

          {stage === 'gecc' && (
            <div className="native-signer-confirmed">
              Customer signature captured.
              Please return the device to the GECC representative.
            </div>
          )}

          <section className="native-document">
            <h2>
              {stage === 'customer'
                ? 'Customer'
                : 'GECC representative'}
            </h2>

            <p>
              {stage === 'customer'
                ? document.customerName
                : document.geccSignerName}
            </p>

            <p>
              Only the identified signer should draw
              their own signature.
            </p>
          </section>

          <NativeSignaturePad7339
            key={`${stage}-${generation}`}
            label={stage === 'customer'
              ? 'Customer signature'
              : 'GECC representative signature'}
            onChange={setSignature}
          />

          <section className="native-confirmations">
            <label>
              <input
                type="checkbox"
                checked={consent}
                onChange={event =>
                  setConsent(event.target.checked)
                }
              />
              I have reviewed this document and intend
              to sign it electronically for this fictional test.
            </label>
          </section>

          <button
            type="button"
            className="native-primary"
            disabled={!signature || !consent}
            onClick={confirmSignature}
          >
            Confirm Signature
          </button>

          <button
            type="button"
            className="native-secondary native-full-width native-cancel"
            onClick={returnToReview}
          >
            Cancel
          </button>

          <p className="native-help">
            Returning to document review clears unfinished
            signature capture.
          </p>
        </>
      )}

      {stage === 'complete' && (
        <section className="native-success" role="status">
          <h2>Both signatures captured</h2>
          <p>Customer and GECC signatures recorded separately.</p>
          <p>Document identity and fingerprint retained in memory.</p>
          <p>
            This development test does not yet transmit
            or permanently store signatures.
          </p>

          <button
            type="button"
            className="native-primary"
            onClick={returnToReview}
          >
            Start Another Test
          </button>
        </section>
      )}

      {error && <p role="alert">{error}</p>}

      <footer>Green Energy Contracting Corporation</footer>
    </main>
  );
}
