type API=<T>(
  path:string,
  method?:string,
  data?:unknown,
)=>Promise<T>;


type PaymentAction={
  payment_id:string;
  project_id:string;
  project_code:string;
  customer_name:string;
  kind:string;
  payment_type:string;
  amount:string;
  received_date:string;
  reason:string;
  navigation_available:boolean;
};


type Inventory={
  report_scope:string;
  actor_role:string;
  read_only:boolean;
  inventory_complete:boolean;
  payment_verification_authorized:boolean;
  bank_confirmation_authorized:boolean;
  receipt_authorized:boolean;
  payment_records_checked:number;
  action_count:number;
  actions:PaymentAction[];
  review_required_count:number;
  review_required:PaymentAction[];
  awaiting_other_reviewer_count:number;
};


const uuid=
  /^[a-f0-9]{8}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{12}$/i;


function count(value:unknown):value is number{

  return typeof value==='number'&&
    Number.isSafeInteger(value)&&
    value>=0;
}


function text(value:unknown):value is string{

  return typeof value==='string'&&
    value.trim().length>0;
}


export async function customerPaymentSource6311(
  api:API,
  actorRole:string,
){

  const data=await api<Inventory>(
    'customer-payment-actions/'
  );

  if(
    !data||
    data.report_scope!=='AUTHORIZED_CUSTOMER_PAYMENT_ACTIONS'||
    data.actor_role!==actorRole||
    data.read_only!==true||
    data.inventory_complete!==true||
    data.payment_verification_authorized!==false||
    data.bank_confirmation_authorized!==false||
    data.receipt_authorized!==false||
    !count(data.payment_records_checked)||
    !count(data.action_count)||
    !count(data.review_required_count)||
    !count(data.awaiting_other_reviewer_count)||
    !Array.isArray(data.actions)||
    !Array.isArray(data.review_required)||
    data.action_count!==data.actions.length||
    data.review_required_count!==data.review_required.length||
    data.action_count+
      data.review_required_count+
      data.awaiting_other_reviewer_count>
      data.payment_records_checked
  ){
    throw new Error(
      'Customer payment action inventory requires review.'
    );
  }


  const seen=new Set<string>();

  for(const item of [
    ...data.actions,
    ...data.review_required,
  ]){

    if(
      !item||
      !uuid.test(item.payment_id)||
      !uuid.test(item.project_id)||
      seen.has(item.payment_id)||
      !text(item.customer_name)||
      !text(item.project_code)||
      !text(item.payment_type)||
      !text(item.reason)||
      typeof item.navigation_available!=='boolean'||
      !/^\d{4}-\d{2}-\d{2}$/.test(item.received_date)
    ){
      throw new Error(
        'Customer payment identification requires review.'
      );
    }

    seen.add(item.payment_id);

  }


  for(const item of data.actions){

    if(
      ![
        'VERIFY_PAYMENT',
        'CONFIRM_BANK_AVAILABILITY',
      ].includes(item.kind)||
      item.navigation_available!==true||
      !/^\d+\.\d{2}$/.test(item.amount)||
      Number(item.amount)<=0||
      !Number.isFinite(Number(item.amount))
    ){
      throw new Error(
        'Customer payment action details require review.'
      );
    }

  }


  if(data.review_required.some(
    item=>item.kind!=='REQUIRES_REVIEW'
  )){
    throw new Error(
      'Payment review classification differs.'
    );
  }


  const rows=data.actions.map(item=>({

    id:item.payment_id,

    label:
      (item.kind==='VERIFY_PAYMENT'
        ?'Verify customer payment'
        :'Confirm bank availability')+
      ' - '+item.customer_name,

    detail:
      item.project_code+' | '+
      item.payment_type+' | '+
      Number(item.amount).toLocaleString('en-US',{
        style:'currency',
        currency:'USD',
      })+' | Received '+item.received_date,

    destination:'customerPayments' as const,

    projectId:item.project_id,

  }));


  // A successfully identified discrepancy is an action,
  // not a failed source check.
  const reviewGroups=new Map<string,PaymentAction[]>();

  for(const item of data.review_required){

    const existing=reviewGroups.get(item.project_id);

    if(existing){

      if(
        existing[0].project_code!==item.project_code||
        existing[0].customer_name!==item.customer_name||
        existing[0].navigation_available!==item.navigation_available
      ){
        throw new Error(
          'Payment review project identity requires reconciliation.'
        );
      }

      existing.push(item);

    }else{

      reviewGroups.set(item.project_id,[item]);

    }

  }


  const reviewRows=[...reviewGroups.values()]
    .filter(group=>group[0].navigation_available)
    .map(group=>{

      const project=group[0];

      const reasons=[...new Set(
        group.map(item=>item.reason)
      )];

      return {

        id:'payment-review:'+project.project_id,

        label:'Review payment records - '+project.customer_name,

        detail:
          project.project_code+' | '+
          group.length+
          (group.length===1
            ?' payment record requires reconciliation. '
            :' payment records require reconciliation. ')+
          reasons.join(' '),

        destination:'customerPayments' as const,

        projectId:project.project_id,

      };

    });


  // Preserve unresolved exceptions when the existing
  // payment workspace cannot open the affected project.
  const unavailableGroups=[...reviewGroups.values()]
    .filter(group=>!group[0].navigation_available);

  const reviewNotes=unavailableGroups.map(group=>
    group[0].project_code+': '+
    [...new Set(group.map(item=>item.reason))].join(' ')+
    ' Direct project review is unavailable.'
  );


  const notes=[
    ...reviewNotes,
    ...(data.awaiting_other_reviewer_count>0
      ?[
        data.awaiting_other_reviewer_count+
        ' payment(s) awaiting another authorized reviewer.',
      ]
      :[]),
  ];


  return {

    name:'Customer payments',

    rows:[...reviewRows,...rows],

    unavailable:unavailableGroups.length>0,

    note:notes.length>0
      ?notes.join(' ')
      :undefined,

  };

}
