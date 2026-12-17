# VERIDIAN - Architecture Reference

## Application structure

Backend: Python and Django.
Frontend: React, TypeScript and Vite.

The application uses shared backend services with
role-specific employee workspaces.

Important source locations:

backend/core/
backend/config/urls.py
frontend/src/
backend/core/migrations/
backend/core/pdf_templates/

The URL configuration establishes the current API routes.
Frontend main.tsx integrates employee navigation and
workspace components.

Inspect actual imports and runtime routes before changing
an existing business operation.

## Business integration layers

1. Customer and project identity.
2. Approved MSR and commercial review.
3. Commercial document preparation and signing.
4. Installation Manager assignment and coverage.
5. Scheduling and payment readiness.
6. Technician work and manager inspection.
7. Completion certificates.
8. Receipt preparation and delivery.
9. Expense and compensation obligations.
10. Payroll and vendor settlement.
11. Corporate accounting and reporting.

Each layer consumes verified evidence from preceding
business activities.

## Shared reporting

The shared financial reporting API consolidates established
read-only reporting services.

Shared reporting includes executive financial summary,
corporate financial statements, project profitability,
cash forecasts and bank/SBA financing information.

Do not create separate arithmetic implementations for each
employee workspace.

## Payroll

Employee Payroll presentation uses the shared history API.

Manager visibility depends on established employee
relationships and retained employee/account bindings.

Historical unbound recipient records remain executive-only.

## Document architecture

Approved immutable MSR snapshots provide commercial values.

Existing approved PDF templates provide document layout.

Commercial pre-sign preparation invokes the shared renderer
with the commercial review context.

Provider-managed names, signatures and signing dates must
not be duplicated in the unsigned commercial preparation.

The prepared document fingerprint must remain bound to the
authorized signing transaction.

Actual provider results and retained signed documents
require independent evidence and review.

Never replace historical signed documents with regenerated
copies.

## Audit and accounting architecture

Business operations preserve durable audit events and
relevant outbox evidence.

Accounting uses established shared journal and obligation
services.

Protected fictional transactions do not authorize real
financial settlement.

## Development environment

Windows local development.

Django and Vite development services use localhost.
Isolated protected browser runtime has used port 8010.

Acceptance exercises may restore existing fictional
business records into disposable SQLite memory.

Persistent development records must remain unchanged
during isolated acceptance.

## Production target

Ubuntu 24.04.
Nginx.
Django application service.
Self-managed PostgreSQL.

Single-server initial deployment.
Production configuration, security, migrations, backup
and recovery are Batch 6 obligations.

Existing infrastructure and recovery documents remain
available under docs/.

Where older architecture documents conflict with a later
approved decision, reconcile the conflict explicitly.


<!-- STEP 1907P-7249 CONTEXT UPDATE -->

## BATCH 4F PRESENTATION ARCHITECTURE

Verified through STEP 1907P-7246F.
Owner-approved December 6, 2026.

Maintain one shared application and existing backend
authorization boundaries for PC and smartphone users.

The primary device preference affects presentation,
not business authority or employee responsibilities.

Shared employee presentation uses frontend/src/style.css
with scoped responsive rules.

The smartphone refinements use a maximum-width
600-pixel presentation boundary.

Installation Manager Home provides task-specific
navigation to operational workspaces.

Secondary responsibility information may remain
collapsed until requested.

Shared financial presentation uses:

frontend/src/SharedExecutiveFinancialSummary6999.css
frontend/src/SharedCorporateFinancialStatements7001.tsx
frontend/src/SharedCashForecasts7003.tsx
frontend/src/SharedProjectProfitability7002.tsx

Financial arithmetic remains in the established shared
financial reporting services.

Do not introduce new calculation implementations for
presentation formatting.

Six report views were verified using the existing
CEO reporting workspace.

The accepted financial statement response matched
previously accepted evidence exactly.

Project 107 profitability values also matched.

Cash forecasts retain explicit missing-information
warnings and distinguish recorded cash from an actual
verified bank balance.

The protected reporting runtime may deliberately block
operational expense requests outside the approved
reporting exercise.

This is not authority to change application permissions.

Associated expense workspace functional acceptance and
executive role-specific final acceptance remain outstanding.


## Native commercial signing architecture - December 10, 2026

Accepted development components:

- NativeSigningSession and immutable signing stage records.
- NativeSignatureEvidence and NativeSignedDocument retention.
- Current approved MSR and customer authority binding.
- Independently approved native commercial release package.
- Server-controlled signature placement and signed PDF assembly.
- Authenticated Sales Associate signing inventory and transaction API.
- Sales Associate native commercial signing workspace.
- Read-only commercial completion verification.
- Shared installation signature timestamp reader.

The existing installation readiness assessment recognizes verified
native commercial evidence while retaining independent cancellation,
waiting-period and payment requirements.

The existing historical signature trust boundary is preserved.
Legacy commercial signature assertions remain fail-closed.

Production PostgreSQL storage, historical retrieval after correction
or reassignment, signing abandonment and revocation, final legal
document design and full operational integration remain outstanding.


---

## Development checkpoint 1907P-7459 - 2026-12-10

### Native handoff and readiness architecture

- Native commercial completion verification supplies the shared signature evidence reader.
- Native installation handoff service binds assignment to the verified commercial package.
- Installation Manager scope resolves the current verified assignment.
- Existing ProjectEvidence and audit architecture retain native cancellation attestations.
- Existing Maryland cancellation calendar and installation waiting-period services remain the calculation sources.
- Readiness and scheduling use a shared protected cancellation evidence reader.
- Provisional dates remain separate from established scheduling dates.
- Existing readiness workspace receives assigned project navigation.
- No new database tables or migrations were required for this batch.

## 2026-12-11 - Approved commercial architecture

New commercial services are separated from historical signing services.

Approved master policy and document population:
- approved_document_policy_7469.py
- approved_commercial_projection_7469.py
- approved_commercial_source_7469.py
- approved_commercial_bundle_7469.py
- approved_commercial_retention_7469.py
- approved_pdf_population_7469.py
- approved_sow_population_7469.py
- approved_invoice_population_7469.py

Approval and signature services:
- approved_commercial_package_7471.py
- approved_signing_lifecycle_7472.py
- approved_pdf_renderer_7474.py
- approved-placement-register-7474.json
- approved_signature_placement_7475.py
- approved_signing_storage_7478.py
- approved_commercial_signing_7479.py

Completion and distribution:
- approved_commercial_completion_7481.py
- approved_commercial_distribution_7482.py
- approved_commercial_api_7483.py

Permanent development API routing installed in STEP 7484.
NativeCommercialSigning7396.tsx updated in STEP 7485.
Existing NativeSignaturePad7339 component reused.

Migration 10008 supports both approved signing sequences and preserves
SQLite immutability triggers. Migration remains restricted to isolated
acceptance. PostgreSQL production migration requires separate review.

The new signing package uses NATIVE_COMMERCIAL_V2 classification.
Historical readers must be reconciled before downstream activation.



## 2026-12-16 - Shared Standard Expense architecture

Authoritative Standard Expense modules:

- standard_expense_distribution_8119.py
- standard_expense_policy_8120.py
- standard_expense_positions_8121.py
- shared_financial_distribution_8122.py
- approved_financial_distribution_8124.py
- standard_expense_policy_tables_8125.py
- standard_expense_workspace_api_8126.py
- project_financial_workspace_api_8127.py
- approved_distribution_reporting_8128.py
- standard_expense_ledger_8129.py
- customer_ledger_workspace_8130.py
- standard_expense_payroll_8131.py
- standard_payroll_settlement_8132.py
- standard_vendor_settlement_8133.py
- standard_supplier_settlement_8134.py
- weekly_overhead_8135.py
- project_expense_reconciliation_8136.py
- own_standard_payroll_8137.py

The existing shared policy and calculation engine generates both
executive tables. The complete table package is fingerprinted and
included in the approved policy terms.

Frontend policy presentation is implemented in
StandardExpenseWorkspace8126.tsx and is shared by the CEO and
Comptroller workspaces.

Approved project distributions are retained as authoritative evidence.
Reporting, accrual, payroll and settlement services consume retained
approved amounts without repeating the underlying distribution formula.

Personal payroll is bound to the authenticated employee's retained
identity. Caller-supplied recipient selection is not authorized.

Historical financial evidence remains separate from the new
Standard Expense processing path.

Preserve the architecture principle:
Find once, verify once, reuse verified evidence within its proper scope.


## Payroll source and evidence architecture

New Standard Expense payroll uses retained distribution and expense journal approval fingerprints directly; no synthetic gross approval is generated. Preserve historical gross-approval workflows. Original net submissions, CEO returns, revisions and independent approvals remain immutable retained evidence. Payment plans retain approved dates, methods and generated references. Actual transaction and bank-confirmation evidence remain separate. Settlement accounting clears compensation liabilities without recognizing expenses twice.


## 2026-12-17 - Weekly Payroll and Automatic Settlement

Weekly payroll uses consolidated batch records and immutable event
history, with source fingerprints and independent role controls.

Automatic settlement reuses existing ledger validation and retained
bank evidence. Historical accounting approval fingerprints are
preserved. Settlement does not duplicate compensation expense.

Payroll and corporate statements use server reporting dates.
Controlled acceptance dates apply only inside isolated test processes.
Unavailable historical project analysis is excluded from the workspace.
