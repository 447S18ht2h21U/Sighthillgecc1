import {useEffect,useRef,useState} from 'react';

type API = <T>(
  path:string,
  method?:string,
  data?:unknown
)=>Promise<T>;

type DocumentItem = {
  document_id:string;
  kind:string;
  label:string;
  pdf_sha256:string;
};

type Review = {
  project_id:string;
  project_code:string;
  customer_name:string;
  installation_address:string;
  msr_version:number;
  state:string;
  documents:DocumentItem[];
  package_id:string|null;
  package_digest:string|null;
  sales_manager?:string;
};

type Inventory = {
  action_required:Review[];
  unavailable_count:number;
};

const base='commercial-management/';

function managerPath(id:string){
  return `${base}projects/${id}/`;
}

function executivePath(id:string){
  return `${base}executive/${id}/`;
}

function message(error:unknown){
  if(error instanceof Error){
    return error.message;
  }
  return 'The requested commercial action could not be completed.';
}

function Identity({item}:{item:Review}){
  return <div>
    <h3>{item.customer_name||'Customer name unavailable'}</h3>
    <p>{item.installation_address}</p>
    <p className="muted">
      Project {item.project_code} | MSR version {item.msr_version}
    </p>
  </div>;
}

function ReviewPanel({
  api,
  initial,
  executive,
  onBack,
}:{
  api:API;
  initial:Review;
  executive:boolean;
  onBack:()=>void;
}){
  const [item,setItem]=useState(initial);
  const [opened,setOpened]=useState<string[]>([]);
  const [reviewed,setReviewed]=useState(false);
  const [busy,setBusy]=useState(false);
  const [error,setError]=useState('');
  const inFlight=useRef(false);

  const pendingReview=executive
    ?item.state==='AWAITING_COMPTROLLER'
    :item.state==='READY_FOR_DOCUMENT_REVIEW';

  const completeInventory=
    item.documents.length === ((item as { conditional_package?: boolean }).conditional_package ? 4 : 3)&&
    new Set(item.documents.map(doc=>doc.document_id)).size === item.documents.length&&
    ((item as { conditional_package?: boolean }).conditional_package
      ? ['SCOPE_OF_WORK','INVOICE','CONTRACT','EXPEDITED_SERVICE']
      : ['SCOPE_OF_WORK','INVOICE','CONTRACT']).every(
      kind=>item.documents.some(doc=>doc.kind===kind)
    );

  const allOpened=completeInventory&&
    item.documents.every(doc=>opened.includes(doc.document_id));

  async function perform(action:'PREPARE'|'SUBMIT'|'APPROVE'|'RETRY_AUTOMATIC_PREPARATION'){
    if(inFlight.current)return;
    if(action==='APPROVE'&&(!completeInventory||!allOpened||!reviewed))return;

    inFlight.current=true;
    setBusy(true);
    setError('');

    try{
      let result:Review;

      if(action==='APPROVE'){
        if(!item.package_id||!item.package_digest){
          throw new Error('The current review package is unavailable.');
        }

        result=await api<Review>(
          executivePath(item.package_id),
          'POST',
          {
            package_digest:item.package_digest,
            documents_reviewed:true,
          }
        );
      }else{
        result=await api<Review>(
          managerPath(item.project_id),
          'POST',
          action==='RETRY_AUTOMATIC_PREPARATION'
            ?{action:'RETRY_AUTOMATIC_PREPARATION'}
            :action==='PREPARE'
            ?{action:'PREPARE'}
            :{
              action:'SUBMIT',
              document_ids:item.documents.map(doc=>doc.document_id),
              documents_reviewed:true,
            }
        );
      }

      setItem(result);
      setOpened([]);
      setReviewed(false);

    }catch(failure){
      setError(message(failure));
    }finally{
      inFlight.current=false;
      setBusy(false);
    }
  }

  return <section
      className="veridian-commercial-review-7538"
      aria-label="Commercial document review">
    <button type="button" className="quiet"
      disabled={busy} onClick={onBack}>
      Return to Home
    </button>

    <Identity item={item}/>

    <h2>{executive
      ?'Independent Commercial Document Review'
      :'Document Preparation'}</h2>

    {error&&<div role="alert"
      className="veridian-notification--action-required">
      <strong>Action Required</strong>
      <p>{error}</p>
    </div>}

    {item.state==='AUTOMATIC_PREPARATION_REQUIRED'&&!executive&&
      <section className="veridian-notification--action-required">
        <h3>Automatic document preparation required</h3>
        <p>
          The MSR is approved. Complete automatic preparation
          and transfer the documents for independent CEO or
          Comptroller approval.
        </p>
        <button type="button" disabled={busy}
          onClick={()=>void perform('RETRY_AUTOMATIC_PREPARATION')}>
          {busy?'Preparing Documents...':'Retry Automatic Preparation'}
        </button>
      </section>}

    {item.state==='PREPARE_DOCUMENTS'&&!executive&&
      <section className="veridian-notification--action-required">
        <h3>Prepare customer documents</h3>
        <p>
          The Master Sales Record is approved.
          Prepare and review the Project Scope of Work,
          Invoice and Agreement, plus the Request for Expedited Service when required.
        </p>
        <button type="button" disabled={busy}
          onClick={()=>void perform('PREPARE')}>
          {busy?'Preparing Documents...':'Prepare Documents'}
        </button>
      </section>}

    {item.documents.map(doc=>
      <article key={doc.document_id}
        className="sales-recent-project-5960b">
        <div>
          <h3>{doc.label}</h3>
          <p>{opened.includes(doc.document_id)
            ?'Opened for review'
            :'Review the prepared document'}</p>
        </div>

        <a
          className="native-pdf-link veridian-review-link-7538"
          href={`/api/${managerPath(item.project_id)}documents/${doc.document_id}/`}
          target="_blank"
          rel="noopener noreferrer"
          onClick={()=>setOpened(previous=>
            previous.includes(doc.document_id)
              ?previous
              :[...previous,doc.document_id]
          )}>
          Review PDF
        </a>
      </article>
    )}

    {pendingReview&&
      <section className="veridian-notification--action-required">
        <h3>{executive
          ?'Confirm independent review'
          :'Confirm document review'}</h3>

        {executive&&item.sales_manager&&
          <p>MSR approved by Sales Manager: {item.sales_manager}</p>}

        <p>
          Open and review each commercial document listed above
          before confirming your review. Documents may be downloaded
          from the PDF viewer. Do not confirm until your review is complete.
        </p>

        {!allOpened&&<p role="status">
          Open all required documents before confirming.
        </p>}

        <label className="veridian-review-confirmation-7538">
          <input type="checkbox"
            checked={reviewed}
            disabled={busy||!completeInventory||!allOpened}
            onChange={event=>setReviewed(event.target.checked)}/>
          <span>
            {executive
              ?'I have reviewed all required commercial documents and authorize release for customer signing.'
              :'I have reviewed all required documents and confirm that they accurately reflect the approved Master Sales Record.'}
          </span>
        </label>

        <button type="button"
          disabled={busy||!completeInventory||!allOpened||!reviewed}
          onClick={()=>void perform(
            executive?'APPROVE':'SUBMIT'
          )}>
          {executive
            ?'Approve Commercial Documents'
            :'Submit for Independent Executive Approval'}
        </button>

        <p className="muted">
          {executive
            ?'Approval permits the assigned Sales Associate to proceed with customer document signing.'
            :'The CEO or Comptroller must independently approve these documents before customer signing.'}
        </p>
      </section>}

    {!executive&&item.state==='AWAITING_COMPTROLLER'&&
      <section className="veridian-notification--awaiting-others">
        <h3>Awaiting Others</h3>
        <p>
          The commercial documents are available for independent review.
          Either the CEO or Comptroller may complete the next approval.
        </p>
      </section>}

    {item.state==='INDEPENDENTLY_APPROVED'&&
      <section className="veridian-notification--completed">
        <h3>Commercial Documents Approved</h3>
        <p>
          The assigned Sales Associate can now proceed
          with customer document signing.
        </p>
      </section>}

    {item.state==='REQUIRES_RECONCILIATION'&&
      <div role="alert" className="veridian-notification--action-required">
        <strong>Commercial review requires reconciliation.</strong>
        <p>Do not send or sign documents until this is resolved.</p>
      </div>}

    <p className="muted">
      Development exercise. No actual customer email will be sent.
    </p>
  </section>;
}

export function CommercialManagement7532({
  api,
  actorId,
  executive=false,
  revision=0,
}:{
  api:API;
  actorId?:string;
  executive?:boolean;
  revision?:number;
}){
  const [items,setItems]=useState<Review[]>([]);
  const [selected,setSelected]=useState<Review|null>(null);
  const [loading,setLoading]=useState(true);
  const [error,setError]=useState('');
  const [refresh,setRefresh]=useState(0);
  const [unavailable,setUnavailable]=useState(0);

  useEffect(()=>{
    let active=true;

    setLoading(true);
    setError('');
    setUnavailable(0);
    setItems([]);

    async function load(){
      try{
        if(executive){
          const result=await api<Inventory>(`${base}executive/`);

          if(active){
            setItems(result.action_required);
            setUnavailable(result.unavailable_count);
          }
          return;
        }

        const result=await api<Inventory>(`${base}manager/`);

        if(active){
          setItems(result.action_required);
          setUnavailable(result.unavailable_count);
        }

      }catch(failure){
        if(active)setError(message(failure));
      }finally{
        if(active)setLoading(false);
      }
    }

    void load();

    return()=>{active=false;};
  },[api,actorId,executive,revision,refresh]);

  if(selected){
    return <ReviewPanel
      key={selected.project_id}
      api={api}
      initial={selected}
      executive={executive}
      onBack={()=>{
        setSelected(null);
        setRefresh(value=>value+1);
      }}/>;
  }

  const actions=items.filter(item=>
    executive
      ?item.state==='AWAITING_COMPTROLLER'
      :['PREPARE_DOCUMENTS','READY_FOR_DOCUMENT_REVIEW','AUTOMATIC_PREPARATION_REQUIRED']
        .includes(item.state)
  );

  const waiting=items.filter(
    item=>item.state==='AWAITING_COMPTROLLER'
  );

  return <section
      className="veridian-commercial-review-7538"
      aria-label="Commercial document responsibilities">
    <h3>{executive
      ?'Commercial Documents Awaiting Approval'
      :'Document Preparation'}</h3>

    <button type="button" className="quiet"
      disabled={loading}
      onClick={()=>setRefresh(value=>value+1)}>
      Refresh Document Responsibilities
    </button>

    {loading&&<p role="status">Checking document responsibilities...</p>}

    {error&&<p role="alert" className="error">{error}</p>}

    {unavailable>0&&
      <div role="alert" className="veridian-notification--action-required">
        <strong>Some document responsibilities could not be checked.</strong>
        <p>{unavailable} project or package records require reconciliation.</p>
      </div>}

    {!loading&&!error&&actions.length===0&&
      <p>No current commercial document actions.</p>}

    {actions.map(item=>
      <article key={item.project_id}
        className="sales-recent-project-5960b">
        <Identity item={item}/>
        <button type="button" onClick={()=>setSelected(item)}>
          {executive
            ?'Review Commercial Documents'
            :item.state==='AUTOMATIC_PREPARATION_REQUIRED'
              ?'Complete Automatic Preparation'
              :item.state==='PREPARE_DOCUMENTS'
                ?'Prepare Documents'
                :'Review Prepared Documents'}
        </button>
      </article>
    )}

    {!executive&&waiting.length>0&&
      <section className="veridian-notification--awaiting-others">
        <h3>Awaiting Others</h3>
        {waiting.map(item=>
          <article key={item.project_id}
            className="sales-recent-project-5960b">
            <div>
              <Identity item={item}/>
              <p>Awaiting independent CEO or Comptroller approval.</p>
            </div>
            <button type="button" className="quiet"
              onClick={()=>setSelected(item)}>
              View Submitted Documents
            </button>
          </article>
        )}
      </section>}

    {!executive&&items.filter(
      item=>item.state==='INDEPENDENTLY_APPROVED'
    ).length>0&&
      <details className="veridian-notification--completed">
        <summary>Approved Commercial Documents</summary>
        {items.filter(
          item=>item.state==='INDEPENDENTLY_APPROVED'
        ).map(item=>
          <article key={item.project_id}>
            <Identity item={item}/>
            <p>Independent approval completed.</p>
          </article>
        )}
      </details>}
  </section>;
}
