import {NativeExpeditedDecisions7626} from './NativeExpeditedDecisions7626';
import {
  StructuredAddress7540,
  parseAddress7540,
  formatAddress7540,
  completeAddress7540,
} from './StructuredAddress7540';

import {EmployeePayroll7048} from './EmployeePayroll7048';
import {SharedProjectProfitability7002} from './SharedProjectProfitability7002';
import { TechnicianJobs6475 } from './TechnicianJobs6475';
import { ExecutiveCommercialReview6335 } from './ExecutiveCommercialReview6335';
import { ManagementAccountsPayable6218 } from './ManagementAccountsPayable6218';
import { ForecastEstimateManagement6200 } from './ForecastEstimateManagement6200';
import { ManagementProjectFinance6214 } from './ManagementProjectFinance6214';
import { CompensationPlans6170 } from './CompensationPlans6170';
import { FinancialManagementHome6113 } from './FinancialManagementHome6113';

import { InstallationReadinessWorklist5981 } from './InstallationReadinessWorklist5981';
import { UnifiedInstallationSchedule5979 } from './UnifiedInstallationSchedule5979';
import { InstallationManagerHome5968 } from './InstallationManagerHome5968';
import { InstallationManagerWorkQueue6477 } from './InstallationManagerWorkQueue6477';
import { DistributorInvoiceWorkspace6007 } from './DistributorInvoiceWorkspace6007';
import { TechnicianHome5966 } from './TechnicianHome5966';
import { SalesManagerHome5964 } from './SalesManagerHome5964';
import { SalesPricing5762 } from './SalesPricing5762';
import DraftHistory5697L, { type DraftHistoryResponse5697L } from './DraftHistory5697L';
import { FictionalFinalReceipt5647 } from './FictionalFinalReceipt5647';
import { FictionalInspectionReview5645 } from './FictionalInspectionReview5645';
import FictionalProjectJourney5519 from './FictionalProjectJourney5519';
import FictionalScenarioWorkspace5482 from './FictionalScenarioWorkspace5482';
import MSRRevisionSummary5354 from './MSRRevisionSummary5354';
import { SalesWorkspace5690 } from './SalesWorkspace5690';
import React, { useEffect, useState } from 'react';
import { createRoot } from 'react-dom/client';
import { ScopeWorkBuilder, inferPrimaryWorkCategory } from './ScopeWorkBuilder';
import { MaterialsChecklist5333 } from './MaterialsChecklist5333';
import './style.css';
import { SigningReview } from './SigningReview';
import { FictionalPaymentException5928 } from './FictionalPaymentException5928';
import {HistoricalPaymentException7083} from './HistoricalPaymentException7083';

import { SyntheticSignerAuthorization5415 } from './SyntheticSignerAuthorization5415';
import { DocusignSetup } from './DocusignSetup';
import { CompletionEnvelopeInspection } from './CompletionEnvelopeInspection';
import { ComptrollerInspectionReview5247 } from './ComptrollerInspectionReview5247';
import { AccountManagement } from './AccountManagement';
import { CustomerManagement } from './CustomerManagement';
import { CustomerSalesHistory5005 } from './CustomerSalesHistory5005';
import { APP_VERSION_LABEL } from './appVersion';
import { BrandedFooter } from './BrandedFooter';
import { ProjectBrowser } from './ProjectBrowser';
import { InspectionDraftWorkflow5189 } from './InspectionDraftWorkflow5189';
import { ProjectStatusDashboard } from './ProjectStatusDashboard';
import { InstallationScheduling } from './InstallationScheduling';
import { CompletionPreflightReview4586 } from './CompletionPreflightReview4586';
import { CustomerPayments4716 } from './CustomerPayments4716';
import { TechnicianAssignments } from './TechnicianAssignments';
import { AuditHistory } from './AuditHistory';
import { ContractorDirectory } from './ContractorDirectory';
import { PayrollWorkspacePreview4325 } from './PayrollWorkspacePreview4325';
import { ManagementProjectPayroll6193 } from './ManagementProjectPayroll6193';
import { OperationalWeeklyPayroll5465 } from './OperationalWeeklyPayroll5465';
import type { PayrollRole4325 } from './PayrollWorkspacePreview4325';
import { CorporateFinancialReports5457 } from './CorporateFinancialReports5457';
import { MarketingMSRDirectory } from './MarketingMSRDirectory';
import { VisibleMSRDirectory } from './VisibleMSRDirectory';
import { FictionalDocumentPreviews4525 } from './FictionalDocumentPreviews4525';
import { ApprovedMSRSource4530 } from './ApprovedMSRSource4530';
import { EquipmentCatalogEditor4534 } from './EquipmentCatalogEditor4534';
import { NamedProductCatalog4547 } from './NamedProductCatalog4547';
import type { EquipmentLine } from './EquipmentCatalogEditor4534';
type Person = {id:string;username:string;role:string;first_name?:string;last_name?:string};
function employeeLabel(person: Person): string {
  const fullName = [person.first_name, person.last_name]
    .filter(Boolean).join(' ').trim();
  return fullName ? `${fullName} (${person.username})` : person.username;
}
type Customer = {id:string;legal_name:string;billing_address:string;archived:boolean;primary_contact?:{id:string;name:string}|null};
type Line = {description:string;quantity:string};
type Snapshot = {description_of_work?:string;payment_method?:string;customer:string;contact:string;billing_address:string;project_location:string;scope:string;equipment:EquipmentLine[];materials:Line[];base_price:string;discount:string;tax:string;total_price:string;payment_option:string;payment_terms:string;commercial_notes:string;marketing_promotion?:boolean;financing_type?:string;customer_phone?:string;customer_email?:string;customer_age_category?:'ADULT_UNDER_65'|'AGE_65_OR_OLDER';customer_age_verified_by?:string;customer_age_verified_at?:string;confirm_customer_age?:boolean;
  installation_preference?: string;
  preferred_installation_date?: string;
  expedited_customer_explanation?: string;
  confirm_customer_authority?: boolean;
  customer_authority_confirmed?: boolean;
  customer_authority_recorded_by?: string;
  customer_authority_recorded_at?: string;
project_city?:string;project_state?:string;project_zip?:string};
type MSR = {source:string|null;created_at:string;created_by_name:string;created_by:string;prepared_by:string;id:string;number:number;status:string;snapshot:Snapshot;edit_sequence:number;revision_reason:string};
type Project = {id:string;code:string;location:string;state:string;customer:string;sales_associate:string;reviewer:string;current_approved:MSR|null;pending:MSR|null};
const FIELD_LABELS = {description_of_work:'Description of work',payment_method:'Intended payment method',customer:'Customer name',contact:'Customer Contact',billing_address:'Billing address',project_location:'Installation address',scope:'Scope of work',base_price:'Base price ($)',discount:'Discount ($)',tax:'Tax ($)',total_price:'Total price ($)',payment_terms:'Payment terms',commercial_notes:'Special Customer Arrangements / Notes',customer_phone:'Customer phone',customer_email:'Customer email',project_city:'Installation city',project_state:'Installation state',project_zip:'Installation ZIP'};
type PreparedDocument = {id:string;kind:string;msr_version:number;filename:string;download_url:string;status:string;created_at:string;renderer_version:string};
let token = '';
async function csrf(){ token = (await (await fetch('/api/csrf/')).json()).csrfToken; }


function employeeErrorMessage7545(
  value:unknown,
  status:number
):string {

  if(status===401){
    return 'Your session has ended. Sign in again before continuing.';
  }

  if(status===403){
    return 'You are not authorized to complete this action. Contact the employee responsible for this task.';
  }

  if(status===404){
    return 'This record is unavailable. Refresh your workspace and check the selected customer or project.';
  }

  if(status===409){
    return 'This record has changed. Refresh the project and review its current information before trying again.';
  }

  if(status>=500){
    return 'VERIDIAN could not complete this action. Contact your administrator before retrying.';
  }

  const messages:string[]=[];

  const labels:Record<string,string>={
    customer:'Customer',
    customer_phone:'Customer telephone',
    customer_email:'Customer email',
    customer_age_category:'Customer age',
    billing_address:'Billing address',
    project_location:'Installation address',
    project_city:'Installation city',
    project_state:'Installation state',
    project_zip:'Installation ZIP',
    description_of_work:'Scope of Work',
    payment_method:'Payment method',
    payment_option:'Payment arrangement',
    financing_type:'Financing option',
    total_price:'Total selling price',
    duplicate_reason:'Reason for a separate record',
    non_field_errors:'',
    detail:'',
    error:'',
    message:'',
  };

  function clean(message:string):string{

    return message
      .replace(
        /ErrorDetail\(string=(['"])(.*?)\1,\s*code=(['"])[^'"]*\3\)/g,
        '$2'
      )
      .trim();
  }

  function collect(
    entry:unknown,
    label='',
    depth=0
  ){

    if(depth>8)return;

    if(typeof entry==='string'){

      const message=clean(entry);

      if(!message)return;

      if(
        /traceback|sqlstate|integrityerror|operationalerror|file "[^"]+"/i
          .test(message)
      ){
        return;
      }

      messages.push(
        label?`${label}: ${message}`:message
      );

      return;
    }

    if(Array.isArray(entry)){

      entry.forEach(
        item=>collect(item,label,depth+1)
      );

      return;
    }

    if(entry&&typeof entry==='object'){

      Object.entries(entry).forEach(([key,item])=>{

        if(['code','status','traceback','exception'].includes(key))
          return;

        const friendly=labels[key]??
          key.replaceAll('_',' ');

        collect(
          item,
          friendly||label,
          depth+1
        );
      });
    }
  }

  collect(value);

  const unique=[...new Set(messages)];

  if(unique.length){

    return unique.join(' ');
  }

  return 'VERIDIAN could not complete this action. Check the information you entered or contact the responsible manager.';
}

async function api<T>(path:string, method='GET', data?:unknown):Promise<T>{
  const response = await fetch(`/api/${path}`,{method,headers:{'Content-Type':'application/json','X-CSRFToken':token},body:data===undefined?undefined:JSON.stringify(data)});
  const contentType = response.headers.get('content-type') || '';
  const unexpectedResponse =
    'The server returned an unexpected response. ' +
    'Check the current records before trying again. ' +
    `HTTP status: ${response.status}.`;

  if (!contentType.toLowerCase().includes('application/json')) {
    throw new Error(unexpectedResponse);
  }

  let body: unknown;
  try {
    body = await response.json();
  } catch {
    throw new Error(unexpectedResponse);
  }

  if (!response.ok) {
    if (response.status === 400 && Array.isArray(body)) {
      const messages = body.filter(
        (item): item is string =>
          typeof item === 'string' && item.trim().length > 0
      );
      if (messages.length === body.length && messages.length > 0) {
        throw new Error(
          employeeErrorMessage7545(messages,response.status)
        );
      }
    }
    if (body === null || typeof body !== 'object' || Array.isArray(body)) {
      throw new Error(
        employeeErrorMessage7545(body,response.status)
      );
    }

    throw new Error(
      employeeErrorMessage7545(body,response.status)
    );
  }

  return body as T;
}


function deriveCommercialWorkType7539(
  scope:string,
  previous?:string
):string {

  const category=inferPrimaryWorkCategory(scope);

  switch(category){

    case 'Replacing existing equipment':
      return 'Remove existing equipment and replace with new equipment';

    case 'New installation':
      return 'New installation';

    case 'Service':
    case 'Repair':
      return 'Service and maintenance of existing equipment';

    default:
      return previous||'';
  }
}

function completeDraftAddress(data: Snapshot): Snapshot {

  const address=parseAddress7540(
    data.project_location||''
  );

  if(!address)return data;

  const city=data.project_city||address.city;
  const state=data.project_state||address.state;
  const zip=data.project_zip||address.zip;

  if(
    city.trim().toLowerCase()!==address.city.toLowerCase()||
    state.trim().toUpperCase()!==address.state||
    zip.trim()!==address.zip
  ){
    return data;
  }

  return {
    ...data,
    project_location:address.street,
    project_city:city,
    project_state:state,
    project_zip:zip,
  };
}

type MSRStep5696D =
  'customer'|'scope'|'equipment'|'pricing'|'review'|'documents';

const MSR_STEPS_5696D: {
  id:MSRStep5696D;
  label:string;
}[] = [
  {id:'customer',label:'1. Customer'},
  {id:'scope',label:'2. Scope of Work'},
  {id:'equipment',label:'3. Equipment'},
  {id:'pricing',label:'4. Pricing'},
  {id:'review',label:'5. Review'},
  {id:'documents',label:'6. Documents & Signing'},
];


function msrGroup5696G(key:string):MSRStep5696D {
  if ([
    'customer','contact','billing_address','project_location',
    'customer_phone','customer_email','project_city',
    'project_state','project_zip'
  ].includes(key)) return 'customer';
  if (key==='scope'||key==='description_of_work') return 'scope';
  if (key==='base_price') return 'equipment';
  return 'pricing';
}

function App(){
 const [msrSameBilling7541,setMsrSameBilling7541]=useState(false);

 const [sameBilling7540,setSameBilling7540]=useState(true);

 const [user,setUser]=useState<Person|null>(null), [ready,setReady]=useState(false), [error,setError]=useState(''), [busy,setBusy]=useState(false);
 const [customers,setCustomers]=useState<Customer[]>([]), [people,setPeople]=useState<Person[]>([]), [projectRefresh,setProjectRefresh]=useState(0), [selected,setSelected]=useState<Project|null>(null);
 const [msrFeedback,setMsrFeedback]=useState('');
 const [managerCorrection7515,setManagerCorrection7515]=
   useState(false);
 const [showSalesInstructions5723,setShowSalesInstructions5723]=useState(false);
 const [msrStep5696D,updateMsrStep7511]=
   useState<MSRStep5696D>('customer');

 function setMsrStep5696D(step:MSRStep5696D){
   setMsrFeedback('');
   setError('');
   updateMsrStep7511(step);
 }
 const [msrSavedBaseline5696D,setMsrSavedBaseline5696D]=
   useState('');

 const [snapshot,setSnapshot]=useState<Snapshot|null>(null), [reason,setReason]=useState(''), [history,setHistory]=useState<MSR[]>([]);

  const msrHasUnsavedChanges7511 =
    Boolean(snapshot) &&
    JSON.stringify(snapshot)!==msrSavedBaseline5696D;

  useEffect(()=>{
    if(
      msrHasUnsavedChanges7511 &&
      msrFeedback==='Draft saved successfully.'
    ){
      setMsrFeedback('');
    }
  },[msrHasUnsavedChanges7511,msrFeedback]);
 const [documents,setDocuments]=useState<PreparedDocument[]>([]);
 const [primaryWorkCategory,setPrimaryWorkCategory]=useState('');
 const [panel,setPanel]=useState<'financialManagementHome'|'installationManagerHome'|'managerPayments'|'managerEquipment'|'technicianHome'|'managerHome'|'salesWorkspace'|'projects'|'dashboard'|'installation'|'customer'|'project'|'accounts'|'customers'|'audit'|'completionInspection'|'technicianAssignments'|'contractorDirectory'|'marketingMsrs'|'visibleMsrs' | 'productCatalog' | 'customerPayments'|'salesHistory'|'financialReports'|'payrollPreview'|'compensationPlans'|'projectCompletionReview'|'projectProfitability'|'forecastEstimateReview'|'accountsPayable'|'executiveCommercialReview'>('projects');
  const [installationTask5968,setInstallationTask5968]=
    useState<'readiness'|'scheduling'|'inspections'>('readiness');
  const [scheduleTab5968,setScheduleTab5968]=
    useState<'dates'|'assignments'>('dates');
  const [assignmentProject5971,setAssignmentProject5971]=useState('');
  const [assignmentDate5971,setAssignmentDate5971]=useState('');

  const [projectCustomerId,setProjectCustomerId]=useState('');

  const [projectStreet5676,setProjectStreet5676]=useState('');
  const [projectCity5676,setProjectCity5676]=useState('');
  const [projectState5676,setProjectState5676]=useState('');
  const [projectZip5676,setProjectZip5676]=useState('');


  const [customerDraftName5669,setCustomerDraftName5669]=useState('');
  const [customerDuplicateReason5669,setCustomerDuplicateReason5669]=useState('');
  const [customerDuplicateResult5669,setCustomerDuplicateResult5669]=useState<{
    name:string;
    possible_customer_match:boolean;
    company_project_match:boolean;
    restricted_projects_exist:boolean;
    visible_projects:{
      id:string;code:string;location:string;state:string
    }[];
    more_visible_projects:boolean;
  }|null>(null);
  const [customerDuplicateChecked5669,setCustomerDuplicateChecked5669]=useState('');
  const [customerDuplicateBusy5669,setCustomerDuplicateBusy5669]=useState(false);
  const [customerDuplicateError5669,setCustomerDuplicateError5669]=useState('');
  const customerDuplicateReady5669 =
    customerDraftName5669.trim().length<2 ||
    (customerDuplicateChecked5669===customerDraftName5669.trim() &&
     !customerDuplicateBusy5669 && !customerDuplicateError5669);
  const customerDuplicateMatch5669 =
    customerDuplicateReady5669 &&
    Boolean(customerDuplicateResult5669?.possible_customer_match);


  const [projectHistory5664,setProjectHistory5664]=useState<
    {id:string;code:string;location:string;state:string}[]
  >([]);
  const [projectHistoryChecked5664,setProjectHistoryChecked5664]=useState('');
  const [projectHistoryLoading5664,setProjectHistoryLoading5664]=useState(false);
  const [projectHistoryError5664,setProjectHistoryError5664]=useState('');

  const [customerPath,setCustomerPath]=useState<'new'|'existing'>('new');
  const [workflowIntent,setWorkflowIntent]=useState<'none'|'completion'>('none');
  const [installationFocusId,setInstallationFocusId]=useState<string | null>(null);
  const [installationFictionalFocus6816, setInstallationFictionalFocus6816] = useState('');
  const [evidenceProjectId,setEvidenceProjectId]=useState('');
 async function run(job:()=>Promise<void>){setBusy(true);setError('');try{await job();}catch(e){setError((e as Error).message);}finally{setBusy(false);}}
 async function load(){
  const c:Customer[]=[];
  // Read every authorized active-customer page so project creation is not limited to the first 50.
  let page=1;
  while(true){const batch=await api<{results:Customer[];next:string|null}>(`customers/?status=ACTIVE&page=${page}`);c.push(...batch.results);if(!batch.next)break;page++;}
  const d=await api<Person[]>('directory/');
  setCustomers(c);setPeople(d);setProjectRefresh(n=>n+1);
 }
 useEffect(()=>{void (async()=>{await csrf();try{const actor=await api<Person>('me/');if(['SALES_ASSOCIATE','SALES_MANAGER','COMPTROLLER'].includes(actor.role)){await load();setPanel(actor.role==='SALES_ASSOCIATE'
      ?'salesWorkspace'
      :actor.role==='SALES_MANAGER'?'managerHome':'financialManagementHome');}else if(actor.role==='MARKETING'){setPanel('marketingMsrs');}else{setPanel(
      actor.role==='INSTALLATION_MANAGER'?'installationManagerHome':
      actor.role==='TECHNICIAN'?'technicianHome':actor.role==='CEO'?'financialManagementHome':'dashboard'
    );}setUser(actor);}catch{/* A signed-out browser opens the login form. */}finally{setReady(true);}})();},[]);
 useEffect(()=>{
  if(!user)return;
  let last=0;
  const ping=()=>{if(Date.now()-last>60000){last=Date.now();void api('activity/','POST',{}).catch(()=>{setError('Your session expired. Sign in again.');setUser(null);});}};
  window.addEventListener('pointerdown',ping);window.addEventListener('keydown',ping);
  return()=>{window.removeEventListener('pointerdown',ping);window.removeEventListener('keydown',ping);};
 },[user]);
 useEffect(()=>{
  let cancelled=false;setDocuments([]);
  if(selected?.id&&user&&['SALES_ASSOCIATE','SALES_MANAGER','COMPTROLLER'].includes(user.role))void api<PreparedDocument[]>(`projects/${selected.id}/documents/`).then(d=>{if(!cancelled)setDocuments(d);}).catch(e=>{if(!cancelled)setError((e as Error).message);});
  return()=>{cancelled=true;};
 },[selected?.id,user?.id]);

 useEffect(()=>{
   let cancelled=false;
   setProjectHistory5664([]);
   setProjectHistoryChecked5664('');
   setProjectHistoryError5664('');

   if(panel!=='project'||!projectCustomerId){
     setProjectHistoryLoading5664(false);
     return()=>{cancelled=true;};
   }

   setProjectHistoryLoading5664(true);

   void (async()=>{
     try{
       const found: {id:string;code:string;location:string;state:string}[]=[];
       let page=1;
       while(true){
         if(page>50) throw new Error(
           'Customer project history exceeds the review limit.'
         );
         const params=new URLSearchParams({
           customer:projectCustomerId,
           page:String(page)
         });
         const result=await api<{
           next:string|null;
           results:{id:string;code:string;location:string;state:string}[];
         }>(`projects/?${params.toString()}`);

         if(cancelled)return;
         found.push(...result.results);
         if(!result.next)break;
         page++;
       }
       if(!cancelled){
         setProjectHistory5664(found);
         setProjectHistoryChecked5664(projectCustomerId);
       }
     }catch(e){
       if(!cancelled){
         setProjectHistoryError5664((e as Error).message);
       }
     }finally{
       if(!cancelled)setProjectHistoryLoading5664(false);
     }
   })();

   return()=>{cancelled=true;};
 },[panel,projectCustomerId]);


 useEffect(()=>{
   const name=customerDraftName5669.trim();
   let cancelled=false;
   setCustomerDuplicateResult5669(null);
   setCustomerDuplicateChecked5669('');
   setCustomerDuplicateError5669('');

   if(panel!=='customer'||name.length<2){
     setCustomerDuplicateBusy5669(false);
     return()=>{cancelled=true;};
   }

   setCustomerDuplicateBusy5669(true);
   const timer=window.setTimeout(()=>{
     void api<{
       name:string;
       possible_customer_match:boolean;
       company_project_match:boolean;
       restricted_projects_exist:boolean;
       visible_projects:{
         id:string;code:string;location:string;state:string
       }[];
       more_visible_projects:boolean;
     }>('customer-duplicate-lookup/?name='+encodeURIComponent(name))
       .then(result=>{
         if(cancelled)return;
         setCustomerDuplicateResult5669(result);
         setCustomerDuplicateChecked5669(name);
       })
       .catch(e=>{
         if(!cancelled)setCustomerDuplicateError5669((e as Error).message);
       })
       .finally(()=>{
         if(!cancelled)setCustomerDuplicateBusy5669(false);
       });
   },350);

   return()=>{
     cancelled=true;
     window.clearTimeout(timer);
   };
 },[panel,customerDraftName5669]);

 function choose(p:Project){
  setManagerCorrection7515(false);
  setMsrFeedback('');
  setSelected(p);
  const pending = p.pending;
  const customerRecord = customers.find(c => c.id === p.customer);
  const draft = pending?.snapshot;
  const editableDraft = draft && ['DRAFT','REJECTED'].includes(pending!.status)
    ? completeDraftAddress({
        ...draft,
        contact: draft.contact ||
          customerRecord?.primary_contact?.name || '',
      })
    : draft;
  setMsrSameBilling7541(Boolean(
    editableDraft&&
    parseAddress7540(editableDraft.billing_address||'')&&
    formatAddress7540({
      street:editableDraft.project_location||'',
      city:editableDraft.project_city||'',
      state:editableDraft.project_state||'',
      zip:editableDraft.project_zip||'',
    }).toLowerCase()===
    editableDraft.billing_address.trim().toLowerCase()
  ));
  setSnapshot(editableDraft ?? null);
  setMsrSavedBaseline5696D(JSON.stringify(editableDraft ?? null));
  setReason('');
  setHistory([]);
  const first = p.pending?.snapshot.equipment.find(
    line => 'category_of_work' in line
  );
  setPrimaryWorkCategory(
    inferPrimaryWorkCategory(p.pending?.snapshot.scope ?? '') ||
    (first && 'category_of_work' in first
      ? first.category_of_work : '')
  );
}
  function reviewDashboardInstallation(id:string) {
    setInstallationTask5968('readiness');
    setInstallationFocusId(id);
    setPanel('installation');
  }
 async function refresh(id?:string){await load();if(id){const p=await api<Project>(`projects/${id}/`);choose(p);}}
  // Always open the complete, current project from Django.
  // List rows are for browsing, not the MSR editing source of truth.
  async function openProjectDetail(id:string) {
    const project = await api<Project>(`projects/${id}/`);
    choose(project);
    setPanel('projects');
  }
  async function openDashboardProject(id:string) {
    if (!user || !['SALES_ASSOCIATE','SALES_MANAGER','COMPTROLLER'].includes(user.role)) return;
    await run(() => openProjectDetail(id));
  }
 const confirmationItems6793 = [
   ['customer_contact_confirmed',
    'I have spoken directly with the customer and confirmed their contact information.'],
   ['scope_of_work_confirmed',
    'The customer agrees to the proposed Scope of Work.'],
   ['price_and_payment_terms_confirmed',
    'The customer agrees to the selling price and payment terms.'],
   ['customer_signing_authority_confirmed',
    'The customer confirms that they have authority to sign the agreement for this project.'],
   ['msr_contents_approved',
    'I have reviewed the MSR and approve its contents.'],
 ] as const;

 const [customerConfirmations6793,setCustomerConfirmations6793] =
   useState<Record<string,boolean>>({});

 const [confirmationErrors6793,setConfirmationErrors6793] =
   useState(false);

 useEffect(()=>{
   setCustomerConfirmations6793({});
   setConfirmationErrors6793(false);
 },[
   selected?.id,
   selected?.pending?.id,
   selected?.pending?.edit_sequence,
   user?.id,
 ]);

 async function change(action:string){
   if(!selected?.pending)return;

   const routineApproval =
     action==='approve' && user?.role==='SALES_MANAGER';

   if(routineApproval){
     const missing=confirmationItems6793.filter(
       ([key])=>customerConfirmations6793[key]!==true
     );

     if(missing.length){
       setConfirmationErrors6793(true);
       const first=document.getElementById(
         'approval-6793-'+missing[0][0]
       );
       first?.scrollIntoView({block:'center'});
       first?.focus();
       return;
     }
   }

   setMsrFeedback('');

   await api(
     `msrs/${selected.pending.id}/transition/`,
     'POST',
     {
       action,
       expected_sequence:selected.pending.edit_sequence,
       snapshot,
       reason,
       ...(routineApproval
         ?{customer_confirmations:customerConfirmations6793}
         :{}),
     }
   );

   await refresh(selected.id);

   if(action==='edit'){
     setMsrFeedback('Draft saved successfully.');
   }

   if(routineApproval){
     setMsrFeedback(
       'MSR approved. VERIDIAN automatically prepares the required commercial documents for independent CEO or Comptroller approval. Check document responsibilities for preparation status. No documents have been sent to the customer.'
     );
   }
 }

 function returnHome5726(){
   if(busy) return;

   if(panel==='projects' && selected && snapshot &&
      JSON.stringify(snapshot)!==msrSavedBaseline5696D &&
      !window.confirm(
        'You have unsaved Master Sales Record changes. ' +
        'Return Home without saving them?'
      )) return;

   const destination: typeof panel =
     user?.role==='INSTALLATION_MANAGER' ? 'installationManagerHome' :
     user?.role==='TECHNICIAN' ? 'technicianHome' :
     user?.role==='SALES_ASSOCIATE' ? 'salesWorkspace' :
     user?.role==='SALES_MANAGER' ? 'managerHome' :

     ['COMPTROLLER','CEO'].includes(user?.role??'')
       ? 'financialManagementHome' :
     user?.role==='MARKETING' ? 'marketingMsrs' :
     'dashboard';

   setSelected(null);
   setInstallationFocusId(null);
   setWorkflowIntent('none');
   setMsrFeedback('');
   setError('');
   setPanel(destination);
 }

 

 useEffect(()=>{

   if(panel!=='project'||!projectCustomerId)return;

   const customer=customers.find(
     item=>item.id===projectCustomerId
   );

   const billing=parseAddress7540(
     customer?.billing_address||''
   );

   if(!billing||!completeAddress7540(billing)){

     setSameBilling7540(false);
     setProjectStreet5676('');
     setProjectCity5676('');
     setProjectState5676('');
     setProjectZip5676('');
     return;
   }

   setSameBilling7540(true);

   setProjectStreet5676(billing.street);
   setProjectCity5676(billing.city);
   setProjectState5676(billing.state);
   setProjectZip5676(billing.zip);

 },[panel,projectCustomerId]);

if(!ready)return <main><p>Opening workspace...</p></main>;
 if(!user)return <main className="login"><div className="gecc-login-identity"><strong><span className="gecc-login-line">Green Energy</span><span className="gecc-login-line">Contracting Corporation</span></strong><span>Business Operations &amp; Management System</span></div><h1>Sign in</h1><form onSubmit={e=>{e.preventDefault();const f=new FormData(e.currentTarget);void run(async()=>{await csrf();await api('dev-login/','POST',Object.fromEntries(f));await csrf();const actor=await api<Person>('me/');if(['SALES_ASSOCIATE','SALES_MANAGER','COMPTROLLER'].includes(actor.role)){await load();setPanel(actor.role==='SALES_ASSOCIATE'
      ?'salesWorkspace'
      :actor.role==='SALES_MANAGER'?'managerHome':'financialManagementHome');}else if(actor.role==='MARKETING'){setPanel('marketingMsrs');}else{setPanel(
      actor.role==='INSTALLATION_MANAGER'?'installationManagerHome':
      actor.role==='TECHNICIAN'?'technicianHome':actor.role==='CEO'?'financialManagementHome':'dashboard'
    );}setUser(actor);});}}><label>Username<input name="username" autoComplete="username" required/></label><label>Password<input name="password" type="password" autoComplete="current-password" required/></label><button disabled={busy}>Sign in</button></form>{error&&<p role="alert" className="error">{error}</p>}<div className="login-bottom"><div className="login-product-brand">VERIDIAN</div><p className="login-platform-tagline">Integrated Business Platform</p><p className="login-environment">Local Development Environment</p><div className="login-credit-bar"><BrandedFooter versionLabel={APP_VERSION_LABEL} /></div></div></main>;
 const managerCanCorrect=Boolean(
    selected?.pending?.status==='SUBMITTED' &&
    (user.role==='COMPTROLLER' ||
      (user.role==='SALES_MANAGER' &&
       selected.reviewer===user.id))
  );
  const editable=selected?.state!=='CANCELLED' && selected?.pending &&
    (['DRAFT','REJECTED'].includes(selected.pending.status) ||
     managerCanCorrect);
 const approver=['SALES_MANAGER','COMPTROLLER'].includes(user.role);
   const ageVerificationReady = Boolean(
    snapshot &&
    (
      snapshot.customer_age_category==='ADULT_UNDER_65' ||
      snapshot.customer_age_category==='AGE_65_OR_OLDER'
    ) &&
    (
      snapshot.confirm_customer_age===true ||
      (
        snapshot.customer_age_verified_by &&
        snapshot.customer_age_verified_at
      )
    )
  );

  const commercialFieldsReady7469 = Boolean(
    snapshot &&
    [
      'New installation',
      'Remove existing equipment and replace with new equipment',
      'Service and maintenance of existing equipment',
    ].includes(snapshot.description_of_work??'') &&
    [
      'EFT',
      'cash',
      "cashier's check",
    ].includes(snapshot.payment_method??'')
  );

  const submitPaymentReady = Boolean(
   snapshot?.financing_type &&
   ['50_PERCENT_DEPOSIT', '100_PERCENT_COMPLETION'].includes(
     snapshot.payment_option
   ) &&
   snapshot.payment_terms.trim()
 );

 const msrSectionIssues7541=(
   step:MSRStep5696D
 ):string[]=>{

   if(!snapshot)return ['Open the Master Sales Record.'];

   const issues:string[]=[];

   if(step==='customer'){

     if(!snapshot.customer.trim())
       issues.push('Enter the customer name.');

     if(!snapshot.contact.trim())
       issues.push('Enter the customer contact name.');

     if(!(snapshot.customer_phone??'').trim())
       issues.push('Enter the customer telephone number.');

     if(!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(
       (snapshot.customer_email??'').trim()
     ))
       issues.push('Enter a valid customer email address.');

     if(!parseAddress7540(snapshot.billing_address||''))
       issues.push('Complete the billing street, city, state and ZIP.');

     if(!completeAddress7540({
       street:snapshot.project_location||'',
       city:snapshot.project_city||'',
       state:snapshot.project_state||'',
       zip:snapshot.project_zip||'',
     }))
       issues.push('Complete the installation address.');

     if(!ageVerificationReady)
       issues.push('Confirm the customer age category.');

     if(!['EARLY_SERVICE','NORMAL_SERVICE']
         .includes(snapshot.installation_preference??''))
       issues.push('Choose the customer installation preference.');

     if(snapshot.installation_preference==='EARLY_SERVICE'&&
       !snapshot.preferred_installation_date)
       issues.push('Choose the requested installation date.');

     if(!(
       snapshot.confirm_customer_authority===true||
       (
         snapshot.confirm_customer_authority!==false&&
         snapshot.customer_authority_confirmed===true&&
         snapshot.customer_authority_recorded_by===selected?.sales_associate
       )
     ))
       issues.push('Confirm customer signing authority.');

   }

   if(step==='scope'){

     if(!snapshot.scope.trim())
       issues.push('Select or describe the Scope of Work.');

     if(!snapshot.description_of_work?.trim())
       issues.push('Confirm the commercial work classification.');

   }

   if(step==='pricing'){

     if(!snapshot.financing_type)
       issues.push('Choose the project financing option.');

     if(!submitPaymentReady)
       issues.push('Choose an authorized payment arrangement and payment terms.');

     if(!['EFT','cash',"cashier's check"].includes(
       snapshot.payment_method||''
     ))
       issues.push('Choose the intended payment method.');

     if(!(Number(snapshot.total_price)>0))
       issues.push('Enter a total project price greater than $0.');

   }

   return issues;
 };


 if(
  panel==='executiveCommercialReview'&&
  ['COMPTROLLER','CEO'].includes(user.role)
){
  return <>

    <header>
      <div className="brand">
        VERIDIAN
        <span>Business Operations &amp; Management System</span>
      </div>
      <div>
        {user.username}
        {' '}
        <span className="badge">
          {user.role.replaceAll('_',' ')}
        </span>
      </div>
    </header>

    <main className="financial-page-6104">

      <ExecutiveCommercialReview6335
        key={user.id+':'+evidenceProjectId}
        packageId={evidenceProjectId}
        actorId={user.id}
        actorRole={user.role}
        api={api}
        onBack={returnHome5726}
      />

      <BrandedFooter versionLabel={APP_VERSION_LABEL}/>

    </main>

  </>;
}

 if (
    panel==='financialManagementHome' &&
    ['COMPTROLLER','CEO'].includes(user.role)
  ) {
    return <>
      <header><div className="brand">VERIDIAN <span>Business Operations &amp; Management System</span></div><div>{user.username} <span className="badge">{user.role.replaceAll('_',' ')}</span><button className="quiet" onClick={()=>void run(async()=>{await api('logout/','POST',{});setUser(null);setSelected(null);setInstallationFocusId(null);setPanel('projects');})}>Sign out</button></div></header>
      <main className="financial-page-6104">
        {error&&<div role="alert" className="error">{error}</div>}



        {user.role==='COMPTROLLER'&&
          <NativeExpeditedDecisions7626
            key={user.id+':expedited-decisions'}
            api={api}
            actorRole={user.role}
          />
        }

        <FinancialManagementHome6113
          key={user.id}
          api={api}
          actorRole={user.role}
          onNavigate={(destination,projectId)=>{
            setSelected(null);
            setInstallationFocusId(null);
            setEvidenceProjectId(projectId||'');
            setWorkflowIntent('none');
            setError('');
            setPanel(destination);
          }}
          onPayments={projectId=>{
            setEvidenceProjectId(projectId);
            setPanel('customerPayments');
          }}
        />

        <BrandedFooter versionLabel={APP_VERSION_LABEL}/>
      </main>
    </>;
  }

  if (
    (panel==='projectCompletionReview'||
      panel==='projectProfitability') &&
    ['COMPTROLLER','CEO'].includes(user.role)
  ) {
    return <>
      <header>
        <div className="brand">
          VERIDIAN <span>Business Operations &amp; Management System</span>
        </div>

        <div>
          {user.username}{' '}
          <span className="badge">
            {user.role.replaceAll('_',' ')}
          </span>

          <button className="quiet"
            onClick={()=>void run(async()=>{
              await api('logout/','POST',{});
              setUser(null);
              setSelected(null);
              setInstallationFocusId(null);
              setEvidenceProjectId('');
              setPanel('projects');
            })}>
            Sign out
          </button>
        </div>
      </header>

      <main className="financial-page-6104">
        <h1>
          {panel==='projectCompletionReview'
            ?'Project Completion Review'
            :'Project Profitability'}
        </h1>

        <nav className="financial-nav-6104"
          aria-label="Management navigation">
          <button type="button"
            disabled={busy}
            onClick={returnHome5726}>
            Home
          </button>
        </nav>

        {error&&<div role="alert" className="error">
          {error}
        </div>}

        {panel==='projectProfitability'&&
          <SharedProjectProfitability7002
            key={user.id+':profitability'}
            api={api}
            initialProjectId={evidenceProjectId}
            onProjectChange={setEvidenceProjectId}
          />
        }

        <ManagementProjectFinance6214
          key={user.id+':'+panel+':'+
            (panel==='projectProfitability'?evidenceProjectId:'')}
          api={api}
          workspace={panel}
          initialProjectId={evidenceProjectId}
          sharedProjectId={
            panel==='projectProfitability'
              ?evidenceProjectId:undefined
          }
        />

        <BrandedFooter versionLabel={APP_VERSION_LABEL}/>
      </main>
    </>;
  }

  if (
    panel==='financialReports' &&
    ['COMPTROLLER','CEO'].includes(user.role)
  ) {
    return <>
      <header>
        <div className="brand">
          VERIDIAN <span>Business Operations &amp; Management System</span>
        </div>
        <div>
          {user.username}{' '}
          <span className="badge">
            {user.role.replaceAll('_',' ')}
          </span>
          <button className="quiet"
            onClick={()=>void run(async()=>{
              await api('logout/','POST',{});
              setUser(null);
              setSelected(null);
              setInstallationFocusId(null);
              setEvidenceProjectId('');
              setPanel('projects');
            })}>
            Sign out
          </button>
        </div>
      </header>

      <main className="financial-page-6104">
        <h1>Corporate Financial Reports</h1>

        <nav className="financial-nav-6104"
          aria-label="Management navigation">
          <button type="button"
            disabled={busy}
            onClick={returnHome5726}>
            Home
          </button>
        </nav>

        {error&&<div role="alert" className="error">
          {error}
        </div>}

        <CorporateFinancialReports5457
          key={user.id+':corporate-finance:'+evidenceProjectId}
          api={api}
          initialTarget={evidenceProjectId}
        />

        <BrandedFooter versionLabel={APP_VERSION_LABEL}/>
      </main>
    </>;
  }

  if (
    panel==='forecastEstimateReview' &&
    ['COMPTROLLER','CEO'].includes(user.role)
  ) {
    return <>
      <header>
        <div className="brand">
          VERIDIAN <span>Business Operations &amp; Management System</span>
        </div>

        <div>
          {user.username}{' '}
          <span className="badge">
            {user.role.replaceAll('_',' ')}
          </span>

          <button className="quiet"
            onClick={()=>void run(async()=>{
              await api('logout/','POST',{});
              setUser(null);
              setSelected(null);
              setInstallationFocusId(null);
              setEvidenceProjectId('');
              setPanel('projects');
            })}>
            Sign out
          </button>
        </div>
      </header>

      <main className="financial-page-6104">
        <h1>Forecast Expense Review</h1>

        <nav className="financial-nav-6104"
          aria-label="Management navigation">

          <button type="button"
            disabled={busy}
            onClick={returnHome5726}>
            Home
          </button>

          <button type="button"
            className="quiet"
            disabled={busy}
            onClick={()=>{
              setEvidenceProjectId('');
              setPanel('payrollPreview');
            }}>
            Payroll
          </button>

        </nav>

        {error&&<div role="alert" className="error">
          {error}
        </div>}

        <ForecastEstimateManagement6200
          key={user.id+':'+evidenceProjectId}
          api={api}
          initialProjectId={evidenceProjectId}
        />

        <BrandedFooter versionLabel={APP_VERSION_LABEL}/>
      </main>
    </>;
  }

  if (
    panel==='accountsPayable' &&
    ['COMPTROLLER','CEO'].includes(user.role)
  ) {
    return <>
      <header>
        <div className="brand">
          VERIDIAN <span>Business Operations &amp; Management System</span>
        </div>

        <div>
          {user.username}{' '}
          <span className="badge">
            {user.role.replaceAll('_',' ')}
          </span>

          <button className="quiet"
            onClick={()=>void run(async()=>{
              await api('logout/','POST',{});
              setUser(null);
              setSelected(null);
              setInstallationFocusId(null);
              setEvidenceProjectId('');
              setPanel('projects');
            })}>
            Sign out
          </button>
        </div>
      </header>

      <main className="financial-page-6104">
        <h1>Accounts Payable</h1>

        <nav className="financial-nav-6104"
          aria-label="Management navigation">
          <button type="button"
            disabled={busy}
            onClick={returnHome5726}>
            Home
          </button>
        </nav>

        {error&&<div role="alert" className="error">
          {error}
        </div>}

        <ManagementAccountsPayable6218
          key={user.id+':'+evidenceProjectId}
          api={api}
          initialInvoiceId={evidenceProjectId}
        />

        <BrandedFooter versionLabel={APP_VERSION_LABEL}/>
      </main>
    </>;
  }

  if (
    panel==='compensationPlans' &&
    ['COMPTROLLER','CEO'].includes(user.role)
  ) {
    return <>
      <header>
        <div className="brand">
          VERIDIAN <span>Business Operations &amp; Management System</span>
        </div>
        <div>
          {user.username}{' '}
          <span className="badge">
            {user.role.replaceAll('_',' ')}
          </span>
          <button className="quiet"
            onClick={()=>void run(async()=>{
              await api('logout/','POST',{});
              setUser(null);
              setSelected(null);
              setInstallationFocusId(null);
              setEvidenceProjectId('');
              setPanel('projects');
            })}>
            Sign out
          </button>
        </div>
      </header>

      <main className="financial-page-6104">
        <h1>Compensation Plans</h1>

        <nav className="financial-nav-6104"
          aria-label="Management navigation">
          <button type="button"
            disabled={busy}
            onClick={returnHome5726}>
            Home
          </button>
        </nav>

        {error&&<div role="alert" className="error">
          {error}
        </div>}

        <CompensationPlans6170 key={user.id} api={api}
          initiallyExpanded={true}/>

        <BrandedFooter versionLabel={APP_VERSION_LABEL}/>
      </main>
    </>;
  }

  if (
    panel==='customerPayments' &&
    ['COMPTROLLER','CEO'].includes(user.role)
  ) {
    return <>
      <header><div className="brand">VERIDIAN <span>Business Operations &amp; Management System</span></div><div>{user.username} <span className="badge">{user.role.replaceAll('_',' ')}</span><button className="quiet" onClick={()=>void run(async()=>{await api('logout/','POST',{});setUser(null);setSelected(null);setInstallationFocusId(null);setPanel('projects');})}>Sign out</button></div></header>
      <main className="financial-page-6104">
        <h1>Customer Payments</h1>

        <nav className="financial-nav-6104">
          <button type="button" disabled={busy}
            onClick={returnHome5726}>Home</button>
        </nav>

        {error&&<div role="alert" className="error">{error}</div>}

        <CustomerPayments4716
          key={user.id}
          api={api}
          actorRole={user.role}
          actorId={user.id}
          selectedProjectId={evidenceProjectId}
          embeddedNavigation={false}
          onBack={returnHome5726}
        />

        <BrandedFooter versionLabel={APP_VERSION_LABEL}/>
      </main>
    </>;
  }

  return <><header><div className="brand">VERIDIAN <span>Business Operations &amp; Management System</span></div><div>{user.username} <span className="badge">{user.role.replaceAll('_',' ')}</span><button className="quiet" onClick={()=>void run(async()=>{await api('logout/','POST',{});setUser(null);setSelected(null);setInstallationFocusId(null);setPanel('projects');})}>Sign out</button></div></header><main className={
      ['SALES_ASSOCIATE','SALES_MANAGER','TECHNICIAN','INSTALLATION_MANAGER'].includes(user.role)
      ?'sales-workspace-5960b':''
    }>
 <div className="title"><div>{panel==='contractorDirectory'?<p className="eyebrow">VERIDIAN / CONTRACTOR COMPENSATION</p>:panel==='technicianAssignments'||panel==='installation'||panel==='dashboard'?<p className="eyebrow">VERIDIAN / OPERATIONS</p>:null}<h1>{user.role==='INSTALLATION_MANAGER'?
      panel==='installationManagerHome'?'Installation Manager Home':
      panel==='managerPayments'?'Customer payments':
      panel==='managerEquipment'?'Equipment and materials':
      panel==='installation'?
        installationTask5968==='scheduling'?'Schedule and assign work':
        installationTask5968==='inspections'?'Inspections and certification':
        'Installation readiness':
      panel==='technicianAssignments'?'Technician assignments':
      panel==='dashboard'?'Project Status Dashboard':
      panel==='productCatalog'?'Manage Equipment Catalog':
      panel==='payrollPreview'?'Payroll':
      panel==='visibleMsrs'?'Commercial records':
      'Installation management'
      :user.role==='TECHNICIAN'?
      panel==='technicianHome'?'Technician Home':
      panel==='dashboard'?'My assigned jobs':
      panel==='installation'?'Installation and work completion':
      panel==='payrollPreview'?'Payroll':
      panel==='visibleMsrs'?'Commercial records':
      'Technician workspace'
      :user.role==='SALES_MANAGER'?
      panel==='managerHome'?'Sales Manager Home':
      panel==='projects'?(selected?'Review sale':'Manage sales'):
      panel==='customer'?'Add customer':
      panel==='project'?'New project':
      panel==='customers'?'Manage customers':
      panel==='dashboard'?'Project Status Dashboard':
      panel==='productCatalog'?'Manage Equipment Catalog':
      panel==='payrollPreview'?'Payroll':
      panel==='salesHistory'?'Sales history':
      panel==='visibleMsrs'?'Commercial records':
      panel==='installation'?'Installation Scheduling':'Sales management'
      :user.role==='SALES_ASSOCIATE'?
      panel==='salesWorkspace'?'Sales Home':
      panel==='customer'?'Start new sale':
      panel==='project'?'New project':
      panel==='projects'?(selected?'Your sale':'My projects'):
      panel==='customers'?'Manage customers':
      panel==='dashboard'?'Project Status Dashboard':
      panel==='payrollPreview'?'Payroll':
      panel==='salesHistory'?'Sales history':
      panel==='visibleMsrs'?'Commercial records':
      panel==='installation'?'Installation Scheduling':'Sales'
      :panel==='salesWorkspace'?'Sales Home':panel==='payrollPreview'?(['CEO','COMPTROLLER'].includes(user.role)?'Payroll':'Payroll'):panel==='financialReports'?'Corporate Financial Reports':panel==='customerPayments'?'Customer Payments':panel==='productCatalog'?'Product Catalog':panel==='contractorDirectory'?'Contractor Directory':panel==='technicianAssignments'?'Technician Assignments':panel==='installation'?'Installation Scheduling':panel==='dashboard'?'Project Status Dashboard':panel==='visibleMsrs'?'Commercial Records':panel==='salesHistory'?'Sales Opportunity History':'Customers & projects'}</h1></div><div className="actions">{panel!=='salesWorkspace'&&panel!=='contractorDirectory'&&panel!=='visibleMsrs'&&panel!=='productCatalog'&&['SALES_ASSOCIATE','SALES_MANAGER','COMPTROLLER'].includes(user.role)&&<button className="quiet" onClick={()=>void run(()=>refresh(selected?.id))} disabled={busy}>Refresh</button>}{panel!=='payrollPreview'&&panel!=='salesWorkspace'&&panel!=='contractorDirectory'&&panel!=='visibleMsrs'&&panel!=='productCatalog'&&['SALES_ASSOCIATE','SALES_MANAGER','COMPTROLLER'].includes(user.role)&&<><button onClick={()=>setPanel('customer')}>Add customer</button><button disabled={busy} onClick={()=>void run(async()=>{await load();setProjectCustomerId('');setPanel('project');})}>Create project</button></>}</div></div>
 {error&&<div role="alert" className="error">{error}</div>}

{user.role==='INSTALLATION_MANAGER'?
  <nav className="sales-nav-5960b"
    aria-label="Installation Manager navigation">

    <button type="button" disabled={busy}
      onClick={returnHome5726}>Home</button>

    {panel==='installationManagerHome'&&<>
      <details className="sales-more-5960b">
        <summary>Instructions</summary>
        <div className="manager-instructions-5964">
          <p>Check installation readiness and customer collections.</p>
          <p>Schedule installations and assign technicians.</p>
          <p>Verify equipment purchases and inspect completed work.</p>
          <p>Follow the required financial and installation controls.</p>
        </div>
      </details>

      <details className="sales-more-5960b">
        <summary>More options</summary>
        <div>
          <button type="button" className="quiet"
            onClick={()=>{
              setEvidenceProjectId('');
              setPanel('managerPayments');
            }}>
            Customer payments
          </button>
          <button type="button" className="quiet"
            onClick={()=>setPanel('productCatalog')}>
            Manage Equipment Catalog
          </button>
          <button type="button" className="quiet"
            onClick={()=>setPanel('dashboard')}>
            Project Status Dashboard
          </button>
          <button type="button" className="quiet"
            onClick={()=>setPanel('visibleMsrs')}>
            Commercial records
          </button>
        </div>
      </details>
    </>}

  </nav>
  :user.role==='TECHNICIAN'?
  <nav className="sales-nav-5960b"
    aria-label="Technician navigation">

    <button type="button" disabled={busy}
      onClick={returnHome5726}>Home</button>

    {panel==='technicianHome'&&<>
      <details className="sales-more-5960b">
        <summary>Instructions</summary>
        <div className="manager-instructions-5964">
          <p>Start with My assigned jobs.</p>
          <p>Confirm the correct project and installation address.</p>
          <p>Use the available installation controls to review your work.</p>
          <p>Follow all required safety and installation authorization checks.</p>
          <p>Use Home to return to this screen.</p>
        </div>
      </details>

      <details className="sales-more-5960b">
        <summary>More options</summary>
        <div>
          <button type="button" className="quiet"
            onClick={()=>setPanel('visibleMsrs')}>
            Commercial records
          </button>
        </div>
      </details>
    </>}
  </nav>
  :user.role==='SALES_MANAGER'?
  <nav className="sales-nav-5960b"
    aria-label="Sales Manager navigation">

    <button type="button" disabled={busy}
      onClick={returnHome5726}>Home</button>

    {panel==='managerHome'&&<>
      <details className="sales-more-5960b">
        <summary>Instructions</summary>
        <div className="manager-instructions-5964">
          <p>Review submitted sales first.</p>
          <p>Check customer details, equipment, price and payment terms.</p>
          <p>Use Project status to check outstanding work.</p>
          <p>Document review and sending remain subject to existing authorization checks.</p>
        </div>
      </details>

      <details className="sales-more-5960b">
        <summary>More options</summary>
        <div>
          <button type="button" className="quiet"
            onClick={()=>setPanel('productCatalog')}>Manage Equipment Catalog</button>
          <button type="button" className="quiet"
            onClick={()=>setPanel('salesHistory')}>Sales history</button>
          <button type="button" className="quiet"
            onClick={()=>setPanel('visibleMsrs')}>Commercial records</button>
          <button type="button" className="quiet"
            onClick={()=>{
              setInstallationFocusId(null);
              setPanel('installation');
            }}>Installation scheduling</button>
        </div>
      </details>
    </>}

    {panel==='projects'&&!selected&&<>
      <button type="button" className="quiet"
        disabled={busy}
        onClick={()=>setPanel('customer')}>Add customer</button>
      <button type="button" className="quiet"
        disabled={busy}
        onClick={()=>void run(async()=>{
          await load();
          setProjectCustomerId('');
          setPanel('project');
        })}>Create project</button>
    </>}

    {panel==='projects'&&selected&&
      <button type="button" className="quiet"
        disabled={busy}
        onClick={()=>{
          if(snapshot&&
            JSON.stringify(snapshot)!==msrSavedBaseline5696D&&
            !window.confirm('You have unsaved changes. Leave this project?'))return;
          setSelected(null);
          setPanel('projects');
        }}>Back to Manage sales</button>}

    {panel==='customers'&&
      <button type="button" className="quiet"
        disabled={busy}
        onClick={()=>setPanel('customer')}>Add customer</button>}

  </nav>
  :user.role==='SALES_ASSOCIATE'?
  <nav className="sales-nav-5960b" aria-label="Sales navigation">
    <button type="button" disabled={busy}
      onClick={returnHome5726}>Home</button>

    {panel==='salesWorkspace'&&<>
      <button type="button" className="quiet"
        aria-expanded={showSalesInstructions5723}
        onClick={()=>setShowSalesInstructions5723(v=>!v)}>
        {showSalesInstructions5723?'Hide instructions':'Instructions'}
      </button>

      <details className="sales-more-5960b">
        <summary>More options</summary>
        <div>
          <button type="button" className="quiet"
            onClick={()=>setPanel('salesHistory')}>Sales history</button>
          <button type="button" className="quiet"
            onClick={()=>setPanel('visibleMsrs')}>Commercial records</button>
          <button type="button" className="quiet"
            onClick={()=>{
              setInstallationFocusId(null);
              setPanel('installation');
            }}>Installation scheduling</button>
        </div>
      </details>
    </>}

    {panel==='customers'&&
      <button type="button" className="quiet"
        disabled={busy}
        onClick={()=>{
          setCustomerPath('new');
          setPanel('customer');
        }}>Add customer</button>}
  </nav>
  :
<div className="veridian-navigation-row veridian-primary-navigation-7112" style={{display:"flex",flexWrap:["CEO","COMPTROLLER"].includes(user.role)?"wrap":"nowrap",overflowX:["CEO","COMPTROLLER"].includes(user.role)?"visible":"auto",gap:"8px",alignItems:"center",whiteSpace:"nowrap",paddingBottom:"6px"}}><button type="button" className="quiet" disabled={busy} onClick={returnHome5726} aria-label="Home" style={{background:"#142B3B",color:"#FFFFFF",border:"1px solid #142B3B",borderRadius:4,padding:"10px 14px",fontWeight:700,display:"inline-flex",alignItems:"center",gap:8,cursor:busy?"not-allowed":"pointer"}}><svg aria-hidden="true" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="m3 10 9-7 9 7"/><path d="M5 9v12h14V9"/><path d="M9 21v-7h6v7"/></svg>Home</button><button aria-current={panel==='dashboard'?'page':undefined} style={panel==='dashboard'?{background:'#087F75',color:'#FFFFFF',borderColor:'#087F75'}:undefined} className="quiet" type="button" onClick={()=>setPanel('dashboard')}>Project Status Dashboard</button><button aria-current={panel==='salesHistory'?'page':undefined} style={panel==='salesHistory'?{background:'#087F75',color:'#FFFFFF',borderColor:'#087F75'}:undefined} className="quiet" type="button" onClick={()=>setPanel('salesHistory')}>Sales Opportunity History</button><button aria-current={panel==='installation'?'page':undefined} style={panel==='installation'?{background:'#087F75',color:'#FFFFFF',borderColor:'#087F75'}:undefined} className="quiet" type="button" onClick={()=>{setInstallationFocusId(null);setPanel('installation');}}>Installation Scheduling</button>{['INSTALLATION_MANAGER','CEO','COMPTROLLER'].includes(user.role)&&<button aria-current={panel==='technicianAssignments'?'page':undefined} style={panel==='technicianAssignments'?{background:'#087F75',color:'#FFFFFF',borderColor:'#087F75'}:undefined} className="quiet" type="button" onClick={()=>setPanel('technicianAssignments')}>Technician Assignments</button>}{['CEO','COMPTROLLER','SALES_MANAGER','INSTALLATION_MANAGER','SALES_ASSOCIATE','TECHNICIAN'].includes(user.role)&&<button className="quiet" type="button" aria-current={panel==='payrollPreview'?'page':undefined} style={panel==='payrollPreview'?{background:'#087F75',color:'#FFFFFF',borderColor:'#087F75'}:undefined} onClick={()=>{
              setEvidenceProjectId('');
              setPanel('payrollPreview');
            }}>Payroll</button>}{user.role==='COMPTROLLER'&&<button aria-current={panel==='financialReports'?'page':undefined} style={panel==='financialReports'?{background:'#087F75',color:'#FFFFFF',borderColor:'#087F75'}:undefined} className="quiet" type="button" onClick={()=>{
  setEvidenceProjectId('');
  setPanel('financialReports');
}}>Corporate Financial Reports</button>}{user.role==='COMPTROLLER'&&<button aria-current={panel==='customerPayments'?'page':undefined} style={panel==='customerPayments'?{background:'#087F75',color:'#FFFFFF',borderColor:'#087F75'}:undefined} className="quiet" type="button" onClick={()=>setPanel('customerPayments')}>Customer Payments</button>}{['customers','accounts','audit','completionInspection','installation','technicianAssignments','contractorDirectory','visibleMsrs','productCatalog','salesHistory'].includes(panel)&&<button className="quiet veridian-return-button" type="button" onClick={()=>setPanel('projects')}>Return to Customers &amp; Projects</button>}{['CEO','COMPTROLLER','SALES_MANAGER','INSTALLATION_MANAGER','SALES_ASSOCIATE','TECHNICIAN'].includes(user.role)&&<button aria-current={panel==='visibleMsrs'?'page':undefined} style={panel==='visibleMsrs'?{background:'#087F75',color:'#FFFFFF',borderColor:'#087F75'}:undefined} className="quiet veridian-secondary-nav-button" type="button" onClick={()=>setPanel('visibleMsrs')}>Commercial Records</button>}{panel!=='contractorDirectory'&&panel!=='productCatalog'&&panel!=='salesHistory'&&['SALES_ASSOCIATE','SALES_MANAGER','COMPTROLLER'].includes(user.role)&&<button className="quiet veridian-secondary-nav-button" onClick={()=>setPanel('customers')}>Manage customers</button>}
    {panel==='salesWorkspace'&&
      <button className="quiet" type="button"
        aria-expanded={showSalesInstructions5723}
        onClick={()=>setShowSalesInstructions5723(value=>!value)}>
        {showSalesInstructions5723?'Close instructions':'Instructions'}
      </button>}
    </div>}

{panel==='salesWorkspace'&&showSalesInstructions5723&&
  <section aria-label="Sales Home instructions"
    style={{border:'1px solid #829DAA',borderRadius:8,
      padding:'16px 20px',margin:'12px 0 18px'}}>
    <h2>Sales Home instructions</h2>
    <p className="muted">
      Choose the action that matches the work you need to do.
    </p>
    <dl style={{display:'grid',
      gridTemplateColumns:'minmax(160px,230px) 1fr',
      gap:'10px 16px'}}>
      <dt><strong>Start new sale</strong></dt>
      <dd>Begin a new job for a new or existing customer.
        Each new job gets its own project and Master Sales Record.</dd>
      <dt><strong>Continue existing sale</strong></dt>
      <dd>Find an existing project and resume its work.</dd>
      <dt><strong>My projects</strong></dt>
      <dd>Open one of your five most recent authorized projects.</dd>
      <dt><strong>Refresh</strong></dt>
      <dd>Reload your recent projects.</dd>
      <dt><strong>Project Status Dashboard</strong></dt>
      <dd>Review project progress and outstanding actions.</dd>
      <dt><strong>Sales Opportunity History</strong></dt>
      <dd>Review recorded sales opportunities and their status.</dd>
      <dt><strong>Installation Scheduling</strong></dt>
      <dd>Review installation scheduling and readiness information.</dd>
      <dt><strong>Payroll</strong></dt>
      <dd>Open the payroll design preview.
        Operational payroll is not activated here.</dd>
      <dt><strong>Commercial Records</strong></dt>
      <dd>Review saved commercial details and Master Sales Record
        history without changing records. Drafts are not approved
        agreements.</dd>
      <dt><strong>Manage customers</strong></dt>
      <dd>Find existing customers and manage authorized customer information.</dd>
    </dl>
  </section>}

{user.role==='MARKETING'&&<button className="quiet" type="button" onClick={()=>setPanel('marketingMsrs')}>Master Sales Records</button>}


  {panel==='productCatalog'&&['SALES_MANAGER','INSTALLATION_MANAGER'].includes(user.role)&&<NamedProductCatalog4547 api={api}/>}
  {panel==='customerPayments'&&user.role==='COMPTROLLER'&&
    <div className="installation-evidence-nav-actions">
      <button type="button" className="quiet"
        onClick={() => {
          setInstallationFocusId(evidenceProjectId || null);
          setPanel('installation');
        }}>
        Return to Installation Scheduling
      </button>
    </div>}
    {panel==='customerPayments'&&user.role==='COMPTROLLER'&&<CustomerPayments4716 api={api} actorRole={user.role} actorId={user.id} selectedProjectId={evidenceProjectId} onBack={()=>setPanel('projects')}/>}
  {panel==='payrollPreview'&&
    ['CEO','COMPTROLLER'].includes(user.role)&&
    <ManagementProjectPayroll6193
      key={user.id+':'+evidenceProjectId}
      api={api}
      initialProjectId={evidenceProjectId}
      weeklyRegister={<OperationalWeeklyPayroll5465/>}
    />}

{panel==='payrollPreview'&&['SALES_MANAGER','INSTALLATION_MANAGER','SALES_ASSOCIATE','TECHNICIAN'].includes(user.role)&&<EmployeePayroll7048 key={user.id} api={api} actorRole={user.role}/>} {panel==='financialReports'&&user.role==='COMPTROLLER'&&<FictionalScenarioWorkspace5482 workspace='financial' />}
{panel==='financialReports'&&user.role==='COMPTROLLER'&&<CorporateFinancialReports5457 api={api}/>} {panel==='marketingMsrs'&&user.role==='MARKETING'&&<MarketingMSRDirectory api={api}/>}
  {panel==='salesHistory'&&<CustomerSalesHistory5005 projectId={selected?.id??''} actorRole={user.role} onRecordStatus={async (id, status, reason) => {await api(`projects/${id}/sales-status/`, 'POST', {sales_status: status, reason});}} />}{panel==='visibleMsrs'&&['CEO','COMPTROLLER','SALES_MANAGER','INSTALLATION_MANAGER','SALES_ASSOCIATE','TECHNICIAN'].includes(user.role)&&<VisibleMSRDirectory api={api}/>}
{panel==='dashboard' && user.role==='CEO' && <HistoricalPaymentException7083 key={user.id} api={api} actorRole={user.role}/>}
{panel==='dashboard'&&user.role==='TECHNICIAN'&&
    <TechnicianJobs6475
      key={user.id}
      api={api}
      actorId={user.id}
    />}
  {panel==='dashboard'&&user.role!=='TECHNICIAN'&&<ProjectStatusDashboard onOpenProject={['SALES_ASSOCIATE','SALES_MANAGER','COMPTROLLER'].includes(user.role) ? openDashboardProject : undefined} onReviewInstallation={reviewDashboardInstallation} onBack={()=>setPanel(['SALES_ASSOCIATE','SALES_MANAGER','COMPTROLLER'].includes(user.role)?'projects':'installation')} backLabel={['SALES_ASSOCIATE','SALES_MANAGER','COMPTROLLER'].includes(user.role)?'Back to Customers & Projects':'Back to Installation Scheduling'}/>}
  {panel==='technicianAssignments'&&['INSTALLATION_MANAGER','CEO','COMPTROLLER'].includes(user.role)&&<TechnicianAssignments api={api}/>}
  {panel==='contractorDirectory'&&['CEO','COMPTROLLER'].includes(user.role)&&<ContractorDirectory api={api} onBack={()=>setPanel(user.role==='CEO'?'dashboard':'projects')} returnLabel={user.role==='CEO'?'Return to Project Status Dashboard':'Return to Customers & Projects'}/>}
 {panel==='installation'&&user.role==='COMPTROLLER'&&
    <section className="installation-evidence-navigation">
      <h3>Resolve Installation Readiness Evidence</h3>
      <p>
        Review outstanding payment or cancellation evidence using
        the existing authorized workspaces. Navigation does not
        verify evidence or authorize installation.
      </p>
      <div className="installation-evidence-nav-actions">
        <button type="button"
          disabled={busy || !evidenceProjectId} onClick={() => setPanel('customerPayments')}>
          Review Customer Payments
        </button>
        <button type="button" className="veridian-project-evidence-button"
          disabled={busy || !evidenceProjectId}
          onClick={() => {
            const projectId = evidenceProjectId;
            void run(async () => {
              await openProjectDetail(projectId);
              setWorkflowIntent('none');
              setPanel('projects');
            });
          }}>
          Review Selected Project Evidence
        </button>
      </div>
      <p className="muted">
        First select the project under Schedule an installation. Then use Review Selected Project Evidence. For cancellation evidence, review the approved project in
        Customers &amp; Projects. Open Signing review and then
        Project verification evidence. Verify the correct MSR version
        before recording any attestation.
      </p>
    </section>}
  {panel==='installation'&&
    user.role==='INSTALLATION_MANAGER'&&
    installationTask5968==='scheduling'&&
    <UnifiedInstallationSchedule5979
      api={api}
      actorId={user.id}
      actorName={employeeLabel(user)}
      initialProjectId={installationFocusId ?? ''}
      initialFictionalProjectId={installationFictionalFocus6816}
      onReadiness={id=>{
        setInstallationTask5968('readiness');
        setInstallationFocusId(id);
      }}
      onExistingAssignments={()=>{
        setPanel('technicianAssignments');
      }}
    />}

  {panel==='installation'&&
    user.role==='INSTALLATION_MANAGER'&&
    installationTask5968==='readiness'&&
    <InstallationReadinessWorklist5981
      api={api}
      initialProjectId={installationFocusId ?? ''}
      onSchedule={id=>{
        setInstallationFictionalFocus6816('');
        setInstallationFocusId(id);
        setInstallationTask5968('scheduling');
      }}
    />}

  {panel==='installation'&&
    user.role==='INSTALLATION_MANAGER'&&
    installationTask5968==='inspections'&&
    <InstallationManagerWorkQueue6477
      api={api}
      inspectionOnly
      initialProjectId={installationFictionalFocus6816}
      onSchedule={id=>{
        setInstallationFictionalFocus6816(id);
        setInstallationTask5968('scheduling');
        setInstallationFocusId(id);
      }}
    />}

  {panel==='installation'&&user.role==='TECHNICIAN'&&
    <TechnicianJobs6475
      key={user.id}
      api={api}
      actorId={user.id}
      workMode
    />}

  {panel==='installation'&&user.role!=='TECHNICIAN'&&
    !(user.role==='INSTALLATION_MANAGER'&&
      ['scheduling','readiness'].includes(installationTask5968))&&
    <InstallationScheduling
    invoiceCsrfToken={token}
    key={user.role==='INSTALLATION_MANAGER'
      ?installationTask5968:'all'}
    mode={user.role==='INSTALLATION_MANAGER'
      ?installationTask5968:'all'}

    assignmentContent={
      user.role==='INSTALLATION_MANAGER' &&
      installationTask5968==='scheduling'
      ? <section className="installation-assignment-5971">
          <h3>Assign technicians</h3>

          {assignmentProject5971 ?
            <>
              <p role="status"
                className="installation-assignment-success-5971">
                Installation schedule saved.
                Assign technicians to this project.
              </p>
              <TechnicianAssignments
                key={`${assignmentProject5971}-${assignmentDate5971}`}
                api={api}
                initialProjectId={assignmentProject5971}
                initialEffectiveDate={assignmentDate5971}
              />
            </>:
            <details>
              <summary>
                Manage assignments for an existing project
              </summary>
              <TechnicianAssignments api={api}/>
            </details>
          }

          {!assignmentProject5971 &&
            <p className="muted">
              For a new installation, create its schedule above.
              The project and date will then carry forward here.
            </p>}
        </section>
      : undefined
    }
    onScheduleCreated={(id,date)=>{
      setAssignmentProject5971(id);
      setAssignmentDate5971(date);
      setScheduleTab5968('assignments');
    }}
    api={api}
    actorId={user.id}
    actorRole={user.role}
    selectedProjectId={installationFocusId ?? undefined}
    onProjectSelected={(id) => {
      setInstallationFocusId(null);
      setEvidenceProjectId(id);

      if(user.role==='INSTALLATION_MANAGER'&&
         installationTask5968==='scheduling'){
        setAssignmentProject5971('');
        setAssignmentDate5971('');
        setScheduleTab5968('dates');
      }
      if (!['SALES_ASSOCIATE','SALES_MANAGER','COMPTROLLER'].includes(user.role)) return;
      void run(async () => {
        const project = await api<Project>(`projects/${id}/`);
        choose(project);
      });
    }}
    onReturnToProject={() => {
      setInstallationFocusId(null);
      setWorkflowIntent('completion');
      setPanel('projects');
    }}
/>}



{panel==='customers'&&['SALES_ASSOCIATE','SALES_MANAGER','COMPTROLLER'].includes(user.role)&&<CustomerManagement api={api} onChanged={load} onBack={()=>setPanel('projects')} onCreateProject={id=>{setProjectCustomerId(id);setPanel('project');}}/>}



 {user.role==='COMPTROLLER'&&panel==='audit'&&<AuditHistory api={api} onBack={()=>setPanel('projects')}/>}
  {user.role==='COMPTROLLER'&&panel==='completionInspection'&&<CompletionEnvelopeInspection api={api}/>}
 {user.role==='COMPTROLLER'&&panel==='accounts'&&<AccountManagement actorId={user.id} api={api} onChanged={load} onBack={()=>setPanel('projects')}/>}
 {user.role==='COMPTROLLER'&&panel==='completionInspection'&&<DocusignSetup api={api} run={run} busy={busy}/>}
 {panel==='installationManagerHome'&&
    user.role==='INSTALLATION_MANAGER'&&
    <>
<InstallationManagerHome5968 api={api}
      onPayments={id=>{
        setEvidenceProjectId(id);
        setPanel('managerPayments');
      }}
      onInspect={id=>{
        setInstallationFictionalFocus6816(id);
        setInstallationTask5968('inspections');
        setInstallationFocusId(id);
        setPanel('installation');
      }}
      onSchedule={(id,schedulingAvailable)=>{
        setInstallationFictionalFocus6816(
          schedulingAvailable===true ? id : ''
        );
        setInstallationTask5968(
          schedulingAvailable===true
            ? 'scheduling'
            : 'readiness'
        );
        setAssignmentProject5971('');
        setAssignmentDate5971('');
        setScheduleTab5968('dates');
        setInstallationFocusId(id);
        setPanel('installation');
      }}
      onChoose={activity=>{
        setInstallationFictionalFocus6816('');
        if(activity==='payments'){
          setEvidenceProjectId('');
          setPanel('managerPayments');
        }else if(activity==='equipment'){
          setPanel('managerEquipment');
        }else if(activity==='payroll'){
          setPanel('payrollPreview');
        }else{
          setInstallationTask5968(activity);
          setAssignmentProject5971('');
          setAssignmentDate5971('');
          setScheduleTab5968('dates');
          setInstallationFocusId(null);
          setPanel('installation');
        }
      }}
    />
    </>}

  {user.role==='INSTALLATION_MANAGER'&&
    panel==='managerEquipment'&&
    <DistributorInvoiceWorkspace6007
      key={user.id}
      api={api}
      csrfToken={token}
      actorId={user.id}
      actorRole={user.role}
    />}

  {user.role==='INSTALLATION_MANAGER'&&
    panel==='managerPayments'&&
    <CustomerPayments4716
      key={user.id}
      api={api}
      actorRole={user.role}
      actorId={user.id}
      selectedProjectId={evidenceProjectId}
      onBack={returnHome5726}
    />}

  {panel==='technicianHome'&&user.role==='TECHNICIAN'&&
    <TechnicianHome5966
      api={api}
      actorId={user.id}
      onAssignedJobs={()=>setPanel('dashboard')}
      onInstallation={()=>{
        setInstallationFocusId(null);
        setPanel('installation');
      }}
      onPayroll={()=>{
        setEvidenceProjectId('');
        setPanel('payrollPreview');
      }}
    />}

  {panel==='managerHome'&&user.role==='SALES_MANAGER'&&
    <SalesManagerHome5964
      api={api}
      actorId={user.id}
      customerNames={Object.fromEntries(
        customers.map(c=>[c.id,c.legal_name])
      )}
      onManageSales={()=>{
        setSelected(null);
        setPanel('projects');
      }}
      onProjectStatus={()=>setPanel('dashboard')}
      onCustomers={()=>setPanel('customers')}

      onPayroll={()=>{
        setEvidenceProjectId('');
        setPanel('payrollPreview');
      }}
      onOpenProject={id=>void run(()=>openProjectDetail(id))}
    />}

  {panel==='salesWorkspace'&&user.role==='SALES_ASSOCIATE'&&
    <SalesWorkspace5690
      api={api}
      customerNames={Object.fromEntries(customers.map(c => [c.id, c.legal_name]))}
      onStartNew={()=>{
        setCustomerPath('new');
        setPanel('customer');
      }}
      onFindProjects={()=>{
        setSelected(null);
        setPanel('projects');
      }}
      onOpenProject={id=>void run(()=>openProjectDetail(id))}
      onCustomers={()=>setPanel('customers')}
      onProjectStatus={()=>setPanel('dashboard')}
      onPayroll={()=>{
        setEvidenceProjectId('');
        setPanel('payrollPreview');
      }}
    />}
  {panel==='customer'&&<section><h2>Customer information</h2>
      {['SALES_ASSOCIATE','SALES_MANAGER'].includes(user.role)&&
        <div className="sales-customer-search-5962">
          <h3>Search existing customers first</h3>
          <p>Check the customer name and address before creating a new customer record.</p>
          <button type="button" className="quiet"
            disabled={busy}
            onClick={()=>setPanel('customers')}>
            Search existing customers
          </button>
        </div>}<details className="veridian-customer-instructions"><summary style={{display:"inline-block",cursor:"pointer",padding:"10px 14px",background:"#142B3B",color:"#FFFFFF",borderRadius:"4px",fontWeight:600,marginBottom:"12px"}}>Instructions</summary><div className="veridian-guide-banner veridian-guide-banner--info"><strong>Step 1 - Enter customer information</strong><p>Enter the customer's legal name and billing address. Add their email and phone number if available. Check the information before saving.</p></div><div className="veridian-guide-banner veridian-guide-banner--info"><strong>Step 2 - Check for an existing customer</strong><p>Before creating a new customer, select Manage customers and check whether the customer is already listed. Look for the customer's legal name and billing address. If the customer already exists, use that record instead of making another one. If a separate record is needed, explain why in the box labeled Why do you need another customer record?</p></div><p className="muted"><strong>Before leaving this screen:</strong> Select Save customer to save your information or Close to exit without saving.</p></details><fieldset style={{border:"1px solid #829DAA",borderRadius:"6px",padding:"14px",marginBottom:"16px"}}><legend style={{fontWeight:700}}>Customer type</legend><div style={{display:"flex",flexDirection:"column",alignItems:"flex-start",gap:"14px"}}><label style={{display:"inline-flex",alignItems:"center",gap:"12px",width:"auto",cursor:"pointer"}}><input type="radio" name="customer_path_105" value="new" style={{width:"18px",height:"18px",flex:"0 0 auto",margin:0}} checked={customerPath==="new"} onChange={()=>setCustomerPath("new")}/><strong style={{fontSize:"1.125rem",whiteSpace:"nowrap"}}>New customer</strong></label><label style={{display:"inline-flex",alignItems:"center",gap:"12px",width:"auto",cursor:"pointer"}}><input type="radio" name="customer_path_105" value="existing" style={{width:"18px",height:"18px",flex:"0 0 auto",margin:0}} checked={customerPath==="existing"} onChange={()=>setCustomerPath("existing")}/><strong style={{fontSize:"1.125rem",whiteSpace:"nowrap"}}>Existing customer with new project</strong></label></div></fieldset>{customerPath==="new"?<form onSubmit={e=>{e.preventDefault();const f=new FormData(e.currentTarget);void run(async()=>{const created=await api<Customer>('customers/','POST',Object.fromEntries(f));await load();setProjectCustomerId(created.id);setPanel('project');});}}><div className="grid"><label>Legal name<input name="legal_name" required value={customerDraftName5669} onChange={e=>{setCustomerDraftName5669(e.target.value);setCustomerDuplicateReason5669('');}}/></label>
<div style={{gridColumn:"1 / -1"}}>
  {customerDraftName5669.trim().length>=2&&
   !customerDuplicateReady5669&&
   !customerDuplicateError5669&&
   <p role="status">Checking company customer records...</p>}
  {customerDuplicateError5669&&
   <p role="alert" className="error">
     Customer lookup unavailable: {customerDuplicateError5669}.
     Saving is paused until the check succeeds.
   </p>}
  {customerDuplicateReady5669&&customerDuplicateMatch5669&&
   <div className="veridian-guide-banner veridian-guide-banner--info">
     <strong>Possible existing customer</strong>
     <p>
       A customer with this name already exists in VERIDIAN.
       Check whether this is the same person before creating another record.
     </p>
     {customerDuplicateResult5669?.company_project_match&&
       <p>Projects already exist for a customer with this name.</p>}
     {customerDuplicateResult5669?.visible_projects.map(p=>
       <p key={p.id}>{p.code} - {p.location} ({p.state})</p>
     )}
     {customerDuplicateResult5669?.restricted_projects_exist&&
       <p>Other company projects may be restricted.
          Ask your Sales Manager to review the existing customer.</p>}
     {customerDuplicateResult5669?.more_visible_projects&&
       <p>Additional authorized projects exist.</p>}
     <button type="button" className="quiet"
       onClick={()=>setCustomerPath('existing')}>
       Use existing customer with new project
     </button>
   </div>}
</div>
<StructuredAddress7540
      title="Billing address"
      name="billing_address"/><label>Email<input name="email" type="email"/></label><label>Phone<input name="phone"/></label><details open={customerDuplicateMatch5669} style={{margin:"12px 0"}}><summary style={{cursor:"pointer"}}>Possible duplicate? Explain why another customer record is necessary</summary><label>Reason for a separate customer record<input name="duplicate_reason" value={customerDuplicateReason5669} onChange={e=>setCustomerDuplicateReason5669(e.target.value)}/></label></details></div><button disabled={busy||!customerDuplicateReady5669||(customerDuplicateMatch5669&&!customerDuplicateReason5669.trim())}>Save customer</button><button type="button" className="quiet" onClick={()=>setPanel('projects')}>Close</button></form>:<div><p>Select <strong>Continue to new project</strong> to choose an existing customer. No new customer record will be created.</p><button type="button" disabled={busy} onClick={()=>void run(async()=>{await load();setProjectCustomerId('');setPanel('project');})}>Continue to new project</button><button type="button" className="quiet" onClick={()=>setPanel('projects')}>Close</button></div>}</section>}
 {panel==='project'&&<section><h2>New project</h2><details className="veridian-project-instructions-5678" style={{marginBottom:"16px"}}><summary style={{display:"inline-block",cursor:"pointer",background:"#142B3B",color:"#FFFFFF",padding:"10px 14px",borderRadius:"4px",fontWeight:600}}>Instructions</summary><div className="veridian-guide-banner veridian-guide-banner--info"><strong>Step 1 - Choose the customer</strong><p>Select the correct customer from the list. If the customer is missing, use Add customer first. Check the customer carefully to avoid duplicate projects.</p></div><div className="veridian-guide-banner veridian-guide-banner--info"><strong>Step 2 - Enter project details</strong><p>Enter the installation address. Choose the Sales Associate and Sales Manager responsible for this project. If a separate project record is needed for a possible duplicate, explain why in the box labeled Why do you need another project?</p></div><div className="veridian-guide-banner veridian-guide-banner--info"><strong>Step 3 - Create the draft</strong><p>Check your entries, then select Create draft. This starts the project record. It does not mean the Master Sales Record is approved or that the customer has signed a contract.</p></div><p className="muted"><strong>Before leaving this screen:</strong> Select Create draft to save the project as a draft or Close to exit without saving.</p></details><form onSubmit={e=>{e.preventDefault();const f=new FormData(e.currentTarget);void run(async()=>{const p=await api<Project>('projects/','POST',Object.fromEntries(f));await load();setProjectCustomerId('');await openProjectDetail(p.id);});}}><div className="grid"><label>Customer<select aria-label="Customer" name="customer" required value={projectCustomerId} onChange={e=>setProjectCustomerId(e.target.value)}><option value="">Choose customer</option>{customers.filter(c=>!c.archived).map(c=><option key={c.id} value={c.id}>{c.legal_name}</option>)}</select></label>

{projectCustomerId&&
  <section className="veridian-project-customer-7540">

    <h3>
      {customers.find(
        customer=>customer.id===projectCustomerId
      )?.legal_name}
    </h3>

    <p>
      Billing address: {customers.find(
        customer=>customer.id===projectCustomerId
      )?.billing_address||'Not available'}
    </p>

    <label className="veridian-same-billing-7540">

      <input
        type="checkbox"
        checked={sameBilling7540}
        disabled={!completeAddress7540(
          parseAddress7540(
            customers.find(
              customer=>customer.id===projectCustomerId
            )?.billing_address||''
          )||{
            street:'',city:'',state:'',zip:''
          }
        )}
        onChange={event=>{

          const checked=event.target.checked;

          setSameBilling7540(checked);

          if(!checked)return;

          const address=parseAddress7540(
            customers.find(
              customer=>customer.id===projectCustomerId
            )?.billing_address||''
          );

          if(!address)return;

          setProjectStreet5676(address.street);
          setProjectCity5676(address.city);
          setProjectState5676(address.state);
          setProjectZip5676(address.zip);
        }}/>

      <span>Installation address is the same as billing address</span>

    </label>

    {sameBilling7540&&
      <p className="muted">
        The installation address has been copied.
        Clear the checkbox to enter a different address.
      </p>}

  </section>}

<label hidden={sameBilling7540&&Boolean(projectCustomerId)}>
  Installation Street Address
  <input
    aria-label="Installation street address"
    required
    maxLength={500}
    value={projectStreet5676}
    onChange={e=>setProjectStreet5676(e.target.value)}
  />
</label>
<label hidden={sameBilling7540&&Boolean(projectCustomerId)}>
  Installation City
  <input
    aria-label="Installation city"
    required
    maxLength={100}
    value={projectCity5676}
    onChange={e=>setProjectCity5676(e.target.value)}
  />
</label>
<label hidden={sameBilling7540&&Boolean(projectCustomerId)}>
  Installation State (2 letters)
  <input
    aria-label="Installation state"
    required
    maxLength={2}
    minLength={2}
    pattern="[A-Za-z]{2}"
    placeholder="MD"
    value={projectState5676}
    onChange={e=>setProjectState5676(
      e.target.value.toUpperCase().replace(/[^A-Z]/g,'')
    )}
  />
</label>
<label hidden={sameBilling7540&&Boolean(projectCustomerId)}>
  Installation ZIP Code
  <input
    aria-label="Installation ZIP code"
    required
    inputMode="numeric"
    pattern="[0-9]{5}(-[0-9]{4})?"
    placeholder="21016"
    value={projectZip5676}
    onChange={e=>setProjectZip5676(e.target.value)}
  />
</label>
<input
  type="hidden"
  name="location"
  value={
    projectStreet5676.trim().replace(/,\s*$/,'')+', '+
    projectCity5676.trim()+', '+
    projectState5676.trim().toUpperCase()+' '+
    projectZip5676.trim()
  }
/>
<label>Sales Associate<select aria-label="Sales Associate" name="sales_associate" required defaultValue={user.role==='SALES_ASSOCIATE'?user.id:''}><option value="">Choose associate</option>{people.filter(p=>p.role==='SALES_ASSOCIATE').map(p=><option key={p.id} value={p.id}>{employeeLabel(p)}</option>)}</select></label><label>Sales Manager<select aria-label="Sales Manager" name="reviewer" required defaultValue={user.role==='SALES_MANAGER'?user.id:''}><option value="">Choose reviewer</option>{people.filter(p=>p.role==='SALES_MANAGER').map(p=><option key={p.id} value={p.id}>{employeeLabel(p)}</option>)}</select></label>
{projectCustomerId&&projectHistoryLoading5664&&
  <p role="status">Checking this customer's existing projects...</p>}
{projectCustomerId&&projectHistoryError5664&&
  <p role="alert" className="error">
    Could not check existing projects: {projectHistoryError5664}
  </p>}
{projectCustomerId&&
 projectHistoryChecked5664===projectCustomerId&&
 !projectHistoryLoading5664&&
 !projectHistoryError5664&&(
   projectHistory5664.length===0?
   <p role="status">No existing projects found for this customer.</p>:
   <div style={{gridColumn:"1 / -1"}}>
     <div className="veridian-guide-banner veridian-guide-banner--info">
       <strong>Existing projects for this customer</strong>
       <ul>
         {projectHistory5664.map(p=>
           <li key={p.id}>
             <strong>{p.code}</strong> - {p.location} ({p.state})
           </li>
         )}
       </ul>
     </div>
     <label>
       Why is another project needed for this customer?
       <input name="duplicate_reason" maxLength={2000}/>
       <small>
         If another project already exists at this installation address,
         explain what makes this a separate job.
       </small>
     </label>
   </div>
 )}
</div><button disabled={busy||projectHistoryLoading5664||Boolean(projectHistoryError5664)||!projectCustomerId||projectHistoryChecked5664!==projectCustomerId}>Create draft</button><button type="button" className="quiet" onClick={()=>setPanel('projects')}>Close</button></form></section>}
 {['SALES_ASSOCIATE','SALES_MANAGER','COMPTROLLER'].includes(user.role)&&!['customer','project','accounts','customers','audit','dashboard','installation','completionInspection','technicianAssignments','contractorDirectory','visibleMsrs','productCatalog','salesHistory','salesWorkspace','managerHome','payrollPreview','financialReports'].includes(panel)&&<div className="workspace"
      style={user.role==='SALES_ASSOCIATE'
        ?{gridTemplateColumns:'minmax(0,1fr)'}
        :undefined}>
      {(!['SALES_ASSOCIATE','SALES_MANAGER'].includes(user.role)||!selected)&&
      <ProjectBrowser<Project> api={api}
        customerNames={Object.fromEntries(
          customers.map(customer=>[
            customer.id,
            customer.legal_name
          ])
        )}
        selectedId={selected?.id} refreshKey={projectRefresh} onChoose={project=>{void run(()=>openProjectDetail(project.id));}}/>}
 <article className={
      ['SALES_ASSOCIATE','SALES_MANAGER'].includes(user.role)&&!selected
        ?'sales-project-empty-5962':''
    }>
    {user.role==='SALES_ASSOCIATE'&&selected&&
      <button type="button" className="quiet"
        style={{marginBottom:14}}
        onClick={()=>{
          if(snapshot&&
             JSON.stringify(snapshot)!==msrSavedBaseline5696D&&
             !window.confirm(
               'You have unsaved changes. Leave this project?'
             ))return;
          setSelected(null);
          setPanel('projects');
        }}>
        Back to My projects
      </button>}
    {!selected?<section className="empty"><h2>Your commercial workspace</h2><p>Select a project to prepare its Master Sales Record or review an approval.</p></section>:<><section><div style={{
      display:'flex',
      justifyContent:'space-between',
      alignItems:'baseline',
      flexWrap:'wrap',
      gap:'8px 24px',
      marginBottom:8
    }}>
      <div style={{flex:'1 1 300px',minWidth:0}}>
      <h2 style={{margin:'0 0 6px'}}>
        {selected.pending?.snapshot.customer||
          selected.current_approved?.snapshot.customer||
          customers.find(item=>item.id===selected.customer)?.legal_name||
          'Customer name unavailable'}
      </h2>
      <p style={{margin:'4px 0'}}>
        {selected.location}
      </p>
      <h3 style={{margin:'6px 0'}}>
        {selected.code}
        {(selected.pending || selected.current_approved) &&
          <span style={{fontSize:'0.8em',fontWeight:600}}>
            {' | Version '}
            {selected.pending?.number ??
              selected.current_approved?.number}.0
          </span>}
      </h3>
      </div>
      <div style={{
        display:'flex',
        gap:12,
        flexWrap:'wrap',
        alignItems:'baseline',
        fontWeight:700
      }}>
        <span style={{fontSize:'1.5rem',fontWeight:700}}>
          Approval: {selected.current_approved
            ? `Version ${selected.current_approved.number}.0`
            : 'None yet'}
        </span>
        <span>
          {selected.pending
            ? selected.current_approved
              ? `Pending: Version ${selected.pending.number}.0 - ${selected.pending.status}`
              : `Status: ${selected.pending.status}`
            : `Status: ${selected.state}`}
        </span>
      </div>
    </div>


<div className="veridian-msr-toolbar-7652B">
<details className="veridian-msr-instructions-5686" style={{margin:0,padding:0,border:"none",background:"transparent"}}><summary style={{display:"inline-block",cursor:"pointer",background:"#142B3B",color:"#FFFFFF",padding:"10px 14px",borderRadius:"4px",fontWeight:600}}>Instructions</summary><div className="veridian-guide-banner veridian-guide-banner--info"><strong>Master Sales Record - How to use this screen</strong><p><strong>Step 1 - Complete the record.</strong> Check the customer, work scope, prices, equipment, materials, and financing choice. Financing classification and the customer's payment arrangement are selected separately. A payment exception requires its own documented CEO approval before installation. Approved historical MSRs remain unchanged.</p><p><strong>Step 2 - Save or submit.</strong> Select Save draft to keep editing later. Select Submit for approval when the record is ready for review.</p><p><strong>Step 3 - Review and approval.</strong> The assigned Sales Manager or Comptroller can correct a submitted MSR with a reason. Saving creates a new version and preserves the original. A different authorized reviewer must approve the corrected version.</p><p><strong>Step 4 - Protect approved records.</strong> An approved version is locked. To change commercial information, enter a revision reason and create a new version. Use Version history to review earlier records.</p></div></details>
<button className="quiet" onClick={()=>void run(async()=>setHistory(await api<MSR[]>(`projects/${selected.id}/history/`)))}>Version history</button>

 {user.role==='SALES_ASSOCIATE'&&!selected.pending&&
    <button type="button" className="quiet"
      onClick={()=>setMsrStep5696D('documents')}
      aria-current={
        msrStep5696D==='documents'?'step':undefined}>
      6. Documents &amp; Signing
    </button>}
  <DraftHistory5697L
    key={selected.id}
    projectId={selected.id}
    saveSequence={selected.pending?.edit_sequence ?? 0}
    canRestore={Boolean(editable &&
      selected.pending &&
      ['DRAFT', 'REJECTED'].includes(selected.pending.status))}
    unsavedChanges={Boolean(snapshot &&
      JSON.stringify(snapshot) !== msrSavedBaseline5696D)}
    restore={async (entryId, restoreReason) => {
      if (!selected.pending) {
        throw new Error('No active draft is available.');
      }
      if (snapshot &&
          JSON.stringify(snapshot) !== msrSavedBaseline5696D) {
        throw new Error('Save or discard unsaved changes first.');
      }
      await api(
        `projects/${selected.id}/restore-draft/`,
        'POST',
        {
          history_entry_id: entryId,
          expected_msr_id: selected.pending.id,
          expected_sequence: selected.pending.edit_sequence,
          reason: restoreReason,
        }
      );
      await refresh(selected.id);
      setMsrFeedback('Earlier draft restored as a new audited save.');
    }}
   load={(id)=>api<DraftHistoryResponse5697L>(
     `projects/${id}/draft-history/`
   )}
 />
</div>
 {selected.current_approved&&
  <details className="veridian-approved-msr-7543">

    <summary>

      View approved version {selected.current_approved.number}.0

    </summary>

    <div className="veridian-approved-record-7543">

      <div className="veridian-approved-status-7543">

        <strong>Approved Master Sales Record</strong>

        <p>
          Version {selected.current_approved.number}.0
          {' - '}
          Read-only approved record
        </p>

        <p>
          Prepared by: {
            people.find(
              person=>person.id===
                selected.current_approved!.prepared_by
            )
              ? employeeLabel(
                  people.find(
                    person=>person.id===
                      selected.current_approved!.prepared_by
                  )!
                )
              : 'Employee name unavailable'
          }
        </p>

        <p>
          Version created: {
            new Date(selected.current_approved.created_at)
              .toLocaleString('en-US',{
                timeZone:'America/New_York',
                dateStyle:'medium',
                timeStyle:'short'
              })
          } ET
        </p>

      </div>

      <SubmittedMSRReview7515
        data={selected.current_approved.snapshot}
      />

    </div>

  </details>}
 {history.map(v=><details key={v.id}>
      <summary>Version {v.number}.0 - {v.status}</summary>
      <MSRRevisionSummary5354
        version={v}
        sourceVersion={history.find(previous=>previous.id===v.source)}
      />
      <Summary data={v.snapshot}/>
    </details>)}
 {selected.pending&&snapshot?<>

{user.role==='SALES_ASSOCIATE'&&
 selected.sales_associate===user.id&&
 selected.state!=='CANCELLED'&&
 selected.pending.status==='SUBMITTED'&&
 <section style={{
   border:'2px solid #C39A58',
   borderRadius:8,
   padding:16,
   margin:'12px 0'
 }}>
   <h3>Awaiting Sales Manager approval</h3>
   <p>
     Need to correct something? Withdraw this record,
     make your corrections and submit it again.
     Your existing information will be preserved.
   </p>
   <button type="button"
     disabled={busy}
     onClick={()=>void run(async()=>{
       if(!selected.pending)
         throw new Error('Submitted MSR unavailable.');

       if(!window.confirm(
         'Withdraw this MSR from approval so you can make corrections?'
       ))return;

       await api(
         `msrs/${selected.pending.id}/transition/`,
         'POST',
         {
           action:'withdraw_for_correction',
           expected_sequence:selected.pending.edit_sequence
         }
       );

       await refresh(selected.id);
       setMsrStep5696D('customer');
       setMsrFeedback(
         'MSR withdrawn. Make your corrections and submit again.'
       );
     })}>
     Withdraw for correction
   </button>
 </section>}

{user.role==='SALES_ASSOCIATE'&&
  <div style={{
    margin:'16px 0',
    padding:'14px',
    border:'1px solid #829DAA',
    borderRadius:8
  }}>
    <div aria-label="Master Sales Record steps"
      style={{
        display:'flex',
        flexWrap:'wrap',
        gap:8,
        marginBottom:14
      }}>
      {MSR_STEPS_5696D.map(step=>
        <button key={step.id} type="button"
          className={msrStep5696D===step.id?'':'quiet'}
          aria-current={msrStep5696D===step.id?'step':undefined}
          onClick={()=>setMsrStep5696D(step.id)}>
          {step.label}
        </button>
      )}
    </div>

    <div style={{
      display:'flex',
      gap:12,
      alignItems:'center',
      flexWrap:'wrap'
    }}>

      <strong role="status" aria-live="polite">
        {busy?'Processing...':
          snapshot&&
          JSON.stringify(snapshot)!==msrSavedBaseline5696D
            ?'Unsaved changes'
            :'No unsaved changes detected'}
      </strong>

    </div>
  </div>}
{(user.role!=='SALES_ASSOCIATE'||
       msrStep5696D!=='documents')&&<>
{managerCanCorrect&&
  <section aria-label="Submitted MSR review">
    <h3>1. Review the submitted information</h3>

    <SubmittedMSRReview7515
      data={selected.pending.snapshot}
    />

    {!managerCorrection7515&&
      <button type="button" className="quiet"
        disabled={busy}
        onClick={()=>{
          setManagerCorrection7515(true);
          setCustomerConfirmations6793({});
          setConfirmationErrors6793(false);
          setMsrFeedback('');
        }}>
        Make corrections
      </button>}
  </section>}

{(!managerCanCorrect||managerCorrection7515)&&<>
  {managerCanCorrect&&
    <div className="veridian-guide-banner veridian-guide-banner--caution">
      <strong>Manager correction</strong>
      <p>
        Correct the information below and provide the reason.
        Saving a correction creates a new version and requires
        independent approval.
      </p>

      <button type="button" className="quiet"
        disabled={busy}
        onClick={()=>{
          if(
            msrHasUnsavedChanges7511&&
            !window.confirm('Discard unsaved manager corrections?')
          )return;

          const pending = selected.pending;

          if (!pending) {
            setError('The submitted MSR is no longer available. Refresh the project.');
            return;
          }

          setSnapshot(pending.snapshot);
          setMsrSavedBaseline5696D(
            JSON.stringify(pending.snapshot)
          );
          setManagerCorrection7515(false);
          setCustomerConfirmations6793({});
          setConfirmationErrors6793(false);
          setReason('');
          setMsrFeedback('');
          setError('');
        }}>
        Return to submitted information
      </button>
    </div>}

<fieldset disabled={!editable||busy}>
  <div style={{
    display:'flex',
    gap:24,
    flexWrap:'wrap',
    marginBottom:16,
    padding:12,
    border:'1px solid #829DAA',
    borderRadius:8
  }}>
    <div>
      <strong>Sales Associate</strong>
      <div>{people.find(p=>p.id===selected.sales_associate)
        ? employeeLabel(people.find(p=>p.id===selected.sales_associate)!)
        : 'Assigned associate unavailable'}</div>
    </div>
    <div>
      <strong>Sales Manager</strong>
      <div>{people.find(p=>p.id===selected.reviewer)
        ? employeeLabel(people.find(p=>p.id===selected.reviewer)!)
        : 'Assigned manager unavailable'}</div>
    </div>
  </div>
  <div className="grid">{(['customer','contact','customer_phone','customer_email','billing_address','project_location','project_city','project_state','project_zip','scope','base_price','discount','tax','total_price','payment_terms','commercial_notes'] as const)
.map(key=><React.Fragment key={key}>
{(user.role!=='SALES_ASSOCIATE'||
  msrGroup5696G(key)===msrStep5696D||
  (key==='base_price'&&msrStep5696D==='pricing'))&&
<>
{user.role==='SALES_ASSOCIATE'&&msrStep5696D==='customer'&&
 key==='customer'&&
 <h3 style={{gridColumn:'1 / -1',margin:'4px 0'}}>
   Customer information
 </h3>}
{user.role==='SALES_ASSOCIATE'&&msrStep5696D==='customer'&&
 key==='billing_address'&&
 <h3 style={{gridColumn:'1 / -1',margin:'12px 0 4px'}}>
   Addresses
 </h3>}
{key==='scope'&&<>
  <ScopeWorkBuilder
    value={snapshot.scope}
    onChange={value=>{
      setSnapshot({
        ...snapshot,
        scope:value,
        description_of_work:deriveCommercialWorkType7539(
          value
        ),
      });
      setPrimaryWorkCategory(
        inferPrimaryWorkCategory(value)
      );
    }}
  />

  {deriveCommercialWorkType7539(snapshot.scope)
    ? null
    :(
  <label style={{gridColumn:'1 / -1'}}>
    <strong>Description of work</strong>
    <select
      aria-label="Description of work"
      value={snapshot.description_of_work??''}
      onChange={event=>setSnapshot({
        ...snapshot,
        description_of_work:event.target.value,
      })}
    >
      <option value="">Choose commercial work classification</option>
      <option value="New installation">
        New installation
      </option>
      <option value="Remove existing equipment and replace with new equipment">
        Replace existing equipment
      </option>
      <option value="Service and maintenance of existing equipment">
        Service and maintenance
      </option>
    </select>
    <span className="muted">
      Confirm the classification for the customer documents.
      The detailed Scope of Work remains unchanged.
    </span>
  </label>
    )}

</>}
{key==='base_price'&&
 (user.role!=='SALES_ASSOCIATE'||msrStep5696D==='equipment')&&
 <div style={{gridColumn:'1 / -1'}}><EquipmentCatalogEditor4534 api={api} primaryCategory={primaryWorkCategory} items={snapshot.equipment} onChange={items=>setSnapshot({...snapshot,equipment:items})}/><MaterialsChecklist5333 items={snapshot.materials} onChange={items=>setSnapshot({...snapshot,materials:items})}/></div>}
{key==='billing_address'&&
  user.role==='SALES_ASSOCIATE'&&
  <StructuredAddress7540
    key={selected.id}
    title="Billing address"
    name="msr_billing_address_7541"
    initial={snapshot.billing_address}
    draftAllowed
    onChange={value=>{
      const parsed=parseAddress7540(value);

      if(msrSameBilling7541&&parsed){

        setSnapshot({
          ...snapshot,
          billing_address:value,
          project_location:parsed.street,
          project_city:parsed.city,
          project_state:parsed.state,
          project_zip:parsed.zip,
          expedited_customer_explanation:undefined,
          confirm_customer_authority:undefined,
          customer_authority_confirmed:undefined,
        });

      }else{

        if(!parsed)setMsrSameBilling7541(false);

        setSnapshot({
          ...snapshot,
          billing_address:value,
        });
      }
    }}
  />}

{!(user.role==='SALES_ASSOCIATE'&&
  (
    key==='billing_address'||
    (
      msrSameBilling7541&&
      ['project_location','project_city','project_state','project_zip']
        .includes(key)
    )
  )
)&&
  (key!=='base_price'||user.role!=='SALES_ASSOCIATE'||
  msrStep5696D==='pricing')&&
  (user.role!=='SALES_ASSOCIATE'||
  msrStep5696D!=='pricing')&&
  <label style={key==='scope'?{gridColumn:'1 / -1'}:undefined}>{key==='scope'?'Final Scope of Work - Review before submitting':FIELD_LABELS[key]}{['scope','payment_terms','commercial_notes'].includes(key)?<textarea aria-label={key==='scope'?'Final Scope of Work - Review before submitting':FIELD_LABELS[key]} rows={key==='scope'?8:undefined} style={key==='scope'?{width:'100%',minHeight:'180px',resize:'vertical'}:undefined} value={snapshot[key]??''} onChange={e=>setSnapshot({...snapshot,[key]:e.target.value,...(key==='scope'?{description_of_work:deriveCommercialWorkType7539(e.target.value)}:{})})}/>:<input aria-label={FIELD_LABELS[key]} value={snapshot[key]??''} onChange={e=>{
      const next={...snapshot,[key]:e.target.value};
      if (
        ['customer','contact','customer_email'].includes(key) &&
        e.target.value!==snapshot[key]
      ) {
        delete next.customer_age_category;
        delete next.customer_age_verified_by;
        delete next.customer_age_verified_at;
        delete next.confirm_customer_age;
      }
      if (
        [
          'customer','contact','customer_email',
          'project_location','project_city',
          'project_state','project_zip'
        ].includes(key)&&
        e.target.value!==snapshot[key]
      ){
        delete next.expedited_customer_explanation;
        delete next.customer_authority_confirmed;
        delete next.customer_authority_recorded_by;
        delete next.customer_authority_recorded_at;
        delete next.confirm_customer_authority;
      }
      setSnapshot(next);
    }}/>}</label>}

{key==='scope'&&user.role==='SALES_ASSOCIATE'&&
  <ConsultedInstallationManager7951
    api={api}
    projectId={selected.id}
    snapshot={snapshot}
    onChange={setSnapshot}
  />}



{key==='customer_email'&&
  <div className="customer-age-verification-5985">

    <h3>Customer age verification</h3>

    <p>
      Confirm the customer's age by reviewing their
      driver's license or other acceptable identification.
    </p>

    {([
      ['ADULT_UNDER_65','Customer is 18-64 years old'],
      ['AGE_65_OR_OLDER','Customer is 65 years of age or older'],
    ] as const).map(([value,label])=>
      <label className="customer-age-option-5985" key={value}>
        <input
          type="radio"
          name="customer-age-category"
          checked={snapshot.customer_age_category===value}
          disabled={
            !editable || busy ||
            user.role!=='SALES_ASSOCIATE' ||
            selected.sales_associate!==user.id
          }
          onChange={()=>setSnapshot({
            ...snapshot,
            customer_age_category:value,
            installation_preference:
              snapshot.customer_age_category===value
                ? snapshot.installation_preference
                : undefined,
            preferred_installation_date:
              snapshot.customer_age_category===value
                ? snapshot.preferred_installation_date
                : undefined,
            expedited_customer_explanation:
              snapshot.customer_age_category===value
                ? snapshot.expedited_customer_explanation
                : undefined,
            customer_age_verified_by:undefined,
            customer_age_verified_at:undefined,
            confirm_customer_age:true,
            confirm_customer_authority:undefined,
            customer_authority_confirmed:undefined,
            customer_authority_recorded_by:undefined,
            customer_authority_recorded_at:undefined,
          })}
        />
        <span>{label}</span>
      </label>
    )}

    {!ageVerificationReady&&
      <p className="muted">
        Required before submitting the MSR for approval.
      </p>}

    {snapshot.confirm_customer_age&&
      <p className="muted">
        Your verification will be recorded when you save.
      </p>}

    {snapshot.customer_age_verified_at&&
      !snapshot.confirm_customer_age&&
      <p className="muted">
        Age verification recorded {
          new Date(
            snapshot.customer_age_verified_at
          ).toLocaleString('en-US',{
            timeZone:'America/New_York',
            dateStyle:'medium',
            timeStyle:'short',
          })
        } ET.
      </p>}

    {user.role!=='SALES_ASSOCIATE'&&
      <p className="muted">
        Customer age must be verified by the assigned Sales Associate.
      </p>}

    <section style={{
      borderTop:'1px solid #829DAA',
      paddingTop:14,
      marginTop:16
    }}>
      <h3>Customer installation preference</h3>

      <InstallationPreference7607
        key={selected.id}
        projectId={selected.id}
        snapshot={snapshot}
        disabled={
          !editable||busy||!ageVerificationReady||
          user.role!=='SALES_ASSOCIATE'||
          selected.sales_associate!==user.id
        }
        api={api}
        onChange={setSnapshot}
      />
    </section>

    <section style={{
      borderTop:'1px solid #829DAA',
      paddingTop:14,
      marginTop:16
    }}>
      <h3>Customer signing authority</h3>
      {user.role==='SALES_ASSOCIATE'&&
       selected.sales_associate===user.id ? <>
        <label style={{
          display:'flex',
          alignItems:'flex-start',
          gap:10
        }}>
          <input
            type="checkbox"
            aria-label="Customer signing authority"
            disabled={!editable||busy||!ageVerificationReady}
            checked={
              snapshot.confirm_customer_authority ??
              (snapshot.customer_authority_confirmed===true)
            }
            onChange={event=>setSnapshot({
              ...snapshot,
              confirm_customer_authority:event.target.checked
            })}
            style={{width:18,height:18,marginTop:3}}
          />
          <span>
            The customer confirms that they have the
            authority to sign the agreement for this project.
          </span>
        </label>
        <p className="muted">
          Required before submitting the Master Sales Record
          for approval.
        </p>
      </>:<>
        <p role="status">
          {snapshot.customer_authority_confirmed===true&&
           snapshot.customer_authority_recorded_by===selected.sales_associate
            ? 'Confirmed by the assigned Sales Associate.'
            : 'Awaiting confirmation from the Sales Associate.'}
        </p>
      </>}
      {snapshot.customer_authority_recorded_at&&
       snapshot.confirm_customer_authority===undefined&&
       <p className="muted">
         Confirmation recorded {
           new Date(snapshot.customer_authority_recorded_at)
             .toLocaleString('en-US',{
               timeZone:'America/New_York',
               dateStyle:'medium',
               timeStyle:'short'
             })
         } ET.
       </p>}
    </section>
  </div>}

{key==='project_location'&&
  user.role==='SALES_ASSOCIATE'&&
  <section className="veridian-project-customer-7540">

    <h3>Installation address</h3>

    <label className="veridian-same-billing-7540">

      <input
        type="checkbox"
        checked={msrSameBilling7541}
        disabled={!parseAddress7540(
          snapshot.billing_address||''
        )}
        onChange={event=>{

          const checked=event.target.checked;

          setMsrSameBilling7541(checked);

          if(!checked)return;

          const parsed=parseAddress7540(
            snapshot.billing_address||''
          );

          if(!parsed)return;

          setSnapshot({
            ...snapshot,
            project_location:parsed.street,
            project_city:parsed.city,
            project_state:parsed.state,
            project_zip:parsed.zip,
            expedited_customer_explanation:undefined,
            confirm_customer_authority:undefined,
            customer_authority_confirmed:undefined,
          });
        }}/>

      <span>Same as billing address</span>

    </label>

    {msrSameBilling7541&&
      <p>
        {formatAddress7540({
          street:snapshot.project_location||'',
          city:snapshot.project_city||'',
          state:snapshot.project_state||'',
          zip:snapshot.project_zip||'',
        })}
      </p>}

  </section>}

{key==='project_location'&&user.role!=='SALES_ASSOCIATE'&&
  <div style={{gridColumn:'1 / -1',marginBottom:8}}>
    <button type="button" className="quiet"
      disabled={!editable || !snapshot.billing_address.trim()}
      onClick={()=>{
        const address = snapshot.billing_address.trim();
        const match = address.match(
          /^\s*(.+?),\s*([^,]+),\s*([A-Za-z]{2})\s+(\d{5}(?:-\d{4})?)\s*$/
        );

        if(!match){
          setError(
            'Enter the complete billing address, including street, city, state and ZIP, before copying it.'
          );
          return;
        }

        setError('');
        setSnapshot({
          ...snapshot,
          customer_authority_confirmed:undefined,
          customer_authority_recorded_by:undefined,
          customer_authority_recorded_at:undefined,
          confirm_customer_authority:undefined,
          project_location:match[1].trim(),
          project_city:match[2].trim(),
          project_state:match[3].toUpperCase(),
          project_zip:match[4]
        });
      }}>
      Same as billing address
    </button>
    <p className="muted" style={{margin:'5px 0'}}>
      Copies the street, city, state and ZIP into the
      installation address. You can change the installation
      address if necessary.
    </p>
  </div>}

{key==='contact'&&
  <div style={{
    gridColumn:'1 / -1',
    display:'flex',
    gap:14,
    alignItems:'center',
    flexWrap:'wrap',
    marginBottom:8
  }}>
    <button type="button" className="quiet"
      disabled={!editable||busy||!snapshot.customer.trim()}
      onClick={()=>setSnapshot({
        ...snapshot,contact:snapshot.customer,
         customer_authority_confirmed:undefined,
         customer_authority_recorded_by:undefined,
         customer_authority_recorded_at:undefined,
         confirm_customer_authority:undefined,
         customer_age_category:undefined,
         customer_age_verified_by:undefined,
         customer_age_verified_at:undefined,
         confirm_customer_age:undefined
      })}>
      Use customer name as contact
    </button>
    {customers.find(c=>c.id===selected.customer)?.primary_contact?.name &&
      <button type="button" className="quiet"
        onClick={()=>{
          const contact=customers.find(
            c=>c.id===selected.customer
          )?.primary_contact?.name;
          if(contact)setSnapshot({
             ...snapshot,contact,
             customer_authority_confirmed:undefined,
             customer_authority_recorded_by:undefined,
             customer_authority_recorded_at:undefined,
             confirm_customer_authority:undefined,
             customer_age_category:undefined,
             customer_age_verified_by:undefined,
             customer_age_verified_at:undefined,
             confirm_customer_age:undefined,
           });
        }}>
        Use primary contact
      </button>}
  </div>}
</>}</React.Fragment>)}

{user.role==='SALES_ASSOCIATE'&&
 msrStep5696D==='pricing'&&
 <SalesPricing5762 value={snapshot} onChange={setSnapshot}/>}

{user.role!=='SALES_ASSOCIATE'&&<>
<label>
  Intended payment method
  <select
    aria-label="Intended payment method"
    value={snapshot.payment_method??''}
    onChange={event=>setSnapshot({
      ...snapshot,
      payment_method:event.target.value,
    })}
  >
    <option value="">Choose payment method</option>
    <option value="EFT">Electronic funds transfer (EFT)</option>
    <option value="cash">Cash</option>
    <option value="cashier's check">Cashier's check</option>
  </select>
</label>
<div style={{gridColumn:'1 / -1',margin:'10px 0 14px'}}>
      <label style={{display:'flex',alignItems:'center',gap:10,width:'auto'}}>
        <input
          type="checkbox"
          aria-label="Marketing Promotion"
          style={{width:18,height:18,minWidth:18,margin:0}}
          checked={snapshot.marketing_promotion===true}
          onChange={event=>setSnapshot({
            ...snapshot,
            marketing_promotion:event.target.checked
          })}
        />
        <strong>Marketing Promotion</strong>
      </label>
      <p className="muted" style={{margin:'5px 0 0'}}>
        Identifies a marketing promotion associated with this project.
        This checkbox does not change the selling price or create a
        customer benefit. Record approved discounts or company-paid
        benefits separately.
      </p>
    </div>
    <label>Financing<select aria-label="Financing" value={snapshot.financing_type??''} onChange={e=>setSnapshot({...snapshot,financing_type:e.target.value})}><option value="">Choose financing</option><option value="NON_FINANCED">Non-financed</option><option value="FINANCED">Financed</option></select></label><label>Payment arrangement
  <select aria-label="Payment arrangement"
    value={snapshot.payment_option}
    onChange={e=>{
      const option=e.target.value;
      const terms=option==='50_PERCENT_DEPOSIT'
        ? '50% deposit due the day before installation; remaining 50% due after installation.'
        : option==='100_PERCENT_COMPLETION'
          ? '100% of the project price due upon completion.'
          : snapshot.payment_option==='OTHER_APPROVAL_REQUIRED'
            ? snapshot.payment_terms : '';
      setSnapshot({...snapshot,payment_option:option,payment_terms:terms});
    }}>
    <option value="">Choose payment arrangement</option>
    <option value="50_PERCENT_DEPOSIT">50% deposit day before installation; balance after installation</option>
    <option value="100_PERCENT_COMPLETION">100% upon completion</option>
    <option value="OTHER_APPROVAL_REQUIRED">Other - Describe proposed terms</option>
  </select>
</label></>}</div></fieldset>
</>}
{user.role==='SALES_ASSOCIATE'&&editable&&
 selected.pending.status!=='SUBMITTED'&&
 (msrStep5696D==='customer'||
  msrStep5696D==='scope'||
  msrStep5696D==='equipment'||
  msrStep5696D==='pricing')&&
 <div style={{display:'flex',flexWrap:'wrap',
              gap:12,margin:'16px 0',alignItems:'center'}}>
   <button type="button" disabled={busy}
     onClick={()=>void run(()=>change('edit'))}>
     Save draft
   </button>
   

    {msrSectionIssues7541(msrStep5696D).length>0&&
      <div className="veridian-validation-7541"
        role="status">

        <strong>Complete this section before continuing</strong>

        <ul>
          {msrSectionIssues7541(msrStep5696D).map(issue=>
            <li key={issue}>{issue}</li>
          )}
        </ul>

        <p>You can still select Save draft and return later.</p>

      </div>}

<button type="button" className="quiet" disabled={busy||msrSectionIssues7541(msrStep5696D).length>0}
     onClick={()=>void run(async()=>{
       if(!selected?.pending||!snapshot)
         throw new Error('No editable draft is available.');
       if(JSON.stringify(snapshot)!==msrSavedBaseline5696D){
         await change('edit');
       }
       setMsrStep5696D(
         msrStep5696D==='customer'?'scope':
         msrStep5696D==='scope'?'equipment':
         msrStep5696D==='equipment'?'pricing':'review'
       );
     })}>
     Continue
   </button>
 </div>}
{!submitPaymentReady&&editable&&
    (user.role!=='SALES_ASSOCIATE'||
     msrStep5696D==='pricing'||msrStep5696D==='review')&&
    <p role="status" className="muted">
      Choose financing and an agreed payment arrangement. Other terms can be saved in a draft but require a separate approval workflow before submission.
    </p>}

</>}
{user.role==='SALES_ASSOCIATE'&&
  msrStep5696D==='review'&&editable&&
  (['customer','scope','pricing'] as MSRStep5696D[])
    .some(step=>msrSectionIssues7541(step).length>0)&&

  <section className="veridian-validation-7541">

    <strong>Information still required</strong>

    {(['customer','scope','pricing'] as MSRStep5696D[])
      .filter(step=>msrSectionIssues7541(step).length>0)
      .map(step=>
        <div key={step}>

          <ul>
            {msrSectionIssues7541(step).map(issue=>
              <li key={issue}>{issue}</li>
            )}
          </ul>

          <button
            type="button"
            className="quiet"
            disabled={busy}
            onClick={()=>{
              setError('');
              setMsrFeedback('');
              setMsrStep5696D(step);
            }}>

            Return to {step==='customer'
              ?'Customer'
              :step==='scope'
                ?'Scope of Work'
                :'Pricing'}

          </button>

        </div>
      )}

    <p>Save your draft at any time.</p>

  </section>}

{user.role==='SALES_ASSOCIATE'&&msrStep5696D==='review'&&snapshot&&
 <section style={{padding:18,border:'1px solid #829DAA',
                   borderRadius:8,margin:'16px 0'}}>
  <h3 style={{fontSize:'1.2rem',marginBottom:6}}>
      Review Your Sale - Master Sales Record (MSR)
    </h3>
    <p className="muted" style={{fontSize:'0.95rem',marginTop:0}}>
      Review the information below before submitting it for approval.
    </p>
     {!commercialFieldsReady7469&&
     <div role="alert">
       <p>
         Confirm the description of work and intended
         payment method before submitting.
       </p>
       <button type="button" className="quiet"
         onClick={()=>setMsrStep5696D('scope')}>
         Return to Scope of Work
       </button>
       <button type="button" className="quiet"
         onClick={()=>setMsrStep5696D('pricing')}>
         Return to Pricing
       </button>
     </div>}
<p><strong>Customer:</strong> {snapshot.customer}</p>
   <p><strong>Customer age:</strong> {
     snapshot.customer_age_category==='ADULT_UNDER_65'
       ? '18-64 years old'
       : snapshot.customer_age_category==='AGE_65_OR_OLDER'
         ? '65 years of age or older'
         : 'Verification required'
   }</p>
   {!ageVerificationReady&&
     <div role="alert">
       <p>Verify the customer's age before submitting.</p>
       <button type="button" className="quiet"
         onClick={()=>setMsrStep5696D('customer')}>
         Return to customer information
       </button>
     </div>}
   <p><strong>Customer signing authority:</strong> {
     (
    snapshot.confirm_customer_authority===true||
    (
      snapshot.confirm_customer_authority!==false&&
      snapshot.customer_authority_confirmed===true&&
      snapshot.customer_authority_recorded_by===selected.sales_associate
    )
)
       ? 'Confirmed'
       : 'Confirmation required'
   }</p>
   {!((
    snapshot.confirm_customer_authority===true||
    (
      snapshot.confirm_customer_authority!==false&&
      snapshot.customer_authority_confirmed===true&&
      snapshot.customer_authority_recorded_by===selected.sales_associate
    )
))&&
     <div role="alert">
       <p>Confirm customer signing authority before submitting.</p>
       <button type="button" className="quiet"
         onClick={()=>setMsrStep5696D('customer')}>
         Return to customer information
       </button>
     </div>}
  <p><strong>Preferred installation:</strong> {
      installationPreferenceLabel7651(snapshot)
    }</p>
  {snapshot.expedited_customer_explanation?.trim()&&
      <section>
        <h4>Customer's expedited service explanation</h4>
        <p style={{whiteSpace:'pre-wrap',overflowWrap:'anywhere'}}>
          {snapshot.expedited_customer_explanation}
        </p>
        <p className="muted">
          Customer signature and management decisions are required.
        </p>
      </section>}
  <p><strong>Installation:</strong> {snapshot.project_location}</p>
  <p><strong>Scope of Work:</strong></p>
  <p style={{whiteSpace:'pre-wrap'}}>
    {snapshot.scope||'Not entered'}
  </p>
  <div><p><strong>Description of work:</strong>{' '}{snapshot.description_of_work||'Not recorded'}</p><p><strong>Intended payment method:</strong>{' '}{snapshot.payment_method||'Not recorded'}</p><CommercialReview6795 data={snapshot}/></div>
   <p className="muted">
    Saving a draft does not submit or approve this record.
  </p>
 </section>}
<div className="actions">{editable&&selected.pending.status!=='SUBMITTED'&&<>
    {user.role!=='SALES_ASSOCIATE'&&
      <button disabled={busy} onClick={()=>void run(()=>change('edit'))}>
        Save draft
      </button>}{(user.role!=='SALES_ASSOCIATE'||
 msrStep5696D==='review')&&<div style={{display:"flex",alignItems:"center",flexWrap:"wrap",gap:18,gridColumn:"1 / -1",margin:"12px 0"}}><button disabled={busy||
    (
      ['customer','scope','pricing'] as MSRStep5696D[]
    ).some(step=>msrSectionIssues7541(step).length>0)
    ||!ageVerificationReady||!((
    snapshot.confirm_customer_authority===true||
    (
      snapshot.confirm_customer_authority!==false&&
      snapshot.customer_authority_confirmed===true&&
      snapshot.customer_authority_recorded_by===selected.sales_associate
    )
))||!submitPaymentReady||!commercialFieldsReady7469||!(Number(snapshot.total_price)>0)} title={!submitPaymentReady?'Choose financing and an authorized payment arrangement before submitting.':undefined} onClick={()=>void run(async()=>{setMsrFeedback('');if(!ageVerificationReady)throw new Error('Verify customer age before submitting.');if(!((
    snapshot.confirm_customer_authority===true||
    (
      snapshot.confirm_customer_authority!==false&&
      snapshot.customer_authority_confirmed===true&&
      snapshot.customer_authority_recorded_by===selected.sales_associate
    )
)))throw new Error('Confirm customer signing authority before submitting.');if(!submitPaymentReady)throw new Error('Choose financing and an authorized payment arrangement before submitting.');if(!commercialFieldsReady7469)throw new Error('Confirm the description of work and intended payment method before submitting.');if(!(Number(snapshot.total_price)>0))throw new Error('Enter a total project price greater than $0 before submitting.');const saved=await api<MSR>(`msrs/${selected.pending!.id}/transition/`,'POST',{action:'edit',expected_sequence:selected.pending!.edit_sequence,snapshot});await api(`msrs/${saved.id}/transition/`,'POST',{action:'submit',expected_sequence:saved.edit_sequence});const submittedProject=await api<Project>(`projects/${selected.id}/`);choose(submittedProject);setProjectRefresh(n=>n+1);setMsrFeedback('Master Sales Record submitted for review. Approval is still required.');})}>Submit for Approval</button><div style={{flex:"1 1 270px",maxWidth:680}}><div style={{fontSize:"1.15rem",fontWeight:800,lineHeight:1.35,color:"#142B3B"}}>No documents are sent to the customer at this stage.</div><div style={{fontSize:"0.95rem",fontWeight:600,lineHeight:1.5,marginTop:5}}>Manager approval and required checks must be completed before documents are sent.</div></div></div>}</>}{managerCanCorrect&&editable&&managerCorrection7515&&
      <div style={{width:'100%'}}>
      <label>
        Reason for manager correction
        <textarea
          aria-label="Reason for manager correction"
          value={reason}
          disabled={busy}
          onChange={event=>setReason(event.target.value)}
        />
      </label>
      <button
        disabled={busy||!reason.trim()}
        onClick={()=>void run(async()=>{
          await change('edit');
          setMsrFeedback(
            'Manager correction saved as a new version. The original is preserved. Independent approval is required.'
          );
        })}>
        Save manager correction
      </button>
      </div>}
    {selected.state!=='CANCELLED'&&
      selected.pending.status==='SUBMITTED'&&
      approver&&!managerCorrection7515&&<>
      {user.role==='SALES_MANAGER'&&
       selected.pending.prepared_by!==user.id&&
       selected.pending.created_by!==user.id&&
       <section style={{
         width:'100%',
         border:'2px solid #C39A58',
         borderRadius:8,
         padding:18,
         margin:'12px 0',
         background:'#F7F8F5'
       }}>
         <h3>2. Confirm and approve</h3>
         {selected.pending.snapshot.customer_authority_confirmed!==true||
          selected.pending.snapshot.customer_authority_recorded_by!==selected.sales_associate
          ? <div role="alert">
              <p className="error">
                The Sales Associate must confirm customer
                signing authority before you can approve this MSR.
              </p>
              <button type="button"
                disabled={busy}
                onClick={()=>void run(async()=>{
                  if(!selected.pending)
                    throw new Error('Submitted MSR unavailable.');
                  await api(
                    `msrs/${selected.pending.id}/transition/`,
                    'POST',
                    {
                      action:'return_for_correction',
                      expected_sequence:selected.pending.edit_sequence,
                      reason:'Customer signing authority confirmation required.'
                    }
                  );
                  await refresh(selected.id);
                  setMsrFeedback(
                    'Returned to the Sales Associate for confirmation.'
                  );
                })}>
                Return for correction
              </button>
            </div>
          : <p style={{color:'#087F75',fontWeight:700}}>
              Customer signing authority confirmed by the Sales Associate.
            </p>}
         <p>Speak directly with the customer before approving this MSR.</p>
         <p className="muted">
           Confirm the submitted information shown above
           before recording your approval.
         </p>
         <p><strong>Customer:</strong>{' '}
           {selected.pending.snapshot.contact||
            selected.pending.snapshot.customer}</p>
         <p><strong>Email:</strong>{' '}
           {selected.pending.snapshot.customer_email}</p>
         <p><strong>Total selling price:</strong>{' '}
           {Number(selected.pending.snapshot.total_price)
             .toLocaleString('en-US',{
               style:'currency',currency:'USD'
             })}</p>
         {confirmationErrors6793&&
          confirmationItems6793.some(
            ([key])=>customerConfirmations6793[key]!==true
          )&&
          <p role="alert" className="error">
            Complete the required confirmations before approving.
          </p>}
         {confirmationItems6793.map(([key,label])=>{
           const missing=confirmationErrors6793&&
             customerConfirmations6793[key]!==true;
           return <div key={key} style={{
             border:missing?'1px solid #B42318':'1px solid transparent',
             borderRadius:5,
             padding:8,
             marginBottom:5
           }}>
             <label style={{
               display:'flex',
               alignItems:'flex-start',
               gap:10
             }}>
               <input
                 id={'approval-6793-'+key}
                 type="checkbox"
                 checked={customerConfirmations6793[key]===true}
                 aria-required="true"
                 aria-invalid={missing||undefined}
                 disabled={busy}
                 style={{
                   width:'auto',
                   flex:'0 0 auto',
                   margin:'3px 0 0'
                 }}
                 onChange={event=>
                   setCustomerConfirmations6793(current=>({
                     ...current,
                     [key]:event.target.checked
                   }))
                 }
               />
               <span>{label}{' '}
                 <span aria-hidden="true" style={{color:'#B42318'}}>*</span>
               </span>
             </label>
             {missing&&
              <small style={{color:'#B42318'}}>
                Confirmation required.
              </small>}
           </div>;
         })}
         <p className="muted">
           Customer signing authority is recorded as the customer's
           representation, not independent verification of legal ownership.
         </p>
         <p>
           After MSR approval, review the Project Scope of Work,
           Invoice and Agreement before submitting them for
           Comptroller approval.
           No documents are sent to the customer at this stage.
         </p>
       </section>}
      <label style={{width:'100%'}}>
        Review note / reason for return or rejection
        <textarea
          aria-label="Review note / reason for return or rejection"
          value={reason}
          disabled={busy}
          onChange={event=>setReason(event.target.value)}
        />
      </label>

      {managerCanCorrect&&user.role==='SALES_MANAGER'&&
        selected.pending.prepared_by!==user.id&&
        selected.pending.created_by!==user.id&&
        <button type="button" className="quiet"
          disabled={busy||!reason.trim()}
          onClick={()=>void run(async()=>{
            await api(
              `msrs/${selected.pending!.id}/transition/`,
              'POST',
              {
                action:'return_for_correction',
                expected_sequence:selected.pending!.edit_sequence,
                reason:reason.trim()
              }
            );
            await refresh(selected.id);
            setMsrFeedback(
              'Returned to the Sales Associate for correction.'
            );
          })}>
          Return for correction
        </button>}

      <button
        disabled={busy||
          msrHasUnsavedChanges7511||
          selected.pending.snapshot.customer_authority_confirmed!==true||
          selected.pending.snapshot.customer_authority_recorded_by!==selected.sales_associate||
          selected.pending.prepared_by===user.id||
          selected.pending.created_by===user.id}
        title={
          selected.pending.prepared_by===user.id||
          selected.pending.created_by===user.id
            ? 'A different authorized reviewer must approve this record.'
            : undefined
        }
        onClick={()=>void run(()=>change('approve'))}>
        {user.role==='SALES_MANAGER'
          ?'Approve MSR'
          :'Approve version'}
      </button><button disabled={busy||!reason.trim()||selected.pending.prepared_by===user.id||selected.pending.created_by===user.id} className="quiet" onClick={()=>void run(()=>change('reject'))}>Reject with reason</button></>}</div></>:<p className="muted">The approved record is locked. Create a revision to change any commercial field.</p>}{msrFeedback&&
  (msrFeedback!=='Draft saved successfully.'||
   !msrHasUnsavedChanges7511)
  ?<p role="status" aria-live="polite"
      className="veridian-save-feedback-7511 is-saved">
      {msrFeedback}
    </p>
  :editable&&snapshot&&
    ['DRAFT','REJECTED'].includes(selected.pending?.status??'')&&
    msrStep5696D!=='documents'&&!error
    ?<p role="status" aria-live="polite"
        className="veridian-save-feedback-7511 needs-save">
        Click Save draft to save your changes.
      </p>
    :null}{error&&<p role="alert" className="error">{error}</p>}
 {(!managerCanCorrect&&selected.pending?.status!=='SUBMITTED'&&
       (user.role!=='SALES_ASSOCIATE'||
        msrStep5696D==='review'||
        (!selected.pending&&selected.current_approved)))&&
      <label>Review note / revision reason<textarea aria-label="Review note / revision reason" value={reason} onChange={e=>setReason(e.target.value)}/></label>}{selected.state!=='CANCELLED'&&selected.current_approved&&!selected.pending&&<button disabled={busy||!reason.trim()} onClick={()=>void run(async()=>{await api(`projects/${selected.id}/revision/`,'POST',{reason,expected_approved_id:selected.current_approved!.id});await refresh(selected.id);})}>Create revision</button>}
 {(user.role!=='SALES_ASSOCIATE'||
       msrStep5696D==='documents')&&<>
  {selected.code==='104-SA-2026-11-22' && <FictionalProjectJourney5519 key={`${selected.id}-${selected.current_approved?.id ?? 'pending'}`} projectId={selected.id}
    onOpenInstallation={() => {
      setInstallationFocusId(selected.id);
      setEvidenceProjectId(selected.id);
      setPanel('installation');
    }}
    onOpenPayments={user.role === 'COMPTROLLER'
      ? () => {
          setEvidenceProjectId(selected.id);
          setInstallationFocusId(selected.id);
          setPanel('customerPayments');
        }
      : undefined} approved={Boolean(selected.current_approved)} projectState={selected.state} completionVisible={Boolean(approver && selected.current_approved)} />}<div id="journey-documents-5519" className="documents">
    {user.role==='SALES_ASSOCIATE'&&
      <h3 style={{fontSize:'1.35rem',margin:'8px 0 16px'}}>
        6. Documents &amp; Signing
      </h3>}
    {!selected.current_approved&&
      <div role="status" style={{
        border:'2px solid #C39A58',
        borderRadius:8,
        padding:16,
        margin:'12px 0 18px'
      }}>
        <strong style={{display:'block',
          fontSize:'1.2rem',marginBottom:8}}>
          APPROVAL REQUIRED
        </strong>
        <p style={{fontSize:'0.98rem',lineHeight:1.55}}>
      The Master Sales Record (MSR) must be approved before
      customer documents can be prepared.
    </p>
        <p style={{fontSize:'0.98rem',lineHeight:1.55}}>
      The Sales Manager reviews the MSR and customer documents.
      Independent approval is required before the Sales Associate
      may present the documents for signing.
    </p>
        <p style={{fontSize:'0.98rem',lineHeight:1.55}}>
      <strong>Next step:</strong> {
        selected.pending?.status==='SUBMITTED'
          ? 'Wait for authorized review and approval.'
          : 'Return to Review and submit the MSR for approval.'
      }
    </p>
      </div>}
    <h3 style={{fontSize:'1.12rem',margin:'22px 0 8px'}}>
      Customer Documents
    </h3>
    <p className="muted" style={{
      fontSize:'0.93rem',lineHeight:1.5,margin:'0 0 14px'
    }}>
      Customer documents follow the approved commercial review and signing process.
    </p>
    <InspectionDraftWorkflow5189 api={api} projectId={selected.id} actorRole={user.role}/><ApprovedMSRSource4530 api={api} projectId={selected.id}/><FictionalDocumentPreviews4525/>{user.role==='SALES_ASSOCIATE'
 ? <section style={{
     border:'1px solid #829DAA',
     borderRadius:8,
     padding:18,
     margin:'18px 0',
     fontSize:'0.98rem',
     lineHeight:1.65
   }}>
     <h3 style={{fontSize:'1.12rem',margin:'0 0 10px'}}>
       Document Preparation
     </h3>
     <ol style={{paddingLeft:24,margin:'6px 0 12px'}}>
       <li>Confirm Master Sales Record approval.</li>
       <li>
          The Sales Manager reviews the Project Scope of Work,
          Invoice and Agreement.
        </li>
       <li>
         Review customer information, equipment,
         pricing, and payment terms.
       </li>
       <li>
          After independent approval, open Customer Document
          Signing from Sales Home when the documents are ready.
        </li>
     </ol>
     <p className="muted">
       Preparing or downloading a PDF does not send it
       to the customer.
     </p>
     <details>
       <summary style={{cursor:'pointer',fontWeight:700}}>
         Document preparation instructions
       </summary>
       <p>
         Authorized employees prepare and review the commercial document package.
         Each PDF must be checked before signing.
       </p>
     </details>
     <details style={{marginTop:16}}>
       <summary style={{cursor:'pointer',fontWeight:700}}>
         Signing instructions
       </summary>
       <p>
         Under the revised workflow, the customer signs the Project Scope of Work and Agreement. The Sales Associate countersigns the Scope of Work. The Invoice requires no signature.
         Preparing a PDF is not proof of signing.
         Actual customer email delivery is not enabled during development.
       </p>
     </details>
   </section>
 : <div className="veridian-guide-banner veridian-guide-banner--info"><strong>Historical Document Preparation</strong><p><strong>Step 1 - Check approval.</strong> A contract or invoice can be prepared after the Master Sales Record is approved.</p><p><strong>Step 2 - Prepare the documents.</strong> The historical preparation controls below are retained for existing records. They do not create the revised approved commercial package.</p><p><strong>Step 3 - Review the PDFs.</strong> Download each prepared document. Check the customer information, work details, pricing, and payment terms before proceeding.</p><p><strong>Step 4 - Review signing.</strong> The historical Signing review is retained for earlier records. Revised commercial signing uses Customer Document Signing. Under the revised workflow, the customer signs the Project Scope of Work and Agreement. The Sales Associate countersigns the Scope of Work. The Invoice requires no signature. Preparing or downloading a PDF does not mean it has been sent or signed. Actual customer email delivery is not enabled during development.</p></div>}{user.role!=='SALES_ASSOCIATE'&&
      <p className="muted">Historical preparation controls do not authorize revised commercial signing. Completion certificates belong to the installation completion workflow.</p>}{selected.current_approved&&approver&&selected.state!=='CANCELLED'&&<div className="actions">{['CONTRACT','INVOICE'].map(kind=><button className="quiet" disabled={busy} key={kind} onClick={()=>void run(async()=>{await api(`msrs/${selected.current_approved!.id}/documents/`,'POST',{kind});setDocuments(await api<PreparedDocument[]>(`projects/${selected.id}/documents/`));})}>{kind==='CONTRACT'?'Prepare historical contract':'Prepare historical invoice'}</button>)}</div>}{!selected.current_approved&&
      user.role!=='SALES_ASSOCIATE'&&
      <p className="muted">Document preparation becomes available after approval.</p>}{documents.map(doc=><div key={doc.id} className="document-row"><div><strong>{doc.kind.replaceAll('_',' ')}</strong><span>MSR {doc.msr_version}.0 - Unsigned preparation copy - Renderer {doc.renderer_version}</span><span>Prepared {new Date(doc.created_at).toLocaleString('en-US',{dateStyle:'medium',timeStyle:'short',timeZone:'America/New_York'})} ET</span></div><a href={doc.download_url}>Download PDF</a></div>)}</div>
 {user.role==='COMPTROLLER' && selected.current_approved &&
    <section className="documents">
      <h3 id="journey-completion-5519">Project Completion Review</h3>
      {user.role === 'COMPTROLLER' &&
       selected.id === '5e02a9d2-1028-41ea-a3bd-624116ef3b0b' && (
         <FictionalInspectionReview5645 />
       )}
      {user.role === 'COMPTROLLER' &&
       selected.id === '5e02a9d2-1028-41ea-a3bd-624116ef3b0b' && (
         <FictionalFinalReceipt5647 />
       )}
      {user.role === 'COMPTROLLER' && (
        <ComptrollerInspectionReview5247
          key={`${selected.id}-${selected.current_approved.id}`}
          api={api}
          projectId={selected.id}
        />
      )}
      <p className="muted">
        Read-only administrative completion assessment for the selected
        approved project. Operational installation completion is not
        administrative project completion. Candidate documents, local
        email observations, and unverified signing attempts do not
        establish verified evidence or authorize completion.
      </p>
      <CompletionPreflightReview4586
        key={`${selected.id}-${selected.current_approved.id}`}
        projectId={selected.id}
        projectCode={selected.code}
        actorRole={user.role}
      />
      <p className="muted">
        The exact final Receipt PDF, authenticated evidence of its email
        delivery, and the correctly matched, provider-verified completed
        DocuSign Completion Certificate are mandatory.
        The Customer Satisfaction Survey is optional.
      </p>
    </section>}
  {selected.code==='104-SA-2026-11-22'&&selected.current_approved&&selected.state!=='CANCELLED'&&
  <SyntheticSignerAuthorization5415
    key={`${selected.id}-${selected.current_approved.id}-synthetic`}
    projectId={selected.id}
    actorRole={user.role}
    busy={busy}
    api={api}
    run={run}
  />}
{selected.id==='f8a385b5-8e46-4c0c-886a-f8b6d2fc8d05' && selected.current_approved?.id==='f555e52f-ae97-4342-982f-dbd42fb0fa62' && selected.state!=='CANCELLED' && ['SALES_ASSOCIATE','SALES_MANAGER','COMPTROLLER'].includes(user.role) && <FictionalPaymentException5928 key={user.id} api={api} actorRole={user.role}/>}
<div id="journey-signing-5519">
      <details>
        <summary>Historical signing review</summary>
        <p className="muted">
          Retained for earlier records and historical evidence.
          This is not the revised commercial signing workflow.
        </p>
        <SigningReview key={`${selected.id}-${selected.current_approved?.id}`} projectId={selected.id} msrId={selected.current_approved?.id} actorRole={user.role} workflowIntent={workflowIntent} finance={selected.current_approved?.snapshot.financing_type} active={selected.state!=='CANCELLED'} approver={approver} comptroller={user.role==='COMPTROLLER'} actorId={user.id} approvedCustomerName={selected.current_approved?.snapshot.contact||selected.current_approved?.snapshot.customer} approvedCustomerEmail={selected.current_approved?.snapshot.customer_email} busy={busy} api={api} run={run}/>
      </details>
    </div>
  </>}
 {approver&&<button className="quiet" disabled={busy||!reason.trim()} onClick={()=>void run(async()=>{await api(`projects/${selected.id}/state/`,'POST',{action:selected.state==='CANCELLED'?'reopen':'cancel',reason,expected_state:selected.state});await refresh(selected.id);})}>{selected.state==='CANCELLED'?'Reopen project':'Cancel project'}</button>}
 </section></>}</article></div>}<BrandedFooter versionLabel={APP_VERSION_LABEL} /></main></>;
}
function Lines({title,items,onChange}:{title:string;items:Line[];onChange:(items:Line[])=>void}){return <div><h3>{title}</h3>{items.map((item,i)=><div className="line" key={i}><label>Description<input value={item.description} onChange={e=>onChange(items.map((x,n)=>n===i?{...x,description:e.target.value}:x))}/></label><label>Quantity<input value={item.quantity} onChange={e=>onChange(items.map((x,n)=>n===i?{...x,quantity:e.target.value}:x))}/></label><button type="button" className="quiet" onClick={()=>onChange(items.filter((_,n)=>n!==i))}>Remove</button></div>)}<button type="button" className="quiet" onClick={()=>onChange([...items,{description:'',quantity:'1'}])}>Add {title.toLowerCase()} item</button></div>;}

function SubmittedMSRReview7515({data}:{data:Snapshot}){
  const fields:[string,unknown][]=[
    ['Customer',data.customer],
    ['Customer contact',data.contact],
    ['Phone',data.customer_phone],
    ['Email',data.customer_email],
    ['Billing address',data.billing_address],
    ['Installation address',formatAddress7540({
      street:data.project_location||'',
      city:data.project_city||'',
      state:data.project_state||'',
      zip:data.project_zip||'',
    })],
    ['Customer age',
      data.customer_age_category==='AGE_65_OR_OLDER'
        ? '65 years or older'
        : data.customer_age_category==='ADULT_UNDER_65'
          ? '18-64 years old'
          : 'Not recorded'],
    ['Age verification date',
      data.customer_age_verified_at
        ? new Date(data.customer_age_verified_at)
            .toLocaleString('en-US',{
              timeZone:'America/New_York',
              dateStyle:'medium',
              timeStyle:'short'
            })+' ET'
        : 'Not recorded'],
    ['Preferred installation',
      installationPreferenceLabel7651(data)],
    ...(data.expedited_customer_explanation?.trim()
      ? [['Customer expedited service explanation',
          data.expedited_customer_explanation] as [string,unknown]]
      : []),
    ['Customer signing authority',
      data.customer_authority_confirmed===true
        ? 'Confirmation recorded'
        : 'Not confirmed'],
  ];

  return <div className="veridian-msr-readable-7543">
    <h4>Customer information</h4>

    <dl>
      {fields.map(([label,value])=>
        <React.Fragment key={label}>
          <dt>{label}</dt>
          <dd>{
            typeof value==='boolean'
              ?value?'Yes':'No'
              :value===null||
               value===undefined||
               String(value).trim()===''
                ?'Not recorded'
                :String(value)
          }</dd>
        </React.Fragment>
      )}
    </dl>

    <h4>Scope of Work</h4>
    <p style={{whiteSpace:'pre-wrap',overflowWrap:'anywhere'}}>
      {data.scope||'Not recorded'}
    </p>

    <p>
      <strong>Description of work:</strong>{' '}
      {data.description_of_work||'Not recorded'}
    </p>

    <p>
      <strong>Intended payment method:</strong>{' '}
      {data.payment_method||'Not recorded'}
    </p>

    <CommercialReview6795 data={data}/>
  </div>;
}

function CommercialReview6795({data}:{data:Snapshot}){
  const money=(value:unknown)=>{
    const amount=Number(value);
    return value!==null&&value!==undefined&&String(value).trim()&&Number.isFinite(amount)
      ?amount.toLocaleString('en-US',{
        style:'currency',currency:'USD'
      })
      :'Not entered';
  };

  const display=(row:Record<string,unknown>,...keys:string[])=>{
    for(const key of keys){
      const value=row[key];
      if(typeof value==='string'&&value.trim())return value;
      if(typeof value==='number')return String(value);
    }
    return '';
  };

  const total=Number(data.total_price);

  const validTotal=Boolean(
    String(data.total_price??'').trim()
  )&&Number.isFinite(total)&&total>=0;

  const totalCents=validTotal?Math.round(total*100):0;

  const standardDeposit=data.payment_option==='50_PERCENT_DEPOSIT';
  const completionOnly=data.payment_option==='100_PERCENT_COMPLETION';

  const depositCents=standardDeposit
    ?Math.round(totalCents/2)
    :0;

  const headerStyle:React.CSSProperties={
    background:'#142B3B',
    color:'white',
    textAlign:'left',
    padding:10
  };

  const cellStyle:React.CSSProperties={
    padding:10,
    borderBottom:'1px solid #829DAA',
    verticalAlign:'top'
  };

  return <section style={{width:'100%',margin:'14px 0'}}>
    <h3>Equipment</h3>
    {data.equipment.length===0
      ?<p>No equipment selected.</p>
      :<div style={{overflowX:'auto'}}>
        <table style={{width:'100%',borderCollapse:'collapse'}}>
          <thead><tr>
            <th style={headerStyle}>Manufacturer / Model</th>
            <th style={headerStyle}>Description</th>
            <th style={{...headerStyle,textAlign:'right'}}>Quantity</th>
          </tr></thead>
          <tbody>
            {data.equipment.map((item,index)=>{
              const row=item as unknown as Record<string,unknown>;
              const manufacturer=display(row,'manufacturer','brand');
              const model=display(row,'model_number','model','model_family','product_model');
              const description=display(row,'description','product_description','product_name','name','equipment_type','product_type','category');
              const identity=[manufacturer,model].filter(Boolean).join(' ');
              return <tr key={index}>
                <td style={cellStyle}>
                  {identity||description||'Equipment details require review'}
                </td>
                <td style={cellStyle}>
                  {identity?description:''}
                  {display(row,'category_of_work')&&
                    <div className="muted">
                      {display(row,'category_of_work')}
                    </div>}
                </td>
                <td style={{...cellStyle,textAlign:'right'}}>
                  {display(row,'quantity')||'Not entered'}
                </td>
              </tr>;
            })}
          </tbody>
        </table>
      </div>}

    <h3 style={{marginTop:24}}>Materials Included</h3>
    {data.materials.length===0
      ?<p>No materials selected.</p>
      :<table style={{width:'100%',borderCollapse:'collapse'}}>
        <thead><tr>
          <th style={headerStyle}>Material</th>
          <th style={{...headerStyle,textAlign:'right'}}>Quantity</th>
        </tr></thead>
        <tbody>
          {data.materials.map((item,index)=>{
            const row=item as unknown as Record<string,unknown>;
            return <tr key={index}>
              <td style={cellStyle}>{item.description}</td>
              <td style={{...cellStyle,textAlign:'right'}}>
                {item.quantity}
                {display(row,'unit','unit_of_measure')
                  ?' '+display(row,'unit','unit_of_measure')
                  :''}
              </td>
            </tr>;
          })}
        </tbody>
      </table>}

    <h3 style={{marginTop:24}}>Selling Price and Payment Information</h3>
    <div style={{
      border:'1px solid #829DAA',
      borderRadius:8,
      padding:16,
      background:'#F7F8F5'
    }}>
      <p><strong>Base price:</strong> {money(data.base_price)}</p>
      <p><strong>Discount:</strong> {money(data.discount)}</p>
      <p><strong>Tax:</strong> {money(data.tax)}</p>
      <p style={{fontSize:'1.2rem',color:'#087F75'}}>
        <strong>Total Selling Price: {money(data.total_price)}</strong>
      </p>
      <hr/>
      <p><strong>Financing:</strong>{' '}
        {data.financing_type==='FINANCED'
          ?'Financed'
          :data.financing_type==='NON_FINANCED'
            ?'Non-financed'
            :'Not selected'}
      </p>
      <p><strong>Payment arrangement:</strong>{' '}
        {standardDeposit
          ?'50% deposit before installation; balance after installation'
          :completionOnly
            ?'100% upon completion'
            :'Other terms - review required'}
      </p>
      <p><strong>Payment terms:</strong>{' '}
        {data.payment_terms||'Not entered'}
      </p>
      {validTotal&&(standardDeposit||completionOnly)&&<>
        <p><strong>Deposit:</strong>{' '}
          {money(depositCents/100)}
        </p>
        <p><strong>Balance upon completion:</strong>{' '}
          {money((totalCents-depositCents)/100)}
        </p>
      </>}
      {data.commercial_notes&&
        <p style={{whiteSpace:'pre-wrap'}}>
          <strong>Special Customer Arrangements / Notes:</strong>{' '}
          {data.commercial_notes}
        </p>}
    </div>
  </section>;
}

function Summary({data}:{data:Snapshot}){return <dl>{Object.entries(data).map(([k,v])=><React.Fragment key={k}><dt>{k.replaceAll('_',' ')}</dt><dd>{Array.isArray(v)?v.map(x=>`${x.description}  -  ${x.quantity}`).join('; ')||'None':v}</dd></React.Fragment>)}</dl>;}
createRoot(document.getElementById('root')!).render(<App/>);



type InstallationAssessment7607 = {
  transaction_date:string;
  requested_installation_date:string;
  earliest_normal_installation_date:string;
  expedited_request_required:boolean;
  preference_review_required:boolean;
};

function installationPreferenceLabel7651(data:Snapshot):string {

  const limit=data.customer_age_category==='AGE_65_OR_OLDER'?7:5;

  switch(data.installation_preference){

    case 'EARLY_SERVICE':
      return 'Less than '+limit+' business days'+
        (data.preferred_installation_date
          ? ' - requested date: '+data.preferred_installation_date
          : '');

    case 'NORMAL_SERVICE':
      return limit+' business days or more';

    case 'ASAP':
      return 'As soon as possible';

    case 'SPECIFIC_DATE':
      return data.preferred_installation_date||'Not recorded';

    default:
      return data.installation_preference
        ? 'Within '+data.installation_preference+' days'
        : 'Not recorded';
  }
}

function InstallationPreference7607({
  projectId,
  snapshot,
  disabled,
  api,
  onChange,
}:{
  projectId:string;
  snapshot:Snapshot;
  disabled:boolean;
  api:(path:string,method?:string,data?:any)=>Promise<any>;
  onChange:(value:Snapshot)=>void;
}){

  const [result,setResult]=useState<{
    key:string;
    assessment:InstallationAssessment7607;
  }|null>(null);

  const [failure,setFailure]=useState<{
    key:string;
    message:string;
  }|null>(null);


  const [retry,setRetry]=useState(0);

  const [managers,setManagers]=useState<
    Array<{id:string;name:string}>
  >([]);

  const [managerFailure,setManagerFailure]=useState('');

  const [managerRetry,setManagerRetry]=useState(0);

  const [managerLoading,setManagerLoading]=useState(false);

  const selectedManager=String(
    (snapshot as Snapshot & {
      consulted_installation_manager_id?:string
    }).consulted_installation_manager_id||''
  );

  useEffect(()=>{

    if(disabled)return;

    let active=true;

    setManagerLoading(true);
    setManagerFailure('');

    void api(
      `commercial-management/projects/${projectId}/installation-preference/`,
      'GET'
    ).then(response=>{

      if(!active)return;

      if(
        !Array.isArray(response.installation_managers)||
        response.installation_authorized!==false||
        response.expedited_authorized!==false
      ){
        throw new Error('Installation Managers unavailable.');
      }

      setManagers(response.installation_managers);

    }).catch(error=>{

      if(!active)return;

      setManagers([]);

      setManagerFailure(
        error instanceof Error
          ? error.message
          : 'Unable to load Installation Managers.'
      );

    }).finally(()=>{

      if(active)setManagerLoading(false);

    });

    return ()=>{active=false;};

  },[projectId,disabled,managerRetry]);


  const preference=snapshot.installation_preference||'';

  const requested=snapshot.preferred_installation_date||'';

  const age=snapshot.customer_age_category||'';

  const state=snapshot.project_state||'';

  const assessmentKey=JSON.stringify([
    projectId,
    preference,
    requested,
    age,
    state,
    snapshot.customer,
    snapshot.contact,
    snapshot.customer_email,
    snapshot.project_location,
    snapshot.project_city,
    snapshot.project_zip,
  ]);

  const ready=Boolean(
    !disabled&&age&&state&&preference&&
    (
      !['SPECIFIC_DATE','EARLY_SERVICE'].includes(preference)||
      requested
    )
  );

  useEffect(()=>{

    if(!ready)return;

    let active=true;

    const timer=window.setTimeout(()=>{

      void api(
        `commercial-management/projects/${projectId}/installation-preference/`,
        'POST',
        {
          customer_age_category:age,
          installation_preference:preference,
          preferred_installation_date:
            ['SPECIFIC_DATE','EARLY_SERVICE'].includes(preference)
              ? requested
              : null,
          project_state:state,
        }
      ).then(response=>{

        if(!active)return;

        if(
          response.installation_authorized!==false||
          response.expedited_authorized!==false||
          !response.assessment
        ){
          throw new Error(
            'Installation assessment unavailable.'
          );
        }

        setResult({
          key:assessmentKey,
          assessment:response.assessment,
        });

        setFailure(null);

      }).catch(error=>{

        if(!active)return;

        setResult(null);

        setFailure({
          key:assessmentKey,
          message:error instanceof Error
            ? error.message
            : 'Unable to assess installation preference.',
        });

      });

    },250);

    return ()=>{

      active=false;
      window.clearTimeout(timer);

    };

  },[assessmentKey,ready,retry]);

  const assessment=
    result?.key===assessmentKey
      ? result.assessment
      : null;

  const currentFailure=
    failure?.key===assessmentKey
      ? failure.message
      : '';

  const changePreference=(value:string)=>{

    onChange({
      ...snapshot,
      installation_preference:value,
      preferred_installation_date:undefined,
      expedited_customer_explanation:undefined,
    });

  };

  const historicPreference=Boolean(
    preference&&
    !['EARLY_SERVICE','NORMAL_SERVICE'].includes(preference)
  );

  return <>


    <label>
      Installation Manager consulted

      <select
        value={selectedManager}
        disabled={disabled||managerLoading||Boolean(managerFailure)}
        onChange={event=>onChange({
          ...snapshot,
          consulted_installation_manager_id:event.target.value,
        } as Snapshot)}
      >

        <option value="">Select Installation Manager</option>

        {selectedManager&&
          !managers.some(manager=>manager.id===selectedManager)&&
          <option value={selectedManager}>
            Previously selected Installation Manager
          </option>}

        {managers.map(manager=>
          <option key={manager.id} value={manager.id}>
            {manager.name}
          </option>
        )}

      </select>

    </label>

    {managerLoading&&
      <p role="status">Loading Installation Managers...</p>}

    {managerFailure&&
      <div role="alert">
        <p>{managerFailure}</p>
        <button
          type="button"
          className="quiet"
          onClick={()=>setManagerRetry(value=>value+1)}
        >
          Try again
        </button>
      </div>}

    {!disabled&&!managerLoading&&!managerFailure&&
      managers.length===0&&
      <p role="alert">
        No active Installation Manager is available.
      </p>}

    {!disabled&&!managerLoading&&selectedManager&&
      !managers.some(manager=>manager.id===selectedManager)&&
      <p role="alert">
        Select a currently active Installation Manager.
      </p>}

    <p>When would the customer like installation to begin?</p>

    <fieldset
      disabled={disabled}
      style={{border:0,padding:0,margin:0}}
    >

      <label className="customer-age-option-5985">
        <input
          type="radio"
          name="installation-preference"
          checked={preference==='EARLY_SERVICE'}
          onChange={()=>changePreference('EARLY_SERVICE')}
        />
        <span>Less than {age==='AGE_65_OR_OLDER'?7:5} business days</span>
      </label>

      <label className="customer-age-option-5985">
        <input
          type="radio"
          name="installation-preference"
          checked={preference==='NORMAL_SERVICE'}
          onChange={()=>changePreference('NORMAL_SERVICE')}
        />
        <span>{age==='AGE_65_OR_OLDER'?7:5} business days or more</span>
      </label>

      {historicPreference&&
        <p className="muted">
          Previously recorded preference: {installationPreferenceLabel7651(snapshot)}
        </p>}

      {preference==='EARLY_SERVICE'&&
        <p role="status">
          Request for Expedited Service required.
        </p>}

      {['SPECIFIC_DATE','EARLY_SERVICE'].includes(preference)&&
        <label>
          Preferred installation date
          <input
            type="date"
            value={requested}
            onChange={event=>onChange({
              ...snapshot,
              preferred_installation_date:event.target.value,
              expedited_customer_explanation:undefined,
            })}
          />
        </label>}

      {ready&&!assessment&&!currentFailure&&
        <p role="status">
          Checking applicable installation waiting periods...
        </p>}

      {currentFailure&&
        <div role="alert">
          <p>{currentFailure}</p>
          <button
            type="button"
            className="quiet"
            onClick={()=>setRetry(value=>value+1)}
          >
            Check installation date again
          </button>
        </div>}

      {assessment&&
        <div>

          <p>
            <strong>Earliest normal installation date:</strong>{' '}
            {assessment.earliest_normal_installation_date}
          </p>

          {assessment.preference_review_required&&
            <p role="alert">
              Choose a valid requested date within the earlier timeframe,
              or select the normal installation preference.
            </p>}

          {assessment.expedited_request_required&&
            <>

              <p role="status">
                The requested date requires a Request for
                Expedited Service.
              </p>

              <label>
                Customer's reason for requesting expedited service

                <textarea
                  rows={4}
                  maxLength={2000}
                  value={snapshot.expedited_customer_explanation||''}
                  onChange={event=>onChange({
                    ...snapshot,
                    expedited_customer_explanation:event.target.value,
                  })}
                />
              </label>

              <p className="muted">
                Record the customer's explanation in their own words.
              </p>

            </>}

          {!assessment.expedited_request_required&&
           !assessment.preference_review_required&&
            <p>
              The ordinary installation process applies.
            </p>}

        </div>}

    </fieldset>

    <p className="muted">
      Consult the selected Installation Manager about availability.
      This preference is not authorization to begin installation.
    </p>

  </>;

}



function ConsultedInstallationManager7951({
  api,projectId,snapshot,onChange,disabled=false,
}:{
  api: (path:string,method?:string,data?:any)=>Promise<any>;
  projectId:string;
  snapshot:Snapshot;
  onChange:(snapshot:Snapshot)=>void;
  disabled?:boolean;
}){

  const [managers,setManagers]=useState<
    Array<{id:string;name:string}>
  >([]);

  const [managerFailure,setManagerFailure]=useState('');

  const [managerRetry,setManagerRetry]=useState(0);

  const [managerLoading,setManagerLoading]=useState(false);

  const selectedManager=String(
    (snapshot as Snapshot & {
      consulted_installation_manager_id?:string
    }).consulted_installation_manager_id||''
  );

  useEffect(()=>{

    if(disabled)return;

    let active=true;

    setManagerLoading(true);
    setManagerFailure('');

    void api(
      `commercial-management/projects/${projectId}/installation-preference/`,
      'GET'
    ).then(response=>{

      if(!active)return;

      if(
        !Array.isArray(response.installation_managers)||
        response.installation_authorized!==false||
        response.expedited_authorized!==false
      ){
        throw new Error('Installation Managers unavailable.');
      }

      setManagers(response.installation_managers);

    }).catch(error=>{

      if(!active)return;

      setManagers([]);

      setManagerFailure(
        error instanceof Error
          ? error.message
          : 'Unable to load Installation Managers.'
      );

    }).finally(()=>{

      if(active)setManagerLoading(false);

    });

    return ()=>{active=false;};

  },[projectId,disabled,managerRetry]);

  return <div style={{gridColumn:'1 / -1'}}>
    <label>
      Installation Manager consulted

      <select
        value={selectedManager}
        disabled={disabled||managerLoading||Boolean(managerFailure)}
        onChange={event=>onChange({
          ...snapshot,
          consulted_installation_manager_id:event.target.value,
        } as Snapshot)}
      >

        <option value="">Select Installation Manager</option>

        {selectedManager&&
          !managers.some(manager=>manager.id===selectedManager)&&
          <option value={selectedManager}>
            Previously selected Installation Manager
          </option>}

        {managers.map(manager=>
          <option key={manager.id} value={manager.id}>
            {manager.name}
          </option>
        )}

      </select>

    </label>

    {managerLoading&&<p role="status">
      Loading Installation Managers...
    </p>}

    {managerFailure&&<div role="alert">
      <p>{managerFailure}</p>
      <button type="button"
        onClick={()=>setManagerRetry(value=>value+1)}>
        Retry Installation Manager list
      </button>
    </div>}

    <p className="muted">
      Record the Installation Manager consulted about this work.
      This is not an additional approval.
    </p>

  </div>;
}
