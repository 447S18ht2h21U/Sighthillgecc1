import { useState } from 'react';
import { createRoot } from 'react-dom/client';
import { NativeSignaturePad7339 } from './NativeSignaturePad7339';
import type { SignatureData } from './NativeSignaturePad7339';
import './NativeSigning7339.css';

function NativeSigningDemo() {
  const [reviewed, setReviewed] = useState(false);
  const [consent, setConsent] = useState(false);
  const [customer, setCustomer] = useState<SignatureData | null>(null);
  const [gecc, setGecc] = useState<SignatureData | null>(null);
  const [finished, setFinished] = useState(false);
  const [generation, setGeneration] = useState(0);

  const ready = reviewed && consent && customer !== null && gecc !== null;

  function reset() {
    setReviewed(false);
    setConsent(false);
    setCustomer(null);
    setGecc(null);
    setFinished(false);
    setGeneration(value => value + 1);
  }

  return (
    <main className="native-signing-page">
      <header className="native-brand">
        <h1>VERIDIAN</h1>
        <p>Every Record. Every Decision. Every Step.</p>
      </header>

      <div className="native-test-notice">
        DEVELOPMENT TEST - FICTIONAL DOCUMENT
      </div>

      <article className="native-document">
        <h2>Project Agreement</h2>
        <p><strong>Project:</strong> Native Signing Demonstration</p>
        <p><strong>Customer:</strong> Fictional Customer</p>
        <p><strong>Company:</strong> Green Energy Contracting Corporation</p>
        <h3>Demonstration Scope of Work</h3>
        <p>Review this fictional agreement and demonstrate handwritten
          electronic signatures on a smartphone.</p>
        <p>This demonstration creates no contract, financial obligation,
          installation authorization, or legally binding agreement.</p>
        <p>No signature is transmitted or permanently stored during
          this capture-only test.</p>
      </article>

      {!finished ? (
        <>
          <section className="native-confirmations">
            <label>
              <input
                type="checkbox"
                checked={reviewed}
                onChange={event => setReviewed(event.target.checked)}
              />
              I reviewed the fictional document.
            </label>

            <label>
              <input
                type="checkbox"
                checked={consent}
                onChange={event => setConsent(event.target.checked)}
              />
              I agree to demonstrate electronic signing.
            </label>
          </section>

          <NativeSignaturePad7339
            key={`customer-${generation}`}
            label="Customer signature"
            onChange={setCustomer}
          />

          <NativeSignaturePad7339
            key={`gecc-${generation}`}
            label="GECC representative signature"
            onChange={setGecc}
          />

          <button
            type="button"
            className="native-primary"
            disabled={!ready}
            onClick={() => {
              if (ready) setFinished(true);
            }}
          >
            Finish capture test
          </button>

          {!ready && <p className="native-help">
            Review the document, confirm consent, and complete both signatures.
          </p>}
        </>
      ) : (
        <section className="native-success" role="status">
          <h2>Signature capture complete</h2>
          <p>Customer and GECC signatures captured separately.</p>
          <p>Customer strokes: {customer?.strokes.length}</p>
          <p>GECC strokes: {gecc?.strokes.length}</p>
          <p>This is a capture test only. PDF generation and permanent
            storage are not connected yet.</p>

          <button
            type="button"
            className="native-primary"
            onClick={reset}
          >
            Start another test
          </button>
        </section>
      )}

      <footer>Green Energy Contracting Corporation</footer>
    </main>
  );
}

const root = document.getElementById('root');

if (!root) throw new Error('Native signing demonstration root missing.');

createRoot(root).render(<NativeSigningDemo />);
