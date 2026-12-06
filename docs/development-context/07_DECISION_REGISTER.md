# VERIDIAN - Decision Register

## Approved development decisions

Protected Batch Development remains mandatory.

Use complete numbered PowerShell commands.
Continue automatically after returned successful results.
Preserve recovery and Git approval gates.

Accelerated Protected Batch Development approved:
group related changes, reuse existing code, consolidate
browser work and use focused regression exercises.

Do not recreate the extensive existing test inventory
without a documented need.

Functionality first. Optional cosmetic polish follows.

## Approved deployment scope

2026-12-05:

Initial production deployment includes six roles:
CEO, Comptroller, Sales Manager, Sales Associate,
Installation Manager and Technician.

Accounts Payable Associate is deferred because GECC has
no employee assigned to that role.

Marketing and Database Administrator are also deferred.

Preserve Accounts Payable backend functionality.

## Approved architecture

Initial single-server production deployment.

Ubuntu 24.04, Nginx, Django and PostgreSQL.

RTO four hours.
RPO one hour.

High availability deferred until 2028 at the earliest.

## Approved workspace standards

Plain language, consistent Home navigation and clear
employee responsibility.

The Five Rules govern employee workspace organization.

Action Required, Awaiting Others and Completed remain
distinct responsibility states.

## Approved branding preference

2026-12-03:

Silver Steel #829DAA is preferred.

Earlier Silver Mist #D7E3E7 and Enhanced Silver Mist
#B8CCD4 were rejected.

Use stronger colors rather than pastel treatment.
Verify contrast and actual application presentation.

## Approved historical Payroll disposition

Historical compensation records without verified
employee account binding remain executive-only.

Do not fabricate employee bindings to expose old records.

## Development Context decision

Seven durable reference documents approved for creation
at the Batch 4 milestone.

Proposed eighth document:
08_REUSABLE_CODE_REGISTER.md.

Reason:
Reduce repeated source recovery, avoid technical contract
guessing and improve continuity across conversations.

Proposed location:
docs/development-context/

Maintain the documents alongside development milestones.

## Pending owner decisions

- Approval of corrected unsigned commercial document
  visual presentation.
- Approval of proposed supplemental acceptance deferrals.
- Inclusion of the eighth Development Context document.
- Explicit authorization of exact Git milestone files.

## Deferred work

Optional cosmetic polish.
Deferred employee roles.
High availability.
Production legal and commercial review.
Outstanding production-specific acceptance.

Do not treat a proposed or deferred decision as approved.
