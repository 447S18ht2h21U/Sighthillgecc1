import {useEffect,useState} from 'react';

type API=<T>(
  path:string,method?:string,data?:unknown
)=>Promise<T>;

type Details={
  distributor_name:string;
  invoice_number:string;
  invoice_date:string;
  invoice_total:string;
};

type Equipment={
  quantity:number;
  model_number:string;
  serial_numbers:string[];
};

type Classification={
  category:string;
  amount:string;
  description:string;
};

type Allocation={
  project_id:string;
  msr_id:string;
  equipment_amount:string;
  material_amount:string;
  other_amount:string;
  allocation_notes:string;
  equipment_rows:Equipment[];
  no_equipment_on_invoice:boolean;
  distributor_invoice_confirmed:boolean;
  invoice_details_confirmed:boolean;
  equipment_information_confirmed:boolean;
  other_cost_classifications?:Classification[];
};

type Values={
  details:Details;
  allocations:Allocation[];
};

type Revision={
  revision_id:string;
  revision_sha256:string;
  revision_number:number;
  reason:string;
  previous_values:Values;
  proposed_values:Values;
};

type DirectoryProject={
  id:string;
  code:string;
  customer_name:string;
  msr_id:string;
};

type State={
  invoice_id:string;
  original_filename:string;
  current_revision_id:string|null;
  current_values:Values;
  pending_revision:Revision|null;
  returned_correction:(Revision&{
    return_reason:string;
    returned_by:string;
  })|null;
  correction_available:boolean;
  review_available:boolean;
  blocked_reason:string;
  project_directory:DirectoryProject[];
};

const categories=[
  ['installation','Installation'],
  ['installation_manager','Installation Manager'],
  ['master_electrician','Master Electrician'],
  ['marketing','Marketing'],
  ['back_office','Back Office'],
];

function copy<T>(value:T):T{
  return JSON.parse(JSON.stringify(value)) as T;
}

function cents(value:string):number|null{
  if(!/^\d+(?:\.\d{1,2})?$/.test(value))return null;
  const [whole,fraction='']=value.split('.');
  const result=Number(whole)*100+
    Number(fraction.padEnd(2,'0'));
  return Number.isSafeInteger(result)?result:null;
}

function display(value:number){
  return (value/100).toLocaleString('en-US',{
    style:'currency',
    currency:'USD',
  });
}

function projectLabel(
  projectId:string,
  directory:DirectoryProject[],
){
  const project=directory.find(row=>row.id===projectId);
  return project
    ?project.customer_name+' - '+project.code
    :projectId;
}

function ReviewValues({
  values,directory,
}:{
  values:Values;
  directory:DirectoryProject[];
}){
  return <>
    <p>
      <strong>{values.details.distributor_name}</strong>
      {' - Invoice '+values.details.invoice_number}
    </p>
    <p>Invoice date: {values.details.invoice_date}</p>
    <p>Invoice total: {values.details.invoice_total}</p>

    {values.allocations.map(row=>
      <div key={row.project_id}
        style={{borderTop:'1px solid #829DAA',padding:10}}>

        <strong>
          {projectLabel(row.project_id,directory)}
        </strong>

        <p>
          Equipment: {row.equipment_amount}
          {' | Materials: '+row.material_amount}
          {' | Other: '+row.other_amount}
        </p>

        {row.allocation_notes&&
          <p>{row.allocation_notes}</p>}

        {row.equipment_rows.map((equipment,index)=>
          <p key={index}>
            {equipment.model_number}
            {' - '+equipment.serial_numbers.join(', ')}
          </p>
        )}

        {(row.other_cost_classifications||[]).map(
          (item,index)=>
            <p key={index}>
              {categories.find(
                category=>category[0]===item.category
              )?.[1]||item.category}
              {' - '+item.amount+' - '+item.description}
            </p>
        )}
      </div>
    )}
  </>;
}

export function InvoiceCorrection8049({
  api,invoiceId,actorRole,onChanged,
}:{
  api:API;
  invoiceId:string;
  actorRole:string;
  onChanged:()=>void;
}){
  const [open,setOpen]=useState(false);
  const [state,setState]=useState<State|null>(null);
  const [values,setValues]=useState<Values|null>(null);
  const [reason,setReason]=useState('');
  const [notes,setNotes]=useState('');
  const [originalExamined,setOriginalExamined]=useState(false);
  const [detailsConfirmed,setDetailsConfirmed]=useState(false);
  const [allocationsConfirmed,setAllocationsConfirmed]=useState(false);
  const [busy,setBusy]=useState(false);
  const [message,setMessage]=useState('');

  // Recover the confirmed submission status from the
  // authoritative server response, not browser storage.
  const [retainedStatus,setRetainedStatus]=useState('');
  const [error,setError]=useState('');

  const endpoint='invoice-corrections/'+invoiceId+'/';

  useEffect(()=>{

    let active=true;

    setRetainedStatus('');

    if(!['COMPTROLLER','CEO'].includes(actorRole)){
      return;
    }

    void api<State>(endpoint)
      .then(result=>{

        if(!active)return;

        if(result.pending_revision){

          setRetainedStatus(
            actorRole==='COMPTROLLER'
              ?'Invoice correction submitted successfully. Awaiting independent CEO verification.'
              :result.review_available
                ?'This invoice correction requires your independent verification.'
                :'Invoice correction awaiting an authorized independent reviewer.'
          );

        }else if(result.returned_correction){

          setRetainedStatus(
            actorRole==='COMPTROLLER'
              ?'The CEO returned this invoice correction. Open it to review the comments and correct the retained information.'
              :'Invoice correction returned to the Comptroller.'
          );

        }else if(result.current_revision_id){

          setRetainedStatus(
            'The current invoice correction has been independently approved.'
          );

        }

      })
      .catch(()=>{
        if(active){
          setRetainedStatus(
            'Current correction status could not be retrieved. Open the invoice correction to retry.'
          );
        }
      });

    return ()=>{active=false;};

  },[api,endpoint,actorRole]);

  useEffect(()=>{
    if(!open)return;

    let active=true;

    setBusy(true);
    setError('');

    void api<State>(endpoint)
      .then(result=>{
        if(!active)return;
        setState(result);

        const returned=result.correction_available
          ?result.returned_correction:null;

        setValues(copy(
          returned
            ?returned.proposed_values
            :result.current_values
        ));

        setReason(returned?.reason||'');
        setNotes('');
        setOriginalExamined(false);
        setDetailsConfirmed(false);
        setAllocationsConfirmed(false);
      })
      .catch(reason=>{
        if(active)setError((reason as Error).message);
      })
      .finally(()=>{
        if(active)setBusy(false);
      });

    return ()=>{active=false;};

  },[api,endpoint,open]);

  function updateDetails(key:keyof Details,value:string){
    setValues(previous=>previous?{
      ...previous,
      details:{...previous.details,[key]:value},
    }:previous);
  }

  function updateAllocation(
    index:number,
    update:Partial<Allocation>,
  ){
    setValues(previous=>previous?{
      ...previous,
      allocations:previous.allocations.map(
        (row,i)=>{
          if(i!==index)return row;

          const next={...row,...update};

          // A single expense classification represents
          // the entire Other costs amount.
          if(
            update.other_amount!==undefined&&
            update.other_cost_classifications===undefined&&
            next.other_cost_classifications?.length===1
          ){
            next.other_cost_classifications=[
              {
                ...next.other_cost_classifications[0],
                amount:update.other_amount,
              },
            ];
          }

          if(
            update.other_cost_classifications!==undefined&&
            next.other_cost_classifications?.length===1
          ){
            next.other_amount=
              next.other_cost_classifications[0].amount;
          }

          return next;
        }
      ),
    }:previous);
  }

  function addAllocation(project:DirectoryProject){
    setValues(previous=>{
      if(!previous)return previous;

      if(previous.allocations.some(
        row=>row.project_id===project.id
      ))return previous;

      return {
        ...previous,
        allocations:[
          ...previous.allocations,
          {
            project_id:project.id,
            msr_id:project.msr_id,
            equipment_amount:'0.00',
            material_amount:'0.00',
            other_amount:'0.00',
            allocation_notes:'',
            equipment_rows:[],
            no_equipment_on_invoice:true,
            distributor_invoice_confirmed:false,
            invoice_details_confirmed:false,
            equipment_information_confirmed:false,
            other_cost_classifications:[],
          },
        ],
      };
    });
  }

  const total=values?cents(values.details.invoice_total):null;

  const allocationAmounts=values?.allocations.map(row=>{
    const amounts=[
      cents(row.equipment_amount),
      cents(row.material_amount),
      cents(row.other_amount),
    ];

    return amounts.some(value=>value===null)
      ?null
      :amounts.reduce<number>(
        (sum,value)=>sum+(value||0),0
      );
  })||[];

  const allocated=allocationAmounts.some(
    value=>value===null
  )?null:allocationAmounts.reduce<number>(
    (sum,value)=>sum+(value||0),0
  );

  const remaining=total!==null&&allocated!==null
    ?total-allocated:null;

  const validationErrors:string[]=[];

  if(values){

    if(total===null||total<=0){
      validationErrors.push(
        'Enter a valid positive invoice total.'
      );
    }

    if(remaining===null||remaining<0){
      validationErrors.push(
        'Check project amounts. Allocations cannot exceed the invoice total.'
      );
    }

    values.allocations.forEach((row,index)=>{

      const label=projectLabel(
        row.project_id,state?.project_directory||[]
      );

      const other=cents(row.other_amount);

      const classifications=
        row.other_cost_classifications||[];

      const classifiedAmounts=classifications.map(
        item=>cents(item.amount)
      );

      const classifiedTotal=
        classifiedAmounts.reduce<number>(
          (sum,amount)=>sum+(amount||0),0
        );

      if(
        other===null||
        classifiedAmounts.some(amount=>amount===null)||
        classifiedTotal!==other
      ){
        validationErrors.push(
          label+': Other costs must equal the total classified expenses.'
        );
      }

      if(classifications.some(
        item=>!item.category||
          !item.description.trim()||
          (cents(item.amount)||0)<=0
      )){
        validationErrors.push(
          label+': Complete the category, amount and description of each classified expense.'
        );
      }

      if(allocationAmounts[index]===0){
        validationErrors.push(
          label+': Enter a positive allocation or remove the allocation.'
        );
      }

      if(
        !row.distributor_invoice_confirmed||
        !row.invoice_details_confirmed||
        !row.equipment_information_confirmed
      ){
        validationErrors.push(
          label+': Complete the required confirmations.'
        );
      }

    });

  }

  async function submit(){
    if(!values||!state||busy)return;

    if(validationErrors.length){
      setError(validationErrors.join(' '));
      return;
    }

    setBusy(true);
    setError('');

    try{
      const result=await api<{status:string}>(endpoint,'POST',{
        expected_revision_id:state.current_revision_id,
        proposed_details:values.details,
        proposed_allocations:values.allocations,
        reason:reason.trim(),
      });

      if(
        result.status!=='AWAITING_INDEPENDENT_VERIFICATION'
      ){
        throw new Error(
          'Submission status could not be confirmed. Check the invoice status before trying again.'
        );
      }

      setMessage(
        'Correction successfully submitted to the CEO for independent verification. No further action is required from you at this time.'
      );

      setOpen(false);
      onChanged();

    }catch(reason){
      setError((reason as Error).message);
    }finally{
      setBusy(false);
    }
  }

  async function review(decision:'APPROVED'|'REJECTED'){
    if(!state?.pending_revision)return;

    const revision=state.pending_revision;

    setBusy(true);
    setError('');

    try{
      const payload=decision==='APPROVED'?{
        decision,
        expected_revision_sha256:revision.revision_sha256,
        original_examined:originalExamined,
        details_confirmed:detailsConfirmed,
        allocations_confirmed:allocationsConfirmed,
        notes,
      }:{
        decision,
        expected_revision_sha256:revision.revision_sha256,
        notes,
      };

      await api(
        endpoint+revision.revision_id+'/review/',
        'POST',
        payload,
      );

      setMessage(decision==='APPROVED'
        ?'Invoice correction approved.'
        :'Invoice correction returned to the Comptroller.'
      );

      setOpen(false);
      onChanged();

    }catch(reason){
      setError((reason as Error).message);
    }finally{
      setBusy(false);
    }
  }

  return <section style={{margin:'18px 0'}}>

    <button type="button"
      disabled={busy}
      onClick={()=>{
        setMessage('');
        setOpen(value=>!value);
      }}>
      {open?'Close invoice correction':
        actorRole==='COMPTROLLER'
          ?'Correct Invoice / Manage Allocations'
          :'Review Invoice Correction'}
    </button>

    {(message||retainedStatus)&&
      <div
        role="status"
        style={{
          margin:'12px 0',
          padding:12,
          borderLeft:'5px solid #087F75',
          background:'#F7F8F5',
          color:'#142B3B',
        }}>
        {message||retainedStatus}
      </div>}
    {error&&<p role="alert" className="error">{error}</p>}
    {open&&busy&&<p role="status">Processing invoice...</p>}

    {open&&state&&<>

      {state.blocked_reason&&
        <p role="status">{state.blocked_reason}</p>}

      <p>
        Original invoice: {state.original_filename}
        {' '}
        <a href={'/api/'+endpoint+'original/'}
          target="_blank"
          rel="noopener noreferrer">
          View original invoice
        </a>
      </p>

      {state.pending_revision&&<>

        <h3>
          {actorRole==='COMPTROLLER'
            ?'Awaiting CEO verification'
            :'Invoice correction awaiting your verification'}
        </h3>

        <p>{state.pending_revision.reason}</p>

        <details>
          <summary>Previous invoice information</summary>
          <ReviewValues
            values={state.pending_revision.previous_values}
            directory={state.project_directory}
          />
        </details>

        <h4>Proposed corrected information</h4>

        <ReviewValues
          values={state.pending_revision.proposed_values}
          directory={state.project_directory}
        />

        {state.review_available&&<>

          <label>
            <input type="checkbox"
              checked={originalExamined}
              onChange={event=>setOriginalExamined(
                event.target.checked
              )}/>
            I have reviewed the original invoice.
          </label>

          <label>
            <input type="checkbox"
              checked={detailsConfirmed}
              onChange={event=>setDetailsConfirmed(
                event.target.checked
              )}/>
            I confirm the corrected invoice information.
          </label>

          <label>
            <input type="checkbox"
              checked={allocationsConfirmed}
              onChange={event=>setAllocationsConfirmed(
                event.target.checked
              )}/>
            I confirm the project allocations and equipment.
          </label>

          <label>
            Review comments / reason for return
            <textarea value={notes}
              onChange={event=>setNotes(event.target.value)}/>
          </label>

          {error&&
            <div role="alert" className="error">
              <strong>Review not completed.</strong>
              <p>{error}</p>
            </div>}

          <button type="button"
            disabled={busy||!originalExamined||
              !detailsConfirmed||!allocationsConfirmed}
            onClick={()=>void review('APPROVED')}>
            Approve Invoice Correction
          </button>

          <button type="button" className="quiet"
            disabled={busy||!notes.trim()}
            onClick={()=>void review('REJECTED')}>
            Return for Correction
          </button>

        </>}

      </>}

      {state.correction_available&&values&&<fieldset
        disabled={busy}
        style={{border:'none',padding:0}}>

        {state.returned_correction&&
          <div className="management-review-6117A"
            role="status">

            <strong>Correction returned for revision</strong>

            <p>{state.returned_correction.return_reason}</p>

            <p>
              Your previous correction has been restored.
              Make the requested changes and resubmit.
            </p>

          </div>}

        <h3>Correct invoice information</h3>

        {([
          ['distributor_name','Distributor'],
          ['invoice_number','Invoice number'],
          ['invoice_date','Invoice date'],
          ['invoice_total','Invoice total'],
        ] as [keyof Details,string][]).map(([key,label])=>
          <label key={key}>
            {label}
            <input
              type={key==='invoice_date'?'date':'text'}
              inputMode={
                key==='invoice_total'?'decimal':undefined
              }
              value={values.details[key]}
              onChange={event=>updateDetails(
                key,event.target.value
              )}
            />
          </label>
        )}

        <h3>Manage project allocations</h3>

        {values.allocations.map((row,index)=>
          <section key={row.project_id}
            style={{
              border:'1px solid #829DAA',
              padding:14,
              marginBottom:14,
              borderRadius:6,
            }}>

            <h4>
              {projectLabel(
                row.project_id,state.project_directory
              )}
            </h4>

            {([
              ['equipment_amount','Equipment'],
              ['material_amount','Materials'],
              ['other_amount','Other costs'],
            ] as const).map(([key,label])=>
              <label key={key}>
                {label}
                <input inputMode="decimal"
                  value={row[key]}
                  onChange={event=>updateAllocation(
                    index,{[key]:event.target.value}
                  )}/>
              </label>
            )}

            <label>
              Allocation notes
              <textarea value={row.allocation_notes}
                onChange={event=>updateAllocation(
                  index,{allocation_notes:event.target.value}
                )}/>
            </label>

            <h4>Equipment identification</h4>

            {row.equipment_rows.map((equipment,equipmentIndex)=>
              <div key={equipmentIndex}>

                <label>
                  Model number
                  <input value={equipment.model_number}
                    onChange={event=>updateAllocation(
                      index,{
                        equipment_rows:row.equipment_rows.map(
                          (item,i)=>i===equipmentIndex
                            ?{...item,model_number:event.target.value}
                            :item
                        ),
                      }
                    )}/>
                </label>

                <label>
                  Serial numbers (one per line)
                  <textarea
                    value={equipment.serial_numbers.join('\n')}
                    onChange={event=>{
                      const serials=event.target.value.split('\n');
                      updateAllocation(index,{
                        equipment_rows:row.equipment_rows.map(
                          (item,i)=>i===equipmentIndex?{
                            ...item,
                            serial_numbers:serials,
                            quantity:serials.length,
                          }:item
                        ),
                      });
                    }}/>
                </label>

                <button type="button" className="quiet"
                  onClick={()=>{
                    const equipmentRows=row.equipment_rows.filter(
                      (_,i)=>i!==equipmentIndex
                    );
                    updateAllocation(index,{
                      equipment_rows:equipmentRows,
                      no_equipment_on_invoice:
                        equipmentRows.length===0,
                    });
                  }}>
                  Remove equipment
                </button>

              </div>
            )}

            <button type="button" className="quiet"
              onClick={()=>updateAllocation(index,{
                no_equipment_on_invoice:false,
                equipment_rows:[
                  ...row.equipment_rows,
                  {
                    quantity:1,
                    model_number:'',
                    serial_numbers:[''],
                  },
                ],
              })}>
              Add equipment
            </button>

            <h4>Classify other costs</h4>

            {(row.other_cost_classifications||[]).map(
              (classification,classificationIndex)=>
                <div key={classificationIndex}>

                  <label>
                    Expense category
                    <select value={classification.category}
                      onChange={event=>updateAllocation(index,{
                        other_cost_classifications:
                          (row.other_cost_classifications||[]).map(
                            (item,i)=>i===classificationIndex?{
                              ...item,category:event.target.value,
                            }:item
                          ),
                      })}>
                      <option value="">Select expense category</option>
                      {categories.map(([key,label])=>
                        <option key={key} value={key}>
                          {label}
                        </option>
                      )}
                    </select>
                  </label>

                  <label>
                    Amount
                    <input inputMode="decimal"
                      value={classification.amount}
                      onChange={event=>updateAllocation(index,{
                        other_cost_classifications:
                          (row.other_cost_classifications||[]).map(
                            (item,i)=>i===classificationIndex?{
                              ...item,amount:event.target.value,
                            }:item
                          ),
                      })}/>
                  </label>

                  <label>
                    Description
                    <input value={classification.description}
                      onChange={event=>updateAllocation(index,{
                        other_cost_classifications:
                          (row.other_cost_classifications||[]).map(
                            (item,i)=>i===classificationIndex?{
                              ...item,description:event.target.value,
                            }:item
                          ),
                      })}/>
                  </label>

                  <button type="button" className="quiet"
                    onClick={()=>updateAllocation(index,{
                      other_cost_classifications:
                        (row.other_cost_classifications||[]).filter(
                          (_,i)=>i!==classificationIndex
                        ),
                    })}>
                    Remove classification
                  </button>

                </div>
            )}

            <button type="button" className="quiet"
              onClick={()=>updateAllocation(index,{
                other_cost_classifications:[
                  ...(row.other_cost_classifications||[]),
                  {category:'',amount:'0.00',description:''},
                ],
              })}>
              Classify Other Expense
            </button>

            {([
              ['distributor_invoice_confirmed',
                'I confirm the original distributor invoice.'],
              ['invoice_details_confirmed',
                'I confirm the corrected invoice details.'],
              ['equipment_information_confirmed',
                'I confirm the equipment and allocation information.'],
            ] as const).map(([key,label])=>
              <label key={key}>
                <input type="checkbox"
                  checked={row[key]}
                  onChange={event=>updateAllocation(index,{
                    [key]:event.target.checked,
                  })}/>
                {label}
              </label>
            )}

            <p>
              Project allocation:
              {' '}
              {allocationAmounts[index]===null
                ?'Check amounts'
                :display(allocationAmounts[index]||0)}
            </p>

            <button type="button" className="quiet"
              onClick={()=>setValues(previous=>previous?{
                ...previous,
                allocations:previous.allocations.filter(
                  (_,i)=>i!==index
                ),
              }:previous)}>
              Remove Project Allocation
            </button>

          </section>
        )}

        <label>
          Allocate to another project
          <select value=""
            onChange={event=>{
              const project=state.project_directory.find(
                row=>row.id===event.target.value
              );
              if(project)addAllocation(project);
            }}>
            <option value="">Select customer / project</option>
            {state.project_directory.filter(
              project=>!values.allocations.some(
                row=>row.project_id===project.id
              )
            ).map(project=>
              <option key={project.id} value={project.id}>
                {project.customer_name+' - '+project.code}
              </option>
            )}
          </select>
        </label>

        <div className="management-summary-6117A">

          <div>
            <span>Invoice total</span>
            <strong>
              {total===null?'Check amount':display(total)}
            </strong>
          </div>

          <div>
            <span>Allocated</span>
            <strong>
              {allocated===null?'Check amounts':display(allocated)}
            </strong>
          </div>

          <div>
            <span>Remaining to allocate</span>
            <strong style={{
              color:remaining!==null&&remaining<0
                ?'#B91C1C':'#087F75',
            }}>
              {remaining===null?'Check amounts':display(remaining)}
            </strong>
          </div>

        </div>

        <label>
          Reason for correction
          <textarea value={reason}
            onChange={event=>setReason(event.target.value)}/>
        </label>

        {validationErrors.length>0&&
          <div role="status" className="management-review-6117A">
            <strong>Complete the following before submitting:</strong>
            <ul>
              {validationErrors.map((item,index)=>
                <li key={index}>{item}</li>
              )}
            </ul>
          </div>}

        {error&&
          <div role="alert" className="error">
            <strong>Correction not submitted.</strong>
            <p>{error}</p>
            <p>Your entered information has been retained.</p>
          </div>}

        <button type="button"
          disabled={busy||!reason.trim()||
            validationErrors.length>0}
          onClick={()=>void submit()}>
          {busy?'Submitting...':
            'Submit for Independent Verification'}
        </button>

      </fieldset>}

      {!state.pending_revision&&!state.correction_available&&
        !state.blocked_reason&&
        <p>No invoice correction is awaiting your action.</p>}

    </>}

  </section>;
}