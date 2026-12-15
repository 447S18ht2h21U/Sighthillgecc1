import {useEffect,useRef,useState} from 'react';
import {ProcessingBanner6279} from './ProcessingBanner6279';
import './SharedExecutiveFinancialSummary6999.css';

type API=<T>(
  path:string,method?:string,data?:unknown
)=>Promise<T>;

type Dict=Record<string,unknown>;

type ProjectChoice={
  id:string;
  label:string;
};

const financialFields=[
  ['Revenue','revenue'],
  ['Total expenses','expenses'],
  ['Project profit','profit'],
  ['Net recorded cash movement','net_cash_movement'],
  ['Customer receivables','customer_receivables'],
  ['Customer deposits','customer_deposits'],
  ['Vendor payables','vendor_payables'],
  ['Employee compensation payable','employee_compensation_payable'],
  ['Contractor compensation payable','contractor_compensation_payable'],
  ['Unremitted payroll deductions','unremitted_payroll_deductions'],
] as const;

function object(value:unknown):Dict{
  if(!value||typeof value!=='object'||Array.isArray(value)){
    throw new Error('Project financial information requires review.');
  }
  return value as Dict;
}

function text(value:unknown):string{
  if(typeof value!=='string'||!value.trim()){
    throw new Error('Required project information is unavailable.');
  }
  return value;
}

function uuid(value:unknown):string{
  const id=text(value);

  if(!/^[a-f0-9]{8}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{12}$/i.test(id)){
    throw new Error('Project identification requires review.');
  }

  return id;
}

function records(value:unknown):Dict[]{
  if(!Array.isArray(value)){
    throw new Error('Supporting project financial records require review.');
  }
  return value.map(object);
}

function digest(value:unknown){
  return /^[a-f0-9]{64}$/.test(text(value));
}

function count(value:unknown):number{
  if(typeof value!=='number'||!Number.isSafeInteger(value)||value<0){
    throw new Error('Project accounting record count requires review.');
  }
  return value;
}

function cents(value:unknown):bigint{
  if(typeof value!=='string'||!/^-?\d{1,16}\.\d{2}$/.test(value)){
    throw new Error('Project financial amount requires review.');
  }
  return BigInt(value.replace('.',''));
}

function money(value:unknown):string{
  if(value===null)return 'Not established';

  const total=cents(value);
  const absolute=total<0n?-total:total;
  const whole=(absolute/100n).toLocaleString('en-US');
  const fraction=(absolute%100n).toString().padStart(2,'0');
  const result='$'+whole+'.'+fraction;

  return total<0n?'('+result+')':result;
}

function percent(value:unknown):string{
  if(value===null)return 'Not established';

  if(typeof value!=='string'||!/^-?\d+\.\d{2}$/.test(value)){
    throw new Error('Project profit margin requires review.');
  }

  return value+'%';
}

function validateActivity(raw:unknown){
  const activity=object(raw);

  for(const [,key] of financialFields){
    cents(activity[key]);
  }

  percent(activity.profit_margin_percent);

  if(
    cents(activity.revenue)-cents(activity.expenses)
      !==cents(activity.profit)
  ){
    throw new Error('Project revenue and expenses do not reconcile.');
  }

  const expenses=records(activity.expense_breakdown);
  const seen=new Set<string>();

  let total=0n;

  for(const row of expenses){
    const code=text(row.account_code);

    text(row.account_name);

    if(seen.has(code)){
      throw new Error('Duplicate project expense account.');
    }

    seen.add(code);
    total+=cents(row.amount);
  }

  if(total!==cents(activity.expenses)){
    throw new Error('Project expense breakdown does not reconcile.');
  }

  const movements=object(activity.account_movements);

  for(const value of Object.values(movements)){
    cents(value);
  }

  return {activity,expenses};
}

function validateReport(raw:unknown,projectId:string){
  const report=object(raw);

  if(
    report.policy_version!=='SHARED_PROJECT_PROFITABILITY_6959'||
    uuid(report.project_id)!==projectId||
    report.development_only!==true||
    report.read_only!==true||
    report.financial_posting_authorized!==false||
    report.production_accounting_policy_approved!==false||
    report.corporate_net_income_equivalence_claimed!==false||
    report.routine_calculation_approval_required!==false||
    report.live_ledger_evidence_verified!==true||
    report.actual_bank_balance!==null||
    !digest(report.profitability_digest)||
    !digest(report.source_inventory_digest)
  ){
    throw new Error('Shared project profitability safeguards require review.');
  }

  uuid(report.msr_id);

  const projected=validateActivity(
    report.projected_completed_accounting
  );

  const approved=validateActivity(
    report.approved_ledger_activity
  );

  const expected=count(report.expected_journal_count);
  const accepted=count(report.approved_journal_count);
  const pending=count(report.pending_journal_count);
  const unprepared=count(report.unprepared_journal_count);

  if(
    accepted+pending+unprepared!==expected||
    !Array.isArray(report.approved_source_references)||
    !Array.isArray(report.pending_source_references)||
    report.approved_source_references.length!==accepted||
    new Set(report.approved_source_references).size!==accepted
  ){
    throw new Error('Project accounting source counts do not reconcile.');
  }

  const reconciled=report.complete_accounting_reconciled;

  if(typeof reconciled!=='boolean'){
    throw new Error('Project reconciliation status requires review.');
  }

  if(reconciled){
    if(
      report.status!=='RECONCILED_FICTIONAL_PROJECT'||
      expected===0||
      accepted!==expected||
      pending!==0||
      unprepared!==0||
      cents(report.completed_project_profit)!==
        cents(approved.activity.profit)||
      report.completed_project_profit_margin_percent!==
        approved.activity.profit_margin_percent
    ){
      throw new Error('Completed project profitability does not reconcile.');
    }

    for(const [,key] of financialFields){
      if(cents(projected.activity[key])!==cents(approved.activity[key])){
        throw new Error('Completed and approved project accounting differs.');
      }
    }
  }else if(
    report.completed_project_profit!==null||
    report.completed_project_profit_margin_percent!==null
  ){
    throw new Error('Incomplete accounting cannot establish completed project profit.');
  }

  const evidence=records(report.journal_evidence);

  if(reconciled&&evidence.length!==accepted){
    throw new Error('Completed project journal evidence count differs.');
  }

  return {
    report,projected,approved,
    expected,accepted,pending,unprepared,
    reconciled,
  };
}

type ValidatedReport=ReturnType<typeof validateReport>;

function validateAuthoritativeResults7942(
  raw:unknown,projectId:string
){
  const data=object(raw);

  if(
    uuid(data.project_id)!==projectId||
    data.development_only!==true||
    data.read_only!==true||
    data.financial_posting_authorized!==false
  ){
    throw new Error(
      'Project financial information requires review.'
    );
  }

  uuid(data.msr_id);

  const partial=data.policy_version===
    'INTEGRATED_ACCOUNTING_PARTIAL_7938';

  if(partial){

    if(
      !digest(data.partial_accounting_digest)||
      data.financial_information_available!==true||
      data.corporate_accounting_complete!==false||
      data.vendor_balance_approved!==false||
      data.vendor_accounting!==null||
      data.actual_outstanding_vendor_balance!==null||
      data.journal_creation_available!==false||
      data.actual_payment_authorized!==false
    ){
      throw new Error(
        'Project financial status requires review.'
      );
    }

    const revenue=cents(data.approved_retail_price);
    const expenses=cents(data.approved_total_expenses);
    const compensation=cents(data.approved_compensation_expenses);
    const otherExpenses=cents(data.approved_noncompensation_expenses);
    const profit=cents(data.company_profit);

    if(
      revenue-expenses!==profit||
      compensation+otherExpenses!==expenses||
      cents(data.confirmed_customer_funds)!==revenue
    ){
      throw new Error(
        'Approved project financial totals differ.'
      );
    }

    return {
      partial:true as const,
      data,
    };
  }

  if(!digest(data.accounting_source_digest)){
    throw new Error(
      'Complete project accounting identification requires review.'
    );
  }

  return {
    partial:false as const,
    data,
  };
}

type AuthoritativeResults7942=
  ReturnType<typeof validateAuthoritativeResults7942>;


function validateChoices(raw:unknown):ProjectChoice[]{
  const rows=records(raw);
  const seen=new Set<string>();

  return rows.map(row=>{
    const id=uuid(row.id);
    const code=text(row.code);

    uuid(row.msr_id);

    if(seen.has(id)){
      throw new Error(
        'Duplicate authorized project identification.'
      );
    }

    seen.add(id);

    return {id,label:code};
  });
}

function ActivityTable({
  title,data,
}:{
  title:string;
  data:ReturnType<typeof validateActivity>;
}){
  return <section className="ves6999-panel">
    <h3>{title}</h3>

    <table className="ves6999-table">
      <tbody>
        {financialFields.map(([label,key])=>
          <tr key={key} className={key===`profit`||key===`expenses`?`ves6999-financial-total`:undefined}>
            <th scope="row">
              {key==='profit'?<strong>{label}</strong>:label}
            </th>
            <td>{money(data.activity[key])}</td>
          </tr>
        )}

        <tr>
          <th scope="row">Profit margin</th>
          <td>{percent(data.activity.profit_margin_percent)}</td>
        </tr>
      </tbody>
    </table>

    <details>
      <summary>Expense breakdown</summary>

      {data.expenses.length===0
        ?<p>No expenses established in this reporting source.</p>
        :<table className="ves6999-table">
          <tbody>
            {data.expenses.map(row=>
              <tr key={text(row.account_code)}>
                <th scope="row">{text(row.account_name)}</th>
                <td>{money(row.amount)}</td>
              </tr>
            )}
          </tbody>
        </table>}
    </details>
  </section>;
}

export function SharedProjectProfitability7002({
  api,initialProjectId='',
  onProjectChange,
}:{
  api:API;
  initialProjectId?:string;
  onProjectChange?:(projectId:string)=>void;
}){
  const [projects,setProjects]=useState<ProjectChoice[]>([]);
  const [projectId,setProjectId]=useState(initialProjectId);

  const [selection,setSelection]=useState('');
  const [report,setReport]=useState<ValidatedReport|null>(null);
  const [authoritative7942,setAuthoritative7942]=
    useState<AuthoritativeResults7942|null>(null);

  const [ledgerRequested7942,setLedgerRequested7942]=
    useState(false);

  const [ledgerLoading7942,setLedgerLoading7942]=
    useState(false);

  const [ledgerError7942,setLedgerError7942]=
    useState('');
  const [loading,setLoading]=useState(false);
  const [loadingProjects,setLoadingProjects]=useState(true);
  const [projectError,setProjectError]=useState('');
  const [error,setError]=useState('');
  const [revision,setRevision]=useState(0);

  const [projectRevision,setProjectRevision]=useState(0);

  const apiRef=useRef(api);
  apiRef.current=api;

  useEffect(()=>{
    let active=true;

    setLoadingProjects(true);
    setProjectError('');
    setProjects([]);
    setSelection('');
    setReport(null);
    setAuthoritative7942(null);
    setLedgerRequested7942(false);
    setLedgerError7942('');


    void apiRef.current<unknown>('customer-payments/projects/')
      .then(raw=>{
        if(active){
          const choices=validateChoices(raw);

          setProjects(choices);
          setProjectError('');

          setProjectId(previous=>
            choices.some(row=>row.id===previous)
              ?previous:''
          );
        }
      })
      .catch(reason=>{
        if(active)setProjectError(
          reason instanceof Error
            ?reason.message
            :'Unable to load authorized projects.'
        );
      })
      .finally(()=>{
        if(active)setLoadingProjects(false);
      });

    return ()=>{active=false;};
  },[projectRevision]);

  useEffect(()=>{
    if(!selection)return;

    let active=true;

    setReport(null);
    setAuthoritative7942(null);
    setLedgerRequested7942(false);
    setLedgerError7942('');
    setError('');
    setLoading(true);

    const query=new URLSearchParams({
      project_id:selection,
    });

    void apiRef.current<unknown>(
      'shared-financial-reporting/project-accounting/?'+
      query.toString()
    ).then(raw=>{
      if(active)setAuthoritative7942(
        validateAuthoritativeResults7942(raw,selection)
      );
    }).catch(reason=>{
      if(active){
        setAuthoritative7942(null);
        setError(reason instanceof Error
          ?reason.message
          :'Unable to load approved project financial results.');
      }
    }).finally(()=>{
      if(active)setLoading(false);
    });

    return ()=>{active=false;};
  },[selection,revision]);

  useEffect(()=>{
    if(!selection||!ledgerRequested7942)return;

    let active=true;

    setLedgerLoading7942(true);
    setLedgerError7942('');

    const query=new URLSearchParams({
      project_id:selection,
    });

    void apiRef.current<unknown>(
      'shared-financial-reporting/project-profitability/?'+
      query.toString()
    ).then(raw=>{
      if(active)setReport(validateReport(raw,selection));
    }).catch(reason=>{
      if(active){
        setReport(null);
        setLedgerError7942(reason instanceof Error
          ?reason.message
          :'Detailed ledger accounting is not yet available.');
      }
    }).finally(()=>{
      if(active)setLedgerLoading7942(false);
    });

    return ()=>{
      active=false;
    };
  },[selection,revision,ledgerRequested7942]);

  function load(){
    setReport(null);
    setError('');

    try{
      uuid(projectId);

      if(!projects.some(row=>row.id===projectId)){
        throw new Error('Project is unavailable.');
      }
    }catch{
      setError('Choose a project before viewing profitability.');
      return;
    }

    setAuthoritative7942(null);
    setLedgerRequested7942(false);
    setLedgerLoading7942(false);
    setLedgerError7942('');
    setSelection(projectId);
    setRevision(value=>value+1);
  }

  useEffect(()=>{
    if(loadingProjects)return;

    const next=!projectError&&
      projects.some(row=>row.id===initialProjectId)
        ?initialProjectId:'';

    if(onProjectChange&&next!==projectId){
      setProjectId(next);
      setSelection('');
      setReport(null);
      setError('');
      setLoading(false);
      setAuthoritative7942(null);
      setLedgerRequested7942(false);
      setLedgerLoading7942(false);
      setLedgerError7942('');

    }
  },[
    initialProjectId,
    projects,
    loadingProjects,
    projectError,
    onProjectChange,
    projectId,
  ]);

  const selectedProject=projects.find(
    item=>item.id===selection
  );

  return <section className="ves6999"
    aria-label="Shared Project Profitability"
    style={{marginBottom:24}}>

    <div className="ves6999-heading">
      <h2>Project Financial Results</h2>
      <p>Approved project financial information and accounting</p>
    </div>

    <div className="ves6999-period ves6999-project-selection">
      <label>
        Select project for financial results
        <select aria-label="Project" value={projectId}
          disabled={loading||loadingProjects||Boolean(projectError)}
          onChange={event=>{
            const next=event.target.value;

            if(next&&!projects.some(row=>row.id===next)){
              return;
            }

            setProjectId(next);
            setReport(null);
            setAuthoritative7942(null);
            setLedgerRequested7942(false);
            setLedgerLoading7942(false);
            setLedgerError7942('');
            setSelection('');
            setError('');
            onProjectChange?.(next);
          }}>
          <option value="">Choose a project</option>



          {projects.map(row=>
            <option value={row.id} key={row.id}>
              {row.label}
            </option>
          )}
        </select>
      </label>

      <button type="button"
        disabled={!projects.some(row=>row.id===projectId)||loading||loadingProjects||Boolean(projectError)}
        onClick={load}>
        View project financial results
      </button>
    </div>

    {loadingProjects&&<p role="status">
      Loading authorized projects...
    </p>}

    {projectError&&<div role="alert" className="error">
      <strong>Project records could not be loaded.</strong>
      <p>{projectError}</p>
      <button type="button"
        onClick={()=>setProjectRevision(value=>value+1)}>
        Refresh project financial records
      </button>
    </div>}

    {!loadingProjects&&!projectError&&projects.length===0&&
      <p role="status">
        No authorized approved project records are available.
      </p>
    }

    <p className="ves6999-notice">
      Fictional acceptance records. Project results are
      distinguished from corporate net income and actual bank cash.
      No financial transaction is authorized by this report.
    </p>

    {loading&&<ProcessingBanner6279
      title="Preparing your project financial results..."
      detail="Retrieving approved project financial information."
    />}

    {error&&<p role="alert" className="error">{error}</p>}

    {!selection&&!loading&&!error&&<p>
      Choose a project above to view its approved financial results.
      Use the separate workspace below for expense and payroll activities.
    </p>}

    {authoritative7942&&<>

      <p className="ves6999-dates">
        Project: {selectedProject?.label||
          text(authoritative7942.data.project_id)}
      </p>

      {authoritative7942.partial?<>

        <div className="ves6999-metrics">
          {([
            ['Approved revenue',
              money(authoritative7942.data.approved_retail_price)],
            ['Approved expenses',
              money(authoritative7942.data.approved_total_expenses)],
            ['Approved project profit',
              money(authoritative7942.data.company_profit)],
            ['Approved compensation',
              money(authoritative7942.data.approved_compensation_expenses)],
          ] as [string,string][]).map(([label,value])=>
            <div className="ves6999-metric" key={label}>
              <span>{label}</span>
              <strong>{value}</strong>
            </div>
          )}
        </div>

        <section className="ves6999-panel">
          <h3>Financial information</h3>

          <table className="ves6999-table">
            <tbody>
              <tr>
                <th scope="row">Confirmed customer funds</th>
                <td>{money(
                  authoritative7942.data.confirmed_customer_funds
                )}</td>
              </tr>
              <tr>
                <th scope="row">Non-compensation expenses</th>
                <td>{money(
                  authoritative7942.data.approved_noncompensation_expenses
                )}</td>
              </tr>
              <tr>
                <th scope="row">Outstanding vendor balance</th>
                <td>Not established</td>
              </tr>
            </tbody>
          </table>

          <p>
            {authoritative7942.data.vendor_balance_reconciliation_required===true
              ?'Vendor balance reconciliation remains outstanding.'
              :'Vendor balance reconciliation requires independent approval.'}
          </p>

          <p>
            Approved project profit is available. Corporate ledger
            accounting remains incomplete.
          </p>
        </section>

      </>:<p>
        The integrated accounting source is available.
        Open detailed ledger accounting below to review journal activity.
      </p>}

      {!ledgerRequested7942&&
        <button type="button"
          onClick={()=>setLedgerRequested7942(true)}>
          View detailed ledger accounting
        </button>}

      {ledgerLoading7942&&<ProcessingBanner6279
        title="Retrieving ledger accounting..."
        detail="Reviewing the selected project's accounting records."
      />}

      {ledgerError7942&&<p role="status">
        Detailed ledger accounting is unavailable:
        {' '}{ledgerError7942}
      </p>}

    </>}

    {report&&<>
      <p className="ves6999-dates">
        Project: {selectedProject?.label||text(report.report.project_id)}
      </p>

      <div className="ves6999-reconciliation"
        data-reconciled={report.reconciled}>
        {report.reconciled
          ?'Completed project accounting reconciled'
          :'Project accounting remains incomplete'}
      </div>

      <div className="ves6999-metrics">
        {([
          ['Approved-ledger revenue',
            money(report.approved.activity.revenue)],
          ['Approved-ledger expenses',
            money(report.approved.activity.expenses)],
          ['Completed project profit',
            money(report.report.completed_project_profit)],
          ['Completed project profit margin',
            percent(report.report.completed_project_profit_margin_percent)],
        ] as [string,string][]).map(([label,value])=>
          <div className="ves6999-metric" key={label}>
            <span>{label}</span>
            <strong>{value}</strong>
          </div>
        )}
      </div>

      <ActivityTable
        title="Approved-ledger activity"
        data={report.approved}/>

      <details className="ves6999-panel">
        <summary>Projected completed-project accounting</summary>

        <p>
          Projected completed accounting is not an additional
          financial posting or a second source of profit.
        </p>

        <ActivityTable
          title="Projected accounting"
          data={report.projected}/>
      </details>

      <section className="ves6999-panel">
        <h3>Accounting completion</h3>

        <p>Expected accounting journals: {report.expected}</p>
        <p>Approved accounting journals: {report.accepted}</p>
        <p>Awaiting journal approval: {report.pending}</p>
        <p>Unprepared accounting journals: {report.unprepared}</p>

        <p>
          Completed project profit is established only when the
          required project accounting records reconcile.
        </p>

        <p>
          Actual verified bank balance: Not established.
        </p>
      </section>

      <details className="ves6999-panel">
        <summary>Financial report verification details</summary>

        <p className="ves6999-digest">
          Project profitability fingerprint:
          {' '}{text(report.report.profitability_digest)}
        </p>

        <p className="ves6999-digest">
          Source inventory fingerprint:
          {' '}{text(report.report.source_inventory_digest)}
        </p>
      </details>
    </>}

    <p className="ves6999-notice">
      Project expense review, payroll preparation and existing
      management actions continue in the workspace below.
    </p>
  </section>;
}