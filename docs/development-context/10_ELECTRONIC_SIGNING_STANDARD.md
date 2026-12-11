# VERIDIAN Electronic Signing Standard

Decision date: December 8, 2026
Development checkpoint: STEP 1907P-7300
Status: Approved business direction; implementation pending.

## 1. Governing objective

VERIDIAN owns the electronic signing business process.

Replace new DocuSign-dependent workflows with native electronic
signing. Preserve historical DocuSign records and evidence.

Employees perform their responsibilities. Customers review and
sign documents. VERIDIAN performs the administrative work.

Follow The 5 Rules, The 7 Development Rules, Business Process
Driven Development, and Accelerated Protected Batch Development.

## 2. Commercial signing process

1. Sales Associate creates the Master Sales Record.
2. Sales Manager reviews and approves the MSR.
3. Comptroller or CEO independently reviews the exact commercial
   documents and authorizes release for signing.
4. VERIDIAN presents approved documents in the assigned Sales
   Associate's Home workspace.
5. Sales Associate opens the documents on a smartphone.
6. Customer reviews the documents and personally records
   electronic consent, agreement, and signature.
7. Sales Associate signs as authorized GECC representative.
8. Employee selects Finish.
9. VERIDIAN retains completed documents and signature evidence.
10. VERIDIAN automatically distributes the authorized documents.

Sales Associate signing authority is approved as a business
decision, subject to confirmation of legal delegation eligibility.

Separate manual authorization to email an in-person signing
invitation is eliminated. Independent commercial release
approval remains mandatory.

Do not require customers to find an email, establish an account,
install an application, or remember a password for in-person signing.

One signing interaction may cover explicitly identified approved
documents. Each signature must bind to the exact document versions.

## 3. Installation readiness and expedited service

Preserve applicable cancellation periods, installation waiting
periods, verified deposit requirements, employee assignments,
and existing independent readiness controls.

The Request for Expedited Service requires the customer's own
explanation, voluntary request, and signature.

Installation Manager and Comptroller decisions are required
under the revised expedited service form.

A signed request does not automatically waive statutory rights
or authorize early installation.

No installation may begin until all applicable readiness
requirements are satisfied.

## 4. Installation and completion signing

Technician completes the approved work and submits the required
completion report, including verified equipment identification.

Installation Manager independently inspects completed work,
speaks with the customer, and confirms completion.

Technicians participate in completion document preparation and
delivery but may not sign in place of the Installation Manager.

Customer personally answers the satisfaction survey and signs
the applicable Certificate of Completion.

Installation Manager personally authenticates and co-signs the
Certificate of Completion.

The manager's signature acknowledges independent inspection,
customer discussion, and completion confirmation.

A Technician cannot impersonate the Installation Manager.

An unresolved material completion issue prevents false
completion certification.

Select the financed or non-financed Certificate according to
the approved MSR financing classification.

## 5. Customer satisfaction

Both Completion Certificates include:

- Did we clean up after our work?
- Were we professional?
- Would you refer us to a friend?

Allow Yes, No, and Declined responses.

Do not manufacture positive answers or allow employees to
alter the customer's signed responses.

Every negative answer generates executive oversight notification.

Present one consolidated project notification containing all
negative answers in Awaiting Tasks on both the CEO and
Comptroller Home pages.

Either executive may acknowledge the shared notification.
Retain acknowledgment identity, timestamp, and history.

Retain all responses permanently with their project,
Technician, Installation Manager, team, and reporting period.

Provide executive customer satisfaction analysis by question,
employee, team, and reporting period.

Report actual response counts alongside percentages.
Report declined responses separately.

A negative survey response alone is not proof of incomplete work.

Remove satisfaction surveys from both Receipt documents.

## 6. Deposit Receipt

Comptroller issues the Deposit Receipt after independent bank
verification of the received deposit.

VERIDIAN prepares the Receipt automatically.

Comptroller reviews and selects Issue Deposit Receipt.

Include:

- GECC identity and applicable licensing information.
- Customer and installation information.
- Project code, Invoice reference, and unique Receipt number.
- Approved MSR project description and scope of work.
- Equipment brands, descriptions, quantities, and model numbers.
- Applicable warranty information.
- Approved contract price.
- Actual verified deposit payments, dates, and payment methods.
- Remaining outstanding balance.
- Issuing Comptroller and issuance date.

NEVER include equipment serial numbers on a Deposit Receipt.

Do not describe the project as paid in full.
Do not require a customer signature.

## 7. Final Receipt

Comptroller issues the Final Receipt after independently
verifying full payment in the bank and confirming all existing
completion prerequisites.

Preserve the four completion requirements:

1. Technician completion report.
2. Installation Manager inspection approval.
3. Verified signed Completion Certificate.
4. Independent verification of full payment.

VERIDIAN prepares the Receipt automatically.

Comptroller reviews and selects Issue Final Receipt.

Include the approved MSR project description and scope of work,
verified installed equipment, brands, descriptions, quantities,
model numbers, and actual serial numbers.

Include the complete verified payment history, dates,
payment methods, total contract price, zero outstanding
balance, and paid-in-full confirmation.

Do not require a customer signature.

Both Receipt designs are delegated to PA within these approved
requirements. Preserve customer-friendly presentation.

Never expose vendor costs, internal purchase prices, payroll,
or internal profitability in customer-facing documents.

## 8. Document retention

VERIDIAN is the authoritative document repository.

Retain exact approved unsigned documents, completed signed PDFs,
document versions, content fingerprints, signer identity,
electronic consent, signature timestamps, and audit history.

Save completed documents before initiating email distribution.

A signed original cannot be overwritten.

Corrections require a newly authorized document version.

Provide a project document inventory accessible only to
appropriately authorized employees.

Maintain independent encrypted backups. Email copies supplement
but do not replace formal backup and recovery.

## 9. Automatic email distribution

Use Amazon SES with service@sighthill.net as the controlled
outbound sender.

Distribute completed document copies automatically to:

- Customer.
- service@sighthill.net.
- Assigned Installation Manager.
- Assigned Sales Manager.
- Comptroller.
- CEO.

Respect recipient access restrictions and document eligibility.

Resolve recipient addresses from authorized business records.

Use separate transmissions for individual recipients.
Do not expose internal recipient addresses to customers.

Deduplicate identical recipient addresses where appropriate.

Retain exact transmitted document fingerprints and individual
submission and delivery status.

Provider acceptance is not verified customer delivery.

Reconcile uncertain transmission outcomes before retrying.
Retry eligible failed deliveries individually.

Email failure must not require the customer to sign again.

## 10. Security and legal requirements

Use restricted application credentials, not administrative
AWS credentials.

Keep live transmission disabled by default.

Restrict sandbox transmission to explicitly authorized recipients.

Preserve independent approval, project assignment, and employee
access restrictions.

Never manufacture signatures or operational delivery evidence.

Require explicit electronic consent and document-specific
signature attribution.

Support appropriate paper and alternative signing procedures.

Confirm applicable legal requirements, commercial document
language, cancellation notices, delegated signing authority,
and lender requirements before production activation.

The controlled outbound sender does not automatically replace
a legally required cancellation-notice address.

## 11. Revised document inventory

Preserve all historical approved templates.

New owner-submitted reference documents:

1. Project SOW Agreement Maryland v2.
2. Project Scope of Work v4.
3. Invoice v4.
4. Deposit Receipt v5.
5. Final Receipt v5.
6. Financed Completion Certificate v4.
7. Non-Financed Completion Certificate v4.
8. Request for Expedited Service v3.

Reconcile signature fields with newly approved responsibilities.

Design the Deposit and Final Receipts according to Sections 6
and 7 of this standard.

Review and correct document inconsistencies before activation.

Do not silently replace previously approved templates.

## 12. Development sequence

ES-1: Business rules and eight document templates.
ES-2: Secure Amazon SES integration.
ES-3: Native smartphone electronic signing.
ES-4: Automatic document retention and distribution.
ES-5: Deposit and Final Receipt issuance.
ES-6: Customer satisfaction and executive oversight.
ES-7: Integrated business process verification.
ES-8: Actual smartphone and customer acceptance.

Reuse accepted application code and existing tests.

Add focused tests only for genuinely new functionality or
necessary corrections.

## 13. Current technical checkpoint

STEP 7297 passed restricted AWS permission verification.

STEP 7298 was proposed but not executed.
No shared email transport source was created.

STEP 7299 verified the protected application baseline.

AWS region: us-east-2.
SES pricing: A la carte.
SES sandbox remains active.

Actual SES console email delivery has been demonstrated.

Authenticated CLI and isolated Python SDK connectivity passed.

Restricted sandbox application role was established.

Domain DKIM verification and aligned DMARC authentication
remain outstanding.

Production email access and application activation remain
unauthorized.

## 14. Acceptance and governance

Complete actual smartphone acceptance using an authorized
fictional customer and genuine signing interactions.

Do not substitute synthetic signatures for customer acceptance.

Preserve all outstanding acceptance requirements.

Update the nine existing development context documents and
Employee User Guide at the appropriate verified milestones.

This standard supplements existing rules and identifies
approved changes. Conflicting legacy implementation must be
reconciled before activation.

No production deployment, Git commit, or Git push is
authorized by this specification.


<!-- 1907P-7348A CONTEXT CHECKPOINT -->

# VERIDIAN Electronic Signing Development Checkpoint

Date: December 10, 2026
Step: 1907P-7348
Status: DEVELOPMENT IN PROGRESS — NOT PRODUCTION ACCEPTED

## Confirmed development progress

- Existing application foundation protected.
- Native signature evidence and signed-document models developed.
- Signature evidence immutability migration developed.
- Reusable handwritten signature component developed.
- Physical iPhone handwritten capture confirmed by owner.
- Actual PDF generation with synthetic signatures demonstrated.
- Actual unsigned document presentation demonstrated.
- Identified sequential signing screens developed.
- Customer and GECC signatures captured separately.
- Temporary smartphone-to-PDF service developed.

## Outstanding technical acceptance

- Actual smartphone-to-PDF transaction not yet demonstrated.
- Repeated temporary local website access failures unresolved.
- Permanent immutable database storage integration incomplete.
- Authenticated operational signing authority incomplete.
- Physical Android acceptance outstanding.
- Production HTTPS and signing security acceptance outstanding.
- Production legal review outstanding.

## Approved universal signing standard

- One document overview screen per signing session.
- Individual review and signing screens for each document.
- Present the exact document before obtaining a signature.
- Customer explicitly chooses to sign.
- Identify document, project, customer, installation address,
  version, and date on the signing screen.
- Automatically populate customer identity from the applicable MSR.
- Automatically resolve the authorized GECC representative.
- Capture separate signatures and individual signing intent.
- Require a fresh signature for each document.
- Retain the original reviewed PDF and completed signed PDF.
- Preserve document fingerprints and durable audit evidence.
- Permanently retain each completed document independently.
- Preserve prior signed versions when a document is revised.
- Provide retrieval and distribution of completed documents.
- Apply applicable E-SIGN Act requirements before activation.

## Approved document signing scope

Sales Associate:
- Master Sales Record.
- Invoice.
- Scope of Work Agreement.
- Request for Expedited Service, when applicable.

Installation Manager:
- Deposit Receipt.
- Applicable financed or non-financed Completion Certificate.
- Final Receipt.

Receipt safeguards:
- Independent Comptroller or CEO bank verification remains mandatory.
- Customer acknowledgment does not replace payment verification.
- Final Receipt must not waive warranty rights or certify
  installation quality.

Expedited installation:
- Customer personally enters their reason in their own words.
- Generate the actual request before presenting it for signature.
- Installation Manager and Comptroller approvals required.
- Signed request alone does not authorize earlier installation.
- Legal eligibility for an exception remains subject to review.

## Formatting requirements

- Apply the approved screen format to every document.
- Maintain consistent readable line spacing.
- Separate installation address and customer signature heading
  by at least one full line of clear space.
- Automatically populate printed signer names before document review.
- Collect remaining formatting changes during integrated acceptance.
- Implement consolidated formatting changes after business integration.

## Employee authorization enhancement

Proposed Batch 6 production readiness requirement:
- Comptroller-managed employee email and mobile phone registration.
- Verify contact information at initial account activation.
- Audit subsequent contact changes.
- Evaluate secure multifactor authentication and account recovery.
- Do not restrict employees to one physical device.

## Remaining development sequence

Block 1: Existing foundation protected — complete.
Block 2: Handwritten smartphone capture — iPhone demonstrated;
         Android acceptance outstanding.
Block 3: Actual signed PDF generation, permanent storage,
         and retrieval — current priority.
Block 4: Integrate approved modified business process.
Block 5: Email distribution and Receipt issuance.
Block 6: Integrated acceptance, formatting, and User Guide revisions.

## Next technical objective

Complete the smartphone-to-PDF transaction without repeating
unsuccessful temporary website access approaches.

Review the request evidence from STEP 1907P-7347H.
Use the established signature component and PDF engine.
Consider a protected HTTPS development environment if local
network testing remains unreliable.

No production activation, real customer signing, or database
migration is authorized by this checkpoint.



## Implementation checkpoint - December 10, 2026

Native commercial signing has demonstrated the complete three-document
sequence through the authenticated Sales Associate browser workspace.

The completed documents retain exact original and signed PDF
fingerprints, separate customer and employee signatures, consent
and server-controlled signing stages.

The existing installation readiness engine now recognizes verified
native commercial signatures.

Outstanding consolidated formatting requirements include:

- Use original designated signature areas.
- Remove redundant signature continuation pages where appropriate.
- Correct obsolete signer titles and unsigned document markings.
- Prepopulate signer names without unnecessary repetition.
- Improve installation address space and signature headings.
- Correct obsolete Invoice signature policy wording.
- Resolve payment initials and cancellation notice presentation.
- Verify populated equipment and materials.
- Consolidate duplicate responsibility notifications.
- Correct inconsistent fictional project status presentation.
- Verify responsive desktop and smartphone presentation.
- Formatting Fix 12: left justify confirmation checkboxes.

Additional controls remain outstanding:

- Android physical-device acceptance.
- Immediate cross-document signature replay rejection.
- Historical retrieval following correction or reassignment.
- Signing abandonment and revocation.
- Legal transaction date and cancellation notice verification.
- Installation Manager electronic signing.
- Automatic email distribution.
- Durable production storage and production legal review.

Do not remove development isolation before explicit production
readiness authorization.


---

## Development checkpoint 1907P-7459 - 2026-12-10

### Continuation checkpoint

Latest accepted step: 1907P-7458.
Current preparation step: 1907P-7459.

Next:
- Prepare exact milestone file inventory and recovery backups.
- Present inventory for user approval.
- Commit and push only after explicit authorization.
- Resume authenticated cancellation evidence integration.

The current batch is a protected development milestone, not a production release.

Do not use fictional cancellation attestations as real evidence.
Do not activate native scheduling until the required safeguards are accepted.

## 2026-12-11 - Document-specific electronic signing standard

Supersedes the earlier universal two-signature commercial workflow.

Required commercial sequence:
- Scope of Work: review, customer signature, Sales Associate
  signature, completion.
- Invoice: explicit review and immutable issuance; no signing session.
- Agreement: review, customer signature, completion.

The Agreement retains the existing master signature without
manufacturing a new GECC signing event or timestamp.

Fresh captures, individual consent, authoritative signer identities,
server timestamps, immutable lifecycle evidence and exact original
and signed PDF fingerprints remain mandatory.

Retained signing evidence is separate from:
- Legal transaction-date verification.
- Statutory cancellation notice delivery.
- Actual commercial email delivery.
- Deposit and final payment verification.
- Installation assignment and scheduling authority.

Development browser acceptance passed on 2026-12-11.

Desktop commercial browser acceptance is established.
The revised mobile workflow, Android acceptance, final consent
language and production activation remain outstanding.

