import {useState} from 'react';
type API=<T>(path:string,method?:string,data?:unknown)=>Promise<T>;
type Obligation={identity_id:string;recipient_name:string;amount:string;positions:{position:string;amount:string}[]};
type Payment={settlement_date:string;method:string;bank_reference:string;supporting_reference:string};
type Row={obligation:Obligation;payment:Payment|null;journal:{journal_digest:string;status:string;approval_available:boolean}|null};
type Workspace={source:{source_digest:string;vendor_total:string;internal_payables:string;invoice_payables:string;manual_materials_payable:string}|null;rows:Row[];settled_total:string;outstanding_total:string;message?:string};
const money=(v:string)=>new Intl.NumberFormat('en-US',{style:'currency',currency:'USD'}).format(Number(v));
const today=()=>{const p=new Intl.DateTimeFormat('en-US',{timeZone:'America/New_York',year:'numeric',month:'2-digit',day:'2-digit'}).formatToParts(new Date());return ['year','month','day'].map(k=>p.find(x=>x.type===k)?.value).join('-');};
export function StandardVendorSettlement8133({api,projectId}:{api:API;projectId:string}){
 const [w,setW]=useState<Workspace|null>(null);
 const [busy,setBusy]=useState(false);
 const [error,setError]=useState('');
 const [selected,setSelected]=useState('');
 const [confirmed,setConfirmed]=useState(false);
 const [p,setP]=useState<Payment>({settlement_date:today(),method:'ACH',bank_reference:'',supporting_reference:''});
 const endpoint='standard-vendor-settlement/';
 async function load(){
  setBusy(true);setError('');setSelected('');setConfirmed(false);
  try{setW(await api<Workspace>(endpoint+'?project_id='+encodeURIComponent(projectId)));}
  catch(e){setError((e as Error).message);}finally{setBusy(false);}
 }
 async function submit(data:Record<string,unknown>){
  setBusy(true);setError('');
  try{setW(await api<Workspace>(endpoint,'POST',{project_id:projectId,reviewed:confirmed,fictional_confirmed:confirmed,...data}));setSelected('');setConfirmed(false);}
  catch(e){setError((e as Error).message);}finally{setBusy(false);}
 }
 function choose(row:Row){
  setSelected(row.obligation.identity_id);setConfirmed(false);
  setP({settlement_date:today(),method:'ACH',bank_reference:'',supporting_reference:''});
 }
 function edit(key:keyof Payment,value:string){setP(old=>({...old,[key]:value}));setConfirmed(false);}
 const isReference=(s:string)=>s.trim().toUpperCase().startsWith('TEST-STANDARD-VENDOR-');
 return <section className="management-section-6113">
  <h3>Vendor obligations</h3>
  <button disabled={busy} onClick={()=>void load()}>{w?'Refresh vendor obligations':'View vendor obligations'}</button>
  {busy&&<p>Processing…</p>}{error&&<p role="alert">{error}</p>}
  {w&&!w.source&&<p>{w.message}</p>}
  {w&&w.source&&<>
   <p>Approved vendor costs: {money(w.source.vendor_total)} · Internal vendor settlements: {money(w.settled_total)}</p>
   <div className="management-table-6113"><table><thead><tr><th>Vendor / position</th><th>Amount</th><th>Status</th></tr></thead><tbody>
     {w.rows.map(r=><tr key={r.obligation.identity_id}><td>{r.obligation.recipient_name}<br/>{r.obligation.positions.map(p=>p.position.replace(/_/g,' ')+': '+money(p.amount)).join('; ')}</td><td>{money(r.obligation.amount)}</td><td>
       {r.journal?.status==='APPROVED_FICTIONAL'?'Settled in fictional ledger':r.journal?'Awaiting independent review':'Outstanding'}
       {(!r.journal||r.journal.approval_available)&&<button className="quiet" disabled={busy} onClick={()=>choose(r)}>{r.journal?'Review settlement':'Record settlement'}</button>}
     </td></tr>)}
     <tr><td>Equipment and invoiced materials</td><td>{money(w.source.invoice_payables)}</td><td>See supplier payments below</td></tr>
     <tr><td>Manual materials</td><td>{money(w.source.manual_materials_payable)}</td><td>See materials reimbursement below</td></tr>
   </tbody></table></div>
   {w.rows.filter(r=>r.obligation.identity_id===selected).map(r=><fieldset key={selected}><legend>{r.obligation.recipient_name} — {money(r.obligation.amount)}</legend>
      <p>Record or review fictional bank evidence for the approved obligation. No funds will be transferred.</p>
      {r.payment?<><p>{r.payment.method} · {r.payment.settlement_date}</p><p>Bank: {r.payment.bank_reference}; supporting evidence: {r.payment.supporting_reference}</p></>:
        <><label>Settlement date <input type="date" value={p.settlement_date} onChange={e=>edit('settlement_date',e.target.value)}/></label>
        <label>Method <select value={p.method} onChange={e=>edit('method',e.target.value)}><option>ACH</option><option>CHECK</option></select></label>
        <label>Bank reference (TEST-STANDARD-VENDOR-) <input value={p.bank_reference} onChange={e=>edit('bank_reference',e.target.value)}/></label>
        <label>Supporting reference (TEST-STANDARD-VENDOR-) <input value={p.supporting_reference} onChange={e=>edit('supporting_reference',e.target.value)}/></label></>}
      <label><input type="checkbox" checked={confirmed} onChange={e=>setConfirmed(e.target.checked)}/> I reviewed the fictional settlement evidence.</label>
      {r.journal?<button disabled={!confirmed||busy||!r.journal.approval_available} onClick={()=>void submit({action:'approve',expected_journal_digest:r.journal!.journal_digest})}>Approve settlement</button>:
        <button disabled={!confirmed||busy||!p.settlement_date||!isReference(p.bank_reference)||!isReference(p.supporting_reference)}
          onClick={()=>void submit({action:'prepare',expected_source_digest:w.source!.source_digest,recipient_id:r.obligation.identity_id,amount:r.obligation.amount,...p})}>Submit for independent review</button>}
      <button className="quiet" disabled={busy} onClick={()=>setSelected('')}>Cancel</button>
   </fieldset>)}
  </>}
 </section>;
}