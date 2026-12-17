# VERIDIAN - Reusable Code Register

Status: Proposed eighth Development Context document.

## Governing rule

Locate and inspect the existing implementation before
writing a replacement.

This register identifies authoritative source locations
and previously established contracts.

A path or historical step number does not prove that
the current implementation has remained unchanged.

Confirm current source, signatures, imports, API routes,
authorization and acceptance evidence.

## Commercial document preparation

backend/core/documents.py

render_pdf(kind, record, prepared_at, sandbox_review=None,
release_context=None, signing_test=False,
pre_sign_commercial_review=None)

Returns:
content, values, template_hash.

Commercial pre-sign context leaves provider-managed
printed names blank and native signatures unsigned.

backend/core/commercial_presign_5588.py

prepare(actor, plan_id)

Uses the existing approved SigningPlan and shared renderer.

validate(package, check_current=True)

Validates package integrity and currentness when required.

backend/core/executive_commercial_review_6332.py

Existing independent commercial review and readiness
requirements.

backend/core/signing.py

Existing signer review and measured document placement
contracts. Inspect exact current functions before changes.

## Shared reporting

backend/core/shared_financial_reporting_api_6993.py

API:
GET /api/shared-financial-reporting/<report_kind>/

frontend/src/SharedExecutiveFinancialSummary6999.tsx
frontend/src/SharedCorporateFinancialStatements7001.tsx
frontend/src/SharedProjectProfitability7002.tsx
frontend/src/SharedCashForecasts7003.tsx
frontend/src/SharedFinancingCenter7004.tsx

Reuse existing shared report calculations.

## Employee Payroll

backend/core/employee_payroll_history_api_7047.py
backend/core/integrated_payroll_history_6868.py
backend/core/employee_reporting_relationships_6870.py

API:
GET /api/employee-payroll/history/

Date query parameters:
start_date
end_date

frontend/src/EmployeePayroll7048.tsx
frontend/src/ExecutivePayrollHistory7076.tsx
frontend/src/payrollPresentation7093.ts

Previously accepted positive disclosure fixture:
STEP 7088A.

Previously accepted workspace rendering:
STEP 7126.

Use actual reporting relationship services and retained
employee identity bindings.

Do not invent account assignments.

## Customer payments

backend/core/payment_services.py
backend/core/customer_payment_bank_confirmation_services.py
backend/core/payment_discrepancy_resolution_7156.py
backend/core/customer_payment_api_4714.py
backend/core/customer_payment_actions_6311.py

Existing recording, verification, bank confirmation and
duplicate payment resolution.

Inspect current signatures and database guards before
introducing another payment writer.

Accepted discrepancy correction:
STEP 7171B.

## Deposit exceptions

backend/core/shared_deposit_exception_api_7140.py
backend/core/shared_deposit_exception_inventory_7137.py
frontend/src/SharedDepositExceptions7143.tsx

API:
/api/shared-deposit-exceptions/

Accepted independent management decisions:
STEP 7168C.

## Temporary Installation Manager coverage

backend/core/installation_manager_coverage_6441.py
backend/core/installation_manager_coverage_admin_6442.py
backend/core/temporary_duty_services.py
backend/core/operational_visibility.py

Dedicated coverage scope must remain separate from
general delegation.

Read-only assignment directory:

GET /api/installation-manager-coverage-assignments/

frontend/src/ExecutiveInstallationOversight7118.tsx

Accepted dedicated scope and security:
STEP 7179.

Accepted actual browser exercise:
STEP 7189D.

## Technician workflow

backend/core/technician_jobs_6475.py
backend/core/fictional_technician_work_6476.py
backend/core/fictional_manager_inspection_api_6490.py

frontend/src/TechnicianHome5966.tsx
frontend/src/TechnicianJobs6475.tsx
frontend/src/FictionalTechnicianWork6477.tsx

Accepted actual Technician browser work submission:
STEP 7196C.

The Home Payroll card includes its descriptive text.
Do not assume an accessible button name of only Payroll.

Wait for authenticated Home rendering before locating
the correct visible workspace card.

## Dashboard and employee navigation

backend/core/dashboard_api.py
backend/core/dashboard_services.py
backend/core/dashboard_attention.py
backend/core/shared_dashboard_lifecycle_7098.py

frontend/src/main.tsx
frontend/src/ProjectStatusDashboard.tsx
frontend/src/DevelopmentLifecycleReview7099.tsx
frontend/src/responsibilitySourceChecks7115.ts
frontend/src/salesProjectInventory7119.ts

Do not recreate role-specific navigation without
inspecting the existing shared implementation.

## Database migrations

9999_employee_reporting_relationship_6870.py
10000_bank_confirmation_authority_7171.py
10001_dedicated_coverage_identity_7175.py

These migrations have development acceptance evidence.
Production PostgreSQL migration verification remains
outstanding.

## Audit and outbox

Inspect actual current models.

Previously recovered audit event fingerprint field:
digest.

Previously recovered outbox relationship:
Outbox.objects.get(event=event).

Do not invent alternate audit property names.

## Reusable acceptance approach

Recover the existing accepted checkpoint.
Restore approved fictional business records to memory.
Preserve database, source and Git fingerprints.
Use the original authenticated employee identities.
Exercise only the required application path.
Retain actual evidence.
Verify rollback and cleanup.

The extensive existing acceptance suite must not be
reconstructed solely because a new conversation begins.

Recovery scripts and evidence may contain sensitive
runtime material. Keep them outside Git unless separately
reviewed and explicitly approved.

## Maintenance requirement

Add exact function signatures, required parameters,
return shapes, related models and accepted evidence
references when a reusable contract is changed.

Where this register lacks an exact signature, inspect
the current authoritative source before implementation.


<!-- STEP 1907P-7249 CONTEXT UPDATE -->

## BATCH 4F VERIFIED REUSABLE PRESENTATION CONTRACTS

Updated: December 6, 2026.

This document is an established Development Context
reference, not merely a proposed document.

### Installation Manager presentation

frontend/src/InstallationManagerHome5968.tsx
frontend/src/InstallationManagerWorkQueue6477.tsx
frontend/src/InstallationManagerSchedulingQueue6815.tsx
frontend/src/main.tsx

Reuse existing task navigation and inspection routing.

Relevant contracts include:

Home onInspect(projectId).
Work queue inspectionOnly and initialProjectId.

Inspect exact current signatures before modification.

Accepted representative evidence:
STEP 7230 and STEP 7243.

### Sales presentation

frontend/src/SalesWorkspace5690.tsx
frontend/src/SalesManagerHome5964.tsx
frontend/src/style.css

Sales awaiting review expands an inline section.
Do not assume that all destination cards disappear.

Wait for actual loaded project results.

Accepted evidence:
STEP 7233 and STEP 7243.

### Executive presentation

frontend/src/ManagementActionRequired6307.tsx
frontend/src/FinancialManagementHome6113.tsx

Preserve management action source checks.

The established fictional executive readiness evidence
included nine of nine connected management action
sources fully checked.

Accepted evidence:
STEP 7236A and STEP 7236B.

### Responsive presentation

frontend/src/style.css

Shared smartphone refinements:
STEP 7239.

Radio-label wrapping correction:
STEP 7242.

Verified representative presentation:
STEP 7243.

Preserve native labels and touch behavior.

### Shared financial presentation

frontend/src/SharedExecutiveFinancialSummary6999.css
frontend/src/SharedCorporateFinancialStatements7001.tsx
frontend/src/SharedCashForecasts7003.tsx
frontend/src/SharedProjectProfitability7002.tsx

Financial statement navigation:

Corporate Financial Reports
Financial Statements
Period start
Period end
View financial statements

Project profitability navigation:

Project Profitability
Select project for financial results
View project financial results

Cash forecasts are available through the executive
Home management reporting area.

Established reporting evidence:
STEP 7246E and STEP 7246F.

Reuse the existing read-only shared financial API.
Preserve all accounting calculations and restrictions.

### Proven protected browser evidence

Relevant local recovery checkpoints:

STEP 7240:
Shared smartphone browser harness.

STEP 7243:
Focused smartphone browser verification.

STEP 7246D:
Restored proven financial browser navigation.

STEP 7246E:
Executed financial presentation and comparison exercise.
Verified checkpoint manifest cache retained locally.

STEP 7246F:
Financial presentation evidence consolidation.

STEP 7247:
Batch 4F acceptance inventory.

Recover these existing local resources when available.
Inspect exact scripts before reuse.

Runtime recovery files and temporary employee sessions
are not authorized Git milestone content.

Reuse accepted business data in disposable memory.
Do not regenerate accepted accounting history merely
to perform presentation verification.


<!-- 1907P-7348A CONTEXT CHECKPOINT -->

## December 10, 2026 — Native signing reuse

frontend/src/NativeSignaturePad7339.tsx
    Reusable handwritten pointer-based capture.

frontend/src/NativeDocumentSigning7336.tsx
    Individual document review and sequential signing.

frontend/src/NativeDocumentSigning7346.css
    Document identification and review presentation.

backend/core/native_signed_pdf_7345.py
    Signature validation and PDF rendering.

backend/design_only/native_signing_demo_7347/
    Preserved isolated smartphone-to-PDF development harness.
    Integration acceptance outstanding.

Reuse existing native signature models and migrations.
Reuse existing email preparation, SES submission,
email lifecycle, and authorization services.
Do not recreate accepted focused tests unnecessarily.


## Native signing reusable components - December 10, 2026

Reuse the accepted sources rather than reconstructing them:

- native_signed_pdf_7345.py
- native_document_placement_7359.py
- native_static_placement_7363.py
- native_signing_storage_7365.py
- native_signing_lifecycle_7368.py
- native_retained_session_7371.py
- native_commercial_authorization_7374.py
- native_commercial_package_7376.py
- native_customer_authority_7379.py
- native_commercial_session_7382.py
- native_commercial_documents_7385.py
- native_commercial_signing_api_7392.py
- native_commercial_discovery_7395.py
- native_commercial_completion_7408.py
- NativeSignaturePad7339.tsx
- NativeCommercialSigning7396.tsx

Existing installation integration sources:

- installation_eligibility.py
- installation_readiness.py
- installation_manager_handoff_6439.py
- installation_manager_scope_6440.py
- installation_operational_authority_6445.py
- installation_manager_scheduling_queue_6815.py
- maryland_cancellation_calendar_5983.py
- maryland_installation_date_5987.py

Reuse established acceptance exercises from STEPS 6818, 6726,
7061, 7408A and 7409 as applicable.

The protected memory database launcher remains:
recovery/proven-database-initialization-7357-20261210-115321/
protected_database_launcher_7356G.py


---

## Development checkpoint 1907P-7459 - 2026-12-10

### Checkpoint continuity

Native commercial handoff and installation readiness development is accepted through STEP 7458.

Preserve existing document history and instructions. Continue the established business process without rebuilding accepted components.

Current next priority: authenticated cancellation evidence and protected installation scheduling.

Production deployment and actual customer transactions remain unauthorized.

## 2026-12-11 - Reusable commercial development infrastructure

Reuse:

- STEP 7477 reusable protected source checkpoint and guard.
- STEP 7357 protected database initialization launcher.
- STEP 7469IJ populated fictional customer fixture.
- STEP 7471 independent commercial package approval fixture.
- STEP 7479B corrected integrated signing acceptance.
- STEP 7481 commercial completion verifier.
- STEP 7482 existing shared email preparation, lifecycle,
  submission simulation and immutable attempt authority.
- STEP 7483A authenticated private document API.
- STEP 7484 HTTP signing acceptance fixture.
- STEP 7486 protected same-thread browser runtime.
- NativeSignaturePad7339 and accepted presentation styles.

Do not reconstruct these functions or fixtures unnecessarily.
Recovery scripts remain local and excluded from the Git milestone.
The accepted application services are included in the milestone.



## 2026-12-17 - Weekly Payroll and Automatic Settlement

Reuse the accepted weekly payroll processing, eligibility, readiness,
workspace and payment services before creating new payroll workflows.

Automatic payroll settlement service:
backend/core/automatic_payroll_settlement_8233.py

Corporate reporting calendar:
backend/core/shared_financial_reporting_api_6993.py

Reuse existing protected database launchers, ledger validation,
independent approval controls and retained source evidence.
