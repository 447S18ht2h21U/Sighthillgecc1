import {useEffect,useState} from 'react';

export type Reconciliation8080={
  integrated_source_digest:string;
  amounts:Record<string,string>;
  missing_categories:string[];
  remaining_expenses_reconciled:boolean;
  remaining_expense_total:string;
  source_rows:Array<{
    source_record_id:string;
    category:string;
    vendor:string;
    reference:string;
    amount:string;
  }>;
  zero_expense_confirmations?:Array<{
    category:string;
    superseded_by_positive_expense:boolean;
  }>;
};

type Props={
  reconciliation:Reconciliation8080;
  labels:Record<string,string>;
  busy:boolean;
  onAction:(payload:Record<string,unknown>)=>Promise<boolean>;
};

const money=(value:string)=>
  Number(value).toLocaleString('en-US',{
    style:'currency',currency:'USD',
  });

export function RemainingExpenseReconciliation8080({
  reconciliation,labels,busy,onAction,
}:Props){

  const [zero,setZero]=useState<string[]>([]);
  const [zeroConfirmed,setZeroConfirmed]=useState(false);
  const [category,setCategory]=useState('');
  const [vendor,setVendor]=useState('');
  const [reference,setReference]=useState('');
  const [amount,setAmount]=useState('');
  const [document,setDocument]=useState<File|null>(null);
  const [fileRevision,setFileRevision]=useState(0);
  const [examined,setExamined]=useState(false);
  const [applicable,setApplicable]=useState(false);
  const [noOverlap,setNoOverlap]=useState(false);
  const [fictional,setFictional]=useState(false);
  const [localError,setLocalError]=useState('');
  const [reading,setReading]=useState(false);

  const missing=reconciliation.missing_categories;
  const categories=Object.keys(reconciliation.amounts);
  const label=(key:string)=>labels[key]||
    key.replace(/_/g,' ');

  const selected=zero.filter(key=>missing.includes(key));

  const disabled=busy||reading;

  useEffect(()=>{
    setZero([]);
    setZeroConfirmed(false);
    setExamined(false);
    setApplicable(false);
    setNoOverlap(false);
    setFictional(false);
  },[reconciliation.integrated_source_digest]);

  function resetConfirmations(){
    setExamined(false);
    setApplicable(false);
    setNoOverlap(false);
    setFictional(false);
  }

  async function confirmZero(){

    if(disabled||!selected.length||!zeroConfirmed)return;

    setLocalError('');

    const accepted=await onAction({
      action:'confirm_zero_expenses',
      integrated_source_digest:
        reconciliation.integrated_source_digest,
      categories:selected,
      zero_expense_confirmed:true,
      fictional_confirmed:true,
    });

    if(accepted){
      setZero([]);
      setZeroConfirmed(false);
    }
  }

  const validAmount=
    /^[0-9]{1,10}(\\.[0-9]{1,2})?$/.test(amount)&&
    Number(amount)>0;

  const ready=
    categories.includes(category)&&
    vendor.trim().length>0&&
    reference.trim().length>0&&
    validAmount&&document!==null&&
    examined&&applicable&&noOverlap&&fictional;

  async function reconcile(){

    if(disabled||!ready||!document)return;

    setLocalError('');
    setReading(true);

    try{

      if(document.size>5*1024*1024){
        throw new Error('Supporting PDF must not exceed 5 MB.');
      }

      const bytes=new Uint8Array(
        await document.arrayBuffer()
      );

      const chunks:string[]=[];

      for(let offset=0;offset<bytes.length;offset+=8192){
        chunks.push(String.fromCharCode(
          ...bytes.subarray(offset,offset+8192)
        ));
      }

      const accepted=await onAction({
        action:'reconcile_expense',
        integrated_source_digest:
          reconciliation.integrated_source_digest,
        category,
        vendor:vendor.trim().replace(/\\s+/g,' '),
        reference:reference.trim().replace(/\\s+/g,' '),
        amount,
        document_base64:btoa(chunks.join('')),
        document_examined:examined,
        project_expense_confirmed:applicable,
        no_overlap_confirmed:noOverlap,
        fictional_confirmed:fictional,
      });

      if(accepted){
        setVendor('');
        setReference('');
        setAmount('');
        setDocument(null);
        setFileRevision(value=>value+1);
        resetConfirmations();
      }

    }catch(reason){
      setLocalError((reason as Error).message);
    }finally{
      setReading(false);
    }
  }

  return <section style={{margin:'16px 0'}}>

    <h3>Additional project expenses</h3>

    <p>Record only expenses not already included in
      verified distributor invoices or approved compensation.</p>

    <table style={{width:'100%'}}>
      <thead>
        <tr>
          <th>Expense category</th>
          <th>Additional amount</th>
          <th>Status</th>
        </tr>
      </thead>
      <tbody>
        {categories.map(key=><tr key={key}>
          <td>{label(key)}</td>
          <td>{missing.includes(key)
            ?'Not confirmed'
            :money(reconciliation.amounts[key])}</td>
          <td>{missing.includes(key)
            ?'Action Required'
            :Number(reconciliation.amounts[key])===0
              ?'No additional expense confirmed'
              :'Supporting expenses recorded'}</td>
        </tr>)}
      </tbody>
    </table>

    <p>Reconciled additional expenses: <strong>
      {money(reconciliation.remaining_expense_total)}
    </strong></p>

    {missing.length>0&&<fieldset disabled={disabled}>

      <legend>Confirm no additional expense</legend>

      {missing.map(key=><label key={key}
        style={{display:'flex',gap:10,margin:'8px 0'}}>
        <input type="checkbox"
          checked={zero.includes(key)}
          onChange={event=>{
            setZero(previous=>event.target.checked
              ?[...previous,key]
              :previous.filter(item=>item!==key));
            setZeroConfirmed(false);
          }}/>
        <span>{label(key)}</span>
      </label>)}

      <label style={{display:'flex',gap:10}}>
        <input type="checkbox"
          checked={zeroConfirmed}
          onChange={event=>setZeroConfirmed(
            event.target.checked
          )}/>
        <span>I reviewed the selected categories and confirm
          that no additional expense applies in this fictional exercise.</span>
      </label>

      <button type="button"
        disabled={!selected.length||!zeroConfirmed}
        onClick={()=>void confirmZero()}>
        Confirm selected zero expenses
      </button>

    </fieldset>}

    <fieldset disabled={disabled}>

      <legend>Record a supporting expense</legend>

      <label>Expense category
        <select value={category}
          onChange={event=>{
            setCategory(event.target.value);
            resetConfirmations();
          }}>
          <option value="">Select category</option>
          {categories.map(key=>
            <option key={key} value={key}>
              {label(key)}
            </option>
          )}
        </select>
      </label>

      <label>Vendor or payee
        <input value={vendor} maxLength={160}
          onChange={event=>{
            setVendor(event.target.value);
            resetConfirmations();
          }}/>
      </label>

      <label>Supporting document reference
        <input value={reference} maxLength={160}
          onChange={event=>{
            setReference(event.target.value);
            resetConfirmations();
          }}/>
      </label>

      <label>Additional amount ($)
        <input type="text" inputMode="decimal"
          value={amount}
          onChange={event=>{
            setAmount(event.target.value);
            resetConfirmations();
          }}/>
      </label>

      <label>Supporting PDF
        <input key={fileRevision} type="file"
          accept="application/pdf,.pdf"
          onChange={event=>{
            setDocument(event.target.files?.[0]||null);
            resetConfirmations();
          }}/>
      </label>

      <label style={{display:'flex',gap:10}}>
        <input type="checkbox" checked={examined}
          onChange={event=>setExamined(event.target.checked)}/>
        <span>I examined the supporting document.</span>
      </label>

      <label style={{display:'flex',gap:10}}>
        <input type="checkbox" checked={applicable}
          onChange={event=>setApplicable(event.target.checked)}/>
        <span>This expense belongs to this project.</span>
      </label>

      <label style={{display:'flex',gap:10}}>
        <input type="checkbox" checked={noOverlap}
          onChange={event=>setNoOverlap(event.target.checked)}/>
        <span>This expense is not already included elsewhere.</span>
      </label>

      <label style={{display:'flex',gap:10}}>
        <input type="checkbox" checked={fictional}
          onChange={event=>setFictional(event.target.checked)}/>
        <span>This is a fictional acceptance expense.</span>
      </label>

      <button type="button"
        disabled={!ready||disabled}
        onClick={()=>void reconcile()}>
        Record supporting expense
      </button>

    </fieldset>

    {reconciliation.source_rows.length>0&&<>

      <h4>Recorded supporting expenses</h4>

      <table style={{width:'100%'}}>
        <thead>
          <tr>
            <th>Expense</th>
            <th>Payee</th>
            <th>Reference</th>
            <th>Amount</th>
          </tr>
        </thead>
        <tbody>
          {reconciliation.source_rows.map(row=>
            <tr key={row.source_record_id}>
              <td>{label(row.category)}</td>
              <td>{row.vendor}</td>
              <td>{row.reference}</td>
              <td>{money(row.amount)}</td>
            </tr>
          )}
        </tbody>
      </table>

    </>}

    {reconciliation.remaining_expenses_reconciled&&
      <p role="status">All additional expense categories
        have been reconciled.</p>
    }

    {localError&&<p role="alert" className="error">
      {localError}
    </p>}

  </section>;
}
