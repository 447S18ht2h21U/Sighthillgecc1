import React from 'react';

const classification7099='FICTIONAL_ACCEPTANCE_ONLY';

const authorityKeys7099=[
  'operational_signature_verified',
  'installation_authorized',
  'receipt_issuance_authorized',
  'customer_delivery_verified',
  'financial_posting_authorized',
  'project_completion_authorized',
] as const;

type AuthorityKey7099=typeof authorityKeys7099[number];

type Authority7099=Record<AuthorityKey7099,false>;

const booleanKeys7099=[
  'approved_record_eligible',
  'inspection_evidence_verified',
  'sandbox_certificate_verified',
  'fictional_full_payment_verified',
  'fictional_receipt_retained',
  'completion_evidence_verified',
] as const;

const statusLabels7099={
  APPROVED_RECORD_REQUIRED:
    'Approved project record required',
  CURRENT_REVISION_REQUIRES_REVIEW:
    'Current MSR revision requires review',
  COMPLETION_EVIDENCE_NOT_AVAILABLE:
    'Completion evidence not available',
  COMPLETION_EVIDENCE_REQUIRES_REVIEW:
    'Completion evidence requires review',
  FICTIONAL_COMPLETION_EVIDENCE_VERIFIED:
    'Fictional completion evidence verified',
} as const;

const receiptLabels7099={
  NOT_EVALUATED:
    'Receipt evidence not evaluated',
  RETAINED_RECEIPT_NOT_AVAILABLE:
    'Retained automatic Receipt not available',
  RECEIPT_EVIDENCE_REQUIRES_REVIEW:
    'Receipt evidence requires review',
  FICTIONAL_RECEIPT_VERIFIED_NOT_ISSUED:
    'Fictional Receipt verified and retained - not issued',
} as const;

type LifecycleStatus7099=keyof typeof statusLabels7099;

type ReceiptStatus7099=keyof typeof receiptLabels7099;

type LifecycleProject7099=Authority7099 & {
  project_id:string;
  project_code:string;
  classification:typeof classification7099;
  approved_record_eligible:boolean;
  inspection_evidence_verified:boolean;
  sandbox_certificate_verified:boolean;
  fictional_full_payment_verified:boolean;
  fictional_receipt_retained:boolean;
  completion_evidence_verified:boolean;
  status:LifecycleStatus7099;
  receipt_status:ReceiptStatus7099;
};

type Summary7099={
  projects_reviewed:number;
  approved_records:number;
  completion_evidence_verified:number;
  retained_receipts_verified:number;
  completion_evidence_unavailable:number;
};

export type DevelopmentLifecycle7099=Authority7099 & {
  available:boolean;
  read_only:true;
  development_only:true;
  classification:typeof classification7099;
  projects:LifecycleProject7099[];
  summary:Summary7099;
};

function object7099(
  value:unknown
):value is Record<string,unknown> {
  return (
    typeof value==='object'
    && value!==null
    && !Array.isArray(value)
  );
}

function require7099(condition:unknown):asserts condition {
  if(!condition){
    throw new Error(
      'Development lifecycle evidence could not be verified.'
    );
  }
}

function authority7099(value:Record<string,unknown>){
  return authorityKeys7099.every(
    key=>value[key]===false
  );
}

function validCount7099(value:unknown):value is number{
  return (
    typeof value==='number'
    && Number.isSafeInteger(value)
    && value>=0
  );
}

export function validateDevelopmentLifecycle7099(
  value:unknown,
  visibleProjectIds:ReadonlySet<string>,
):DevelopmentLifecycle7099|null {

  // Older compatible API responses may omit the projection.
  if(value===undefined || value===null){
    return null;
  }

  require7099(object7099(value));

  require7099(
    typeof value.available==='boolean'
    && value.read_only===true
    && value.development_only===true
    && value.classification===classification7099
    && authority7099(value)
    && Array.isArray(value.projects)
    && object7099(value.summary)
  );

  const summary=value.summary;

  const counts=[
    'projects_reviewed',
    'approved_records',
    'completion_evidence_verified',
    'retained_receipts_verified',
    'completion_evidence_unavailable',
  ] as const;

  require7099(
    counts.every(key=>validCount7099(summary[key]))
  );

  if(value.available===false){

    require7099(
      value.projects.length===0
      && counts.every(key=>summary[key]===0)
    );

    return null;
  }

  const seen=new Set<string>();

  const rows:LifecycleProject7099[]=[];

  for(const row of value.projects){

    require7099(object7099(row));

    require7099(
      typeof row.project_id==='string'
      && row.project_id.trim().length>0
      && typeof row.project_code==='string'
      && row.project_code.trim().length>0
      && row.classification===classification7099
      && authority7099(row)
      && booleanKeys7099.every(
        key=>typeof row[key]==='boolean'
      )
      && typeof row.status==='string'
      && Object.prototype.hasOwnProperty.call(
        statusLabels7099,row.status
      )
      && typeof row.receipt_status==='string'
      && Object.prototype.hasOwnProperty.call(
        receiptLabels7099,row.receipt_status
      )
    );

    require7099(
      visibleProjectIds.has(row.project_id)
      && !seen.has(row.project_id)
    );

    seen.add(row.project_id);

    const accepted=row as unknown as LifecycleProject7099;

    require7099(
      accepted.completion_evidence_verified
      ===(
        accepted.inspection_evidence_verified
        && accepted.sandbox_certificate_verified
        && accepted.fictional_full_payment_verified
      )
    );

    require7099(
      accepted.inspection_evidence_verified
        ===accepted.completion_evidence_verified
      && accepted.sandbox_certificate_verified
        ===accepted.completion_evidence_verified
      && accepted.fictional_full_payment_verified
        ===accepted.completion_evidence_verified
    );

    require7099(
      accepted.completion_evidence_verified
      ===(
        accepted.status
        ==='FICTIONAL_COMPLETION_EVIDENCE_VERIFIED'
      )
    );

    require7099(
      accepted.approved_record_eligible
      ===(
        accepted.status!=='APPROVED_RECORD_REQUIRED'
      )
    );

    require7099(
      accepted.fictional_receipt_retained
      ===(
        accepted.receipt_status
        ==='FICTIONAL_RECEIPT_VERIFIED_NOT_ISSUED'
      )
    );

    if(accepted.completion_evidence_verified){

      require7099(
        accepted.approved_record_eligible
        && accepted.receipt_status!=='NOT_EVALUATED'
      );

    }else{

      require7099(
        !accepted.fictional_receipt_retained
        && accepted.receipt_status==='NOT_EVALUATED'
      );
    }

    rows.push(accepted);
  }

  require7099(
    seen.size===visibleProjectIds.size
    && summary.projects_reviewed===rows.length
    && summary.approved_records===rows.filter(
      row=>row.approved_record_eligible
    ).length
    && summary.completion_evidence_verified===rows.filter(
      row=>row.completion_evidence_verified
    ).length
    && summary.retained_receipts_verified===rows.filter(
      row=>row.fictional_receipt_retained
    ).length
    && summary.completion_evidence_unavailable===rows.filter(
      row=>!row.completion_evidence_verified
    ).length
  );

  return {
    ...(value as unknown as DevelopmentLifecycle7099),
    projects:rows,
  };
}

export function DevelopmentLifecycleReview7099({
  lifecycle,
}:{
  lifecycle:DevelopmentLifecycle7099;
}){

  if(!lifecycle.available){
    return null;
  }

  const summary=lifecycle.summary;

  const metrics=[
    {
      label:'Projects reviewed',
      value:summary.projects_reviewed,
    },
    {
      label:'Approved project records',
      value:summary.approved_records,
    },
    {
      label:'Verified fictional completion evidence',
      value:summary.completion_evidence_verified,
    },
    {
      label:'Verified retained fictional Receipts',
      value:summary.retained_receipts_verified,
    },
    {
      label:'Completion evidence not established',
      value:summary.completion_evidence_unavailable,
    },
  ];

  return <section
    aria-label="Development Lifecycle Review"
    style={{
      border:'1px solid #829DAA',
      borderLeft:'6px solid #829DAA',
      borderRadius:8,
      background:'#FFFFFF',
      padding:18,
      margin:'18px 0',
    }}>

    <h2 style={{marginTop:0}}>
      Development Lifecycle Review
    </h2>

    <p style={{fontWeight:600,color:'#142B3B'}}>
      Fictional acceptance records only
    </p>

    <p className="muted">
      These verified test records are reported separately
      from operational milestones. They do not establish
      actual customer signatures, installation authority,
      Receipt issuance, customer delivery or financial
      posting authority.
    </p>

    <div style={{
      display:'grid',
      gridTemplateColumns:
        'repeat(auto-fit,minmax(min(100%,190px),1fr))',
      gap:12,
      margin:'16px 0',
    }}>

      {metrics.map(metric=><div
        key={metric.label}
        style={{
          padding:14,
          border:'1px solid #829DAA',
          borderRadius:6,
          background:'#F7F8F5',
        }}>

        <div style={{fontSize:13}}>
          {metric.label}
        </div>

        <strong style={{
          display:'block',
          fontSize:26,
          color:'#087F75',
          fontVariantNumeric:'tabular-nums',
          marginTop:6,
        }}>
          {metric.value}
        </strong>

      </div>)}

    </div>

    <details>

      <summary style={{
        cursor:'pointer',
        color:'#142B3B',
        fontWeight:600,
      }}>
        Review individual project evidence
        {' '}({summary.projects_reviewed})
      </summary>

      <div style={{
        display:'grid',
        gap:12,
        marginTop:16,
      }}>

        {lifecycle.projects.map(project=><article
          key={project.project_id}
          style={{
            border:'1px solid #829DAA',
            borderLeft:project.completion_evidence_verified
              ?'6px solid #087F75'
              :'6px solid #829DAA',
            borderRadius:6,
            padding:14,
          }}>

          <h3 style={{marginTop:0}}>
            {project.project_code}
          </h3>

          <p style={{
            color:project.completion_evidence_verified
              ?'#087F75'
              :'#142B3B',
            fontWeight:600,
          }}>
            {statusLabels7099[project.status]}
          </p>

          {project.completion_evidence_verified &&
            <p>
              Manager inspection evidence verified.
              Signed sandbox certificate retained.
              Full fictional payment independently confirmed.
            </p>}

          <p>
            {receiptLabels7099[project.receipt_status]}
          </p>

          {project.fictional_receipt_retained &&
            <p className="muted">
              No actual Receipt issuance or customer
              delivery has been established.
            </p>}

        </article>)}

      </div>

    </details>

  </section>;
}