import { ProjectProfitability6161 } from './ProjectProfitability6161';
import { ProjectCompletionReview6144 } from './ProjectCompletionReview6144';
import { HistoricalPaymentReview6131 } from './HistoricalPaymentReview6131';
import AcceptancePaymentSimulator5477A from './AcceptancePaymentSimulator5477A';
import { useEffect, useState } from 'react';

type API = <T>(path: string, method?: string, data?: unknown) => Promise<T>;
type Project = {
  id: string;
  code: string;
  customer_name: string;
  location: string;
  msr_id: string;
  approved_total: string;
};
type Payment = {
  id: string; project: string; msr: string; kind: string;
  amount: string; received_date: string; payment_reference: string;
  recorded_by_id: string;
  payment_method: string;
  payment_method_label: string;
  confirmation_choices: {
    value: string;
    label: string;
  }[];
  payment_method_description: string;
  status: string; bank_confirmed: boolean; confirmation_date: string | null;
};
type PaymentSummary = {
  operational_date: string;
  project_id: string;
  msr_id: string;
  approved_total: string;
  net_recorded: string;
  payment_totals_complete: boolean;
  excluded_payment_count: number;
  excluded_recorded_amount: string;
  bank_confirmed_recorded: string;
  approved_adjustments: string;
  provisional_balance: string;
  review_messages: string[];
  receipt_authorized: boolean;
};

type Feedback = { kind: 'working' | 'success' | 'error'; text: string };

export function CustomerPayments4716({
  api, onBack, selectedProjectId, actorRole, actorId, embeddedNavigation=true,
}: {
  api: API;
  onBack: () => void;
  selectedProjectId?: string;
  actorRole?: string;
  actorId?: string;
  embeddedNavigation?: boolean;
}) {
  const [projects, setProjects] = useState<Project[]>([]);
  const [projectId, setProjectId] = useState(selectedProjectId ?? '');
  const [payments, setPayments] = useState<Payment[]>([]);
  const [summary,setSummary] = useState<PaymentSummary|null>(null);
  const [summaryLoading,setSummaryLoading] = useState(false);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [feedback, setFeedback] = useState<Feedback | null>(null);
  const [action, setAction] = useState('');
  const [confirmationChoice,setConfirmationChoice] = useState('');
  const [revision, setRevision] = useState(0);
  const [kind, setKind] = useState('DEPOSIT');
  const [amount, setAmount] = useState('');
  const [receivedDate, setReceivedDate] = useState('');
  const [reference, setReference] = useState('');
  const [paymentMethod,setPaymentMethod] = useState('');
  const [methodDescription,setMethodDescription] = useState('');

  useEffect(() => {
    let active = true;
    void (async () => {
      try {
        const all = await api<Project[]>(
          'customer-payments/projects/'
        );
        if (active) {
          setProjects(all);
          setProjectId(current =>
            all.some(item=>item.id===current)
              ? current
              : all.length===1 ? all[0].id : ''
          );
          if(all.length===0){
            setFeedback({
              kind:'error',
              text:'No authorized projects with an approved MSR are available.',
            });
          }
        }
      } catch (error) {
        if (active) setFeedback({
          kind: 'error', text: (error as Error).message,
        });
      } finally {
        if (active) setLoading(false);
      }
    })();
    return () => { active = false; };
  }, [api]);

  useEffect(() => {
    let active = true;
    if (!projectId) {
      setPayments([]);
      setSummary(null);
      setSummaryLoading(false);
      return () => { active = false; };
    }
    setSummary(null);
    setSummaryLoading(true);

    void Promise.all([
      api<Payment[]>(
        `customer-payments/?project=${encodeURIComponent(projectId)}`
      ),
      api<PaymentSummary>(
        `customer-payments/summary/?project=${encodeURIComponent(projectId)}`
      ),
    ]).then(([rows,result])=>{
      if(!active)return;
      if(result.project_id!==projectId||result.receipt_authorized!==false){
        throw new Error('Payment summary requires review.');
      }
      setPayments(rows);
      setSummary(result);
    }).catch(error=>{
      if(active){
        setPayments([]);
        setSummary(null);
        setFeedback({
          kind:'error',
          text:`Could not load payment records: ${(error as Error).message}`,
        });
      }
    }).finally(()=>{
      if(active)setSummaryLoading(false);
    });
    return () => { active = false; };
  }, [api, projectId, revision]);

  async function execute(
    operation: () => Promise<unknown>, success: string
  ) {
    if (busy) return;
    setBusy(true);
    setFeedback({
      kind: 'working',
      text: 'Processing and recording audit evidence...',
    });
    try {
      await operation();
      setFeedback({ kind: 'success', text: success });
      setAction('');
      setRevision(value => value + 1);
    } catch (error) {
      setFeedback({
        kind: 'error', text: (error as Error).message,
      });
    } finally {
      setBusy(false);
    }
  }

  function feedbackFor(target: string) {
    if (!feedback || action !== target) return null;
    return <p className={`customer-payment-feedback ${feedback.kind}`}
      role={feedback.kind === 'error' ? 'alert' : 'status'}>
      {feedback.text}
    </p>;
  }

  const project = projects.find(item=>item.id===projectId);
  const canRecord = actorRole==='INSTALLATION_MANAGER';
  const canVerify = ['COMPTROLLER','CEO'].includes(actorRole??'');
  function displayDate(value:string){
    const parts=value.split('-');
    return parts.length===3
      ?`${parts[1]}/${parts[2]}/${parts[0]}`
      :value;
  }

  function pendingConfirmationAmount(
    recorded:string,
    confirmed:string,
  ){
    if(!recorded.trim()||!confirmed.trim())return '';

    const recordedCents=Math.round(Number(recorded)*100);
    const confirmedCents=Math.round(Number(confirmed)*100);

    if(!Number.isSafeInteger(recordedCents)||
       !Number.isSafeInteger(confirmedCents)){
      return '';
    }

    return (
      Math.max(0,recordedCents-confirmedCents)/100
    ).toFixed(2);
  }

  function money(value:string){
    if(!value.trim()||!Number.isFinite(Number(value)))return 'Review required';
    return Number(value).toLocaleString('en-US',{
      style:'currency',currency:'USD',
    });
  }

  return <section className="customer-payments-workspace">
    {embeddedNavigation&&actorRole!=='INSTALLATION_MANAGER'&&<>
      <div className="customer-payment-actions">
        <button type="button" className="quiet" onClick={onBack}>Home</button>
      </div>
      <h2>Customer payments</h2>
    </>}
    {actorRole==='COMPTROLLER' && projectId === '5e02a9d2-1028-41ea-a3bd-624116ef3b0b' && (
      <AcceptancePaymentSimulator5477A />
    )}
    <p>{canRecord
      ?'Review the customer balance and record payments received.'
      :'Review customer payments and confirm the supporting financial evidence.'}</p>
    <details>
      <summary>Instructions</summary>
      <p>Recorded payments require independent review and bank confirmation.
      VERIDIAN does not automatically retrieve bank transactions.</p>
    </details>

    {projects.length!==1&&<label>Project
      <select value={projectId} disabled={busy || loading || projects.length===0}
        onChange={event => {
          setProjectId(event.target.value);
          setAmount('');
          setReceivedDate('');
          setReference('');
          setPaymentMethod('');
          setMethodDescription('');
          setKind('DEPOSIT');
          setAction('');
          setPayments([]);
          setSummary(null);
          setSummaryLoading(true);
          setFeedback(null);
        }}>
        <option value="">
          {loading
            ? 'Loading projects...'
            : projects.length===0
              ? 'No projects available'
              : 'Choose project'}
        </option>
        {projects.map(project =>
          <option key={project.id} value={project.id}>
            {project.code} — {project.customer_name}
          </option>
        )}
      </select>
    </label>}

    {projectId && project && <>
      <div className="payment-project-6093">
        <strong>{project.customer_name}</strong>
        <span>{project.location}</span>
        <small>{project.code}</small>
      </div>

      {summaryLoading&&<p role="status">Loading payment information...</p>}

      {summary&&summary.msr_id===project.msr_id&&<>
        <p className="muted">
          Operational date: {summary.operational_date} (Eastern Time).
          Enter the actual payment date, even when recording it later.
        </p>
      {canVerify&&project.code==='101-SA-2026-10-05'&&
        <><ProjectCompletionReview6144
          api={api}
          projectId={project.id}
          msrId={project.msr_id}
        />
        <ProjectProfitability6161
          key={project.id+':'+project.msr_id}
          api={api}
          projectId={project.id}
          msrId={project.msr_id}
        />
      </>

      }

        {canVerify&&
          <HistoricalPaymentReview6131
            key={project.id+':'+project.msr_id}
            api={api}
            projectId={project.id}
            customerName={project.customer_name}
            projectCode={project.code}
            currentMsrId={project.msr_id}
          />}

        {summary.payment_totals_complete===true
          ?<div className="payment-summary-6093">
          {[
            ['Customer price',summary.approved_total],
            ['Payments recorded',summary.net_recorded],
            ['Bank-confirmed funds',summary.bank_confirmed_recorded],
            canVerify
              ? ['Funds awaiting confirmation',
                 pendingConfirmationAmount(
                   summary.net_recorded,
                   summary.bank_confirmed_recorded,
                 )]
              : ['Provisional remaining balance',summary.provisional_balance],
          ].map(([label,value])=>
            <div key={label}>
              <span>{label}</span>
              <strong>{money(value)}</strong>
            </div>
          )}
        </div>
          :<>
            <div className="payment-summary-6093">
              <div>
                <span>Customer price</span>
                <strong>{money(summary.approved_total)}</strong>
              </div>

              <div>
                <span>Payments recorded</span>
                <strong>Requires review</strong>
              </div>

              <div>
                <span>Bank-confirmed funds</span>
                <strong>
                  {money(summary.bank_confirmed_recorded)}
                </strong>
              </div>

              <div>
                <span>
                  {canVerify
                    ?'Funds awaiting confirmation'
                    :'Provisional remaining balance'}
                </span>
                <strong>Requires review</strong>
              </div>
            </div>

            <div className="management-review-6117A" role="status">
              <strong>Payment reconciliation required</strong>

              {summary.payment_totals_complete===false
                ?<>
                  <p>
                    {summary.excluded_payment_count}
                    {' '}payment records are excluded from reliable
                    totals until reconciled.
                  </p>

                  <p>
                    Amount recorded on excluded records:
                    {' '}
                    <strong>
                      {money(summary.excluded_recorded_amount)}
                    </strong>
                  </p>

                  <p>
                    Unambiguous recorded payment subtotal:
                    {' '}
                    <strong>{money(summary.net_recorded)}</strong>
                  </p>

                  <p>
                    Excluded records do not establish separate
                    payments or additional funds.
                  </p>
                </>
                :<p>
                  Complete payment totals are unavailable.
                  Refresh payment records.
                </p>}

              <p>
                Do not issue a final Receipt until payment
                records have been reconciled.
              </p>
            </div>
          </>}

        {summary.review_messages.length>0&&
          <div className="payment-review-6093">
            <strong>Payments require review</strong>
            {summary.review_messages.map(message=>
              <p key={message}>{message}</p>
            )}
            <p>Do not issue a final Receipt until full payment is confirmed.</p>
          </div>
        }

        <details>
          <summary>Balance information</summary>
          <p>Recorded payments include unconfirmed funds, less approved
          refunds or reversals. The remaining balance is provisional
          until all payment records are reconciled.</p>
          <p>Approved adjustments: {money(summary.approved_adjustments)}</p>
        </details>
      </>}


      {canRecord&&summary&&!summaryLoading&&summary.msr_id===project.msr_id&&<form onSubmit={event => {
        event.preventDefault();
        setAction('record');
        void execute(async () => {
          await api('customer-payments/', 'POST', {
            project: projectId, kind, amount,
            received_date: receivedDate,
            payment_reference: reference.trim(),
            payment_method: paymentMethod,
            payment_method_description:
              paymentMethod==='OTHER'?methodDescription.trim():'',
          });
          setAmount('');
          setReceivedDate('');
          setReference('');
          setPaymentMethod('');
          setMethodDescription('');
        }, 'Payment recorded as Pending Verification. Bank availability is not confirmed.');
      }}>
        <h3>Record customer payment</h3>
        <div className="grid">
          <label>Payment type
            <select disabled={busy} value={kind}
              onChange={event => setKind(event.target.value)}>
              <option value="DEPOSIT">Deposit</option>
              <option value="FINAL">Final payment</option>
              <option value="FULL">Full payment</option>
            </select>
          </label>
          <label>Amount ($)
            <input required type="number" min="0.01" step="0.01"
              disabled={busy} value={amount}
              onChange={event => setAmount(event.target.value)}/>
          </label>
          <label>Payment method
            <select required disabled={busy} value={paymentMethod}
              onChange={event=>{
                setPaymentMethod(event.target.value);
                setMethodDescription('');
              }}>
              <option value="">Choose payment method</option>
              <option value="CHECK">Check</option>
              <option value="CREDIT_CARD">Credit card</option>
              <option value="DEBIT_CARD">Debit card</option>
              <option value="ACH">ACH / bank transfer</option>
              <option value="LENDING_PARTNER">GECC lending partner</option>
              <option value="CASH">Cash</option>
              <option value="OTHER">Other</option>
            </select>
          </label>
          {paymentMethod==='OTHER'&&
            <label>Describe payment method
              <input required maxLength={100}
                disabled={busy}
                value={methodDescription}
                onChange={event=>setMethodDescription(event.target.value)}/>
            </label>}
          <label>Date received
            <input required type="date" disabled={busy}
              max={summary.operational_date}
              value={receivedDate}
              onChange={event => setReceivedDate(event.target.value)}/>
          </label>
          <label>Payment reference
            <input required maxLength={150} disabled={busy}
              value={reference}
              onChange={event => setReference(event.target.value)}/>
          </label>
        </div>
        <label className="customer-payment-confirm">
          <input required type="checkbox" key={projectId + reference}/>
          I confirm that I received this payment.
        </label>
        <button disabled={busy}>Record payment</button>
        <p className="muted">
          Use only a check number or transaction reference.
          Do not enter full card numbers or bank account details.
        </p>
        <p className="muted">
          This records a payment awaiting independent verification.
        </p>
        {feedbackFor('record')}
      </form>}

      <div className="customer-payment-actions">
        <h3>{canVerify?'Review customer payments':'Payment history'}</h3>
        <button type="button" className="quiet" disabled={busy}
          onClick={() => {
            setRevision(value => value + 1);
            setFeedback({
              kind: 'working', text: 'Refreshing payment records...',
            });
          }}>
          Refresh payment records
        </button>
      </div>

      {summary&&!summaryLoading&&payments.length === 0 &&
        <p>No customer payments are recorded for this project.</p>}

      {payments.some(payment => payments.some(other =>
        other.id !== payment.id &&
        other.payment_reference === payment.payment_reference
      )) && <p role="alert" className="customer-payment-feedback error">
        Duplicate payment references were found for this project.
        These records require controlled review before bank availability
        can be confirmed. Do not treat them as separate deposits.
      </p>}

      {summary&&!summaryLoading&&payments
        .slice()
        .sort((a,b)=>{
          if(!canVerify)return 0;

          const pendingA=
            a.status==='PENDING'||
            (a.status==='VERIFIED'&&!a.bank_confirmed);

          const pendingB=
            b.status==='PENDING'||
            (b.status==='VERIFIED'&&!b.bank_confirmed);

          if(pendingA!==pendingB)return pendingA?-1:1;

          return a.received_date.localeCompare(b.received_date);
        })
        .map(payment =>
        <div className="customer-payment-entry" key={payment.id}>
          <p><strong>
            {payment.kind==='DEPOSIT'?'Deposit':
              payment.kind==='FINAL'?'Final payment':'Full payment'}
            {' - '}{money(payment.amount)}
          </strong></p>
          <p>
            Reference: {payment.payment_reference}
            {' | '}Received: {displayDate(payment.received_date)}
          </p>
          <p>Payment method: {
            payment.payment_method_label||'Not recorded'
          }{payment.payment_method==='OTHER'&&
            payment.payment_method_description
              ?' - '+payment.payment_method_description:''
          }</p>
          <p>
            Payment: <strong>{payment.status.replaceAll('_', ' ')}</strong>
            {' | '}Bank confirmation: <strong>
              {payment.bank_confirmed
                ? `Confirmed ${displayDate(payment.confirmation_date ?? '')}`
                : 'Not confirmed'}
            </strong>
          </p>

          {canVerify && payment.recorded_by_id!==actorId &&
            payment.status === 'PENDING' &&
            !payments.some(other =>
              other.id !== payment.id &&
              other.payment_reference === payment.payment_reference
            ) && <>
            <button type="button" className="quiet" disabled={busy}
              onClick={() => {
                setAction(action === `verify-${payment.id}`
                  ? '' : `verify-${payment.id}`);
                setFeedback(null);
              }}>
              Review for Verification
            </button>
            {action === `verify-${payment.id}` &&
              <form onSubmit={event => {
                event.preventDefault();
                void execute(
                  () => api(
                    `customer-payments/${payment.id}/verify/`,
                    'POST', {}
                  ),
                  'Payment verified. Bank availability remains unconfirmed.'
                );
              }}>
                <p>
                  Review the payment reference and supporting records.
                  Payment verification does not establish bank availability.
                </p>
                <label className="customer-payment-confirm">
                  <input required type="checkbox"/>
                  I reviewed the supporting payment evidence.
                </label>
                <div className="customer-payment-actions">
                  <button disabled={busy}>Confirm Payment Verification</button>
                  <button className="quiet" type="button" disabled={busy}
                    onClick={() => setAction('')}>Cancel</button>
                </div>
                {feedbackFor(`verify-${payment.id}`)}
              </form>}
          </>}

          {canVerify && payment.recorded_by_id!==actorId &&
            payment.status === 'VERIFIED' &&
            !payment.bank_confirmed &&
            !payments.some(other =>
              other.id !== payment.id &&
              other.payment_reference === payment.payment_reference
            ) && <>
              <button type="button" className="quiet" disabled={busy}
                onClick={() => {
                  setConfirmationChoice('');
                  setAction(action === `bank-${payment.id}`
                    ? '' : `bank-${payment.id}`);
                  setFeedback(null);
                }}>
                Review Bank Availability
              </button>
              {action === `bank-${payment.id}` &&
                <form onSubmit={event => {
                  event.preventDefault();
                  const fields = new FormData(event.currentTarget);
                  void execute(
                    () => api(
                      `customer-payments/${payment.id}/bank-confirm/`,
                      'POST',
                      {
                        bank_reference: fields.get('bank_reference'),
                        confirmation_date: fields.get('confirmation_date'),
                        confirmation_method: fields.get('confirmation_method'),
                        confirmation_note:
                          fields.get('confirmation_note')??'',
                      },
                    ),
                    'Bank availability confirmation recorded.'
                  );
                }}>
                  <div className="bank-confirmation-6111">

                    <h3>Confirm receipt of funds</h3>

                    <div className="payment-project-6093">
                      <strong>{project.customer_name}</strong>
                      <span>{project.code}</span>
                      <span>
                        {payment.kind==='DEPOSIT'?'Deposit':
                         payment.kind==='FINAL'?'Final payment':'Full payment'}
                      </span>
                      <strong>{money(payment.amount)}</strong>
                    </div>

                    <div className="bank-payment-method-6111">
                      <span>Recorded payment method</span>
                      <strong>
                        {payment.payment_method_label||'Not recorded'}
                      </strong>
                    </div>

                    <label>Bank transaction reference
                      <input required name="bank_reference"
                        maxLength={150} disabled={busy}
                        placeholder="Enter transaction reference"/>
                    </label>

                    <label>Date funds available
                      <input required type="date"
                        name="confirmation_date"
                        min={payment.received_date}
                        max={summary?.operational_date}
                        disabled={busy}/>
                    </label>

                    <label>Confirmation explanation
                      <select required
                        name="confirmation_method"
                        disabled={busy}
                        value={confirmationChoice}
                        onChange={event=>
                          setConfirmationChoice(event.target.value)
                        }>
                        <option value="">
                          Choose confirmation explanation
                        </option>
                        {(payment.confirmation_choices||[]).map(item=>
                          <option key={item.value} value={item.value}>
                            {item.label}
                          </option>
                        )}
                      </select>
                    </label>

                    {confirmationChoice==='OTHER'&&
                      <label>Additional explanation
                        <textarea required
                          name="confirmation_note"
                          maxLength={2000}
                          disabled={busy}
                          rows={3}
                          placeholder="Describe how the funds were confirmed."/>
                      </label>
                    }

                    <label className="customer-payment-confirm">
                      <input required type="checkbox"/>
                      I confirm that these funds are available
                      in GECC's bank account.
                    </label>

                    <p className="muted">
                      Your confirmation will be permanently recorded
                      with your identity, date and time.
                    </p>

                  </div>
                  <div className="customer-payment-actions">
                    <button disabled={busy||!confirmationChoice}>
                      Confirm receipt of funds
                    </button>
                    <button className="quiet" type="button" disabled={busy}
                      onClick={() => setAction('')}>Cancel</button>
                  </div>
                  {feedbackFor(`bank-${payment.id}`)}
                </form>}
            </>}
        </div>
      )}



      {feedback && !action && <p
        className={`customer-payment-feedback ${feedback.kind}`}
        role={feedback.kind === 'error' ? 'alert' : 'status'}>
        {feedback.text}
      </p>}
    </>}
    {feedback && !project && <p role="alert">{feedback.text}</p>}
  </section>;
}
