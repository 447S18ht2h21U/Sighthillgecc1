import {NativeInstallationAssignment7424} from './NativeInstallationAssignment7424';
import {CommercialManagement7532} from './CommercialManagement7532';
import {ProcessingBanner6279} from './ProcessingBanner6279';
import {ExecutiveInstallationOversight7118}
  from './ExecutiveInstallationOversight7118';
import {SharedCashForecasts7003} from './SharedCashForecasts7003';
import { ManagementActionRequired6307 } from './ManagementActionRequired6307';
import { ManagementVendorCashRequirements6226 } from './ManagementVendorCashRequirements6226';
import { useEffect, useState } from 'react';

type API = <T>(
  path: string,
  method?: string,
  data?: unknown
) => Promise<T>;

type Project = {
  id: string;
  code: string;
  customer_name: string;
  location: string;
  approved_total: string | number | null;
};

type ReportingPeriod =
  'week' | 'month' | 'quarter' | 'year';

type ManagementPayment = {
  payment_id: string;
  project_id: string;
  project_code: string;
  amount: string;
  confirmation_date: string;
  payment_method: string;
  historical_agreement: boolean;
  in_selected_period: boolean;
};

type FlowProject = {
  id: string;
  code: string;
  customer_name: string;
  location: string;
  approved_total: string | null;
  reason: string;
};

type FlowRow = {
  stage: string;
  connected: boolean;
  count: number | null;
  retail_value: string | null;
  valid_price_subtotal: string;
  projects: FlowProject[];
};

type ProjectFlow = {
  rows: FlowRow[];
  project_count: number;
  classified_count: number;
  review_count: number;
  classification_complete: boolean;
  receipt_authorized: boolean;
};

type ManagementReport = {
  project_flow: ProjectFlow;
  period: ReportingPeriod;
  period_start: string;
  period_end: string;
  bank_confirmed_receipts: string;
  bank_confirmed_receipts_ytd: string;
  selected_payment_count: number;
  year_payment_count: number;
  selected_period_complete: boolean;
  year_complete: boolean;
  review: {
    project_code: string;
    payment_id: string;
    reason: string;
  }[];
  payments: ManagementPayment[];
  development_records: boolean;
  receipt_authorized: boolean;
};

const reportPeriodLabels: Record<ReportingPeriod,string> = {
  week:'This week',
  month:'This month',
  quarter:'This quarter',
  year:'Year to date',
};

function managementDate(value:string){
  const parts=value.split('-');

  return parts.length===3
    ?`${parts[1]}/${parts[2]}/${parts[0]}`
    :value;
}

function reportMoney(value:string){
  if(!/^[0-9]+([.][0-9]{1,2})?$/.test(value)){
    return 'Requires review';
  }

  const parts=value.split('.');

  const cents=Number(parts[0])*100+
    Number((parts[1]||'').padEnd(2,'0'));

  return Number.isSafeInteger(cents)
    ?currency(cents)
    :'Requires review';
}

type Destination =
  'projects' |
  'dashboard' |
  'customerPayments' |
  'installation' |
  'payrollPreview' |
  'compensationPlans' |
  'accountsPayable' |
  'forecastEstimateReview' |
  'projectCompletionReview' |
  'projectProfitability' |
  'financialReports' |
  'accounts' |
  'audit' |
  'completionInspection' |
  'contractorDirectory' |
  'visibleMsrs' |
  'salesHistory' |
  'executiveCommercialReview';

type Props = {
  api: API;
  actorRole: string;
  onNavigate: (destination: Destination, projectId?: string) => void;
  onPayments: (projectId: string) => void;
};

const currency = (cents: number) =>
  (cents / 100).toLocaleString('en-US', {
    style: 'currency',
    currency: 'USD',
  });

function validPriceCents(value: unknown): number | null {
  if (
    typeof value !== 'string' &&
    typeof value !== 'number'
  ) return null;

  const normalized = String(value).trim();

  if (!/^[0-9]+([.][0-9]+)?$/.test(normalized)) {
    return null;
  }

  const parts = normalized.split('.');
  const fraction = parts[1] || '';

  if (/[1-9]/.test(fraction.slice(2))) {
    return null;
  }

  const cents =
    Number(parts[0]) * 100 +
    Number(fraction.slice(0,2).padEnd(2,'0'));

  if (!Number.isSafeInteger(cents) || cents <= 0) {
    return null;
  }

  return cents;
}

export function FinancialManagementHome6113({
  api,
  actorRole,
  onNavigate,
  onPayments,
}: Props) {
  const [projects,setProjects] =
    useState<Project[]|null>(null);

  const [error,setError] = useState('');
  const [revision,setRevision] = useState(0);

  const [actionChecking6307,setActionChecking6307]=
    useState(true);

  const [reportPeriod,setReportPeriod] =
    useState<ReportingPeriod>('month');

  const [report,setReport] =
    useState<ManagementReport|null>(null);

  const [reportError,setReportError] = useState('');
  const [showPaymentDetails,setShowPaymentDetails] = useState(false);
  const [openStage,setOpenStage] = useState<string|null>(null);
  const [showInventory,setShowInventory] = useState(false);
  const [vendorCashOpen6287,setVendorCashOpen6287]=useState(false);
  const [managementReportsOpen6287,setManagementReportsOpen6287]=useState(false);

  const [cashForecastOpen7081,setCashForecastOpen7081]=useState(false);

  useEffect(()=>{
    if(!managementReportsOpen6287)return;

    let active=true;

    setError('');
    setProjects(null);

    void api<Project[]>('customer-payments/projects/')
      .then(rows=>{
        if(!active)return;

        if(!Array.isArray(rows)){
          throw new Error('Project information is unavailable.');
        }

        const ids = new Set<string>();

        for(const project of rows){
          if(!project.id || !project.code || ids.has(project.id)){
            throw new Error('Project identification requires review.');
          }

          ids.add(project.id);
        }

        setProjects(rows);
      })
      .catch(reason=>{
        if(active)setError((reason as Error).message);
      });

    return ()=>{active=false;};
  },[api,revision,managementReportsOpen6287]);

  useEffect(()=>{
    if(!managementReportsOpen6287)return;

    let active=true;

    setReport(null);
    setReportError('');

    void api<ManagementReport>(
      'customer-payments/management-report/?period='+reportPeriod
    )
      .then(result=>{
        if(!active)return;

        if(
          result.period!==reportPeriod ||
          result.receipt_authorized!==false ||
          !Array.isArray(result.payments) ||
          !Array.isArray(result.project_flow?.rows) ||
          result.project_flow.receipt_authorized!==false
        ){
          throw new Error('Management financial data requires review.');
        }

        setReport(result);
      })
      .catch(reason=>{
        if(active)setReportError((reason as Error).message);
      });

    return ()=>{active=false;};
  },[api,reportPeriod,revision,managementReportsOpen6287]);

  const selectedReceiptTotal =
    report&&report.period===reportPeriod
      ?report.selected_period_complete
        ?reportMoney(report.bank_confirmed_receipts)
        :'Requires review'
      :reportError?'Not available':'Loading...';

  const yearReceiptTotal =
    report&&report.period===reportPeriod
      ?report.year_complete
        ?reportMoney(report.bank_confirmed_receipts_ytd)
        :'Requires review'
      :reportError?'Not available':'Loading...';

  const priced = (projects||[]).map(project=>({
    project,
    cents:validPriceCents(project.approved_total),
  }));

  const review = priced.filter(item=>item.cents===null);

  const validSubtotal = priced.reduce(
    (sum,item)=>sum+(item.cents??0),
    0
  );

  const validCount = priced.length-review.length;

  const subtotalAvailable =
    Number.isSafeInteger(validSubtotal);

  const approvedValue = projects===null
    ?(error?'Not available':'Loading...')
    :review.length || !subtotalAvailable
      ?'Requires review'
      :currency(validSubtotal);

  const month = new Date().toLocaleDateString('en-US',{
    month:'long',
    year:'numeric',
    timeZone:'America/New_York',
  });

  const stages = [
    'Pending sales',
    'Awaiting customer signature',
    'Awaiting deposit',
    'Awaiting installation scheduling',
    'Scheduled for installation',
    'Installation completed',
    'Awaiting final payment',
    'Awaiting final Receipt and completion review',
    'Project completed',
    'Requires review',
  ];

  const currentFlow =
    report&&report.period===reportPeriod
      ?report.project_flow
      :null;

  const flowRows = currentFlow?.rows||[];

  const stageRows = stages.map(stage=>
    flowRows.find(row=>row.stage===stage)||{
      stage,
      connected:false,
      count:null,
      retail_value:null,
      valid_price_subtotal:'0.00',
      projects:[],
    }
  );

  const selectedStage = stageRows.find(
    row=>row.stage===openStage
  );

  const comptroller = actorRole==='COMPTROLLER';

  const actions: {
    title:string;
    description:string;
    destination:Destination;
  }[] = [
    {
      title:comptroller
        ?'Sales and projects'
        :'Project Status Dashboard',
      description:comptroller
        ?'Review customers and project records.'
        :'Review project progress and outstanding requirements.',
      destination:comptroller?'projects':'dashboard',
    },
    {
      title:'Customer payments',
      description:'Review and independently confirm customer funds.',
      destination:'customerPayments',
    },
    {
      title:'Installation scheduling',
      description:'Review installation progress and scheduling.',
      destination:'installation',
    },
    {
      title:'Project Completion Review',
      description:'Review completion evidence and final customer Receipts.',
      destination:'projectCompletionReview',
    },
    {
      title:'Project Profitability',
      description:'Review expenses, profit and compensation calculations.',
      destination:'projectProfitability',
    },
    {
      title:'Accounts Payable',
      description:'Review distributor invoices and vendor obligations.',
      destination:'accountsPayable',
    },
    {
      title:'Payroll',
      description:'Review compensation and payroll records.',
      destination:'payrollPreview',
    },
    {
      title:'Compensation Plans',
      description:'Prepare, review and approve compensation arrangements.',
      destination:'compensationPlans',
    },
  ];

  if(comptroller){
    actions.splice(1,0,{
      title:'Project Status Dashboard',
      description:'Review project progress and outstanding requirements.',
      destination:'dashboard',
    });
  }

  actions.push({
    title:'Corporate Financial Reports',
    description:'Review available corporate financial reports.',
    destination:'financialReports',
  });

  return <section className="financial-management-6113 executive-home-7235">
    <div className="management-heading-6113">
      <div>
        <h1>{comptroller?'Comptroller Home':'CEO Home'}</h1>
        <p>{month}</p>
      </div>

      <button type="button" className="quiet"
        disabled={
          actionChecking6307||
          managementReportsOpen6287&&(
            (projects===null&&!error)||
            (report===null&&!reportError)
          )
        }
        onClick={()=>setRevision(value=>value+1)}>
        Refresh
      </button>
    </div>

    {error&&<p role="alert" className="error">{error}</p>}

    
    <section
      className="veridian-executive-actions-7544"
      aria-label="Executive action required">

      <h2 className="veridian-executive-action-heading-7544">
        Action Required
      </h2>

      <div className="veridian-executive-action-group-7544">

        <h3>Commercial document review</h3>

        <CommercialManagement7532
        api={api}
        executive
        revision={revision}/>

      </div>

      <div className="veridian-executive-action-group-7544">

        <NativeInstallationAssignment7424
          api={api}
          actorRole={actorRole}
        />

        <ManagementActionRequired6307
      api={api}
      actorRole={actorRole}
      revision={revision}
      onChecking={setActionChecking6307}
      onNavigate={onNavigate}
    />

      </div>

    </section>


    <section className="management-section-6113">
      <h2>What would you like to do?</h2>

      <h3>Business Operations</h3>
      <div className="sales-home-grid-5960b">
        {actions.filter(action=>["projects", "dashboard", "customerPayments", "installation", "projectCompletionReview"].includes(action.destination)).map(action=>
          <button type="button"
            key={action.destination}
            className="sales-home-card-5960b"
            onClick={()=>onNavigate(action.destination)}>
            <strong>{action.title}</strong>
            <span>{action.description}</span>
          </button>
        )}
      </div>

      <h3>Financial Management</h3>
      <div className="sales-home-grid-5960b">
        <button type="button"
          className="sales-home-card-5960b"
          onClick={()=>onNavigate(
            'financialReports','accounting'
          )}>
          <strong>Corporate Accounting</strong>
          <span>Manage accounting periods and journal entries.</span>
        </button>

        {actions.filter(action=>["projectProfitability", "accountsPayable", "payrollPreview", "compensationPlans"].includes(action.destination)).map(action=>
          <button type="button"
            key={action.destination}
            className="sales-home-card-5960b"
            onClick={()=>onNavigate(action.destination)}>
            <strong>{action.title}</strong>
            <span>{action.description}</span>
          </button>
        )}
      </div>

      <h3>Reports and Planning</h3>
      <div className="sales-home-grid-5960b">
        {actions.filter(action=>["financialReports"].includes(action.destination)).map(action=>
          <button type="button"
            key={action.destination}
            className="sales-home-card-5960b"
            onClick={()=>onNavigate(action.destination)}>
            <strong>{action.title}</strong>
            <span>{action.description}</span>
          </button>
        )}
        <button type="button"
          className="sales-home-card-5960b"
          onClick={()=>onNavigate(
            'financialReports','financing'
          )}>
          <strong>Bank &amp; SBA Financing Center</strong>
          <span>Review financial readiness for financing.</span>
        </button>

      </div>
    </section>

    <ExecutiveInstallationOversight7118
      api={api}
      actorRole={actorRole}
      revision={revision}
      onDashboard={()=>onNavigate('dashboard')}
      onInstallation={()=>onNavigate('installation')}
      onCompletionReview={()=>onNavigate('projectCompletionReview')}
    />

    <section className="management-section-6113">
      <div className="management-period-heading-6117A">
        <div>
          <h2>Management performance reports</h2>
          <p className="muted">
            Review sales, project progress and financial performance.
          </p>
        </div>
        <button type="button"
          className="quiet"
          aria-expanded={managementReportsOpen6287}
          onClick={()=>{
            if(managementReportsOpen6287){
              setProjects(null);
              setReport(null);
              setError('');
              setReportError('');
              setOpenStage(null);
              setShowInventory(false);
              setShowPaymentDetails(false);
              setManagementReportsOpen6287(false);
            }else{
              setManagementReportsOpen6287(true);
            }
          }}>
          {managementReportsOpen6287
            ?'Hide management performance reports'
            :'View management performance reports'}
        </button>
      </div>

      {managementReportsOpen6287&&
        (
          (projects===null&&!error)||
          (report===null&&!reportError)
        )&&
        <ProcessingBanner6279
          title="Preparing your management reports..."
          detail="VERIDIAN is gathering project and financial information."
        />
      }
    </section>

    {managementReportsOpen6287&&<>
    <section className="management-section-6113">
      <h2>Sales performance and project overview</h2>

      <div className="management-summary-6117A">
        <div>
          <span>Sales completed this month</span>
          <strong>Not available</strong>
        </div>

        <div>
          <span>Retail sales this month</span>
          <strong>Not available</strong>
        </div>

        <div>
          <span>Approved project records</span>
          <strong>{projects===null
            ?(error?'Not available':'Loading...')
            :projects.length}</strong>
        </div>

        <div>
          <span>Total approved project value</span>
          <strong>{approvedValue}</strong>
        </div>
      </div>

      {review.length>0&&
        <div className="management-review-6117A" role="status">
          <strong>Approved prices require review</strong>

          <p>
            {review.map(item=>item.project.code).join(', ')}
          </p>

          {validCount>0&&subtotalAvailable&&
            <p>
              Subtotal of {validCount} valid approved prices:
              {' '}<strong>{currency(validSubtotal)}</strong>
              {' '}(incomplete total)
            </p>}
        </div>}

      <p className="muted">
        Approved project value is not earned revenue
        or confirmed cash receipts.
      </p>

      {projects!==null&&
        <button type="button" className="quiet"
          aria-expanded={showInventory}
          onClick={()=>setShowInventory(value=>!value)}>
          {showInventory?'Hide approved projects':'View approved projects'}
        </button>}

      {showInventory&&projects&&
        <div className="management-table-6113">
          <table>
            <thead>
              <tr>
                <th scope="col">Customer and project</th>
                <th scope="col">Approved price</th>
                <th scope="col">Action</th>
              </tr>
            </thead>

            <tbody>
              {priced.map(({project,cents})=>
                <tr key={project.id}>
                  <td>
                    <strong>{project.customer_name}</strong>
                    <div>{project.location}</div>
                    <small>{project.code}</small>
                  </td>

                  <td>{cents===null
                    ?'Requires review'
                    :currency(cents)}</td>

                  <td>
                    <button type="button" className="quiet"
                      onClick={()=>onPayments(project.id)}>
                      Customer payments
                    </button>
                  </td>
                </tr>
              )}

              {projects.length===0&&
                <tr>
                  <td colSpan={3}>No approved projects available.</td>
                </tr>}
            </tbody>
          </table>
        </div>}
    </section>

    <section className="management-section-6113">
      <h2>Current sales and project flow</h2>

      <div className="management-table-6113">
        <table>
          <thead>
            <tr>
              <th scope="col">Current stage</th>
              <th scope="col">Projects</th>
              <th scope="col">Retail value</th>
            </tr>
          </thead>

          <tbody>
            {stageRows.map(row=>
              <tr key={row.stage}>
                <td>{row.stage}</td>

                <td>
                  {row.connected&&row.count!==null
                    ?row.count>0
                      ?<button type="button"
                        className="management-money-link-6119"
                        aria-expanded={openStage===row.stage}
                        onClick={()=>setOpenStage(
                          openStage===row.stage?null:row.stage
                        )}>
                        {row.count}
                      </button>
                      :0
                    :'Not available'}
                </td>

                <td>
                  {row.connected&&row.retail_value!==null
                    ?(row.count||0)>0
                      ?<button type="button"
                        className="management-money-link-6119"
                        aria-expanded={openStage===row.stage}
                        onClick={()=>setOpenStage(
                          openStage===row.stage?null:row.stage
                        )}>
                        {reportMoney(row.retail_value)}
                      </button>
                      :reportMoney(row.retail_value)
                    :row.connected?'Requires review':'Not available'}
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>

      {currentFlow
        ?<>
          <p className="muted">
            {currentFlow.project_count} approved projects in scope.
            {' '}{currentFlow.classified_count} classified;
            {' '}{currentFlow.review_count} require review.
          </p>

          <p className="muted">
            Stages not yet connected remain unavailable.
            Each project is counted only once.
          </p>
        </>
        :<p className="muted">
          Project stage reporting is unavailable.
        </p>}

      {selectedStage&&
        selectedStage.connected&&
        selectedStage.projects.length>0&&
        <div className="management-stage-details-6122">
          <div className="management-period-heading-6117A">
            <h3>{selectedStage.stage}</h3>

            <button type="button" className="quiet"
              onClick={()=>setOpenStage(null)}>
              Close details
            </button>
          </div>

          <div className="management-table-6113">
            <table>
              <thead>
                <tr>
                  <th scope="col">Customer and project</th>
                  <th scope="col">Current evidence</th>
                  <th scope="col">Retail value</th>
                </tr>
              </thead>

              <tbody>
                {selectedStage.projects.map(project=>
                  <tr key={project.id}>
                    <td>
                      <strong>{project.customer_name}</strong>

                      <div>{project.location}</div>

                      <small>{project.code}</small>

                      <div>
                        <button type="button"
                          className="management-money-link-6119"
                          onClick={()=>onPayments(project.id)}>
                          Customer payments
                        </button>
                      </div>
                    </td>

                    <td>{project.reason}</td>

                    <td>
                      {project.approved_total===null
                        ?'Requires review'
                        :reportMoney(project.approved_total)}
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        </div>}
    </section>

    <section className="management-section-6113">
      <div className="management-period-heading-6117A">
        <h2>Financial performance</h2>

        <label>
          <span>Reporting period</span>

          <select
            disabled={report===null&&!reportError}
            value={reportPeriod}
            onChange={event=>setReportPeriod(
              event.target.value as ReportingPeriod
            )}>
            <option value="week">This week</option>
            <option value="month">This month</option>
            <option value="quarter">This quarter</option>
            <option value="year">Year to date</option>
          </select>
        </label>
      </div>

      {report&&report.period===reportPeriod&&
        <p className="muted">
          {managementDate(report.period_start)}
          {' - '}
          {managementDate(report.period_end)}
        </p>}

      {reportError&&
        <p role="alert" className="error">{reportError}</p>}

      <div className="management-table-6113">
        <table>
          <thead>
            <tr>
              <th scope="col">Financial measure</th>
              <th scope="col">{reportPeriodLabels[reportPeriod]}</th>
              <th scope="col">Year to date</th>
            </tr>
          </thead>

          <tbody>
            {[
              'Retail sales',
              'Project expenses',
              'Gross profit',
              'Cashflow - compensation model',
              'Company profit',
              'Bank-confirmed customer receipts',
              'Actual cash paid',
            ].map(label=>
              <tr key={label}>
                <td>{label}</td>

                {label==='Bank-confirmed customer receipts'
                  ?<>
                    <td>
                      <button type="button"
                        className="management-money-link-6119"
                        disabled={!report}
                        aria-expanded={showPaymentDetails}
                        onClick={()=>setShowPaymentDetails(value=>!value)}>
                        {selectedReceiptTotal}
                      </button>
                    </td>

                    <td>{yearReceiptTotal}</td>
                  </>
                  :<>
                    <td>Not available</td>
                    <td>Not available</td>
                  </>}
              </tr>
            )}
          </tbody>
        </table>
      </div>
      {report&&report.period===reportPeriod&&<>
        <p className="muted">
          Customer receipts are based on retained bank confirmations,
          not sales revenue or total company cash movement.
        </p>

        {report.development_records&&
          <p className="muted">
            Development records only. Not actual company funds.
          </p>}

        {report.review.length>0&&
          <div className="management-review-6117A">
            <strong>
              Some confirmed payments require reconciliation.
            </strong>
            <p>
              Valid receipt subtotal for selected period:
              {' '}{reportMoney(report.bank_confirmed_receipts)}
            </p>
          </div>}

        <button type="button" className="quiet"
          aria-expanded={showPaymentDetails}
          onClick={()=>setShowPaymentDetails(value=>!value)}>
          {showPaymentDetails
            ?'Hide customer receipts'
            :'View customer receipts'}
        </button>

        {showPaymentDetails&&
          <div className="management-table-6113">
            <table>
              <thead>
                <tr>
                  <th scope="col">Project</th>
                  <th scope="col">Funds available</th>
                  <th scope="col">Payment method</th>
                  <th scope="col">Amount</th>
                </tr>
              </thead>

              <tbody>
                {report.payments
                  .filter(payment=>payment.in_selected_period)
                  .map(payment=>
                    <tr key={payment.payment_id}>
                      <td>
                        <button type="button"
                          className="management-money-link-6119"
                          onClick={()=>onPayments(payment.project_id)}>
                          {payment.project_code}
                        </button>

                        {payment.historical_agreement&&
                          <div>
                            <small>Earlier agreement</small>
                          </div>}
                      </td>

                      <td>
                        {managementDate(payment.confirmation_date)}
                      </td>

                      <td>{payment.payment_method}</td>

                      <td>{reportMoney(payment.amount)}</td>
                    </tr>
                  )}

                {report.selected_payment_count===0&&
                  <tr>
                    <td colSpan={4}>
                      No qualifying confirmed receipts in this period.
                    </td>
                  </tr>}
              </tbody>
            </table>
          </div>}
      </>}

    </section>
    </>}

    <section className="management-section-6113"
      aria-label="Upcoming cash requirements">

      {!cashForecastOpen7081&&
        <div className="management-period-heading-6117A">
          <div>
            <h2>Upcoming cash requirements</h2>
            <p className="muted">
              Review expected customer collections, vendor payments
              and compensation requirements using the shared
              13-week and 12-month cash forecasts.
            </p>
          </div>

          <button type="button"
            aria-expanded={false}
            onClick={()=>setCashForecastOpen7081(true)}>
            View cash forecasts
          </button>
        </div>
      }

      {cashForecastOpen7081&&
        <SharedCashForecasts7003
          key={actorRole+':'+revision}
          api={api}
          embedded={true}
          onBack={()=>setCashForecastOpen7081(false)}
        />
      }

    </section>



    <section className="management-section-6113">
      {!vendorCashOpen6287&&
        <div className="management-period-heading-6117A">
          <div>
            <h2>Vendor cash requirements</h2>
            <p className="muted">
              Review upcoming vendor payments when needed.
            </p>
          </div>
          <button type="button"
            className="quiet"
            aria-expanded={false}
            onClick={()=>setVendorCashOpen6287(true)}>
            View vendor cash requirements
          </button>
        </div>
      }

      {vendorCashOpen6287&&<>
        <button type="button"
          className="quiet"
          aria-expanded={true}
          onClick={()=>setVendorCashOpen6287(false)}>
          Hide vendor cash requirements
        </button>

        <ManagementVendorCashRequirements6226
          api={api}
          actorRole={actorRole}
          revision={revision}
          onOpen={()=>onNavigate('accountsPayable')}
        />
      </>}
    </section>


    <details className="management-section-6113">
      <summary>More options</summary>
      <div className="management-options-6113">
        <button type="button" className="quiet"
          onClick={()=>onNavigate('visibleMsrs')}>
          Commercial records
        </button>
        <button type="button" className="quiet"
          onClick={()=>onNavigate('salesHistory')}>
          Sales opportunity history
        </button>
        <button type="button" className="quiet"
          onClick={()=>onNavigate('contractorDirectory')}>
          Contractor directory
        </button>
        {comptroller&&<>
          <button type="button" className="quiet"
            onClick={()=>onNavigate('accounts')}>
            User management
          </button>
          <button type="button" className="quiet"
            onClick={()=>onNavigate('audit')}>
            Audit history
          </button>
          <button type="button" className="quiet"
            onClick={()=>onNavigate('completionInspection')}>
            Completion Envelope Inspection
          </button>
        </>}
      </div>
    </details>
  </section>;
}
