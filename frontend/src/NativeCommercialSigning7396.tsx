import { useEffect, useRef, useState } from 'react';

import { NativeSignaturePad7339 } from './NativeSignaturePad7339';
import type { SignatureData } from './NativeSignaturePad7339';

import './NativeSigning7339.css';
import './NativeDocumentSigning7346.css';

type API = <T>(
  path: string,
  method?: string,
  data?: unknown
) => Promise<T>;

type DocumentItem = {
  kind: string;
  label: string;
  document_id: string;
  document_sha256: string;
  page_count: number;
  signature_count: number;
  consent_version: string | null;
  status: string;
  next_action: string | null;
  session_id: string | null;
  action_available: boolean;
};

type Workspace = {
  package_id: string;
  package_digest: string;
  project_id: string;
  project_code: string;
  documents: DocumentItem[];
  commercial_completed: boolean;
  distribution_prepared: boolean;
  development_only: boolean;
  production_authorized: boolean;
};

type Inventory = {
  action_required: Workspace[];
  completed: Workspace[];
  development_only: boolean;
};

type Distribution = {
  status: string;
  actual_email_transmitted: boolean;
  customer_delivery_verified: boolean;
};

function message(error: unknown): string {
  return error instanceof Error
    ? error.message
    : 'Unable to complete the requested action.';
}

const inventoryPath = 'approved-commercial-signing/';

function packagePath(id: string): string {
  return `${inventoryPath}${id}/`;
}

function documentPath(
  workspace: Workspace,
  document: DocumentItem
): string {
  return `${packagePath(workspace.package_id)}documents/${document.document_id}/`;
}

function documentComplete(document: DocumentItem): boolean {
  return document.status === 'COMPLETED'
    || document.status === 'ISSUED';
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
  document: DocumentItem;
  onChanged: (value: Workspace) => void;
  onBack: () => void;
}) {
  const [signature, setSignature] = useState<SignatureData | null>(null);
  const [consent, setConsent] = useState(false);
  const [reviewed, setReviewed] = useState(false);
  const [page, setPage] = useState(1);
  const [loaded, setLoaded] = useState<number[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');

  const inFlight = useRef(false);

  const path = documentPath(workspace, document);

  const complete = documentComplete(document);

  const next = document.next_action;

  const customer = next === 'CUSTOMER_SIGNED';
  const associate = next === 'GECC_SIGNED';

  const signatureRequired = customer || associate;

  const reviewRequired =
    next === 'DOCUMENT_REVIEWED'
    || document.kind === 'INVOICE';

  const allPagesReviewed =
    loaded.length === document.page_count;

  useEffect(() => {
    setSignature(null);
    setConsent(false);
    setReviewed(false);
  }, [document.status, document.next_action]);

  async function perform(
    action: string,
    fields: Record<string, unknown> = {}
  ) {
    if (inFlight.current) return;

    inFlight.current = true;
    setBusy(true);
    setError('');

    try {
      const result = await api<Workspace>(
        `${path}action/`,
        'POST',
        {
          action,
          package_digest: workspace.package_digest,
          document_sha256: document.document_sha256,
          ...fields,
        }
      );

      onChanged(result);

    } catch (failure) {
      setError(message(failure));

    } finally {
      inFlight.current = false;
      setBusy(false);
    }
  }

  return (
    <section aria-label={document.label}>
      <button
        type="button"
        className="quiet"
        disabled={busy}
        onClick={onBack}
      >
        Back to Commercial Documents
      </button>

      <h2>{document.label}</h2>
      <p><strong>Project:</strong> {workspace.project_code}</p>

      <p className="muted">
        Fictional development signing only.
      </p>

      {error && <p role="alert" className="error">{error}</p>}

      {complete ? (
        <section className="veridian-notification--completed">
          <h3>
            {document.kind === 'INVOICE'
              ? 'Invoice Issued'
              : 'Signatures Completed'}
          </h3>

          <a className="native-pdf-link"
             href={`/api/${path}download/`}>
            Download {document.label}
          </a>
        </section>
      ) : (
        <>
          <figure className="native-review-page">
            <img
              key={page}
              src={`/api/${path}pages/${page}/`}
              alt={`${document.label}, page ${page}`}
              onLoad={() => setLoaded(previous =>
                previous.includes(page)
                  ? previous
                  : [...previous, page]
              )}
              onError={() => setError(
                'The document page could not be displayed.'
              )}
            />
            <figcaption>
              Page {page} of {document.page_count}
            </figcaption>
          </figure>

          <div className="native-signature-actions">
            <button
              type="button"
              className="quiet"
              disabled={busy || page <= 1}
              onClick={() => setPage(value => value - 1)}
            >
              Previous Page
            </button>

            <button
              type="button"
              className="quiet"
              disabled={busy || page >= document.page_count}
              onClick={() => setPage(value => value + 1)}
            >
              Next Page
            </button>
          </div>

          {document.action_available && (
            <section>
              {document.status === 'NOT_STARTED'
                && document.kind !== 'INVOICE' && (
                <button
                  type="button"
                  disabled={busy}
                  onClick={() => void perform('OPEN')}
                >
                  Review Document
                </button>
              )}

              {reviewRequired && (
                <>
                  {!allPagesReviewed && (
                    <p>Display every page before confirming review.</p>
                  )}

                  <label>
                    <input
                      type="checkbox"
                      checked={reviewed}
                      disabled={busy || !allPagesReviewed}
                      onChange={event =>
                        setReviewed(event.target.checked)
                      }
                    />
                    {' '}I have reviewed this document.
                  </label>

                  <button
                    type="button"
                    disabled={busy || !reviewed || !allPagesReviewed}
                    onClick={() => {
                      if (document.kind === 'INVOICE') {
                        void perform('ISSUE', {reviewed: true});
                      } else {
                        void perform('ADVANCE', {
                          session_id: document.session_id,
                          stage: 'DOCUMENT_REVIEWED',
                          payload: {reviewed: true},
                        });
                      }
                    }}
                  >
                    {document.kind === 'INVOICE'
                      ? 'Confirm and Issue Invoice'
                      : 'Confirm Document Review'}
                  </button>
                </>
              )}

              {signatureRequired && (
                <>
                  <h3>
                    {customer
                      ? 'Customer Signature'
                      : 'Sales Associate Signature'}
                  </h3>

                  <p>
                    {customer
                      ? 'The customer must personally sign this document.'
                      : 'The assigned Sales Associate must personally sign.'}
                  </p>

                  <NativeSignaturePad7339
                    key={`${document.document_id}-${next}`}
                    label={customer
                      ? 'Customer Signature'
                      : 'Sales Associate Signature'}
                    disabled={busy}
                    onChange={setSignature}
                  />

                  <label>
                    <input
                      type="checkbox"
                      checked={consent}
                      disabled={busy}
                      onChange={event =>
                        setConsent(event.target.checked)
                      }
                    />
                    {' '}I consent to sign this fictional document electronically.
                  </label>

                  <button
                    type="button"
                    disabled={busy || !signature || !consent}
                    onClick={() => void perform('ADVANCE', {
                      session_id: document.session_id,
                      stage: next,
                      payload: {
                        signature,
                        consent: true,
                        consent_version: document.consent_version,
                      },
                    })}
                  >
                    Confirm Signature
                  </button>
                </>
              )}

              {next === 'COMPLETED' && (
                <button
                  type="button"
                  disabled={busy}
                  onClick={() => void perform('COMPLETE', {
                    session_id: document.session_id,
                  })}
                >
                  Complete Document
                </button>
              )}
            </section>
          )}

          {!document.action_available && (
            <p className="veridian-notification--awaiting-others">
              Complete the preceding document first.
            </p>
          )}
        </>
      )}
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
  const [workspace, setWorkspace] = useState<Workspace | null>(null);
  const [documentId, setDocumentId] = useState<string | null>(null);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const [distributed, setDistributed] = useState(false);

  const inFlight = useRef(false);

  useEffect(() => {
    let active = true;

    api<Workspace>(packagePath(packageId))
      .then(result => {
        if (active) setWorkspace(result);
      })
      .catch(failure => {
        if (active) setError(message(failure));
      });

    return () => {active = false;};
  }, [api, packageId]);

  async function distribute() {
    if (!workspace || inFlight.current) return;

    inFlight.current = true;
    setBusy(true);
    setError('');

    try {
      const result = await api<Distribution>(
        `${packagePath(packageId)}distribution/`,
        'POST',
        {package_digest: workspace.package_digest}
      );

      if (result.status !== 'SIMULATED_ACCEPTED'
          || result.actual_email_transmitted !== false
          || result.customer_delivery_verified !== false) {
        throw new Error('Email simulation requires reconciliation.');
      }

      setDistributed(true);

      setWorkspace(await api<Workspace>(
        packagePath(packageId)
      ));

    } catch (failure) {
      setError(message(failure));

    } finally {
      inFlight.current = false;
      setBusy(false);
    }
  }

  const selected = workspace?.documents.find(
    item => item.document_id === documentId
  );

  if (workspace && selected) {
    return (
      <DocumentTransaction
        key={selected.document_id}
        api={api}
        workspace={workspace}
        document={selected}
        onChanged={setWorkspace}
        onBack={() => setDocumentId(null)}
      />
    );
  }

  return (
    <section aria-label="Commercial documents">
      <button
        type="button"
        className="quiet"
        disabled={busy}
        onClick={onBack}
      >
        Back to Signing Responsibilities
      </button>

      <h2>Commercial Documents</h2>

      {error && <p role="alert" className="error">{error}</p>}

      {!workspace && !error && (
        <p role="status">Loading commercial documents...</p>
      )}

      {workspace && (
        <>
          <p><strong>Project:</strong> {workspace.project_code}</p>

          {workspace.documents.map((document, index) => (
            <article
              key={document.document_id}
              className="sales-recent-project-5960b"
            >
              <div>
                <h3>{index + 1}. {document.label}</h3>

                <p>
                  {document.signature_count === 0
                    ? 'No signatures required'
                    : `${document.signature_count} signature(s) required`}
                </p>

                <p>
                  {documentComplete(document)
                    ? 'Completed'
                    : document.action_available
                      ? 'Action Required'
                      : 'Awaiting preceding document'}
                </p>
              </div>

              <button
                type="button"
                className="quiet"
                disabled={
                  busy || (!document.action_available
                    && !documentComplete(document))
                }
                onClick={() => setDocumentId(document.document_id)}
              >
                {documentComplete(document)
                  ? 'Review Completed Document'
                  : document.kind === 'INVOICE'
                    ? 'Review Invoice'
                    : 'Review and Sign'}
              </button>
            </article>
          ))}

          {workspace.commercial_completed && (
            <section className="veridian-notification--completed">
              <h3>Commercial Documents Completed</h3>

              <p>All three required signatures have been retained.</p>

              {distributed ? (
                <p role="status">
                  Email simulation completed. No actual email sent.
                </p>
              ) : (
                <button
                  type="button"
                  disabled={busy}
                  onClick={() => void distribute()}
                >
                  {workspace.distribution_prepared
                    ? 'Verify Email Simulation'
                    : 'Simulate Document Distribution'}
                </button>
              )}

              <p className="muted">
                Development only. Customer delivery has not been verified.
              </p>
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
  const [inventory, setInventory] = useState<Inventory | null>(null);
  const [packageId, setPackageId] = useState<string | null>(null);
  const [revision, setRevision] = useState(0);
  const [error, setError] = useState('');

  useEffect(() => {
    let active = true;

    setError('');

    api<Inventory>(inventoryPath)
      .then(result => {
        if (active) setInventory(result);
      })
      .catch(failure => {
        if (active) setError(message(failure));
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

  function responsibility(item: Workspace) {
    const count = item.documents.filter(documentComplete).length;

    return (
      <article
        key={item.package_id}
        className="sales-recent-project-5960b"
      >
        <div>
          <strong>{item.project_code}</strong>
          <p>{count} of 3 documents completed</p>
        </div>

        <button
          type="button"
          className="quiet"
          onClick={() => setPackageId(item.package_id)}
        >
          {item.commercial_completed
            ? 'Review Completed Documents'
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
        onClick={() => setRevision(value => value + 1)}
      >
        Refresh signing responsibilities
      </button>

      {!inventory && !error && (
        <p role="status">Checking signing responsibilities...</p>
      )}

      {error && <p role="alert" className="error">{error}</p>}

      {inventory && (
        <>
          <section className="veridian-notification--action-required">
            <h3>Action Required ({inventory.action_required.length})</h3>

            {inventory.action_required.length === 0
              ? <p>No customer documents ready for signing.</p>
              : inventory.action_required.map(responsibility)}
          </section>

          <details className="veridian-notification--completed">
            <summary>Completed ({inventory.completed.length})</summary>

            {inventory.completed.length === 0
              ? <p>No completed signing responsibilities.</p>
              : inventory.completed.map(responsibility)}
          </details>
        </>
      )}
    </section>
  );
}
