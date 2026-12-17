"""Controlled fictional deductions and net compensation.



This is not a payroll tax engine or an operational payroll ledger.

No real payment instructions or financial posting are authorized.

"""


from . import payroll_execution_authority_6873 as execution
import re

from datetime import date

from decimal import Decimal

from zoneinfo import ZoneInfo

from django.db import transaction

from django.utils import timezone

from django.views.decorators.cache import never_cache

from rest_framework.decorators import api_view, permission_classes

from rest_framework.permissions import IsAuthenticated

from rest_framework.exceptions import PermissionDenied, ValidationError

from .documents import canonical_hash

from .services import audit

from .models import ProjectEvidence

from .vendor_obligations_6220 import require_actor, text_value

from .vendor_obligation_api_6221 import protected_response

from .payroll_obligations_6255 import obligation_review, designated_project, retained_record, checked_timestamp, require_role, confirm, FLAGS as OBLIGATION_FLAGS

from .corporate_general_ledger_6229 import display

PREPARATION_KIND = 'NET_PAYROLL_PREPARATION_6256'

APPROVAL_KIND = 'NET_PAYROLL_APPROVAL_6256'
RETURN_KIND = 'NET_PAYROLL_RETURN_8169'
REVISION_KIND = 'NET_PAYROLL_REVISION_8169'

VERSION = 'FICTIONAL-NET-COMPENSATION-6256-V1'

ZERO = Decimal('0.00')

EASTERN = ZoneInfo('America/New_York')

FLAGS = {**OBLIGATION_FLAGS, 'actual_payroll_tax_calculated': False, 'actual_withholding_established': False, 'actual_net_payroll_established': False, 'actual_payment_due_date_established': False, 'actual_deduction_liability_created': False, 'actual_payment_authorized': False, 'payment_preparation_available': False, 'bank_settlement_verified': False}



def reject(message):

    raise ValidationError(message)



def today():

    return timezone.now().astimezone(EASTERN).date()



def amount(value):

    if not isinstance(value, str) or not re.fullmatch('[0-9]{1,12}\\.[0-9]{2}', value):

        reject('Enter an exact nonnegative amount with two decimal places.')

    return Decimal(value)



def calendar_date(value):

    if not isinstance(value, str):

        reject('Enter a valid fictional payment due date.')

    try:

        parsed = date.fromisoformat(value)

        if parsed.isoformat() != value:

            raise ValueError()

    except ValueError:

        reject('Enter a valid fictional payment due date.')

    return parsed



def totals(rows):

    result = {}

    for category in ('EMPLOYEE', 'CONTRACTOR', 'COMBINED'):

        selected = [row for row in rows if category == 'COMBINED' or row['category'] == category]

        gross = sum((amount(row['gross_amount']) for row in selected), ZERO)

        deductions = sum((amount(row['deduction_amount']) for row in selected), ZERO)

        net = sum((amount(row['net_amount']) for row in selected), ZERO)

        if gross != deductions + net:

            reject('Gross, deductions and net compensation do not reconcile.')

        result[category] = {'gross_amount': display(gross), 'deduction_amount': display(deductions), 'net_amount': display(net)}

    return result



def gross_basis(gross_review):
    if gross_review["status"] == "APPROVED_DISTRIBUTION_SOURCE":
        source = gross_review["source"]
        basis = source.get("approved_distribution_basis")
        if (
            gross_review.get("approval") is not None
            or source.get("source_format") != "STANDARD_EXPENSE_PAYROLL_8131"
            or not isinstance(basis, dict)
            or canonical_hash(source) != gross_review["source_digest"]
        ):
            reject("Approved distribution payroll binding differs.")
        return (
            basis["approved_at"],
            gross_review["source_digest"],
            {"approved_distribution_basis": basis},
        )

    approval = gross_review.get("approval")
    if (
        gross_review["status"] != "APPROVED_FICTIONAL_GROSS_OBLIGATION"
        or approval is None
    ):
        reject("Approved gross compensation is required.")

    return (
        approval["approved_at"],
        approval["approval_digest"],
        {
            "gross_approval_id": approval["approval_id"],
            "gross_approval_digest": approval["approval_digest"],
        },
    )


def calculate(gross_review, entries):

    approved_at, _, provenance = gross_basis(gross_review)

    source = gross_review['source']

    approved_date = checked_timestamp(approved_at).astimezone(EASTERN).date()

    if not isinstance(entries, list):

        reject('Supply an explicit deduction entry for every recipient.')

    inventory = {row['source_reference']: row for row in source['obligations']}

    if len(inventory) != source['obligation_count'] or len(entries) != len(inventory):

        reject('Deduction entries must cover every approved recipient exactly once.')

    rows = []

    seen = set()

    for entry in entries:

        fields = {
            "source_reference", "deduction_amount",
            "deduction_explanation", "deduction_evidence_reference",
            "fictional_due_date",
        }
        if (
            isinstance(entry, dict)
            and gross_review["status"] == "APPROVED_DISTRIBUTION_SOURCE"
            and "payment_method" in entry
        ):
            fields.add("payment_method")

        if not isinstance(entry, dict) or set(entry) != fields:

            reject('Unexpected deduction entry fields.')

        reference = entry['source_reference']

        if not isinstance(reference, str) or reference not in inventory or reference in seen:

            reject('Unknown or duplicate compensation recipient source.')

        seen.add(reference)

        original = inventory[reference]

        binding = original['source_binding']

        gross = amount(original['gross_amount'])

        deduction = amount(entry['deduction_amount'])

        if deduction > gross:

            reject('Deductions cannot exceed approved gross compensation.')

        due = calendar_date(entry['fictional_due_date'])

        if due < approved_date:

            reject('Fictional due date cannot precede gross obligation approval.')

        optional = (
            gross_review["status"] == "APPROVED_DISTRIBUTION_SOURCE"
            and deduction == ZERO
        )

        explanation = (
            "" if optional and entry["deduction_explanation"] == ""
            else text_value(entry["deduction_explanation"], "Deduction explanation", 1000)
        )

        evidence = (
            "" if optional and entry["deduction_evidence_reference"] == ""
            else text_value(entry["deduction_evidence_reference"], "Fictional deduction evidence reference", 250)
        )

        if (not optional or evidence) and not evidence.startswith("TEST-"):

            reject('Use an explicitly fictional TEST- evidence reference.')

        rows.append({'source_reference': reference, 'source_digest': original['source_digest'], 'identity_id': binding['identity_id'], 'identity_type': binding['identity_type'], 'recipient_name': binding['recipient_name'], 'category': binding['category'], 'project_code': binding['project_code'], 'gross_amount': display(gross), 'deduction_amount': display(deduction), 'net_amount': display(gross - deduction), 'deduction_explanation': explanation, 'deduction_evidence_reference': evidence, 'fictional_due_date': due.isoformat(), 'proposed_liability_account': binding['proposed_liability_account'], 'actual_payment_due_date': None, 'actual_net_payable': None, 'actual_paid_amount': None, 'deduction_remittance_authorized': False, 'development_only': True})

        if binding.get("source_format") == "STANDARD_EXPENSE_PAYROLL_8131":
            rows[-1]["liability_account_allocations"] = binding["liability_account_allocations"]
            rows[-1]["positions"] = binding["positions"]
            rows[-1]["source_format"] = binding["source_format"]

        if "payment_method" in entry:
            method = entry["payment_method"]
            if method not in ("ACH", "CHECK"):
                reject("Select ACH or Check.")
            rows[-1]["payment_method"] = method
            rows[-1]["payment_preparation_reference"] = (
                "TEST-PAYROLL-" + source["project_id"] + "-"
                + original["source_digest"]
            ).upper()

    if seen != set(inventory):

        reject('Approved compensation recipient inventory differs.')

    rows.sort(key=lambda row: row['source_reference'])

    summary = totals(rows)

    if summary['EMPLOYEE']['gross_amount'] != source['employee_gross_amount'] or summary['CONTRACTOR']['gross_amount'] != source['contractor_gross_amount'] or summary['COMBINED']['gross_amount'] != source['combined_gross_amount']:

        reject('Net compensation gross totals differ from approved obligations.')

    return {'policy_version': VERSION, 'project_id': source['project_id'], 'msr_id': source['msr_id'], **provenance, 'gross_source_digest': gross_review['source_digest'], 'currency': 'USD', 'rows': rows, 'totals': summary, **FLAGS}



def retained_entries(calculation):

    fields = (
        "source_reference", "deduction_amount", "deduction_explanation",
        "deduction_evidence_reference", "fictional_due_date",
    )
    return [
        {
            **{key: row[key] for key in fields},
            **({"payment_method": row["payment_method"]}
               if "payment_method" in row else {}),
        }
        for row in calculation["rows"]
    ]



def validate_preparation(record, gross):
    data = record.data
    if data.get('status') != 'AWAITING_INDEPENDENT_NET_REVIEW' or data.get('prepared_by') != str(record.created_by_id) or not execution.retained_role_allowed(record, data.get('preparer_role'), 'PREPARE_NET') or any((data.get(key) != value for key, value in FLAGS.items())):
        reject('Retained net compensation preparation requires review.')
    calculation = data.get('calculation')
    if not isinstance(calculation, dict):
        reject('Retained deduction calculation is missing.')
    rebuilt = calculate(gross, retained_entries(calculation))
    if rebuilt != calculation or canonical_hash(calculation) != data.get('calculation_digest'):
        reject('Retained net compensation differs from current approved sources.')
    prepared = checked_timestamp(data.get('prepared_at'))
    gross_approved = checked_timestamp(gross_basis(gross)[0])
    if (
        gross["status"] == "APPROVED_DISTRIBUTION_SOURCE"
        and data.get("preparer_role") != "COMPTROLLER"
    ):
        reject("Standard Expense payroll requires Comptroller preparation.")
    if prepared < gross_approved or prepared > record.created_at:
        reject('Net compensation preparation dates require review.')
    execution.verify_audit(record, 'payroll.fictional_net_compensation_prepared', 'preparation_id', 'preparation_digest')
    return {**data, 'preparation_id': str(record.pk), 'preparation_digest': record.digest}


def validate_approval(record, preparation, prepared_record):
    data = record.data
    if data.get('status') != 'APPROVED_FICTIONAL_NET_COMPENSATION' or data.get('preparation_id') != str(prepared_record.pk) or data.get('preparation_digest') != prepared_record.digest or (data.get('calculation_digest') != preparation['calculation_digest']) or (data.get('prepared_by') != preparation['prepared_by']) or (data.get('approved_by') != str(record.created_by_id)) or (not execution.retained_role_allowed(record, data.get('reviewer_role'), 'APPROVE_NET')) or (record.created_by_id == prepared_record.created_by_id) or any((data.get(key) != value for key, value in FLAGS.items())):
        reject('Retained independent net compensation approval differs.')
    if (
        "approved_distribution_basis" in preparation["calculation"]
        and data.get("reviewer_role") != "CEO"
    ):
        reject("Standard Expense payroll requires independent CEO approval.")
    approved = checked_timestamp(data.get('approved_at'))
    if approved < prepared_record.created_at or approved > record.created_at:
        reject('Net compensation approval dates require review.')
    execution.verify_audit(record, 'payroll.fictional_net_compensation_approved', 'approval_id', 'approval_digest')
    return {**data, 'approval_id': str(record.pk), 'approval_digest': record.digest}


@transaction.atomic
def net_payroll_review(actor, *, project_id=None):
    current = execution.reader(actor, project_id)
    project = designated_project(project_id=project_id)
    gross = obligation_review(current, project_id=project_id)
    return _net_from_verified_gross_7924(actor, project_id, gross)


@transaction.atomic
def prepare_net_payroll(*, actor, expected_gross_approval_digest, entries, reviewed, fictional_confirmed, project_id=None):
    current = execution.require_action(actor, 'PREPARE_NET', project_id)
    confirm(reviewed, fictional_confirmed)
    project = designated_project(lock=True, project_id=project_id)
    from .models import StandardWeeklyPayrollClaim
    if StandardWeeklyPayrollClaim.objects.filter(
        project_id=project.pk
    ).exists():
        reject("This project is assigned to consolidated weekly payroll.")
    review = net_payroll_review(current, project_id=project_id)
    if not review['net_preparation_available']:
        reject('Net compensation preparation is unavailable.')
    gross = obligation_review(current, project_id=project_id)
    if expected_gross_approval_digest != gross_basis(gross)[1]:
        reject('Approved compensation source changed. Refresh and review.')
    eligibility_digest = None

    if gross["status"] == "APPROVED_DISTRIBUTION_SOURCE":
        from .project_payroll_eligibility_8206 import require_eligible

        eligibility_digest = require_eligible(current, project)

        if not isinstance(entries, list) or not all(
            isinstance(row, dict) and "payment_method" in row
            for row in entries
        ):
            reject("Select a payment method for every payroll recipient.")

    calculation = calculate(gross, entries)
    payload = {'status': 'AWAITING_INDEPENDENT_NET_REVIEW', 'calculation': calculation, 'calculation_digest': canonical_hash(calculation), 'prepared_by': str(current.pk), 'preparer_role': current.role, 'prepared_at': timezone.now().isoformat(), **FLAGS}
    if eligibility_digest is not None:
        payload["eligibility_binding_digest"] = eligibility_digest

    kind = PREPARATION_KIND
    if review.get("returned") is not None:
        kind = REVISION_KIND
        payload["return_id"] = review["returned"]["return_id"]
        payload["return_digest"] = review["returned"]["return_digest"]
    record = ProjectEvidence.objects.create(msr=project.current_approved, kind=kind, created_by=current, data=payload, digest=canonical_hash(payload))
    audit(current, 'payroll.fictional_net_compensation_prepared', project.pk, {'preparation_id': str(record.pk), 'preparation_digest': record.digest, 'development_only': True, 'payment_authorized': False})
    return net_payroll_review(current, project_id=project_id)


@transaction.atomic
def approve_net_payroll(*, actor, expected_preparation_digest, reviewed, fictional_confirmed, project_id=None):
    current = execution.require_action(actor, 'APPROVE_NET', project_id)
    confirm(reviewed, fictional_confirmed)
    project = designated_project(lock=True, project_id=project_id)
    review = net_payroll_review(current, project_id=project_id)
    if not review['independent_net_approval_available']:
        reject('Independent net compensation approval is unavailable.')
    preparation = review['preparation']
    if str(current.pk) == preparation['prepared_by']:
        raise PermissionDenied('Payroll self-approval is prohibited.')
    if expected_preparation_digest != preparation['preparation_digest']:
        reject('Net compensation preparation changed. Refresh and review.')

    if any(
        "payment_method" in row
        and calendar_date(row["fictional_due_date"]) < today()
        for row in preparation["calculation"]["rows"]
    ):
        reject("A proposed payment date has passed. Return payroll for correction.")
    eligibility_digest = None

    if "approved_distribution_basis" in preparation["calculation"]:
        from .project_payroll_eligibility_8206 import require_eligible

        eligibility_digest = require_eligible(current, project)

        retained_digest = preparation.get("eligibility_binding_digest")

        if retained_digest is not None and retained_digest != eligibility_digest:
            reject("Project eligibility changed. Return payroll for correction.")

        predecessor = ProjectEvidence.objects.get(
            pk=preparation["preparation_id"]
        )
        if predecessor.kind not in (PREPARATION_KIND, REVISION_KIND):
            reject("Invalid Payroll preparation evidence.")
        if execution.expanded(project.pk):
            from .payroll_workflow_authority_6872 import authorize_independent_review
            authorize_independent_review(
                current, "APPROVE_NET",
                predecessor=predecessor,
                expected_kind=predecessor.kind,
                expected_msr_id=project.current_approved_id,
                expected_digest=expected_preparation_digest,
                preceding_action="PREPARE_NET",
                identity_field="prepared_by",
                role_field="preparer_role",
            )
    else:
        execution.independent_review(current, 'APPROVE_NET', project, PREPARATION_KIND, expected_preparation_digest, 'PREPARE_NET', 'prepared_by', 'preparer_role')
    payload = {'status': 'APPROVED_FICTIONAL_NET_COMPENSATION', 'preparation_id': preparation['preparation_id'], 'preparation_digest': preparation['preparation_digest'], 'calculation_digest': preparation['calculation_digest'], 'prepared_by': preparation['prepared_by'], 'approved_by': str(current.pk), 'reviewer_role': current.role, 'approved_at': timezone.now().isoformat(), **FLAGS}
    if eligibility_digest is not None:
        payload["eligibility_binding_digest"] = eligibility_digest

    record = ProjectEvidence.objects.create(msr=project.current_approved, kind=APPROVAL_KIND, created_by=current, data=payload, digest=canonical_hash(payload))
    audit(current, 'payroll.fictional_net_compensation_approved', project.pk, {'approval_id': str(record.pk), 'approval_digest': record.digest, 'development_only': True, 'payment_authorized': False})
    return net_payroll_review(current, project_id=project_id)


@never_cache

@api_view(['GET', 'POST'])

@permission_classes([IsAuthenticated])

def net_payroll(request):

    current = require_actor(request.user)

    if request.method == 'GET':

        return protected_response(net_payroll_review(current, project_id=request.query_params.get('project_id')))

    data = request.data

    if not isinstance(data, dict):

        reject('Submit a JSON net compensation request.')

    common = {'operation', 'reviewed', 'fictional_confirmed'}

    if data.get('operation') == 'prepare':

        if set(data) - {'project_id'} != common | {'expected_gross_approval_digest', 'entries'}:

            reject('Unexpected net compensation preparation fields.')

        result = prepare_net_payroll(actor=current, expected_gross_approval_digest=data['expected_gross_approval_digest'], entries=data['entries'], reviewed=data['reviewed'], fictional_confirmed=data['fictional_confirmed'], project_id=data.get('project_id'))

    elif data.get('operation') == 'approve':

        if set(data) - {'project_id'} != common | {'expected_preparation_digest'}:

            reject('Unexpected net compensation approval fields.')

        result = approve_net_payroll(actor=current, expected_preparation_digest=data['expected_preparation_digest'], reviewed=data['reviewed'], fictional_confirmed=data['fictional_confirmed'], project_id=data.get('project_id'))

    else:

        reject('Unsupported net compensation operation.')

    return protected_response(result, status=201)



def direct_revision_chain(project, gross, initial):
    records = list(ProjectEvidence.objects.filter(
        msr__project_id=project.pk,
        kind__in=(RETURN_KIND, REVISION_KIND),
    ))

    for record in records:
        if (
            record.msr_id != project.current_approved_id
            or canonical_hash(record.data) != record.digest
        ):
            reject("Payroll correction evidence differs.")

    if initial is None:
        if records:
            reject("Payroll correction lacks original preparation.")
        return None, None, None

    current = initial
    preparation = validate_preparation(current, gross)
    returned = None

    while records:
        matches = [
            r for r in records
            if r.kind == RETURN_KIND
            and r.data.get("preparation_id") == str(current.pk)
            and r.data.get("preparation_digest") == current.digest
        ]

        if len(matches) != 1:
            reject("Payroll correction history conflicts.")

        decision = matches[0]
        records.remove(decision)
        d = decision.data

        if (
            d.get("status") != "RETURNED_FOR_CORRECTION"
            or d.get("returned_by") != str(decision.created_by_id)
            or d.get("reviewer_role") != "CEO"
            or decision.created_by_id == current.created_by_id
            or any(d.get(k) != v for k, v in FLAGS.items())
            or checked_timestamp(d.get("returned_at")) < current.created_at
            or checked_timestamp(d.get("returned_at")) > decision.created_at
        ):
            reject("Retained Payroll return requires review.")

        text_value(d.get("reason"), "Correction reason", 1000)

        execution.verify_audit(
            decision, "payroll.fictional_net_compensation_returned",
            "return_id", "return_digest"
        )

        returned = {
            **d,
            "return_id": str(decision.pk),
            "return_digest": decision.digest,
        }

        revisions = [
            r for r in records
            if r.kind == REVISION_KIND
            and r.data.get("return_id") == str(decision.pk)
            and r.data.get("return_digest") == decision.digest
        ]

        if not revisions:
            if records:
                reject("Unlinked Payroll revision evidence.")
            break

        if len(revisions) != 1:
            reject("Conflicting Payroll revisions.")

        current = revisions[0]
        records.remove(current)
        preparation = validate_preparation(current, gross)

        if checked_timestamp(preparation["prepared_at"]) < decision.created_at:
            reject("Payroll revision predates correction request.")

        returned = None

    return current, preparation, returned


@transaction.atomic
def return_net_payroll(*, actor, project_id, expected_preparation_digest,
                       reason, reviewed, fictional_confirmed):
    current = execution.require_action(actor, "APPROVE_NET", project_id)
    confirm(reviewed, fictional_confirmed)
    project = designated_project(lock=True, project_id=project_id)
    gross = obligation_review(current, project_id=project.pk)

    if (
        current.role != "CEO"
        or gross["status"] != "APPROVED_DISTRIBUTION_SOURCE"
    ):
        raise PermissionDenied("Independent CEO payroll review required.")

    review = _net_from_verified_gross_7924(current, project.pk, gross)

    if not review["independent_net_approval_available"]:
        reject("Payroll is not awaiting independent review.")

    preparation = review["preparation"]

    if expected_preparation_digest != preparation["preparation_digest"]:
        reject("Payroll preparation changed. Refresh and review.")

    payload = {
        "status": "RETURNED_FOR_CORRECTION",
        "preparation_id": preparation["preparation_id"],
        "preparation_digest": preparation["preparation_digest"],
        "returned_by": str(current.pk),
        "reviewer_role": current.role,
        "returned_at": timezone.now().isoformat(),
        "reason": text_value(reason, "Correction reason", 1000),
        **FLAGS,
    }

    record = ProjectEvidence.objects.create(
        msr=project.current_approved,
        kind=RETURN_KIND,
        created_by=current,
        data=payload,
        digest=canonical_hash(payload),
    )

    audit(current, "payroll.fictional_net_compensation_returned",
          project.pk, {
              "return_id": str(record.pk),
              "return_digest": record.digest,
              "preparation_id": preparation["preparation_id"],
              "development_only": True,
              "payment_authorized": False,
          })

    return net_payroll_review(current, project_id=project.pk)


def _net_from_verified_gross_7924(actor, project_id, gross):
    current = execution.reader(actor, project_id)
    project = designated_project(project_id=project_id)
    prepared_record = retained_record(project, PREPARATION_KIND)
    approval_record = retained_record(project, APPROVAL_KIND)
    preparation = None
    approval = None
    direct = gross['status'] == 'APPROVED_DISTRIBUTION_SOURCE'
    gross_approved = direct or gross['status'] == 'APPROVED_FICTIONAL_GROSS_OBLIGATION'
    returned = None
    if direct:
        prepared_record, preparation, returned = direct_revision_chain(
            project, gross, prepared_record
        )
    elif prepared_record is not None:
        if not gross_approved:
            reject('Net compensation lacks approved gross obligations.')
        preparation = validate_preparation(prepared_record, gross)
    if approval_record is not None:
        if preparation is None or returned is not None:
            reject('Net compensation approval lacks eligible preparation.')
        approval = validate_approval(approval_record, preparation, prepared_record)
    return {'report_scope': 'FICTIONAL_CONTROLLED_NET_COMPENSATION', 'actor_role': current.role, 'project_id': str(project.pk), 'gross_obligations': gross['source']['obligations'], 'gross_source_digest': gross['source_digest'], 'gross_approval': gross['approval'], 'gross_obligations_approved': gross_approved, 'returned': returned, 'return_available': direct and returned is None and preparation is not None and approval is None and current.role == 'CEO' and str(current.pk) != preparation['prepared_by'], 'preparation': preparation, 'approval': approval, 'status': 'APPROVED_FICTIONAL_NET_COMPENSATION' if approval is not None else 'RETURNED_FOR_CORRECTION' if returned is not None else 'AWAITING_INDEPENDENT_NET_REVIEW' if preparation is not None else 'NOT_PREPARED' if gross_approved else 'GROSS_APPROVAL_REQUIRED', 'net_preparation_available': gross_approved and (preparation is None or returned is not None) and (current.role == 'COMPTROLLER' if direct else execution.role_allowed(current.role, 'PREPARE_NET', project.pk)), 'independent_net_approval_available': preparation is not None and approval is None and returned is None and (current.role == 'CEO' if direct else execution.role_allowed(current.role, 'APPROVE_NET', project.pk)) and (str(current.pk) != preparation['prepared_by']), 'approved_fictional_totals': preparation['calculation']['totals'] if approval is not None else None, 'actual_employee_net_payable': None, 'actual_contractor_net_payable': None, 'actual_deductions_payable': None, 'actual_payroll_tax_liability': None, 'company_wide_payroll_complete': False, **FLAGS}
