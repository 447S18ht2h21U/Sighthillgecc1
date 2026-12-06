import {useState} from 'react';
import {FictionalPaymentException5928}
  from './FictionalPaymentException5928';

type API=<T>(
  path:string,
  method?:string,
  data?:unknown,
)=>Promise<T>;

export function HistoricalPaymentException7083({
  api,actorRole,
}:{
  api:API;
  actorRole:string;
}){
  const [open,setOpen]=useState(false);

  if(actorRole!=='CEO')return null;

  return <section
    aria-label="Historical payment exception acceptance" className="historical-payment-review-7113"
    style={{marginTop:8}}>

    <button type="button"
      className="quiet historical-payment-link-7113"
      aria-expanded={open}
      onClick={()=>setOpen(value=>!value)}>
      {open
        ?'Close historical payment exception'
        :'Historical payment exception review'}
    </button>

    {open&&<div style={{
      marginTop:12,
      padding:14,
      border:'1px solid var(--veridian-silver)',
      borderRadius:8,
      background:'#FFFFFF',
    }}>
      <p>
        This earlier acceptance exercise is restricted to
        its designated fictional project and approved
        acceptance environment. It is not the company-wide
        payment exception worklist.
      </p>

      <FictionalPaymentException5928
        api={api}
        actorRole={actorRole}
      />
    </div>}
  </section>;
}