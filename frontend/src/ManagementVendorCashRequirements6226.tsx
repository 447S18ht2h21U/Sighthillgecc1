import {useEffect,useState} from 'react';

type API=<T>(
  path:string,method?:string,data?:unknown
)=>Promise<T>;

type Amount=string|null;

type Report={
  report_scope:string;
  report_date:string;
  actor_role:string;
  coverage_complete:boolean;
  totals_available:boolean;
  unrecognized_invoice_count:number;
  awaiting_obligation_approval_count:number;
  review_required_count:number;
  fictional_totals:Record<string,Amount>;
  development_only:boolean;
  operational_vendor_liability_created:boolean;
  vendor_payment_authorized:boolean;
  payment_release_authorized:boolean;
  financial_posting_authorized:boolean;
  bank_settlement_verified:boolean;
  actual_vendor_liabilities:null;
  actual_outstanding_vendor_balance:null;
  actual_vendor_payments:null;
};

function cents(value:Amount){

  if(
    value===null||
    !/^[0-9]+[.][0-9]{2}$/.test(value)
  ){
    throw new Error('Vendor forecast amount requires review.');
  }

  const [whole,fraction]=value.split('.');

  const total=Number(whole)*100+Number(fraction);

  if(!Number.isSafeInteger(total)){
    throw new Error('Vendor forecast amount exceeds supported range.');
  }

  return total;
}

function money(value:Amount){

  if(value===null)return 'Not established';

  return (cents(value)/100).toLocaleString('en-US',{
    style:'currency',
    currency:'USD',
  });
}

function validate(data:Report,actorRole:string){

  if(
    data.report_scope!==
      'COMPANY_WIDE_FICTIONAL_ACCOUNTS_PAYABLE'||
    data.actor_role!==actorRole||
    data.development_only!==true||
    data.operational_vendor_liability_created!==false||
    data.vendor_payment_authorized!==false||
    data.payment_release_authorized!==false||
    data.financial_posting_authorized!==false||
    data.bank_settlement_verified!==false||
    data.actual_vendor_liabilities!==null||
    data.actual_outstanding_vendor_balance!==null||
    data.actual_vendor_payments!==null||
    typeof data.coverage_complete!=='boolean'||
    typeof data.totals_available!=='boolean'
  ){
    throw new Error('Vendor cash forecast safeguards require review.');
  }

  const keys=[
    'outstanding_balance',
    'past_due',
    'due_today',
    'due_next_7_days',
    'due_next_30_days',
    'due_next_60_days',
    'due_next_90_days',
  ];

  for(const key of keys){

    if(data.totals_available){

      cents(data.fictional_totals[key]);

    }else if(data.fictional_totals[key]!==null){

      throw new Error('Unestablished vendor forecast amount differs.');
    }
  }

  if(data.totals_available){

    const t=data.fictional_totals;

    const values=[
      t.due_today,
      t.due_next_7_days,
      t.due_next_30_days,
      t.due_next_60_days,
      t.due_next_90_days,
    ].map(cents);

    if(
      values.some(
        (value,index)=>index>0&&value<values[index-1]
      )||
      cents(t.past_due)+values[4]>
        cents(t.outstanding_balance)
    ){
      throw new Error('Vendor due-date forecasts do not reconcile.');
    }
  }

  return data;
}

export function ManagementVendorCashRequirements6226({
  api,actorRole,revision,onOpen,
}:{
  api:API;
  actorRole:string;
  revision:number;
  onOpen:()=>void;
}){

  const [report,setReport]=useState<Report|null>(null);
  const [loading,setLoading]=useState(true);
  const [error,setError]=useState('');
  const [refresh,setRefresh]=useState(0);
  const [horizon,setHorizon]=useState('30');

  useEffect(()=>{

    let active=true;

    setLoading(true);
    setReport(null);
    setError('');

    void api<Report>('accounts-payable-summary/')
      .then(result=>{

        if(active)setReport(validate(result,actorRole));

      }).catch(reason=>{

        if(active)setError((reason as Error).message);

      }).finally(()=>{

        if(active)setLoading(false);
      });

    return ()=>{active=false;};

  },[api,actorRole,revision,refresh]);

  const totals=report?.fictional_totals;

  return <section
    className="management-section-6113"
    style={{marginBottom:18}}>

    <div className="management-period-heading-6117A">

      <div>
        <h2>Upcoming vendor obligations</h2>
        <p className="muted">
          Accounts Payable - fictional financial forecast.
        </p>
      </div>

      <button type="button" className="quiet"
        disabled={loading}
        onClick={()=>setRefresh(value=>value+1)}>
        Refresh vendor forecast
      </button>

    </div>

    {loading&&<p role="status">
      Checking vendor financial obligations...
    </p>}

    {error&&<p role="alert" className="error">
      Vendor forecast unavailable: {error}
    </p>}

    {report&&totals&&<>

      <label>
        Payment due-date period
        <select value={horizon}
          onChange={event=>setHorizon(event.target.value)}>

          {['7','30','60','90'].map(days=>
            <option key={days} value={days}>
              Next {days} days
            </option>
          )}

        </select>
      </label>

      <div className="management-summary-6117A">

        {[
          ['Approved fictional outstanding balance',
            money(totals.outstanding_balance)],
          ['Past due',
            money(totals.past_due)],
          ['Due within '+horizon+' days',
            money(totals['due_next_'+horizon+'_days'])],
        ].map(([label,value])=>
          <div key={label}>
            <span>{label}</span>
            <strong>{value}</strong>
          </div>
        )}

      </div>

      {!report.coverage_complete&&
        <div role="status" className="management-review-6117A">

          <strong>Vendor financial forecast is incomplete.</strong>

          <p>
            {report.unrecognized_invoice_count}
            {' '}invoice(s) need financial review;
            {' '}{report.awaiting_obligation_approval_count}
            {' '}obligation(s) await approval;
            {' '}{report.review_required_count}
            {' '}source record(s) require attention.
          </p>

        </div>
      }

      <p className="muted">
        Due-date amounts include obligations due today
        and exclude past-due amounts shown separately.
        Fictional vendor obligations are not included in
        actual cash balances or combined cash forecasts.
      </p>

    </>}

    <button type="button"
      onClick={onOpen}>
      Open Accounts Payable
    </button>

  </section>;
}
