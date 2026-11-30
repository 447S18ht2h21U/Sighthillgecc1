type API=<T>(
  path:string,
  method?:string,
  data?:unknown,
)=>Promise<T>;


type CommercialRow={
  package_id:string;
  project_id:string;
  project_code:string;
  customer_name:string;
  msr_version:number;
  release_status:string;
  classification:string;
  blockers:string[];
};


type Inventory={
  report_scope:string;
  actor_role:string;
  read_only:boolean;
  inventory_complete:boolean;
  current_packages_checked:number;
  superseded_packages_excluded:number;
  action_count:number;
  actions:CommercialRow[];
  review_required_count:number;
  review_required:CommercialRow[];
  awaiting_other_reviewer_count:number;
  awaiting_correction_count:number;
  already_approved_count:number;
  approval_granted:boolean;
  sending_authorized:boolean;
  operational_signature_verified:boolean;
  installation_authorized:boolean;
};


const uuid=/^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;


function count(value:unknown):value is number{

  return typeof value==='number'&&
    Number.isSafeInteger(value)&&value>=0;

}


function validRow(
  row:CommercialRow,
  classification:string,
){

  return Boolean(
    row&&
    uuid.test(row.package_id)&&
    uuid.test(row.project_id)&&
    typeof row.project_code==='string'&&
    row.project_code.trim()&&
    typeof row.customer_name==='string'&&
    row.customer_name.trim()&&
    count(row.msr_version)&&
    row.msr_version>0&&
    (
      ['SENDING_REQUIRED',
       'SENDING_RECONCILIATION_REQUIRED',
       'SIGNATURE_REVIEW_REQUIRED',
       'ASSIGNMENT_REQUIRED'].includes(classification)
        ?row.release_status==='APPROVED'
        :['REVIEW_REQUIRED','REVOKED','BLOCKED']
          .includes(row.release_status)
    )&&
    row.classification===classification&&
    Array.isArray(row.blockers)&&
    row.blockers.every(b=>
      typeof b==='string'&&b.trim()
    )&&
    (
      classification==='APPROVAL_REQUIRED'
        ?row.blockers.length===0&&
          row.release_status!=='BLOCKED'
        :row.blockers.length>0
    )
  );

}


export async function executiveCommercialSource6335(
  api:API,
  actorRole:string,
){

  const value=await api<Inventory>(
    'executive-commercial-actions/'
  );

  if(
    !value||
    value.report_scope!=='EXECUTIVE_COMMERCIAL_ACTIONS'||
    value.actor_role!==actorRole||
    !['COMPTROLLER','CEO'].includes(actorRole)||
    value.read_only!==true||
    value.inventory_complete!==true||
    value.approval_granted!==false||
    value.sending_authorized!==false||
    value.operational_signature_verified!==false||
    value.installation_authorized!==false||
    !Array.isArray(value.actions)||
    !Array.isArray(value.review_required)||
    value.action_count!==value.actions.length||
    value.review_required_count!==value.review_required.length||
    ![
      value.current_packages_checked,
      value.superseded_packages_excluded,
      value.awaiting_other_reviewer_count,
      value.awaiting_correction_count,
      value.already_approved_count,
    ].every(count)||
    !value.actions.every(
      row=>validRow(row,'APPROVAL_REQUIRED')
    )||
    !value.review_required.every(
      row=>[
        'REQUIRES_REVIEW',
        'SENDING_REQUIRED',
        'SENDING_RECONCILIATION_REQUIRED',
        'SIGNATURE_REVIEW_REQUIRED',
        'ASSIGNMENT_REQUIRED',
      ].some(
        classification=>validRow(row,classification)
      )
    )||
    (
      value.action_count+
      value.review_required_count+
      value.awaiting_other_reviewer_count+
      value.awaiting_correction_count+
      value.already_approved_count
    )!==value.current_packages_checked
  ){

    throw new Error(
      'Commercial action inventory could not be verified.'
    );

  }

  const combined=[
    ...value.actions,
    ...value.review_required,
  ];

  if(
    new Set(combined.map(row=>row.package_id)).size
      !==combined.length||
    new Set(combined.map(row=>row.project_id)).size
      !==combined.length
  ){

    throw new Error(
      'Duplicate commercial actions require reconciliation.'
    );

  }

  const notes:string[]=[];

  if(value.awaiting_correction_count){

    notes.push(
      value.awaiting_correction_count+
      ' awaiting Sales Manager correction.'
    );

  }

  if(value.awaiting_other_reviewer_count){

    notes.push(
      value.awaiting_other_reviewer_count+
      ' awaiting another authorized reviewer.'
    );

  }

  return {
    name:'Commercial documents',
    unavailable:false,
    note:notes.join(' ')||undefined,
    rows:combined.map(row=>({
      id:'commercial:'+row.package_id,
      label:(
        row.classification==='APPROVAL_REQUIRED'
          ?'Commercial approval - '
          :row.classification==='SENDING_REQUIRED'
            ?'Complete commercial sending - '
            :row.classification==='SENDING_RECONCILIATION_REQUIRED'
              ?'Review commercial sending status - '
              :row.classification==='SIGNATURE_REVIEW_REQUIRED'
                ?'Review signed document evidence - '
                :row.classification==='ASSIGNMENT_REQUIRED'
                  ?'Assign Installation Manager - '
                  :'Commercial requirements - '
      )+row.customer_name,
      detail:[
        row.project_code,
        'MSR version '+row.msr_version,
        ...row.blockers,
      ].join(' | '),
      destination:'executiveCommercialReview' as const,
      projectId:row.package_id,
    })),
  };

}
