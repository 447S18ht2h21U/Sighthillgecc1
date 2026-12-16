import {useState} from 'react';
type API=<T>(path:string,method?:string,data?:unknown)=>Promise<T>;
type Recipient={identity_id:string;identity_type:string;recipient_name:string;recipient_number:string};
type Row={category:string;amount:string;invoice_required:boolean};
type Evidence={category:string;payee:string;invoice_number?:string;supporting_reference:string};
type Journal={journal_digest:string;approval_available:boolean;included_in_fictional_ledger:boolean};
type Workspace={source:{source_digest:string;week_start:string;accounting_date:string;policy_version:number;rows:Row[];total:string};recipients:Recipient[];journal:Journal|null;evidence:Evidence[]|null;payments:{category:string;amount:string;journal:Journal|null;evidence:{bank_reference:string;supporting_reference:string;accounting_date:string;method:string}|null}[]};
type Entry={category:string;identity_id:string;identity_type:string;invoice_number:string;supporting_reference:string};
const money=(v:string)=>new Intl.NumberFormat('en-US',{style:'currency',currency:'USD'}).format(Number(v));
const today=()=>{const p=new Intl.DateTimeFormat('en-US',{timeZone:'America/New_York',year:'numeric',month:'2-digit',day:'2-digit'}).formatToParts(new Date());return ['year','month','day'].map(k=>p.find(x=>x.type===k)?.value).join('-');};
const label=(s:string)=>s.replace(/_/g,' ').replace(/^./,c=>c.toUpperCase());
export function WeeklyOverhead8135({api,onBack}:{api:API;onBack:()=>void}){
 const [day,setDay]=useState(today()),[w,setW]=useState<Workspace|null>(null),[entries,setEntries]=useState<Entry[]>([]);
 const [busy,setBusy]=useState(false),[error,setError]=useState(''),[confirmed,setConfirmed]=useState(false);
 const [selected,setSelected]=useState(''),[approval,setApproval]=useState('');
 const [pay,setPay]=useState({method:'ACH',settlement_date:today(),bank_reference:'',supporting_reference:''});
 const endpoint='weekly-overhead/';
 function adopt(r:Workspace){setW(r);setConfirmed(false);setSelected('');setApproval('');
   setEntries(r.source.rows.map(x=>({category:x.category,identity_id:'',identity_type:'',invoice_number:'',supporting_reference:''})));
 }
 async function load(){setBusy(true);setError('');setW(null);
  try{adopt(await api<Workspace>(endpoint+'?expense_date='+encodeURIComponent(day)));}catch(e){setError((e as Error).message);}finally{setBusy(false);}}
 async function submit(data:Record<string,unknown>){setBusy(true);setError('');
  try{adopt(await api<Workspace>(endpoint,'POST',{expense_date:day,reviewed:confirmed,fictional_confirmed:confirmed,...data}));}catch(e){setError((e as Error).message);}finally{setBusy(false);}}
 function edit(i:number,key:keyof Entry,value:string){setEntries(old=>old.map((r,j)=>i===j?{...r,[key]:value}:r));setConfirmed(false);}
 function choose(i:number,v:string){const r=w?.recipients.find(x=>x.identity_type+':'+x.identity_id===v);setEntries(old=>old.map((e,j)=>j===i?{...e,identity_id:r?.identity_id||'',identity_type:r?.identity_type||''}:e));setConfirmed(false);}
 function paymentEdit(key:keyof typeof pay,value:string){setPay(old=>({...old,[key]:value}));setConfirmed(false);}
 const ref=(s:string)=>s.trim().toUpperCase().startsWith('TEST-STANDARD-VENDOR-');
 const ready=!!w&&entries.length===w.source.rows.length&&entries.every((e,i)=>ref(e.supporting_reference)&&(w.source.rows[i].invoice_required?e.invoice_number.trim():e.identity_id));
 return <section className="management-section-6113">
   <button className="quiet" onClick={onBack} disabled={busy}>Back to Corporate Accounting</button>
   <h2>Weekly corporate expenses</h2><p>Separate from project expenses. One accrual per Monday-start service week, using the approved policy effective on the selected expense date.</p>
   <label>Expense date <input type="date" max={today()} value={day} disabled={busy} onChange={e=>{setDay(e.target.value);setW(null);setConfirmed(false);}}/></label>
   <button disabled={busy||!day} onClick={()=>void load()}>View week</button>
   {busy&&<p>Processing…</p>}{error&&<p role="alert">{error}</p>}
   {w&&<><h3>Week of {w.source.week_start} · Expense Version {w.source.policy_version}</h3><p>Total corporate expense: {money(w.source.total)}</p>
     {w.source.rows.map((r,i)=><fieldset key={r.category}><legend>{label(r.category)} — {money(r.amount)}</legend>
       {w.journal?<><p>Payee: {w.evidence?.find(e=>e.category===r.category)?.payee}</p><p>{w.evidence?.find(e=>e.category===r.category)?.invoice_number} {w.evidence?.find(e=>e.category===r.category)?.supporting_reference}</p></>:
       entries[i]&&<>{r.invoice_required?<><p>Vendor: VERIDIAN (c/o Doug Sansom)</p><label>Invoice number <input value={entries[i].invoice_number} onChange={e=>edit(i,'invoice_number',e.target.value)}/></label></>:
       <label>Approved recipient <select value={entries[i].identity_type+':'+entries[i].identity_id} onChange={e=>choose(i,e.target.value)}><option value=":">Choose recipient</option>{w.recipients.map(r=><option key={r.identity_type+':'+r.identity_id} value={r.identity_type+':'+r.identity_id}>{r.recipient_name} ({r.recipient_number})</option>)}</select></label>}
       <label>Supporting reference (TEST-STANDARD-VENDOR-) <input value={entries[i].supporting_reference} onChange={e=>edit(i,'supporting_reference',e.target.value)}/></label></>}
      </fieldset>)}
      {!w.journal&&<><label><input type="checkbox" checked={confirmed} onChange={e=>setConfirmed(e.target.checked)}/> I reviewed the fictional weekly service and invoice evidence.</label>
      <button disabled={busy||!confirmed||!ready} onClick={()=>void submit({action:'prepare_accrual',expected_source_digest:w.source.source_digest,entries})}>Submit weekly expenses</button></>}
      {w.journal&&<p>{w.journal.included_in_fictional_ledger?'Weekly accrual approved in fictional ledger':'Awaiting independent approval'}</p>}
      {w.journal?.approval_available&&<><label><input type="checkbox" checked={confirmed} onChange={e=>setConfirmed(e.target.checked)}/> I independently reviewed the evidence.</label>
      <button disabled={busy||!confirmed} onClick={()=>void submit({action:'approve',expected_journal_digest:w.journal!.journal_digest})}>Approve weekly expenses</button></>}
      {w.journal?.included_in_fictional_ledger&&w.payments.map(r=><section key={r.category}><h4>{label(r.category)} — {money(r.amount)}</h4>
      {!r.journal?<><button disabled={busy} onClick={()=>{setSelected(r.category);setApproval('');setConfirmed(false);setPay({method:'ACH',settlement_date:today(),bank_reference:'',supporting_reference:''});}}>Record fictional settlement</button>
      {selected===r.category&&<fieldset><label>Settlement date <input type="date" value={pay.settlement_date} onChange={e=>paymentEdit('settlement_date',e.target.value)}/></label>
      <label>Method <select value={pay.method} onChange={e=>paymentEdit('method',e.target.value)}><option>ACH</option><option>CHECK</option></select></label>
      <label>Bank reference <input value={pay.bank_reference} onChange={e=>paymentEdit('bank_reference',e.target.value)}/></label>
      <label>Supporting reference <input value={pay.supporting_reference} onChange={e=>paymentEdit('supporting_reference',e.target.value)}/></label>
      <label><input type="checkbox" checked={confirmed} onChange={e=>setConfirmed(e.target.checked)}/> Reviewed fictional bank evidence (TEST-STANDARD-VENDOR-).</label>
      <button disabled={busy||!confirmed||!pay.settlement_date||!ref(pay.bank_reference)||!ref(pay.supporting_reference)} onClick={()=>void submit({action:'prepare_payment',category:r.category,expected_accrual_digest:w.journal!.journal_digest,...pay})}>Submit settlement</button></fieldset>}</>:
      <><p>{r.journal.included_in_fictional_ledger?'Settled in fictional ledger':'Awaiting independent approval'} · {r.evidence?.accounting_date} · {r.evidence?.bank_reference} · {r.evidence?.supporting_reference}</p>
      {r.journal.approval_available&&<button disabled={busy} onClick={()=>{setApproval(r.journal!.journal_digest);setSelected('');setConfirmed(false);}}>Review settlement</button>}
      {approval===r.journal.journal_digest&&<><label><input type="checkbox" checked={confirmed} onChange={e=>setConfirmed(e.target.checked)}/> Verified fictional settlement evidence.</label>
      <button disabled={busy||!confirmed} onClick={()=>void submit({action:'approve',expected_journal_digest:r.journal!.journal_digest})}>Approve settlement</button></>}</>}
      </section>)}
    </>}
 </section>;
}