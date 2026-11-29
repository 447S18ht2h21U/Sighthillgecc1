import {BankFinancingPackage6246} from './BankFinancingPackage6246';
import {useEffect,useState} from 'react';

type API=<T>(
  path:string,method?:string,data?:unknown
)=>Promise<T>;

type Readiness={
  report_scope:string;
  actor_role:string;
  development_only:boolean;
  lender_ready:boolean;
  accounting_policy_approved:boolean;
  actual_general_ledger_established:boolean;
  actual_opening_balances_established:boolean;
  actual_financial_statement_established:boolean;
  bank_reconciliation_established:boolean;
  operational_posting_enabled:boolean;
  financial_posting_authorized:boolean;
};

export function BankFinancingCenter6234({
  api,onBack,onAccounting,
}:{
  api:API;
  onBack:()=>void;
  onAccounting:()=>void;
}){

  const [packageOpen,setPackageOpen]=useState(false);

  const [data,setData]=useState<Readiness|null>(null);
  const [error,setError]=useState('');

  useEffect(()=>{

    let active=true;

    void api<Readiness>('corporate-accounting/')
      .then(result=>{

        if(!active)return;

        if(
          result.report_scope!==
            'FICTIONAL_CORPORATE_ACCOUNTING_WORKSPACE'||
          !['CEO','COMPTROLLER'].includes(result.actor_role)||
          result.development_only!==true||
          result.lender_ready!==false||
          result.accounting_policy_approved!==false||
          result.actual_general_ledger_established!==false||
          result.actual_opening_balances_established!==false||
          result.actual_financial_statement_established!==false||
          result.bank_reconciliation_established!==false||
          result.operational_posting_enabled!==false||
          result.financial_posting_authorized!==false
        ){
          throw new Error(
            'Financing readiness information requires review.'
          );
        }

        setData(result);

      }).catch(()=>{

        if(active)setError(
          'Unable to verify financing readiness.'
        );

      });

    return ()=>{active=false;};

  },[api]);

  const groups=[
    {
      title:'Corporate financial statements',
      items:[
        'Income Statement',
        'Balance Sheet',
        'Statement of Cash Flows',
        'Historical and comparative financial statements',
      ],
    },
    {
      title:'Supporting financial schedules',
      items:[
        'Accounts Receivable and Accounts Payable aging',
        'Business debt and repayment schedule',
        'Assets, inventory and collateral',
        'Shareholders equity and capital contributions',
        'Bank reconciliation',
      ],
    },
    {
      title:'Lending and repayment analysis',
      items:[
        'Working capital and financial ratios',
        'Debt service coverage analysis',
        '12-month monthly financial projections',
        'Five-year annual financial projections',
        'Signed contract backlog',
        'Sources and uses of loan proceeds',
      ],
    },
  ];

  if(packageOpen){

    return <BankFinancingPackage6246
      api={api}
      onBack={()=>setPackageOpen(false)}
    />;
  }

  return <section className="management-section-6113">

    <div className="management-period-heading-6117A">

      <div>
        <h2>Bank &amp; SBA Financing Center</h2>
        <p>Green Energy Contracting Corporation</p>
      </div>

      <button type="button" className="quiet"
        onClick={onBack}>
        Corporate Financial Reports
      </button>

    </div>

    <div className="management-review-6117A">

      <strong>Internal financing review available</strong>

      <p>
        VERIDIAN is being developed to generate a complete,
        reconciled financial package for commercial lenders
        and SBA financing applications.
      </p>

      <p>
        This workspace does not establish loan eligibility
        or certify financial statements.
      </p>

    </div>

    {error&&<p role="alert" className="error">
      {error}
    </p>}

    {!error&&!data&&<p role="status">
      Checking financial readiness...
    </p>}

    {data&&<>

      <h3>Financial readiness</h3>

      <div className="management-table-6113">
        <table>
          <thead>
            <tr>
              <th>Requirement</th>
              <th>Status</th>
            </tr>
          </thead>
          <tbody>
            {[
              'Accounting policy approval',
              'Verified actual opening balances',
              'Operational general ledger',
              'Reconciled financial statements',
              'Bank reconciliation',
            ].map(item=>
              <tr key={item}>
                <td>{item}</td>
                <td>Not established</td>
              </tr>
            )}
          </tbody>
        </table>
      </div>

      <button type="button"
        onClick={onAccounting}>
        Corporate Accounting
      </button>

    </>}

    <h3>Planned financing package contents</h3>

    {groups.map(group=>
      <section key={group.title}>

        <h4>{group.title}</h4>

        <ul>
          {group.items.map(item=>
            <li key={item}>{item}</li>
          )}
        </ul>

      </section>
    )}

    <button type="button"
      disabled={!data||Boolean(error)}
      onClick={()=>setPackageOpen(true)}>
      Generate Internal Review Package
    </button>

    <button type="button" disabled>
      Generate Lender-Ready Financing Package
    </button>

    <p className="muted">
      Internal review identifies available records and missing
      information. A lender-ready package requires verified actual
      financial sources, reconciliation and independent review.
    </p>

  </section>;
}
