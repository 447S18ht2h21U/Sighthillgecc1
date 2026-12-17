
"""Conservative reciprocal accounting writer protection.

Prevent additional legacy source-linked transactions when the
integrated accounting architecture already contains journal activity.

Do not interfere with historical approved journal validation.
This temporary development guard is not a source-specific
historical reconciliation or operational accounting policy.
"""

from rest_framework.exceptions import ValidationError

from .models import CorporateJournalEntry


VERSION = "RECIPROCAL_ACCOUNTING_GUARD_6933"

LEGACY_PREFIXES = (
    "TEST-RECEIPT-",
    "TEST-PROJECT-CUSTOMER-",
    "TEST-DISTRIBUTOR-",
    "TEST-PROJECT-COST-",
    "TEST-PAYROLL-SETTLEMENT-",
)

INTEGRATED_PREFIXES = (
    "TEST-CUSTOMER-ACCOUNTING-",
    "TEST-AP-ACCRUAL-",
    "TEST-AP-SETTLEMENT-",
    "TEST-COMPENSATION-ACCRUAL-",
    "TEST-PRIOR-VENDOR-PAYMENT-",
    "TEST-STANDARD-EXPENSE-8129-",
    "TEST-STANDARD-PAYROLL-8132-",
    "TEST-STANDARD-WEEKLY-8194-",
    "TEST-STANDARD-VENDOR-8133-",
    "TEST-STANDARD-SUPPLIER-8134-",
)


def integrated_activity_exists():

    from django.db.models import Q

    condition = Q()

    for prefix in INTEGRATED_PREFIXES:

        condition |= Q(
            source_reference__istartswith=prefix
        )

    return CorporateJournalEntry.objects.filter(
        condition
    ).exists()


def require_legacy_writer_reconciliation(reference):

    reference = reference.upper()

    if not reference.startswith(LEGACY_PREFIXES):

        return

    if integrated_activity_exists():

        raise ValidationError(
            "Integrated accounting activity exists. "
            "Legacy source-linked journal transactions "
            "require reciprocal overlap reconciliation."
        )
