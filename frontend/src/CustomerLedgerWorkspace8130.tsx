import {useEffect,useState} from 'react';

type API=<T>(path:string,method?:string,data?:unknown)=>Promise<T>;
type Project={id:string;code:string;customer_name:string};
type Line={account_code:string;account_name:string;description:string;debit:string;credit:string;};
type Journal={journal_id:string;journal_digest:string;included_in_fictional_ledger:boolean};
type Transaction={
  category:string;source_reference:string;source_digest:string;accounting_date:string;
  date_basis:string;total_debits:string;total_credits:string;lines:Line[];
  prerequisites:string[];missing_prerequisites:string[];period_state:string;
  blockers:string[];status:string;journal:Journal|null;
  approval_available:boolean;preparation_available:boolean;
};
type Workspace={
  project_code:string;customer_name:string;mode:'COMPLETED_RECEIPT'|'ADVANCES_ONLY';
  verified_customer_advances:string;verified_revenue_source:string|null;
  verified_final_collections:string|null;verified_customer_cash_receipts:string|null;
  source_receipt_available:boolean;
  awaiting_confirmation:unknown[];classification_review_required:boolean;
  transactions:Transaction[];
  development_only:boolean;financial_posting_authorized:boolean;
  actual_bank_settlement_verified:boolean;
};
const titles:Record<string,string>={
  CUSTOMER_ADVANCE:'Record verified customer deposit',
  EARNED_REVENUE:'Recognize completed sale',
  APPLY_CUSTOMER_ADVANCE:'Apply deposit to outstanding balance',
  FINAL_CUSTOMER_COLLECTION:'Record verified final collection',
};
const statuses:Record<string,string>={
  NOT_PREPARED:'Not prepared',AWAITING_APPROVAL:'Awaiting CEO approval',
  APPROVED:'Approved in fictional ledger',REVERSED:'Reversed',REVERSAL_PENDING:'Reversal awaiting approval',
};
const money=(value:string|null)=>value===null?'Not established':
  Number(value).toLocaleString('en-US',{style:'currency',currency:'USD'});

export function CustomerLedgerPanel8130({api,projectId}:{api:API;projectId:string}){
  const [data,setData]=useState<Workspace|null>(null);
  const [open,setOpen]=useState(false);
  const [busy,setBusy]=useState(false);
  const [error,setError]=useState('');
  const [review,setReview]=useState('');
  const [checked,setChecked]=useState(false);
  const [message,setMessage]=useState('');

  function accept(result:Workspace){
    if(result.development_only!==true||result.financial_posting_authorized!==false||
      result.actual_bank_settlement_verified!==false){
      throw new Error('Customer accounting evidence requires review.');
    }
    setData(result);
  }

  async function get(){
    accept(await api<Workspace>('customer-ledger-workspace/?project_id='+encodeURIComponent(projectId)));
  }

  async function refresh(){
    if(busy)return;
    setOpen(true);setBusy(true);setError('');setMessage('');setReview('');setChecked(false);
    try{await get();}catch(e){setData(null);setError((e as Error).message);}
    finally{setBusy(false);}
  }

  async function act(row:Transaction){
    if(busy||!checked)return;
    const action=row.preparation_available?'prepare':'approve';
    setBusy(true);setError('');setMessage('');
    try{
      const result=await api<{journal:Journal;workspace:Workspace}>('customer-ledger-workspace/','POST',{
        action,project_id:projectId,source_reference:row.source_reference,
        expected_source_digest:row.source_digest,expected_journal_digest:row.journal?.journal_digest,
        reviewed:true,fictional_confirmed:true,
      });
      setChecked(false);setReview('');
      accept(result.workspace);
      setMessage(action==='prepare'?'Customer journal prepared for independent approval.':'Customer journal independently approved.');
    }catch(e){setError((e as Error).message);}
    finally{setBusy(false);}
  }

  const row=data?.transactions.find(row=>row.source_reference===review);
  return <section className="management-section-6113">
    <h3>Customer Accounting</h3>
    <button type="button" className="quiet" disabled={busy} onClick={()=>void refresh()}>
      {open?'Refresh customer accounting':'Review customer accounting'}
    </button>
    {data&&<>
      <p>{data.mode==='COMPLETED_RECEIPT'
        ?'Verified completed-project receipt and payment evidence.'
        :'No completed Receipt source. Only verified customer deposits may be recorded.'}</p>
      <div className="management-summary-6117A">
        <div><span>Verified customer deposits</span><strong>{money(data.verified_customer_advances)}</strong></div>
        <div><span>Verified sale amount</span><strong>{money(data.verified_revenue_source)}</strong></div>
        <div><span>Verified final collections</span><strong>{money(data.verified_final_collections)}</strong></div>
      </div>
      <p>Source amounts are not automatically posted. Record each available stage;
        the CEO independently approves the journal. No actual bank entry is created.</p>
      {Boolean(data.awaiting_confirmation.length)&&<p>Payments awaiting confirmation: {data.awaiting_confirmation.length}.</p>}
      {data.classification_review_required&&<p role="alert">Customer payment classification requires review.</p>}
      <div className="management-table-6113"><table>
        <thead><tr><th>Journal stage</th><th>Accounting date</th><th>Amount</th><th>Status</th><th>Review</th></tr></thead>
        <tbody>{data.transactions.map(item=><tr key={item.source_reference}>
          <td>{titles[item.category]||item.category}</td><td>{item.accounting_date}</td>
          <td>{money(item.total_debits)}</td><td>{statuses[item.status]||item.status}
            {item.blockers.map(blocker=><p className="muted" key={blocker}>{blocker}</p>)}</td>
          <td><button type="button" className="quiet" disabled={busy}
            onClick={()=>{setReview(item.source_reference);setChecked(false);}}>Review</button></td>
        </tr>)}</tbody>
      </table></div>
      {!data.transactions.length&&<p>No verified customer accounting transactions are available.</p>}
      {row&&<>
        <h4>{titles[row.category]||row.category}</h4>
        <div className="management-table-6113"><table>
          <thead><tr><th>Account</th><th>Description</th><th>Debit</th><th>Credit</th></tr></thead>
          <tbody>{row.lines.map((line,index)=><tr key={index}>
            <td>{line.account_code} — {line.account_name}</td><td>{line.description.replace(/\badvances?\b/gi, word=>word.toLowerCase()==='advances'?'deposits':'deposit')}</td>
            <td>{money(line.debit)}</td><td>{money(line.credit)}</td>
          </tr>)}</tbody>
          <tfoot><tr><th colSpan={2}>Total</th><th>{money(row.total_debits)}</th><th>{money(row.total_credits)}</th></tr></tfoot>
        </table></div>
        {(row.preparation_available||row.approval_available)&&<>
          <label><input type="checkbox" checked={checked} disabled={busy}
            onChange={e=>setChecked(e.target.checked)}/> I reviewed this fictional journal and its original customer source.</label>
          <button type="button" disabled={busy||!checked} onClick={()=>void act(row)}>
            {row.preparation_available?'Prepare customer journal':'Approve customer journal'}
          </button>
        </>}
        <button type="button" className="quiet" disabled={busy} onClick={()=>setReview('')}>Close review</button>
      </>}
    </>}
    {busy&&<p role="status">Retrieving verified customer accounting evidence...</p>}
    {error&&<p role="alert" className="error">{error}</p>}
    {message&&<p role="status">{message}</p>}
  </section>;
}

export function CustomerLedgerWorkspace8130({api,onBack}:{api:API;onBack:()=>void}){
  const [projects,setProjects]=useState<Project[]>([]);
  const [projectId,setProjectId]=useState('');
  const [error,setError]=useState('');
  useEffect(()=>{
    let active=true;
    void api<Project[]>('customer-payments/projects/').then(rows=>{if(active)setProjects(rows);})
      .catch(e=>{if(active)setError((e as Error).message);});
    return ()=>{active=false;};
  },[api]);
  return <section className="management-section-6113">
    <button type="button" className="quiet" onClick={onBack}>Back to Corporate Accounting</button>
    <label>Select project
      <select value={projectId} onChange={e=>setProjectId(e.target.value)}>
        <option value="">Choose a project</option>
        {projects.map(project=><option key={project.id} value={project.id}>{project.code} — {project.customer_name}</option>)}
      </select>
    </label>
    {projectId&&<CustomerLedgerPanel8130 api={api} projectId={projectId} key={projectId}/>}
    {error&&<p role="alert" className="error">{error}</p>}
  </section>;
}