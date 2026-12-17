import { useEffect, useState } from 'react';
import type { TechnicianApi6475 } from './TechnicianJobs6475';

type ReceiptState = {
  project_id: string;
  project_code: string;
  classification: string;
  status: string;
  development_only: boolean;
  sending_authorized: boolean;
  customer_delivery_verified: boolean;
  receipt_issuance_authorized: boolean;
  financial_posting_authorized: boolean;
  project_completion_authorized: boolean;
  receipt_id?: string;
  receipt_sha256?: string;
  pdf_base64?: string;
  forwarded_at?: string | null;
};

export function ManagerFinalReceipt8304({
  api, projectId,
}: {
  api: TechnicianApi6475;
  projectId: string;
}) {
  const [state, setState] = useState<ReceiptState | null>(null);
  const [url, setUrl] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');

  const endpoint = 'retained-completion/' +
    encodeURIComponent(projectId) + '/documents/manager-handoff/';

  function validate(value: ReceiptState) {
    if (
      value.project_id !== projectId ||
      value.classification !== 'FICTIONAL_ACCEPTANCE_ONLY' ||
      value.development_only !== true ||
      value.sending_authorized !== false ||
      value.receipt_issuance_authorized !== false ||
      value.customer_delivery_verified !== false ||
      value.financial_posting_authorized !== false ||
      value.project_completion_authorized !== false
    ) {
      throw new Error('Final Receipt authorization differs.');
    }
    return value;
  }

  useEffect(() => {
    let active = true;
    let objectUrl = '';
    setUrl('');

    async function prepare() {
      if (!state?.pdf_base64) return;

      const decoded = atob(state.pdf_base64);
      const bytes = Uint8Array.from(
        decoded, character => character.charCodeAt(0)
      );

      const digest = await crypto.subtle.digest('SHA-256', bytes);
      const fingerprint = Array.from(
        new Uint8Array(digest),
        byte => byte.toString(16).padStart(2, '0')
      ).join('');

      if (
        !decoded.startsWith('%PDF-') ||
        fingerprint !== state.receipt_sha256
      ) {
        throw new Error('Retained Final Receipt fingerprint differs.');
      }

      objectUrl = URL.createObjectURL(
        new Blob([bytes], { type: 'application/pdf' })
      );

      if (active) setUrl(objectUrl);
      else URL.revokeObjectURL(objectUrl);
    }

    void prepare().catch(failure => {
      if (active) setError((failure as Error).message);
    });

    return () => {
      active = false;
      if (objectUrl) URL.revokeObjectURL(objectUrl);
    };
  }, [state]);

  async function checkReceipt() {
    if (busy) return;

    setBusy(true);
    setError('');
    setState(null);

    try {
      setState(validate(await api<ReceiptState>(endpoint)));
    } catch (failure) {
      setError((failure as Error).message);
    } finally {
      setBusy(false);
    }
  }

  async function forwardReceipt() {
    if (busy || !url || state?.status !== 'READY') return;

    setBusy(true);
    setError('');

    try {
      const saved = validate(await api<ReceiptState>(
        endpoint, 'POST', {
          receipt_id: state.receipt_id,
          receipt_sha256: state.receipt_sha256,
          simulate_forwarding: true,
        }
      ));

      if (saved.status !== 'FORWARDING_RECORDED') {
        throw new Error('Forwarding was not confirmed.');
      }

      setState(saved);
    } catch (failure) {
      setState(null);
      setError(
        'Forwarding was not confirmed. Check Final Receipt again. ' +
        (failure as Error).message
      );
    } finally {
      setBusy(false);
    }
  }

  return <section style={{ margin: '18px 0' }}>
    <h3>Final Receipt</h3>

    {!state && <p>
      Check the automatically retained Final Receipt after
      full payment has been confirmed.
    </p>}

    {state?.status === 'AWAITING_PAYMENT_CONFIRMATION' &&
      <p role="status">Awaiting independent bank confirmation
        of full customer payment.</p>}

    {state?.status === 'RECEIPT_NOT_RETAINED' &&
      <p role="status">Full payment confirmed. The automatic
        Final Receipt has not yet been retained.</p>}

    {state?.status === 'READY' &&
      <p role="status"><strong>Final Receipt ready.</strong></p>}

    {state?.status === 'FORWARDING_RECORDED' &&
      <p role="status"><strong>
        Simulated document forwarding recorded.
      </strong> No actual email was transmitted.</p>}

    {url && <p>
      <a href={url} target="_blank" rel="noopener noreferrer">
        View Final Receipt
      </a>
      {' | '}
      <a href={url}
        download={state?.project_code + '-Final-Receipt-preview.pdf'}>
        Download Final Receipt
      </a>
    </p>}

    {state?.status === 'READY' && url &&
      <p><button type="button" disabled={busy}
        onClick={() => void forwardReceipt()}>
        {busy ? 'Recording...' : 'Simulate forwarding customer documents'}
      </button></p>}

    {error && <p role="alert" className="error">{error}</p>}

    <button type="button" disabled={busy}
      onClick={() => void checkReceipt()}>
      {busy ? 'Processing...' : 'Check Final Receipt'}
    </button>
  </section>;
}
