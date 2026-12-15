import { useEffect, useRef, useState } from 'react';

type API = <T>(
  path: string,
  method?: string,
  data?: unknown
) => Promise<T>;

type Props = {
  api: API;
  projectId: string;
  msrId: string;
};

type DocumentMetadata = {
  record_id: string;
  pdf_sha256: string;
  size_bytes: number;
  retained: boolean;
};

type Authority = {
  development_only: boolean;
  read_only: boolean;
  operational_signature_verified: boolean;
  receipt_issuance_authorized: boolean;
  customer_delivery_verified: boolean;
  financial_posting_authorized: boolean;
  project_completion_authorized: boolean;
};

type Review = Authority & {
  classification: string;
  project_id: string;
  project_code: string;
  msr_id: string;
  status: string;
  approved_total: string;
  payment_total: string;
  remaining_balance: string;
  payment_rows: {
    payment_id: string;
    payment_kind: string;
    received_date: string;
    payment_method: string;
    payment_reference: string;
    amount: string;
  }[];
  inspection_approved: boolean;
  equipment_rows: {
    unit_id: string;
    quantity: number;
    brand: string;
    description: string;
    model_number: string;
    serial_number: string;
  }[];
  certificate: DocumentMetadata & {
    signature_source: string;
    customer_signed: boolean;
  };
  receipt: DocumentMetadata & {
    automatic_preparation: boolean;
    management_approval_required: boolean;
  };
  distributor: {
    invoice_count: number;
    distributor_reviews: {
      allocation_id: string;
      invoice_number: string;
      original_verification_independent: boolean;
      current_reviewer_independent: boolean;
    }[];
    purchased_equipment_matches_installed: boolean;
    distributor_review_available: boolean;
    blockers: string[];
  };
};

type DocumentResponse = Authority & {
  project_id: string;
  msr_id: string;
  document_kind: string;
  record_id: string;
  pdf_sha256: string;
  size_bytes: number;
  pdf_base64: string;
};

type DocumentKind = 'certificate' | 'receipt';

function authorityValid(value: Authority) {
  return (
    value.development_only === true &&
    value.read_only === true &&
    value.operational_signature_verified === false &&
    value.receipt_issuance_authorized === false &&
    value.customer_delivery_verified === false &&
    value.financial_posting_authorized === false &&
    value.project_completion_authorized === false
  );
}

function validDocument(value: DocumentMetadata) {
  return Boolean(
    value &&
    value.retained === true &&
    value.record_id &&
    /^[a-f0-9]{64}$/i.test(value.pdf_sha256) &&
    Number.isInteger(value.size_bytes) &&
    value.size_bytes > 0 &&
    value.size_bytes <= 15 * 1024 * 1024
  );
}

function validate(
  value: Review,
  projectId: string,
  msrId: string
) {
  if (
    value.classification !== 'FICTIONAL_ACCEPTANCE_ONLY' ||
    value.project_id !== projectId ||
    value.msr_id !== msrId ||
    value.status !== 'AUTOMATIC_FINAL_RECEIPT_RETAINED' ||
    !authorityValid(value) ||
    value.inspection_approved !== true ||
    value.certificate?.signature_source !== 'NATIVE' ||
    value.certificate?.customer_signed !== true ||
    !validDocument(value.certificate) ||
    !validDocument(value.receipt) ||
    value.receipt.automatic_preparation !== true ||
    value.receipt.management_approval_required !== false ||
    !Array.isArray(value.payment_rows) ||
    !Array.isArray(value.equipment_rows) ||
    !Array.isArray(value.distributor?.blockers) ||
    !Array.isArray(value.distributor?.distributor_reviews) ||
    Number(value.remaining_balance) !== 0 ||
    Number(value.approved_total) !== Number(value.payment_total)
  ) {
    throw new Error(
      'Retained completion information could not be verified.'
    );
  }

  return value;
}

function money(value: string) {
  return Number(value).toLocaleString('en-US', {
    style: 'currency',
    currency: 'USD',
  });
}

function message(error: unknown) {
  return error instanceof Error
    ? error.message
    : 'Unable to retrieve retained information.';
}

export function RetainedCompletionReview8001({
  api,
  projectId,
  msrId,
}: Props) {

  const endpoint =
    'retained-completion/' +
    encodeURIComponent(projectId) + '/';

  const [review, setReview] = useState<Review | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [revision, setRevision] = useState(0);
  const [busy, setBusy] = useState(false);
  const [pdfUrl, setPdfUrl] = useState('');
  const [pdfKind, setPdfKind] =
    useState<DocumentKind | null>(null);

  const request = useRef(0);
  const inFlight = useRef(false);

  useEffect(() => {
    let active = true;

    request.current += 1;

    setLoading(true);
    setError('');
    setReview(null);
    setPdfUrl('');
    setPdfKind(null);

    void api<Review>(endpoint)
      .then(value => {
        const accepted = validate(value, projectId, msrId);

        if (active) setReview(accepted);
      })
      .catch(failure => {
        if (active) setError(message(failure));
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {
      active = false;
      request.current += 1;
    };

  }, [api, endpoint, projectId, msrId, revision]);

  useEffect(() => {
    return () => {
      if (pdfUrl) URL.revokeObjectURL(pdfUrl);
    };
  }, [pdfUrl]);

  async function openDocument(kind: DocumentKind) {

    if (!review || inFlight.current) return;

    const generation = request.current;
    const expected = review[kind];

    inFlight.current = true;

    setBusy(true);
    setError('');
    setPdfUrl('');
    setPdfKind(null);

    try {

      const value = await api<DocumentResponse>(
        endpoint + 'documents/' + kind + '/'
      );

      if (
        value.project_id !== projectId ||
        value.msr_id !== msrId ||
        value.document_kind !== kind ||
        value.record_id !== expected.record_id ||
        value.pdf_sha256 !== expected.pdf_sha256 ||
        value.size_bytes !== expected.size_bytes ||
        !authorityValid(value)
      ) {
        throw new Error('Retained document identity differs.');
      }

      const binary = atob(value.pdf_base64);

      if (
        !binary.startsWith('%PDF-') ||
        binary.length !== expected.size_bytes
      ) {
        throw new Error('Retained PDF is invalid.');
      }

      const bytes = Uint8Array.from(
        binary,
        character => character.charCodeAt(0)
      );

      const hash = Array.from(
        new Uint8Array(
          await crypto.subtle.digest('SHA-256', bytes)
        )
      ).map(
        value => value.toString(16).padStart(2, '0')
      ).join('');

      if (hash !== expected.pdf_sha256) {
        throw new Error('Retained PDF fingerprint differs.');
      }

      if (generation !== request.current) return;

      setPdfKind(kind);

      setPdfUrl(URL.createObjectURL(
        new Blob([bytes], {type: 'application/pdf'})
      ));

    } catch (failure) {

      if (generation === request.current) {
        setError(message(failure));
      }

    } finally {

      inFlight.current = false;
      setBusy(false);
    }
  }

  const documentTitle = pdfKind === 'certificate'
    ? 'Signed Completion Certificate'
    : 'Final Receipt';

  return <section className="historical-review-workspace-6131">

    <h2>Completion evidence</h2>

    <button
      type="button"
      className="quiet"
      disabled={loading || busy}
      onClick={() => setRevision(value => value + 1)}>
      Refresh completion evidence
    </button>

    {loading && <p role="status">
      Retrieving retained completion records...
    </p>}

    {error && <p role="alert" className="error">
      {error}
    </p>}

    {review && <>

      <div className="veridian-notification--completed"
        style={{marginTop: 16}}>

        <h3>Customer payments confirmed</h3>

        <p>Approved selling price: <strong>
          {money(review.approved_total)}
        </strong></p>

        <p>Bank-confirmed funds: <strong>
          {money(review.payment_total)}
        </strong></p>

        <p>Remaining balance: <strong>
          {money(review.remaining_balance)}
        </strong></p>

      </div>

      <h3>Customer payments</h3>

      <div style={{overflowX: 'auto'}}>
        <table style={{width: '100%', textAlign: 'left'}}>
          <thead>
            <tr>
              <th>Payment</th>
              <th>Date received</th>
              <th>Method</th>
              <th>Reference</th>
              <th>Amount</th>
            </tr>
          </thead>
          <tbody>
            {review.payment_rows.map(payment =>
              <tr key={payment.payment_id}>
                <td>
                  {payment.payment_kind === 'DEPOSIT'
                    ? 'Deposit'
                    : payment.payment_kind === 'FINAL'
                      ? 'Final payment'
                      : payment.payment_kind}
                </td>
                <td>{payment.received_date}</td>
                <td>{payment.payment_method}</td>
                <td>{payment.payment_reference}</td>
                <td>{money(payment.amount)}</td>
              </tr>
            )}
          </tbody>
        </table>
      </div>

      <h3>Installed equipment</h3>

      <p style={{color: '#087F75', fontWeight: 700}}>
        Installation Manager inspection approved
      </p>

      <div style={{overflowX: 'auto'}}>
        <table style={{width: '100%', textAlign: 'left'}}>
          <thead>
            <tr>
              <th>Quantity</th>
              <th>Equipment</th>
              <th>Model number</th>
              <th>Serial number</th>
            </tr>
          </thead>
          <tbody>
            {review.equipment_rows.map(item =>
              <tr key={item.unit_id}>
                <td>{item.quantity}</td>
                <td>{item.brand} {item.description}</td>
                <td>{item.model_number}</td>
                <td>{item.serial_number}</td>
              </tr>
            )}
          </tbody>
        </table>
      </div>

      <div className="veridian-notification--completed"
        style={{marginTop: 16}}>

        <h3>Signed Completion Certificate</h3>

        <p>Customer signature completed and retained.</p>

        <button
          type="button"
          disabled={busy}
          onClick={() => void openDocument('certificate')}>
          View Signed Completion Certificate
        </button>

      </div>

      <div className="veridian-notification--completed"
        style={{marginTop: 16}}>

        <h3>Final Receipt</h3>

        <p>Automatically prepared and permanently retained.</p>

        <p>No additional employee approval is required.</p>

        <button
          type="button"
          disabled={busy}
          onClick={() => void openDocument('receipt')}>
          View Final Receipt
        </button>

      </div>

      {busy && <p role="status">
        Retrieving retained PDF...
      </p>}

      {pdfUrl && pdfKind && <section style={{marginTop: 16}}>

        <h3>{documentTitle}</h3>

        <p>
          <a href={pdfUrl}
            target="_blank"
            rel="noopener noreferrer">
            Open in a new tab
          </a>
          {' | '}
          <a href={pdfUrl}
            download={
              review.project_code + '-' +
              (pdfKind === 'certificate'
                ? 'Signed-Completion-Certificate.pdf'
                : 'Final-Receipt.pdf')
            }>
            Download {documentTitle}
          </a>
        </p>

        <iframe
          title={documentTitle}
          src={pdfUrl}
          style={{
            display: 'block',
            width: '100%',
            height: 'min(78vh, 900px)',
            minHeight: 420,
            border: '1px solid #829DAA',
            borderRadius: 6,
          }}
        />

        <button
          type="button"
          className="quiet"
          onClick={() => {
            setPdfUrl('');
            setPdfKind(null);
          }}>
          Close document
        </button>

      </section>}

      <div className={
        review.distributor.blockers.length
          ? 'veridian-notification--action-required'
          : 'veridian-notification--completed'
      } style={{marginTop: 16}}>

        <h3>Project expense responsibilities</h3>

        <p>Project-linked distributor invoices:{' '}
          {review.distributor.invoice_count}
        </p>

        {review.distributor.blockers.map(blocker =>
          <p key={blocker}>{blocker}</p>
        )}

        {review.distributor.distributor_reviews.map(item =>
          <p key={item.allocation_id}>
            {item.invoice_number}
          </p>
        )}

        {review.distributor.purchased_equipment_matches_installed &&
          <p>Purchased and installed equipment identities match.</p>
        }

        <p>Distributor invoice reconciliation is a separate
           project expense responsibility. It does not prevent
           Final Receipt preparation.</p>

      </div>

      <p className="muted">
        Fictional development acceptance only.
        No actual customer delivery or financial posting
        has been authorized.
      </p>

    </>}

  </section>;
}