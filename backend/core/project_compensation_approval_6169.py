"""Fictional compensation arrangement submission and approval.

Submitted arrangements and independent approvals are immutable.
The approved effective date determines historical applicability.

This service does not authorize operational payroll.
"""

from datetime import date, datetime

from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import Max
from django.utils import timezone

from rest_framework.exceptions import ValidationError

from .documents import canonical_hash
from .services import audit

from .models import (
    ProjectCompensationArrangement,
    ProjectCompensationArrangementApproval,
)

from .project_compensation_arrangements_6168 import (
    require_management,
    normalize_terms,
    arrangement_digest,
    validate_arrangement_record,
    validate_review_pair,
)

from .project_compensation_policy_6167 import (
    POLICY_VERSION,
    validate_independent_financial_review,
)

from .project_profitability_6159 import (
    ProfitabilityError,
)

from .standard_expense_policy_8120 import (
    DISTRIBUTION_FORMAT,
    is_distribution_policy,
    normalize_distribution_terms,
    validate_distribution_schedule,
)


def lock_financial_administration():
    """Serialize financial arrangement writes on PostgreSQL.

    SQLite retains its database write lock and uniqueness safeguards.
    A concurrent lock failure must stop rather than retry silently.
    """

    User = get_user_model()

    list(
        User.objects.select_for_update()
        .filter(role__in=("CEO", "COMPTROLLER"))
        .order_by("pk")
        .values_list("pk", flat=True)
    )


def validate_effective_date(value):
    if (
        not isinstance(value, date)
        or isinstance(value, datetime)
    ):
        raise ValidationError(
            "Select a valid effective date."
        )

    return value


def approval_payload(arrangement, approval):
    return {
        "arrangement_id": str(arrangement.pk),
        "arrangement_version": arrangement.version,
        "effective_date": arrangement.effective_date.isoformat(),
        "approved_terms_digest": approval.approved_terms_digest,
        "approved_by": str(approval.approved_by_id),
        "reviewer_role": approval.reviewer_role,
        "approved_at": approval.approved_at.isoformat(),
        "policy_version": POLICY_VERSION,
        "development_only": True,
    }


def serialize_arrangement(arrangement):
    from .compensation_correction_6175 import retained_disposition

    disposition = retained_disposition(arrangement)
    validate_arrangement_record(arrangement)

    approval = (
        ProjectCompensationArrangementApproval.objects
        .filter(arrangement=arrangement)
        .first()
    )

    retained_approval = None

    if approval is not None:
        if (
            approval.development_only is not True
            or approval.approved_terms_digest
                != arrangement.terms_digest
            or approval.approved_at < arrangement.created_at
        ):
            raise ValidationError(
                "Compensation approval evidence differs."
            )

        try:
            validate_independent_financial_review(
                preparer_id=str(arrangement.created_by_id),
                preparer_role=arrangement.preparer_role,
                reviewer_id=str(approval.approved_by_id),
                reviewer_role=approval.reviewer_role,
            )
        except ProfitabilityError as error:
            raise ValidationError(str(error))

        payload = approval_payload(
            arrangement, approval
        )

        if approval.evidence_digest != canonical_hash(payload):
            raise ValidationError(
                "Compensation approval fingerprint differs."
            )

        retained_approval = {
            **payload,
            "approval_id": str(approval.pk),
            "evidence_digest": approval.evidence_digest,
        }

    return {
        "arrangement_id": str(arrangement.pk),
        "version": arrangement.version,
        "effective_date": arrangement.effective_date.isoformat(),
        "terms": arrangement.terms,
        "terms_digest": arrangement.terms_digest,
        "created_by": str(arrangement.created_by_id),
        "preparer_role": arrangement.preparer_role,
        "created_at": arrangement.created_at.isoformat(),
        "explanation": arrangement.explanation,
        "status": (
            "APPROVED_FICTIONAL"
            if retained_approval
            else (
                disposition["action"] if disposition
                else "AWAITING_INDEPENDENT_APPROVAL"
            )
        ),
        "disposition": disposition,
        "approval": retained_approval,
        "development_only": True,
        "payroll_authorized": False,
        "financial_posting_authorized": False,
        "payment_release_authorized": False,
    }



def normalize_scoped_arrangement_terms(
    actor,
    rows,
    *,
    scope=None,
    project_id=None,
    terms_format=None,
    additional_categories=(),
):
    from .compensation_arrangement_scope_6707 import (
        STANDARD,
        PROJECT_SPECIFIC,
        bind_scope,
        normalize_scope,
    )

    require_management(actor)

    if terms_format == DISTRIBUTION_FORMAT:

        if (
            scope != STANDARD
            or project_id is not None
            or additional_categories
        ):
            raise ValidationError(
                "Standard Expense policy requires standard scope."
            )

        return normalize_distribution_terms(actor, rows)

    if terms_format is not None:

        from .categorized_compensation_terms_6849 import (
            FORMAT,
            STANDARD_TABLE_FORMAT,
            normalize_categorized_terms,
        )

        if terms_format == STANDARD_TABLE_FORMAT:

            from .hybrid_compensation_terms_8102 import ADDITIONAL_CATEGORIES

            if scope != STANDARD or project_id is not None:
                raise ValidationError("Standard table requires standard scope.")

            terms = normalize_categorized_terms(
                actor,
                rows,
                project=None,
                standard=True,
                additional_categories=ADDITIONAL_CATEGORIES,
            )

            if additional_categories and (
                list(additional_categories)
                    != terms["additional_expense_categories"]
            ):
                raise ValidationError("Standard expense categories differ.")

            return bind_scope(terms, scope=STANDARD)

        if terms_format != FORMAT:
            raise ValidationError(
                "Unsupported compensation terms format."
            )

        if scope != PROJECT_SPECIFIC:
            raise ValidationError(
                "Categorized terms require an explicit project-specific arrangement."
            )

        from .shared_project_eligibility_6703 import (
            resolve_approved_project,
        )

        normalized_scope = normalize_scope(
            scope, project_id
        )

        project = resolve_approved_project(
            normalized_scope["project_id"]
        )

        terms = normalize_categorized_terms(
            actor,
            rows,
            project=project,
            additional_categories=additional_categories,
        )

        return bind_scope(
            terms,
            scope=normalized_scope["scope"],
            project_id=normalized_scope["project_id"],
        )

    if additional_categories:
        raise ValidationError(
            "Additional categories require categorized compensation terms."
        )

    if scope is None:
        if project_id is not None:
            raise ValidationError(
                "Select an explicit project-specific arrangement."
            )

        # Preserve historical terms and fingerprints.
        return normalize_terms(actor, rows)

    normalized_scope = normalize_scope(
        scope,
        project_id,
    )

    project = None

    if scope == PROJECT_SPECIFIC:
        from .shared_project_eligibility_6703 import (
            resolve_approved_project,
        )

        project = resolve_approved_project(
            normalized_scope["project_id"],
        )

    terms = normalize_terms(
        actor,
        rows,
        alternative_associates=True,
    )

    cashflow = [
        row for row in terms["rows"]
        if row["basis"] == "REMAINING_CASHFLOW"
    ]

    if project is not None:
        if len(cashflow) != 1:
            raise ValidationError(
                "Project-specific terms require exactly one "
                "assigned Sales Associate cashflow arrangement."
            )

        if cashflow[0].get("user_id") != str(
            project.sales_associate_id
        ):
            raise ValidationError(
                "Project-specific compensation must identify "
                "the assigned Sales Associate."
            )

    return bind_scope(
        terms,
        scope=normalized_scope["scope"],
        project_id=normalized_scope["project_id"],
    )


def approved_scope_conflict(effective_date, terms):
    from .compensation_arrangement_scope_6707 import (
        scope_key,
    )

    requested = scope_key(terms)

    existing = ProjectCompensationArrangement.objects.filter(
        effective_date=effective_date,
        independent_approval__isnull=False,
    )

    for arrangement in existing:
        # Verify the existing approval before trusting its scope.
        verified = serialize_arrangement(arrangement)

        if (
            verified.get("status") != "APPROVED_FICTIONAL"
            or verified.get("approval") is None
            or verified.get("disposition") is not None
        ):
            raise ValidationError(
                "Existing approved arrangement requires review."
            )

        if (
            is_distribution_policy(verified["terms"])
            != is_distribution_policy(terms)
        ):
            continue

        if scope_key(verified["terms"]) == requested:
            return True

    return False



def protect_retained_compensation(effective_date, terms):
    # Protect all retained MSR versions, including historical versions.
    # The existing financial administration lock must be held.

    from .models import ProjectEvidence
    from .compensation_arrangement_scope_6707 import (
        STANDARD,
        PROJECT_SPECIFIC,
        scope_key,
        parsed_date,
    )

    requested_scope, requested_project = scope_key(terms)

    records = (
        ProjectEvidence.objects
        .filter(kind="PROJECT_COMPENSATION_6187")
        .select_related("msr")
        .order_by("msr_id", "pk")
    )

    seen = set()
    arrangements = {}

    for record in records:
        project_id = str(record.msr.project_id)

        if (
            requested_scope == PROJECT_SPECIFIC
            and requested_project != project_id
        ):
            continue

        data = record.data

        if (
            not isinstance(data, dict)
            or canonical_hash(data) != record.digest
            or data.get("status")
                != "RETAINED_FICTIONAL_CALCULATION"
            or data.get("project_id") != project_id
            or data.get("msr_id") != str(record.msr_id)
            or data.get("retained_by")
                != str(record.created_by_id)
            or data.get("retained_by_role")
                not in ("CEO", "COMPTROLLER")
            or data.get("development_only") is not True
        ):
            raise ValidationError(
                "Retained compensation evidence requires review."
            )

        if record.msr_id in seen:
            raise ValidationError(
                "Conflicting retained compensation calculations."
            )

        seen.add(record.msr_id)

        calculation = data.get("calculation")

        if not isinstance(calculation, dict):
            raise ValidationError(
                "Retained calculation evidence is missing."
            )

        content = {
            key: value
            for key, value in calculation.items()
            if key != "calculation_digest"
        }

        if (
            canonical_hash(content)
                != calculation.get("calculation_digest")
            or calculation.get("project_id") != project_id
            or calculation.get("msr_id") != str(record.msr_id)
            or calculation.get("development_only") is not True
            or calculation.get("approved_arrangement_selected")
                is not True
        ):
            raise ValidationError(
                "Retained compensation calculation requires review."
            )

        for payload in (data, calculation):
            for flag in (
                "payroll_authorized",
                "financial_posting_authorized",
                "payment_release_authorized",
                "project_completion_authorized",
            ):
                if payload.get(flag) is not False:
                    raise ValidationError(
                        "Unexpected retained financial authority."
                    )

        reference_date = parsed_date(
            calculation.get("reference_date")
        )

        arrangement_id = calculation.get("arrangement_id")

        if not arrangement_id:
            raise ValidationError(
                "Retained arrangement identity is missing."
            )

        if arrangement_id not in arrangements:
            arrangement = (
                ProjectCompensationArrangement.objects
                .filter(pk=arrangement_id)
                .first()
            )

            if arrangement is None:
                raise ValidationError(
                    "Retained compensation arrangement is missing."
                )

            arrangements[arrangement_id] = (
                serialize_arrangement(arrangement)
            )

        retained = arrangements[arrangement_id]
        approval = retained.get("approval")

        if (
            retained.get("status") != "APPROVED_FICTIONAL"
            or retained.get("disposition") is not None
            or approval is None
            or retained.get("terms_digest")
                != calculation.get("arrangement_digest")
            or retained.get("version")
                != calculation.get("arrangement_version")
            or retained.get("effective_date")
                != calculation.get("arrangement_effective_date")
            or approval.get("approval_id")
                != calculation.get("arrangement_approval_id")
            or approval.get("evidence_digest")
                != calculation.get("arrangement_approval_digest")
        ):
            raise ValidationError(
                "Retained arrangement approval evidence differs."
            )

        retained_scope, retained_project = scope_key(
            retained["terms"]
        )

        retained_date = parsed_date(
            retained["effective_date"]
        )

        if retained_date > reference_date:
            raise ValidationError(
                "Retained compensation effective date differs."
            )

        if (
            retained_scope == PROJECT_SPECIFIC
            and retained_project != project_id
        ):
            raise ValidationError(
                "Retained project compensation identity differs."
            )

        if effective_date > reference_date:
            continue

        if (
            retained_scope == PROJECT_SPECIFIC
            and requested_scope == STANDARD
        ):
            continue

        if (
            requested_scope == retained_scope
            and effective_date < retained_date
        ):
            continue

        raise ValidationError(
            "This arrangement would affect a retained project "
            "compensation calculation. Use the separately "
            "reviewed historical correction process."
        )



def validate_revision_predecessor_8091(
    *, actor, effective_date, terms, revision
):
    from .compensation_arrangement_scope_6707 import (
        PROJECT_SPECIFIC,
        scope_from_terms,
        REVISION_KEY,
    )

    scope = scope_from_terms(terms)

    if scope["scope"] != PROJECT_SPECIFIC:
        raise ValidationError(
            "Only project-specific revisions are supported."
        )

    if not isinstance(revision, dict) or set(revision) != {
        "previous_arrangement_id",
        "previous_terms_digest",
        "previous_approval_digest",
    }:
        raise ValidationError(
            "Exact approved predecessor evidence required."
        )

    selected = select_arrangement(
        actor,
        effective_on=effective_date,
        known_at=timezone.now(),
        project_id=scope["project_id"],
    )

    if selected is None or selected["effective_date"] != effective_date.isoformat():
        raise ValidationError(
            "Current approved project arrangement required."
        )

    if scope_from_terms(selected["terms"]) != scope:
        raise ValidationError(
            "Revision must preserve the original project."
        )

    expected = {
        "previous_arrangement_id": selected["arrangement_id"],
        "previous_terms_digest": selected["terms_digest"],
        "previous_approval_digest": selected["approval"]["evidence_digest"],
    }

    if revision != expected:
        raise ValidationError(
            "Approved arrangement changed. Refresh and review."
        )

    from .models import Project, ProjectEvidence
    from .fictional_expense_workspace_6662 import (
        STATEMENT_KIND,
        APPROVAL_KIND,
    )
    from .remaining_expense_reconciliation_6852 import (
        KIND as POSITIVE_EXPENSE_KIND,
    )

    Project.objects.select_for_update().get(
        pk=scope["project_id"]
    )

    if ProjectEvidence.objects.filter(
        msr__project_id=scope["project_id"],
        kind__in=(
            STATEMENT_KIND,
            APPROVAL_KIND,
            POSITIVE_EXPENSE_KIND,
            "PROJECT_COMPENSATION_6187",
        ),
    ).exists():
        raise ValidationError(
            "Retained financial evidence requires a controlled correction."
        )

    previous_terms = dict(selected["terms"])
    previous_terms.pop(REVISION_KEY, None)

    proposed_terms = dict(terms)
    proposed_terms.pop(REVISION_KEY, None)

    if previous_terms == proposed_terms:
        raise ValidationError(
            "Enter a compensation correction before submitting."
        )

    return expected


@transaction.atomic
def submit_arrangement(
    *,
    actor,
    effective_date,
    rows,
    explanation,
    fictional_confirmed,
    scope=None,
    project_id=None,
    terms_format=None,
    additional_categories=(),
    revision=None,
    hybrid_binding=None,
):
    require_management(actor)

    if fictional_confirmed is not True:
        raise ValidationError(
            "Explicit fictional acceptance confirmation required."
        )

    effective_date = validate_effective_date(
        effective_date
    )

    if (
        not isinstance(explanation, str)
        or not explanation.strip()
        or len(explanation) > 2000
    ):
        raise ValidationError(
            "Enter the reason for this compensation arrangement."
        )

    explanation = explanation.strip()

    lock_financial_administration()

    require_management(actor)

    if scope == "PROJECT_SPECIFIC" and actor.role != "COMPTROLLER":
        raise ValidationError("The Comptroller must prepare project-specific compensation.")

    terms = normalize_scoped_arrangement_terms(
        actor,
        rows,
        scope=scope,
        project_id=project_id,
        terms_format=terms_format,
        additional_categories=additional_categories,
    )

    from .standard_compensation_tables_8103 import (
        is_standard_table, validate_standard_schedule,
    )

    if is_standard_table(terms):

        if actor.role != "COMPTROLLER" or revision is not None:
            raise ValidationError(
                "The Comptroller must prepare a new standard version."
            )

        validate_standard_schedule(actor, effective_date)

    if is_distribution_policy(terms):

        if (
            (actor.role not in ('CEO', 'COMPTROLLER'))
            or revision is not None
            or hybrid_binding is not None
        ):
            raise ValidationError(
                "The Comptroller must prepare a new Standard Expense version."
            )

        validate_distribution_schedule(
            actor,
            effective_date,
            terms,
        )

    if hybrid_binding is not None:

        from .hybrid_exception_approval_8105 import (
            HYBRID_KEY, validate_hybrid_binding,
        )

        verified_binding = validate_hybrid_binding(
            actor=actor,
            effective_date=effective_date,
            terms=terms,
            binding=hybrid_binding,
        )

        terms = {**terms, HYBRID_KEY: verified_binding}

    protect_retained_compensation(
        effective_date,
        terms,
    )

    if revision is not None:
        from .compensation_arrangement_scope_6707 import REVISION_KEY

        if actor.role != "COMPTROLLER":
            raise ValidationError(
                "The Comptroller must prepare compensation revisions."
            )

        predecessor = validate_revision_predecessor_8091(
            actor=actor,
            effective_date=effective_date,
            terms=terms,
            revision=revision,
        )

        terms = {
            **terms,
            REVISION_KEY: predecessor,
        }

    elif approved_scope_conflict(
        effective_date,
        terms,
    ):
        raise ValidationError(
            "An approved arrangement already exists for this date. "
            "Historical correction requires separate review."
        )

    if ProjectCompensationArrangement.objects.filter(
        effective_date=effective_date,
        terms=terms,
        development_only=True,
    ).exists():
        raise ValidationError(
            "These compensation terms have already been submitted."
        )

    highest = (
        ProjectCompensationArrangement.objects.aggregate(
            maximum=Max("version")
        )["maximum"] or 0
    )

    version = highest + 1

    digest = arrangement_digest(
        version=version,
        effective_date=effective_date,
        terms=terms,
        created_by_id=actor.pk,
        preparer_role=actor.role,
        explanation=explanation,
    )

    arrangement = ProjectCompensationArrangement.objects.create(
        version=version,
        effective_date=effective_date,
        terms=terms,
        terms_digest=digest,
        policy_version=POLICY_VERSION,
        development_only=True,
        created_by=actor,
        preparer_role=actor.role,
        explanation=explanation,
    )

    audit(
        actor,
        "compensation.fictional_arrangement_submitted",
        arrangement.pk,
        {
            "version": version,
            "terms_digest": digest,
            "effective_date": effective_date.isoformat(),
            "development_only": True,
        },
    )

    return serialize_arrangement(arrangement)


@transaction.atomic
def approve_arrangement(
    *,
    actor,
    arrangement_id,
    expected_terms_digest,
    reviewed,
    fictional_confirmed,
):
    require_management(actor)

    if (
        reviewed is not True
        or fictional_confirmed is not True
    ):
        raise ValidationError(
            "Review and fictional acceptance confirmation required."
        )

    lock_financial_administration()

    require_management(actor)

    arrangement = (
        ProjectCompensationArrangement.objects
        .select_for_update()
        .filter(pk=arrangement_id)
        .first()
    )

    if arrangement is None:
        raise ValidationError(
            "Compensation arrangement not found."
        )

    validate_review_pair(actor, arrangement)

    from .compensation_correction_6175 import retained_disposition

    if retained_disposition(arrangement) is not None:
        raise ValidationError(
            "Withdrawn or returned arrangements cannot be approved."
        )

    if arrangement.terms_digest != expected_terms_digest:
        raise ValidationError(
            "Submitted terms differ. Refresh and review."
        )

    if ProjectCompensationArrangementApproval.objects.filter(
        arrangement=arrangement
    ).exists():
        raise ValidationError(
            "This arrangement has already been approved."
        )

    validate_arrangement_record(arrangement)

    from .standard_compensation_tables_8103 import (
        is_standard_table, validate_standard_schedule,
    )

    if is_standard_table(arrangement.terms):

        if actor.role != "CEO" or arrangement.preparer_role != "COMPTROLLER":
            raise ValidationError(
                "Independent CEO approval required for a standard version."
            )

        validate_standard_schedule(actor, arrangement.effective_date)

    if is_distribution_policy(arrangement.terms):

        if (
            (actor.role not in ('CEO', 'COMPTROLLER'))
            or (arrangement.preparer_role not in ('CEO', 'COMPTROLLER'))
        ):
            raise ValidationError(
                "Independent CEO approval required for Standard Expense policy."
            )

        validate_distribution_schedule(
            actor,
            arrangement.effective_date,
            arrangement.terms,
        )

    from .compensation_arrangement_scope_6707 import REVISION_KEY

    revision = arrangement.terms.get(REVISION_KEY)

    if revision is not None:
        if actor.role != "CEO" or arrangement.preparer_role != "COMPTROLLER":
            raise ValidationError(
                "Independent CEO approval required for compensation revisions."
            )

        validate_revision_predecessor_8091(
            actor=actor,
            effective_date=arrangement.effective_date,
            terms=arrangement.terms,
            revision=revision,
        )

    elif approved_scope_conflict(
        arrangement.effective_date,
        arrangement.terms,
    ):
        raise ValidationError(
            "Another arrangement is approved for this date."
        )

    # Revalidate the current recipient identities and exact terms.
    keys = (
        "identity_type",
        "identity_id",
        "basis",
        "value",
        "expense_category",
    )

    submitted_rows = (
        arrangement.terms["distribution_policy"]
        if is_distribution_policy(arrangement.terms)
        else [
            {key: row[key] for key in keys}
            for row in arrangement.terms["rows"]
        ]
    )

    from .compensation_arrangement_scope_6707 import (
        SCOPE_KEY,
        scope_from_terms,
    )

    from .categorized_compensation_terms_6849 import (
        FORMAT_KEY,
    )

    if (
        FORMAT_KEY in arrangement.terms
        and SCOPE_KEY not in arrangement.terms
    ):
        raise ValidationError(
            "Categorized compensation scope is missing."
        )

    if SCOPE_KEY in arrangement.terms:
        scope = scope_from_terms(arrangement.terms)

        current_terms = normalize_scoped_arrangement_terms(
            actor,
            submitted_rows,
            scope=scope["scope"],
            project_id=scope["project_id"],
            terms_format=arrangement.terms.get(FORMAT_KEY),
            additional_categories=arrangement.terms.get(
                "additional_expense_categories", ()
            ),
        )
    else:
        current_terms = normalize_terms(
            actor, submitted_rows
        )

    from .hybrid_exception_approval_8105 import (
        HYBRID_KEY, validate_hybrid_binding,
    )

    if HYBRID_KEY in arrangement.terms:

        if actor.role != "CEO" or arrangement.preparer_role != "COMPTROLLER":
            raise ValidationError(
                "Independent CEO approval required for individual exceptions."
            )

        verified_binding = validate_hybrid_binding(
            actor=actor,
            effective_date=arrangement.effective_date,
            terms=current_terms,
            binding=arrangement.terms[HYBRID_KEY],
        )

        current_terms = {
            **current_terms,
            HYBRID_KEY: verified_binding,
        }

    if revision is not None:
        current_terms = {
            **current_terms,
            REVISION_KEY: revision,
        }

    if current_terms != arrangement.terms:
        raise ValidationError(
            "Recipient identity or compensation terms changed. "
            "Prepare a new arrangement."
        )

    protect_retained_compensation(
        arrangement.effective_date,
        arrangement.terms,
    )

    approval = ProjectCompensationArrangementApproval(
        arrangement=arrangement,
        approved_by=actor,
        reviewer_role=actor.role,
        approved_at=timezone.now(),
        approved_terms_digest=arrangement.terms_digest,
        development_only=True,
    )

    approval.evidence_digest = canonical_hash(
        approval_payload(arrangement, approval)
    )

    approval.save(force_insert=True)

    audit(
        actor,
        "compensation.fictional_arrangement_approved",
        arrangement.pk,
        {
            "approval_id": str(approval.pk),
            "terms_digest": arrangement.terms_digest,
            "evidence_digest": approval.evidence_digest,
            "development_only": True,
        },
    )

    return serialize_arrangement(arrangement)


def list_arrangements(actor):
    require_management(actor)

    return [
        serialize_arrangement(arrangement)
        for arrangement in
        ProjectCompensationArrangement.objects.order_by(
            "-effective_date", "-version"
        )
        if not is_distribution_policy(arrangement.terms)
    ]


def select_arrangement(
    actor,
    *,
    effective_on,
    known_at,
    project_id=None,
):
    """Resolve independently approved compensation terms.

    Existing callers retain standard arrangement selection.
    Project-aware callers may select an applicable approved
    exception without affecting unrelated projects.
    """

    require_management(actor)
    validate_effective_date(effective_on)

    if (
        not isinstance(known_at, datetime)
        or known_at.tzinfo is None
        or known_at.utcoffset() is None
    ):
        raise ValidationError(
            "Timezone-aware approval cutoff required."
        )

    from .compensation_arrangement_scope_6707 import (
        PROJECT_SPECIFIC,
        project_identity,
        scope_from_terms,
        select_applicable_arrangement,
    )

    selected_project = (
        project_identity(project_id)
        if project_id is not None
        else None
    )

    if selected_project is not None:
        from .shared_project_eligibility_6703 import (
            resolve_approved_project,
        )

        resolve_approved_project(selected_project)

    candidates = list(
        ProjectCompensationArrangement.objects.filter(
            effective_date__lte=effective_on,
            independent_approval__approved_at__lte=known_at,
        ).order_by("-effective_date", "-version")
    )

    applicable = []

    from .standard_compensation_tables_8103 import is_standard_table

    for arrangement in candidates:

        # A complete standard directory is not itself a project
        # arrangement. The hybrid project resolver will consume it.
        if (
            is_standard_table(arrangement.terms)
            or is_distribution_policy(arrangement.terms)
        ):
            continue

        scope = scope_from_terms(arrangement.terms)

        if (
            scope["scope"] == PROJECT_SPECIFIC
            and scope["project_id"] != selected_project
        ):
            continue

        applicable.append(arrangement)

    if selected_project is None:
        # Preserve the original standard selection contract.
        if not applicable:
            return None

        latest = applicable[0]

        matching = [
            arrangement
            for arrangement in applicable
            if arrangement.effective_date == latest.effective_date
        ]

        if len(matching) != 1:
            raise ValidationError(
                "Ambiguous effective compensation arrangements."
            )

        return serialize_arrangement(latest)

    # Verify retained arrangement and approval evidence using
    # the existing serializer before applying precedence.
    verified = [
        serialize_arrangement(arrangement)
        for arrangement in applicable
    ]

    return select_applicable_arrangement(
        verified,
        project_id=selected_project,
        effective_on=effective_on,
        known_at=known_at,
    )
