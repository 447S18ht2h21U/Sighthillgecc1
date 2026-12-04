"""Shared executive financing review package.

Reuses approved-ledger financial statements and source-bound
cash forecasts. Preserves all existing financing requirements.

Internal fictional review only. No lender certification,
financial posting, loan application or external transmission.
"""
from datetime import date
from django.db import transaction
from rest_framework.exceptions import ValidationError
from .documents import canonical_hash
from .vendor_obligations_6220 import require_actor
from .integrated_accounting_source_6900 import verify_digest
from .bank_financing_package_6246 import REQUIREMENTS
from .approved_ledger_cash_flow_6926 import approved_financial_statements
from .executive_financial_summary_6927 import statement_summary
from .shared_cash_sources_6962 import shared_executive_cash_forecasts
from .integrated_advance_transactions_6921 import isolated_transaction_required
from .verified_pdf_extraction_6300 import pdf_extraction_scope
VERSION = 'SHARED_EXECUTIVE_FINANCING_6964'

def require(condition, message):
    if not condition:
        raise ValidationError(message)

def financing_projection(*, existing_package, statements, forecasts):
    verify_digest(statements, 'report_digest')
    verify_digest(forecasts, 'combined_forecast_digest')
    require(existing_package['development_only'] is True and existing_package['financial_posting_authorized'] is False and (existing_package['operational_posting_enabled'] is False) and (existing_package['lender_ready'] is False) and (statements['development_only'] is True) and (statements['financial_posting_authorized'] is False) and (forecasts['development_only'] is True) and (forecasts['financial_posting_authorized'] is False) and (forecasts['lender_submission_authorized'] is False) and (forecasts['actual_bank_balance'] is None) and (forecasts['actual_cash_forecast_established'] is False), 'Protected internal financing evidence required.')
    require(statements['three_statements_reconciled'] is True, 'Reconciled approved-ledger statements required.')
    source = forecasts['source_inventory']
    verify_digest(source, 'source_inventory_digest')
    require(source['source_coverage_complete'] is False and source['actual_bank_balance'] is None and (source['assumed_opening_cash'] is None) and (source['financial_posting_authorized'] is False), 'Unestablished financing assumptions must remain unidentified.')
    weekly = forecasts['weekly_forecast']
    monthly = forecasts['monthly_forecast']
    for forecast, horizon, count in ((weekly, '13_WEEK', 13), (monthly, '12_MONTH', 12)):
        verify_digest(forecast, 'forecast_digest')
        require(forecast['horizon'] == horizon and forecast['period_count'] == count and (forecast['as_of'] == source['as_of']) and (forecast['source_inventory_digest'] == source['source_inventory_digest']) and (forecast['actual_bank_balance'] is None) and (forecast['actual_cash_forecast_established'] is False) and (forecast['projected_closing_cash'] is None) and (forecast['potential_period_end_funding_shortfall'] is None) and (forecast['forecast_complete'] is False) and (forecast['financial_posting_authorized'] is False) and (forecast['lender_submission_authorized'] is False), 'Financing forecast evidence differs.')
    requirements = [{'code': code, 'title': title, 'required_action': action, 'status': 'NOT_ESTABLISHED', 'amount': None, 'actual_evidence_established': False} for code, title, action in REQUIREMENTS]
    require(bool(requirements) and len(requirements) == len({row['code'] for row in requirements}), 'Original financing requirements must be preserved.')
    executive = statement_summary(statements)
    sections = [{'title': 'Executive Summary', 'status': 'INTERNAL_FICTIONAL_REVIEW', 'data': executive}, {'title': 'Approved-Ledger Financial Statements', 'status': 'FICTIONAL_STATEMENTS_RECONCILED', 'data': statements}, {'title': '13-Week Cash Forecast', 'status': 'INCOMPLETE_SUPPORTED_SUBTOTALS', 'data': weekly}, {'title': '12-Month Cash Forecast', 'status': 'INCOMPLETE_SUPPORTED_SUBTOTALS', 'data': monthly}, {'title': 'Vendor and Compensation Cash Requirements', 'status': 'PARTIAL_SOURCE_COVERAGE', 'data': {'vendor_source_summary': source['vendor_source_summary'], 'compensation_source_summary': source['compensation_source_summary'], 'earned_compensation_source_connected': source['earned_compensation_source_connected'], 'complete_receivable_source_connected': source['complete_receivable_source_connected'], 'complete_corporate_cash_source_connected': source['complete_corporate_cash_source_connected'], 'unresolved_requirements': source['unresolved_requirements']}}, {'title': 'Existing Financing Review Package', 'status': 'INTERNAL_REVIEW_ONLY', 'data': existing_package}, {'title': 'Outstanding Financing Requirements', 'status': 'REQUIRES_MANAGEMENT_RECONCILIATION', 'data': requirements}]
    result = {'policy_version': VERSION, 'report_scope': 'INTERNAL_FICTIONAL_FINANCING_REVIEW', 'sections': sections, 'section_count': len(sections), 'financing_requirements': requirements, 'financing_requirement_count': len(requirements), 'outstanding_financing_requirement_count': len(requirements), 'approved_financial_statement_digest': statements['report_digest'], 'combined_cash_forecast_digest': forecasts['combined_forecast_digest'], 'original_financing_package_digest': canonical_hash(existing_package), 'forecast_as_of': source['as_of'], 'actual_bank_balance': None, 'actual_working_capital': None, 'actual_current_ratio': None, 'actual_debt_service_coverage_ratio': None, 'verified_business_debt': None, 'proposed_loan_amount': None, 'projected_debt_service': None, 'actual_financing_requirement': None, 'actual_financial_statements_established': False, 'actual_cash_forecast_established': False, 'accounting_policy_approved': False, 'opening_balances_established': False, 'bank_reconciliation_established': False, 'management_review_required': True, 'routine_arithmetic_approval_required': False, 'lender_ready': False, 'lender_submission_authorized': False, 'loan_application_authorized': False, 'external_financial_transmission_authorized': False, 'financial_posting_authorized': False, 'payment_release_authorized': False, 'operational_posting_enabled': False, 'development_only': True, 'read_only': True}
    result['financing_review_digest'] = canonical_hash(result)
    return result

def approved_financing_source(*, statements):
    verify_digest(statements, 'report_digest')
    require(statements['three_statements_reconciled'] is True and statements['approved_general_ledger_report'] is True and (statements['development_only'] is True) and (statements['read_only'] is True) and (statements['financial_posting_authorized'] is False) and (statements['actual_financial_statement_established'] is False) and (statements['accounting_policy_approved'] is False) and (statements['lender_ready'] is False), 'Reconciled fictional corporate statements required.')
    summary = statement_summary(statements)
    require(summary['financial_statement_digest'] == statements['report_digest'] and summary['operational_posting_enabled'] is False and (summary['actual_bank_balance_established'] is False) and (summary['company_wide_coverage_complete'] is False), 'Protected executive financial analysis required.')
    requirements = [{'code': code, 'title': title, 'required_action': action, 'status': 'NOT_ESTABLISHED', 'amount': None, 'actual_evidence_established': False} for code, title, action in REQUIREMENTS]
    require(len(requirements) == 17 and len({row['code'] for row in requirements}) == 17, 'Original financing requirements must be preserved.')
    result = {'package_version': 'SHARED_APPROVED_LEDGER_FINANCING_6988', 'company_name': 'Green Energy Contracting Corporation', 'package_title': 'Bank & SBA Financing - Internal Review Package', 'report_scope': 'FICTIONAL_CORPORATE_FINANCING_REVIEW', 'package_status': 'INTERNAL_REVIEW_ONLY', 'package_notice': 'DEVELOPMENT ONLY - NOT FOR LENDER SUBMISSION', 'currency': 'USD', 'period_start': statements['period_start'], 'period_end': statements['period_end'], 'approved_financial_statement_digest': statements['report_digest'], 'financial_statements': statements, 'executive_summary': summary, 'outstanding_requirements': requirements, 'outstanding_requirement_count': len(requirements), 'approved_period_journal_count': statements['cash_flow_statement']['approved_period_journal_count'], 'pending_period_journal_count': statements['cash_flow_statement']['unapproved_period_journal_count'], 'legacy_single_project_rehearsal_used': False, 'historical_coverage_complete': False, 'actual_opening_balances_established': False, 'actual_general_ledger_established': False, 'bank_reconciliation_established': False, 'actual_financial_statement_established': False, 'actual_financial_data_certified': False, 'accounting_policy_approved': False, 'actual_bank_balance': None, 'actual_working_capital': None, 'actual_current_ratio': None, 'actual_debt_service_coverage_ratio': None, 'verified_business_debt': None, 'proposed_loan_amount': None, 'projected_debt_service': None, 'actual_financing_ratios_established': False, 'loan_eligibility_established': False, 'management_package_approval_established': False, 'internal_review_available': True, 'lender_ready': False, 'lender_submission_authorized': False, 'loan_application_authorized': False, 'external_financial_transmission_authorized': False, 'financial_posting_authorized': False, 'payment_release_authorized': False, 'operational_posting_enabled': False, 'development_only': True, 'read_only': True}
    result['package_sha256'] = canonical_hash(result)
    return result

@pdf_extraction_scope
@transaction.atomic
def shared_executive_financing_package(*, actor, period_start, period_end):
    isolated_transaction_required()
    current = require_actor(actor)
    require(type(period_start) is date and type(period_end) is date and (period_start <= period_end), 'Valid financing reporting period required.')
    statements = approved_financial_statements(actor=current, period_start=period_start, period_end=period_end)
    existing = approved_financing_source(statements=statements)
    forecasts = shared_executive_cash_forecasts(actor=current)
    return financing_projection(existing_package=existing, statements=statements, forecasts=forecasts)
