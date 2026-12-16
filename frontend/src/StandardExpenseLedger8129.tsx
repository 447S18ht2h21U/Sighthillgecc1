import {useState} from 'react';
type API=<T>(path:string,method?:string,data?:unknown)=>Promise<T>;
type Line={account_code:string;account_name:string;description:string;debit:string;credit:string;};
type Proposal={accounting_date:string;financial_version:number;proposal_digest:string;
  lines:Line[];total_debits:string;total_credits:string;};
type Journal={journal_id:string;journal_digest:string;accounting_date:string;source_reference:string;
  status:string;approval_available:boolean;included_in_fictional_ledger:boolean;
  lines:Line[];total_debits:string;total_credits:string;};
type State={journal:Journal|null;proposal:Proposal|null;};
const money=(value:string)=>Number(value).toLocaleString('en-US',{style:'currency',currency:'USD'});
export function StandardExpenseLedger8129({api,projectId,onChanged}:{
  api:API;projectId:string;onChanged:()=>void;
}){
  const [data,setData]=useState<State|null>(null);
  const [busy,setBusy]=useState(false);
  const [reviewed,setReviewed]=useState(false);
  const [error,setError]=useState('');
  const [open,setOpen]=useState(false);
  async function load(){
    if(busy)return;
    setBusy(true);setError('');setOpen(true);setReviewed(false);
    try{setData(await api<State>('standard-expense-ledger/?project_id='+encodeURIComponent(projectId)));}
    catch(e){setData(null);setError((e as Error).message);}
    finally{setBusy(false);}
  }
  async function act(action:'prepare'|'approve'){
    if(busy||!reviewed)return;
    setBusy(true);setError('');
    try{
      const result=await api<State>('standard-expense-ledger/','POST',{
        action,project_id:projectId,reviewed,fictional_confirmed:reviewed,
        ...(action==='prepare'?{expected_proposal_digest:data?.proposal?.proposal_digest}
          :{expected_journal_digest:data?.journal?.journal_digest}),
      });
      setData(result);setReviewed(false);onChanged();
    }catch(e){setError((e as Error).message);}
    finally{setBusy(false);}
  }
  const source=data?.journal||data?.proposal;
  return <section className="management-section-6113">
    <h3>Project Expense Accounting</h3>
    <button type="button" className="quiet" disabled={busy} onClick={()=>void load()}>
      {open?'Refresh expense journal':'Review expense journal'}
    </button>
    {open&&<>
      <p>Initial fictional accrual only. This does not record customer revenue,
        bank payments, weekly expenses or real payroll liabilities.</p>
      {source&&<>
        <p>Accounting date: {source.accounting_date} — approved distribution date.</p>
        {data?.journal&&<p><strong>{data.journal.included_in_fictional_ledger
          ?'Independently approved — included in fictional ledger'
          :'Awaiting independent journal approval'}</strong></p>}
        <div className="management-table-6113"><table>
          <thead><tr><th>Account</th><th>Description</th><th>Debit</th><th>Credit</th></tr></thead>
          <tbody>{source.lines.map((line,index)=><tr key={index}>
            <td>{line.account_code} — {line.account_name}</td><td>{line.description}</td>
            <td>{money(line.debit)}</td><td>{money(line.credit)}</td>
          </tr>)}</tbody>
          <tfoot><tr><th colSpan={2}>Total</th>
            <th>{money(source.total_debits)}</th><th>{money(source.total_credits)}</th>
          </tr></tfoot>
        </table></div>
        {(data?.proposal||data?.journal?.approval_available)&&<>
          <label><input type="checkbox" checked={reviewed} disabled={busy}
            onChange={e=>setReviewed(e.target.checked)}/> I reviewed this fictional expense accrual.</label>
          <button type="button" disabled={busy||!reviewed}
            onClick={()=>void act(data?.proposal?'prepare':'approve')}>
            {data?.proposal?'Prepare expense journal':'Approve expense journal'}
          </button>
        </>}
      </>}
      {busy&&<p role="status">Retrieving approved expense evidence...</p>}
      {error&&<p role="alert" className="error">{error}</p>}
    </>}
  </section>;
}