import {useEffect,useState} from 'react';

type API=<T>(path:string,method?:string,data?:unknown)=>Promise<T>;

type PolicyRow={
  category:string;
  classification:string;
  stage:string;
  method:string;
  value:string|null;
  evidence:string;
};

type Policy={
  version:number;
  reserve_percent:string;
  rows:PolicyRow[];
};

type PolicyTables={
  expense_version:number;
  distribution_of_funds:{
    category:string;
    expense:string;
    classification:string;
    recipient_position:string;
    calculation_basis:string;
    source:string;
  }[];
  compensation_calculations:{
    operation:string;
    key:string;
    item:string;
    source:string;
    example_amount:string|null;
  }[];
  weekly_corporate_expenses:{
    category:string;
    expense:string;
    calculation_basis:string;
    example_amount:string|null;
  }[];
  example_status:string;
  example_review_reason:string|null;
  table_package_digest:string;
};

type Version={
  arrangement_id:string;
  effective_date:string;
  explanation:string;
  terms_digest:string;
  preparer_role:string;
  status:string;
  approval_available:boolean;
  return_available:boolean;
  withdrawal_available:boolean;
  approval:{reviewer_role:string;approved_at:string}|null;
  disposition:{action:string;reason:string}|null;
  terms:{distribution_policy:Policy;policy_tables:PolicyTables};
};

type Workspace={
  actor_role:string;
  versions:Version[];
  current_approved_id:string|null;
  latest_approved_id:string|null;
  pending_exists:boolean;
  draft_policy:Policy;
  draft_tables:PolicyTables;
  earliest_effective_date:string;
};

const endpoint='standard-expense-workspace/';
const currency=(value:string|null)=>value===null?'—':
  Number(value).toLocaleString('en-US',{style:'currency',currency:'USD'});
const title=(category:string)=>category.replaceAll('_',' ').replace(/\b\w/g,c=>c.toUpperCase());
const baseCategories=new Set([
  'equipment','materials','order_handling','marketing','master_electrician',
  'installation','installation_manager','comptroller','ceo','sales_commission',
  'collection','back_office',
]);

function versionStatus(version:Version,data:Workspace){
  if(version.arrangement_id===data.current_approved_id)return 'Current approved';
  if(version.status==='APPROVED_FICTIONAL')
    return version.arrangement_id===data.latest_approved_id?'Approved — effective '+version.effective_date:'Historical approved';
  if(version.status==='AWAITING_INDEPENDENT_APPROVAL')return 'Awaiting independent approval';
  return version.status==='WITHDRAWN'?'Withdrawn':'Returned for correction';
}

function CalculationTable({tables}:{tables:PolicyTables}){
  return <>
    <h2>Table 2 — Compensation Calculations</h2>
    <div className="management-table-6113">
      <table>
        <thead><tr><th>Operation</th><th>Item</th><th>Source / basis</th><th>Example amount</th></tr></thead>
        <tbody>{tables.compensation_calculations.map(row=>
          <tr key={row.key} style={row.operation==='EQUALS'?{fontWeight:700,background:'#F7F8F5'}:undefined}>
            <td>{row.operation==='PLUS'?'Plus':row.operation==='MINUS'?'Minus':'Equals'}</td>
            <td>{row.item}</td><td>{row.source}</td>
            <td style={{textAlign:'right'}}>{currency(row.example_amount)}</td>
          </tr>
        )}</tbody>
      </table>
    </div>
    {tables.example_status!=='CALCULATED'&&<p role="alert" className="error">
      Reference sale requires review: {tables.example_review_reason}
    </p>}
    {tables.weekly_corporate_expenses.length>0&&
      <p>Weekly expenses: {tables.weekly_corporate_expenses.map(row=>
        row.expense+' '+currency(row.example_amount)
      ).join('; ')}. These are paid from company earnings, not added to project expenses.</p>}
  </>;
}

function DistributionTable({tables}:{tables:PolicyTables}){
  return <>
    <h2>Table 1 — Distribution of Funds from Each Sale</h2>
    <div className="management-table-6113"><table>
      <thead><tr><th>Expense</th><th>Classification</th><th>Recipient position</th><th>Calculation basis</th></tr></thead>
      <tbody>{tables.distribution_of_funds.map(row=><tr key={row.category}>
        <td>{row.expense}</td>
        <td>{row.classification==='VENDOR'?'Vendor':'Compensation'}</td>
        <td>{row.recipient_position}</td>
        <td>{row.calculation_basis}</td>
      </tr>)}</tbody>
    </table></div>
  </>;
}

export function StandardExpenseWorkspace8126({api}:{api:API}){
  const [data,setData]=useState<Workspace|null>(null);
  const [selectedId,setSelectedId]=useState('');
  const [editing,setEditing]=useState(false);
  const [draft,setDraft]=useState<Policy|null>(null);
  const [preview,setPreview]=useState<PolicyTables|null>(null);
  const [effective,setEffective]=useState('');
  const [reason,setReason]=useState('');
  const [confirmed,setConfirmed]=useState(false);
  const [busy,setBusy]=useState(false);
  const [error,setError]=useState('');
  const [message,setMessage]=useState('');
  const [newName,setNewName]=useState('');
  const [newBasis,setNewBasis]=useState('BEFORE_RE');

  function acceptData(result:Workspace,id?:string){
    setData(result);
    setDraft(structuredClone(result.draft_policy));
    setPreview(result.draft_tables);
    setEffective(result.earliest_effective_date);
    setSelectedId(id||result.versions[0]?.arrangement_id||'');
    setEditing(result.versions.length===0);
    setConfirmed(false);
    setReason('');
  }

  async function refresh(id?:string){
    const result=await api<Workspace>(endpoint);
    acceptData(result,id);
  }

  useEffect(()=>{
    let active=true;
    void api<Workspace>(endpoint).then(result=>{
      if(active)acceptData(result);
    }).catch(reason=>{
      if(active)setError((reason as Error).message);
    });
    return ()=>{active=false;};
  },[api]);

  const selected=data?.versions.find(row=>row.arrangement_id===selectedId);

  function updateRow(category:string,patch:Partial<PolicyRow>){
    setDraft(previous=>previous?{
      ...previous,
      rows:previous.rows.map(row=>row.category===category?{...row,...patch}:row),
    }:previous);
    setPreview(null);
    setConfirmed(false);
  }

  function addExpense(){
    if(!draft)return;
    const category=newName.trim().toLowerCase().replace(/[^a-z0-9]+/g,'_').replace(/^_|_$/g,'');
    if(!category||draft.rows.some(row=>row.category===category)){
      setError('Enter a unique expense name.');
      return;
    }
    const percent=['AFTER_RE','GROSS_PROFIT'].includes(newBasis);
    setDraft({
      ...draft,
      rows:[...draft.rows,{
        category,
        classification:'VENDOR',
        stage:newBasis,
        method:percent?'PERCENT':'FIXED',
        value:'0.00',
        evidence:newBasis==='CORPORATE_WEEKLY'?'REVIEW_REQUIRED':'INTERNAL',
      }],
    });
    setNewName('');
    setError('');
    setPreview(null);
    setConfirmed(false);
  }

  async function perform(action:string){
    if(busy)return;
    setBusy(true);
    setError('');
    setMessage('');
    try{
      if(action==='preview'){
        if(!draft)return;
        const result=await api<{policy_tables:PolicyTables}>(endpoint,'POST',{action,policy:draft});
        setPreview(result.policy_tables);
        setConfirmed(false);
      }else{
        if(action==='submit'&&(!draft||!preview))return;
        if(action!=='submit'&&!selected)return;
        const payload=action==='submit'?{
          action,policy:draft,effective_date:effective,explanation:reason,
          expected_table_package_digest:preview!.table_package_digest,
          fictional_confirmed:confirmed,
        }:{
          action,arrangement_id:selected!.arrangement_id,
          expected_terms_digest:selected!.terms_digest,
          reviewed:confirmed,fictional_confirmed:confirmed,reason,
        };
        const result=await api<{record:Version}>(endpoint,'POST',payload);
        await refresh(result.record.arrangement_id);
        setMessage(action==='submit'?'Both tables submitted for independent approval.':
          action==='approve'?'Expense Version approved.':
          action==='return'?'Version returned for correction.':'Version withdrawn.');
      }
    }catch(reason){setError((reason as Error).message);}
    finally{setBusy(false);}
  }

  if(!data)return <section><p role="status">{error||'Loading financial policy...'}</p>
    {error&&<button onClick={()=>void refresh().catch(e=>setError(e.message))}>Retry</button>}
  </section>;

  return <section className="management-section-6113">
    <div className="management-heading-6113">
      <h2>Standard Expense Versions</h2>
      <button type="button" className="quiet" disabled={busy}
        onClick={()=>{setError('');void refresh(selectedId).catch(e=>setError(e.message));}}>Refresh</button>
    </div>
    {data.versions.length>0&&<div className="management-table-6113"><table>
      <thead><tr><th>Version</th><th>Effective date</th><th>Prepared by</th><th>Approved by</th><th>Status</th><th>Action</th></tr></thead>
      <tbody>{data.versions.map(item=><tr key={item.arrangement_id}>
        <td>{item.terms.distribution_policy.version}</td><td>{item.effective_date}</td>
        <td>{item.preparer_role}</td><td>{item.approval?.reviewer_role||'—'}</td>
        <td>{versionStatus(item,data)}</td>
        <td><button type="button" disabled={busy} className="quiet" onClick={()=>{
          setSelectedId(item.arrangement_id);setEditing(false);setReason('');setConfirmed(false);setError('');setMessage('');
        }}>Review both tables</button></td>
      </tr>)}</tbody>
    </table></div>}
    {!editing&&!data.pending_exists&&<button type="button" disabled={busy} onClick={()=>{
      setDraft(structuredClone(data.draft_policy));setPreview(data.draft_tables);
      setEffective(data.earliest_effective_date);setReason('');setConfirmed(false);setError('');setMessage('');setEditing(true);
    }}>Prepare Version {data.draft_policy.version}</button>}

    {editing&&draft&&<>
      <h2>Prepare Expense Version {draft.version}</h2>
      <p className="muted">Both tables will be submitted together. Existing approved versions stay in force.</p>
      <label>Effective date <input type="date" min={data.earliest_effective_date} value={effective}
        disabled={busy||data.pending_exists} onChange={e=>{setEffective(e.target.value);setConfirmed(false);}}/></label>
      <h2>Table 1 — Distribution of Funds from Each Sale</h2>
      <div className="management-table-6113"><table>
        <thead><tr><th>Expense</th><th>Classification</th><th>Recipient position</th><th>Basis</th><th>Amount or rate</th><th>Action</th></tr></thead>
        <tbody>{[...draft.rows].sort((a,b)=>{
          const order=data.draft_tables.distribution_of_funds.map(row=>row.category);
          const index=(key:string)=>order.includes(key)?order.indexOf(key):order.length;
          return index(a.category)-index(b.category);
        }).map(row=><tr key={row.category}>
          <td>{data.draft_tables.distribution_of_funds.find(item=>item.category===row.category)?.expense||title(row.category)}</td>
          <td>{row.method==='ACTUAL_INVOICE'?'Vendor':<select aria-label={row.category+' classification'} value={row.classification}
            disabled={busy||data.pending_exists} onChange={e=>updateRow(row.category,{classification:e.target.value})}>
            <option value="VENDOR">Vendor</option><option value="COMPENSATION">Compensation</option>
          </select>}</td>
          <td>{(preview||data.draft_tables).distribution_of_funds.find(item=>item.category===row.category)?.recipient_position||'Assigned '+title(row.category)+' recipient'}</td>
          <td>{row.method==='ACTUAL_INVOICE'?(row.category==='materials'?'Invoice or manual entry':'Invoice cost'):
            row.stage==='CORPORATE_WEEKLY'?'Fixed per week':row.stage==='AFTER_RE'?'% of Earnings After RE':
            row.stage==='GROSS_PROFIT'?'% of Gross Profit':'Fixed per sale'}</td>
          <td>{row.method==='ACTUAL_INVOICE'?'Actual cost':<input aria-label={row.category+' amount or rate'} type="text" inputMode="decimal"
            disabled={busy||data.pending_exists} value={row.value||''}
            onChange={e=>updateRow(row.category,{value:e.target.value})}/>}</td>
          <td>{!baseCategories.has(row.category)&&<button type="button" className="quiet" disabled={busy||data.pending_exists}
            onClick={()=>{setDraft({...draft,rows:draft.rows.filter(item=>item.category!==row.category)});setPreview(null);setConfirmed(false);}}>Remove</button>}</td>
        </tr>)}</tbody>
      </table></div>
      <div className="management-section-6113">
        <label>New expense name <input value={newName} disabled={busy||data.pending_exists} onChange={e=>setNewName(e.target.value)}/></label>
        <label>Calculation basis <select value={newBasis} disabled={busy||data.pending_exists} onChange={e=>setNewBasis(e.target.value)}>
          <option value="BEFORE_RE">Fixed per sale</option>
          <option value="AFTER_RE">Percentage of Earnings After RE</option>
          <option value="GROSS_PROFIT">Percentage of Gross Profit</option>
          <option value="CORPORATE_WEEKLY">Fixed weekly expense</option>
        </select></label>
        <button type="button" disabled={busy||data.pending_exists||!newName.trim()} onClick={addExpense}>Add expense</button>
      </div>
      <label>Company reserve (% of Earnings Before RE) <input type="text" inputMode="decimal" value={draft.reserve_percent}
        disabled={busy||data.pending_exists} onChange={e=>{
          setDraft({...draft,reserve_percent:e.target.value});setPreview(null);setConfirmed(false);
        }}/></label>
      <button type="button" disabled={busy||data.pending_exists} onClick={()=>void perform('preview')}>Preview both tables</button>
      {preview?<CalculationTable tables={preview}/>:<p role="status">Preview calculations before submitting the new version.</p>}
      <label>Reason for new version <textarea value={reason} disabled={busy||data.pending_exists}
        onChange={e=>setReason(e.target.value)}/></label>
      <label><input type="checkbox" checked={confirmed} disabled={busy||data.pending_exists}
        onChange={e=>setConfirmed(e.target.checked)}/> I reviewed both tables and confirm this fictional development submission.</label>
      <button type="button" disabled={busy||data.pending_exists||!preview||!confirmed||!effective||!reason.trim()}
        onClick={()=>void perform('submit')}>Submit both tables for approval</button>
      {data.versions.length>0&&<button type="button" className="quiet" onClick={()=>{setEditing(false);setConfirmed(false);}}>Cancel draft</button>}
    </>}

    {!editing&&selected&&<>
      <h2>Expense Version {selected.terms.distribution_policy.version} — {versionStatus(selected,data)}</h2>
      <p>Effective {selected.effective_date} · Prepared by {selected.preparer_role}{selected.approval?' · Approved by '+selected.approval.reviewer_role:''}</p>
      <p>{selected.explanation}</p>
      <DistributionTable tables={selected.terms.policy_tables}/>
      <CalculationTable tables={selected.terms.policy_tables}/>
      {selected.disposition&&<p>{selected.disposition.action}: {selected.disposition.reason}</p>}
      {(selected.approval_available||selected.return_available||selected.withdrawal_available)&&<>
        <label><input type="checkbox" checked={confirmed} disabled={busy}
          onChange={e=>setConfirmed(e.target.checked)}/> I reviewed the complete version and confirm this fictional development exercise.</label>
        {selected.approval_available&&<button type="button" disabled={busy||!confirmed}
          onClick={()=>void perform('approve')}>Approve both tables</button>}
        {(selected.return_available||selected.withdrawal_available)&&<>
          <label>Reason for correction <textarea value={reason} disabled={busy} onChange={e=>setReason(e.target.value)}/></label>
          {selected.return_available&&<button type="button" className="quiet" disabled={busy||!confirmed||!reason.trim()} onClick={()=>void perform('return')}>Return for correction</button>}
          {selected.withdrawal_available&&<button type="button" className="quiet" disabled={busy||!confirmed||!reason.trim()} onClick={()=>void perform('withdraw')}>Withdraw pending version</button>}
        </>}
      </>}
    </>}
    {error&&<p role="alert" className="error">{error}</p>}
    {message&&<p role="status">{message}</p>}
    {busy&&<p role="status">Processing financial policy request...</p>}
  </section>;
}