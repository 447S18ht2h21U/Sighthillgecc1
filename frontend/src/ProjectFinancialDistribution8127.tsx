import {useEffect,useState} from 'react';
import {StandardExpenseLedger8129} from './StandardExpenseLedger8129';
import {StandardVendorSettlement8133} from './StandardVendorSettlement8133';
import {StandardSupplierSettlement8134} from './StandardSupplierSettlement8134';
import {CustomerLedgerPanel8130} from './CustomerLedgerWorkspace8130';
import {ApprovedRecipientSearch8072,type ApprovedRecipient8072} from './ApprovedRecipientSearch8072';

type API=<T>(path:string,method?:string,data?:unknown)=>Promise<T>;
type Recipient=ApprovedRecipient8072;
type Project={id:string;code:string;customer_name:string;msr_id:string};
type Position={category:string;expense:string;classification:string;calculation_basis:string};
type Assignment={category:string;identity_type:string;identity_id:string};
type ProjectExpense={category:string;stage:string;amount:string;classification:string;method:string};
type Calculation={
  revenue:string;project_expenses:ProjectExpense[];
  earnings_before_re:string;reserve_percent:string;company_project_earnings:string;
  earnings_after_re:string;distribution_gross_profit:string;total_project_expenses:string;
};
type Distribution={
  distribution_digest:string;policy_version:number;reference_date:string;
  calculation:Calculation;
  recipient_distributions:(Recipient&{category:string;amount:string;expense_classification:string})[];
  vendor_expense_total:string;compensation_expense_total:string;company_project_earnings:string;
  materials_source:{source_type:string;verified_invoice_amount:string;manual_amount:string;total_amount:string};
};
type Statement={
  evidence_id:string;evidence_digest:string;revision_number:number;preparer_role:string;
  distribution:Distribution;
  inputs:{assignments:Assignment[];materials_total:string|null;selections:Record<string,{identity_type:string;identity_id:string}>|null};
};
type Approved={
  statement_id:string;statement_digest:string;approval_id:string;revision_number:number;
  preparer_role:string;reviewer_role:string;distribution:Distribution;
};
type Historical={
  status:string;approval_id:string|null;
  calculation:{retail_price?:string;total_expenses?:string;company_profit?:string;expenses?:Record<string,string>}|null;
};
type Workspace={
  project_id:string;project_code:string;customer_name:string;msr_id:string;actor_role:string;
  historical:Historical|null;latest_statement:Statement|null;approved_distribution:Approved|null;
  approval_available:boolean;preparation_available:boolean;accounting_locked?:boolean;
};
type Context={
  project_id:string;policy_version:number;contract_signed_date:string;
  revenue:string;equipment:string;verified_invoice_materials:string;
  positions:Position[];recipients:Recipient[];assigned_sales_associate:Recipient;
};

const endpoint='project-financial-workspace/';
const money=(value:string|undefined)=>value===undefined?'—':Number(value).toLocaleString('en-US',{style:'currency',currency:'USD'});
const label=(category:string)=>category.replaceAll('_',' ').replace(/\b\w/g,c=>c.toUpperCase());
const identity=(recipient:{identity_type:string;identity_id:string})=>recipient.identity_type+':'+recipient.identity_id;

function DistributionTable({distribution}:{distribution:Distribution}){
  const c=distribution.calculation;
  const recipients=new Map(distribution.recipient_distributions.map(row=>[row.category,row]));
  function expenseRows(stage:string){
    return c.project_expenses.filter(row=>row.stage===stage).map(row=>
      <tr key={row.category}>
        <td>Minus</td><td>{label(row.category)}</td>
        <td>{recipients.get(row.category)?.recipient_name||
          (row.category==='materials'?'Invoice or entered materials cost':'Verified supplier invoice')}</td>
        <td style={{textAlign:'right'}}>{money(row.amount)}</td>
      </tr>);
  }
  return <>
    <p>Expense Version {distribution.policy_version} · Contract signed {distribution.reference_date}</p>
    <div className="management-table-6113"><table>
      <thead><tr><th>Operation</th><th>Distribution</th><th>Recipient / source</th><th>Amount</th></tr></thead>
      <tbody>
        <tr><td>Plus</td><td>Revenue</td><td>Verified customer revenue</td><td style={{textAlign:'right'}}>{money(c.revenue)}</td></tr>
        {expenseRows('BEFORE_RE')}
        <tr style={{fontWeight:700}}><td>Equals</td><td>Earnings Before RE</td><td/><td style={{textAlign:'right'}}>{money(c.earnings_before_re)}</td></tr>
        <tr><td>Minus</td><td>Retained Earnings (RE)</td><td>{c.reserve_percent}% company allocation</td><td style={{textAlign:'right'}}>{money(c.company_project_earnings)}</td></tr>
        <tr style={{fontWeight:700}}><td>Equals</td><td>Earnings After RE</td><td/><td style={{textAlign:'right'}}>{money(c.earnings_after_re)}</td></tr>
        {expenseRows('AFTER_RE')}
        <tr style={{fontWeight:700}}><td>Equals</td><td>Gross Profit</td><td/><td style={{textAlign:'right'}}>{money(c.distribution_gross_profit)}</td></tr>
        {expenseRows('GROSS_PROFIT')}
      </tbody>
    </table></div>
    <div className="management-summary-6117A">
      <div><span>Total project expenses</span><strong>{money(c.total_project_expenses)}</strong></div>
      <div><span>Vendor expenses</span><strong>{money(distribution.vendor_expense_total)}</strong></div>
      <div><span>Compensation expenses</span><strong>{money(distribution.compensation_expense_total)}</strong></div>
      <div><span>Company project earnings</span><strong>{money(distribution.company_project_earnings)}</strong></div>
    </div>
    <p>Materials: {money(distribution.materials_source.verified_invoice_amount)} invoiced; {money(distribution.materials_source.manual_amount)} entered without invoice.</p>
  </>;
}

export function ProjectFinancialDistribution8127({api,initialProjectId='',onProjectChange}:{
  api:API;initialProjectId?:string;onProjectChange?:(id:string)=>void;
}){
  const [projects,setProjects]=useState<Project[]>([]);
  const [projectId,setProjectId]=useState(initialProjectId);
  const [workspace,setWorkspace]=useState<Workspace|null>(null);
  const [context,setContext]=useState<Context|null>(null);
  const [chosen,setChosen]=useState<Record<string,Recipient>>({});
  const [materials,setMaterials]=useState('');
  const [preview,setPreview]=useState<Distribution|null>(null);
  const [confirmed,setConfirmed]=useState(false);
  const [busy,setBusy]=useState(false);
  const [error,setError]=useState('');
  const [message,setMessage]=useState('');

  useEffect(()=>{
    let active=true;
    void api<Project[]>('customer-payments/projects/').then(rows=>{
      if(!active)return;
      setProjects(rows);
      setProjectId(previous=>rows.some(row=>row.id===previous)?previous:'');
    }).catch(e=>{if(active)setError((e as Error).message);});
    return ()=>{active=false;};
  },[api]);

  async function refresh(){
    if(!projectId)return;
    const result=await api<Workspace>(endpoint+'?project_id='+encodeURIComponent(projectId));
    setWorkspace(result);
    setContext(null);setPreview(null);setConfirmed(false);
  }

  useEffect(()=>{
    let active=true;
    setWorkspace(null);setContext(null);setPreview(null);setConfirmed(false);
    setError('');setMessage('');
    if(!projectId)return;
    void api<Workspace>(endpoint+'?project_id='+encodeURIComponent(projectId)).then(result=>{
      if(active)setWorkspace(result);
    }).catch(e=>{if(active)setError((e as Error).message);});
    return ()=>{active=false;};
  },[api,projectId]);

  async function prepare(){
    if(busy)return;
    setBusy(true);setError('');setMessage('');
    try{
      const result=await api<Context>(endpoint+'?prepare=1&project_id='+encodeURIComponent(projectId));
      const selected:Record<string,Recipient>={};
      for(const row of workspace?.latest_statement?.inputs.assignments||[]){
        const person=result.recipients.find(item=>identity(item)===identity(row));
        if(person)selected[row.category]=person;
      }
      selected.sales_commission=result.assigned_sales_associate;
      setChosen(selected);
      setMaterials(workspace?.latest_statement?.inputs.materials_total||'');
      setContext(result);setPreview(null);setConfirmed(false);
    }catch(e){setError((e as Error).message);}
    finally{setBusy(false);}
  }

  const assignments=Object.entries(chosen).map(([category,row])=>({
    category,identity_type:row.identity_type,identity_id:row.identity_id,
  }));

  const complete=Boolean(context&&context.positions.every(row=>chosen[row.category]));

  async function perform(action:string){
    if(busy)return;
    setBusy(true);setError('');setMessage('');
    try{
      if(action==='approve'){
        if(!workspace?.latest_statement)return;
        await api(endpoint,'POST',{
          action,project_id:projectId,
          expected_statement_digest:workspace.latest_statement.evidence_digest,
          reviewed:confirmed,fictional_confirmed:confirmed,
        });
        await refresh();
        setMessage('Project financial distribution approved.');
        return;
      }

      if(!complete||!context)return;
      const selections:Record<string,{identity_type:string;identity_id:string}>={};
      for(const category of ['installation','installation_manager']){
        const person=chosen[category];
        if(person)selections[category]={identity_type:person.identity_type,identity_id:person.identity_id};
      }
      const payload={
        action,project_id:projectId,assignments,selections,
        materials_total:materials.trim()||null,
        expected_previous_digest:workspace?.latest_statement?.evidence_digest||null,
        expected_distribution_digest:preview?.distribution_digest,
        fictional_confirmed:confirmed,
      };
      if(action==='preview'){
        const result=await api<{distribution:Distribution}>(endpoint,'POST',payload);
        setPreview(result.distribution);setConfirmed(false);
      }else{
        await api(endpoint,'POST',payload);
        await refresh();
        setMessage('Financial distribution submitted for independent approval.');
      }
    }catch(e){setError((e as Error).message);}
    finally{setBusy(false);}
  }

  const pending=workspace?.latest_statement&&
    workspace.latest_statement.evidence_id!==workspace.approved_distribution?.statement_id;

  return <section className="management-section-6113">
    <label>Select project
      <select value={projectId} disabled={busy} onChange={e=>{
        setProjectId(e.target.value);onProjectChange?.(e.target.value);
      }}>
        <option value="">Choose a project</option>
        {projects.map(row=><option key={row.id} value={row.id}>{row.code} — {row.customer_name}</option>)}
      </select>
    </label>
    <button type="button" className="quiet" disabled={busy||!projectId}
      onClick={()=>{setError('');void refresh().catch(e=>setError(e.message));}}>Refresh project</button>

    {workspace&&<>
      <h2>{workspace.project_code} — {workspace.customer_name}</h2>
      <CustomerLedgerPanel8130 api={api} key={workspace.project_id}
        projectId={workspace.project_id}/>
      {workspace.historical&&<>
        <h3>Historical financial statement — read only</h3>
        {workspace.historical.calculation?<div className="management-table-6113"><table>
          <tbody>
            <tr><th>Revenue</th><td>{money(workspace.historical.calculation.retail_price)}</td></tr>
            {Object.entries(workspace.historical.calculation.expenses||{}).map(([key,value])=>
              <tr key={key}><th>{label(key)}</th><td>{money(value)}</td></tr>)}
            <tr><th>Total expenses</th><td>{money(workspace.historical.calculation.total_expenses)}</td></tr>
            <tr><th>Historical company profit</th><td>{money(workspace.historical.calculation.company_profit)}</td></tr>
          </tbody>
        </table></div>:<p>Historical unapproved expenses require controlled correction.</p>}
        <p>Original retained amounts are shown without applying either a new or an obsolete calculation.</p>
      </>}

      {workspace.approved_distribution&&<>
        <h3>Current approved financial distribution — Version {workspace.approved_distribution.revision_number}</h3>
        <p>Prepared by {workspace.approved_distribution.preparer_role}; approved by {workspace.approved_distribution.reviewer_role}.</p>
        <DistributionTable distribution={workspace.approved_distribution.distribution}/>
        <StandardExpenseLedger8129 key={workspace.project_id}
          api={api} projectId={workspace.project_id}
          onChanged={()=>void refresh().catch(e=>setError(e.message))}/>
        <StandardVendorSettlement8133 key={'vendor-'+workspace.project_id}
          api={api} projectId={workspace.project_id}/>
        <StandardSupplierSettlement8134 key={'supplier-'+workspace.project_id}
          api={api} projectId={workspace.project_id}/>
        {workspace.accounting_locked&&<p>Accounting journal retained. Changes to the
          approved financial distribution require a controlled accounting adjustment.</p>}
      </>}

      {pending&&workspace.latest_statement&&<>
        <h3>Version {workspace.latest_statement.revision_number} — Awaiting independent approval</h3>
        <p>Prepared by {workspace.latest_statement.preparer_role}.</p>
        <DistributionTable distribution={workspace.latest_statement.distribution}/>
        {workspace.approval_available&&!context&&<>
          <label><input type="checkbox" checked={confirmed} disabled={busy} onChange={e=>setConfirmed(e.target.checked)}/>
            I reviewed the financial distribution and confirm this fictional development exercise.</label>
          <button type="button" disabled={busy||!confirmed} onClick={()=>void perform('approve')}>Approve financial distribution</button>
        </>}
      </>}

      {workspace.preparation_available&&!context&&<button type="button" disabled={busy} onClick={()=>void prepare()}>
        {workspace.latest_statement?'Prepare revised version':'Prepare financial distribution'}
      </button>}

      {context&&<>
        <h3>Prepare financial distribution — Expense Version {context.policy_version}</h3>
        <div className="management-summary-6117A">
          <div><span>Verified revenue</span><strong>{money(context.revenue)}</strong></div>
          <div><span>Verified equipment cost</span><strong>{money(context.equipment)}</strong></div>
          <div><span>Invoiced materials</span><strong>{money(context.verified_invoice_materials)}</strong></div>
        </div>
        <label>Materials cost ($), total including any invoiced materials
          <input type="text" inputMode="decimal" value={materials} disabled={busy}
            placeholder={context.verified_invoice_materials}
            onChange={e=>{setMaterials(e.target.value);setPreview(null);setConfirmed(false);}}/>
        </label>
        <p className="muted">Enter the total, including zero when no materials were purchased. Leave blank to use an existing verified materials invoice.</p>
        <div className="management-table-6113"><table>
          <thead><tr><th>Position</th><th>Expense classification</th><th>Calculation basis</th><th>Recipient</th></tr></thead>
          <tbody>{context.positions.map(position=><tr key={position.category}>
            <td>{position.expense}</td><td>{position.classification}</td><td>{position.calculation_basis}</td>
            <td>{position.category==='sales_commission'?context.assigned_sales_associate.recipient_name:
              <ApprovedRecipientSearch8072 recipients={context.recipients}
                value={chosen[position.category]?identity(chosen[position.category]):''} disabled={busy}
                onChange={person=>{
                  setChosen(previous=>{
                    const next={...previous};if(person)next[position.category]=person;else delete next[position.category];return next;
                  });
                  setPreview(null);setConfirmed(false);
                }}/>}</td>
          </tr>)}</tbody>
        </table></div>
        <button type="button" disabled={busy||!complete} onClick={()=>void perform('preview')}>Calculate financial distribution</button>
        {preview&&<>
          <h3>Review proposed financial distribution</h3>
          <DistributionTable distribution={preview}/>
          <label><input type="checkbox" checked={confirmed} disabled={busy} onChange={e=>setConfirmed(e.target.checked)}/>
            I reviewed the distribution and confirm this fictional development submission.</label>
          <button type="button" disabled={busy||!confirmed} onClick={()=>void perform('submit')}>Submit for independent approval</button>
        </>}
        <button type="button" className="quiet" disabled={busy} onClick={()=>{setContext(null);setPreview(null);setConfirmed(false);}}>Cancel preparation</button>
      </>}
    </>}
    {busy&&<p role="status">Processing financial information...</p>}
    {error&&<p role="alert" className="error">{error}</p>}
    {message&&<p role="status">{message}</p>}
  </section>;
}