"""Controlled fictional gross payroll obligations.



Existing operational employee payroll and contractor payment

records are not created, modified or authorized by this service.

"""


from . import payroll_execution_authority_6873 as execution


from datetime import datetime

from decimal import Decimal



from django.db import transaction

from django.utils import timezone

from django.views.decorators.cache import never_cache



from rest_framework.decorators import api_view,permission_classes

from rest_framework.permissions import IsAuthenticated

from rest_framework.exceptions import PermissionDenied,ValidationError



from .documents import canonical_hash

from .services import audit



from .models import (

    Project,

    ProjectEvidence,

    EmployeePayrollRecord,

    ContractorPaymentRecord,

)



from .vendor_obligations_6220 import require_actor



from .project_compensation_source_6670 import (

    ACCEPTANCE_PROJECTS,

)

from .vendor_obligation_api_6221 import protected_response



from .payroll_obligation_sources_6254 import (

    payroll_obligation_review,

    FLAGS as SOURCE_FLAGS,

)



from .corporate_general_ledger_6229 import (

    money,

    display,

)





PROJECT_ID="be368760-9d10-4157-8e8c-2eb3a6ade90e"



PROJECT_CODE="101-SA-2026-10-05"



PREPARATION_KIND="PAYROLL_OBLIGATION_6255"



APPROVAL_KIND="PAYROLL_OBL_APPROVAL_6255"



VERSION="FICTIONAL-GROSS-OBLIGATION-6255-V1"



FLAGS={

    **SOURCE_FLAGS,

    "actual_employee_liability_created":False,

    "actual_contractor_liability_created":False,

    "actual_payroll_authorized":False,

    "actual_payment_authorized":False,

    "actual_contractor_payment_authorized":False,

    "actual_net_payroll_established":False,

    "actual_deductions_established":False,

    "actual_payment_due_date_established":False,

    "actual_cash_paid":None,

    "actual_employee_payable":None,

    "actual_contractor_payable":None,

    "actual_outstanding_payroll":None,

    "bank_settlement_verified":False,

}





def reject(message):



    raise ValidationError(message)





def confirm(reviewed,fictional_confirmed):



    if reviewed is not True or fictional_confirmed is not True:



        reject(

            "Explicit fictional financial review is required."

        )





def require_role(actor,role):



    current=require_actor(actor)



    if current.role!=role:



        raise PermissionDenied(

            "This payroll obligation action requires "

            +role+"."

        )



    return current







def designated_project(*,lock=False,project_id=None):



    from uuid import UUID



    from django.core.exceptions import (

        ValidationError as DjangoValidationError,

    )



    from .shared_project_eligibility_6703 import (

        resolve_approved_project,

    )



    supplied = PROJECT_ID if project_id is None else project_id



    try:



        selected_id = str(UUID(str(supplied)))



    except (ValueError, TypeError, AttributeError):



        reject("Select a valid payroll project.")



    if selected_id != str(supplied):



        reject("Select a canonical payroll project identity.")



    registered = ACCEPTANCE_PROJECTS.get(selected_id)



    if registered is not None:



        # Preserve historical identity and original

        # eligibility behavior for retained evidence.



        query = Project.objects



        if lock:



            query = query.select_for_update()



        project = query.filter(

            pk=selected_id,

            code=registered[0],

        ).first()



        if (

            project is None

            or project.current_approved_id is None

            or project.state == "CANCELLED"

        ):



            reject(

                "Designated approved project requires review."

            )



        return project



    try:



        project = resolve_approved_project(

            selected_id,

            lock=lock,

        )



    except DjangoValidationError:



        reject("Select a valid payroll project.")



    if (

        str(project.pk) != selected_id

        or project.current_approved_id is None

        or project.pending_id is not None

    ):



        reject(

            "Current approved payroll project requires review."

        )



    return project





def current_source(actor, project):
    from . import standard_expense_payroll_8131 as standard
    if standard.has_distribution(project):
        return standard.gross_source(actor, project, VERSION, FLAGS)
    actor = execution.source_reader(actor, project)
    if str(project.pk) in ACCEPTANCE_PROJECTS:
        report = payroll_obligation_review(actor, project_id=project.pk)
    else:
        from .consolidated_payroll_source_6864 import consolidated_report
        report = consolidated_report(actor, project)
    if report['development_only'] is not True or report['actual_payroll_authorized'] is not False or report['financial_posting_authorized'] is not False or (report['actual_employee_liability_created'] is not False) or (report['actual_contractor_liability_created'] is not False) or (report['actual_payment_authorized'] is not False) or (report['approved_project_count'] != 1) or (report['source_count'] <= 0) or (report['source_count'] != len(report['source_rows'])) or report['review_required']:
        reject('Approved payroll obligation sources require review.')
    if EmployeePayrollRecord.objects.exists() or ContractorPaymentRecord.objects.exists():
        reject('Existing operational payroll records require overlap reconciliation.')
    rows = []
    identities = set()
    references = set()
    employee = Decimal('0.00')
    contractor = Decimal('0.00')
    for item in report['source_rows']:
        binding = item['source_binding']
        if item['project_id'] != str(project.pk) or item['project_code'] != project.code or item['msr_id'] != str(project.current_approved_id) or (item['development_only'] is not True) or (item['payment_authorized'] is not False) or (item['source_digest'] != canonical_hash(binding)) or any((item.get(key) != value for key, value in binding.items())):
            reject('Payroll source identity or evidence differs.')
        for key in ('actual_earnings_date', 'payment_due_date', 'deduction_amount', 'net_payable_amount', 'actual_amount_paid', 'actual_outstanding_balance'):
            if item[key] is not None:
                reject('Unexpected actual payroll information.')
        category = item['category']
        identity = (item['identity_type'], item['identity_id'])
        reference = item['source_reference']
        if identity in identities or reference in references:
            reject('Duplicate compensation obligation source.')
        identities.add(identity)
        references.add(reference)
        amount = money(item['gross_compensation'])
        if amount <= 0:
            reject('Gross compensation must be positive.')
        if category == 'EMPLOYEE':
            if item['identity_type'] != 'EMPLOYEE' or item['proposed_liability_account'] != '2210':
                reject('Employee compensation classification differs.')
            employee += amount
        elif category == 'CONTRACTOR':
            if item['identity_type'] != 'CONTRACTOR_ENGAGEMENT' or item['proposed_liability_account'] != '2220':
                reject('Contractor compensation classification differs.')
            contractor += amount
        else:
            reject('Unsupported compensation classification.')
        rows.append({'source_reference': reference, 'source_digest': item['source_digest'], 'source_binding': binding, 'gross_amount': display(amount), 'deduction_amount': None, 'net_payable_amount': None, 'payment_due_date': None, 'actual_earnings_date': None, 'actual_amount_paid': None, 'actual_outstanding_balance': None, 'development_only': True, 'payment_authorized': False})
    if employee != money(report['employee_gross_compensation']) or contractor != money(report['contractor_gross_compensation']) or employee + contractor != money(report['combined_gross_compensation']):
        reject('Payroll obligation gross totals differ.')
    if report['source_inventory_digest'] != canonical_hash([row['source_digest'] for row in rows]):
        reject('Payroll source inventory fingerprint differs.')
    return {'policy_version': VERSION, 'project_id': str(project.pk), 'project_code': project.code, 'msr_id': str(project.current_approved_id), 'source_inventory_digest': report['source_inventory_digest'], 'employee_gross_amount': display(employee), 'contractor_gross_amount': display(contractor), 'combined_gross_amount': display(employee + contractor), 'obligation_count': len(rows), 'currency': 'USD', 'obligations': rows, **FLAGS}




def retained_record(project,kind):



    # Preserve one preparation and independent approval

    # per project, including protection against older MSRs.



    records=list(

        ProjectEvidence.objects.filter(

            kind=kind,

            msr__project_id=project.pk,

        ).select_related("created_by")

    )



    if len(records)>1:



        reject(

            "Conflicting payroll obligation evidence requires review."

        )



    if not records:



        return None



    record=records[0]



    if (

        record.msr_id!=project.current_approved_id

        or canonical_hash(record.data)!=record.digest

    ):



        reject(

            "Retained payroll obligation evidence requires review."

        )



    return record





def checked_timestamp(value):



    try:



        result=datetime.fromisoformat(value)



        if result.tzinfo is None:



            raise ValueError()



    except (ValueError,TypeError):



        reject(

            "Payroll obligation timestamp requires review."

        )



    if result>timezone.now():



        reject(

            "Payroll obligation timestamp is in the future."

        )



    return result





def validate_preparation(record, binding):
    data = record.data
    if data.get('status') != 'AWAITING_INDEPENDENT_APPROVAL' or data.get('binding') != binding or data.get('binding_digest') != canonical_hash(binding) or (data.get('prepared_by') != str(record.created_by_id)) or (not execution.retained_role_allowed(record, data.get('preparer_role'), 'PREPARE_GROSS')) or any((data.get(key) != value for key, value in FLAGS.items())):
        reject('Retained gross obligation preparation differs.')
    prepared = checked_timestamp(data.get('prepared_at'))
    if prepared > record.created_at:
        reject('Preparation timestamp integrity requires review.')
    execution.verify_audit(record, 'payroll.fictional_gross_obligations_prepared', 'preparation_id', 'preparation_digest')
    return {**data, 'preparation_id': str(record.pk), 'preparation_digest': record.digest}




def validate_approval(record, preparation, prepared_record):
    data = record.data
    if data.get('status') != 'APPROVED_FICTIONAL_GROSS_OBLIGATION' or data.get('preparation_id') != str(prepared_record.pk) or data.get('preparation_digest') != prepared_record.digest or (data.get('approved_by') != str(record.created_by_id)) or (not execution.retained_role_allowed(record, data.get('reviewer_role'), 'APPROVE_GROSS')) or (data.get('prepared_by') != preparation['prepared_by']) or (record.created_by_id == prepared_record.created_by_id) or any((data.get(key) != value for key, value in FLAGS.items())):
        reject('Independent payroll obligation approval differs.')
    approved = checked_timestamp(data.get('approved_at'))
    if approved < prepared_record.created_at or approved > record.created_at:
        reject('Independent obligation approval dates differ.')
    execution.verify_audit(record, 'payroll.fictional_gross_obligations_approved', 'approval_id', 'approval_digest')
    return {**data, 'approval_id': str(record.pk), 'approval_digest': record.digest}




@transaction.atomic
def obligation_review(actor, *, project_id=None):
    current = execution.reader(actor, project_id)
    project = designated_project(project_id=project_id)
    from . import standard_expense_payroll_8131 as standard
    if standard.has_distribution(project):
        require_actor(current)
    retained_preparation_7927 = retained_record(
        project, PREPARATION_KIND
    )

    retained_approval_7927 = retained_record(
        project, APPROVAL_KIND
    )

    if (
        retained_preparation_7927 is None
        and retained_approval_7927 is None
        and standard.has_distribution(project)
    ):
        binding = standard.gross_source(
            current, project, VERSION, FLAGS, direct=True
        )
        return {
            "report_scope": "FICTIONAL_CONTROLLED_GROSS_PAYROLL_OBLIGATIONS",
            "actor_role": current.role,
            "source": binding,
            "source_digest": canonical_hash(binding),
            "preparation": None,
            "approval": None,
            "status": "APPROVED_DISTRIBUTION_SOURCE",
            "source_mode": "APPROVED_STANDARD_EXPENSE_DISTRIBUTION",
            "prepared_gross_amount": None,
            "approved_fictional_gross_amount": binding["combined_gross_amount"],
            "gross_preparation_available": False,
            "independent_approval_available": False,
            "company_wide_payroll_complete": False,
            **FLAGS,
        }

    if (
        retained_preparation_7927 is not None
        and retained_approval_7927 is not None
    ):
        binding = retained_preparation_7927.data["binding"]
        standard.require_matching_retained(project, binding)

        if (
            binding.get("project_id") != str(project.pk)
            or binding.get("project_code") != project.code
            or binding.get("msr_id") != str(
                project.current_approved_id
            )
        ):
            reject("Approved Payroll project binding differs.")

    else:
        binding = current_source(current, project)
    prepared_record = retained_record(project, PREPARATION_KIND)
    approval_record = retained_record(project, APPROVAL_KIND)
    preparation = None
    approval = None
    if prepared_record is not None:
        preparation = validate_preparation(prepared_record, binding)
    if approval_record is not None:
        if preparation is None:
            reject('Payroll obligation approval lacks preparation.')
        approval = validate_approval(approval_record, preparation, prepared_record)
    return {'report_scope': 'FICTIONAL_CONTROLLED_GROSS_PAYROLL_OBLIGATIONS', 'actor_role': current.role, 'source': binding, 'source_digest': canonical_hash(binding), 'preparation': preparation, 'approval': approval, 'status': 'APPROVED_FICTIONAL_GROSS_OBLIGATION' if approval is not None else 'AWAITING_INDEPENDENT_APPROVAL' if preparation is not None else 'NOT_PREPARED', 'prepared_gross_amount': binding['combined_gross_amount'] if preparation is not None else None, 'approved_fictional_gross_amount': binding['combined_gross_amount'] if approval is not None else None, 'gross_preparation_available': preparation is None and execution.role_allowed(current.role, 'PREPARE_GROSS', project.pk), 'independent_approval_available': preparation is not None and approval is None and (execution.role_allowed(current.role, 'APPROVE_GROSS', project.pk)) and (str(current.pk) != preparation['prepared_by']), 'company_wide_payroll_complete': False, **FLAGS}




@transaction.atomic
def prepare_obligations(*, actor, expected_source_digest, reviewed, fictional_confirmed, project_id=None):
    current = execution.require_action(actor, 'PREPARE_GROSS', project_id)
    confirm(reviewed, fictional_confirmed)
    project = designated_project(lock=True, project_id=project_id)
    review = obligation_review(current, project_id=project.pk)
    if not review['gross_preparation_available']:
        reject('Fictional gross obligations already prepared.')
    if expected_source_digest != review['source_digest']:
        reject('Payroll obligation sources changed. Refresh and review.')
    payload = {'status': 'AWAITING_INDEPENDENT_APPROVAL', 'binding': review['source'], 'binding_digest': review['source_digest'], 'prepared_by': str(current.pk), 'preparer_role': current.role, 'prepared_at': timezone.now().isoformat(), **FLAGS}
    record = ProjectEvidence.objects.create(msr=project.current_approved, kind=PREPARATION_KIND, created_by=current, data=payload, digest=canonical_hash(payload))
    audit(current, 'payroll.fictional_gross_obligations_prepared', project.pk, {'preparation_id': str(record.pk), 'preparation_digest': record.digest, 'development_only': True, 'payment_authorized': False})
    return obligation_review(current, project_id=project.pk)




@transaction.atomic
def approve_obligations(*, actor, expected_preparation_digest, reviewed, fictional_confirmed, project_id=None):
    current = execution.require_action(actor, 'APPROVE_GROSS', project_id)
    confirm(reviewed, fictional_confirmed)
    project = designated_project(lock=True, project_id=project_id)
    review = obligation_review(current, project_id=project.pk)
    if not review['independent_approval_available']:
        reject('Independent fictional obligation approval is unavailable.')
    preparation = review['preparation']
    if str(current.pk) == preparation['prepared_by'] or (not execution.expanded(project.pk) and current.role == preparation['preparer_role']):
        raise PermissionDenied('Payroll obligation self-approval is prohibited.')
    if expected_preparation_digest != preparation['preparation_digest']:
        reject('Payroll preparation differs. Refresh and review.')
    execution.independent_review(current, 'APPROVE_GROSS', project, PREPARATION_KIND, expected_preparation_digest, 'PREPARE_GROSS', 'prepared_by', 'preparer_role')
    payload = {'status': 'APPROVED_FICTIONAL_GROSS_OBLIGATION', 'preparation_id': preparation['preparation_id'], 'preparation_digest': preparation['preparation_digest'], 'prepared_by': preparation['prepared_by'], 'approved_by': str(current.pk), 'reviewer_role': current.role, 'approved_at': timezone.now().isoformat(), **FLAGS}
    record = ProjectEvidence.objects.create(msr=project.current_approved, kind=APPROVAL_KIND, created_by=current, data=payload, digest=canonical_hash(payload))
    audit(current, 'payroll.fictional_gross_obligations_approved', project.pk, {'approval_id': str(record.pk), 'approval_digest': record.digest, 'preparation_id': preparation['preparation_id'], 'development_only': True, 'payment_authorized': False})
    return obligation_review(current, project_id=project.pk)




@never_cache

@api_view(["GET","POST"])

@permission_classes([IsAuthenticated])

def payroll_obligations(request):



    current=require_actor(request.user)



    if request.method=="GET":



        return protected_response(

            obligation_review(

                current,

                project_id=request.query_params.get(

                    "project_id"

                ),

            )

        )



    data=request.data



    if not isinstance(data,dict):



        reject(

            "Submit a JSON payroll obligation request."

        )



    operation=data.get("operation")



    selected_id=data.get("project_id")



    common={

        "operation",

        "reviewed",

        "fictional_confirmed",

    }



    if "project_id" in data:



        common.add("project_id")



    if operation=="prepare":



        expected=common|{

            "expected_source_digest"

        }



        if set(data)!=expected:



            reject(

                "Unexpected payroll obligation preparation fields."

            )



        result=prepare_obligations(

            actor=current,

            expected_source_digest=data["expected_source_digest"],

            reviewed=data["reviewed"],

            fictional_confirmed=data["fictional_confirmed"],

            project_id=selected_id,

        )



    elif operation=="approve":



        expected=common|{

            "expected_preparation_digest"

        }



        if set(data)!=expected:



            reject(

                "Unexpected payroll obligation approval fields."

            )



        result=approve_obligations(

            actor=current,

            expected_preparation_digest=data["expected_preparation_digest"],

            reviewed=data["reviewed"],

            fictional_confirmed=data["fictional_confirmed"],

            project_id=selected_id,

        )



    else:



        reject(

            "Unsupported payroll obligation operation."

        )



    return protected_response(

        result,status=201

    )

