"""Shared approved-arrangement compensation engine.

Callers must establish project authorization, verified expense
approval and the applicable reference date.

Historical acceptance wrappers preserve their exact evidence
contracts. No operational financial authority is established.
"""

from datetime import date
from decimal import Decimal

from django.utils import timezone
from rest_framework.exceptions import ValidationError

from .documents import canonical_hash
from .models import Employee, ContractorEngagement

from .project_compensation_arrangements_6168 import (
    require_management,
    recipient_identity,
)

from .project_compensation_approval_6169 import (
    select_arrangement,
)

from .project_compensation_policy_6167 import (
    calculate_policy_distribution,
    POLICY_VERSION,
)

from .project_profitability_6159 import ProfitabilityError



def applicable_compensation_rows(rows, associate):
    """Select the assigned associate from approved alternatives.

    Gross-profit and fixed-expense terms remain unchanged.
    Additional cashflow rows are accepted only as distinct,
    explicitly identified Sales Associate alternatives.

    No rate, recipient identity or approval is substituted.
    """

    cashflow = [
        row for row in rows
        if row["basis"] == "REMAINING_CASHFLOW"
    ]

    if len(cashflow) <= 1:
        # Preserve the original historical calculation behavior.
        return rows

    seen = set()
    applicable = []

    for row in cashflow:
        if row["identity_type"] != "EMPLOYEE":
            raise ValidationError(
                "Additional cashflow terms must identify "
                "individual Sales Associates."
            )

        employee_id = row["identity_id"]

        if employee_id in seen:
            raise ValidationError(
                "Duplicate Sales Associate compensation terms."
            )

        seen.add(employee_id)

        employee = Employee.objects.filter(
            pk=employee_id,
        ).select_related("user").first()

        if (
            employee is None
            or employee.user is None
            or employee.user.role != associate.user.role
            or not employee.employee_number.startswith("FICTIONAL-")
        ):
            raise ValidationError(
                "Additional cashflow recipient is not an "
                "established fictional Sales Associate alternative."
            )

        identity = recipient_identity(
            row["identity_type"],
            employee_id,
        )

        if any(
            row.get(key) != value
            for key, value in identity.items()
        ):
            raise ValidationError(
                "Approved Sales Associate identity differs."
            )

        if employee_id == str(associate.pk):
            applicable.append(row)

    if len(applicable) != 1:
        raise ValidationError(
            "The assigned Sales Associate requires their own "
            "approved compensation terms."
        )

    # Retain original row ordering for stable calculation evidence.
    return [
        row for row in rows
        if row["basis"] != "REMAINING_CASHFLOW"
        or row["identity_id"] == str(associate.pk)
    ]


def calculate_approved_compensation(
    *,
    actor,
    project,
    expense_review,
    reference_date,
    false_flags,
    project_aware=False,
):
    require_management(actor)
    approval = expense_review['retained_approval']
    if approval is None:
        raise ValidationError('Independent expense approval required.')
    selection_arguments = {
        "effective_on": reference_date,
        "known_at": timezone.now(),
    }

    if project_aware:
        from .shared_project_eligibility_6703 import (
            require_financial_project,
        )

        current = require_financial_project(actor, project)

        if current.sales_associate_id != project.sales_associate_id:
            raise ValidationError(
                "Project Sales Associate assignment changed."
            )

        project = current
        selection_arguments["project_id"] = project.pk

    selected = select_arrangement(
        actor,
        **selection_arguments,
    )
    if selected is None:
        raise ValidationError('No approved compensation arrangement applies to the fictional reference date.')
    if selected['status'] != 'APPROVED_FICTIONAL' or selected['approval'] is None or selected['development_only'] is not True or (selected.get('disposition') is not None):
        raise ValidationError('Applicable compensation arrangement requires review.')
    associate = Employee.objects.filter(user_id=project.sales_associate_id, status='ACTIVE').first()
    if associate is None:
        raise ValidationError('Assigned Sales Associate payroll identity required.')
    if associate.hire_date > reference_date:
        raise ValidationError('Sales Associate employment date requires review.')
    gross_allocations = []
    cashflow_rows = []
    identities = {}
    used_people = set()
    applicable_rows = applicable_compensation_rows(
        selected['terms']['rows'],
        associate,
    )
    for row in applicable_rows:
        basis = row['basis']
        if basis == 'FIXED_PROJECT_AMOUNT':
            raise ValidationError('Fixed project compensation requires expense reconciliation before calculation.')
        identity = recipient_identity(row['identity_type'], row['identity_id'])
        for key, value in identity.items():
            if row.get(key) != value:
                raise ValidationError('Retained recipient identity differs from the current identity record.')
        recipient_id = row['identity_type'] + ':' + row['identity_id']
        person_key = 'USER:' + identity['user_id'] if identity['user_id'] else recipient_id
        if person_key in used_people:
            raise ValidationError('Multiple compensation allocations for one identity require additional reconciliation.')
        used_people.add(person_key)
        identities[recipient_id] = identity
        if row['identity_type'] == 'CONTRACTOR_ENGAGEMENT':
            engagement = ContractorEngagement.objects.select_related('contractor').get(pk=row['identity_id'])
            if engagement.start_date is None or engagement.start_date > reference_date or (engagement.end_date is not None and engagement.end_date < reference_date):
                raise ValidationError('Contractor engagement date requires review.')
            if not engagement.contractor.contractor_number.startswith('FICTIONAL-'):
                raise ValidationError('Only designated fictional contractor identities are permitted.')
        elif row['identity_type'] == 'EMPLOYEE':
            employee = Employee.objects.get(pk=row['identity_id'])
            if not employee.employee_number.startswith('FICTIONAL-') or employee.hire_date > reference_date:
                raise ValidationError('Fictional employee applicability requires review.')
        if basis == 'GROSS_PROFIT':
            gross_allocations.append({'recipient_id': recipient_id, 'percentage': row['value']})
        elif basis == 'REMAINING_CASHFLOW':
            cashflow_rows.append({'recipient_id': recipient_id, 'identity_type': row['identity_type'], 'identity_id': row['identity_id'], 'percentage': row['value']})
        else:
            raise ValidationError('Unsupported compensation calculation basis.')
    if len(cashflow_rows) != 1:
        raise ValidationError('This calculation requires exactly one assigned Sales Associate Cashflow allocation.')
    associate_term = cashflow_rows[0]
    if associate_term['identity_type'] != 'EMPLOYEE' or associate_term['identity_id'] != str(associate.pk):
        raise ValidationError('Cashflow compensation recipient is not the assigned Sales Associate.')
    expenses = expense_review['calculation']
    try:
        calculated = calculate_policy_distribution(base_price=expenses['retail_price'], sales_tax='0.00', discount='0.00', expenses=expenses['expenses'], gross_profit_allocations=gross_allocations, sales_associate_recipient=associate_term['recipient_id'], sales_associate_percentage=associate_term['percentage'])
    except ProfitabilityError as error:
        raise ValidationError(str(error))
    for key in ('retail_price', 'total_expenses', 'gross_profit'):
        if calculated[key] != Decimal(expenses[key]):
            raise ValidationError('Approved expense and compensation totals differ.')
    rows = []
    for allocation in calculated['gross_profit_allocations']:
        rows.append({**identities[allocation['recipient_id']], 'basis': 'GROSS_PROFIT', 'percentage': format(allocation['percentage'], 'f'), 'amount': format(allocation['amount'], '.2f')})
    allocation = calculated['sales_associate_allocation']
    rows.append({**identities[allocation['recipient_id']], 'basis': 'REMAINING_CASHFLOW', 'percentage': format(allocation['percentage'], 'f'), 'amount': format(allocation['amount'], '.2f')})
    allocated = sum((Decimal(row['amount']) for row in rows), Decimal('0.00'))
    if allocated + calculated['company_profit'] != calculated['gross_profit']:
        raise ValidationError('Final compensation distribution does not reconcile.')
    payload = {'project_id': str(project.pk), 'project_code': project.code, 'msr_id': str(project.current_approved_id), 'policy_version': POLICY_VERSION, 'reference_date': reference_date.isoformat(), 'reference_date_is_fictional': True, 'arrangement_id': selected['arrangement_id'], 'arrangement_version': selected['version'], 'arrangement_effective_date': selected['effective_date'], 'arrangement_digest': selected['terms_digest'], 'arrangement_approval_id': selected['approval']['approval_id'], 'arrangement_approval_digest': selected['approval']['evidence_digest'], 'expense_statement_id': expense_review['statement_id'], 'expense_statement_digest': expense_review['statement_digest'], 'expense_approval_id': approval['evidence_id'], 'expense_approval_digest': approval['evidence_digest'], 'retail_price': format(calculated['retail_price'], '.2f'), 'total_expenses': format(calculated['total_expenses'], '.2f'), 'gross_profit': format(calculated['gross_profit'], '.2f'), 'remaining_cashflow': format(calculated['cashflow'], '.2f'), 'compensation_total': format(allocated, '.2f'), 'company_profit': format(calculated['company_profit'], '.2f'), 'allocations': rows, 'development_only': True, 'approved_arrangement_selected': True, 'fictional_expenses_independently_approved': True, 'recipient_identities_resolved': True, 'calculation_retained': False, **false_flags}
    payload['calculation_digest'] = canonical_hash(payload)
    return payload

def retained_sandbox_compensation_date(actor, project):
    # Reuse existing retained Contract evidence verification.
    # This is a development-only source, not operational
    # customer signature authentication.

    from datetime import date

    from .shared_project_eligibility_6703 import (
        require_financial_project,
    )

    from .integrated_project_forecast_6205 import (
        retained_forecast_contract,
    )

    current = require_financial_project(
        actor, project
    )

    if current.sales_associate_id != project.sales_associate_id:
        raise ValidationError(
            "Project Sales Associate assignment changed."
        )

    contract = retained_forecast_contract(
        actor, current
    )

    if (
        not isinstance(contract, dict)
        or contract.get(
            "retained_sandbox_evidence_verified"
        ) is not True
        or contract.get("development_only") is not True
        or contract.get(
            "operational_contract_execution_verified"
        ) is not False
        or not contract.get("observation_id")
        or not contract.get("evidence_digest")
    ):
        raise ValidationError(
            "Retained sandbox Contract evidence requires review."
        )

    try:
        value = contract["fictional_execution_date"]
        execution_date = date.fromisoformat(value)

        if execution_date.isoformat() != value:
            raise ValueError

    except (KeyError, TypeError, ValueError):
        raise ValidationError(
            "Verified sandbox Contract date is unavailable."
        ) from None

    return {
        "project_id": str(current.pk),
        "msr_id": str(current.current_approved_id),
        "reference_date": execution_date.isoformat(),
        "reference_date_is_fictional": True,
        "contract_observation_id": str(
            contract["observation_id"]
        ),
        "contract_evidence_digest": contract["evidence_digest"],
        "retained_sandbox_evidence_verified": True,
        "contract_execution_date_verified": False,
        "development_only": True,
        "payroll_authorized": False,
        "financial_posting_authorized": False,
        "payment_release_authorized": False,
        "project_completion_authorized": False,
    }


def calculate_from_retained_sandbox_contract(
    *,
    actor,
    project,
):
    # Obtain both the Contract date and independently approved
    # expense evidence through existing verified services.
    # Never accept caller-supplied dates or expense amounts.

    from datetime import date

    from .documents import canonical_hash

    from .approved_project_compensation_6667 import (
        expense_approval_review,
        FALSE_FLAGS,
    )

    reference = retained_sandbox_compensation_date(
        actor, project
    )

    calculation = calculate_approved_compensation(
        actor=actor,
        project=project,
        expense_review=expense_approval_review(
            actor, project
        ),
        reference_date=date.fromisoformat(
            reference["reference_date"]
        ),
        false_flags=FALSE_FLAGS,
        project_aware=True,
    )

    if (
        calculation.get("project_id")
            != reference["project_id"]
        or calculation.get("msr_id")
            != reference["msr_id"]
        or calculation.get("reference_date")
            != reference["reference_date"]
        or calculation.get("reference_date_is_fictional")
            is not True
    ):
        raise ValidationError(
            "Contract compensation source binding differs."
        )

    for flag in (
        "contract_execution_date_verified",
        "payroll_authorized",
        "financial_posting_authorized",
        "payment_release_authorized",
        "project_completion_authorized",
    ):
        if calculation.get(flag) is not False:
            raise ValidationError(
                "Unexpected operational financial authority."
            )

    result = {
        **calculation,
        "contract_observation_id":
            reference["contract_observation_id"],
        "contract_evidence_digest":
            reference["contract_evidence_digest"],
        "retained_sandbox_evidence_verified": True,
    }

    result.pop("calculation_digest", None)
    result["calculation_digest"] = canonical_hash(result)

    return result
