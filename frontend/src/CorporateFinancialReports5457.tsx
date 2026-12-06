import {SharedCashForecasts7003} from './SharedCashForecasts7003';
import { SharedCorporateFinancialStatements7001 } from './SharedCorporateFinancialStatements7001';
import { SharedFinancingCenter7004 } from './SharedFinancingCenter7004';
import { CorporateAccountingWorkspace6233 } from './CorporateAccountingWorkspace6233';
import { SharedExecutiveFinancialSummary6999 } from './SharedExecutiveFinancialSummary6999';
import React, { useEffect, useState } from 'react';

type FinancialReport = {
  id: string;
  kind: string;
  period_start: string;
  period_end: string;
  status: string;
  approved_at: string | null;
  report_snapshot: unknown;
};

type ReportResponse = { results: FinancialReport[] };

const titles: Record<string, string> = {
  INCOME_STATEMENT: 'Income Statement',
  BALANCE_SHEET: 'Balance Sheet',
  CASH_FLOW: 'Cash Flow Statement',
  PROJECT_PROFITABILITY: 'Project Profitability',
};

export function CorporateFinancialReports5457({
  api,
  initialTarget='',
}: {
  initialTarget?:string;
  api: <T>(path: string,method?: string,data?: unknown) => Promise<T>;
}): React.JSX.Element {
  const [statementsOpen,setStatementsOpen]=useState(false);
  const [cashForecastsOpen,setCashForecastsOpen]=useState(false);
  const [accountingOpen,setAccountingOpen]=useState(
    initialTarget==='accounting'||
    initialTarget.startsWith('accounting:')
  );

  const [financingOpen,setFinancingOpen]=useState(
    initialTarget==='financing'
  );

  const [approvalTarget,setApprovalTarget]=useState(
    initialTarget.startsWith('accounting:')
      ?initialTarget.slice('accounting:'.length)
      :''
  );
  const [executiveSummaryOpen,setExecutiveSummaryOpen]=useState(false);
  const [savedReportsOpen,setSavedReportsOpen]=useState(false);
  const [reports, setReports] = useState<FinancialReport[]>([]);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    if(
      !savedReportsOpen||
      statementsOpen||
      cashForecastsOpen||
      executiveSummaryOpen||
      accountingOpen||
      financingOpen
    )return;

    let active = true;

    setLoading(true);
    setError('');
    setReports([]);
    setSelectedId(null);

    api<ReportResponse>('financial-reports/')
      .then(data => {
        if (!active) return;
        setReports(data.results);
        setSelectedId(data.results[0]?.id ?? null);
      })
      .catch(reason => {
        if (active) {
          setError(reason instanceof Error
            ? reason.message : 'Unable to load reports.');
        }
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => { active = false; };
  }, [
    api,
    savedReportsOpen,
    statementsOpen,
    cashForecastsOpen,
    executiveSummaryOpen,
    accountingOpen,
    financingOpen,
  ]);

  const selected = reports.find(item => item.id === selectedId);

  if(executiveSummaryOpen){

    return <section className="management-section-6113">

      <div className="veridian-navigation-row"
        style={{marginBottom:12}}>

        <button type="button"
          className="quiet"
          onClick={()=>setExecutiveSummaryOpen(false)}>

          Back to financial reports

        </button>

      </div>

      <SharedExecutiveFinancialSummary6999 api={api}/>

    </section>;
  }

  if(cashForecastsOpen){
    return <SharedCashForecasts7003
      api={api}
      onBack={()=>setCashForecastsOpen(false)}
    />;
  }

  if(statementsOpen){

    return <SharedCorporateFinancialStatements7001
      api={api}
      onBack={()=>setStatementsOpen(false)}
    />;
  }

  if(accountingOpen){

    return <CorporateAccountingWorkspace6233
      api={api}
      initialApprovalTarget={approvalTarget}
      onBack={()=>{
        setAccountingOpen(false);
        setApprovalTarget('');
      }}
    />;
  }

  if(financingOpen){

    return <SharedFinancingCenter7004
      api={api}
      onBack={()=>setFinancingOpen(false)}
      onAccounting={()=>{
        setFinancingOpen(false);
        setApprovalTarget('');
        setAccountingOpen(true);
      }}
    />;
  }

  return (
    <>
    <section className="management-section-6113">
      <h2>Financial Administration</h2>
      <div className="sales-home-grid-5960b">
      <button type="button"
        className="sales-home-card-5960b"
        onClick={()=>setAccountingOpen(true)}>
        <strong>Corporate Accounting</strong>
        <span>
          Accounting periods, journals, opening balances,
          general ledger and trial balance.
        </span>
      </button>
      <button type="button"
        className="sales-home-card-5960b"
        onClick={()=>setCashForecastsOpen(true)}>
        <strong>Cash Forecasts</strong>
        <span>
          Review expected collections, cash requirements,
          and 13-week and 12-month cash forecasts.
        </span>
      </button>
      <button type="button"
        className="sales-home-card-5960b"
        onClick={()=>setFinancingOpen(true)}>
        <strong>Bank &amp; SBA Financing Center</strong>
        <span>Review financial readiness for future financing.</span>
      </button>
      </div>
    </section>
    <section className="management-section-6113">
      <h2>Financial Statements and Reconciliation</h2>

      <div className="sales-home-grid-5960b">
        <button type="button"
          className="sales-home-card-5960b"
          onClick={()=>setStatementsOpen(true)}>
          <strong>Financial Statements</strong>
          <span>
            Income Statement, Balance Sheet, Statement of Cash
            Flows, supporting account details and reconciliation.
          </span>
        </button>
      </div>
    </section>
    <section className="management-section-6113">
      <h2>Executive Financial Summary</h2>

      <div className="sales-home-grid-5960b">

        <button type="button"
          className="sales-home-card-5960b"
          aria-label="View executive financial summary"
          onClick={()=>setExecutiveSummaryOpen(true)}>

          <strong>Executive Financial Summary</strong>

          <span>
            Review revenue, profit, financial position,
            cash movement and accounting reconciliation.
          </span>

        </button>

      </div>
    </section>

    <details
      style={{marginTop:20}}
      open={savedReportsOpen}
      onToggle={event=>{
        setSavedReportsOpen(event.currentTarget.open);
      }}>
      <summary>Saved financial reports</summary>
    <section
      aria-label="Corporate Financial Reports"
      style={{
        marginTop: 16,
        padding: 20,
        background: '#F7F8F5',
        border: '1px solid var(--veridian-silver)',
        borderRadius: 8,
      }}
    >
      <h2>Corporate Financial Reports</h2>
      <p>
        Saved reports from VERIDIAN. Read-only: no report creation,
        approval, payment recording, or exports are enabled here.
      </p>

      {loading && <p role="status">Loading saved reports...</p>}
      {error && <p role="alert">{error}</p>}

      {!loading && !error && reports.length === 0 && (
        <p role="status">
          No saved corporate financial reports are available.
          No statement amounts have been generated by this screen.
        </p>
      )}

      {!loading && !error && reports.length > 0 && (
        <>
          <p>{reports.length} saved report(s) available.</p>
          <div style={{ overflowX: 'auto' }}>
            <table style={{ width: '100%', textAlign: 'left' }}>
              <thead>
                <tr>
                  <th scope="col">Statement</th>
                  <th scope="col">Period</th>
                  <th scope="col">Status</th>
                  <th scope="col">Review</th>
                </tr>
              </thead>
              <tbody>
                {reports.map(item => (
                  <tr key={item.id}>
                    <td>{titles[item.kind] ?? item.kind}</td>
                    <td>{item.period_start} to {item.period_end}</td>
                    <td>{item.status}</td>
                    <td>
                      <button
                        type="button"
                        aria-pressed={selectedId === item.id}
                        onClick={() => setSelectedId(item.id)}
                      >
                        View statement
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          {selected && (
            <section
              aria-label="Selected financial statement"
              style={{
                marginTop: 20,
                padding: 16,
                background: 'white',
                border: '1px solid var(--veridian-silver)',
                borderRadius: 8,
              }}
            >
              <h3>{titles[selected.kind] ?? selected.kind}</h3>
              <p>
                Period: {selected.period_start} to {selected.period_end}
              </p>
              <p>Status: <strong>{selected.status}</strong></p>
              <p>
                Approval recorded: {selected.approved_at ?? 'No'}
              </p>
              <h4>Saved statement data</h4>
              <pre style={{
                whiteSpace: 'pre-wrap',
                overflowWrap: 'anywhere',
                background: '#F7F8F5',
                padding: 12,
                fontSize: 13,
              }}>
                {JSON.stringify(selected.report_snapshot, null, 2)}
              </pre>
            </section>
          )}
        </>
      )}
    </section>
    </details>
    </>
  );
}