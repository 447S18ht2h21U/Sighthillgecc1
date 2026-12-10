import { useState } from 'react';
import { createRoot } from 'react-dom/client';
import { NativeDocumentSigning7346 } from './NativeDocumentSigning7336';
import type {
  ReviewDocument,
  CapturedSigning
} from './NativeDocumentSigning7336';

const token = new URLSearchParams(
  window.location.search
).get('test') || '';

function SigningTest({ review }: { review: ReviewDocument }) {
  const [status, setStatus] = useState('');
  const [result, setResult] = useState('');
  const [pending, setPending] =
    useState<CapturedSigning | null>(null);
  const [busy, setBusy] = useState(false);

  async function submit(capture: CapturedSigning) {
    setPending(capture);
    setBusy(true);
    setStatus('Generating your signed PDF...');
    setResult('');

    try {
      const response = await fetch('/api/test-sign', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'X-Test-Token': token,
        },
        body: JSON.stringify(capture),
      });

      const data = await response.json();

      if (!response.ok) {
        throw new Error(data.error || 'PDF generation failed.');
      }

      setResult(data.pdfUrl);
      setPending(null);
      setStatus('Signed PDF generated and retained successfully.');
    } catch (error) {
      setStatus(String(error));
    } finally {
      setBusy(false);

      window.setTimeout(() => {
        document.getElementById('pdf-result')?.scrollIntoView({
          behavior: 'smooth'
        });
      }, 100);
    }
  }

  return (
    <>
      <NativeDocumentSigning7346
        key={review.sha256}
        document={review}
        onComplete={capture => {
          void submit(capture);
        }}
      />

      {status && (
        <main className="native-signing-page" id="pdf-result">
          <section className="native-success">
            <h2>Completed Document</h2>
            <p role="status">{status}</p>

            {result && (
              <>
                <a
                  className="native-pdf-link"
                  href={result}
                  target="_blank"
                  rel="noopener noreferrer"
                >
                  Open Signed PDF
                </a>

                <p>
                  The actual signatures drawn on this device
                  are included in the completed PDF.
                </p>

                <p>
                  Development evidence retained.
                  Production database storage is not connected.
                </p>
              </>
            )}

            {pending && !busy && !result && (
              <button
                className="native-primary"
                onClick={() => void submit(pending)}
              >
                Retry PDF Generation
              </button>
            )}
          </section>
        </main>
      )}
    </>
  );
}

const element = document.getElementById('root');
if (!element) throw new Error('Application root unavailable.');

const root = createRoot(element);

async function start() {
  if (!token) {
    throw new Error('Use the complete temporary test address.');
  }

  const response = await fetch('/documents/document.json', {
    cache: 'no-store'
  });

  if (!response.ok) {
    throw new Error('Review document unavailable.');
  }

  const review: ReviewDocument = await response.json();

  if (!review.fictional) {
    throw new Error('Only fictional documents are permitted.');
  }

  root.render(<SigningTest review={review} />);
}

start().catch(error => {
  root.render(<p role="alert">{String(error)}</p>);
});
