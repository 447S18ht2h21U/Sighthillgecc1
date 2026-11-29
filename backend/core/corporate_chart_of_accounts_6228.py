"""Proposed GECC standardized corporate Chart of Accounts.

Versioned accounting classifications for future double-entry
general ledger integration and lender-recognizable statements.

This catalog does not create opening balances, journal entries,
recognized revenue, financial liabilities, or posting authority.
Account classifications require accounting policy review before
operational activation.
"""

from dataclasses import dataclass, asdict
from hashlib import sha256
import json


CATALOG_VERSION = "GECC-COA-2026-V1"

ACCOUNTING_POLICY_APPROVED = False

OPERATIONAL_POSTING_ENABLED = False

LENDER_READY = False


@dataclass(frozen=True)
class AccountDefinition:

    code: str
    name: str
    classification: str
    statement_group: str
    normal_balance: str
    control_account: bool = False
    contra_account: bool = False


# Account definitions:
# code, name, classification, statement group,
# normal balance, control account, contra account.

DEFINITIONS = (

    # ASSETS - CURRENT

    ("1010","Operating bank account",
     "ASSET","CURRENT_ASSETS","DEBIT",True,False),

    ("1020","Savings and reserve bank accounts",
     "ASSET","CURRENT_ASSETS","DEBIT",True,False),

    ("1030","Cash on hand",
     "ASSET","CURRENT_ASSETS","DEBIT",False,False),

    ("1050","Undeposited customer funds",
     "ASSET","CURRENT_ASSETS","DEBIT",True,False),

    ("1100","Accounts receivable - trade",
     "ASSET","CURRENT_ASSETS","DEBIT",True,False),

    ("1110","Allowance for doubtful accounts",
     "ASSET","CURRENT_ASSETS","CREDIT",True,True),

    ("1200","Equipment inventory",
     "ASSET","CURRENT_ASSETS","DEBIT",True,False),

    ("1210","Materials inventory",
     "ASSET","CURRENT_ASSETS","DEBIT",True,False),

    ("1250","Project work in progress",
     "ASSET","CURRENT_ASSETS","DEBIT",True,False),

    ("1300","Prepaid insurance",
     "ASSET","CURRENT_ASSETS","DEBIT",False,False),

    ("1310","Other prepaid expenses",
     "ASSET","CURRENT_ASSETS","DEBIT",False,False),

    ("1350","Vendor deposits and advances",
     "ASSET","CURRENT_ASSETS","DEBIT",True,False),

    ("1390","Other current assets",
     "ASSET","CURRENT_ASSETS","DEBIT",False,False),

    # ASSETS - NONCURRENT

    ("1500","Vehicles",
     "ASSET","PROPERTY_AND_EQUIPMENT","DEBIT",True,False),

    ("1510","Tools and installation equipment",
     "ASSET","PROPERTY_AND_EQUIPMENT","DEBIT",True,False),

    ("1520","Office furniture and equipment",
     "ASSET","PROPERTY_AND_EQUIPMENT","DEBIT",True,False),

    ("1530","Computers and technology equipment",
     "ASSET","PROPERTY_AND_EQUIPMENT","DEBIT",True,False),

    ("1590","Accumulated depreciation",
     "ASSET","PROPERTY_AND_EQUIPMENT","CREDIT",True,True),

    ("1700","Long-term deposits",
     "ASSET","OTHER_NONCURRENT_ASSETS","DEBIT",False,False),

    ("1790","Other noncurrent assets",
     "ASSET","OTHER_NONCURRENT_ASSETS","DEBIT",False,False),

    # LIABILITIES - CURRENT

    ("2000","Accounts payable - trade",
     "LIABILITY","CURRENT_LIABILITIES","CREDIT",True,False),

    ("2010","Accrued vendor expenses",
     "LIABILITY","CURRENT_LIABILITIES","CREDIT",True,False),

    ("2100","Customer deposits and contract liabilities",
     "LIABILITY","CURRENT_LIABILITIES","CREDIT",True,False),

    ("2110","Customer refunds payable",
     "LIABILITY","CURRENT_LIABILITIES","CREDIT",True,False),

    ("2200","Employee wages payable",
     "LIABILITY","CURRENT_LIABILITIES","CREDIT",True,False),

    ("2210","Sales commissions payable",
     "LIABILITY","CURRENT_LIABILITIES","CREDIT",True,False),

    ("2220","Independent contractor compensation payable",
     "LIABILITY","CURRENT_LIABILITIES","CREDIT",True,False),

    ("2230","Payroll taxes and withholding payable",
     "LIABILITY","CURRENT_LIABILITIES","CREDIT",True,False),

    ("2240","Employee benefits payable",
     "LIABILITY","CURRENT_LIABILITIES","CREDIT",True,False),

    ("2300","Sales and use taxes payable",
     "LIABILITY","CURRENT_LIABILITIES","CREDIT",True,False),

    ("2310","Income taxes payable",
     "LIABILITY","CURRENT_LIABILITIES","CREDIT",True,False),

    ("2400","Corporate credit cards payable",
     "LIABILITY","CURRENT_LIABILITIES","CREDIT",True,False),

    ("2410","Short-term borrowings",
     "LIABILITY","CURRENT_LIABILITIES","CREDIT",True,False),

    ("2420","Current portion of long-term debt",
     "LIABILITY","CURRENT_LIABILITIES","CREDIT",True,False),

    ("2430","Accrued interest payable",
     "LIABILITY","CURRENT_LIABILITIES","CREDIT",True,False),

    ("2490","Other accrued current liabilities",
     "LIABILITY","CURRENT_LIABILITIES","CREDIT",False,False),

    # LIABILITIES - LONG TERM

    ("2500","SBA loan principal payable",
     "LIABILITY","LONG_TERM_LIABILITIES","CREDIT",True,False),

    ("2510","Commercial term loan principal payable",
     "LIABILITY","LONG_TERM_LIABILITIES","CREDIT",True,False),

    ("2520","Equipment and vehicle financing payable",
     "LIABILITY","LONG_TERM_LIABILITIES","CREDIT",True,False),

    ("2530","Shareholder loans payable",
     "LIABILITY","LONG_TERM_LIABILITIES","CREDIT",True,False),

    ("2590","Other long-term liabilities",
     "LIABILITY","LONG_TERM_LIABILITIES","CREDIT",False,False),

    # SHAREHOLDERS' EQUITY

    ("3000","Common stock",
     "EQUITY","SHAREHOLDERS_EQUITY","CREDIT",True,False),

    ("3100","Additional paid-in capital",
     "EQUITY","SHAREHOLDERS_EQUITY","CREDIT",True,False),

    ("3200","Retained earnings",
     "EQUITY","SHAREHOLDERS_EQUITY","CREDIT",True,False),

    ("3300","Shareholder distributions",
     "EQUITY","SHAREHOLDERS_EQUITY","DEBIT",True,True),

    # REVENUE

    ("4000","New installation revenue",
     "REVENUE","NET_REVENUE","CREDIT",False,False),

    ("4010","Equipment replacement revenue",
     "REVENUE","NET_REVENUE","CREDIT",False,False),

    ("4020","Service revenue",
     "REVENUE","NET_REVENUE","CREDIT",False,False),

    ("4030","Repair revenue",
     "REVENUE","NET_REVENUE","CREDIT",False,False),

    ("4090","Other earned operating revenue",
     "REVENUE","NET_REVENUE","CREDIT",False,False),

    ("4900","Sales discounts",
     "REVENUE","NET_REVENUE","DEBIT",False,True),

    ("4910","Sales returns and allowances",
     "REVENUE","NET_REVENUE","DEBIT",False,True),

    # COST OF GOODS SOLD

    ("5000","Direct equipment costs",
     "COGS","COST_OF_GOODS_SOLD","DEBIT",False,False),

    ("5010","Direct materials costs",
     "COGS","COST_OF_GOODS_SOLD","DEBIT",False,False),

    ("5020","Direct installation employee labor",
     "COGS","COST_OF_GOODS_SOLD","DEBIT",False,False),

    ("5030","Direct installation contractor labor",
     "COGS","COST_OF_GOODS_SOLD","DEBIT",False,False),

    ("5040","Master electrician project costs",
     "COGS","COST_OF_GOODS_SOLD","DEBIT",False,False),

    ("5050","Direct installation management costs",
     "COGS","COST_OF_GOODS_SOLD","DEBIT",False,False),

    ("5060","Project permits and inspection costs",
     "COGS","COST_OF_GOODS_SOLD","DEBIT",False,False),

    ("5070","Direct freight and delivery costs",
     "COGS","COST_OF_GOODS_SOLD","DEBIT",False,False),

    ("5080","Other direct project costs",
     "COGS","COST_OF_GOODS_SOLD","DEBIT",False,False),

    ("5090","Vendor purchase credits",
     "COGS","COST_OF_GOODS_SOLD","CREDIT",False,True),

    # OPERATING EXPENSES

    ("6000","Sales Associate commissions",
     "OPERATING_EXPENSE","SELLING_EXPENSES","DEBIT",False,False),

    ("6010","Sales management compensation",
     "OPERATING_EXPENSE","SELLING_EXPENSES","DEBIT",False,False),

    ("6020","Marketing and advertising",
     "OPERATING_EXPENSE","SELLING_EXPENSES","DEBIT",False,False),

    ("6030","Customer promotional benefits",
     "OPERATING_EXPENSE","SELLING_EXPENSES","DEBIT",False,False),

    ("6100","Administrative salaries and wages",
     "OPERATING_EXPENSE","ADMINISTRATIVE_EXPENSES","DEBIT",False,False),

    ("6110","Administrative contractor services",
     "OPERATING_EXPENSE","ADMINISTRATIVE_EXPENSES","DEBIT",False,False),

    ("6120","Back office services",
     "OPERATING_EXPENSE","ADMINISTRATIVE_EXPENSES","DEBIT",False,False),

    ("6130","Employer payroll taxes",
     "OPERATING_EXPENSE","ADMINISTRATIVE_EXPENSES","DEBIT",False,False),

    ("6140","Employee benefits",
     "OPERATING_EXPENSE","ADMINISTRATIVE_EXPENSES","DEBIT",False,False),

    ("6150","Contractual profit-based compensation",
     "OPERATING_EXPENSE","ADMINISTRATIVE_EXPENSES","DEBIT",False,False),

    ("6200","Rent and occupancy",
     "OPERATING_EXPENSE","GENERAL_OPERATING_EXPENSES","DEBIT",False,False),

    ("6210","Utilities",
     "OPERATING_EXPENSE","GENERAL_OPERATING_EXPENSES","DEBIT",False,False),

    ("6220","Telephone and internet",
     "OPERATING_EXPENSE","GENERAL_OPERATING_EXPENSES","DEBIT",False,False),

    ("6230","Business insurance",
     "OPERATING_EXPENSE","GENERAL_OPERATING_EXPENSES","DEBIT",False,False),

    ("6240","Accounting and legal fees",
     "OPERATING_EXPENSE","GENERAL_OPERATING_EXPENSES","DEBIT",False,False),

    ("6250","Software and hosting",
     "OPERATING_EXPENSE","GENERAL_OPERATING_EXPENSES","DEBIT",False,False),

    ("6260","Office supplies",
     "OPERATING_EXPENSE","GENERAL_OPERATING_EXPENSES","DEBIT",False,False),

    ("6270","Bank and payment processing fees",
     "OPERATING_EXPENSE","GENERAL_OPERATING_EXPENSES","DEBIT",False,False),

    ("6280","Licenses and business registrations",
     "OPERATING_EXPENSE","GENERAL_OPERATING_EXPENSES","DEBIT",False,False),

    ("6300","Vehicle operating expenses",
     "OPERATING_EXPENSE","GENERAL_OPERATING_EXPENSES","DEBIT",False,False),

    ("6310","Travel and transportation",
     "OPERATING_EXPENSE","GENERAL_OPERATING_EXPENSES","DEBIT",False,False),

    ("6320","Repairs and maintenance",
     "OPERATING_EXPENSE","GENERAL_OPERATING_EXPENSES","DEBIT",False,False),

    ("6330","Training and professional development",
     "OPERATING_EXPENSE","GENERAL_OPERATING_EXPENSES","DEBIT",False,False),

    ("6340","Bad debt expense",
     "OPERATING_EXPENSE","GENERAL_OPERATING_EXPENSES","DEBIT",False,False),

    ("6350","Warranty expense",
     "OPERATING_EXPENSE","GENERAL_OPERATING_EXPENSES","DEBIT",False,False),

    ("6390","Other operating expenses",
     "OPERATING_EXPENSE","GENERAL_OPERATING_EXPENSES","DEBIT",False,False),

    ("6500","Depreciation expense",
     "OPERATING_EXPENSE","DEPRECIATION_AND_AMORTIZATION","DEBIT",False,False),

    ("6510","Amortization expense",
     "OPERATING_EXPENSE","DEPRECIATION_AND_AMORTIZATION","DEBIT",False,False),

    # OTHER INCOME AND EXPENSES

    ("7000","Interest income",
     "OTHER_INCOME","OTHER_INCOME","CREDIT",False,False),

    ("7010","Gain on disposal of assets",
     "OTHER_INCOME","OTHER_INCOME","CREDIT",False,False),

    ("7090","Other nonoperating income",
     "OTHER_INCOME","OTHER_INCOME","CREDIT",False,False),

    ("7500","Interest expense - SBA financing",
     "OTHER_EXPENSE","INTEREST_EXPENSE","DEBIT",False,False),

    ("7510","Interest expense - other financing",
     "OTHER_EXPENSE","INTEREST_EXPENSE","DEBIT",False,False),

    ("7520","Loss on disposal of assets",
     "OTHER_EXPENSE","OTHER_EXPENSES","DEBIT",False,False),

    ("7590","Other nonoperating expenses",
     "OTHER_EXPENSE","OTHER_EXPENSES","DEBIT",False,False),

    # INCOME TAXES

    ("8000","Federal corporate income tax expense",
     "INCOME_TAX","INCOME_TAX_EXPENSE","DEBIT",False,False),

    ("8010","State corporate income tax expense",
     "INCOME_TAX","INCOME_TAX_EXPENSE","DEBIT",False,False),
)


ACCOUNTS = tuple(
    AccountDefinition(*definition)
    for definition in DEFINITIONS
)


CLASSIFICATION_RULES = {

    "ASSET": (
        1000,1999,"DEBIT","BALANCE_SHEET",
        (
            "CURRENT_ASSETS",
            "PROPERTY_AND_EQUIPMENT",
            "OTHER_NONCURRENT_ASSETS",
        ),
    ),

    "LIABILITY": (
        2000,2999,"CREDIT","BALANCE_SHEET",
        (
            "CURRENT_LIABILITIES",
            "LONG_TERM_LIABILITIES",
        ),
    ),

    "EQUITY": (
        3000,3999,"CREDIT","BALANCE_SHEET",
        ("SHAREHOLDERS_EQUITY",),
    ),

    "REVENUE": (
        4000,4999,"CREDIT","INCOME_STATEMENT",
        ("NET_REVENUE",),
    ),

    "COGS": (
        5000,5999,"DEBIT","INCOME_STATEMENT",
        ("COST_OF_GOODS_SOLD",),
    ),

    "OPERATING_EXPENSE": (
        6000,6999,"DEBIT","INCOME_STATEMENT",
        (
            "SELLING_EXPENSES",
            "ADMINISTRATIVE_EXPENSES",
            "GENERAL_OPERATING_EXPENSES",
            "DEPRECIATION_AND_AMORTIZATION",
        ),
    ),

    "OTHER_INCOME": (
        7000,7499,"CREDIT","INCOME_STATEMENT",
        ("OTHER_INCOME",),
    ),

    "OTHER_EXPENSE": (
        7500,7999,"DEBIT","INCOME_STATEMENT",
        ("INTEREST_EXPENSE","OTHER_EXPENSES"),
    ),

    "INCOME_TAX": (
        8000,8999,"DEBIT","INCOME_STATEMENT",
        ("INCOME_TAX_EXPENSE",),
    ),
}


# These rules document future source integration.
# They are NOT executable posting instructions.

SOURCE_POLICIES = {

    "CUSTOMER_DEPOSIT": {
        "description":
            "Customer advances before revenue recognition",
        "potential_debit":["1010","1050"],
        "potential_credit":["2100"],
        "automatic_posting":False,
        "review_required":True,
    },

    "CUSTOMER_RECEIVABLE_COLLECTION": {
        "description":
            "Collection of an established customer receivable",
        "potential_debit":["1010","1050"],
        "potential_credit":["1100"],
        "automatic_posting":False,
        "review_required":True,
    },

    "RECOGNIZED_REVENUE": {
        "description":
            "Revenue recognition under approved accounting policy",
        "potential_debit":["1100","2100"],
        "potential_credit":[
            "4000","4010","4020","4030","4090"
        ],
        "automatic_posting":False,
        "review_required":True,
    },

    "VENDOR_INVOICE": {
        "description":
            "Recognized vendor liability with approved cost classification",
        "potential_debit":[
            "1200","1210","1250",
            "5000","5010","5080",
        ],
        "potential_credit":["2000"],
        "automatic_posting":False,
        "review_required":True,
    },

    "VENDOR_PAYMENT": {
        "description":
            "Payment of an established vendor liability",
        "potential_debit":["2000"],
        "potential_credit":["1010"],
        "automatic_posting":False,
        "review_required":True,
    },

    "SBA_LOAN_PROCEEDS": {
        "description":
            "Loan proceeds are financing, not earned revenue",
        "potential_debit":["1010"],
        "potential_credit":["2500","2420"],
        "automatic_posting":False,
        "review_required":True,
    },

    "SBA_LOAN_PRINCIPAL_PAYMENT": {
        "description":
            "Principal repayment reduces debt, not operating income",
        "potential_debit":["2420","2500"],
        "potential_credit":["1010"],
        "automatic_posting":False,
        "review_required":True,
    },

    "SBA_LOAN_INTEREST_PAYMENT": {
        "description":
            "Interest expense or settlement of accrued interest",
        "potential_debit":["7500","2430"],
        "potential_credit":["1010"],
        "automatic_posting":False,
        "review_required":True,
    },

    "SHAREHOLDER_CAPITAL_CONTRIBUTION": {
        "description":
            "Capital contribution is equity, not earned revenue",
        "potential_debit":["1010"],
        "potential_credit":["3000","3100"],
        "automatic_posting":False,
        "review_required":True,
    },
}


REVIEW_REQUIREMENTS = (

    "Confirm accounting basis and fiscal year.",

    "Confirm revenue recognition and customer deposit treatment.",

    "Confirm inventory and work-in-progress treatment.",

    "Confirm capitalization and depreciation policies.",

    "Confirm direct versus operating expense classifications.",

    "Confirm employee and independent contractor compensation treatment.",

    "Confirm tax classification and income tax presentation.",

    "Confirm debt maturity and current principal classifications.",

    "Confirm opening balances against supporting accounting records.",

    "Confirm lender-specific financial statement requirements.",

)


def validate_catalog():

    codes=set()
    names=set()

    for account in ACCOUNTS:

        assert len(account.code)==4
        assert account.code.isascii()
        assert account.code.isdigit()

        assert account.code not in codes
        assert account.name.casefold() not in names

        codes.add(account.code)
        names.add(account.name.casefold())

        low,high,normal,statement,groups=(
            CLASSIFICATION_RULES[account.classification]
        )

        assert low<=int(account.code)<=high

        assert account.statement_group in groups

        assert statement in (
            "BALANCE_SHEET",
            "INCOME_STATEMENT",
        )

        expected=(
            "CREDIT" if normal=="DEBIT" else "DEBIT"
        ) if account.contra_account else normal

        assert account.normal_balance==expected

        assert type(account.control_account) is bool
        assert type(account.contra_account) is bool

    assert list(account.code for account in ACCOUNTS)==(
        sorted(codes)
    )

    for policy in SOURCE_POLICIES.values():

        assert policy["automatic_posting"] is False
        assert policy["review_required"] is True

        debit=set(policy["potential_debit"])
        credit=set(policy["potential_credit"])

        assert debit and credit
        assert not debit&credit
        assert debit|credit<=codes

    assert ACCOUNTING_POLICY_APPROVED is False
    assert OPERATIONAL_POSTING_ENABLED is False
    assert LENDER_READY is False

    return True


def account_definition(code):

    for account in ACCOUNTS:

        if account.code==code:
            return account

    raise ValueError("Unknown corporate account code.")


def catalog_snapshot():

    validate_catalog()

    accounts=[]

    for account in ACCOUNTS:

        row=asdict(account)

        row["financial_statement"]=(
            CLASSIFICATION_RULES[
                account.classification
            ][3]
        )

        row["posting_enabled"]=False

        accounts.append(row)

    return {

        "catalog_version":CATALOG_VERSION,
        "status":"PROPOSED_ACCOUNTING_POLICY",
        "accounts":accounts,
        "source_policies":SOURCE_POLICIES,
        "review_requirements":list(REVIEW_REQUIREMENTS),
        "accounting_policy_approved":False,
        "operational_posting_enabled":False,
        "lender_ready":False,

    }


def catalog_digest():

    payload=json.dumps(
        catalog_snapshot(),
        sort_keys=True,
        separators=(",",":"),
        ensure_ascii=True,
    ).encode("utf-8")

    return sha256(payload).hexdigest()
