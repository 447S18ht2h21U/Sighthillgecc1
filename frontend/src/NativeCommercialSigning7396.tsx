import { useEffect, useRef, useState } from 'react';

import { NativeSignaturePad7339 } from './NativeSignaturePad7339';
import type { SignatureData } from './NativeSignaturePad7339';
import type { ReviewDocument } from './NativeDocumentSigning7336';

import './NativeSigning7339.css';
import './NativeDocumentSigning7346.css';

type API = <T>(
  path: string,
  method?: string,
  data?: unknown
) => Promise<T>;

type SigningStage =
  'NOT_STARTED' |
  'CREATED' |
  'DOCUMENT_REVIEWED' |
  'CUSTOMER_SIGNED' |
  'GECC_SIGNED' |
  'COMPLETED';

type Session = {
  session_id: string | null;
  state: SigningStage;
};

type SigningDocument = ReviewDocument & {
  kind: string;
  available: boolean;
  signedPdfUrl: string | null;
  session: Session;
};

type Workspace = {
  package_id: string;
  package_digest: string;
  project_id: string;
  project_number: string;
  documents: SigningDocument[];
  all_documents_completed: boolean;
  development_only: boolean;
  installation_authorized: boolean;
};

type Responsibility = {
  project_id: string;
  project_number: string;
  customer_name: string;
  installation_address: string;
  package_id: string;
  document_count: number;
  completed_documents: number;
  all_documents_completed: boolean;
};

type Inventory = {
  action_required: Responsibility[];
  completed: Responsibility[];
  unavailable_packages: number;
  development_only: boolean;
  installation_authorized: boolean;
};

function message(error: unknown): string {
  return error instanceof Error
    ? error.message
    : 'Unable to complete the requested action.';
}

function signingPath(packageId: string): string {
  return `native-commercial-signing/${packageId}/`;
}

function DocumentTransaction({
  api,
  workspace,
  document,
  onChanged,
  onBack,
}: {
  api: API;
  workspace: Workspace;
  document: SigningDocument;
  onChanged: () => Promise<void>;
  onBack: () => void;
}) {
  const [signature, setSignature] =
    useState<SignatureData | null>(null);

  const [consent, setConsent] = useState(false);
  const [reviewed, setReviewed] = useState(false);
  const [loaded, setLoaded] = useState<number[]>([]);
  const [pageError, setPageError] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [showReview, setShowReview] = useState(false);
  const [recoveryRequired, setRecoveryRequired] =
    useState(false);

  const running = useRef(false);

  const state = document.session.state;

  const path = signingPath(workspace.package_id)
    + `documents/${document.documentId}/`;

  const allPagesLoaded =
    document.pages.length > 0 &&
    document.pages.every(page =>
      loaded.includes(page.number)
    );

  const reviewStage =
    state === 'NOT_STARTED' ||
    state === 'CREATED';

  useEffect(() => {
    setSignature(null);
    setConsent(false);
    setReviewed(false);
    setShowReview(false);
  }, [state]);

  async function execute(
    operation: () => Promise<unknown>
  ) {
    if (running.current || recoveryRequired) return;

    running.current = true;

    setBusy(true);
    setError('');

    try {
      await operation();
      await onChanged();
    } catch (failure) {
      setError(message(failure));

      // A request may have succeeded before its response
      // was interrupted. Recover the server state first.

      try {
        await onChanged();
      } catch {
        setRecoveryRequired(true);
      }
    } finally {
      running.current = false;
      setBusy(false);
    }
  }

  const binding = {
    package_digest: workspace.package_digest,
    document_sha256: document.sha256,
    session_id: document.session.session_id,
  };

  function advance(
    stage: string,
    payload: unknown
  ) {
    return api<Session>(
      path + 'advance/',
      'POST',
      {
        ...binding,
        stage,
        payload,
      }
    );
  }

  function confirmSignature() {
    if (!signature || !consent || busy) return;

    const stage = state === 'DOCUMENT_REVIEWED'
      ? 'CUSTOMER_SIGNED'
      : 'GECC_SIGNED';

    void execute(() =>
      advance(stage, {
        signature,
        consent: true,
      })
    );
  }

  const customerSigning =
    state === 'DOCUMENT_REVIEWED';

  const representativeSigning =
    state === 'CUSTOMER_SIGNED';

  return (
    <section
      className="native-signing-page"
      aria-label="Customer document signing"
    >
      <div className="native-test-notice">
        DEVELOPMENT TEST - FICTIONAL DOCUMENT
      </div>

      <button
        type="button"
        className="native-secondary"
        disabled={busy}
        onClick={onBack}
      >
        Return to document list
      </button>

      <section className="native-document">
        <h2>{document.documentName}</h2>

        <dl className="native-document-identity">
          <dt>Project number</dt>
          <dd>{document.projectNumber}</dd>

          <dt>Customer</dt>
          <dd>{document.customerName}</dd>

          <dt>Installation address</dt>
          <dd>{document.installationAddress}</dd>

          <dt>Document version</dt>
          <dd>{document.version}</dd>
        </dl>
      </section>

      {(reviewStage || showReview) && (
        <section className="native-document">
          <h2>Review Document</h2>

          <p>Please review every page before signing.</p>

          {document.pages.map(page => (
            <div
              key={page.number}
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
                  onLoad={() => setLoaded(previous =>
                    previous.includes(page.number)
                      ? previous
                      : [...previous, page.number]
                  )}
                  onError={() => setPageError(true)}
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

          {pageError && (
            <p role="alert">
              A document page could not be loaded.
              Return to the document list and try again.
            </p>
          )}

          {state === 'NOT_STARTED' && (
            <button
              type="button"
              className="native-primary"
              disabled={busy || recoveryRequired ||
                pageError || !allPagesLoaded}
              onClick={() => void execute(() =>
                api<Session>(
                  path + 'open/',
                  'POST',
                  {
                    package_digest: workspace.package_digest,
                  }
                )
              )}
            >
              Begin Document Review
            </button>
          )}

          {state === 'CREATED' && (
            <>
              <label>
                <input
                  type="checkbox"
                  checked={reviewed}
                  disabled={busy || pageError ||
                    !allPagesLoaded}
                  onChange={event =>
                    setReviewed(event.target.checked)
                  }
                />
                I have reviewed this document.
              </label>

              <button
                type="button"
                className="native-primary"
                disabled={busy || recoveryRequired ||
                  !reviewed || pageError ||
                  !allPagesLoaded}
                onClick={() => void execute(() =>
                  advance(
                    'DOCUMENT_REVIEWED',
                    {reviewed: true}
                  )
                )}
              >
                Sign Document
              </button>
            </>
          )}

          {!reviewStage && (
            <button
              type="button"
              className="native-secondary"
              onClick={() => setShowReview(false)}
            >
              Return to signing
            </button>
          )}
        </section>
      )}

      {!showReview &&
        (customerSigning || representativeSigning) && (
          <>
            <button
              type="button"
              className="native-secondary"
              disabled={busy}
              onClick={() => {
                setSignature(null);
                setConsent(false);
                setShowReview(true);
              }}
            >
              Review Document Again
            </button>

            {representativeSigning && (
              <div className="native-signer-confirmed">
                Customer signature retained.
                Please return the device to the GECC representative.
              </div>
            )}

            <section className="native-document">
              <h2>
                {customerSigning
                  ? 'Customer'
                  : 'GECC representative'}
              </h2>

              <p>
                {customerSigning
                  ? document.customerName
                  : document.geccSignerName}
              </p>

              <p>
                Only the identified signer should draw
                their own signature.
              </p>
            </section>

            <NativeSignaturePad7339
              key={document.documentId + ':' + state}
              label={customerSigning
                ? 'Customer signature'
                : 'GECC representative signature'}
              disabled={busy || recoveryRequired}
              onChange={setSignature}
            />

            <section className="native-confirmations">
              <label>
                <input
                  type="checkbox"
                  checked={consent}
                  disabled={busy || recoveryRequired}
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
              disabled={busy || recoveryRequired ||
                !signature || !consent}
              onClick={confirmSignature}
            >
              Confirm Signature
            </button>
          </>
        )}

      {state === 'GECC_SIGNED' && (
        <section className="native-document">
          <h2>Both signatures retained</h2>

          <p>
            Complete this document to retain the signed PDF.
          </p>

          <button
            type="button"
            className="native-primary"
            disabled={busy || recoveryRequired}
            onClick={() => void execute(() =>
              api<Session>(
                path + 'complete/',
                'POST',
                binding
              )
            )}
          >
            Complete Document
          </button>
        </section>
      )}

      {state === 'COMPLETED' && (
        <section className="native-success">
          <h2>Document Signing Complete</h2>

          <p>
            Both signatures and the signed document
            have been retained by VERIDIAN.
          </p>

          {document.signedPdfUrl && (
            <a
              className="native-pdf-link"
              href={document.signedPdfUrl}
              target="_blank"
              rel="noopener noreferrer"
            >
              Open Signed PDF
            </a>
          )}

          <button
            type="button"
            className="native-primary"
            onClick={onBack}
          >
            Continue to document list
          </button>
        </section>
      )}

      {busy && <p role="status">Saving signing progress...</p>}

      {error && <p role="alert" className="error">{error}</p>}

      {recoveryRequired && (
        <p role="alert">
          Signing progress could not be confirmed.
          Return to the document list to recover the current record.
        </p>
      )}

      <p className="muted">
        Confirmed signing stages are retained by the server.
        Leaving this screen does not cancel a recorded signature.
      </p>
    </section>
  );
}

function PackageWorkspace({
  api,
  packageId,
  onBack,
}: {
  api: API;
  packageId: string;
  onBack: () => void;
}) {
  const [workspace, setWorkspace] =
    useState<Workspace | null>(null);

  const [selected, setSelected] =
    useState<string | null>(null);

  const [error, setError] = useState('');
  const [loading, setLoading] = useState(true);

  const active = useRef(true);

  async function refresh() {
    const current = await api<Workspace>(
      signingPath(packageId)
    );

    if (
      current.package_id !== packageId ||
      current.development_only !== true ||
      current.installation_authorized !== false
    ) {
      throw new Error(
        'Signing workspace identity requires review.'
      );
    }

    if (active.current) {
      setWorkspace(current);
      setError('');
    }
  }

  useEffect(() => {
    active.current = true;

    refresh()
      .catch(failure => {
        if (active.current) setError(message(failure));
      })
      .finally(() => {
        if (active.current) setLoading(false);
      });

    return () => {active.current = false;};
  }, [api, packageId]);

  const document = workspace?.documents.find(
    item => item.documentId === selected
  );

  if (workspace && document) {
    return (
      <DocumentTransaction
        key={document.documentId}
        api={api}
        workspace={workspace}
        document={document}
        onChanged={refresh}
        onBack={() => {
          setSelected(null);
          void refresh().catch(failure => {
            setWorkspace(null);
            setError(message(failure));
          });
        }}
      />
    );
  }

  return (
    <section className="native-signing-page">
      <button
        type="button"
        className="native-secondary"
        onClick={onBack}
      >
        Return to signing responsibilities
      </button>

      <h2>Customer Documents</h2>

      {loading && <p role="status">Checking signing records...</p>}

      {error && <p role="alert" className="error">{error}</p>}

      {workspace && (
        <>
          <div className="native-test-notice">
            DEVELOPMENT TEST - FICTIONAL DOCUMENTS
          </div>

          <p><strong>Project:</strong> {workspace.project_number}</p>

          <p>
            Review and sign each document separately.
            The customer signs before the GECC representative.
          </p>

          {workspace.documents.map((item, index) => (
            <section
              key={item.documentId}
              className="native-document"
            >
              <h3>{index + 1}. {item.documentName}</h3>

              {item.session.state === 'COMPLETED' ? (
                <>
                  <p>Signing complete.</p>

                  {item.signedPdfUrl && (
                    <a
                      className="native-pdf-link"
                      href={item.signedPdfUrl}
                      target="_blank"
                      rel="noopener noreferrer"
                    >
                      Open Signed PDF
                    </a>
                  )}
                </>
              ) : item.available ? (
                <button
                  type="button"
                  className="native-primary"
                  onClick={() => setSelected(item.documentId)}
                >
                  {item.session.state === 'NOT_STARTED'
                    ? 'Review and Sign Document'
                    : 'Continue Signing'}
                </button>
              ) : (
                <p>Complete the preceding document first.</p>
              )}
            </section>
          ))}

          {workspace.all_documents_completed && (
            <section className="native-success">
              <h2>Commercial Signing Complete</h2>

              <p>All customer documents have been signed.</p>

              <p>
                Installation authorization remains a
                separate responsibility.
              </p>

              <button
                type="button"
                className="native-primary"
                onClick={onBack}
              >
                Return to signing responsibilities
              </button>
            </section>
          )}
        </>
      )}
    </section>
  );
}

export function NativeCommercialSigning7396({
  api,
}: {
  api: API;
}) {
  const [inventory, setInventory] =
    useState<Inventory | null>(null);

  const [packageId, setPackageId] =
    useState<string | null>(null);

  const [revision, setRevision] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    let active = true;

    setLoading(true);
    setInventory(null);
    setError('');

    api<Inventory>('native-commercial-signing-inventory/')
      .then(result => {
        if (
          result.development_only !== true ||
          result.installation_authorized !== false
        ) {
          throw new Error(
            'Signing inventory requires reconciliation.'
          );
        }

        if (active) setInventory(result);
      })
      .catch(failure => {
        if (active) setError(message(failure));
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {active = false;};
  }, [api, revision]);

  if (packageId) {
    return (
      <PackageWorkspace
        key={packageId}
        api={api}
        packageId={packageId}
        onBack={() => {
          setPackageId(null);
          setRevision(value => value + 1);
        }}
      />
    );
  }

  function responsibility(item: Responsibility) {
    return (
      <article
        key={item.package_id}
        className="sales-recent-project-5960b"
      >
        <div>
          <strong>{item.customer_name}</strong>
          <p>{item.project_number}</p>
          <p>{item.installation_address}</p>

          <p>
            {item.completed_documents} of {item.document_count}
            {' '}documents signed
          </p>
        </div>

        <button
          type="button"
          className="quiet"
          onClick={() => setPackageId(item.package_id)}
        >
          {item.all_documents_completed
            ? 'Review Signed Documents'
            : 'Review and Sign Documents'}
        </button>
      </article>
    );
  }

  return (
    <section aria-label="Customer signing responsibilities">
      <h2>Customer Document Signing</h2>

      <p className="muted">
        Fictional development signing responsibilities only.
      </p>

      <button
        type="button"
        className="quiet"
        disabled={loading}
        onClick={() => setRevision(value => value + 1)}
      >
        Refresh signing responsibilities
      </button>

      {loading && <p role="status">Checking signing responsibilities...</p>}

      {error && (
        <p role="alert" className="error">
          Signing responsibilities could not be checked. {error}
        </p>
      )}

      {inventory && (
        <>
          <section className="veridian-notification--action-required">
            <h3>
              Action Required ({inventory.action_required.length})
            </h3>

            {inventory.action_required.length === 0
              ? <p>No customer documents ready for signing.</p>
              : inventory.action_required.map(responsibility)}
          </section>

          {inventory.unavailable_packages > 0 && (
            <section className="veridian-notification--awaiting-others">
              <h3>Not Ready for Signing</h3>

              <p>
                {inventory.unavailable_packages} project(s)
                require approval or reconciliation.
              </p>
            </section>
          )}

          <details className="veridian-notification--completed">
            <summary>
              Completed ({inventory.completed.length})
            </summary>

            {inventory.completed.length === 0
              ? <p>No completed signing responsibilities.</p>
              : inventory.completed.map(responsibility)}
          </details>
        </>
      )}
    </section>
  );
}
