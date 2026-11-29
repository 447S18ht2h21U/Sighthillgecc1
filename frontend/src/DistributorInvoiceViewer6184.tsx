import {useEffect,useState} from 'react';

type API=<T>(
  path:string,method?:string,data?:unknown
)=>Promise<T>;

type Source={
  invoice_id:string;
  invoice_number:string;
  invoice_date:string;
  allocation_id:string;
  invoice_sha256:string;
  equipment_amount:string;
  materials_amount:string;
  invoice_total:string;
  bank_settlement_verified:boolean;
};

type InvoiceResponse={
  project_id:string;
  msr_id:string;
  development_only:boolean;
  internal_financial_document:boolean;
  financial_posting_authorized:boolean;
  distributor_sources:Source[];
  document?:{
    allocation_id:string;
    invoice_id:string;
    invoice_number:string;
    content_type:string;
    sha256:string;
    size:number;
    content_base64:string;
  };
};

const endpoint='customer-payments/financial-distributor-invoice/';

function money(value:string){
  return Number(value).toLocaleString('en-US',{
    style:'currency',
    currency:'USD',
  });
}

export function DistributorInvoiceViewer6184({
  api,projectId,msrId,
}:{
  api:API;
  projectId:string;
  msrId:string;
}){
  const [sources,setSources]=useState<Source[]>([]);
  const [selected,setSelected]=useState<Source|null>(null);
  const [documentUrl,setDocumentUrl]=useState('');
  const [documentType,setDocumentType]=useState('');
  const [loading,setLoading]=useState(true);
  const [documentLoading,setDocumentLoading]=useState(false);
  const [error,setError]=useState('');
  const [documentError,setDocumentError]=useState('');

  function validate(result:InvoiceResponse){
    if(
      result.project_id!==projectId||
      result.msr_id!==msrId||
      result.development_only!==true||
      result.internal_financial_document!==true||
      result.financial_posting_authorized!==false
    ){
      throw new Error(
        'Invoice evidence does not match this project.'
      );
    }

    return result;
  }

  useEffect(()=>{
    let active=true;

    setSources([]);
    setSelected(null);
    setLoading(true);
    setError('');

    const query=new URLSearchParams({
      project:projectId,
    });

    void api<InvoiceResponse>(
      endpoint+'?'+query.toString()
    ).then(result=>{
      if(active){
        setSources(validate(result).distributor_sources);
      }
    }).catch(reason=>{
      if(active)setError((reason as Error).message);
    }).finally(()=>{
      if(active)setLoading(false);
    });

    return ()=>{active=false;};
  },[api,projectId,msrId]);

  useEffect(()=>{
    let active=true;
    let localUrl='';

    setDocumentUrl('');
    setDocumentType('');
    setDocumentError('');
    setDocumentLoading(Boolean(selected));

    if(selected){
      const query=new URLSearchParams({
        project:projectId,
        document:'invoice:'+selected.allocation_id,
      });

      void api<InvoiceResponse>(
        endpoint+'?'+query.toString()
      ).then(async result=>{
        if(!active)return;

        const document=validate(result).document;

        if(
          !document||
          document.invoice_id!==selected.invoice_id||
          document.allocation_id!==selected.allocation_id||
          document.invoice_number!==selected.invoice_number||
          document.sha256.toLowerCase()!==
            selected.invoice_sha256.toLowerCase()||
          !['application/pdf','image/jpeg','image/png']
            .includes(document.content_type)||
          document.size<=0||
          document.size>15*1024*1024
        ){
          throw new Error(
            'Original invoice identity requires review.'
          );
        }

        const bytes=Uint8Array.from(
          atob(document.content_base64),
          character=>character.charCodeAt(0)
        );

        if(bytes.length!==document.size){
          throw new Error('Invoice document size differs.');
        }

        const digest=await crypto.subtle.digest(
          'SHA-256',bytes
        );

        const actual=Array.from(
          new Uint8Array(digest),
          byte=>byte.toString(16).padStart(2,'0')
        ).join('');

        if(actual!==selected.invoice_sha256.toLowerCase()){
          throw new Error(
            'Original invoice fingerprint differs.'
          );
        }

        if(!active)return;

        localUrl=URL.createObjectURL(
          new Blob([bytes],{
            type:document.content_type,
          })
        );

        setDocumentType(document.content_type);
        setDocumentUrl(localUrl);
      }).catch(reason=>{
        if(active)setDocumentError((reason as Error).message);
      }).finally(()=>{
        if(active)setDocumentLoading(false);
      });
    }

    return ()=>{
      active=false;

      if(localUrl)URL.revokeObjectURL(localUrl);
    };
  },[api,projectId,msrId,selected]);

  return <section style={{
    marginTop:14,
    marginBottom:14,
    padding:12,
    border:'1px solid #D7E3E7',
    borderRadius:6,
    background:'#F7F8F5',
  }}>
    <h3>Supporting distributor invoices</h3>

    <p>
      Review the original documents supporting equipment
      and materials costs.
    </p>

    {loading&&<p>Loading distributor invoice information...</p>}

    {error&&<p role="alert" className="error">{error}</p>}

    {!loading&&!error&&sources.length===0&&
      <p>No established distributor invoice source is available.</p>
    }

    {sources.map(source=>
      <div key={source.allocation_id} style={{
        borderBottom:'1px solid #D7E3E7',
        padding:'10px 0',
      }}>
        <p><strong>Invoice {source.invoice_number}</strong></p>
        <p>Invoice date: {source.invoice_date}</p>

        <div style={{
          display:'flex',
          flexWrap:'wrap',
          gap:20,
        }}>
          <div>
            <p>Equipment</p>
            <strong>{money(source.equipment_amount)}</strong>
          </div>
          <div>
            <p>Materials</p>
            <strong>{money(source.materials_amount)}</strong>
          </div>
          <div>
            <p>Invoice total</p>
            <strong>{money(source.invoice_total)}</strong>
          </div>
        </div>

        <p className="muted">
          {source.bank_settlement_verified
            ?'Bank settlement verified.'
            :'Vendor payment has not been bank-confirmed.'}
        </p>

        <button type="button" onClick={()=>{
          setSelected(
            selected?.allocation_id===source.allocation_id
              ?null:source
          );
        }}>
          {selected?.allocation_id===source.allocation_id
            ?'Close distributor invoice'
            :'View distributor invoice'}
        </button>

        {selected?.allocation_id===source.allocation_id&&<>
          {documentLoading&&<p>Verifying original invoice...</p>}

          {documentError&&
            <p role="alert" className="error">
              {documentError}
            </p>
          }

          {documentUrl&&
            <div style={{marginTop:12}}>
              <p>
                <strong>Original invoice fingerprint verified</strong>
              </p>

              {documentType==='application/pdf'
                ?<iframe
                  src={documentUrl}
                  title={'Original distributor invoice '+source.invoice_number}
                  style={{
                    width:'100%',
                    height:650,
                    border:'1px solid #D7E3E7',
                  }}
                />
                :<img
                  src={documentUrl}
                  alt={'Original distributor invoice '+source.invoice_number}
                  style={{
                    maxWidth:'100%',
                    height:'auto',
                  }}
                />
              }
            </div>
          }
        </>}
      </div>
    )}

    <p className="muted">
      Internal financial records only.
      Distributor purchase prices are not customer selling prices.
    </p>
  </section>;
}
