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



type Manager6447={
  id:string;
  name:string;
  username:string;
};

type Handoff6447={
  project_id:string;
  package_id:string;
  binding_digest:string;
  review_completed:boolean;
  assignment_current:boolean;
  assignment_required:boolean;
  assignment:null|{
    id:string;
    manager:Manager6447;
    manager_active:boolean;
    assigned_by:string;
    assigned_at:string;
    msr_id:string;
    sandbox_only:boolean;
  };
  available_managers:Manager6447[];
  schedule_reassignment_restricted:boolean;
  sandbox_only:boolean;
  operational_signature_verified:boolean;
  installation_authorized:boolean;
  payment_recorded:boolean;
  sending_authorized:boolean;
};

function verifyHandoff6447(
  value:Handoff6447,
  packageId:string,
  binding:string,
){

  const managerValid=(manager:Manager6447)=>
    Boolean(manager&&uuid.test(manager.id)&&
      typeof manager.name==='string'&&manager.name.trim()&&
      typeof manager.username==='string'&&manager.username.trim());

  if(
    !value||
    value.package_id!==packageId||
    !uuid.test(value.project_id)||
    value.binding_digest!==binding||
    value.sandbox_only!==true||
    value.operational_signature_verified!==false||
    value.installation_authorized!==false||
    value.payment_recorded!==false||
    value.sending_authorized!==false||
    typeof value.review_completed!=='boolean'||
    typeof value.assignment_current!=='boolean'||
    typeof value.assignment_required!=='boolean'||
    typeof value.schedule_reassignment_restricted!=='boolean'||
    value.assignment_current===value.assignment_required||
    !Array.isArray(value.available_managers)||
    !value.available_managers.every(managerValid)||
    new Set(value.available_managers.map(m=>m.id)).size
      !==value.available_managers.length||
    (
      value.assignment!==null&&(
        !value.assignment||
        !uuid.test(value.assignment.id)||
        !managerValid(value.assignment.manager)||
        typeof value.assignment.manager_active!=='boolean'||
        value.assignment.sandbox_only!==true||
        !uuid.test(value.assignment.msr_id)||
        !validDate(value.assignment.assigned_at)||
        !value.assignment.assigned_by
      )
    )||
    (
      value.assignment_current&&(
        !value.review_completed||
        !value.assignment||
        !value.assignment.manager_active
      )
    )
  ){
    throw new Error(
      'Installation Manager assignment information could not be verified.'
    );
  }

  return value;
}

export type SignedReview6355={
  handoff?:Handoff6447|null;
  handoff_blocker?:string;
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

  if(value.handoff){

    const handoff=verifyHandoff6447(
      value.handoff,
      packageId,
      value.binding_digest!
    );

    if(handoff.review_completed!==value.review_completed){
      throw new Error(
        'Commercial review and assignment status disagree.'
      );
    }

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
  const [managerId,setManagerId]=useState('');
  const [reassignmentReason,setReassignmentReason]=useState('');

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
  const managerField=prefix+'-manager';
  const reassignmentField=prefix+'-reassignment';
  const handoff=current.handoff;

  const canAssign=Boolean(
    handoff&&
    !handoff.assignment_current&&
    (current.review_completed||current.review_available)
  );

  async function completeHandoff(){

    if(
      inFlight.current||busy||working||uncertain||
      !canAssign||!handoff
    )return;

    const issues:{fieldId:string;message:string}[]=[];

    if(!current.review_completed&&!reviewed){
      issues.push({
        fieldId:confirmationId,
        message:'Confirm that you reviewed all three signed documents.',
      });
    }

    if(!handoff.available_managers.some(m=>m.id===managerId)){
      issues.push({
        fieldId:managerField,
        message:'Select an Installation Manager.',
      });
    }

    if(
      handoff.assignment&&
      (!reassignmentReason.trim()||
       reassignmentReason.trim().length>2000)
    ){
      issues.push({
        fieldId:reassignmentField,
        message:'Explain why the existing assignment must change.',
      });
    }

    if(!validation.validate(issues))return;

    inFlight.current=true;
    setWorking(true);
    setError('');

    try{

      await run(async()=>{

        const response=await api<Handoff6447&{
          report_scope:string;
          assignment_newly_recorded:boolean;
        }>(
          'commercial-handoff/'+packageId+'/',
          'POST',
          {
            binding_digest:handoff.binding_digest,
            installation_manager_id:managerId,
            documents_reviewed:current.review_completed||reviewed,
            expected_assignment_id:handoff.assignment?.id||null,
            reassignment_reason:handoff.assignment
              ?reassignmentReason.trim():'',
          }
        );

        const checked=verifyHandoff6447(
          response,packageId,handoff.binding_digest
        );

        if(
          response.report_scope!=='INSTALLATION_MANAGER_HANDOFF'||
          typeof response.assignment_newly_recorded!=='boolean'||
          !checked.review_completed||
          !checked.assignment_current||
          checked.assignment?.manager.id!==managerId||
          checked.project_id!==handoff.project_id
        ){
          throw new Error(
            'The completed assignment could not be verified.'
          );
        }

        await refresh();

      });

    }catch(cause){

      setUncertain(true);

      setError(
        'The final assignment status could not be confirmed. '+
        'Refresh review before trying again. '+
        (cause instanceof Error?cause.message:String(cause))
      );

    }finally{

      inFlight.current=false;
      setWorking(false);

    }

  }

  function managerSelection(){

    if(!handoff)return null;

    return <div style={{margin:'16px 0'}}>

      <label htmlFor={managerField}>
        <strong>Installation Manager</strong>
        <RequiredMarker6325/>
      </label>

      <select
        {...validation.attributes(managerField)}
        value={managerId}
        aria-required="true"
        disabled={busy||working}
        onChange={event=>{

          setManagerId(event.target.value);

          if(event.target.value){
            validation.clearField(managerField);
          }

        }}
      >
        <option value="">Select Installation Manager</option>
        {handoff.available_managers.map(manager=>
          <option key={manager.id} value={manager.id}>
            {manager.name} ({manager.username})
          </option>
        )}
      </select>

      <RequiredInformationError6325
        fieldId={managerField}
        message={validation.message(managerField)}
      />

      {handoff.available_managers.length===0&&
        <p role="alert" style={warningStyle}>
          No eligible Installation Manager is available.
          Management must resolve the assignment.
        </p>}

      {handoff.assignment&&<>

        <p>
          Current assignment: {handoff.assignment.manager.name}
        </p>

        <label htmlFor={reassignmentField}>
          Reason for changing the assignment
          <RequiredMarker6325/>
        </label>

        <textarea
          {...validation.attributes(reassignmentField)}
          value={reassignmentReason}
          maxLength={2000}
          disabled={busy||working}
          onChange={event=>{

            setReassignmentReason(event.target.value);

            if(event.target.value.trim()){
              validation.clearField(reassignmentField);
            }

          }}
        />

        <RequiredInformationError6325
          fieldId={reassignmentField}
          message={validation.message(reassignmentField)}
        />

      </>}

      <p className="muted">
        Assignment establishes project responsibility.
        It does not authorize installation.
      </p>

    </div>;

  }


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
          borderBottom:'1px solid #829DAA',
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

      {current.review_completed&&<>

        {handoff?.assignment_current&&handoff.assignment
          ?<div role="status" style={{
              background:'#F0F8F5',
              color:'#087F75',
              padding:14,
              borderRadius:8,
            }}>

              <strong>Installation Manager assigned</strong>

              <p>{handoff.assignment.manager.name}</p>

              <p>
                Assigned by {handoff.assignment.assigned_by}
                {' | '}
                {displayDate(handoff.assignment.assigned_at)}
              </p>

              <p>
                The Installation Manager can review the project.
                Installation readiness requirements still apply.
              </p>

              <InstallationCoverageReview7158
                key={handoff.assignment.id}
                api={api}
                assignmentId={handoff.assignment.id}
                projectId={handoff.project_id}
              />

            </div>
          :<>

            <h3>Assign Installation Manager</h3>

            <p>
              Commercial review is complete.
              Select the manager responsible for this project.
            </p>

            {!canAssign&&<p role="alert" style={warningStyle}>
              {current.handoff_blocker||
                'Assignment is unavailable. Refresh review or contact management.'}
            </p>}

            {canAssign&&!uncertain&&<>

              <RequiredInformationSummary6325
                issues={validation.issues}
              />

              {managerSelection()}

              <button
                type="button"
                disabled={busy||working}
                onClick={()=>void completeHandoff()}
              >
                Assign Installation Manager
              </button>

            </>}

          </>}

      </>}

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

          {canAssign&&managerSelection()}

          {!canAssign&&<p role="status" style={warningStyle}>
            {current.handoff_blocker||
              'Installation Manager assignment is not available. Refresh review or resolve the outstanding requirements.'}
          </p>}

          <div className="actions">

            {canAssign&&<button
              type="button"
              disabled={busy||working}
              onClick={()=>void completeHandoff()}
            >
              Complete review and assign Installation Manager
            </button>}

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


type CoverageRecord7158={
  id:string;
  project_id:string;
  assignment_id:string;
  employee:Manager6447;
  duties:string[];
  reason:string;
  starts_at:string;
  ends_at:string;
  status:string;
  expired:boolean;
  sandbox_only:boolean;
};

type CoverageInventory7158={
  report_scope:string;
  assignment_id:string;
  project_id:string;
  project_code:string;
  permanent_manager:Manager6447;
  eligible_employees:Manager6447[];
  permitted_duties:{value:string;label:string}[];
  coverage_records:CoverageRecord7158[];
  request_created:boolean;
  coverage_authorized:boolean;
  sandbox_only:boolean;
  installation_authorized:boolean;
};

export function validateCoverageReview7158(
  data:CoverageInventory7158,
  assignmentId:string,
  projectId:string,
){

  if(
    !data||
    data.report_scope!=='INSTALLATION_MANAGER_TEMPORARY_COVERAGE'||
    data.assignment_id!==assignmentId||
    data.project_id!==projectId||
    data.sandbox_only!==true||
    data.request_created!==false||
    data.coverage_authorized!==false||
    data.installation_authorized!==false||
    !data.permanent_manager||
    typeof data.permanent_manager.name!=='string'||
    !Array.isArray(data.permitted_duties)||
    !Array.isArray(data.eligible_employees)||
    !Array.isArray(data.coverage_records)
  ){
    throw new Error('Coverage evidence could not be verified.');
  }

  const ids=new Set<string>();
  const permitted=new Set<string>();
  const employees=new Set<string>();

  for(const employee of data.eligible_employees){
    if(
      !employee||
      !uuid.test(employee.id)||
      employees.has(employee.id)||
      typeof employee.name!=='string'||
      !employee.name.trim()||
      employee.id===data.permanent_manager.id
    ){
      throw new Error('Eligible coverage employees require review.');
    }

    employees.add(employee.id);
  }

  for(const duty of data.permitted_duties){

    if(
      !duty||
      typeof duty.value!=='string'||
      !duty.value||
      typeof duty.label!=='string'||
      permitted.has(duty.value)
    ){
      throw new Error('Coverage duty information requires review.');
    }

    permitted.add(duty.value);
  }

  for(const row of data.coverage_records){

    if(
      !row||
      !uuid.test(row.id)||
      ids.has(row.id)||
      row.assignment_id!==assignmentId||
      row.project_id!==projectId||
      row.sandbox_only!==true||
      !row.employee||
      !uuid.test(row.employee.id)||
      typeof row.employee.name!=='string'||
      !row.employee.name.trim()||
      !Array.isArray(row.duties)||
      !row.duties.length||
      row.duties.some(duty=>!permitted.has(duty))||
      new Set(row.duties).size!==row.duties.length||
      typeof row.reason!=='string'||
      !row.reason.trim()||
      !validDate(row.starts_at)||
      !validDate(row.ends_at)||
      Date.parse(row.starts_at)>=Date.parse(row.ends_at)||
      typeof row.status!=='string'||
      typeof row.expired!=='boolean'
    ){
      throw new Error('Retained coverage record requires review.');
    }

    ids.add(row.id);
  }

  return data;
}

export function InstallationCoverageReview7158({
  api,
  assignmentId,
  projectId,
}:{
  api:API;
  assignmentId:string;
  projectId:string;
}){

  const [open,setOpen]=useState(false);
  const [revision,setRevision]=useState(0);

  const [loading,setLoading]=useState(false);
  const [error,setError]=useState('');

  const [inventory,setInventory]=
    useState<CoverageInventory7158|null>(null);

  const [employee,setEmployee]=useState('');
  const [duties,setDuties]=useState<string[]>([]);
  const [starts,setStarts]=useState('');
  const [ends,setEnds]=useState('');
  const [reason,setReason]=useState('');
  const [confirmed,setConfirmed]=useState(false);
  const [busy,setBusy]=useState(false);
  const [uncertain,setUncertain]=useState(false);
  const [message,setMessage]=useState('');
  const [revokeId,setRevokeId]=useState('');
  const [revokeReason,setRevokeReason]=useState('');

  const canAuthorize=
    !!inventory&&
    inventory.eligible_employees.some(row=>row.id===employee)&&
    duties.length>0&&
    duties.every(duty=>
      inventory.permitted_duties.some(row=>row.value===duty)
    )&&
    !!starts&&!!ends&&
    Number.isFinite(Date.parse(starts))&&
    Number.isFinite(Date.parse(ends))&&
    Date.parse(starts)<Date.parse(ends)&&
    reason.trim().length>0&&confirmed&&
    !busy&&!loading&&!uncertain;

  function reloadCoverage(){
    setInventory(null);
    setConfirmed(false);
    setLoading(true);
    setRevision(value=>value+1);
  }

  function correctionUncertain(){
    setInventory(null);
    setConfirmed(false);
    setUncertain(true);
    setError(
      'The operation result could not be confirmed. '+
      'Refresh the coverage records before making another change.'
    );
  }

  async function authorizeCoverage(){

    if(!canAuthorize)return;

    setBusy(true);
    setMessage('');
    setError('');

    try{

      const result=await api<CoverageInventory7158>(
        'installation-manager-coverage/'+assignmentId+'/',
        'POST',
        {
          employee_id:employee,
          duties,
          starts_at:new Date(starts).toISOString(),
          ends_at:new Date(ends).toISOString(),
          reason:reason.trim(),
        }
      );

      if(
        result.assignment_id!==assignmentId||
        result.project_id!==projectId||
        result.request_created!==true||
        result.coverage_authorized!==true||
        result.sandbox_only!==true||
        result.installation_authorized!==false
      ){
        throw new Error('Authorization result requires review.');
      }

      validateCoverageReview7158({
        ...result,
        request_created:false,
        coverage_authorized:false,
      },assignmentId,projectId);

      setEmployee('');
      setDuties([]);
      setStarts('');
      setEnds('');
      setReason('');
      setConfirmed(false);
      setMessage('Temporary development coverage recorded.');

      reloadCoverage();

    }catch{
      correctionUncertain();
    }finally{
      setBusy(false);
    }
  }

  async function revokeCoverage(){

    if(
      !inventory||busy||loading||uncertain||
      !revokeReason.trim()||
      !inventory.coverage_records.some(row=>
        row.id===revokeId&&
        ['APPROVED','REQUESTED'].includes(row.status)
      )
    )return;

    setBusy(true);
    setMessage('');
    setError('');

    try{

      const result=await api<{
        report_scope:string;
        sandbox_only:boolean;
        installation_authorized:boolean;
      }>(
        'installation-manager-coverage-revoke/'+revokeId+'/',
        'POST',
        {reason:revokeReason.trim()}
      );

      if(
        result.report_scope!=='INSTALLATION_MANAGER_COVERAGE_REVOCATION'||
        result.sandbox_only!==true||
        result.installation_authorized!==false
      ){
        throw new Error('Revocation result requires review.');
      }

      setRevokeId('');
      setRevokeReason('');
      setMessage('Coverage change recorded. Checking retained records.');

      reloadCoverage();

    }catch{
      correctionUncertain();
    }finally{
      setBusy(false);
    }
  }

  useEffect(()=>{

    if(!open)return;

    let active=true;

    setInventory(null);
    setLoading(true);
    setError('');

    void api<CoverageInventory7158>(
      'installation-manager-coverage/'+assignmentId+'/'
    ).then(data=>{

      const verified=validateCoverageReview7158(
        data,assignmentId,projectId
      );

      if(active){
        setInventory(verified);
        setUncertain(false);
      }

    }).catch(()=>{

      if(active)setError(
        'Temporary coverage records could not be fully checked.'
      );

    }).finally(()=>{

      if(active)setLoading(false);
    });

    return ()=>{active=false;};

  },[api,assignmentId,projectId,open,revision]);

  return <section
    aria-label="Temporary Installation Manager coverage"
    style={{
      borderTop:'1px solid var(--veridian-silver)',
      paddingTop:14,
      marginTop:14,
      color:'#142B3B',
    }}>

    <h3>Temporary Installation Manager coverage</h3>

    <p>
      Review retained temporary responsibilities without
      changing the permanent manager assignment.
    </p>

    <button
      type="button"
      className="quiet"
      aria-expanded={open}
      disabled={busy}
      onClick={()=>{
        setInventory(null);
        setError('');
        setLoading(!open);
        setOpen(value=>!value);
      }}>
      {open?'Hide temporary coverage':'View temporary coverage'}
    </button>

    {open&&<>

      {loading&&<p role="status">
        Checking authorized coverage records...
      </p>}

      {error&&<p role="alert">{error}</p>}

      {inventory&&<>

        <p>
          Permanent Installation Manager:
          {' '}<strong>{inventory.permanent_manager.name}</strong>
        </p>

        {inventory.coverage_records.length===0&&
          <p>No retained temporary coverage records were identified.</p>}

        {inventory.coverage_records.map(row=>
          <article key={row.id} style={{
            border:'1px solid var(--veridian-silver)',
            padding:12,
            marginTop:12,
            borderRadius:6,
            background:'#FFFFFF',
          }}>

            <strong>{row.employee.name}</strong>

            <p>
              Recorded status: {row.status}
              {row.expired?' - Coverage period ended':''}
            </p>

            <p>
              {displayDate(row.starts_at)}
              {' to '}
              {displayDate(row.ends_at)}
            </p>

            <p>Reason: {row.reason}</p>

            <strong>Recorded duties</strong>

            <ul>
              {row.duties.map(duty=>
                <li key={duty}>
                  {inventory.permitted_duties.find(
                    item=>item.value===duty
                  )?.label||duty}
                </li>
              )}
            </ul>

          </article>
        )}

        {message&&<p role="status">{message}</p>}

        <h4>Authorize temporary coverage</h4>

        <p>
          Select an eligible employee, the specific duties,
          and the temporary coverage period.
          The permanent manager assignment will not change.
        </p>

        <fieldset disabled={busy||loading||uncertain}>

          <label>
            Covering employee
            <select value={employee}
              onChange={event=>{
                setEmployee(event.target.value);
                setConfirmed(false);
              }}>
              <option value="">Select an eligible employee</option>
              {inventory.eligible_employees.map(row=>
                <option key={row.id} value={row.id}>
                  {row.name}
                </option>
              )}
            </select>
          </label>

          <p><strong>Authorized duties</strong></p>

          {inventory.permitted_duties.map(row=>
            <label key={row.value}>
              <input type="checkbox"
                checked={duties.includes(row.value)}
                onChange={event=>{
                  setDuties(previous=>
                    event.target.checked
                      ?[...previous,row.value]
                      :previous.filter(value=>value!==row.value)
                  );
                  setConfirmed(false);
                }}
              />
              {row.label}
            </label>
          )}

          <label>
            Coverage begins (local time)
            <input type="datetime-local" value={starts}
              onChange={event=>{
                setStarts(event.target.value);
                setConfirmed(false);
              }}
            />
          </label>

          <label>
            Coverage ends (local time)
            <input type="datetime-local" value={ends}
              onChange={event=>{
                setEnds(event.target.value);
                setConfirmed(false);
              }}
            />
          </label>

          <label>
            Reason temporary coverage is required
            <textarea value={reason} maxLength={2000}
              onChange={event=>{
                setReason(event.target.value);
                setConfirmed(false);
              }}
            />
          </label>

          <label>
            <input type="checkbox" checked={confirmed}
              onChange={event=>setConfirmed(event.target.checked)}
            />
            I reviewed the employee, duties and coverage period.
            This is development coverage only.
          </label>

          <button type="button"
            disabled={!canAuthorize}
            onClick={()=>void authorizeCoverage()}>
            {busy?'Recording coverage...':'Authorize temporary coverage'}
          </button>

        </fieldset>

        {inventory.coverage_records.some(row=>
          ['APPROVED','REQUESTED'].includes(row.status)
        )&&<>

          <h4>End temporary coverage</h4>

          <fieldset disabled={busy||loading||uncertain}>

            <label>
              Coverage record
              <select value={revokeId}
                onChange={event=>{
                  setRevokeId(event.target.value);
                  setRevokeReason('');
                }}>
                <option value="">Select coverage to end</option>
                {inventory.coverage_records.filter(row=>
                  ['APPROVED','REQUESTED'].includes(row.status)
                ).map(row=>
                  <option key={row.id} value={row.id}>
                    {row.employee.name}
                    {' - '}
                    {displayDate(row.starts_at)}
                    {' to '}
                    {displayDate(row.ends_at)}
                  </option>
                )}
              </select>
            </label>

            <label>
              Reason coverage is ending
              <textarea value={revokeReason} maxLength={2000}
                onChange={event=>setRevokeReason(event.target.value)}
              />
            </label>

            <button type="button"
              disabled={
                !revokeId||!revokeReason.trim()||busy||
                loading||uncertain
              }
              onClick={()=>void revokeCoverage()}>
              End temporary coverage
            </button>

          </fieldset>

        </>}

        <p className="muted">
          These are retained development coverage records.
          The recorded status alone does not establish
          current effective permission.
        </p>

      </>}

      <button
        type="button"
        className="quiet"
        disabled={loading||busy}
        onClick={reloadCoverage}>
        Refresh coverage records
      </button>

    </>}

  </section>;
}
