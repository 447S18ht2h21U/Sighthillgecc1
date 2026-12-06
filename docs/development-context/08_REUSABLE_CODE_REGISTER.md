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
