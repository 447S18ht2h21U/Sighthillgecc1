import {useState,useEffect} from 'react';
type PaymentRow={source_reference:string;source_digest:string;fictional_due_date:string;preparation_reference?:string;recipient_name:string;net_amount:string;payment_method?:string;proposed_payment_date?:string;payment_date?:string;transaction_reference?:string;bank_reference?:string;transaction_amount?:string;settled_amount?:string};
type Stage='PREPARE'|'AUTHORIZE'|'RECORD'|'CONFIRM';
type StageEvidence={content:{rows:PaymentRow[]}};
export type PaymentReview={source:{rows:PaymentRow[];net_total:string;project_id:string}|null;completed_stages:Partial<Record<Stage,StageEvidence>>;next_stage:Stage|null;next_action_available:boolean;expected_previous_digest:string|null;lifecycle_complete:boolean;confirmed_fictional_settlement_total:string|null;fictional_unremitted_deductions:string|null;fictional_recipient_balance:string|null};
export type SettlementRow={proposal:{proposal_digest:string;accounting_date:string;gross_amount:string;net_amount:string;unremitted_deductions:string;lines:{account_code:string;description:string;debit:string;credit:string}[]};journal:{journal_digest:string;status:string;approval_available:boolean;approval?:{authorization_basis?:string}|null}|null};
type Entry={source_reference:string;payment_method:string;payment_date:string;reference:string;supporting:string};
const money=(v:string)=>new Intl.NumberFormat('en-US',{style:'currency',currency:'USD'}).format(Number(v));
const today=()=>{const p=new Intl.DateTimeFormat('en-US',{timeZone:'America/New_York',year:'numeric',month:'2-digit',day:'2-digit'}).formatToParts(new Date());return ['year','month','day'].map(k=>p.find(x=>x.type===k)?.value).join('-');};
const label:Record<Stage,string>={PREPARE:'Prepare payment',AUTHORIZE:'Independently authorize payment',RECORD:'Record transaction',CONFIRM:'Independently confirm settlement'};
export function StandardPayrollSettlement8132({payment,settlements,busy,submit,directPlan=false}:{payment:PaymentReview;settlements:SettlementRow[];busy:boolean;directPlan?:boolean;submit:(action:string,digest:string,extra?:Record<string,unknown>)=>Promise<void>}){
 const [entries,setEntries]=useState<Entry[]>([]);
 const [confirmed,setConfirmed]=useState(false);
 const stage=payment.next_stage;
 const previous=stage==='RECORD'?'AUTHORIZE':stage==='CONFIRM'?'RECORD':stage==='AUTHORIZE'?'PREPARE':null;
 const rows=(previous?payment.completed_stages[previous]?.content.rows:payment.source?.rows)||[];
 useEffect(()=>{
   setEntries(rows.map(r=>({
     source_reference:r.source_reference,
     payment_method:r.payment_method||'ACH',
     payment_date:directPlan
       ? (stage==='PREPARE'?r.fictional_due_date:stage==='RECORD'?r.proposed_payment_date:r.payment_date)||today()
       : today(),
     reference:directPlan&&stage==='PREPARE'
       ? r.preparation_reference||('TEST-PAYROLL-'+payment.source?.project_id+'-'+r.source_digest).toUpperCase()
       : directPlan&&stage==='CONFIRM'?(r.transaction_reference||''):'',
     supporting:'',
   })));
   setConfirmed(false);
 },[payment.expected_previous_digest,stage]);
 function update(i:number,key:keyof Entry,value:string){setEntries(old=>old.map((e,j)=>i===j?{...e,[key]:value}:e));setConfirmed(false);}
 function run(){
   if(!stage||!payment.expected_previous_digest)return;
   const payload=stage==='AUTHORIZE'?[]:entries.map((e,i)=>{
     const r=rows[i];
     if(stage==='PREPARE')return {source_reference:e.source_reference,payment_method:e.payment_method,proposed_payment_date:e.payment_date,preparation_reference:e.reference};
     if(stage==='RECORD')return {source_reference:e.source_reference,amount:r.net_amount,payment_method:r.payment_method,payment_date:e.payment_date,transaction_reference:e.reference,supporting_reference:e.supporting.trim()};
     return {source_reference:e.source_reference,amount:r.net_amount,settlement_date:e.payment_date,bank_reference:e.reference,supporting_reference:e.supporting.trim()};
   });
   void submit('payment',payment.expected_previous_digest,{stage,entries:payload});
 }
 const ready=stage==='AUTHORIZE'||(entries.length===rows.length&&entries.length>0&&entries.every(e=>e.payment_date&&e.reference.startsWith('TEST-PAYROLL-')&&(stage==='PREPARE'||(directPlan&&!e.supporting.trim())||e.supporting.startsWith('TEST-PAYROLL-'))));
 const invalid=entries.findIndex(e=>!e.payment_date||
   !e.reference.startsWith('TEST-PAYROLL-')||
   (stage!=='PREPARE'&&(!directPlan||e.supporting.trim())&&!e.supporting.startsWith('TEST-PAYROLL-')));
 return <section className="management-section-6113">
   <h3>Fictional payroll payment and settlement</h3>
   {payment.source&&<p>Net payment: {money(payment.source.net_total)}. Unremitted deductions: {money(payment.fictional_unremitted_deductions||'0.00')}.</p>}
   {payment.source&&payment.source.rows.length===0&&<p>No cash payment is required. Review the noncash settlement journal below.</p>}
   {stage&&rows.length>0&&<><h4>{label[stage]}</h4>
    {rows.map((r,i)=><fieldset key={r.source_reference}><legend>{r.recipient_name} — {money(r.net_amount)}</legend>
      {r.payment_method&&<p>Method: {r.payment_method}; proposed date: {r.proposed_payment_date}</p>}
      {r.transaction_reference&&<p>Transaction evidence: {r.transaction_reference}; date: {r.payment_date}</p>}
      {stage!=='AUTHORIZE'&&payment.next_action_available&&entries[i]&&<>
       {stage==='PREPARE'&&(!directPlan||!r.preparation_reference)&&<label>Method <select value={entries[i].payment_method} onChange={e=>update(i,'payment_method',e.target.value)}><option>ACH</option><option>CHECK</option></select></label>}
       {directPlan&&stage==='PREPARE'?<>
         <p><strong>Approved payment date:</strong> {entries[i].payment_date}</p>
         <p>Payroll reference generated automatically.</p>
       </>:<>
         <label>{stage==='PREPARE'?'Proposed payment':stage==='RECORD'?'Actual payment':'Actual settlement'} date <input type="date" value={entries[i].payment_date} onChange={e=>update(i,'payment_date',e.target.value)}/></label>
         <label>{stage==='CONFIRM'?'Bank reference — verify or replace':stage==='RECORD'?'Transaction reference':'Evidence reference'} (TEST-PAYROLL-) <input value={entries[i].reference} onChange={e=>update(i,'reference',e.target.value)}/></label>
       </>}
       {stage!=='PREPARE'&&<label>{directPlan?'Additional supporting reference (optional; TEST-PAYROLL-)':'Supporting reference (TEST-PAYROLL-)'} <input value={entries[i].supporting} onChange={e=>update(i,'supporting',e.target.value)}/></label>}
      </>}
      {stage==='AUTHORIZE'&&<details><summary>Audit reference</summary><p style={{overflowWrap:'anywhere'}}>{r.preparation_reference}</p></details>}
    </fieldset>)}
    {!payment.next_action_available&&<p>Awaiting the other executive.</p>}
   </>}
   {payment.lifecycle_complete&&<p>Confirmed fictional settlement: {money(payment.confirmed_fictional_settlement_total||'0.00')}.</p>}
   {(Boolean(payment.next_action_available)||settlements.some(r=>!r.journal||r.journal.approval_available))&&
      <label><input type="checkbox" checked={confirmed} onChange={e=>setConfirmed(e.target.checked)}/> I reviewed the fictional payment or settlement evidence.</label>}
   {stage&&payment.next_action_available&&stage==='CONFIRM'&&directPlan&&
    <p>Verify each recorded transaction against the bank evidence. Retain its reference if it matches, or enter the actual bank reference.</p>}
   {stage&&payment.next_action_available&&!busy&&!ready&&invalid>=0&&
    <p role="status">{rows[invalid]?.recipient_name}: enter the required date and reference beginning with TEST-PAYROLL-. Additional supporting evidence is optional on the new payroll workflow.</p>}
   {stage&&payment.next_action_available&&<button disabled={busy||!confirmed||!ready} onClick={run}>{label[stage]}</button>}
   {settlements.map(({proposal:p,journal:j})=><section key={p.proposal_digest}><h4>Settlement journal — {p.accounting_date}</h4>
      <p>Gross {money(p.gross_amount)} · Cash {money(p.net_amount)} · Deductions payable {money(p.unremitted_deductions)}</p>
      <div className="management-table-6113"><table><thead><tr><th>Account</th><th>Description</th><th>Debit</th><th>Credit</th></tr></thead><tbody>{p.lines.map((l,i)=><tr key={i}><td>{l.account_code}</td><td>{l.description}</td><td>{money(l.debit)}</td><td>{money(l.credit)}</td></tr>)}</tbody></table></div>
      {!j?<button disabled={busy||!confirmed} onClick={()=>void submit('prepare_settlement',p.proposal_digest)}>Prepare settlement journal</button>:
       j.approval_available?<button disabled={busy||!confirmed} onClick={()=>void submit('approve_settlement',j.journal_digest,{proposal_digest:p.proposal_digest})}>Approve settlement journal</button>:
       <p>{j.status==='APPROVED_FICTIONAL'?(j.approval?.authorization_basis==='INHERITED_INDEPENDENT_BANK_CONFIRMATION'?'Automatically posted from independently confirmed bank settlement. No additional approval required.':'Approved in fictional ledger'):'Awaiting independent approval'}</p>}
   </section>)}
 </section>;
}