"""Project compensation arrangement preparation.

Initial implementation is fictional-development-only.

Recipient identities are existing Employee or ContractorEngagement
records, never free-text names or assumed employment classifications.

No payroll liability, project completion or payment authority.
"""

from datetime import date, datetime

from decimal import Decimal

from uuid import UUID

from rest_framework.exceptions import ValidationError

from .models import (
    Employee,
    ContractorEngagement,
    ProjectCompensationArrangement,
    ProjectCompensationArrangementApproval,
)

from .documents import canonical_hash

from .customer_payment_authority_6088 import (
    require_payment_actor,
)

from .historical_payment_reconciliation_6127 import (
    require_development_reconciliation,
)

from .project_profitability_6159 import (
    percentage,
    money_value,
    ProfitabilityError,
)

from .project_compensation_policy_6167 import (
    POLICY_VERSION,
    validate_independent_financial_review,
)


PROFIT_BASES = frozenset({
    "GROSS_PROFIT",
    "REMAINING_CASHFLOW",
})

FIXED_CATEGORIES = frozenset({
    "marketing",
    "master_electrician",
    "installation_manager",
    "installation",
    "back_office",
})


def require_management(actor):
    require_development_reconciliation()

    require_payment_actor(
        actor, ("CEO", "COMPTROLLER")
    )


def recipient_identity(identity_type, identity_id):
    try:
        identifier = UUID(str(identity_id))
    except (TypeError, ValueError, AttributeError):
        raise ValidationError(
            "Select an existing compensation recipient."
        )

    if identity_type == "EMPLOYEE":
        person = Employee.objects.filter(
            pk=identifier,
            status="ACTIVE",
        ).first()

        if person is None:
            raise ValidationError(
                "Active employee recipient required."
            )

        return {
            "identity_type": "EMPLOYEE",
            "identity_id": str(person.pk),
            "recipient_name": person.legal_name,
            "recipient_number": person.employee_number,
            "user_id": (
                str(person.user_id)
                if person.user_id else None
            ),
        }

    if identity_type == "CONTRACTOR_ENGAGEMENT":
        engagement = (
            ContractorEngagement.objects
            .select_related("contractor")
            .filter(pk=identifier, status="ACTIVE")
            .first()
        )

        if engagement is None:
            raise ValidationError(
                "Active contractor engagement required."
            )

        return {
            "identity_type": identity_type,
            "identity_id": str(engagement.pk),
            "recipient_name": engagement.contractor.legal_name,
            "recipient_number": engagement.engagement_code,
            "user_id": (
                str(engagement.contractor.user_id)
                if engagement.contractor.user_id else None
            ),
        }

    raise ValidationError(
        "Employee or contractor engagement required."
    )


def available_recipients(actor):
    require_management(actor)

    result = []

    employees = (
        Employee.objects.filter(status="ACTIVE")
        .select_related("user")
        .order_by("employee_number")
    )

    for person in employees:

        result.append({
            "identity_type": "EMPLOYEE",
            "identity_id": str(person.pk),
            "recipient_name": person.legal_name,
            "recipient_number": person.employee_number,
            "user_id": (
                str(person.user_id)
                if person.user_id else None
            ),
            "directory_name": (
                person.user.get_full_name()
                if person.user_id else ""
            ),
            "username": (
                person.user.username
                if person.user_id else ""
            ),
        })

    engagements = (
        ContractorEngagement.objects
        .filter(status="ACTIVE")
        .select_related("contractor")
        .order_by("engagement_code")
    )

    for engagement in engagements:

        result.append({
            "identity_type": "CONTRACTOR_ENGAGEMENT",
            "identity_id": str(engagement.pk),
            "recipient_name": engagement.contractor.legal_name,
            "recipient_number": engagement.engagement_code,
            "user_id": (
                str(engagement.contractor.user_id)
                if engagement.contractor.user_id else None
            ),
            "directory_name": engagement.contractor.legal_name,
            "username": "",
        })

    return result



def normalize_terms(actor, rows, *, alternative_associates=False):
    require_management(actor)

    if (
        not isinstance(rows, list)
        or not rows
        or len(rows) > 100
    ):
        raise ValidationError(
            "Enter between one and 100 compensation arrangements."
        )

    result = []
    seen = set()
    gross_rate = Decimal("0")
    cashflow_rate = Decimal("0")
    individual_cashflow_rates = {}
    cashflow_recipient_types = {}

    expected_keys = {
        "identity_type",
        "identity_id",
        "basis",
        "value",
        "expense_category",
    }

    for row in rows:
        if (
            not isinstance(row, dict)
            or set(row) != expected_keys
        ):
            raise ValidationError(
                "Complete compensation arrangement required."
            )

        identity = recipient_identity(
            row["identity_type"],
            row["identity_id"],
        )

        basis = row["basis"]
        category = row["expense_category"]
        value = row["value"]

        if not isinstance(value, str):
            raise ValidationError(
                "Enter an exact decimal amount or percentage."
            )

        try:
            if basis in PROFIT_BASES:
                if category is not None:
                    raise ValidationError(
                        "Profit compensation is not a project expense."
                    )

                normalized = percentage(
                    value, "compensation percentage"
                )

                if basis == "GROSS_PROFIT":
                    gross_rate += normalized
                else:
                    cashflow_rate += normalized

                    if alternative_associates:
                        if identity["identity_type"] != "EMPLOYEE":
                            raise ValidationError(
                                "Alternative Sales Associate terms "
                                "must identify individual employees."
                            )

                        employee = Employee.objects.filter(
                            pk=identity["identity_id"],
                            status="ACTIVE",
                        ).select_related("user").first()

                        if (
                            employee is None
                            or employee.user is None
                            or not employee.employee_number.startswith(
                                "FICTIONAL-"
                            )
                        ):
                            raise ValidationError(
                                "Active fictional Sales Associate "
                                "identity required."
                            )

                        if employee.user.role not in ("SA", "SALES_ASSOCIATE"):
                            raise ValidationError(
                                "Alternative cashflow terms require "
                                "a Sales Associate."
                            )

                        identifier = identity["identity_id"]

                        if identifier in individual_cashflow_rates:
                            raise ValidationError(
                                "Duplicate Sales Associate terms."
                            )

                        individual_cashflow_rates[identifier] = normalized

                        cashflow_recipient_types[identifier] = (
                            identity["identity_type"]
                        )

            elif basis == "FIXED_PROJECT_AMOUNT":
                if category not in FIXED_CATEGORIES:
                    raise ValidationError(
                        "Select an approved fixed expense category."
                    )

                normalized = money_value(
                    value, "fixed compensation"
                )

            else:
                raise ValidationError(
                    "Unsupported compensation calculation basis."
                )

        except ProfitabilityError as error:
            raise ValidationError(str(error))

        key = (
            identity["identity_type"],
            identity["identity_id"],
            basis,
            category,
        )

        if key in seen:
            raise ValidationError(
                "Duplicate recipient and compensation basis."
            )

        seen.add(key)

        result.append({
            **identity,
            "basis": basis,
            "value": format(normalized, "f"),
            "expense_category": category,
        })

    if gross_rate > Decimal("100"):
        raise ValidationError(
            "Gross profit percentages exceed 100%."
        )

    if alternative_associates:
        if any(
            rate > Decimal("100")
            for rate in individual_cashflow_rates.values()
        ):
            raise ValidationError(
                "An individual Sales Associate percentage exceeds 100%."
            )

        # Alternative employee rates do not accumulate on one project.
        cashflow_rate = max(
            individual_cashflow_rates.values(),
            default=Decimal("0"),
        )

    elif cashflow_rate > Decimal("100"):
        raise ValidationError(
            "Cashflow percentages exceed 100%."
        )

    return {
        "policy_version": POLICY_VERSION,
        "rows": result,
        "gross_profit_percentage_total": format(
            gross_rate, "f"
        ),
        "cashflow_percentage_total": format(
            cashflow_rate, "f"
        ),
        "development_only": True,
        "payroll_authorized": False,
        "financial_posting_authorized": False,
        "payment_release_authorized": False,
    }


def arrangement_digest(
    *,
    version,
    effective_date,
    terms,
    created_by_id,
    preparer_role,
    explanation,
):
    if (
        not isinstance(effective_date, date)
        or isinstance(effective_date, datetime)
    ):
        raise ValidationError(
            "Valid effective date required."
        )

    return canonical_hash({
        "version": version,
        "effective_date": effective_date.isoformat(),
        "terms": terms,
        "created_by": str(created_by_id),
        "preparer_role": preparer_role,
        "explanation": explanation,
        "policy_version": POLICY_VERSION,
        "development_only": True,
    })


def validate_arrangement_record(arrangement):
    expected = arrangement_digest(
        version=arrangement.version,
        effective_date=arrangement.effective_date,
        terms=arrangement.terms,
        created_by_id=arrangement.created_by_id,
        preparer_role=arrangement.preparer_role,
        explanation=arrangement.explanation,
    )

    if (
        arrangement.development_only is not True
        or arrangement.policy_version != POLICY_VERSION
        or arrangement.terms_digest != expected
    ):
        raise ValidationError(
            "Compensation arrangement integrity requires review."
        )

    for flag in (
        "payroll_authorized",
        "financial_posting_authorized",
        "payment_release_authorized",
    ):
        if arrangement.terms.get(flag) is not False:
            raise ValidationError(
                "Unexpected financial authority."
            )

    return expected


def validate_review_pair(actor, arrangement):
    require_management(actor)

    validate_arrangement_record(arrangement)

    try:
        validate_independent_financial_review(
            preparer_id=str(arrangement.created_by_id),
            preparer_role=arrangement.preparer_role,
            reviewer_id=str(actor.pk),
            reviewer_role=actor.role,
        )
    except ProfitabilityError as error:
        raise ValidationError(str(error))

    return True
