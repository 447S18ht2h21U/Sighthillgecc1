"""Read-only shared project approval discovery.

Discover retained approval prerequisites across persisted projects.
Reuse existing approval services for all financial validation.

Missing or inconsistent retained sources make discovery incomplete.
No financial calculations, approvals or obligations are retained here.
"""

from django.db import transaction

from rest_framework.exceptions import (
    PermissionDenied,
    ValidationError,
)

from .models import Project, ProjectEvidence, User

from .project_compensation_arrangements_6168 import (
    require_management,
)

from .shared_project_eligibility_6703 import (
    require_financial_project,
)

from .fictional_expense_workspace_6662 import (
    STATEMENT_KIND,
    APPROVAL_KIND as EXPENSE_APPROVAL_KIND,
    workspace_state,
)

from .fictional_payroll_preparation_6189 import (
    PREPARATION_KIND,
)

from .fictional_payroll_approval_6191 import (
    APPROVAL_KIND as PAYROLL_APPROVAL_KIND,
    payroll_approval_review,
)

from .verified_pdf_extraction_6300 import (
    pdf_extraction_scope,
)




FALSE_FLAGS = {
    "payroll_authorized": False,
    "financial_posting_authorized": False,
    "payment_release_authorized": False,
}



def current_payroll_kinds_7914():
    from . import payroll_obligations_6255 as gross
    from . import net_payroll_6256 as net

    return (
        gross.PREPARATION_KIND,
        gross.APPROVAL_KIND,
        net.PREPARATION_KIND,
        net.APPROVAL_KIND,
    )



def payroll_project_directory_7916(actor):
    require_management(actor)

    projects = Project.objects.filter(
        current_approved__isnull=False,
        current_approved__status="APPROVED",
        pending__isnull=True,
    ).exclude(
        state__in=("CANCELLED", "LOST", "INACTIVE"),
    ).exclude(
        sales_status__in=("CANCELLED", "LOST", "INACTIVE"),
    ).select_related(
        "current_approved",
    ).order_by("code", "pk")

    return {
        "approval_kind": "payroll-directory",
        "actor_role": actor.role,
        "projects": [
            {
                "project_id": str(project.pk),
                "project_code": project.code,
                "msr_id": str(project.current_approved_id),
            }
            for project in projects
            if project.current_approved.project_id == project.pk
        ],
        "development_only": True,
        **FALSE_FLAGS,
    }


def candidate_projects(kind):

    if kind == "expense":

        kinds = (
            STATEMENT_KIND,
            EXPENSE_APPROVAL_KIND,
        )

    elif kind == "payroll":

        kinds = (
            PREPARATION_KIND,
            PAYROLL_APPROVAL_KIND,
            *current_payroll_kinds_7914(),
        )

    else:

        raise ValidationError(
            "Select a supported project approval category."
        )

    identities = set(
        ProjectEvidence.objects.filter(
            kind__in=kinds,
        ).values_list(
            "msr__project_id",
            flat=True,
        )
    )

    if kind == "expense":

        from .models import ProjectCompensationArrangement

        from .compensation_arrangement_scope_6707 import (
            scope_from_terms,
        )

        from uuid import UUID

        # Discover independently approved project-specific
        # compensation arrangements without reconstructing
        # every project in the company.

        terms = ProjectCompensationArrangement.objects.filter(
            independent_approval__isnull=False,
        ).values_list("terms",flat=True)

        for item in terms:

            scope = scope_from_terms(item)

            if scope["scope"] != "PROJECT_SPECIFIC":
                continue

            if item.get("expense_terms_format") != (
                "CATEGORIZED_COMPENSATION_6849"
            ):
                continue

            identities.add(UUID(scope["project_id"]))

    if kind == "payroll":

        from uuid import UUID
        from .models import CorporateJournalApproval
        from . import standard_expense_ledger_8129 as accrual

        approved_refs = CorporateJournalApproval.objects.filter(
            journal__source_reference__startswith=accrual.PREFIX
        ).values_list("journal__source_reference", flat=True)

        for reference in approved_refs:
            project_id = UUID(reference[len(accrual.PREFIX):])
            if reference != accrual.reference(project_id):
                raise ValidationError("Expense journal project identity differs.")
            identities.add(project_id)

        from .project_compensation_source_6670 import (
            ACCEPTANCE_PROJECTS,
        )

        identities.update(
            ProjectEvidence.objects.filter(
                kind=EXPENSE_APPROVAL_KIND,
            ).exclude(
                msr__project_id__in=ACCEPTANCE_PROJECTS,
            ).values_list(
                "msr__project_id",
                flat=True,
            )
        )

    projects = list(
        Project.objects.filter(
            pk__in=identities,
        ).select_related(
            "current_approved",
            "customer",
        ).order_by("code", "pk")
    )

    if {project.pk for project in projects} != identities:

        raise ValidationError(
            "Project approval inventory requires review."
        )

    return projects, kinds



def retained_completed_expense_7908(project):
    """Discover an established approval without recalculating expenses.

    This identifies a historical approval only. It does not establish
    current financial applicability or authorize financial transactions.
    """
    from . import fictional_expense_workspace_6662 as expense

    msr = project.current_approved

    statement = expense.single_record(msr, expense.STATEMENT_KIND)

    approval = expense.single_record(msr, expense.APPROVAL_KIND)

    if approval is None:
        return False

    if statement is None:
        raise ValidationError(
            "Expense approval lacks a retained statement."
        )

    expense.verify_record(
        statement,
        expense.STATEMENT_ACTION,
    )

    data = statement.data

    if not (
        data.get("status") == "FICTIONAL_EXPENSE_PREPARED"
        and data.get("project_id") == str(project.pk)
        and data.get("msr_id") == str(msr.pk)
        and data.get("prepared_by") == str(statement.created_by_id)
        and data.get("preparer_role") in ("CEO", "COMPTROLLER")
        and data.get("fictional_confirmed") is True
        and data.get("all_expenses_confirmed") is True
        and data.get("no_overlap_confirmed") is True
        and all(
            data.get(key) is value
            for key, value in expense.SAFE_FLAGS.items()
        )
    ):
        raise ValidationError(
            "Retained expense statement requires review."
        )

    checked = expense.retained_approval(
        project,
        msr,
        statement,
    )

    if checked is None or checked.pk != approval.pk:
        raise ValidationError(
            "Retained expense approval differs."
        )

    return True


def retained_completed_payroll_7914(actor, project):

    from . import payroll_obligations_6255 as gross
    from . import net_payroll_6256 as net
    from . import payroll_execution_authority_6873 as execution
    from .documents import canonical_hash

    current = execution.reader(actor, project.pk)

    project = require_financial_project(current, project)

    if project.pending_id is not None:
        raise ValidationError(
            "Pending project revision requires review."
        )

    gross_preparation = gross.retained_record(
        project,
        gross.PREPARATION_KIND,
    )

    gross_approval = gross.retained_record(
        project,
        gross.APPROVAL_KIND,
    )

    net_preparation = gross.retained_record(
        project,
        net.PREPARATION_KIND,
    )

    net_approval = gross.retained_record(
        project,
        net.APPROVAL_KIND,
    )

    if any(
        row is None
        for row in (
            gross_preparation,
            gross_approval,
            net_preparation,
            net_approval,
        )
    ):
        raise ValidationError(
            "Complete retained Payroll approvals required."
        )

    binding = gross_preparation.data["binding"]

    if not (
        binding["project_id"] == str(project.pk)
        and binding["project_code"] == project.code
        and binding["msr_id"] == str(
            project.current_approved_id
        )
    ):
        raise ValidationError(
            "Retained Payroll project identity differs."
        )

    prepared_gross = gross.validate_preparation(
        gross_preparation,
        binding,
    )

    approved_gross = gross.validate_approval(
        gross_approval,
        prepared_gross,
        gross_preparation,
    )

    retained_gross = {
        "source": binding,
        "source_digest": canonical_hash(binding),
        "preparation": prepared_gross,
        "approval": approved_gross,
        "status": "APPROVED_FICTIONAL_GROSS_OBLIGATION",
    }

    prepared_net = net.validate_preparation(
        net_preparation,
        retained_gross,
    )

    approved_net = net.validate_approval(
        net_approval,
        prepared_net,
        net_preparation,
    )

    return {
        "project_id": str(project.pk),
        "project_code": project.code,
        "gross_approval_id": approved_gross["approval_id"],
        "net_approval_id": approved_net["approval_id"],
        "gross_approval_verified": True,
        "net_approval_verified": True,
        "gross_amount": binding["combined_gross_amount"],
        "current_source_applicability_established": False,
        "payroll_authorized": False,
        "payment_release_authorized": False,
        "financial_posting_authorized": False,
    }



def active_payroll_approval_7915(actor, project):
    """Discover the next independent current Payroll approval.

    Existing financial mutation services remain responsible for
    validating current sources and authorizing transactions.
    """
    from . import payroll_obligations_6255 as gross
    from . import net_payroll_6256 as net
    from . import payroll_execution_authority_6873 as execution
    from .documents import canonical_hash

    current = execution.reader(actor, project.pk)

    if project.pending_id is not None:
        raise ValidationError(
            "Pending project revision requires review."
        )

    gp = gross.retained_record(
        project, gross.PREPARATION_KIND
    )

    ga = gross.retained_record(
        project, gross.APPROVAL_KIND
    )

    np = gross.retained_record(
        project, net.PREPARATION_KIND
    )

    na = gross.retained_record(
        project, net.APPROVAL_KIND
    )

    if gp is None:

        from . import standard_expense_payroll_8131 as standard
        from . import standard_expense_ledger_8129 as accrual
        from .models import CorporateJournalApproval

        if ga is None and standard.has_distribution(project):
            # New Standard Expense payroll is normally consolidated weekly.
            # Retain individual responsibilities once individually initiated.
            if np is None and na is None:
                return None

            journal = accrual.journal_for_project(project.pk)
            if journal is None or not CorporateJournalApproval.objects.filter(
                journal=journal
            ).exists():
                if np is not None or na is not None:
                    raise ValidationError("Approved expense journal required.")
                return None

            gross_review = gross.obligation_review(
                current, project_id=project.pk
            )
            if gross_review["status"] != "APPROVED_DISTRIBUTION_SOURCE":
                raise ValidationError("Payroll distribution source differs.")

            review = net._net_from_verified_gross_7924(
                current, project.pk, gross_review
            )

            if review["approval"] is not None:
                return payroll_payment_action_7948(current, project)

            if review["preparation"] is None or review.get("returned") is not None:
                return payroll_action_row_7948(
                    current, project, "NET_PREPARATION",
                    review["net_preparation_available"],
                )

            return payroll_action_row_7948(
                current, project, "NET_APPROVAL",
                review["independent_net_approval_available"],
            )

        if any(record is not None for record in (ga, np, na)):
            raise ValidationError(
                "Payroll evidence lacks gross preparation."
            )

        if not retained_completed_expense_7908(project):
            raise ValidationError(
                "Approved project expenses required."
            )

        return payroll_action_row_7948(
            current,
            project,
            "GROSS_PREPARATION",
            current.role == "COMPTROLLER"
            and execution.role_allowed(
                current.role,
                "PREPARE_GROSS",
                project.pk,
            ),
        )

    binding = gp.data.get("binding")

    if not isinstance(binding, dict) or not (
        binding.get("project_id") == str(project.pk)
        and binding.get("project_code") == project.code
        and binding.get("msr_id") ==
            str(project.current_approved_id)
    ):
        raise ValidationError(
            "Retained Payroll identity differs."
        )

    prepared = gross.validate_preparation(gp, binding)

    if ga is None:

        if np is not None or na is not None:
            raise ValidationError(
                "Net Payroll lacks independent gross approval."
            )

        stage = "GROSS_APPROVAL"
        action = "APPROVE_GROSS"

    else:

        approved = gross.validate_approval(
            ga, prepared, gp
        )

        if np is None:

            if na is not None:
                raise ValidationError(
                    "Net approval lacks preparation."
                )

            return payroll_action_row_7948(
                current,
                project,
                "NET_PREPARATION",
                execution.role_allowed(
                    current.role,
                    "PREPARE_NET",
                    project.pk,
                ),
            )

        gross_review = {
            "source": binding,
            "source_digest": canonical_hash(binding),
            "preparation": prepared,
            "approval": approved,
            "status": "APPROVED_FICTIONAL_GROSS_OBLIGATION",
        }

        prepared = net.validate_preparation(
            np, gross_review
        )

        if na is not None:

            net.validate_approval(
                na, prepared, np
            )

            return payroll_payment_action_7948(
                current,
                project,
            )

        stage = "NET_APPROVAL"
        action = "APPROVE_NET"

    preparer_role = prepared["preparer_role"]

    available = (
        execution.role_allowed(
            current.role, action, project.pk
        )
        and str(current.pk) != prepared["prepared_by"]
        and (
            execution.expanded(project.pk)
            or current.role != preparer_role
        )
    )

    return {
        "project_id": str(project.pk),
        "project_code": project.code,
        "msr_id": str(project.current_approved_id),
        "approval_available": available,
        "preparer_role": preparer_role,
        "approval_stage": stage,
        "development_only": True,
        **FALSE_FLAGS,
    }


def review_project(actor, project, kind, kinds):

    project = require_financial_project(
        actor,
        project,
    )

    evidence = list(
        ProjectEvidence.objects.filter(
            msr__project=project,
            kind__in=kinds,
        ).values_list(
            "msr_id",
            "kind",
        )
    )

    if kind == "expense" and not evidence:

        # Discovery alone establishes no financial authority.
        # Validate preparation readiness through the existing
        # Comptroller workspace before publishing an action.

        if actor.role == "CEO":

            preparers = User.objects.filter(
                role="COMPTROLLER",
                is_active=True,
            )

            if preparers.count() != 1:

                raise ValidationError(
                    "Expense preparation responsibility requires review."
                )

            preparer = preparers.get()

        else:

            preparer = actor

        review = workspace_state(
            preparer,
            project.pk,
        )

        prerequisite = review.get(
            "compensation_prerequisite"
        ) or {}

        if not (
            review.get("project_id") == str(project.pk)
            and review.get("msr_id")
                == str(project.current_approved_id)
            and review.get("development_only") is True
            and review.get("statement") is None
            and review.get("preparation_available") is True
            and review.get("expense_reconciliation_available")
                is True
            and prerequisite.get(
                "approved_arrangement_available"
            ) is True
            and all(
                review.get(key) is expected
                for key,expected in FALSE_FLAGS.items()
            )
        ):

            raise ValidationError(
                "Project expense preparation requires review."
            )

        return {
            "project_id": str(project.pk),
            "project_code": project.code,
            "msr_id": str(project.current_approved_id),
            "approval_available":
                actor.role == "COMPTROLLER",
            "preparer_role": None,
            "approval_stage": "EXPENSE_PREPARATION",
            "responsible_role": "COMPTROLLER",
            "development_only": True,
            **FALSE_FLAGS,
        }

    if kind == "payroll" and not evidence:

        return active_payroll_approval_7915(
            actor,
            project,
        )

    if (
        not evidence
        or any(
            msr_id != project.current_approved_id
            for msr_id, evidence_kind in evidence
        )
        or len(evidence) != len(set(evidence))
    ):

        raise ValidationError(
            "Earlier or conflicting approval evidence requires review."
        )

    if kind == "expense":

        if retained_completed_expense_7908(project):
            return None

        review = workspace_state(
            actor,
            project.pk,
        )

        prerequisite = review["statement"]
        approved = review["approval"]

        if review["expense_statement_approved"] is not (
            approved is not None
        ):
            raise ValidationError(
                "Expense approval status requires review."
            )

        if prerequisite is None:
            raise ValidationError(
                "Prepared expense evidence is unavailable."
            )

        preparer_id = prerequisite["prepared_by"]
        preparer_role = prerequisite["preparer_role"]

    else:

        discovered_kinds = {
            evidence_kind
            for msr_id, evidence_kind in evidence
        }

        current_kinds = set(
            current_payroll_kinds_7914()
        )

        if discovered_kinds.intersection(current_kinds):

            if discovered_kinds.intersection({
                PREPARATION_KIND,
                PAYROLL_APPROVAL_KIND,
            }):
                raise ValidationError(
                    "Mixed Payroll approval workflows require review."
                )

            if not current_kinds.issubset(discovered_kinds):
                return active_payroll_approval_7915(
                    actor,
                    project,
                )

            checked = retained_completed_payroll_7914(
                actor,
                project,
            )

            if not (
                checked["gross_approval_verified"] is True
                and checked["net_approval_verified"] is True
                and checked["payroll_authorized"] is False
                and checked["payment_release_authorized"] is False
                and checked["financial_posting_authorized"] is False
            ):
                raise ValidationError(
                    "Retained Payroll approval requires review."
                )

            return payroll_payment_action_7948(
                actor,
                project,
            )

        review = payroll_approval_review(
            actor,
            project,
        )

        approved = review["retained_approval"]

        if (
            review["fictional_payroll_review_approved"]
                is not (approved is not None)
            or review["current_sources_match_retained"] is not True
            or not review["preparation_id"]
        ):
            raise ValidationError(
                "Prepared payroll evidence requires review."
            )

        preparer_id = review["prepared_by"]
        preparer_role = review["preparer_role"]

    if (
        review.get("project_id") != str(project.pk)
        or review.get("msr_id") != str(project.current_approved_id)
        or review.get("development_only") is not True
        or any(
            review.get(key) is not expected
            for key, expected in FALSE_FLAGS.items()
        )
        or type(review.get("approval_available")) is not bool
        or not preparer_id
        or preparer_role not in ("CEO", "COMPTROLLER")
    ):

        raise ValidationError(
            "Project approval identity or authority requires review."
        )

    if approved is not None:

        if review["approval_available"]:
            raise ValidationError(
                "An approved project cannot require duplicate approval."
            )

        return None

    independent = (
        preparer_id != str(actor.pk)
        and preparer_role != actor.role
    )

    if review["approval_available"] is not independent:

        raise ValidationError(
            "Independent approval eligibility differs."
        )

    return {
        "project_id": str(project.pk),
        "project_code": project.code,
        "msr_id": str(project.current_approved_id),
        "approval_available": independent,
        "preparer_role": preparer_role,
        "development_only": True,
        **FALSE_FLAGS,
    }


@transaction.atomic
@pdf_extraction_scope
def approval_inventory(actor, kind):

    require_management(actor)

    if kind == "payroll-directory":
        return payroll_project_directory_7916(actor)

    if kind == "vendor-balances":
        return vendor_balance_responsibilities_7943(actor)

    projects, kinds = candidate_projects(kind)

    pending = []
    awaiting = []
    unresolved = []
    completed = 0

    for project in projects:

        try:

            row = review_project(
                actor,
                project,
                kind,
                kinds,
            )

        except (PermissionDenied, ValidationError):

            unresolved.append({
                "project_id": str(project.pk),
                "project_code": project.code,
                "reason": "Retained project approval evidence requires review.",
            })

            continue

        if row is None:

            completed += 1

        elif row["approval_available"]:

            pending.append(row)

        else:

            awaiting.append(row)

    if (
        len(pending)
        + len(awaiting)
        + len(unresolved)
        + completed
        != len(projects)
    ):

        raise ValidationError(
            "Project approval inventory coverage differs."
        )

    return {
        "approval_kind": kind,
        "actor_role": actor.role,
        "pending_approvals": pending,
        "awaiting_other_reviewer": awaiting,
        "review_required": unresolved,
        "completed_count": completed,
        "candidate_count": len(projects),
        "approval_inventory_complete": not unresolved,
        "development_only": True,
        **FALSE_FLAGS,
    }



def vendor_balance_responsibilities_7943(actor):
    """Discover responsibilities from established financial records.

    Do not reconstruct completed expenses or create payment
    obligations merely to populate an employee worklist.
    """
    from . import shared_vendor_balances_6877 as balances
    from . import fictional_expense_workspace_6662 as expenses
    from .project_compensation_source_6670 import ACCEPTANCE_PROJECTS

    require_management(actor)

    approved_projects = ProjectEvidence.objects.filter(
        kind=expenses.APPROVAL_KIND,
    ).values_list(
        "msr__project_id",
        flat=True,
    )

    projects = list(
        Project.objects.filter(
            pk__in=approved_projects,
            current_approved_id__isnull=False,
            pending_id__isnull=True,
        ).exclude(
            pk__in=ACCEPTANCE_PROJECTS,
        ).select_related(
            "current_approved",
            "customer",
        ).distinct().order_by("code", "pk")
    )

    pending = []
    awaiting = []
    unresolved = []
    completed = 0

    for project in projects:

        try:

            project = require_financial_project(
                actor,
                project,
            )

            if not retained_completed_expense_7908(project):

                raise ValidationError(
                    "Approved expense evidence requires review."
                )

            prepared = balances.retained_record(
                project,
                balances.PREPARATION,
            )

            approved = balances.checked_approval(
                project,
                prepared,
            )

            if approved is not None:

                completed += 1

                continue

            if prepared is None:

                available = actor.role == "COMPTROLLER"

                stage = "VENDOR_BALANCE_PREPARATION"

                preparer_role = None

                responsible_role = "COMPTROLLER"

            else:

                preparer_role = prepared.data["actor_role"]

                available = (
                    actor.pk != prepared.created_by_id
                    and actor.role != preparer_role
                )

                stage = "VENDOR_BALANCE_APPROVAL"

                responsible_role = (
                    "CEO"
                    if preparer_role == "COMPTROLLER"
                    else "COMPTROLLER"
                )

            row = {
                "project_id": str(project.pk),
                "project_code": project.code,
                "msr_id": str(project.current_approved_id),
                "approval_available": available,
                "approval_stage": stage,
                "preparer_role": preparer_role,
                "responsible_role": responsible_role,
                "development_only": True,
                **FALSE_FLAGS,
            }

            if available:

                pending.append(row)

            else:

                awaiting.append(row)

        except (PermissionDenied, ValidationError):

            unresolved.append({
                "project_id": str(project.pk),
                "project_code": project.code,
                "reason":
                    "Vendor reconciliation evidence requires review.",
            })

    return {
        "approval_kind": "vendor-balances",
        "actor_role": actor.role,
        "pending_approvals": pending,
        "awaiting_other_reviewer": awaiting,
        "review_required": unresolved,
        "completed_count": completed,
        "candidate_count": len(projects),
        "approval_inventory_complete": not unresolved,
        "development_only": True,
        **FALSE_FLAGS,
    }



def payroll_action_row_7948(
    actor, project, stage, available
):

    return {
        "project_id": str(project.pk),
        "project_code": project.code,
        "msr_id": str(project.current_approved_id),
        "approval_available": bool(available),
        "preparer_role": None,
        "approval_stage": stage,
        "development_only": True,
        **FALSE_FLAGS,
    }


def payroll_payment_action_7948(actor, project):

    from . import payroll_payments_6257 as payments
    from . import net_payroll_6256 as net
    from . import standard_expense_payroll_8131 as standard

    net_review = net.net_payroll_review(
        actor, project_id=project.pk
    )

    report = payments._payments_from_verified_net_7924(
        actor, project.pk, net_review
    )

    if (
        report["net_approval_required"] is not False
        or report["financial_posting_authorized"] is not False
        or report["payment_release_authorized"] is not False
        or report["source"]["project_id"] != str(project.pk)
        or report["source"]["msr_id"]
            != str(project.current_approved_id)
    ):

        raise ValidationError(
            "Payroll payment responsibility requires review."
        )

    stage = report["next_stage"]

    # Bank settlement is not the end of the accounting
    # workflow. Discover the final settlement journals.

    if standard.has_distribution(project) and (
        report["lifecycle_complete"] is True
        or not report["source"]["rows"]
    ):
        from . import standard_payroll_settlement_8132 as settlement
        from . import corporate_general_ledger_6229 as ledger
        from .models import CorporateJournalEntry

        proposals = settlement.plan(
            actor, project, net_review, report
        )

        if not proposals:
            raise ValidationError(
                "Payroll settlement journal source unavailable."
            )

        missing = False
        pending = False

        for proposal in proposals:
            journal = CorporateJournalEntry.objects.filter(
                source_reference=proposal["source_reference"]
            ).first()

            if journal is None:
                missing = True
                continue

            settlement.binding(journal, proposal)

            if ledger.validate_journal(journal) is None:
                pending = True

        if missing:
            return payroll_action_row_7948(
                actor,
                project,
                "SETTLEMENT_PREPARATION",
                actor.role == "COMPTROLLER",
            )

        if pending:
            # Existing Corporate Accounting responsibility
            # routes the independent journal approval.
            # Do not duplicate it as a second actionable item.
            return payroll_action_row_7948(
                actor,
                project,
                "SETTLEMENT_APPROVAL",
                False,
            )

        return None

    if stage is None:

        if report["lifecycle_complete"] is not True:

            raise ValidationError(
                "Payroll completion status differs."
            )

        return None

    if stage not in (
        "PREPARE",
        "AUTHORIZE",
        "RECORD",
        "CONFIRM",
    ):

        raise ValidationError(
            "Unknown Payroll payment responsibility."
        )

    return payroll_action_row_7948(
        actor,
        project,
        "PAYMENT_" + stage,
        report["next_action_available"],
    )
