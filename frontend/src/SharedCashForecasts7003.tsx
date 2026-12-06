import {useEffect,useRef,useState} from 'react';
import {ProcessingBanner6279} from './ProcessingBanner6279';
import './SharedExecutiveFinancialSummary6999.css';

type API=<T>(
  path:string,method?:string,data?:unknown
)=>Promise<T>;

type Dict=Record<string,unknown>;

type Horizon='weekly'|'monthly';

const subtotalFields=[
  ['Known dated collections','known_expected_inflows'],
  ['Known dated cash requirements','known_expected_outflows'],
  ['Known dated net movement','known_expected_net_movement'],
  ['Overdue expected collections','overdue_expected_inflows'],
  ['Overdue cash requirements','overdue_cash_requirements'],
  ['Expected collections without established dates','undated_expected_inflows'],
  ['Cash requirements without established dates','undated_cash_requirements'],
] as const;

const scenarioFields=[
  ['Assumed opening cash','assumed_opening_cash'],
  ['Projected closing cash','projected_closing_cash'],
  ['Potential period-end funding shortfall','potential_period_end_funding_shortfall'],
  ['Funding shortfall without expected collections','funding_shortfall_without_expected_collections'],
] as const;

const periodMoneyFields=[
  'known_expected_inflows',
  'known_expected_outflows',
  'known_expected_net_movement',
] as const;

const periodScenarioFields=[
  'assumed_opening_cash',
  'projected_closing_cash',
  'potential_period_end_funding_shortfall',
] as const;

const eventGroups=[
  ['Expected collections and payments without established dates','undated_events'],
  ['Overdue expected cash events','overdue_events'],
  ['Unresolved cash events','unresolved_events'],
  ['Settled events excluded from forecasts','excluded_settled_events'],
  ['Pipeline events excluded from forecasts','excluded_pipeline_events'],
  ['Cash events outside this forecast horizon','outside_horizon_events'],
] as const;

function object(value:unknown):Dict{
  if(!value||typeof value!=='object'||Array.isArray(value)){
    throw new Error('Cash forecast information requires review.');
  }
  return value as Dict;
}

function text(value:unknown):string{
  if(typeof value!=='string'||!value.trim()){
    throw new Error('Required cash forecast information is unavailable.');
  }
  return value;
}

function count(value:unknown):number{
  if(typeof value!=='number'||!Number.isSafeInteger(value)||value<0){
    throw new Error('Cash source record count requires review.');
  }
  return value;
}

function records(value:unknown):Dict[]{
  if(!Array.isArray(value)){
    throw new Error('Supporting cash records require review.');
  }
  return value.map(object);
}

function strings(value:unknown):string[]{
  if(!Array.isArray(value)){
    throw new Error('Cash forecast review information is unavailable.');
  }
  return value.map(text);
}

function digest(value:unknown){
  return /^[a-f0-9]{64}$/.test(text(value));
}

function cents(value:unknown):bigint{
  if(typeof value!=='string'||!/^-?\d{1,16}\.\d{2}$/.test(value)){
    throw new Error('Cash forecast amount requires review.');
  }
  return BigInt(value.replace('.',''));
}

function money(value:unknown):string{
  if(value===null)return 'Not established';

  const total=cents(value);
  const absolute=total<0n?-total:total;

  const formatted=
    '$'+(absolute/100n).toLocaleString('en-US')+
    '.'+(absolute%100n).toString().padStart(2,'0');

  return total<0n?'('+formatted+')':formatted;
}

function dateValue(value:unknown):string{
  const date=text(value);

  if(
    !/^\d{4}-\d{2}-\d{2}$/.test(date)||
    Number.isNaN(Date.parse(date))||
    new Date(date).toISOString().slice(0,10)!==date
  ){
    throw new Error('Cash forecast date requires review.');
  }

  return date;
}

function dateLabel(value:unknown):string{
  if(value===null)return 'Not established';

  const [year,month,day]=dateValue(value).split('-');

  return `${month}/${day}/${year}`;
}

function nextDate(value:string){
  const date=new Date(dateValue(value)+'T00:00:00Z');

  date.setUTCDate(date.getUTCDate()+1);

  return date.toISOString().slice(0,10);
}

function verifyReadOnly(data:Dict){
  if(
    data.development_only!==true||
    data.read_only!==true||
    data.actual_cash_forecast_established!==false||
    data.financial_posting_authorized!==false||
    data.payment_release_authorized!==false||
    data.lender_submission_authorized!==false||
    data.actual_bank_balance!==null
  ){
    throw new Error('Cash forecast safeguards require review.');
  }
}

function validateEvent(raw:unknown){
  const event=object(raw);

  text(event.event_id);
  text(event.source_reference);
  text(event.category);
  text(event.timing_basis);
  text(event.status);

  if(event.expected_date!==null){
    dateValue(event.expected_date);
  }

  if(event.amount!==null){
    if(cents(event.amount)<0n){
      throw new Error('Unexpected negative cash event amount.');
    }
  }

  if(
    !['INFLOW','OUTFLOW'].includes(text(event.direction))||
    typeof event.already_settled!=='boolean'||
    typeof event.source_evidence_verified!=='boolean'||
    event.development_only!==true||
    event.financial_posting_authorized!==false||
    event.payment_release_authorized!==false||
    !digest(event.event_digest)||
    !digest(event.source_digest)
  ){
    throw new Error('Cash event safeguards require review.');
  }

  return event;
}

function validateHorizon(
  raw:unknown,
  horizon:Horizon,
  inventory:Dict,
  sourceEvents:Map<string,Dict>,
){
  const forecast=object(raw);

  verifyReadOnly(forecast);

  const expectedCount=horizon==='weekly'?13:12;
  const expectedHorizon=horizon==='weekly'?'13_WEEK':'12_MONTH';

  if(
    forecast.policy_version!=='SHARED_CASH_FORECAST_6961'||
    forecast.horizon!==expectedHorizon||
    forecast.source_scope!==inventory.source_scope||
    forecast.source_inventory_digest!==inventory.source_inventory_digest||
    forecast.as_of!==inventory.as_of||
    forecast.currency!=='USD'||
    forecast.expected_receipts_are_guaranteed!==false||
    forecast.routine_arithmetic_approval_required!==false||
    typeof forecast.forecast_complete!=='boolean'||
    typeof forecast.known_subtotals_only!=='boolean'||
    typeof forecast.scenario_projection_available!=='boolean'||
    typeof forecast.intraperiod_liquidity_verified!=='boolean'||
    !digest(forecast.forecast_digest)
  ){
    throw new Error('Cash forecast horizon requires review.');
  }

  const periods=records(forecast.periods);

  if(
    count(forecast.period_count)!==expectedCount||
    periods.length!==expectedCount
  ){
    throw new Error('Cash forecast period count differs.');
  }

  for(const [,key] of subtotalFields){
    cents(forecast[key]);
  }

  for(const [,key] of scenarioFields){
    money(forecast[key]);
  }

  if(
    forecast.scenario_projection_available===false&&
    scenarioFields.some(([,key])=>forecast[key]!==null)
  ){
    throw new Error('Unsupported cash projection presented.');
  }

  const included=new Set<string>();

  let inflows=0n;
  let outflows=0n;

  let priorEnd='';

  for(const [index,row] of periods.entries()){
    const start=dateValue(row.period_start);
    const end=dateValue(row.period_end);

    if(
      row.sequence!==index+1||
      start>end||
      (index===0&&start!==forecast.as_of)||
      (priorEnd!==''&&start!==nextDate(priorEnd))
    ){
      throw new Error('Cash forecast period dates do not reconcile.');
    }

    priorEnd=end;

    for(const key of periodMoneyFields){
      cents(row[key]);
    }

    for(const key of periodScenarioFields){
      money(row[key]);

      if(
        forecast.scenario_projection_available===false&&
        row[key]!==null
      ){
        throw new Error('Unsupported period cash balance.');
      }
    }

    const rowIn=cents(row.known_expected_inflows);
    const rowOut=cents(row.known_expected_outflows);

    if(
      rowIn<0n||
      rowOut<0n||
      rowIn-rowOut!==cents(row.known_expected_net_movement)
    ){
      throw new Error('Cash forecast period amounts do not reconcile.');
    }

    inflows+=rowIn;
    outflows+=rowOut;

    for(const id of strings(row.included_event_ids)){
      const event=sourceEvents.get(id);

      if(
        !event||
        included.has(id)||
        event.already_settled===true||
        event.expected_date===null||
        dateValue(event.expected_date)<start||
        dateValue(event.expected_date)>end
      ){
        throw new Error('Cash event timing or duplication requires review.');
      }

      included.add(id);
    }
  }

  if(
    priorEnd!==dateValue(forecast.through)||
    inflows!==cents(forecast.known_expected_inflows)||
    outflows!==cents(forecast.known_expected_outflows)||
    inflows-outflows!==cents(forecast.known_expected_net_movement)||
    included.size!==count(forecast.included_event_count)||
    sourceEvents.size!==count(forecast.source_event_count)
  ){
    throw new Error('Cash forecast horizon totals require reconciliation.');
  }

  const classified=new Set(included);

  const groups=eventGroups.map(([label,key])=>{
    const events=records(forecast[key]).map(validateEvent);

    for(const event of events){
      const id=text(event.event_id);
      const original=sourceEvents.get(id);

      if(
        !original||
        original.event_digest!==event.event_digest||
        classified.has(id)
      ){
        throw new Error('Duplicate or unmatched cash forecast source.');
      }

      if(key==='undated_events'&&event.expected_date!==null){
        throw new Error('Undated cash event has an established date.');
      }

      if(
        key==='excluded_settled_events'&&
        event.already_settled!==true
      ){
        throw new Error('Excluded settlement status differs.');
      }

      classified.add(id);
    }

    return {label,key,events};
  });

  if(classified.size!==sourceEvents.size){
    throw new Error('Cash forecast source classification is incomplete.');
  }

  for(const [key,inKey,outKey] of [
    ['undated_events','undated_expected_inflows','undated_cash_requirements'],
    ['overdue_events','overdue_expected_inflows','overdue_cash_requirements'],
  ] as const){
    const events=groups.find(row=>row.key===key)?.events||[];

    let totalIn=0n;
    let totalOut=0n;

    for(const event of events){
      if(event.amount===null){
        throw new Error('Known cash subtotal includes an unknown amount.');
      }

      if(event.direction==='INFLOW'){
        totalIn+=cents(event.amount);
      }else{
        totalOut+=cents(event.amount);
      }
    }

    if(
      totalIn!==cents(forecast[inKey])||
      totalOut!==cents(forecast[outKey])
    ){
      throw new Error('Cash event subtotals require reconciliation.');
    }
  }

  const requirements=strings(forecast.unresolved_requirements);

  return {forecast,periods,groups,requirements};
}

function validateReport(raw:unknown){
  const report=object(raw);

  verifyReadOnly(report);

  if(!digest(report.combined_forecast_digest)){
    throw new Error('Combined cash forecast evidence is unavailable.');
  }

  const inventory=object(report.source_inventory);

  verifyReadOnly(inventory);

  if(
    inventory.policy_version!=='SHARED_CASH_SOURCES_6962'||
    inventory.source_scope!=='FICTIONAL_SOURCE_INVENTORY'||
    inventory.live_application_sources_read!==true||
    inventory.customer_collection_overlap_prevented!==true||
    inventory.outgoing_cash_sources_consolidated!==true||
    !digest(inventory.source_inventory_digest)
  ){
    throw new Error('Shared cash source safeguards require review.');
  }

  dateValue(inventory.as_of);

  const sourceEvents=new Map<string,Dict>();

  for(const event of records(inventory.events).map(validateEvent)){
    const id=text(event.event_id);

    if(sourceEvents.has(id)){
      throw new Error('Duplicate shared cash source event.');
    }

    sourceEvents.set(id,event);
  }

  const weekly=validateHorizon(
    report.weekly_forecast,
    'weekly',
    inventory,
    sourceEvents,
  );

  const monthly=validateHorizon(
    report.monthly_forecast,
    'monthly',
    inventory,
    sourceEvents,
  );

  return {report,inventory,sourceEvents,weekly,monthly};
}

type ValidatedReport=ReturnType<typeof validateReport>;

function CashTable({
  title,data,fields,
}:{
  title:string;
  data:Dict;
  fields:readonly (readonly [string,string])[];
}){
  return <section className="ves6999-panel">
    <h3>{title}</h3>
    <table className="ves6999-table">
      <tbody>
        {fields.map(([label,key])=>
          <tr key={key}>
            <th scope="row">{label}</th>
            <td>{money(data[key])}</td>
          </tr>
        )}
      </tbody>
    </table>
  </section>;
}

function readable(value:unknown){
  return text(value).toLowerCase()
    .replaceAll('_',' ')
    .replace(/^./,character=>character.toUpperCase());
}

export function SharedCashForecasts7003({
  api,onBack,embedded=false,
}:{
  api:API;
  onBack:()=>void;
  embedded?:boolean;
}){
  const [report,setReport]=useState<ValidatedReport|null>(null);
  const [horizon,setHorizon]=useState<Horizon>('weekly');
  const [loading,setLoading]=useState(false);
  const [error,setError]=useState('');
  const [revision,setRevision]=useState(embedded?1:0);

  const apiRef=useRef(api);
  apiRef.current=api;

  useEffect(()=>{
    if(revision===0)return;

    let active=true;

    setReport(null);
    setLoading(true);
    setError('');

    void apiRef.current<unknown>(
      'shared-financial-reporting/cash-forecasts/'
    ).then(raw=>{
      if(active)setReport(validateReport(raw));
    }).catch(reason=>{
      if(active){
        setReport(null);
        setError(reason instanceof Error
          ?reason.message
          :'Unable to load cash forecasts.');
      }
    }).finally(()=>{
      if(active)setLoading(false);
    });

    return ()=>{active=false;};
  },[revision]);

  const current=report
    ?horizon==='weekly'
      ?report.weekly
      :report.monthly
    :null;

  const f=current?.forecast;

  return <section className="ves6999"
    aria-label="Cash Forecasts">

    <div>
      <button type="button" className="quiet"
        onClick={onBack}>
        {embedded?'Hide cash forecasts':'Back to financial reports'}
      </button>
    </div>

    <div className="ves6999-heading">
      <h2>{embedded?'Upcoming cash requirements - detailed forecast':'Cash Forecasts'}</h2>
      <p>Green Energy Contracting Corporation</p>
    </div>

    <p className="ves6999-notice">
      Fictional acceptance records. Expected collections are
      not guaranteed receipts. Known dated amounts do not
      represent all future collections or payments.
    </p>

    <div className="ves6999-period">
      <button type="button"
        disabled={loading}
        onClick={()=>setRevision(value=>value+1)}>
        {revision===0?'View cash forecasts':'Refresh cash forecasts'}
      </button>
    </div>

    {loading&&<ProcessingBanner6279
      title="Preparing your cash forecasts..."
      detail="VERIDIAN is checking customer collections, vendor obligations and compensation requirements."
    />}

    {error&&<p role="alert" className="error">{error}</p>}

    {revision===0&&<p>
      View the current cash requirements and both forecasting horizons.
    </p>}

    {report&&current&&f&&<>
      <p className="ves6999-dates">
        Forecast as of: {dateLabel(f.as_of)}
      </p>

      <div className="ves6999-reconciliation"
        data-reconciled={f.forecast_complete===true}>
        {f.forecast_complete===true
          ?'Fictional forecast source requirements satisfied'
          :'Forecast requires additional information'}
      </div>

      <div className="ves6999-metrics">
        {([
          ['Expected collections without established dates',
            f.undated_expected_inflows],
          ['Cash requirements without established dates',
            f.undated_cash_requirements],
          ['Actual verified bank balance',
            f.actual_bank_balance],
          ['Projected closing cash',
            f.projected_closing_cash],
        ] as [string,unknown][]).map(([label,value])=>
          <div key={label} className="ves6999-metric">
            <span>{label}</span>
            <strong>{money(value)}</strong>
          </div>
        )}
      </div>

      <nav className="ves6999-period"
        aria-label="Cash forecast horizon">
        {([
          ['weekly','13-Week Cash Forecast'],
          ['monthly','12-Month Cash Forecast'],
        ] as [Horizon,string][]).map(([key,label])=>
          <button type="button"
            key={key}
            aria-pressed={horizon===key}
            style={horizon===key
              ?{
                background:'#142B3B',
                color:'#FFFFFF',
                borderColor:'#142B3B',
              }
              :undefined}
            onClick={()=>setHorizon(key)}>
            {label}
          </button>
        )}
      </nav>

      <section className="ves6999-panel">
        <h3>{horizon==='weekly'
          ?'13-Week Cash Forecast'
          :'12-Month Cash Forecast'}</h3>

        <p>
          {dateLabel(f.as_of)}
          {' to '}{dateLabel(f.through)}
        </p>

        <p>
          Only cash events with supported dates are assigned
          to forecast periods. A zero dated subtotal does
          not mean that no cash will be needed.
        </p>

        <div style={{overflowX:'auto'}}>
          <table className="ves6999-table"
            style={{minWidth:720}}>
            <thead>
              <tr>
                <th>Period</th>
                <th>Known collections</th>
                <th>Known requirements</th>
                <th>Known net movement</th>
                <th>Projected closing cash</th>
              </tr>
            </thead>

            <tbody>
              {current.periods.map(row=>
                <tr key={count(row.sequence)}>
                  <th scope="row">
                    {dateLabel(row.period_start)}
                    {' to '}{dateLabel(row.period_end)}
                  </th>
                  <td>{money(row.known_expected_inflows)}</td>
                  <td>{money(row.known_expected_outflows)}</td>
                  <td>{money(row.known_expected_net_movement)}</td>
                  <td>{money(row.projected_closing_cash)}</td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </section>

      <CashTable
        title="Known cash requirements and collections"
        data={f}
        fields={subtotalFields}/>

      <CashTable
        title="Cash balance and funding projections"
        data={f}
        fields={scenarioFields}/>

      <section className="ves6999-panel">
        <h3>Information still required</h3>

        {current.requirements.length===0
          ?<p>No additional requirements reported.</p>
          :<ul className="ves6999-limitations">
            {current.requirements.map((label,index)=>
              <li key={index}>{label}</li>
            )}
          </ul>}
      </section>

      <section className="ves6999-panel">
        <h3>Supporting cash events</h3>

        <p>Shared cash source records: {report.sourceEvents.size}</p>
        <p>Cash events included in dated periods: {count(f.included_event_count)}</p>

        {current.groups.map(group=>
          <details key={group.key}>
            <summary>
              {group.label} ({group.events.length})
            </summary>

            {group.events.length===0
              ?<p>No records in this category.</p>
              :<div style={{overflowX:'auto'}}>
                <table className="ves6999-table"
                  style={{minWidth:600}}>
                  <thead>
                    <tr>
                      <th>Cash event</th>
                      <th className="ves6999-text-column">Direction</th>
                      <th>Amount</th>
                      <th className="ves6999-text-column">Expected date</th>
                    </tr>
                  </thead>

                  <tbody>
                    {group.events.map(event=>
                      <tr key={text(event.event_id)}>
                        <th scope="row">
                          {readable(event.category)}
                          <details>
                            <summary>Source details</summary>
                            <p>{readable(event.timing_basis)}</p>
                            <p>Status: {readable(event.status)}</p>
                            <p className="ves6999-digest">
                              {text(event.source_reference)}
                            </p>
                          </details>
                        </th>
                        <td className="ves6999-text-column">{event.direction==='INFLOW'
                          ?'Collection':'Payment'}</td>
                        <td>{money(event.amount)}</td>
                        <td className="ves6999-text-column">{dateLabel(event.expected_date)}</td>
                      </tr>
                    )}
                  </tbody>
                </table>
              </div>}
          </details>
        )}
      </section>

      <details className="ves6999-panel">
        <summary>Cash forecast verification details</summary>

        <p className="ves6999-digest">
          Combined forecast fingerprint:
          {' '}{text(report.report.combined_forecast_digest)}
        </p>

        <p className="ves6999-digest">
          Shared source fingerprint:
          {' '}{text(report.inventory.source_inventory_digest)}
        </p>

        <p className="ves6999-digest">
          Selected forecast fingerprint:
          {' '}{text(f.forecast_digest)}
        </p>
      </details>
    </>}
  </section>;
}