"""Common project eligibility presentation for individual and weekly payroll."""

COMPLETE = "COMPLETE"
PENDING = "PENDING"
REVIEW = "REVIEW_REQUIRED"

STAGES = (
    ("msr", "MSR approved", "Sales Manager / Comptroller"),
    ("scope_of_work", "Scope of Work signed", "Sales Associate"),
    ("contract", "Contract signed", "Sales Associate"),
    ("completion_certificate", "Completion Certificate signed", "Installation Manager"),
    ("bank_payment", "Customer funds verified in bank", "Comptroller / CEO"),
    ("receipt", "Final Receipt generated", "Installation Manager / Comptroller"),
    ("accounting", "Project accounting complete", "Comptroller / CEO"),
)


def assemble_status(
    *,
    project_code,
    msr_approved,
    commercial,
    completion,
    accounting,
    project_hold=False,
):
    """Present previously established facts without revalidating them."""

    statuses = {
        "msr": COMPLETE if msr_approved else PENDING,
        "scope_of_work": commercial.get("scope_of_work", PENDING),
        "contract": commercial.get("contract", PENDING),
        "completion_certificate": (
            COMPLETE if completion.get("installation_complete")
            else REVIEW if completion.get("review_required")
            else PENDING
        ),
        "bank_payment": completion.get("bank_payment_status", PENDING),
        "receipt": (
            COMPLETE if completion.get("final_receipt_retained")
            else REVIEW if completion.get("receipt_requires_review")
            else PENDING
        ),
        "accounting": accounting.get("status", PENDING),
    }

    details = {
        "msr": "Awaiting independent MSR approval.",
        "scope_of_work": "Awaiting the required Scope of Work signatures.",
        "contract": "Awaiting the required Contract signature.",
        "completion_certificate": "Awaiting the verified Completion Certificate.",
        "bank_payment": completion.get(
            "bank_payment_detail",
            "Awaiting independently verified customer funds.",
        ),
        "receipt": "Awaiting the retained Final Receipt.",
        "accounting": accounting.get(
            "detail", "Awaiting approved customer and expense accounting."
        ),
    }

    items = []

    for key, label, responsibility in STAGES:
        status = statuses[key]

        if status not in (COMPLETE, PENDING, REVIEW):
            status = REVIEW

        detail = details[key]

        if status == COMPLETE:
            detail = "Complete."
        elif status == REVIEW:
            detail = "Retained evidence requires reconciliation."

        if key == "accounting":
            responsibility = (
                accounting.get("next_responsibility") or responsibility
            )

        items.append({
            "key": key,
            "label": label,
            "status": status,
            "detail": detail,
            "responsibility": (
                None if status == COMPLETE else responsibility
            ),
        })

    outstanding = [
        item for item in items if item["status"] != COMPLETE
    ]

    eligible = not outstanding and not project_hold

    if project_hold:
        comment = "Project requires management review before new payroll."
        next_responsibility = "Comptroller"
    elif eligible:
        comment = "All seven project requirements complete. Eligible for payroll review."
        next_responsibility = "Comptroller"
    else:
        first = outstanding[0]
        comment = (
            f"{len(outstanding)} of 7 requirements outstanding. "
            + first["detail"]
        )
        next_responsibility = first["responsibility"]

    return {
        "project_code": project_code,
        "items": items,
        "completed_count": 7 - len(outstanding),
        "total_requirements": 7,
        "eligible": eligible,
        "comment": comment,
        "next_responsibility": next_responsibility,
    }
