import {useEffect,useRef,useState} from 'react';

import {
  useRequiredInformation6325,
  RequiredInformationSummary6325,
  RequiredInformationError6325,
  RequiredMarker6325,
} from './RequiredInformation6325';

import {ProcessingBanner6279} from './ProcessingBanner6279';


type API=<T>(
  path:string,
  method?:string,
  data?:unknown,
)=>Promise<T>;


type SignedDocument={
  id:string;
  kind:string;
  label:string;
  sha256:string;
  download_url:string;
};


type PreviousReview={
  id:string;
  decision:string;
  reason:string;
  reviewer_role:string;
  recorded_at:string;
};


export type SignedReview6355={
  state:string;
  review_available:boolean;
  review_completed:boolean;
  review_blocker:string;
  sandbox_only:boolean;
  sending_authorized:boolean;
  operational_signature_verified:boolean;
  installation_authorized:boolean;
  retrieval?:{
    available:boolean;
    attempt_id:string|null;
    envelope_id:string|null;
    state:string|null;
    blocker:string;
    sandbox_only:boolean;
    sending_authorized:boolean;
  };
  package_id?:string;
  attempt_id?:string;
  observation_id?:string;
  binding_digest?:string;
  completed_at?:string;
  signer_dates?:Record<string,string>;
  documents?:SignedDocument[];
  previous_review?:PreviousReview|null;
};


type ReviewResponse=SignedReview6355&{
  report_scope:string;
  actor_role:string;
  decision_newly_recorded:boolean;
};


const uuid=/^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

const digest=/^[0-9a-f]{64}$/;


const kinds=[
  'INVOICE',
  'CONTRACT',
  'DOCUSIGN_CERTIFICATE',
];


function validDate(value:unknown){

  return typeof value==='string'&&
    Number.isFinite(Date.parse(value));

}


function displayDate(value:string){

  return new Date(value).toLocaleString('en-US',{
    timeZone:'America/New_York',
    dateStyle:'medium',
    timeStyle:'short',
  })+' ET';

}


export function verifySignedReview6355(
  value:SignedReview6355|null,
  packageId:string,
){

  if(value===null)return null;

  if(
    !value||
    value.sandbox_only!==true||
    value.sending_authorized!==false||
    value.operational_signature_verified!==false||
    value.installation_authorized!==false||
    typeof value.review_available!=='boolean'||
    typeof value.review_completed!=='boolean'||
    typeof value.review_blocker!=='string'
  ){

    throw new Error(
      'Signed document review information could not be verified.'
    );

  }

  if(value.state==='RECONCILIATION_REQUIRED'){

    const retrieval=value.retrieval;

    if(
      retrieval&&(
        typeof retrieval.available!=='boolean'||
        retrieval.sandbox_only!==true||
        retrieval.sending_authorized!==false||
        typeof retrieval.blocker!=='string'||
        (
          retrieval.available&&(
            !retrieval.attempt_id||
            !uuid.test(retrieval.attempt_id)||
            !retrieval.envelope_id||
            !uuid.test(retrieval.envelope_id)||
            !['SENT_UNCHECKED','SENT','DELIVERED','SIGNED']
              .includes(retrieval.state||'')||
            retrieval.blocker!==''
          )
        )||
        (
          !retrieval.available&&(
            retrieval.attempt_id!==null||
            retrieval.envelope_id!==null||
            !retrieval.blocker.trim()
          )
        )
      )
    ){
      throw new Error(
        'Existing envelope retrieval information could not be verified.'
      );
    }

    if(
      value.review_available||
      value.review_completed||
      !value.review_blocker.trim()
    ){

      throw new Error(
        'The existing commercial transaction requires review.'
      );

    }

    return value;

  }

  if(
    !['REVIEW_REQUIRED','REVIEW_COMPLETED']
      .includes(value.state)||
    value.package_id!==packageId||
    !value.attempt_id||
    !uuid.test(value.attempt_id)||
    !value.observation_id||
    !uuid.test(value.observation_id)||
    !value.binding_digest||
    !digest.test(value.binding_digest)||
    !validDate(value.completed_at)||
    !value.signer_dates||
    Object.keys(value.signer_dates).sort().join(',')!=='1,2'||
    !Object.values(value.signer_dates).every(validDate)||
    !Array.isArray(value.documents)||
    value.documents.length!==3||
    new Set(value.documents.map(d=>d.id)).size!==3||
    !value.documents.every((d,index)=>
      d&&
      uuid.test(d.id)&&
      d.kind===kinds[index]&&
      typeof d.label==='string'&&
      d.label.trim()&&
      digest.test(d.sha256)&&
      d.download_url===
        '/api/signed-commercial-review/'+packageId+
        '/documents/'+d.id+'/'
    )||
    value.review_completed!==
      (value.state==='REVIEW_COMPLETED')||
    (value.review_completed&&value.review_available)||
    (
      !value.review_completed&&
      !value.review_available&&
      !value.review_blocker.trim()
    )
  ){

    throw new Error(
      'Retained signed document evidence could not be verified.'
    );

  }

  const previous=value.previous_review;

  if(previous){

    if(
      !uuid.test(previous.id)||
      !['COMPLETED','CANNOT_APPROVE']
        .includes(previous.decision)||
      !['COMPTROLLER','CEO']
        .includes(previous.reviewer_role)||
      !validDate(previous.recorded_at)||
      typeof previous.reason!=='string'||
      (
        previous.decision==='COMPLETED'&&
        previous.reason!==''
      )||
      (
        previous.decision==='CANNOT_APPROVE'&&
        !previous.reason.trim()
      )
    ){

      throw new Error(
        'Management review history could not be verified.'
      );

    }

  }

  if(
    value.review_completed!==
      (previous?.decision==='COMPLETED')
  ){

    throw new Error(
      'The completed management review could not be verified.'
    );

  }

  return value;

}


const warningStyle={
  background:'#FFF7E6',
  color:'#77501C',
  border:'1px solid #C39A58',
  borderRadius:8,
  padding:14,
};



function CommercialStatusCheck6415({
  value,packageId,api,busy,refresh,
}:{
  value:SignedReview6355;
  packageId:string;
  api:API;
  busy:boolean;
  refresh:()=>Promise<void>;
}){

  const [working,setWorking]=useState(false);
  const [error,setError]=useState('');
  const popup=useRef<Window|null>(null);
  const locked=useRef(false);
  const mounted=useRef(true);

  const retrieval=value.retrieval;

  useEffect(()=>{
    mounted.current=true;
    return ()=>{mounted.current=false;};
  },[]);

  useEffect(()=>{

    if(!working)return;

    const timer=window.setInterval(()=>{

      if(popup.current&&popup.current.closed){

        popup.current=null;
        locked.current=false;

        window.clearInterval(timer);

        refresh()
          .catch(()=>{
            if(mounted.current)setError(
              'The latest status could not be loaded. Refresh review.'
            );
          })
          .finally(()=>{
            if(mounted.current)setWorking(false);
          });

      }

    },500);

    return ()=>window.clearInterval(timer);

  },[working,refresh]);


  async function checkStatus(){

    if(
      locked.current||
      working||
      busy||
      !retrieval?.available||
      !retrieval.attempt_id||
      !retrieval.envelope_id
    )return;

    locked.current=true;
    setError('');

    const tab=window.open('about:blank','_blank');

    if(!tab){
      locked.current=false;
      setError(
        'Allow a new browser tab for DocuSign, then try again.'
      );
      return;
    }

    popup.current=tab;

    try{

      tab.opener=null;
      tab.document.title='Connecting to DocuSign';
      tab.document.body.textContent=
        'Connecting to DocuSign for a read-only status check...';

      setWorking(true);

      type ExistingStatus={
        package_id:string;
        sandbox_only:boolean;
        operational_signature_verified:boolean;
        installation_authorized:boolean;
        attempt:null|{
          id:string;
          envelope_id:string;
          state:string;
          can_read_existing:boolean;
          can_resend:boolean;
        };
      };

      const latest=await api<ExistingStatus>(
        'release-packages/'+packageId+'/commercial-signing/'
      );

      if(
        latest.package_id!==packageId||
        latest.sandbox_only!==true||
        latest.operational_signature_verified!==false||
        latest.installation_authorized!==false||
        latest.attempt?.id!==retrieval.attempt_id||
        latest.attempt?.envelope_id!==retrieval.envelope_id||
        latest.attempt?.can_read_existing!==true||
        latest.attempt?.can_resend!==false||
        !['SENT_UNCHECKED','SENT','DELIVERED','SIGNED']
          .includes(latest.attempt.state)
      ){
        throw new Error(
          'The existing envelope changed. Refresh review before continuing.'
        );
      }

      if(tab.closed){
        throw new Error(
          'The DocuSign tab was closed. Start another status check if needed.'
        );
      }

      const result=await api<{
        authorization_url:string;
        operation:string;
        environment:string;
        envelope_sent:boolean;
      }>(
        'commercial-signing-attempts/'+
          retrieval.attempt_id+'/connect-read/',
        'POST',
        {confirmed:true}
      );

      if(
        result.operation!=='READ_ONLY'||
        result.environment!=='SANDBOX'||
        result.envelope_sent!==false||
        typeof result.authorization_url!=='string'
      ){
        throw new Error(
          'DocuSign read-only authorization could not be verified.'
        );
      }

      const destination=new URL(result.authorization_url);

      if(
        destination.origin!=='https://account-d.docusign.com'||
        destination.pathname!=='/oauth/auth'||
        destination.username||
        destination.password||
        !destination.searchParams.get('state')||
        destination.searchParams.get('response_type')!=='code'
      ){
        throw new Error(
          'Unexpected DocuSign authorization destination.'
        );
      }

      if(tab.closed){
        throw new Error(
          'The DocuSign tab was closed before authorization.'
        );
      }

      tab.location.replace(destination.href);

    }catch{

      popup.current=null;
      locked.current=false;

      if(!tab.closed)tab.close();

      if(mounted.current){
        setWorking(false);
        setError(
          'The DocuSign status check could not be started. '+
          'Refresh review before trying again. No resend was requested.'
        );
      }

    }

  }


  return <section className="sandbox-package">

    <h3>Commercial transaction review</h3>

    {retrieval?.available?<>

      <ul style={{lineHeight:1.9,color:'#087F75'}}>

        <li>Management approval recorded</li>
        <li>Commercial documents sent</li>

      </ul>

      <div role="status" style={warningStyle}>

        <strong>Awaiting confirmation of signatures</strong>

        <p>
          Check DocuSign for completed signatures.
          VERIDIAN will retrieve the signed documents
          when they are available.
        </p>

      </div>

      {working?<>

        <ProcessingBanner6279
          title="Checking DocuSign status..."
          detail="Complete authorization in the DocuSign tab."
        />

        <p>
          When the status result appears, close the DocuSign
          tab. This review will refresh automatically.
        </p>

        <button type="button"
          className="quiet"
          onClick={()=>popup.current?.focus()}>
          Return to DocuSign tab
        </button>

      </>:<button type="button"
        disabled={busy}
        onClick={()=>void checkStatus()}>
        Check DocuSign status
      </button>}

      {error&&<p role="alert" className="error">
        {error}
      </p>}

      <p className="muted">
        This checks the existing sandbox envelope.
        It cannot send documents again or authorize installation.
      </p>

    </>:<>

      <div role="alert" style={warningStyle}>

        <strong>Existing transaction requires review</strong>

        <p>{retrieval?.blocker||value.review_blocker}</p>

        <p>Do not send the commercial documents again.</p>

      </div>

      <p className="muted">
        No new approval, sending or installation action
        is available here.
      </p>

    </>}

  </section>;

}


export function SignedCommercialReview6355({
  value,packageId,actorRole,api,busy,run,refresh,
}:{
  value:SignedReview6355;
  packageId:string;
  actorRole:string;
  api:API;
  busy:boolean;
  run:(job:()=>Promise<void>)=>Promise<void>;
  refresh:()=>Promise<void>;
}){

  const [reviewed,setReviewed]=useState(false);

  const [rejecting,setRejecting]=useState(false);

  const [reason,setReason]=useState('');

  const [working,setWorking]=useState(false);

  const [uncertain,setUncertain]=useState(false);

  const [error,setError]=useState('');

  const [result,setResult]=
    useState<SignedReview6355|null>(null);

  const inFlight=useRef(false);

  const validation=useRequiredInformation6325();

  const current=result||value;

  const prefix='signed-commercial-'+packageId;

  const confirmationId=prefix+'-confirmation';

  const reasonId=prefix+'-reason';


  async function submit(
    decision:'COMPLETED'|'CANNOT_APPROVE',
  ){

    if(
      inFlight.current||
      busy||
      working||
      uncertain||
      !current.review_available||
      !current.binding_digest
    )return;

    const issues:{fieldId:string;message:string}[]=[];

    if(decision==='COMPLETED'&&!reviewed){

      issues.push({
        fieldId:confirmationId,
        message:
          'Confirm that you reviewed all three signed documents.',
      });

    }

    if(
      decision==='CANNOT_APPROVE'&&
      (!reason.trim()||reason.trim().length>2000)
    ){

      issues.push({
        fieldId:reasonId,
        message:
          'Enter the reason you cannot approve (maximum 2,000 characters).',
      });

    }

    if(!validation.validate(issues))return;

    inFlight.current=true;

    setWorking(true);
    setError('');

    try{

      await run(async()=>{

        const response=await api<ReviewResponse>(
          'signed-commercial-review/'+packageId+'/',
          'POST',
          {
            binding_digest:current.binding_digest,
            decision,
            documents_reviewed:
              decision==='COMPLETED'&&reviewed,
            reason:
              decision==='CANNOT_APPROVE'
                ?reason.trim():'',
          },
        );

        if(
          !response||
          response.report_scope!=='SIGNED_COMMERCIAL_REVIEW'||
          response.actor_role!==actorRole||
          typeof response.decision_newly_recorded!=='boolean'||
          response.binding_digest!==current.binding_digest
        ){

          throw new Error(
            'The management review result could not be verified.'
          );

        }

        const verified=verifySignedReview6355(
          response,packageId
        );

        if(
          !verified||
          verified.previous_review?.decision!==decision||
          (
            decision==='COMPLETED'&&
            !verified.review_completed
          )||
          (
            decision==='CANNOT_APPROVE'&&
            (
              verified.review_completed||
              verified.previous_review.reason!==reason.trim()
            )
          )
        ){

          throw new Error(
            'The recorded management decision requires verification.'
          );

        }

        setResult(verified);

        setReviewed(false);
        setReason('');
        setRejecting(false);

        validation.reset();

      });

    }catch{

      setUncertain(true);

      setError(
        'The final review status could not be confirmed. Refresh the review before recording another decision.'
      );

    }finally{

      inFlight.current=false;

      setWorking(false);

    }

  }


  if(current.state==='RECONCILIATION_REQUIRED'){

    return <CommercialStatusCheck6415
      value={current}
      packageId={packageId}
      api={api}
      busy={busy}
      refresh={refresh}
    />;

  }


  return <>

    <section className="sandbox-package">

      <h3>Commercial status</h3>

      <ul style={{
        lineHeight:1.9,
        color:'#087F75',
      }}>

        <li>Management approval recorded</li>

        <li>DocuSign sandbox transaction completed</li>

        <li>Signed documents retained and checked</li>

      </ul>

      {current.completed_at&&<p>
        <strong>DocuSign completion:</strong>
        {' '}{displayDate(current.completed_at)}
      </p>}

      {current.review_completed
        ?<p role="status" style={{
            color:'#087F75',
            fontWeight:700,
          }}>
            Management review completed.
          </p>
        :<div role="status" style={warningStyle}>

            <strong>Management review required</strong>

            {!current.review_available&&<p>
              {current.review_blocker}
            </p>}

          </div>
      }

    </section>


    <section className="sandbox-package">

      <h3>Signed documents to review</h3>

      {current.documents?.map(document=>

        <div key={document.id} style={{
          display:'flex',
          alignItems:'center',
          justifyContent:'space-between',
          flexWrap:'wrap',
          gap:12,
          padding:'14px 0',
          borderBottom:'1px solid #D7E3E7',
        }}>

          <strong>{document.label}</strong>

          <a
            href={document.download_url}
            target="_blank"
            rel="noopener noreferrer"
            style={{
              display:'inline-block',
              background:'#087F75',
              color:'#FFFFFF',
              padding:'10px 14px',
              borderRadius:5,
              textDecoration:'none',
            }}
          >
            View {document.label}
          </a>

        </div>

      )}

      <p className="muted">
        Review all three retained documents before
        recording your decision.
        These are development sandbox documents only.
      </p>

    </section>


    <section className="sandbox-package">

      <h3>Management confirmation</h3>

      {current.previous_review&&<div
        role="status"
        style={
          current.review_completed
            ?{
              background:'#F0F8F5',
              color:'#087F75',
              padding:14,
              borderRadius:8,
            }
            :warningStyle
        }
      >

        <strong>
          {current.review_completed
            ?'Review completed'
            :'Previous review could not be approved'}
        </strong>

        <p>
          {current.previous_review.reviewer_role}
          {' | '}
          {displayDate(current.previous_review.recorded_at)}
        </p>

        {current.previous_review.reason&&<p
          style={{whiteSpace:'pre-wrap'}}
        >
          {current.previous_review.reason}
        </p>}

      </div>}

      {working&&<ProcessingBanner6279
        title="Recording management review..."
        detail="VERIDIAN is checking the retained documents and recording your decision."
      />}

      {error&&<div role="alert" style={warningStyle}>

        <p>{error}</p>

        <button
          type="button"
          className="quiet"
          disabled={working||busy}
          onClick={()=>void refresh().catch(()=>{})}
        >
          Refresh review
        </button>

      </div>}

      {current.review_available&&
       !current.review_completed&&
       !uncertain&&<>

        <RequiredInformationSummary6325
          issues={validation.issues}
        />

        {!rejecting?<>

          <div className={
            validation.message(confirmationId)
              ?'veridian-required-field--invalid'
              :undefined
          } style={{padding:'14px 0'}}>

            <label style={{
              display:'flex',
              alignItems:'flex-start',
              gap:10,
            }}>

              <input
                type="checkbox"
                {...validation.attributes(confirmationId)}
                aria-required="true"
                checked={reviewed}
                disabled={busy||working}
                style={{
                  width:'auto',
                  flex:'0 0 auto',
                  margin:'3px 0 0',
                }}
                onChange={event=>{

                  setReviewed(event.target.checked);

                  if(event.target.checked){
                    validation.clearField(confirmationId);
                  }

                }}
              />

              <span>
                I confirm that I have reviewed the signed
                Invoice, signed Contract and DocuSign
                Certificate, and that the names, required
                signatures, signature dates and financial
                amounts are correct.
                <RequiredMarker6325/>
              </span>

            </label>

            <RequiredInformationError6325
              fieldId={confirmationId}
              message={validation.message(confirmationId)}
            />

          </div>

          <div className="actions">

            <button
              type="button"
              disabled={busy||working}
              onClick={()=>void submit('COMPLETED')}
            >
              Complete review
            </button>

            <button
              type="button"
              className="quiet"
              disabled={busy||working}
              onClick={()=>{

                validation.reset();

                setRejecting(true);

              }}
            >
              Cannot approve
            </button>

          </div>

        </>:<>

          <div className={
            validation.message(reasonId)
              ?'veridian-required-field--invalid'
              :undefined
          } style={{margin:'14px 0'}}>

            <label htmlFor={reasonId}>
              <strong>
                Reason for not approving
                <RequiredMarker6325/>
              </strong>
            </label>

            <textarea
              {...validation.attributes(reasonId)}
              aria-required="true"
              value={reason}
              maxLength={2000}
              rows={4}
              disabled={busy||working}
              onChange={event=>{

                setReason(event.target.value);

                if(event.target.value.trim()){
                  validation.clearField(reasonId);
                }

              }}
              style={{
                display:'block',
                width:'100%',
                marginTop:8,
                boxSizing:'border-box',
              }}
            />

            <RequiredInformationError6325
              fieldId={reasonId}
              message={validation.message(reasonId)}
            />

          </div>

          <div className="actions">

            <button
              type="button"
              disabled={busy||working}
              onClick={()=>void submit('CANNOT_APPROVE')}
            >
              Record review concern
            </button>

            <button
              type="button"
              className="quiet"
              disabled={busy||working}
              onClick={()=>{

                setRejecting(false);

                validation.reset();

              }}
            >
              Cancel
            </button>

          </div>

          <p className="muted">
            The outstanding management responsibility
            will remain open.
          </p>

        </>}

      </>}

      {!current.review_available&&
       !current.review_completed&&<p
        style={warningStyle}
       >
        {current.review_blocker}
      </p>}

      <p className="muted">
        VERIDIAN automatically records your identity,
        decision, date and exact reviewed documents.
      </p>

    </section>

    <p style={warningStyle}>
      Completing this sandbox review does not verify an
      operational signature or authorize an actual installation.
    </p>

  </>;

}
