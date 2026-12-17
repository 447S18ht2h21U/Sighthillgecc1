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
  customer_signer_name?:string;
  sales_associate_signer_name?:string;
  kind: string;
  label: string;
  document_id: string;
  document_sha256: string;
  page_count: number;
  signature_count: number;
  date_initials_required?: boolean;
  proposed_installation_date?: string | null;
  consent_version: string | null;
  consent_text?:string|null;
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
  conditional_package?: boolean;
  distribution_available?: boolean;
  development_only: boolean;
  production_authorized: boolean;
};

type ProjectIdentity7513 = Record<string,{
  customer:string;
  location:string;
}>;

function SigningProjectIdentity7513({
  workspace,
  identities,
}:{
  workspace:Workspace;
  identities:ProjectIdentity7513;
}){
  const identity=identities[workspace.project_id];

  return <div className="signing-project-identity-7513">
    {identity&&<>
      <p><strong>{identity.customer}</strong></p>
      <p>{identity.location}</p>
    </>}
    <p><strong>Project:</strong> {workspace.project_code}</p>
  </div>;
}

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
  identities,
  onChanged,
  onBack,
}: {
  api: API;
  workspace: Workspace;
  document: DocumentItem;
  identities:ProjectIdentity7513;
  onChanged: (value: Workspace) => void;
  onBack: () => void;
}) {
  const [signature, setSignature] = useState<SignatureData | null>(null);
  const [dateInitials, setDateInitials] = useState<SignatureData | null>(null);
  const [dateConfirmed, setDateConfirmed] = useState(false);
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

  const dateInitialsRequired =
    customer && document.date_initials_required === true;

  const proposedDate = document.proposed_installation_date;

  const dateInitialsReady =
    !dateInitialsRequired ||
    Boolean(proposedDate && dateInitials && dateConfirmed);

  const signerName = customer
    ? document.customer_signer_name
    : document.sales_associate_signer_name;

  const reviewRequired =
    next === 'DOCUMENT_REVIEWED'
    || document.kind === 'INVOICE';

  const allPagesReviewed =
    loaded.length === document.page_count;

  useEffect(() => {
    setSignature(null);
    setDateInitials(null);
    setDateConfirmed(false);
    setConsent(false);
    setReviewed(false);
  }, [
    document.document_id,
    document.document_sha256,
    document.status,
    document.next_action,
    proposedDate,
  ]);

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

      <SigningProjectIdentity7513
        workspace={workspace}
        identities={identities}
      />

      <h2>{document.label}</h2>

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
                  {busy ? 'Opening document review...' : 'Review Each Page'}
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
                      : busy ? 'Preparing signature...' : 'Check box and then click to sign'}
                  </button>
                </>
              )}

              {signatureRequired && (
                <>
                  <div className="veridian-guide-banner veridian-guide-banner--info">
                    <strong>
                      {customer?'Customer signer':'Sales Associate signer'}
                    </strong>

                    {signerName
                      ? <p>{signerName}</p>
                      : <p role="alert" className="error">
                          Signer identity unavailable.
                          Return to Commercial Documents and refresh.
                        </p>}
                  </div>
                  <p>
                    {customer
                      ? 'The customer must personally sign this document.'
                      : 'The assigned Sales Associate must personally sign.'}
                  </p>

                  {dateInitialsRequired && (
                    <section aria-label="Proposed installation date approval">
                      <h3>Confirm Proposed Installation Date</h3>

                      {proposedDate ? (
                        <>
                          <p>
                            <strong>Proposed installation date:</strong>{' '}
                            {proposedDate}
                          </p>

                          <NativeSignaturePad7339
                            key={`${document.document_id}-${proposedDate}-initials`}
                            label="Customer Initials"
                            disabled={busy}
                            onChange={setDateInitials}
                          />

                          <label>
                            <input
                              type="checkbox"
                              checked={dateConfirmed}
                              disabled={busy || !dateInitials}
                              onChange={event =>
                                setDateConfirmed(event.target.checked)
                              }
                            />
                            {' '}I approve the proposed installation date.
                          </label>

                          <p className="muted">
                            The customer must personally initial this date.
                          </p>
                        </>
                      ) : (
                        <p role="alert" className="error">
                          Proposed installation date unavailable.
                          Return to Commercial Documents and refresh.
                        </p>
                      )}
                    </section>
                  )}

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
                    {' '}{document.consent_text||
                      'Electronic signing consent is unavailable. Refresh this document.'}
                  </label>

                  <button
                    type="button"
                                          disabled={
                        busy || !signature || !consent ||
                        !dateInitialsReady ||
                        !signerName?.trim() ||
                        !document.consent_text ||
                        !document.consent_version
                      }
                    onClick={() => void perform('ADVANCE', {
                      session_id: document.session_id,
                      stage: next,
                      payload: {
                        signature,
                        consent: true,
                        consent_version: document.consent_version,
                        ...(dateInitialsRequired
                          ? {
                              date_initials: {
                                proposed_date: proposedDate,
                                confirmed: dateConfirmed,
                                strokes: dateInitials,
                              },
                            }
                          : {}),
                      },
                    })}
                  >
                    Confirm Signature
                  </button>
                </>
              )}

              {next === 'COMPLETED' && (
                <section className="veridian-guide-banner veridian-guide-banner--info">
                  <h3>Action Required: Complete Document</h3>
                  <p>All required signatures have been captured.
                    Click Complete Document to retain and finish this document.</p>
                <button
                  type="button"
                  disabled={busy}
                  onClick={() => void perform('COMPLETE', {
                    session_id: document.session_id,
                  })}
                >
                  {busy ? 'Completing document...' : 'Complete Document'}
                </button>
                </section>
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
  identities,
  onBack,
}: {
  api: API;
  packageId: string;
  identities:ProjectIdentity7513;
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
    if (
      !workspace ||
      inFlight.current ||
      workspace.distribution_available !== true
    ) return;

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
        identities={identities}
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
          <SigningProjectIdentity7513
            workspace={workspace}
            identities={identities}
          />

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

              <p>
                All {workspace.documents.reduce(
                  (total, document) => total + document.signature_count,
                  0
                )} required signatures have been retained.
              </p>

              {workspace.documents.some(
                document => document.date_initials_required
              ) && (
                <p>Customer approval of the proposed installation date has been retained.</p>
              )}

              {workspace.distribution_available !== true ? (
                <p className="veridian-notification--awaiting-others">
                  Awaiting expedited service decisions and document distribution.
                </p>
              ) : distributed ? (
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
  embedded7513=false,
  preparationTasks7514,
  onFocusChange7513,
  projectIdentity7513={},
}: {
  api: API;
  embedded7513?:boolean;
  preparationTasks7514?:import('react').ReactNode;
  onFocusChange7513?:(focused:boolean)=>void;
  projectIdentity7513?:ProjectIdentity7513;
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
        identities={projectIdentity7513}
        onBack={() => {
          setPackageId(null);
          onFocusChange7513?.(false);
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
          <SigningProjectIdentity7513
            workspace={item}
            identities={projectIdentity7513}
          />
          <p>{count} of {item.documents.length} documents completed</p>
        </div>

        <button
          type="button"
          className="quiet"
          onClick={() => {
            setPackageId(item.package_id);
            onFocusChange7513?.(true);
          }}
        >
          {item.commercial_completed
            ? 'Review Completed Documents'
            : 'Review and Sign Documents'}
        </button>
      </article>
    );
  }

  return (
    <section aria-label={embedded7513
      ? 'Sales responsibilities'
      : 'Customer signing responsibilities'}>

      <h2>{embedded7513
        ? 'Action Required'
        : 'Customer Document Signing'}</h2>

      {embedded7513&&
        <div className="veridian-notification--action-required">
          {preparationTasks7514}
        </div>}

      {embedded7513&&<h3>Customer document signing</h3>}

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
            <h3>{embedded7513
              ? 'Documents ready for review and signing'
              : 'Action Required'
            } ({inventory.action_required.length})</h3>

            {inventory.action_required.length === 0
              ? <p>No customer documents ready for signing.</p>
              : inventory.action_required.map(responsibility)}
          </section>

          <details className="veridian-notification--completed">
            <summary>{embedded7513
              ? 'Completed customer documents'
              : 'Completed'
            } ({inventory.completed.length})</summary>

            {inventory.completed.length === 0
              ? <p>No completed signing responsibilities.</p>
              : inventory.completed.map(responsibility)}
          </details>
        </>
      )}
    </section>
  );
}
