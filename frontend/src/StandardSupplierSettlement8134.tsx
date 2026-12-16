import {useState} from 'react';
type API=<T>(path:string,method?:string,data?:unknown)=>Promise<T>;
type Obligation={kind:string;source_digest:string;supplier_name:string|null;invoice_number:string|null;amount:string};
type Payment={evidence:{payee:string;payment_amount:string;settlement_date:string;method:string;bank_reference:string;supporting_reference:string};journal:{journal_digest:string;approval_available:boolean;included_in_fictional_ledger:boolean}};
type Row={obligation:Obligation;settled:string;pending:string;available:string;payments:Payment[]};
type Workspace={source:{invoice_blocker:string|null;invoice_payables:string;manual_materials_payable:string}|null;rows:Row[]};
const money=(v:string)=>new Intl.NumberFormat('en-US',{style:'currency',currency:'USD'}).format(Number(v));
const today=()=>{const p=new Intl.DateTimeFormat('en-US',{timeZone:'America/New_York',year:'numeric',month:'2-digit',day:'2-digit'}).formatToParts(new Date());return ['year','month','day'].map(k=>p.find(x=>x.type===k)?.value).join('-');};
export function StandardSupplierSettlement8134({api,projectId}:{api:API;projectId:string}){
 const [w,setW]=useState<Workspace|null>(null),[busy,setBusy]=useState(false),[error,setError]=useState('');
 const [selected,setSelected]=useState(''),[approval,setApproval]=useState(''),[confirmed,setConfirmed]=useState(false);
 const [entry,setEntry]=useState({amount:'',payee:'',settlement_date:today(),method:'ACH',bank_reference:'',supporting_reference:''});
 const endpoint='standard-supplier-settlement/';
 async function load(){setBusy(true);setError('');setSelected('');setApproval('');setConfirmed(false);
  try{setW(await api<Workspace>(endpoint+'?project_id='+encodeURIComponent(projectId)));}catch(e){setError((e as Error).message);}finally{setBusy(false);}}
 async function submit(data:Record<string,unknown>){setBusy(true);setError('');
  try{setW(await api<Workspace>(endpoint,'POST',{project_id:projectId,reviewed:confirmed,fictional_confirmed:confirmed,...data}));setSelected('');setApproval('');setConfirmed(false);}
  catch(e){setError((e as Error).message);}finally{setBusy(false);}}
 function select(r:Row){setSelected(r.obligation.source_digest);setApproval('');setConfirmed(false);setEntry({amount:r.available,payee:r.obligation.supplier_name||'',settlement_date:today(),method:'ACH',bank_reference:'',supporting_reference:''});}
 function edit(key:keyof typeof entry,value:string){setEntry(old=>({...old,[key]:value}));setConfirmed(false);}
 const goodRef=(s:string)=>s.trim().toUpperCase().startsWith('TEST-STANDARD-VENDOR-');
 const ready=/^\d{1,12}(\.\d{1,2})?$/.test(entry.amount)&&Number(entry.amount)>0&&entry.payee.trim()&&entry.settlement_date&&goodRef(entry.bank_reference)&&goodRef(entry.supporting_reference);
 return <section className="management-section-6113"><h3>Supplier and materials payments</h3>
   <button disabled={busy} onClick={()=>void load()}>{w?'Refresh supplier obligations':'View supplier obligations'}</button>
   {busy&&<p>Processing…</p>}{error&&<p role="alert">{error}</p>}
   {w&&!w.source&&<p>Approve the project expense accrual first.</p>}
   {w?.source?.invoice_blocker&&<p role="alert">Invoice payments blocked: {w.source.invoice_blocker} Original invoice liability: {money(w.source.invoice_payables)}.</p>}
   {w?.rows.map(r=><section key={r.obligation.source_digest}><h4>{r.obligation.kind==='INVOICE'?r.obligation.supplier_name+' — Invoice '+r.obligation.invoice_number:'Manual materials reimbursement'}</h4>
     <p>Approved: {money(r.obligation.amount)} · Settled: {money(r.settled)} · Pending review: {money(r.pending)} · Available: {money(r.available)}</p>
     {Number(r.available)>0&&<button disabled={busy} onClick={()=>select(r)}>Record fictional payment</button>}
     {selected===r.obligation.source_digest&&<fieldset><legend>Payment evidence</legend>
       <label>Payee <input value={entry.payee} readOnly={r.obligation.kind==='INVOICE'} onChange={e=>edit('payee',e.target.value)}/></label>
       <label>Amount <input type="number" min=".01" step=".01" max={r.available} value={entry.amount} onChange={e=>edit('amount',e.target.value)}/></label>
       <label>Settlement date <input type="date" value={entry.settlement_date} onChange={e=>edit('settlement_date',e.target.value)}/></label>
       <label>Method <select value={entry.method} onChange={e=>edit('method',e.target.value)}><option>ACH</option><option>CHECK</option></select></label>
       <label>Bank reference (TEST-STANDARD-VENDOR-) <input value={entry.bank_reference} onChange={e=>edit('bank_reference',e.target.value)}/></label>
       <label>Supporting reference (TEST-STANDARD-VENDOR-) <input value={entry.supporting_reference} onChange={e=>edit('supporting_reference',e.target.value)}/></label>
       <label><input type="checkbox" checked={confirmed} onChange={e=>setConfirmed(e.target.checked)}/> Reviewed fictional payment and payee evidence.</label>
       <button disabled={busy||!confirmed||!ready} onClick={()=>void submit({action:'prepare',expected_source_digest:r.obligation.source_digest,...entry})}>Submit for independent approval</button>
     </fieldset>}
     {r.payments.map(p=><div key={p.journal.journal_digest}><p>{p.evidence.payee}: {money(p.evidence.payment_amount)} — {p.evidence.method}, {p.evidence.settlement_date}. {p.journal.included_in_fictional_ledger?'Approved':'Awaiting independent approval'}</p>
       <p>Bank: {p.evidence.bank_reference} · Supporting evidence: {p.evidence.supporting_reference}</p>
       {p.journal.approval_available&&<button disabled={busy} onClick={()=>{setApproval(p.journal.journal_digest);setSelected('');setConfirmed(false);}}>Review payment</button>}
       {approval===p.journal.journal_digest&&<><label><input type="checkbox" checked={confirmed} onChange={e=>setConfirmed(e.target.checked)}/> Verified fictional payment and payee evidence.</label>
       <button disabled={busy||!confirmed} onClick={()=>void submit({action:'approve',expected_journal_digest:p.journal.journal_digest})}>Approve settlement</button></>}
     </div>)}
    </section>)}
 </section>;
}