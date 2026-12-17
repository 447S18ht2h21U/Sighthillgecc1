import './PayrollEligibilityStairway8200.css';

export type EligibilityStatus =
  'COMPLETE' | 'PENDING' | 'REVIEW_REQUIRED';

export type EligibilityKey =
  'msr' |
  'scope_of_work' |
  'contract' |
  'completion_certificate' |
  'bank_payment' |
  'receipt' |
  'accounting';

export type EligibilityStep = {
  key: EligibilityKey;
  status: EligibilityStatus;
  detail?: string;
};

const steps: {key: EligibilityKey; label: string}[] = [
  {key:'msr', label:'MSR approved'},
  {key:'scope_of_work', label:'Scope of Work signed'},
  {key:'contract', label:'Contract signed'},
  {key:'completion_certificate', label:'Completion Certificate signed'},
  {key:'bank_payment', label:'Customer funds verified in bank'},
  {key:'receipt', label:'Final Receipt generated'},
  {key:'accounting', label:'Project accounting complete'},
];

const labels: Record<EligibilityStatus, string> = {
  COMPLETE:'Complete',
  PENDING:'Pending',
  REVIEW_REQUIRED:'Review required',
};

const symbols: Record<EligibilityStatus, string> = {
  COMPLETE:'✓',
  PENDING:'○',
  REVIEW_REQUIRED:'!',
};

export function PayrollEligibilityStairway8200({
  projectCode,
  items,
  eligible,
  comment,
  nextResponsibility,
  payrollStatus,
}: {
  projectCode: string;
  items: EligibilityStep[];
  eligible: boolean;
  comment: string;
  nextResponsibility?: string;
  payrollStatus?: string;
}) {
  const inventory = new Map(items.map(item => [item.key, item]));
  const settled = /settlement confirmed/i.test(payrollStatus||'');

  return (
    <section
      className="payroll-stairway-8200"
      aria-label={`Payroll eligibility for ${projectCode}`}
    >
      <header className="payroll-stairway-header-8200">
        <div>
          <h3>Stairway to $</h3>
          <span>{projectCode}</span>
        </div>
        <span className={
          eligible ? 'payroll-ready-8200' : 'payroll-waiting-8200'
        }>
          {payrollStatus ||
            (eligible ? 'Ready for payroll' : 'Not yet eligible')}
        </span>
      </header>

      <div className="payroll-destination-8200">
        <strong>$</strong>
        <span>PAYROLL</span>
      </div>

      <ol className="payroll-stairs-8200">
        {steps.map((step, index) => {
          const item = inventory.get(step.key);
          const status = item?.status || 'REVIEW_REQUIRED';

          return (
            <li
              key={step.key}
              className={`payroll-step-8200 ${status.toLowerCase()}`}
              style={{marginInlineStart:`${index*3}%`}}
            >
              <div className="payroll-step-line-8200">
                <span aria-hidden="true">
                  {symbols[status]}
                </span>
                <strong>{step.label}</strong>
                <span className="payroll-step-status-8200">
                  {labels[status]}
                </span>
              </div>

              {status !== 'COMPLETE' && (
                <small>
                  {item?.detail || 'Status requires confirmation.'}
                </small>
              )}
            </li>
          );
        })}
      </ol>

      <div className="payroll-comments-8200">
        <h4>{settled ? 'Historical payroll — requirements shown for reference' : eligible ? 'Payroll readiness' : 'What is missing?'}</h4>
        <p>{comment}</p>
        {nextResponsibility && !settled && (
          <p><strong>Next responsibility:</strong> {nextResponsibility}</p>
        )}
      </div>
    </section>
  );
}