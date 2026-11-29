import { useEffect, useState } from 'react';
import { CompletionCertificatePreview6049 } from './CompletionCertificatePreview6049';

type Api = <T,>(path:string, method?:string, data?:unknown)=>Promise<T>;

const ENVELOPE='451126d1-b943-889f-81df-12b98cb11a4a';
const TEST_PROJECT='be368760-9d10-4157-8e8c-2eb3a6ade90e';

type RetainedDocument = {
  document_id:string;
  kind:string;
  pdf_sha256:string;
  pages:number;
  size_bytes:number;
  pdf_base64:string;
};

type ReadStatus = {
  project_id:string;
  msr_id:string;
  envelope_id:string;
  retained:boolean;
  retained_at:string|null;
  documents:RetainedDocument[];
  read_available:boolean;
  fictional:boolean;
  read_only:boolean;
  operational_signature_verified:boolean;
  financial_posting_authorized:boolean;
  completion_authorized:boolean;
};


type PdfLink = {
  label:string;
  url:string;
  hash:string;
};

export function RetainedCompletionCertificate6081({
  api,projectId,msrId,inspectionId,
}:{
  api:Api;
  projectId:string;
  msrId:string;
  inspectionId:string;
}){
  const [result,setResult]=useState<'loading'|'retained'|'missing'|'error'>('loading');
  const [links,setLinks]=useState<PdfLink[]>([]);
  const [retainedAt,setRetainedAt]=useState<string|null>(null);
  const [error,setError]=useState('');
  const [refresh,setRefresh]=useState(0);

  useEffect(()=>{
    let active=true;
    let owned:PdfLink[]=[];

    setLinks([]);
    setError('');
    setRetainedAt(null);
    setResult('loading');

    if(projectId!==TEST_PROJECT){
      setResult('missing');
      return;
    }

    async function load(){
      try{
        const retained=await api<ReadStatus>(
          `completion-certificate-read/${projectId}/`
        );

      if(
        retained.project_id!==projectId||
        retained.msr_id!==msrId||
        retained.envelope_id!==ENVELOPE||
        retained.fictional!==true||
        retained.read_only!==true||
        retained.operational_signature_verified!==false||
        retained.financial_posting_authorized!==false||
        retained.completion_authorized!==false||
        typeof retained.retained!=='boolean'||
        typeof retained.read_available!=='boolean'||
        !Array.isArray(retained.documents)||
        (
          retained.retained
            ?retained.documents.length!==2
            :retained.documents.length!==0
        )
      ){

        throw new Error(
          'Retrieved evidence does not match the fictional envelope.'
        );
      }


      const created:PdfLink[]=[];

      try{

        if(retained.retained){

          const ids=new Set(
            retained.documents.map(row=>row.document_id)
          );

          if(
            ids.size!==2||
            !ids.has('1')||
            !ids.has('certificate')
          ){

            throw new Error(
              'The retained document inventory is incomplete.'
            );
          }
        }

        for(const row of retained.documents){

          if(
            !Number.isInteger(row.size_bytes)||
            row.size_bytes<1||
            row.size_bytes>8*1024*1024||
            row.pdf_base64.length>12*1024*1024||
            !/^[a-f0-9]{64}$/.test(row.pdf_sha256)
          ){

            throw new Error('Invalid retained PDF metadata.');
          }

          const bytes=Uint8Array.from(
            atob(row.pdf_base64),
            character=>character.charCodeAt(0)
          );

          if(
            bytes.length!==row.size_bytes||
            String.fromCharCode(...bytes.slice(0,5))!=='%PDF-'
          ){

            throw new Error('Invalid retained PDF content.');
          }

          const digest=await crypto.subtle.digest(
            'SHA-256',
            bytes
          );

          const actual=Array.from(
            new Uint8Array(digest)
          ).map(
            value=>value.toString(16).padStart(2,'0')
          ).join('');

          if(actual!==row.pdf_sha256){

            throw new Error(
              'Retained PDF fingerprint does not match.'
            );
          }

          const url=URL.createObjectURL(
            new Blob(
              [bytes],
              {type:'application/pdf'}
            )
          );

          created.push({
            label:row.document_id==='1'
              ?'View signed Completion Certificate'
              :'View DocuSign Certificate of Completion',
            url,
            hash:actual,
          });
        }

      }catch(err){

        created.forEach(
          item=>URL.revokeObjectURL(item.url)
        );

        throw err;
      }


        if(!active){
          created.forEach(item=>URL.revokeObjectURL(item.url));
          return;
        }

        owned=created;
        setLinks(created);
        setRetainedAt(retained.retained_at);
        setResult(retained.retained?'retained':'missing');
      }catch(err){
        if(active){
          setError(err instanceof Error?err.message:
            'Saved signing evidence could not be checked.');
          setResult('error');
        }
      }
    }

    void load();

    return ()=>{
      active=false;
      owned.forEach(item=>URL.revokeObjectURL(item.url));
    };
  },[projectId,msrId,inspectionId,refresh]);

  if(result==='loading'){
    return <p role="status">Checking saved Completion Certificate...</p>;
  }

  if(result==='error'){
    return <div className="inspection-warning-6041">
      <strong>Saved certificate requires review</strong>
      <p>{error}</p>
      <p>Do not prepare or send another certificate until this record has been checked.</p>
      <button type="button" className="quiet"
        onClick={()=>setRefresh(value=>value+1)}>
        Check saved certificate again
      </button>
    </div>;
  }

  if(result==='missing'){
    return <CompletionCertificatePreview6049
      api={api}
      projectId={projectId}
      msrId={msrId}
      inspectionId={inspectionId}
    />;
  }

  return <div className="inspection-success-6041">
    <strong>Signed test Completion Certificate retained</strong>
    {retainedAt&&<p>Retained: {
      new Date(retainedAt).toLocaleString('en-US',{
        timeZone:'America/New_York'
      })
    } ET</p>}
    {links.map(item=>
      <p key={item.label}>
        <a href={item.url} target="_blank" rel="noopener noreferrer">
          {item.label}
        </a>
      </p>
    )}
    <p>Both saved documents verified.</p>
    <small>Fictional acceptance test only. No operational payment or completion authorization.</small>
  </div>;
}
