import {useEffect,useRef,useState} from 'react';

import {
  SignedCommercialReview6355,
  verifySignedReview6355,
} from './SignedCommercialReview6355';

import type {
  SignedReview6355,
} from './SignedCommercialReview6355';

import {
  useRequiredInformation6325,
  RequiredInformationSummary6325,
  RequiredInformationError6325,
  RequiredMarker6325,
} from './RequiredInformation6325';

import {
  CommercialManagementDecision6324,
} from './ReleaseReview';

import type {
  Package,
} from './ReleaseReview';

import {
  ProcessingBanner6279,
} from './ProcessingBanner6279';


type API=<T>(
  path:string,
  method?:string,
  data?:unknown,
)=>Promise<T>;


type Review={
  report_scope:string;
  actor_role:string;
  read_only:boolean;
  sandbox_only:boolean;
  project_id:string;
  project_code:string;
  customer_name:string;
  project_location:string;
  msr_id:string;
  msr_version:number;
  snapshot:Record<string,unknown>;
  signed_review:SignedReview6355|null;
  price_summary:{
    base_price:string;
    discount:string;
    tax:string;
    total_price:string;
  }|null;
  price_error:string;
  approve_and_send:{
    package_digest:string;
    available:boolean;
    approval_recorded:boolean;
    authorization_recovery:boolean;
    blockers:string[];
    envelope_sent:boolean;
    authorization_started:boolean;
  };
  customer_signer:{
    name:string;
    email:string;
  };
  gecc_signer:{
    name:string;
    email:string;
  };
  package:Package;
  requirements:{
    approval_review_available:boolean;
    release_status:string;
    blockers:string[];
    sending_authorized:boolean;
  };
  sending_authorized:boolean;
  operational_signature_verified:boolean;
  installation_authorized:boolean;
};


const uuid=/^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;


function validPriceSummary(value:Review['price_summary']){

  if(!value)return false;

  const amounts=[
    value.base_price,
    value.discount,
    value.tax,
    value.total_price,
  ];

  if(!amounts.every(amount=>
    typeof amount==='string'&&
    /^[0-9]{1,12}[.][0-9]{2}$/.test(amount)
  ))return false;

  const [base,discount,tax,total]=amounts.map(
    amount=>Number(amount.replace('.',''))
  );

  return [base,discount,tax,total].every(
    Number.isSafeInteger
  )&&base>0&&discount<=base&&total>0&&
    base-discount+tax===total;

}


function displayPrice(value:string){

  return Number(value).toLocaleString('en-US',{
    style:'currency',
    currency:'USD',
  });

}


function verifyReview(
  value:Review,
  packageId:string,
  actorRole:string,
){

  if(
    !value||
    value.report_scope!=='EXECUTIVE_COMMERCIAL_REVIEW'||
    value.actor_role!==actorRole||
    value.read_only!==true||
    value.sandbox_only!==true||
    value.sending_authorized!==false||
    value.operational_signature_verified!==false||
    value.installation_authorized!==false||
    !uuid.test(value.project_id)||
    !uuid.test(value.msr_id)||
    !value.project_code||
    !value.customer_name||
    !value.package||
    value.package.id!==packageId||
    value.package.purpose!=='FICTIONAL_PRE_SIGN_COMMERCIAL'||
    !value.package.release||
    !Array.isArray(value.package.documents)||
    value.package.documents.length!==2||
    !Array.isArray(value.package.decisions)||
    new Set(value.package.documents.map(d=>d.kind)).size!==2||
    !value.package.documents.every(d=>
      ['INVOICE','CONTRACT'].includes(d.kind)&&
      typeof d.download_url==='string'&&
      d.download_url.startsWith(
        '/api/release-packages/'+packageId+'/'
      )&&
      !d.download_url.includes('..')
    )||
    !value.requirements||
    value.requirements.sending_authorized!==false||
    typeof value.requirements.approval_review_available
      !=='boolean'||
    !Array.isArray(value.requirements.blockers)||
    !value.requirements.blockers.every(b=>
      typeof b==='string'
    )||
    value.requirements.release_status
      !==value.package.release.status||
    (
      value.requirements.approval_review_available&&
      (
        value.requirements.blockers.length!==0||
        !['REVIEW_REQUIRED','REVOKED'].includes(
          value.requirements.release_status
        )
      )
    )||
    !value.approve_and_send||
    !/^[0-9a-f]{64}$/.test(
      value.approve_and_send.package_digest
    )||
    typeof value.approve_and_send.available!=='boolean'||
    typeof value.approve_and_send.approval_recorded!=='boolean'||
    typeof value.approve_and_send.authorization_recovery!=='boolean'||
    (
      value.approve_and_send.authorization_recovery&&
      !value.approve_and_send.approval_recorded
    )||
    value.approve_and_send.envelope_sent!==false||
    value.approve_and_send.authorization_started!==false||
    !Array.isArray(value.approve_and_send.blockers)||
    !value.approve_and_send.blockers.every(
      blocker=>typeof blocker==='string'
    )||
    value.approve_and_send.available!==
      (value.approve_and_send.blockers.length===0)||
    typeof value.price_error!=='string'||
    (
      value.price_summary!==null&&
      !validPriceSummary(value.price_summary)
    )||
    (
      value.price_summary===null&&
      (
        !value.price_error.trim()||
        value.requirements.approval_review_available
      )
    )||
    (
      value.price_summary!==null&&
      value.price_error!==''
    )||
    !value.customer_signer?.name||
    !value.customer_signer?.email||
    !value.gecc_signer?.name||
    !value.gecc_signer?.email
  ){

    throw new Error(
      'The executive commercial review could not be verified.'
    );

  }

  verifySignedReview6355(
    value.signed_review,packageId
  );

  return value;

}


type ApprovalSendResult={
  report_scope:string;
  package_id:string;
  package_digest:string;
  approval_id:string;
  approval_recorded:boolean;
  approval_newly_recorded:boolean;
  environment:string;
  authorization_started:boolean;
  envelope_sent:boolean;
  operational_signature_verified:boolean;
  installation_authorized:boolean;
  status:string;
  message:string;
  authorization_blocker?:unknown;
  authorization_url?:string;
  attempt_id?:string;
};


function ExecutiveApproveAndSend6340({
  review,api,busy,run,refresh,
}:{
  review:Review;
  api:API;
  busy:boolean;
  run:(job:()=>Promise<void>)=>Promise<void>;
  refresh:()=>Promise<void>;
}){

  const [reviewed,setReviewed]=useState(
    review.approve_and_send.authorization_recovery
  );

  const [fictional,setFictional]=useState(false);

  const [recipients,setRecipients]=useState(false);

  const [working,setWorking]=useState(false);

  const [message,setMessage]=useState('');

  const [uncertain,setUncertain]=useState(false);

  const inFlight=useRef(false);

  const validation=useRequiredInformation6325();

  const options=review.approve_and_send;

  const prefix='executive-send-'+review.package.id;

  const fields=[
    {
      id:prefix+'-reviewed',
      checked:reviewed,
      setter:setReviewed,
      label:
        'I confirm that I reviewed the Invoice and Contract, including customer information, equipment, pricing, taxes, discounts and total price.',
      error:
        'Confirm that you reviewed the Invoice and Contract.',
    },
    {
      id:prefix+'-fictional',
      checked:fictional,
      setter:setFictional,
      label:
        'I confirm this is a fictional acceptance project.',
      error:
        'Confirm this is a fictional acceptance project.',
    },
    {
      id:prefix+'-recipients',
      checked:recipients,
      setter:setRecipients,
      label:
        'I confirm both recipients are controlled test accounts.',
      error:
        'Confirm both recipients are controlled test accounts.',
    },
  ];


  async function submit(){

    if(
      inFlight.current||
      busy||
      working||
      uncertain||
      !options.available
    )return;

    const issues=fields.filter(
      field=>!field.checked
    ).map(field=>({
      fieldId:field.id,
      message:field.error,
    }));

    if(!validation.validate(issues))return;

    inFlight.current=true;

    setWorking(true);
    setMessage('');

    try{

      await run(async()=>{

        const result=await api<ApprovalSendResult>(
          'executive-approve-and-send/'+review.package.id+'/',
          'POST',
          {
            package_digest:options.package_digest,
            documents_and_evidence_reviewed:true,
            fictional_project_confirmed:true,
            controlled_recipients_confirmed:true,
          },
        );

        if(
          !result||
          result.report_scope!=='EXECUTIVE_APPROVE_AND_SEND'||
          result.package_id!==review.package.id||
          result.package_digest!==options.package_digest||
          !uuid.test(result.approval_id)||
          result.approval_recorded!==true||
          typeof result.approval_newly_recorded!=='boolean'||
          result.environment!=='SANDBOX'||
          result.envelope_sent!==false||
          result.operational_signature_verified!==false||
          result.installation_authorized!==false||
          typeof result.authorization_started!=='boolean'
        ){

          throw new Error(
            'The approval or authorization result could not be verified.'
          );

        }

        if(
          result.status==='APPROVED_AUTHORIZATION_STARTED'
        ){

          if(
            result.authorization_started!==true||
            !result.attempt_id||
            !uuid.test(result.attempt_id)||
            !result.authorization_url
          ){

            throw new Error(
              'The authorization response requires review.'
            );

          }

          const destination=new URL(
            result.authorization_url
          );

          if(
            destination.origin!=='https://account-d.docusign.com'||
            destination.pathname!=='/oauth/auth'||
            destination.username||
            destination.password||
            destination.hash||
            !destination.searchParams.get('state')
          ){

            throw new Error(
              'Unexpected DocuSign sandbox authorization destination.'
            );

          }

          setUncertain(true);

          setMessage(
            'Management approval is recorded. Complete DocuSign authorization. Documents have not yet been sent.'
          );

          window.location.assign(destination.href);

          return;

        }

        if(
          result.authorization_started!==false||
          ![
            'APPROVED_AUTHORIZATION_NOT_STARTED',
            'APPROVED_AUTHORIZATION_REQUIRES_REVIEW',
          ].includes(result.status)
        ){

          throw new Error(
            'Unexpected commercial authorization status.'
          );

        }

        setUncertain(true);

        setMessage(
          result.status==='APPROVED_AUTHORIZATION_NOT_STARTED'
            ?'Management approval is recorded. DocuSign authorization was not started. Refresh the review before proceeding.'
            :'Management approval is recorded. Authorization requires investigation. Do not automatically retry.'
        );

      });

    }catch(cause){

      setUncertain(true);

      setMessage(
        'The final transaction status has not been verified. Refresh the existing review before taking another action. '+
        (
          cause instanceof Error
            ?cause.message:String(cause)
        )
      );

    }finally{

      inFlight.current=false;
      setWorking(false);

    }

  }


  return <section className="sandbox-package">

    <h3>
      {options.authorization_recovery
        ?'Resume DocuSign authorization'
        :options.approval_recorded
          ?'Continue approved commercial release'
          :'Approve and Send'}
    </h3>

    {options.authorization_recovery&&<div role="status" style={{
      background:'#F0F8F5',
      color:'#087F75',
      padding:14,
      borderRadius:8,
    }}>
      <strong>Management approval completed</strong>
      <p>The approved documents are preserved.</p>
      <p>
        The previous authorization expired before sending started.
        No document transmission was initiated by that attempt.
      </p>
      <p>Confirm the test recipients and resume authorization.</p>
    </div>}

    {message&&<div role="alert" style={{
      border:'1px solid #C39A58',
      background:'#FFF7E6',
      color:'#77501C',
      borderRadius:8,
      padding:14,
    }}>

      {message}

    </div>}

    {!options.available&&<div role="status" style={{
      border:'1px solid #C39A58',
      background:'#FFF7E6',
      color:'#77501C',
      borderRadius:8,
      padding:14,
    }}>

      <strong>Sending is not available</strong>

      <ul>
        {options.blockers.map((blocker,index)=>
          <li key={index}>{blocker}</li>
        )}
      </ul>

      <p>
        No commercial documents will be sent
        until these requirements are resolved.
      </p>

    </div>}

    {options.available&&!uncertain&&<>

      <RequiredInformationSummary6325
        issues={validation.issues}/>

      {fields.map((field,index)=>
        options.authorization_recovery&&index===0
          ?null
          :

        <div key={field.id}
          className={
            validation.message(field.id)
              ?'veridian-required-field--invalid'
              :undefined
          }
          style={{
            margin:'12px 0',
            padding:index>0?8:0,
          }}>

          {index===1&&<strong>
            Controlled development testing
          </strong>}

          <label style={{
            display:'flex',
            alignItems:'flex-start',
            gap:10,
            marginTop:8,
          }}>

            <input
              type="checkbox"
              {...validation.attributes(field.id)}
              aria-required="true"
              checked={field.checked}
              disabled={busy||working}
              style={{
                width:'auto',
                flex:'0 0 auto',
                margin:'3px 0 0',
              }}
              onChange={event=>{

                field.setter(event.target.checked);

                if(event.target.checked){
                  validation.clearField(field.id);
                }

              }}
            />

            <span>
              {field.label}
              <RequiredMarker6325/>
            </span>

          </label>

          <RequiredInformationError6325
            fieldId={field.id}
            message={validation.message(field.id)}
          />

        </div>

      )}

      <p className="muted">
        Additional fictional-project and test-account
        confirmations apply to sandbox testing only.
      </p>

      <button type="button"
        disabled={busy||working}
        onClick={()=>void submit()}>

        {working
          ?'Checking commercial authorization...'
          :options.authorization_recovery
            ?'Resume DocuSign authorization'
            :options.approval_recorded
              ?'Continue to DocuSign'
              :'Approve and Send'}

      </button>

    </>}

    {uncertain&&<button type="button"
      className="quiet"
      disabled={busy||working}
      onClick={()=>void refresh().catch(()=>{})}>
      Refresh existing review
    </button>}

    <p className="muted">
      Management approval and sending authorization
      are recorded separately. Authorization does not
      establish that documents have been sent.
    </p>

  </section>;

}


export function ExecutiveCommercialReview6335({
  packageId,actorId,actorRole,api,onBack,
}:{
  packageId:string;
  actorId:string;
  actorRole:string;
  api:API;
  onBack:()=>void;
}){

  const [review,setReview]=useState<Review|null>(null);

  const [loading,setLoading]=useState(true);

  const [busy,setBusy]=useState(false);

  const [error,setError]=useState('');

  const [revision,setRevision]=useState(0);

  const path=
    'executive-commercial-review/'+packageId+'/';

  const authorized=
    ['COMPTROLLER','CEO'].includes(actorRole)&&
    uuid.test(packageId);


  async function refresh(){

    setReview(null);
    setLoading(true);

    try{

      const result=verifyReview(
        await api<Review>(path),
        packageId,
        actorRole,
      );

      setReview(result);

    }catch(cause){

      setError(
        cause instanceof Error
          ?cause.message:String(cause)
      );

      throw cause;

    }finally{

      setLoading(false);

    }

  }


  async function run(job:()=>Promise<void>){

    setBusy(true);

    setError('');

    try{

      await job();

    }finally{

      setBusy(false);

    }

  }


  useEffect(()=>{

    let active=true;

    setReview(null);
    setLoading(true);
    setError('');

    if(!authorized){

      setLoading(false);

      setError('Authorized commercial review required.');

      return;

    }

    api<Review>(path)
      .then(value=>verifyReview(
        value,packageId,actorRole
      ))
      .then(value=>{
        if(active)setReview(value);
      })
      .catch(cause=>{
        if(active)setError(
          cause instanceof Error
            ?cause.message:String(cause)
        );
      })
      .finally(()=>{
        if(active)setLoading(false);
      });

    return ()=>{active=false;};

  },[
    api,path,packageId,actorRole,
    actorId,authorized,revision,
  ]);


  const current=review&&
    review.package.id===packageId&&
    review.actor_role===actorRole
      ?review:null;


  return <section style={{
    maxWidth:960,
    margin:'0 auto',
    color:'#142B3B',
  }}>

    <div className="actions">

      <h2>{
        current?.signed_review
          ?current.signed_review.state==='RECONCILIATION_REQUIRED'
            ?'Commercial transaction review'
            :'Signed Commercial Document Review'
          :'Commercial approval'
      }</h2>

      <button type="button"
        className="quiet"
        disabled={busy}
        onClick={onBack}>
        Home
      </button>

      <button type="button"
        className="quiet"
        disabled={busy||loading||!authorized}
        onClick={()=>setRevision(value=>value+1)}>
        Refresh review
      </button>

    </div>

    {loading&&<ProcessingBanner6279
      title="Checking commercial documents..."
      detail="VERIDIAN is verifying the exact documents and current review requirements."
    />}

    {error&&<p role="alert" className="error">
      {error}
    </p>}

    {!loading&&current&&<>

      <section style={{
        background:'#142B3B',
        color:'#FFFFFF',
        padding:20,
        borderRadius:8,
        marginBottom:16,
      }}>

        <h2 style={{
          color:'#FFFFFF',
          marginTop:0,
        }}>
          {current.customer_name}
        </h2>

        <p>{current.project_code}</p>

        <p>{current.project_location}</p>

        <p>
          Master Sales Record version
          {' '}{current.msr_version}
        </p>

        {current.price_summary&&<div>

          <div style={{
            fontSize:30,
            fontWeight:700,
            color:'#FFFFFF',
          }}>
            {displayPrice(current.price_summary.total_price)}
          </div>

          <span>Total project price</span>

        </div>}

      </section>

      <section className="sandbox-package">

        <h3>Approved project price</h3>

        {current.price_summary?<>

          <table style={{
            width:'100%',
            borderCollapse:'collapse',
            fontVariantNumeric:'tabular-nums',
          }}>
            <tbody>

              {([
                ['Base price',current.price_summary.base_price],
                ['Discount',current.price_summary.discount],
                ['Sales tax',current.price_summary.tax],
                ['Total price',current.price_summary.total_price],
              ]).map(([label,amount])=>

                <tr key={label} style={{
                  borderTop:'1px solid #D7E3E7',
                  fontWeight:label==='Total price'?700:400,
                }}>

                  <td style={{padding:'10px 0'}}>
                    {label}
                  </td>

                  <td style={{
                    padding:'10px 0',
                    textAlign:'right',
                  }}>
                    {label==='Discount'&&Number(amount)>0?'-':''}
                    {displayPrice(amount)}
                  </td>

                </tr>

              )}

            </tbody>
          </table>

          <p className="muted">
            Amounts are taken from the exact approved
            Master Sales Record. Review both documents
            against these amounts.
          </p>

        </>:<div role="alert" style={{
          background:'#FFF7E6',
          color:'#77501C',
          padding:14,
          border:'1px solid #C39A58',
          borderRadius:8,
        }}>

          <strong>Pricing requires review</strong>

          <p>{current.price_error}</p>

        </div>}

      </section>

      {current.signed_review
        ?<SignedCommercialReview6355
          key={
            current.package.id+':'+
            current.signed_review.state+':'+
            (current.signed_review.binding_digest||'reconciliation')
          }
          value={current.signed_review}
          packageId={current.package.id}
          actorRole={actorRole}
          api={api}
          busy={busy||loading}
          run={run}
          refresh={refresh}
        />
        :<>

      <section className="sandbox-package">

        <h3>Documents to review</h3>

        {['INVOICE','CONTRACT'].map(kind=>{

          const document=current.package.documents.find(
            entry=>entry.kind===kind
          )!;

          const label=
            kind==='INVOICE'?'Invoice':'Contract';

          return <div key={kind} style={{
            display:'flex',
            justifyContent:'space-between',
            alignItems:'center',
            flexWrap:'wrap',
            gap:12,
            padding:'14px 0',
            borderBottom:'1px solid #D7E3E7',
          }}>

            <strong>{label}</strong>

            <a href={document.download_url}
              target="_blank"
              rel="noopener noreferrer">
              View {label}
            </a>

          </div>;

        })}

        <p className="muted">
          Review both exact retained PDFs before
          recording a management decision.
        </p>

      </section>

      <section className="sandbox-package">

        <h3>Signing information</h3>

        <div className="grid">

          <div>

            <strong>Customer signer</strong>

            <p>{current.customer_signer.name}</p>

            <p style={{overflowWrap:'anywhere'}}>
              {current.customer_signer.email}
            </p>

          </div>

          <div>

            <strong>GECC signer</strong>

            <p>{current.gecc_signer.name}</p>

            <p style={{overflowWrap:'anywhere'}}>
              {current.gecc_signer.email}
            </p>

          </div>

        </div>

      </section>

      <section className="sandbox-package">

        <h3>Review requirements</h3>

        {current.requirements.approval_review_available
          ?<p style={{
            color:'#087F75',
            fontWeight:600,
          }}>
            Current automated release checks passed.
            Independent document review is required.
          </p>

          :<div role="status" style={{
            border:'1px solid #C39A58',
            background:'#FFF7E6',
            color:'#77501C',
            padding:14,
            borderRadius:8,
          }}>

            <strong>
              {current.requirements.release_status==='APPROVED'
                ?'Approval previously recorded'
                :'Outstanding requirements'}
            </strong>

            <ul>

              {current.requirements.blockers.map(
                (blocker,index)=>
                  <li key={index}>{blocker}</li>
              )}

            </ul>

          </div>
        }

      </section>

      {
        (
          current.requirements.approval_review_available||
          current.approve_and_send.approval_recorded
        )&&
        <ExecutiveApproveAndSend6340
          key={current.package.id+':'+current.package.release.status}
          review={current}
          api={api}
          busy={busy||loading}
          run={run}
          refresh={refresh}
        />
      }

      {
        !current.approve_and_send.authorization_recovery&&
        (
          current.requirements.approval_review_available||
          current.requirements.release_status==='APPROVED'||
          current.requirements.release_status==='CORRECTION_REQUIRED'
        )&&

        <CommercialManagementDecision6324
          key={current.package.id+':'+current.package.release.status}
          pkg={current.package}
          actorId={actorId}
          actorRole={actorRole}
          busy={busy||loading}
          api={api}
          run={run}
          refresh={refresh}
        />
      }

        </>
      }

      {current.package.decisions.length>0&&
        <details className="sandbox-package">

          <summary>Management decision history</summary>

          {current.package.decisions.map((decision,index)=>
            <div key={index} style={{
              borderTop:'1px solid #D7E3E7',
              padding:'10px 0',
            }}>

              <strong>
                {decision.decision.replaceAll('_',' ')}
              </strong>

              <p style={{whiteSpace:'pre-wrap'}}>
                {decision.note}
              </p>

            </div>
          )}

        </details>
      }

      <p className="muted">
        Local development and controlled sandbox records only.
        Operational signature verification and installation
        authorization are not enabled here.
      </p>

    </>}

  </section>;

}
