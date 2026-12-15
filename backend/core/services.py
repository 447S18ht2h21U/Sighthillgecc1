import copy
import hashlib
import json
import re
from decimal import Decimal, InvalidOperation
from django.db import transaction, connection
from django.db.models import Max
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied, ValidationError
from .models import AuditHead, AuditEvent, Outbox, LocalCounter, MSR, Project, Role
from .rules import PAYMENT_OPTIONS, EASTERN
EDITORS = {Role.SALES_ASSOCIATE, Role.SALES_MANAGER, Role.COMPTROLLER}
APPROVERS = {Role.SALES_MANAGER, Role.COMPTROLLER}

def permitted(user, project):
    return user.role == Role.COMPTROLLER or (user.role == Role.SALES_ASSOCIATE and project.sales_associate_id == user.id) or (user.role == Role.SALES_MANAGER and project.reviewer_id == user.id)

def authorize(user, project, approval=False):
    if not permitted(user, project) or user.role not in (APPROVERS if approval else EDITORS):
        raise PermissionDenied('You do not have permission for this project.')

def audit(actor, action, entity_id, payload):
    # Caller holds an atomic transaction; a singleton lock serializes the hash chain.
    head = AuditHead.objects.select_for_update().get(pk=1)
    sequence = head.sequence + 1
    previous = head.digest
    body = {'sequence': sequence, 'actor': str(actor.id), 'action': action, 'entity_id': str(entity_id), 'payload': payload, 'previous_hash': previous}
    digest = hashlib.sha256(json.dumps(body, sort_keys=True, separators=(',', ':')).encode()).hexdigest()
    event = AuditEvent.objects.create(sequence=sequence, actor=actor, action=action, entity_id=entity_id, payload=payload, previous_hash=previous, digest=digest)
    head.sequence, head.digest = sequence, digest
    head.save()
    Outbox.objects.create(event=event, topic=action, payload={'audit_id': str(event.id), 'entity_id': str(entity_id)})
    return event

def next_code(initials):
    if not re.fullmatch('[A-Z]{1,8}', initials):
        raise ValidationError('Sales Associate initials must be 1–8 uppercase letters.')
    if connection.vendor == 'postgresql':
        with connection.cursor() as cursor:
            cursor.execute("SELECT nextval('gecc_project_number')")
            number = cursor.fetchone()[0]
    else:
        counter = LocalCounter.objects.select_for_update().get(pk=1)
        counter.value += 1
        counter.save()
        number = counter.value
    return f'{number}-{initials}-{timezone.now().astimezone(EASTERN).date().isoformat()}'

from .msr_document_source import msr_other_details
from .equipment_catalog_policy import validate_equipment_details
from .msr_age_verification_5985 import (
    AGE_FIELDS,
    prepare_age_edit,
    validate_age_fields,
    require_age_verification,
    clear_age_verification,
)

SNAPSHOT_FIELDS = {'customer', 'contact', 'billing_address', 'project_location', 'scope', 'equipment', 'materials', 'base_price', 'discount', 'tax', 'total_price', 'payment_option', 'payment_terms', 'commercial_notes', 'financing_type', 'customer_phone', 'customer_email', 'project_city', 'project_state', 'project_zip', 'other', 'marketing_promotion'} | AGE_FIELDS
COMMERCIAL_DOCUMENT_FIELDS_7469 = {
    "description_of_work",
    "payment_method",
}

from .msr_customer_authority_7499 import (
    FIELDS as AUTHORITY_FIELDS_7499,
    prepare_authority_edit,
    validate_authority,
    require_authority,
    clear_authority,
)

from .msr_installation_preference_7577 import (
    FIELDS as INSTALLATION_PREFERENCE_FIELDS_7577,
    validate_preference,
    prepare_preference_edit,
    require_preference,
    verify_submission_preference,
)

SNAPSHOT_FIELDS = (
    SNAPSHOT_FIELDS | COMMERCIAL_DOCUMENT_FIELDS_7469
    | AUTHORITY_FIELDS_7499
    | INSTALLATION_PREFERENCE_FIELDS_7577
)

COMMERCIAL_WORK_TYPES_7469 = (
    "New installation",
    "Remove existing equipment and replace with new equipment",
    "Service and maintenance of existing equipment",
)

COMMERCIAL_PAYMENT_METHODS_7469 = (
    "EFT",
    "cash",
    "cashier's check",
)


def require_commercial_document_fields_7469(snapshot):
    """Require explicit commercial selections for new MSR actions."""
    errors = {}

    if snapshot.get("description_of_work") not in COMMERCIAL_WORK_TYPES_7469:
        errors["description_of_work"] = (
            "Confirm the description of work."
        )

    if snapshot.get("payment_method") not in COMMERCIAL_PAYMENT_METHODS_7469:
        errors["payment_method"] = (
            "Confirm the intended payment method."
        )

    if errors:
        raise ValidationError(errors)


def validate_snapshot(data, complete=False):
    if not isinstance(data, dict) or set(data) - SNAPSHOT_FIELDS:
        raise ValidationError('Invalid or unknown commercial fields.')
    result = copy.deepcopy(data)
    validate_age_fields(result)
    validate_authority(result)
    validate_preference(result)

    # New commercial document information.
    # Existing approved historical snapshots remain valid.
    for key, choices in (
        ("description_of_work", COMMERCIAL_WORK_TYPES_7469),
        ("payment_method", COMMERCIAL_PAYMENT_METHODS_7469),
    ):
        if key not in result:
            continue
        value = result[key]
        if not isinstance(value, str):
            raise ValidationError({
                key: "Choose an authorized commercial option."
            })
        if value == "" and not complete:
            continue
        if value not in choices:
            raise ValidationError({
                key: "Choose an authorized commercial option."
            })
    if 'marketing_promotion' in result and type(result['marketing_promotion']) is not bool:
        raise ValidationError({
            'marketing_promotion': 'Must be a checked or unchecked checkbox.'
        })
    for key in ('customer', 'contact', 'billing_address', 'project_location', 'scope', 'payment_terms', 'commercial_notes', 'customer_phone', 'customer_email', 'project_city', 'project_state', 'project_zip'):
        if key in result and (not isinstance(result[key], str) or len(result[key]) > 10000):
            raise ValidationError({key: 'Must be text, at most 10,000 characters.'})
    for key in ('equipment', 'materials'):
        if key in result:
            if not isinstance(result[key], list) or len(result[key]) > 100:
                raise ValidationError({key: 'Provide a list of up to 100 line items.'})
            if key == 'equipment' and any(
                type(line) is dict and 'category_of_work' in line
                for line in result[key]
            ):
                # Validate all catalog equipment rows, including continuation entries.
                # Historical equipment without work categories remains valid.
                from .equipment_invoice_rows import project_equipment_rows
                try:
                    project_equipment_rows({'equipment': result[key]})
                except ValueError as exc:
                    raise ValidationError({'equipment': str(exc)})
                continue
            for item in result[key]:
                if key == 'equipment' and type(item) is dict and set(item) == {
                    'brand', 'residential_system_type', 'model_number',
                    'description', 'quantity'
                }:
                    try:
                        details = validate_equipment_details({
                            name: item[name]
                            for name in (
                                'brand', 'residential_system_type',
                                'model_number', 'description'
                            )
                        })
                    except ValueError as exc:
                        raise ValidationError({'equipment': str(exc)})
                    if type(item['quantity']) is not int or not 1 <= item['quantity'] <= 999:
                        raise ValidationError({
                            'equipment': 'Catalog quantity must be an integer from 1 to 999.'
                        })
                    item.update(details.snapshot())
                    continue
                if not isinstance(item, dict) or set(item) != {'description', 'quantity'} or not isinstance(item['description'], str) or not item['description'].strip() or len(item['description']) > 1000:
                    raise ValidationError({key: 'Each item requires a description and quantity.'})
                try:
                    quantity = Decimal(str(item['quantity']))
                    if not quantity.is_finite() or quantity <= 0 or quantity > 100000:
                        raise ValueError()
                except (InvalidOperation, ValueError):
                    raise ValidationError({key: 'Quantity must be positive and finite.'})
                item['quantity'] = str(quantity)
    if 'other' in result and result['other'] is not None:
        try:
            result['other'] = msr_other_details({'other': result['other']})
        except (ValueError, TypeError, ArithmeticError) as exc:
            raise ValidationError({'other': str(exc)})
        other = result['other']
        if (
            other['type'] == 'Reduced Price'
            and 'discount' in result
            and Decimal(str(result['discount'])) != Decimal(other['amount'])
        ):
            raise ValidationError({
                'other': 'Reduced Price amount must match the MSR discount.'
            })
    for key in ('base_price', 'discount', 'tax', 'total_price'):
        if key in result:
            try:
                value = Decimal(str(result[key]))
                if not value.is_finite() or value < 0 or value > Decimal('999999999.99') or value != value.quantize(Decimal('.01')):
                    raise ValueError()
            except (InvalidOperation, ValueError):
                raise ValidationError({key: 'Provide nonnegative USD with at most two decimal places.'})
            result[key] = format(value, '.2f')
    if 'payment_option' in result and result['payment_option'] not in PAYMENT_OPTIONS:
        raise ValidationError({'payment_option': 'Choose a standard payment arrangement or describe other proposed terms.'})
    if 'financing_type' in result and result['financing_type'] not in {'FINANCED', 'NON_FINANCED'}:
        raise ValidationError({'financing_type': 'Choose financed or non-financed.'})
    if complete and result.get('payment_option') == 'OTHER_APPROVAL_REQUIRED':
        raise ValidationError({
            'payment_option':
                'Other terms require a separate approved authorization workflow before submission.'
        })
    if complete:
        required = SNAPSHOT_FIELDS - COMMERCIAL_DOCUMENT_FIELDS_7469 - AGE_FIELDS - AUTHORITY_FIELDS_7499 - {'commercial_notes', 'contact', 'customer_phone', 'customer_email', 'project_city', 'project_state', 'project_zip', 'other', 'marketing_promotion'} - {'preferred_installation_date', 'expedited_customer_explanation'}
        required = required - {"consulted_installation_manager_id"}
        missing = [key for key in required if key not in result or (isinstance(result[key], str) and not result[key].strip())]
        if missing:
            raise ValidationError({'required': sorted(missing)})
        # Financing classification and payment schedule are independent.
        # Installation payment eligibility is checked separately, including
        # any project- and MSR-specific CEO payment exception.
        expected = Decimal(result['base_price']) - Decimal(result['discount']) + Decimal(result['tax'])
        if expected != Decimal(result['total_price']) or expected <= 0:
            raise ValidationError({'total_price': 'Must equal base price minus discount plus tax and be positive.'})
    return result

@transaction.atomic
def create_project(actor, customer, location, associate, reviewer, duplicate_reason=''):
    if actor.role not in EDITORS:
        raise PermissionDenied()
    if associate.role != Role.SALES_ASSOCIATE or reviewer.role != Role.SALES_MANAGER or not associate.is_active or not reviewer.is_active:
        raise ValidationError('Choose an active Sales Associate and Sales Manager.')
    if actor.role == Role.SALES_ASSOCIATE and associate != actor:
        raise PermissionDenied('Sales Associates may create only their own projects.')
    if actor.role == Role.SALES_MANAGER and reviewer != actor:
        raise PermissionDenied('Sales Managers may create only projects they review.')
    # Serialize duplicate detection for this customer and protect archived customer race.
    customer = type(customer).objects.select_for_update().get(pk=customer.pk)
    if customer.archived:
        raise ValidationError('Customer is archived.')
    duplicates = Project.objects.filter(customer=customer, location__iexact=location.strip()).exists()
    if duplicates and not duplicate_reason.strip():
        raise ValidationError({'duplicate_warning': 'A project exists for this customer/location. Supply duplicate_reason to continue.'})
    project = Project.objects.create(code=next_code(associate.initials), customer=customer, location=location.strip(), sales_associate=associate, reviewer=reviewer)
    # Select the current primary contact from this customer only.
    primary_contact = customer.contacts.filter(primary=True).first()
    contact_name = primary_contact.name if primary_contact else ''

    # Separate a complete US installation address where recognizable.
    import re
    address_match = re.fullmatch(
        r'\s*(.+?),\s*([^,]+),\s*([A-Za-z]{2})\s+(\d{5}(?:-\d{4})?)\s*',
        project.location,
    )
    project_city = address_match.group(2).strip() if address_match else ''
    project_state = address_match.group(3).upper() if address_match else ''
    project_zip = address_match.group(4) if address_match else ''

    draft = MSR.objects.create(project=project, created_by=actor, prepared_by=actor, snapshot={'customer': customer.legal_name, 'billing_address': customer.billing_address, 'project_location': project.location, 'contact': contact_name, 'scope': '', 'equipment': [], 'materials': [], 'base_price': '0.00', 'discount': '0.00', 'tax': '0.00', 'total_price': '0.00', 'payment_option': '100_PERCENT_COMPLETION', 'payment_terms': '', 'commercial_notes': '', 'financing_type': 'NON_FINANCED', 'customer_phone': customer.phone, 'customer_email': customer.email, 'project_city': project_city, 'project_state': project_state, 'project_zip': project_zip})
    project.pending = draft
    project.save()
    audit(actor, 'project.created', project.id, {'code': project.code, 'version': 1, 'duplicate_override': duplicate_reason})
    return project

@transaction.atomic
def transition(actor, msr_id, action, expected_sequence, snapshot=None, reason='', *, customer_confirmations=None):
    # All writes lock the project first, then the version: consistent lock order.
    ref = MSR.objects.get(pk=msr_id)
    project = Project.objects.select_for_update().get(pk=ref.project_id)
    record = MSR.objects.select_for_update().get(pk=msr_id)
    authorize(actor, project, approval=action in {'approve', 'reject', 'return_for_correction'})
    if project.state == 'CANCELLED' or project.pending_id != record.id:
        raise ValidationError('This is not the active draft. Approved records require a revision.')
    if type(expected_sequence) is not int or expected_sequence != record.edit_sequence:
        raise ValidationError({'conflict': 'This record changed. Refresh before making another change.'})
    routine_commercial_approval = (
        action == 'approve'
        and actor.role == Role.SALES_MANAGER
    )

    reviewed_snapshot_digest = None

    if routine_commercial_approval:
        from .automatic_commercial_preparation_6792 import (
            require_assigned_manager,
            validate_confirmations,
        )
        from .documents import canonical_hash

        require_assigned_manager(actor, project)
        customer_confirmations = validate_confirmations(
            customer_confirmations
        )
        reviewed_snapshot_digest = canonical_hash(record.snapshot)

    elif customer_confirmations is not None:
        raise ValidationError(
            'Customer confirmations belong to assigned Sales Manager approval.'
        )

    if action == 'edit':
        manager_correction = record.status == 'SUBMITTED'
        if manager_correction:
            if not (
                actor.role == Role.COMPTROLLER
                or (
                    actor.role == Role.SALES_MANAGER
                    and project.reviewer_id == actor.pk
                )
            ):
                raise ValidationError(
                    'Only authorized managers may correct a submitted MSR.'
                )
            if (
                not isinstance(reason, str)
                or not reason.strip()
                or len(reason) > 2000
            ):
                raise ValidationError({
                    'reason': 'Explain the correction before saving.'
                })
        elif record.status not in {'DRAFT', 'REJECTED'}:
            raise ValidationError(
                'Only drafts or rejected records can be edited.'
            )

        snapshot = prepare_age_edit(
            actor=actor,
            project=project,
            previous=record.snapshot,
            incoming=snapshot,
        )

        snapshot = prepare_authority_edit(
            actor=actor,
            project=project,
            previous=record.snapshot,
            incoming=snapshot,
        )

        snapshot = prepare_preference_edit(
            actor=actor,
            project=project,
            previous=record.snapshot,
            incoming=snapshot,
        )

        if manager_correction:
            from .msr_catalog_selection_guard_4558 import verify_new_equipment_selections

            before_snapshot = copy.deepcopy(record.snapshot)
            checked_snapshot = verify_new_equipment_selections(
                snapshot, before_snapshot
            )
            corrected_snapshot = validate_snapshot(
                checked_snapshot, complete=True
            )

            require_commercial_document_fields_7469(corrected_snapshot)
            require_age_verification(corrected_snapshot)
            require_authority(project, corrected_snapshot)

            if corrected_snapshot == before_snapshot:
                raise ValidationError({
                    'snapshot': 'Make a correction before saving.'
                })

            number = (
                project.versions.aggregate(n=Max('number'))['n'] or 0
            ) + 1

            corrected = MSR.objects.create(
                project=project,
                number=number,
                status='SUBMITTED',
                source=record,
                revision_reason=reason.strip(),
                created_by=actor,
                prepared_by=actor,
                submitted_at=timezone.now(),
                snapshot=copy.deepcopy(corrected_snapshot),
            )

            project.pending = corrected
            project.state = 'SUBMITTED'
            project.save()

            changed_fields = {
                key: {
                    'before': before_snapshot.get(key),
                    'after': corrected_snapshot.get(key),
                }
                for key in sorted(
                    set(before_snapshot) | set(corrected_snapshot)
                )
                if before_snapshot.get(key) != corrected_snapshot.get(key)
            }

            audit(
                actor,
                'msr.manager_correct',
                project.id,
                {
                    'source_msr_id': str(record.id),
                    'source_version': record.number,
                    'msr_id': str(corrected.id),
                    'version': corrected.number,
                    'reason': reason.strip(),
                    'before': before_snapshot,
                    'after': copy.deepcopy(corrected_snapshot),
                    'changed_fields': changed_fields,
                    'corrected_by_role': actor.role,
                },
            )
            return corrected

        before_snapshot = copy.deepcopy(record.snapshot)
        from .msr_catalog_selection_guard_4558 import verify_new_equipment_selections
        checked_snapshot = verify_new_equipment_selections(
            snapshot, record.snapshot
        )
        record.snapshot = validate_snapshot(
            checked_snapshot, complete=manager_correction
        )
        if manager_correction and record.snapshot == before_snapshot:
            raise ValidationError({
                'snapshot': 'Make a correction before saving.'
            })
        record.prepared_by = actor
    elif action == 'submit':
        if record.status not in {'DRAFT', 'REJECTED'}:
            raise ValidationError('Only a draft or rejected record can be submitted.')
        record.snapshot = validate_snapshot(record.snapshot, complete=True)
        require_commercial_document_fields_7469(record.snapshot)
        require_age_verification(record.snapshot)
        require_authority(project, record.snapshot)

        from .msr_installation_preference_7577 import (
            require_consulted_installation_manager,
        )

        require_preference(record.snapshot)
        require_consulted_installation_manager(record.snapshot)
        verify_submission_preference(
            snapshot=record.snapshot,
            now=timezone.now(),
        )
        record.status = project.state = 'SUBMITTED'
        record.submitted_at = timezone.now()
    elif action == 'withdraw_for_correction':
        if (
            not actor.is_active
            or actor.role != Role.SALES_ASSOCIATE
            or actor.pk != project.sales_associate_id
        ):
            raise PermissionDenied(
                'Only the assigned Sales Associate may withdraw this MSR.'
            )

        if record.status != 'SUBMITTED':
            raise ValidationError(
                'Only an MSR awaiting approval may be withdrawn.'
            )

        reason = 'Sales Associate withdrew the MSR for correction.'

        record.status = 'DRAFT'
        project.state = 'REVISED' if record.source_id else 'DRAFT'

    elif action == 'return_for_correction':
        if record.status != 'SUBMITTED':
            raise ValidationError(
                'Only submitted records can be returned for correction.'
            )
        if not actor.is_active:
            raise PermissionDenied('An active reviewer is required.')
        if actor.id in {record.created_by_id, record.prepared_by_id}:
            raise PermissionDenied(
                'A different authorized reviewer must return this record.'
            )
        if not isinstance(reason, str) or not reason.strip() or len(reason) > 2000:
            raise ValidationError(
                'Explain what the Sales Associate needs to correct.'
            )
        record.status = 'DRAFT'
        project.state = 'REVISED' if record.source_id else 'DRAFT'

    elif action in {'approve', 'reject'}:
        if record.status != 'SUBMITTED':
            raise ValidationError('Only submitted records can be reviewed.')
        if actor.id in {record.created_by_id, record.prepared_by_id}:
            raise PermissionDenied('A different authorized person must review the prepared record.')
        if action == 'reject' and not reason.strip():
            raise ValidationError('A rejection reason is required.')
        record.status = project.state = 'APPROVED' if action == 'approve' else 'REJECTED'
        if action == 'approve':
            require_commercial_document_fields_7469(record.snapshot)
            require_age_verification(record.snapshot)
            require_authority(project, record.snapshot)
            record.approved_at, record.approved_by = timezone.now(), actor
            project.current_approved, project.pending = record, None
    else:
        raise ValidationError('Unknown transition.')
    record.edit_sequence += 1
    record.save()
    project.save()
    # Retain the exact submitted/rejected/approved contents, including prior attempts.
    # Capture previous and new values in the existing audit chain.
    draft_audit_details_5697E = {}
    if action == 'edit':
        after_snapshot = copy.deepcopy(record.snapshot)
        changed_fields = {
            key: {
                'before': before_snapshot.get(key),
                'after': after_snapshot.get(key),
            }
            for key in sorted(set(before_snapshot) | set(after_snapshot))
            if before_snapshot.get(key) != after_snapshot.get(key)
        }
        draft_audit_details_5697E = {
            'before': copy.deepcopy(before_snapshot),
            'after': after_snapshot,
            'changed_fields': changed_fields,
        }
    audit(
        actor,
        f'msr.{action}',
        project.id,
        {
            'msr_id': str(record.id),
            'version': record.number,
            'edit_sequence': record.edit_sequence,
            'reason': reason,
            'snapshot': record.snapshot,

            **draft_audit_details_5697E,
        },
    )
    if routine_commercial_approval:
        from .documents import canonical_hash

        from .automatic_commercial_preparation_6792 import (
            ACTION as MANAGER_CONFIRMATION_ACTION,
            confirmation_payload,
        )

        from .adult_customer_verification_5401 import (
            signing_age_reference,
        )


        from .msr_customer_authority_7499 import (
            RECORDED_BY,
            RECORDED_AT,
        )

        from .models import User

        require_authority(project, record.snapshot)

        if canonical_hash(record.snapshot) != reviewed_snapshot_digest:
            raise ValidationError(
                'The MSR changed. Review the current information.'
            )

        associate = User.objects.get(
            pk=project.sales_associate_id,
            is_active=True,
            role=Role.SALES_ASSOCIATE,
        )

        customer = {
            'name': str(
                record.snapshot.get('contact')
                or record.snapshot.get('customer')
                or ''
            ).strip(),
            'email': str(
                record.snapshot.get('customer_email') or ''
            ).strip(),
        }

        if not customer['name'] or not customer['email']:
            raise ValidationError(
                'Confirm the customer name and email.'
            )

        from django.core.validators import validate_email
        from django.core.exceptions import (
            ValidationError as DjangoValidationError,
        )

        try:
            validate_email(customer['email'])
        except DjangoValidationError:
            raise ValidationError(
                'Enter a valid customer email.'
            )

        if customer['email'].casefold() == associate.email.casefold():
            raise ValidationError(
                'Customer and employee identities must be distinct.'
            )

        # Preserve the actual manager confirmations.
        audit(
            actor,
            MANAGER_CONFIRMATION_ACTION,
            project.pk,
            confirmation_payload(
                actor,
                project,
                record,
                customer_confirmations,
            ),
        )

        adult = signing_age_reference(
            actor,
            project,
            record,
        )

        if adult is None:
            raise ValidationError(
                'Existing customer age verification is required.'
            )

        # Bind the previously recorded SA attestation to the
        # exact approved MSR. Do not impersonate the employee
        # or create a new customer attestation at approval.

        from .msr_customer_authority_7499 import (
            CONFIRMED,
        )

        source_event = None

        for event in AuditEvent.objects.filter(
            actor_id=associate.pk,
            entity_id=project.pk,
            action='msr.edit',
            payload__msr_id=str(record.pk),
        ).order_by('-sequence'):

            saved = event.payload.get('snapshot', {})

            if (
                saved.get(CONFIRMED) is True
                and saved.get(RECORDED_BY)
                    == record.snapshot.get(RECORDED_BY)
                and saved.get(RECORDED_AT)
                    == record.snapshot.get(RECORDED_AT)
            ):
                source_event = event
                break

        if source_event is None:
            raise ValidationError(
                'The original Sales Associate confirmation '
                'requires reconciliation.'
            )

        audit(
            actor,
            'msr.customer_authority_source_referenced',
            project.pk,
            {
                'msr_id': str(record.pk),
                'snapshot_sha256': reviewed_snapshot_digest,
                'associate_id': str(associate.pk),
                'original_confirmation_at':
                    record.snapshot[RECORDED_AT],
                'source_audit_id': str(source_event.pk),
                'source_audit_digest': source_event.digest,
                'adult_evidence_id': str(adult.pk),
                'customer': customer,
                'basis': 'EXISTING_SALES_ASSOCIATE_ATTESTATION',
                'independent_ownership_verified': False,
                'signing_authorized': False,
            },
        )

        # Document preparation and actual document review
        # are separate from MSR approval.
        # Never invoke the obsolete commercial signing plan
        # or create an unperformed document review.

    # Native commercial workflow: prepare and hand off the
    # exact approved MSR without a second Sales Manager task.
    if (
        routine_commercial_approval
        and record.snapshot.get("installation_preference")
            in ("EARLY_SERVICE", "NORMAL_SERVICE")
    ):
        import logging
        from .approved_commercial_package_7471 import (
            automatic_commercial_handoff_7656,
        )

        try:
            with transaction.atomic():
                automatic_commercial_handoff_7656(
                    project_id=project.pk,
                    manager_id=actor.pk,
                )

        except Exception as exc:
            # Roll back the entire preparation savepoint.
            # Preserve the approved MSR and expose recovery.
            logging.getLogger(__name__).exception(
                "Automatic commercial preparation failed "
                "for project %s", project.pk
            )

            audit(
                actor,
                "approved_commercial.automatic_handoff_failed",
                project.pk,
                {
                    "msr_id": str(record.pk),
                    "msr_version": record.number,
                    "failure_type": type(exc).__name__,
                    "independent_approval_required": True,
                    "signing_authorized": False,
                },
            )

    return record

@transaction.atomic
def revise(actor, project_id, reason, expected_approved_id):
    project = Project.objects.select_for_update().get(pk=project_id)
    authorize(actor, project)
    if not reason.strip() or not project.current_approved_id or project.pending_id or project.state == 'CANCELLED':
        raise ValidationError('Revision requires an approved version, a reason, and no pending draft.')
    if str(project.current_approved_id) != expected_approved_id:
        raise ValidationError({'conflict': 'The approved version changed. Refresh first.'})
    number = (project.versions.aggregate(n=Max('number'))['n'] or 0) + 1
    draft = MSR.objects.create(project=project, number=number, source=project.current_approved, revision_reason=reason, created_by=actor, prepared_by=actor, snapshot=clear_authority(clear_age_verification(copy.deepcopy(project.current_approved.snapshot))))
    project.pending, project.state = draft, 'REVISED'
    project.save()
    audit(actor, 'msr.revised', project.id, {'msr_id': str(draft.id), 'source': str(draft.source_id), 'version': number, 'reason': reason})
    return draft

@transaction.atomic
def change_project_state(actor, project_id, action, reason, expected_state):
    project = Project.objects.select_for_update().get(pk=project_id)
    authorize(actor, project, approval=True)
    if not reason.strip() or project.state != expected_state:
        raise ValidationError('Supply a reason and refresh the current project state.')
    before = project.state
    if action == 'cancel' and before != 'CANCELLED':
        project.state = 'CANCELLED'
    elif action == 'reopen' and before == 'CANCELLED':
        project.state = project.pending.status if project.pending_id else 'APPROVED'
        if project.pending_id and project.pending.source_id and project.pending.status == 'DRAFT':
            project.state = 'REVISED'
    else:
        raise ValidationError('Invalid project state transition.')
    project.save()
    audit(actor, f'project.{action}', project.id, {'reason':reason,'previous_state':before,'state':project.state})
    return project
