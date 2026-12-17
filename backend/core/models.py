import uuid

from django.contrib.auth.models import AbstractUser

from django.db import models

from django.core.exceptions import ValidationError



class Role(models.TextChoices):

    CEO = 'CEO', 'Chief Executive Officer'

    MARKETING = 'MARKETING', 'Marketing'

    SALES_ASSOCIATE = 'SALES_ASSOCIATE', 'Sales Associate'

    SALES_MANAGER = 'SALES_MANAGER', 'Sales Manager'

    COMPTROLLER = 'COMPTROLLER', 'Comptroller'

    INSTALLATION_MANAGER = 'INSTALLATION_MANAGER', 'Installation Manager'

    TECHNICIAN = 'TECHNICIAN', 'Technician'

    ACCOUNTS_PAYABLE_ASSOCIATE = 'ACCOUNTS_PAYABLE_ASSOCIATE', 'Accounts Payable Associate'

    DATABASE_ADMINISTRATOR = 'DATABASE_ADMINISTRATOR', 'Database Administrator'



class User(AbstractUser):

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    role = models.CharField(max_length=32, choices=Role.choices)

    initials = models.CharField(max_length=8)

    session_security_token = models.UUIDField(default=uuid.uuid4, editable=False)



    def _get_session_auth_hash(self, secret=None):

        from django.utils.crypto import salted_hmac



        key_salt = "django.contrib.auth.models.AbstractBaseUser.get_session_auth_hash"

        value = f"{self.password}:{self.session_security_token}"

        return salted_hmac(

            key_salt,

            value,

            secret=secret,

            algorithm="sha256",

        ).hexdigest()



class Entity(models.Model):

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:

        abstract = True



class TemporaryDutyAuthorization(Entity):

    """Independently approved, time-limited temporary operational authority."""



    class Status(models.TextChoices):

        REQUESTED = 'REQUESTED', 'Requested'

        APPROVED = 'APPROVED', 'Approved'

        REJECTED = 'REJECTED', 'Rejected'

        REVOKED = 'REVOKED', 'Revoked'

        COMPLETED = 'COMPLETED', 'Completed'



    employee = models.ForeignKey(User, on_delete=models.PROTECT, related_name='temporary_duties')

    permanent_role = models.CharField(max_length=32, choices=Role.choices)

    temporary_role = models.CharField(max_length=32, choices=Role.choices)

    requested_by = models.ForeignKey(User, on_delete=models.PROTECT, related_name='temporary_duties_requested')

    approved_by = models.ForeignKey(User, on_delete=models.PROTECT, related_name='temporary_duties_approved', null=True, blank=True)

    reason = models.TextField()

    starts_at = models.DateTimeField()

    ends_at = models.DateTimeField()

    status = models.CharField(max_length=20, choices=Status.choices, default=Status.REQUESTED)

    decided_at = models.DateTimeField(null=True, blank=True)

    revoked_at = models.DateTimeField(null=True, blank=True)

    closed_at = models.DateTimeField(null=True, blank=True)


    class Scope(models.TextChoices):
        GENERAL = "GENERAL", "General temporary duty"
        INSTALLATION_COVERAGE = (
            "INSTALLATION_COVERAGE",
            "Project-specific Installation Manager coverage",
        )

    authorization_scope = models.CharField(
        max_length=32,
        choices=Scope.choices,
        default=Scope.GENERAL,
    )



class Customer(Entity):

    legal_name = models.CharField(max_length=250)

    billing_address = models.TextField()

    email = models.EmailField(blank=True)

    phone = models.CharField(max_length=40, blank=True)

    archived = models.BooleanField(default=False)

    created_by = models.ForeignKey(User, on_delete=models.PROTECT)



class Contact(Entity):

    customer = models.ForeignKey(Customer, on_delete=models.PROTECT, related_name='contacts')

    name = models.CharField(max_length=250)

    relationship = models.CharField(max_length=100, blank=True)

    email = models.EmailField(blank=True)

    phone = models.CharField(max_length=40, blank=True)

    primary = models.BooleanField(default=False)

    class Meta:

        constraints = [models.UniqueConstraint(fields=['customer'], condition=models.Q(primary=True), name='one_primary_contact')]



class Project(Entity):

    code = models.CharField(max_length=80, unique=True)

    customer = models.ForeignKey(Customer, on_delete=models.PROTECT)

    location = models.TextField()

    sales_associate = models.ForeignKey(User, on_delete=models.PROTECT, related_name='sales_projects')

    ownership_revision = models.PositiveBigIntegerField(default=0)

    reviewer = models.ForeignKey(User, on_delete=models.PROTECT, related_name='review_projects')

    state = models.CharField(max_length=20, default='DRAFT')



    # Separate commercial opportunity disposition from operational Project.state.

    # NULL means historical sales disposition has not been established.

    class SalesStatus(models.TextChoices):

        ACTIVE = "ACTIVE", "Active"

        WON = "WON", "Won"

        LOST = "LOST", "Lost"

        CANCELLED = "CANCELLED", "Cancelled"

        INACTIVE = "INACTIVE", "Inactive"



    sales_status = models.CharField(

        max_length=16,

        choices=SalesStatus.choices,

        null=True,

        blank=True,

        default=None,

    )



    current_approved = models.ForeignKey('MSR', null=True, blank=True, on_delete=models.PROTECT, related_name='+')

    pending = models.ForeignKey('MSR', null=True, blank=True, on_delete=models.PROTECT, related_name='+')



class TemporaryProjectAccessAuthorization(Entity):

    """Independently approved, project-specific temporary operational access."""



    class Status(models.TextChoices):

        REQUESTED = 'REQUESTED', 'Requested'

        APPROVED = 'APPROVED', 'Approved'

        REJECTED = 'REJECTED', 'Rejected'

        REVOKED = 'REVOKED', 'Revoked'

        COMPLETED = 'COMPLETED', 'Completed'



    temporary_duty = models.ForeignKey(

        TemporaryDutyAuthorization,

        on_delete=models.PROTECT,

        related_name='project_access_authorizations',

    )

    employee = models.ForeignKey(

        User,

        on_delete=models.PROTECT,

        related_name='temporary_project_access',

    )

    project = models.ForeignKey(

        Project,

        on_delete=models.PROTECT,

        related_name='temporary_access_authorizations',

    )

    requested_by = models.ForeignKey(

        User,

        on_delete=models.PROTECT,

        related_name='temporary_project_access_requested',

    )

    approved_by = models.ForeignKey(

        User,

        null=True,

        blank=True,

        on_delete=models.PROTECT,

        related_name='temporary_project_access_approved',

    )

    reason = models.TextField()

    starts_at = models.DateTimeField()

    ends_at = models.DateTimeField()

    status = models.CharField(

        max_length=20,

        choices=Status.choices,

        default=Status.REQUESTED,

    )

    decided_at = models.DateTimeField(null=True, blank=True)

    revoked_at = models.DateTimeField(null=True, blank=True)

    closed_at = models.DateTimeField(null=True, blank=True)





class MSR(Entity):

    project = models.ForeignKey(Project, on_delete=models.PROTECT, related_name='versions')

    number = models.PositiveIntegerField(default=1)

    status = models.CharField(max_length=20, default='DRAFT')

    snapshot = models.JSONField(default=dict)

    created_by = models.ForeignKey(User, on_delete=models.PROTECT, related_name='+')

    prepared_by = models.ForeignKey(User, on_delete=models.PROTECT, related_name='+')

    source = models.ForeignKey('self', null=True, blank=True, on_delete=models.PROTECT)

    revision_reason = models.TextField(blank=True)

    edit_sequence = models.PositiveIntegerField(default=0)

    submitted_at = models.DateTimeField(null=True, blank=True)

    approved_at = models.DateTimeField(null=True, blank=True)

    approved_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.PROTECT, related_name='+')

    class Meta:

        constraints = [models.UniqueConstraint(fields=['project', 'number'], name='project_version_unique')]

    def save(self, *args, **kwargs):

        old = type(self).objects.filter(pk=self.pk).first()

        if old and old.status == 'APPROVED':

            raise ValidationError('Approved versions are immutable. Create a revision.')

        if old and old.status == 'SUBMITTED' and old.snapshot != self.snapshot:

            raise ValidationError('Submitted commercial fields are frozen.')

        super().save(*args, **kwargs)



class CEOPaymentException(Entity):

    """Project- and MSR-specific authorization for payment after completion."""



    class Status(models.TextChoices):

        REQUESTED = 'REQUESTED', 'Requested'

        APPROVED = 'APPROVED', 'Approved'

        REJECTED = 'REJECTED', 'Rejected'

        REVOKED = 'REVOKED', 'Revoked'



    project = models.ForeignKey(

        Project,

        on_delete=models.PROTECT,

        related_name='ceo_payment_exceptions',

    )

    msr = models.ForeignKey(

        MSR,

        on_delete=models.PROTECT,

        related_name='ceo_payment_exceptions',

    )

    requested_by = models.ForeignKey(

        User,

        on_delete=models.PROTECT,

        related_name='payment_exceptions_requested',

    )

    request_reason = models.TextField()

    status = models.CharField(

        max_length=20,

        choices=Status.choices,

        default=Status.REQUESTED,

    )

    decided_by = models.ForeignKey(

        User,

        null=True,

        blank=True,

        on_delete=models.PROTECT,

        related_name='payment_exceptions_decided',

    )

    decision_reason = models.TextField(blank=True)

    decided_at = models.DateTimeField(null=True, blank=True)

    revoked_by = models.ForeignKey(

        User,

        null=True,

        blank=True,

        on_delete=models.PROTECT,

        related_name='payment_exceptions_revoked',

    )

    revocation_reason = models.TextField(blank=True)

    revoked_at = models.DateTimeField(null=True, blank=True)



    class Meta:

        constraints = [

            models.UniqueConstraint(

                fields=['msr'],

                name='unique_ceo_payment_exception_per_msr',

            ),

        ]



class AuditHead(models.Model):

    id = models.PositiveIntegerField(primary_key=True, default=1)

    sequence = models.PositiveBigIntegerField(default=0)

    digest = models.CharField(max_length=64, default='0' * 64)



class AuditEvent(Entity):

    sequence = models.PositiveBigIntegerField(unique=True)

    actor = models.ForeignKey(User, on_delete=models.PROTECT)

    action = models.CharField(max_length=80)

    entity_id = models.UUIDField()

    payload = models.JSONField()

    previous_hash = models.CharField(max_length=64)

    digest = models.CharField(max_length=64)

    def save(self, *args, **kwargs):

        if type(self).objects.filter(pk=self.pk).exists():

            raise ValidationError('Audit events are append-only.')

        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):

        raise ValidationError('Audit events cannot be deleted.')



class TemporaryDutyActivity(Entity):

    """Audit-linked record of an action performed under temporary authority."""



    authorization = models.ForeignKey(

        TemporaryDutyAuthorization,

        on_delete=models.PROTECT,

        related_name='activities',

    )

    employee = models.ForeignKey(

        User,

        on_delete=models.PROTECT,

        related_name='temporary_duty_activities',

    )

    audit_event = models.OneToOneField(

        AuditEvent,

        on_delete=models.PROTECT,

        related_name='temporary_duty_activity',

    )



class Outbox(Entity):

    event = models.OneToOneField(AuditEvent, on_delete=models.PROTECT)

    topic = models.CharField(max_length=80)

    payload = models.JSONField()

    delivered_at = models.DateTimeField(null=True, blank=True)



class LocalCounter(models.Model):

    # Development only. Production uses a PostgreSQL sequence, outside rollback.

    id = models.PositiveIntegerField(primary_key=True, default=1)

    value = models.PositiveIntegerField(default=100)





class Document(Entity):

    class Kind(models.TextChoices):

        CONTRACT = 'CONTRACT', 'Project SOW agreement'

        INVOICE = 'INVOICE', 'HVAC invoice'

        RECEIPT = 'RECEIPT', 'Final customer Receipt'

        COMPLETION_FINANCED = 'COMPLETION_FINANCED', 'Financed completion certificate'

        COMPLETION_NON_FINANCED = 'COMPLETION_NON_FINANCED', 'Non-financed completion certificate'
        SCOPE_OF_WORK = ('SCOPE_OF_WORK', 'Project Scope of Work')
        DEPOSIT_RECEIPT = ('DEPOSIT_RECEIPT', 'Deposit Receipt')
        EXPEDITED_SERVICE = ('EXPEDITED_SERVICE', 'Request for Expedited Service')

    msr = models.ForeignKey(MSR, on_delete=models.PROTECT, related_name='documents')

    kind = models.CharField(max_length=32, choices=Kind.choices)

    created_by = models.ForeignKey(User, on_delete=models.PROTECT)

    status = models.CharField(max_length=20, default='PREPARATION')

    filename = models.CharField(max_length=200)

    template_sha256 = models.CharField(max_length=64)

    snapshot_sha256 = models.CharField(max_length=64)

    pdf_sha256 = models.CharField(max_length=64)

    renderer_version = models.CharField(max_length=20)

    values = models.JSONField()

    content = models.BinaryField()

    class Meta:

        constraints = [models.UniqueConstraint(fields=['msr', 'kind', 'template_sha256', 'renderer_version'], name='document_generation_unique')]

    def save(self, *args, **kwargs):

        if type(self).objects.filter(pk=self.pk).exists():

            raise ValidationError('Generated documents are immutable.')

        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):

        raise ValidationError('Generated documents cannot be deleted.')







class NativeSignatureEvidence(Entity):
    """Immutable native handwritten signature evidence."""

    class SignerRole(models.TextChoices):
        CUSTOMER = "CUSTOMER", "Customer"
        GECC = "GECC", "GECC"
        INSTALLATION_MANAGER = "INSTALLATION_MANAGER", "Installation Manager"

    document = models.ForeignKey(
        Document,
        on_delete=models.PROTECT,
        related_name="native_signature_evidence",
    )

    msr = models.ForeignKey(
        MSR,
        on_delete=models.PROTECT,
        related_name="native_signature_evidence",
    )

    authorization = models.ForeignKey(
        "core.CustomerSignerAuthorization",
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="native_signature_evidence",
    )

    signer_user = models.ForeignKey(
        User,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="native_signatures",
    )

    captured_by = models.ForeignKey(
        User,
        on_delete=models.PROTECT,
        related_name="witnessed_native_signatures",
    )

    signer_role = models.CharField(
        max_length=32,
        choices=SignerRole.choices,
    )

    signer_name = models.CharField(max_length=250)
    signer_email = models.EmailField(blank=True)

    signature_strokes = models.JSONField()
    signature_sha256 = models.CharField(max_length=64)
    document_sha256 = models.CharField(max_length=64)
    evidence_sha256 = models.CharField(max_length=64)

    consent_version = models.CharField(max_length=40)
    signed_at = models.DateTimeField()

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["document", "signer_role"],
                name="native_signature_document_role_unique",
            ),
        ]

    def save(self, *args, **kwargs):
        if type(self).objects.filter(pk=self.pk).exists():
            raise ValidationError(
                "Native signature evidence is immutable."
            )
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValidationError(
            "Native signature evidence cannot be deleted."
        )


class NativeSignedDocument(Entity):
    """Immutable final PDF containing the verified native signatures."""

    document = models.OneToOneField(
        Document,
        on_delete=models.PROTECT,
        related_name="native_signed_document",
    )

    msr = models.ForeignKey(
        MSR,
        on_delete=models.PROTECT,
        related_name="native_signed_documents",
    )

    assembled_by = models.ForeignKey(
        User,
        on_delete=models.PROTECT,
        related_name="assembled_native_signed_documents",
    )

    original_pdf_sha256 = models.CharField(max_length=64)
    signed_pdf_sha256 = models.CharField(max_length=64)

    filename = models.CharField(max_length=250)
    signed_pdf = models.BinaryField()

    signed_at = models.DateTimeField()

    def save(self, *args, **kwargs):
        if type(self).objects.filter(pk=self.pk).exists():
            raise ValidationError(
                "Native signed documents are immutable."
            )
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValidationError(
            "Native signed documents cannot be deleted."
        )




class CustomerSignatureEvidence(Entity):

    """Immutable evidence of a verified customer or GECC signature."""



    class DocumentKind(models.TextChoices):

        CONTRACT = 'CONTRACT', 'Contract'

        INVOICE = 'INVOICE', 'Invoice'



    class SignerRole(models.TextChoices):

        CUSTOMER = 'CUSTOMER', 'Customer'

        GECC = 'GECC', 'GECC'



    msr = models.ForeignKey(

        MSR,

        on_delete=models.PROTECT,

        related_name='signature_evidence',

    )



    document_kind = models.CharField(

        max_length=20,

        choices=DocumentKind.choices,

    )



    signer_role = models.CharField(

        max_length=20,

        choices=SignerRole.choices,

    )



    signer_name = models.CharField(

        max_length=250,

    )



    signer_email = models.EmailField()



    signed_at = models.DateTimeField()



    provider_reference = models.CharField(

        max_length=250,

    )



    digest = models.CharField(

        max_length=64,

    )



    class Meta:

        constraints = [

            models.UniqueConstraint(

                fields=[

                    'msr',

                    'document_kind',

                    'signer_role',

                    'digest',

                ],

                name='customer_signature_evidence_unique',

            ),

        ]



    def save(self, *args, **kwargs):

        if type(self).objects.filter(pk=self.pk).exists():

            raise ValidationError('Signature evidence is immutable.')

        super().save(*args, **kwargs)



    def delete(self, *args, **kwargs):

        raise ValidationError('Signature evidence cannot be deleted.')





class SigningPlan(Entity):

    """Immutable recipient/routing review; never evidence of sending or signing."""

    msr = models.ForeignKey(MSR, on_delete=models.PROTECT, related_name='signing_plans')

    group = models.CharField(max_length=32)

    created_by = models.ForeignKey(User, on_delete=models.PROTECT)

    review = models.JSONField()

    digest = models.CharField(max_length=64)

    class Meta:

        constraints = [models.UniqueConstraint(fields=['msr', 'group', 'digest'], name='signing_review_unique')]

    def save(self, *args, **kwargs):

        if type(self).objects.filter(pk=self.pk).exists():

            raise ValidationError('Signing reviews are immutable.')

        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):

        raise ValidationError('Signing reviews cannot be deleted.')





class DocusignChallenge(Entity):

    actor = models.ForeignKey(User, on_delete=models.PROTECT)

    state_digest = models.CharField(max_length=64, unique=True)

    session_digest = models.CharField(max_length=64)

    configuration_digest = models.CharField(max_length=64)

    expires_at = models.DateTimeField()

    consumed_at = models.DateTimeField(null=True)

    context = models.JSONField(default=dict)





class DocusignVerification(Entity):

    """Account verification evidence only; access/refresh tokens are never stored."""

    actor = models.ForeignKey(User, on_delete=models.PROTECT)

    challenge = models.OneToOneField(DocusignChallenge, on_delete=models.PROTECT)

    identity = models.JSONField()

    digest = models.CharField(max_length=64)

    class Meta:

        ordering = ['-created_at']

    def save(self, *args, **kwargs):

        if type(self).objects.filter(pk=self.pk).exists():

            raise ValidationError('Docusign verification evidence is immutable.')

        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):

        raise ValidationError('Docusign verification evidence cannot be deleted.')





class SandboxPackage(Entity):

    """Immutable test-only PDFs and routing; never authorization for live signing."""

    plan = models.OneToOneField(SigningPlan, on_delete=models.PROTECT, related_name='sandbox_package')

    created_by = models.ForeignKey(User, on_delete=models.PROTECT)

    payload = models.JSONField()

    digest = models.CharField(max_length=64)

    def save(self, *args, **kwargs):

        if type(self).objects.filter(pk=self.pk).exists():

            raise ValidationError('Sandbox packages are immutable.')

        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):

        raise ValidationError('Sandbox packages cannot be deleted.')





class SandboxAttempt(Entity):

    package = models.OneToOneField(SandboxPackage, on_delete=models.PROTECT, related_name='attempt')

    actor = models.ForeignKey(User, on_delete=models.PROTECT)

    challenge = models.OneToOneField(DocusignChallenge, null=True, on_delete=models.PROTECT)

    state = models.CharField(max_length=32, default='AUTH_PENDING')

    account_id = models.CharField(max_length=36)

    envelope_id = models.CharField(max_length=36, blank=True)

    evidence = models.JSONField(default=dict)





class ProjectEvidence(Entity):

    msr = models.ForeignKey(MSR, on_delete=models.PROTECT, related_name='verification_evidence')

    kind = models.CharField(max_length=32)

    created_by = models.ForeignKey(User, on_delete=models.PROTECT)

    data = models.JSONField()

    digest = models.CharField(max_length=64)

    def save(self, *args, **kwargs):

        if type(self).objects.filter(pk=self.pk).exists():

            raise ValidationError('Verification evidence is immutable.')

        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):

        raise ValidationError('Verification evidence cannot be deleted.')



class InstallationSchedule(Entity):

    """Controlled installation scheduling record."""



    class Status(models.TextChoices):

        SCHEDULED = 'SCHEDULED', 'Scheduled'

        COMPLETED = 'COMPLETED', 'Completed'

        CANCELLED = 'CANCELLED', 'Cancelled'



    project = models.ForeignKey(

        Project,

        on_delete=models.PROTECT,

        related_name='installation_schedules',

    )



    scheduled_date = models.DateField()



    status = models.CharField(

        max_length=20,

        choices=Status.choices,

        default=Status.SCHEDULED,

    )



    installation_manager = models.ForeignKey(

        User,

        on_delete=models.PROTECT,

        related_name='installations_managed',

    )



    scheduled_by = models.ForeignKey(

        User,

        on_delete=models.PROTECT,

        related_name='installations_scheduled',

    )



    completed_at = models.DateTimeField(

        null=True,

        blank=True,

    )



    cancelled_at = models.DateTimeField(

        null=True,

        blank=True,

    )



    class Meta:

        constraints = [

            models.UniqueConstraint(

                fields=['project'],

                condition=models.Q(status='SCHEDULED'),

                name='one_active_installation_schedule_per_project',

            ),

        ]



class ProjectTechnicalAssignment(Entity):

    """Controlled assignment of technical responsibility to a project."""



    class Status(models.TextChoices):

        ACTIVE = 'ACTIVE', 'Active'

        ENDED = 'ENDED', 'Ended'



    project = models.ForeignKey(

        Project,

        on_delete=models.PROTECT,

        related_name='technical_assignments',

    )



    technical_associate = models.ForeignKey(

        User,

        on_delete=models.PROTECT,

        related_name='technical_project_assignments',

    )



    assigned_by = models.ForeignKey(

        User,

        on_delete=models.PROTECT,

        related_name='technical_assignments_created',

    )



    status = models.CharField(

        max_length=20,

        choices=Status.choices,

        default=Status.ACTIVE,

    )



    effective_date = models.DateField()



    ended_at = models.DateTimeField(

        null=True,

        blank=True,

    )



    class Meta:

        constraints = [

            models.UniqueConstraint(

                fields=['project', 'technical_associate'],

                condition=models.Q(status='ACTIVE'),

                name='unique_active_technician_per_project',

            ),

        ]



class ReleasePackage(Entity):

    plan = models.ForeignKey(SigningPlan, on_delete=models.PROTECT, related_name='release_packages')

    created_by = models.ForeignKey(User, on_delete=models.PROTECT)

    payload = models.JSONField()

    digest = models.CharField(max_length=64)

    class Meta:

        constraints = [models.UniqueConstraint(fields=['plan', 'digest'], name='release_package_unique')]

    def save(self, *args, **kwargs):

        if type(self).objects.filter(pk=self.pk).exists():

            raise ValidationError('Release packages are immutable.')

        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):

        raise ValidationError('Release packages cannot be deleted.')





class ReleaseApproval(Entity):

    package = models.ForeignKey(ReleasePackage, on_delete=models.PROTECT, related_name='decisions')

    created_by = models.ForeignKey(User, on_delete=models.PROTECT)

    decision = models.CharField(max_length=20)

    note = models.TextField()

    package_digest = models.CharField(max_length=64)

    digest = models.CharField(max_length=64)

    def save(self, *args, **kwargs):

        if type(self).objects.filter(pk=self.pk).exists():

            raise ValidationError('Release decisions are immutable.')

        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):

        raise ValidationError('Release decisions cannot be deleted.')





class SandboxObservation(Entity):

    """Immutable read-only provider check; never proof of signed work or permission to send."""

    attempt = models.ForeignKey(SandboxAttempt, on_delete=models.PROTECT, related_name='observations')

    challenge = models.OneToOneField(DocusignChallenge, on_delete=models.PROTECT)

    created_by = models.ForeignKey(User, on_delete=models.PROTECT)

    evidence = models.JSONField()

    digest = models.CharField(max_length=64)



    def save(self, *args, **kwargs):

        if type(self).objects.filter(pk=self.pk).exists():

            raise ValidationError('Sandbox observations are immutable.')

        super().save(*args, **kwargs)



    def delete(self, *args, **kwargs):

        raise ValidationError('Sandbox observations cannot be deleted.')





class ImmutableSigningTestRecord(Entity):

    class Meta:

        abstract = True

    def save(self, *args, **kwargs):

        if type(self).objects.filter(pk=self.pk).exists():

            raise ValidationError('Signing-test records are immutable.')

        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):

        raise ValidationError('Signing-test records cannot be deleted.')





class SigningTestPackage(ImmutableSigningTestRecord):

    source = models.ForeignKey(ReleasePackage, on_delete=models.PROTECT, related_name='signing_tests')

    created_by = models.ForeignKey(User, on_delete=models.PROTECT)

    payload = models.JSONField()

    digest = models.CharField(max_length=64)

    class Meta:

        constraints = [models.UniqueConstraint(fields=['source','digest'], name='signing_test_package_unique')]





class SigningTestDecision(ImmutableSigningTestRecord):

    package = models.ForeignKey(SigningTestPackage, on_delete=models.PROTECT, related_name='decisions')

    created_by = models.ForeignKey(User, on_delete=models.PROTECT)

    decision = models.CharField(max_length=20)

    note = models.TextField()

    digest = models.CharField(max_length=64)





class SigningTestAttempt(Entity):

    package = models.OneToOneField(SigningTestPackage, on_delete=models.PROTECT, related_name='attempt')

    actor = models.ForeignKey(User, on_delete=models.PROTECT)

    challenge = models.OneToOneField(DocusignChallenge, null=True, on_delete=models.PROTECT)

    account_id = models.CharField(max_length=36)

    envelope_id = models.CharField(max_length=36, blank=True)

    state = models.CharField(max_length=32, default='AUTH_PENDING')

    first_send_started_at = models.DateTimeField(null=True)





class SigningTestObservation(ImmutableSigningTestRecord):

    attempt = models.ForeignKey(SigningTestAttempt, on_delete=models.PROTECT, related_name='observations')

    challenge = models.OneToOneField(DocusignChallenge, on_delete=models.PROTECT)

    created_by = models.ForeignKey(User, on_delete=models.PROTECT)

    evidence = models.JSONField()

    digest = models.CharField(max_length=64)





class SigningTestDocument(ImmutableSigningTestRecord):

    attempt = models.ForeignKey(SigningTestAttempt, on_delete=models.PROTECT, related_name='retained_documents')

    observation = models.ForeignKey(SigningTestObservation, on_delete=models.PROTECT)

    document_id = models.CharField(max_length=20)

    kind = models.CharField(max_length=32)

    filename = models.CharField(max_length=250)

    content = models.BinaryField()

    pdf_sha256 = models.CharField(max_length=64)

    class Meta:

        constraints = [models.UniqueConstraint(fields=['attempt','document_id'], name='signing_test_document_unique')]



class CompletionEnvelopeAttempt(Entity):

    """Production envelope attempt foundation; no send capability."""

    release_package = models.OneToOneField(ReleasePackage, on_delete=models.PROTECT, related_name="completion_envelope_attempt")

    initiated_by = models.ForeignKey(User, on_delete=models.PROTECT)

    provider_account_id = models.CharField(max_length=100)

    provider_envelope_id = models.CharField(max_length=100, blank=True)

    state = models.CharField(max_length=32, default="AUTH_PENDING")

    first_send_started_at = models.DateTimeField(null=True)



class CompletionSignatureVerification(Entity):

    """Immutable provider-verification observation; not independently proof of completion."""

    release_package = models.ForeignKey(ReleasePackage, on_delete=models.PROTECT, related_name='completion_signature_verifications')

    verified_by = models.ForeignKey(User, on_delete=models.PROTECT)

    provider_account_id = models.CharField(max_length=100)

    provider_envelope_id = models.CharField(max_length=100)

    evidence = models.JSONField()

    digest = models.CharField(max_length=64)



    def save(self, *args, **kwargs):

        if type(self).objects.filter(pk=self.pk).exists():

            raise ValidationError('Completion signature verification records are immutable.')

        super().save(*args, **kwargs)



    def delete(self, *args, **kwargs):

        raise ValidationError('Completion signature verification records cannot be deleted.')



class CompletionSignatureDocument(Entity):

    """Immutable retained completion-signature PDF; not independently proof of completion."""

    verification = models.ForeignKey(CompletionSignatureVerification, on_delete=models.PROTECT, related_name='retained_documents')

    document_id = models.CharField(max_length=20)

    kind = models.CharField(max_length=32)

    filename = models.CharField(max_length=250)

    content = models.BinaryField()

    pdf_sha256 = models.CharField(max_length=64)



    class Meta:

        constraints = [

            models.UniqueConstraint(fields=['verification', 'document_id'], name='completion_signature_document_unique')

        ]



    def save(self, *args, **kwargs):

        if type(self).objects.filter(pk=self.pk).exists():

            raise ValidationError('Retained completion-signature documents are immutable.')

        super().save(*args, **kwargs)



    def delete(self, *args, **kwargs):

        raise ValidationError('Retained completion-signature documents cannot be deleted.')



class Contractor(Entity):

    """Permanent identity for a GECC independent contractor."""



    contractor_number = models.CharField(max_length=20, unique=True)

    legal_name = models.CharField(max_length=250)

    email = models.EmailField(blank=True)

    phone = models.CharField(max_length=40, blank=True)

    mailing_address = models.TextField(blank=True)



    user = models.OneToOneField(

        User,

        null=True,

        blank=True,

        on_delete=models.PROTECT,

        related_name='contractor_profile',

    )



    created_by = models.ForeignKey(

        User,

        on_delete=models.PROTECT,

        related_name='contractors_created',

    )



    def __str__(self):

        return f"{self.contractor_number} - {self.legal_name}"



class ContractorEngagement(Entity):

    """A distinct period of service for a GECC contractor."""



    class Status(models.TextChoices):

        PENDING = 'PENDING', 'Pending Onboarding'

        ACTIVE = 'ACTIVE', 'Active'

        INACTIVE = 'INACTIVE', 'Inactive'

        TERMINATED = 'TERMINATED', 'Terminated'



    contractor = models.ForeignKey(

        Contractor,

        on_delete=models.PROTECT,

        related_name='engagements',

    )



    engagement_code = models.CharField(max_length=30, unique=True)

    role_description = models.CharField(max_length=150)

    start_date = models.DateField(null=True, blank=True)

    end_date = models.DateField(null=True, blank=True)



    status = models.CharField(

        max_length=20,

        choices=Status.choices,

        default=Status.PENDING,

    )



    created_by = models.ForeignKey(

        User,

        on_delete=models.PROTECT,

        related_name='contractor_engagements_created',

    )



    class Meta:

        ordering = ['contractor', 'start_date']



    def __str__(self):

        return f"{self.engagement_code} - {self.contractor.legal_name}"



class ContractorOnboardingDocument(Entity):

    """Tracks restricted contractor onboarding documents."""



    class Kind(models.TextChoices):

        W9 = 'W9', 'W-9 Tax Form'

        LICENSE_FRONT = 'LICENSE_FRONT', "Driver's License Front"

        LICENSE_BACK = 'LICENSE_BACK', "Driver's License Back"

        AGREEMENT = 'AGREEMENT', 'Independent Contractor Agreement'



    class Status(models.TextChoices):

        PENDING = 'PENDING', 'Pending Review'

        APPROVED = 'APPROVED', 'Approved'

        REJECTED = 'REJECTED', 'Rejected'



    engagement = models.ForeignKey(

        ContractorEngagement,

        on_delete=models.PROTECT,

        related_name='onboarding_documents',

    )



    kind = models.CharField(max_length=30, choices=Kind.choices)

    storage_reference = models.CharField(max_length=500)



    status = models.CharField(

        max_length=20,

        choices=Status.choices,

        default=Status.PENDING,

    )



    uploaded_at = models.DateTimeField(auto_now_add=True)



    reviewed_by = models.ForeignKey(

        User,

        null=True,

        blank=True,

        on_delete=models.PROTECT,

        related_name='contractor_documents_reviewed',

    )



    reviewed_at = models.DateTimeField(null=True, blank=True)

    review_note = models.TextField(blank=True)



    class Meta:

        ordering = ['engagement', 'kind', '-uploaded_at']



    def __str__(self):

        return f"{self.engagement.engagement_code} - {self.kind}"



class ContractorCompensationPlan(Entity):

    """Versioned compensation terms for a contractor engagement."""



    class Status(models.TextChoices):

        DRAFT = 'DRAFT', 'Draft'

        APPROVED = 'APPROVED', 'Approved'

        SUPERSEDED = 'SUPERSEDED', 'Superseded'



    engagement = models.ForeignKey(

        ContractorEngagement,

        on_delete=models.PROTECT,

        related_name='compensation_plans',

    )

    version = models.PositiveIntegerField()

    status = models.CharField(

        max_length=20,

        choices=Status.choices,

        default=Status.DRAFT,

    )

    effective_date = models.DateField()

    compensation_terms = models.JSONField(default=dict)

    created_by = models.ForeignKey(

        User,

        on_delete=models.PROTECT,

        related_name='contractor_compensation_plans_created',

    )

    approved_by = models.ForeignKey(

        User,

        null=True,

        blank=True,

        on_delete=models.PROTECT,

        related_name='contractor_compensation_plans_approved',

    )

    approved_at = models.DateTimeField(null=True, blank=True)



    class Meta:

        constraints = [

            models.UniqueConstraint(

                fields=['engagement', 'version'],

                name='contractor_compensation_version_unique',

            ),

        ]

        ordering = ['engagement', '-version']



    def __str__(self):

        return f'{self.engagement.engagement_code} - Compensation v{self.version}'





class CustomerPayment(Entity):

    """Customer payment receipt awaiting or holding verification."""



    class Status(models.TextChoices):

        PENDING = 'PENDING', 'Pending Verification'

        VERIFIED = 'VERIFIED', 'Verified'

        REJECTED = 'REJECTED', 'Rejected'



    class Kind(models.TextChoices):

        DEPOSIT = 'DEPOSIT', 'Deposit'

        FINAL = 'FINAL', 'Final Payment'

        FULL = 'FULL', 'Full Payment'



    project = models.ForeignKey(

        Project,

        on_delete=models.PROTECT,

        related_name='customer_payments',

    )



    msr = models.ForeignKey(

        MSR,

        on_delete=models.PROTECT,

        related_name='customer_payments',

    )



    kind = models.CharField(

        max_length=20,

        choices=Kind.choices,

    )



    amount = models.DecimalField(

        max_digits=12,

        decimal_places=2,

    )



    class Method(models.TextChoices):

        UNKNOWN = "UNKNOWN", "Not recorded"

        CHECK = "CHECK", "Check"

        CREDIT_CARD = "CREDIT_CARD", "Credit card"

        DEBIT_CARD = "DEBIT_CARD", "Debit card"

        ACH = "ACH", "ACH / bank transfer"

        LENDING_PARTNER = "LENDING_PARTNER", "GECC lending partner"

        CASH = "CASH", "Cash"

        OTHER = "OTHER", "Other"



    payment_method = models.CharField(

        max_length=24,

        choices=Method.choices,

        default=Method.UNKNOWN,

    )



    payment_method_description = models.CharField(

        max_length=100,

        blank=True,

        default="",

    )



    received_date = models.DateField()



    payment_reference = models.CharField(

        max_length=150,

    )



    status = models.CharField(

        max_length=20,

        choices=Status.choices,

        default=Status.PENDING,

    )



    recorded_by = models.ForeignKey(

        User,

        on_delete=models.PROTECT,

        related_name='customer_payments_recorded',

    )



    verified_by = models.ForeignKey(

        User,

        null=True,

        blank=True,

        on_delete=models.PROTECT,

        related_name='customer_payments_verified',

    )



    verified_at = models.DateTimeField(

        null=True,

        blank=True,

    )



    class Meta:

        ordering = ['project', 'received_date', 'created_at']



    def __str__(self):

        return f'{self.project.code} - {self.kind} - ${self.amount}'



class CustomerPaymentAdjustment(Entity):

    """Auditable refund or reversal of a customer payment."""



    class Kind(models.TextChoices):

        REFUND = 'REFUND', 'Refund'

        REVERSAL = 'REVERSAL', 'Payment Reversal'



    class Status(models.TextChoices):

        PENDING = 'PENDING', 'Pending Approval'

        APPROVED = 'APPROVED', 'Approved'

        REJECTED = 'REJECTED', 'Rejected'



    payment = models.ForeignKey(

        CustomerPayment,

        on_delete=models.PROTECT,

        related_name='adjustments',

    )



    kind = models.CharField(

        max_length=20,

        choices=Kind.choices,

    )



    amount = models.DecimalField(

        max_digits=12,

        decimal_places=2,

    )



    adjustment_date = models.DateField()



    adjustment_reference = models.CharField(

        max_length=150,

    )



    reason = models.TextField()



    status = models.CharField(

        max_length=20,

        choices=Status.choices,

        default=Status.PENDING,

    )



    recorded_by = models.ForeignKey(

        User,

        on_delete=models.PROTECT,

        related_name='payment_adjustments_recorded',

    )



    approved_by = models.ForeignKey(

        User,

        null=True,

        blank=True,

        on_delete=models.PROTECT,

        related_name='payment_adjustments_approved',

    )



    approved_at = models.DateTimeField(

        null=True,

        blank=True,

    )



    class Meta:

        ordering = ['payment', 'adjustment_date', 'created_at']



    def __str__(self):

        return (

            f'{self.payment.payment_reference} - '

            f'{self.kind} - ${self.amount}'

        )



class CustomerPaymentBankConfirmation(Entity):

    """Auditable bank availability confirmation for one customer payment."""



    payment = models.OneToOneField(

        CustomerPayment,

        on_delete=models.PROTECT,

        related_name='bank_confirmation',

    )

    bank_reference = models.CharField(max_length=150)

    confirmation_date = models.DateField()

    confirmation_method = models.CharField(max_length=100)

    confirmation_note = models.TextField()

    confirmed_by = models.ForeignKey(

        User,

        on_delete=models.PROTECT,

        related_name='customer_payment_bank_confirmations',

    )

    confirmed_at = models.DateTimeField()



    def __str__(self):

        return f'Bank confirmation for payment {self.payment_id}'





class ProjectCostRecord(Entity):

    """Versioned project costs linked to an approved MSR."""



    class Status(models.TextChoices):

        DRAFT = 'DRAFT', 'Draft'

        APPROVED = 'APPROVED', 'Approved'



    project = models.ForeignKey(

        Project,

        on_delete=models.PROTECT,

        related_name='cost_records',

    )

    msr = models.ForeignKey(

        MSR,

        on_delete=models.PROTECT,

        related_name='cost_records',

    )

    version = models.PositiveIntegerField()

    status = models.CharField(

        max_length=20,

        choices=Status.choices,

        default=Status.DRAFT,

    )



    equipment_cost = models.DecimalField(

        max_digits=12, decimal_places=2, default=0,

    )

    material_cost = models.DecimalField(

        max_digits=12, decimal_places=2, default=0,

    )

    dealer_fee = models.DecimalField(

        max_digits=12, decimal_places=2, default=0,

    )

    technician_cost = models.DecimalField(

        max_digits=12, decimal_places=2, default=0,

    )

    lead_cost = models.DecimalField(

        max_digits=12, decimal_places=2, default=3000,

    )

    damon_cost = models.DecimalField(

        max_digits=12, decimal_places=2, default=500,

    )

    jerry_cost = models.DecimalField(

        max_digits=12, decimal_places=2, default=250,

    )



    created_by = models.ForeignKey(

        User,

        on_delete=models.PROTECT,

        related_name='project_cost_records_created',

    )

    approved_by = models.ForeignKey(

        User,

        null=True,

        blank=True,

        on_delete=models.PROTECT,

        related_name='project_cost_records_approved',

    )

    approved_at = models.DateTimeField(

        null=True,

        blank=True,

    )



    class Meta:

        constraints = [

            models.UniqueConstraint(

                fields=['project', 'version'],

                name='project_cost_version_unique',

            ),

        ]

        ordering = ['project', '-version']



    def __str__(self):

        return f'{self.project.code} - Costs v{self.version}'



class CommissionRecord(Entity):

    """Versioned earned commission record from approved calculations."""



    class Status(models.TextChoices):

        DRAFT = 'DRAFT', 'Draft'

        APPROVED = 'APPROVED', 'Approved'



    class Kind(models.TextChoices):

        RYAN_VARIABLE = 'RYAN_VARIABLE', 'Ryan Variable Commission'

        DOUG_VARIABLE = 'DOUG_VARIABLE', 'Doug Variable Commission'



    project = models.ForeignKey(

        Project,

        on_delete=models.PROTECT,

        related_name='commission_records',

    )



    msr = models.ForeignKey(

        MSR,

        on_delete=models.PROTECT,

        related_name='commission_records',

    )



    kind = models.CharField(

        max_length=32,

        choices=Kind.choices,

    )



    status = models.CharField(

        max_length=20,

        choices=Status.choices,

        default=Status.DRAFT,

    )



    recipient = models.ForeignKey(

        User,

        on_delete=models.PROTECT,

        related_name='commission_records_received',

    )



    rate = models.DecimalField(

        max_digits=6,

        decimal_places=4,

    )



    basis_amount = models.DecimalField(

        max_digits=12,

        decimal_places=2,

    )



    deduction_amount = models.DecimalField(

        max_digits=12,

        decimal_places=2,

        default=0,

    )



    final_amount = models.DecimalField(

        max_digits=12,

        decimal_places=2,

    )



    calculation_snapshot = models.JSONField(

        default=dict,

    )



    created_by = models.ForeignKey(

        User,

        on_delete=models.PROTECT,

        related_name='commission_records_created',

    )



    approved_by = models.ForeignKey(

        User,

        null=True,

        blank=True,

        on_delete=models.PROTECT,

        related_name='commission_records_approved',

    )



    approved_at = models.DateTimeField(

        null=True,

        blank=True,

    )



    class Meta:

        constraints = [

            models.UniqueConstraint(

                fields=[

                    'project',

                    'kind',

                ],

                name='project_commission_kind_unique',

            ),

        ]

        ordering = ['project', 'kind']



    def __str__(self):

        return (

            f'{self.project.code} - '

            f'{self.kind} - ${self.final_amount}'

        )



class CommissionReport(Entity):

    """Biweekly commission report snapshot and approval record."""



    class Status(models.TextChoices):

        DRAFT = 'DRAFT', 'Draft'

        APPROVED = 'APPROVED', 'Approved'



    period_start = models.DateField()



    period_end = models.DateField()



    status = models.CharField(

        max_length=20,

        choices=Status.choices,

        default=Status.DRAFT,

    )



    report_snapshot = models.JSONField(

        default=dict,

    )



    created_by = models.ForeignKey(

        User,

        on_delete=models.PROTECT,

        related_name='commission_reports_created',

    )



    approved_by = models.ForeignKey(

        User,

        null=True,

        blank=True,

        on_delete=models.PROTECT,

        related_name='commission_reports_approved',

    )



    approved_at = models.DateTimeField(

        null=True,

        blank=True,

    )



    class Meta:

        constraints = [

            models.UniqueConstraint(

                fields=[

                    'period_start',

                    'period_end',

                ],

                name='commission_report_period_unique',

            ),

        ]



        ordering = [

            '-period_end',

            '-created_at',

        ]



    def __str__(self):

        return (

            f'Commission Report '

            f'{self.period_start} to {self.period_end}'

        )



class ContractorPaymentRecord(Entity):

    """Auditable contractor payment obligation and settlement record."""



    class Status(models.TextChoices):

        DRAFT = 'DRAFT', 'Draft'

        APPROVED = 'APPROVED', 'Approved'

        PAID = 'PAID', 'Paid'



    class Kind(models.TextChoices):

        FIXED_COMPENSATION = (

            'FIXED_COMPENSATION',

            'Fixed Compensation',

        )

        COMMISSION = (

            'COMMISSION',

            'Commission',

        )

        ADJUSTMENT = (

            'ADJUSTMENT',

            'Adjustment',

        )



    engagement = models.ForeignKey(

        ContractorEngagement,

        on_delete=models.PROTECT,

        related_name='payment_records',

    )



    compensation_plan = models.ForeignKey(

        ContractorCompensationPlan,

        on_delete=models.PROTECT,

        related_name='payment_records',

    )



    project = models.ForeignKey(

        Project,

        null=True,

        blank=True,

        on_delete=models.PROTECT,

        related_name='contractor_payment_records',

    )



    kind = models.CharField(

        max_length=32,

        choices=Kind.choices,

    )



    status = models.CharField(

        max_length=20,

        choices=Status.choices,

        default=Status.DRAFT,

    )



    payment_period_start = models.DateField()



    payment_period_end = models.DateField()



    basis_amount = models.DecimalField(

        max_digits=12,

        decimal_places=2,

    )



    deduction_amount = models.DecimalField(

        max_digits=12,

        decimal_places=2,

        default=0,

    )



    final_amount = models.DecimalField(

        max_digits=12,

        decimal_places=2,

    )



    calculation_snapshot = models.JSONField(

        default=dict,

    )



    created_by = models.ForeignKey(

        User,

        on_delete=models.PROTECT,

        related_name='contractor_payment_records_created',

    )



    approved_by = models.ForeignKey(

        User,

        null=True,

        blank=True,

        on_delete=models.PROTECT,

        related_name='contractor_payment_records_approved',

    )



    approved_at = models.DateTimeField(

        null=True,

        blank=True,

    )



    paid_at = models.DateTimeField(

        null=True,

        blank=True,

    )



    class Meta:

        ordering = [

            '-payment_period_end',

            '-created_at',

        ]



    def __str__(self):

        return (

            f'{self.engagement.engagement_code} '

            f'{self.kind} ${self.final_amount}'

        )



class ContractorPaymentIssuance(Entity):

    """CEO-recorded contractor payment issuance evidence."""



    class Method(models.TextChoices):

        ACH = 'ACH', 'ACH'

        WIRE = 'WIRE', 'Wire transfer'

        CHECK = 'CHECK', 'Check'

        OTHER = 'OTHER', 'Other'



    payment_record = models.OneToOneField(

        ContractorPaymentRecord,

        on_delete=models.PROTECT,

        related_name='payment_issuance',

    )

    issued_by = models.ForeignKey(

        User,

        on_delete=models.PROTECT,

        related_name='contractor_payments_issued',

    )

    issued_at = models.DateTimeField()

    amount = models.DecimalField(

        max_digits=12,

        decimal_places=2,

    )

    payment_method = models.CharField(

        max_length=16,

        choices=Method.choices,

    )

    transaction_reference = models.CharField(max_length=200)

    supporting_evidence = models.TextField(blank=True)



    def __str__(self):

        return f'Contractor payment issuance {self.payment_record_id}'





class ContractorPaymentSettlementVerification(Entity):

    """Independent Comptroller verification of contractor payment settlement."""



    payment_record = models.OneToOneField(

        ContractorPaymentRecord,

        on_delete=models.PROTECT,

        related_name='settlement_verification',

    )

    issuance = models.OneToOneField(

        ContractorPaymentIssuance,

        on_delete=models.PROTECT,

        related_name='settlement_verification',

    )

    verified_by = models.ForeignKey(

        User,

        on_delete=models.PROTECT,

        related_name='contractor_settlements_verified',

    )

    verified_at = models.DateTimeField()

    settlement_date = models.DateField()

    cleared_amount = models.DecimalField(

        max_digits=12,

        decimal_places=2,

    )

    evidence_reference = models.TextField()



    def __str__(self):

        return f'Contractor settlement verification {self.payment_record_id}'





class Employee(Entity):

    """GECC employee payroll identity."""



    class Status(models.TextChoices):

        ACTIVE = 'ACTIVE', 'Active'

        INACTIVE = 'INACTIVE', 'Inactive'

        TERMINATED = 'TERMINATED', 'Terminated'



    employee_number = models.CharField(

        max_length=20,

        unique=True,

    )



    legal_name = models.CharField(

        max_length=250,

    )



    email = models.EmailField(

        blank=True,

    )



    phone = models.CharField(

        max_length=40,

        blank=True,

    )



    user = models.OneToOneField(

        User,

        null=True,

        blank=True,

        on_delete=models.PROTECT,

        related_name='employee_profile',

    )



    status = models.CharField(

        max_length=20,

        choices=Status.choices,

        default=Status.ACTIVE,

    )



    hire_date = models.DateField()



    created_by = models.ForeignKey(

        User,

        on_delete=models.PROTECT,

        related_name='employees_created',

    )



    def __str__(self):

        return (

            f'{self.employee_number} - '

            f'{self.legal_name}'

        )



class EmployeeCompensationPlan(Entity):

    """Versioned compensation terms for a GECC employee."""



    class Status(models.TextChoices):

        DRAFT = 'DRAFT', 'Draft'

        APPROVED = 'APPROVED', 'Approved'

        SUPERSEDED = 'SUPERSEDED', 'Superseded'



    class Kind(models.TextChoices):

        SALARY = 'SALARY', 'Salary'

        HOURLY = 'HOURLY', 'Hourly'



    employee = models.ForeignKey(

        Employee,

        on_delete=models.PROTECT,

        related_name='compensation_plans',

    )



    version = models.PositiveIntegerField()



    kind = models.CharField(

        max_length=20,

        choices=Kind.choices,

    )



    status = models.CharField(

        max_length=20,

        choices=Status.choices,

        default=Status.DRAFT,

    )



    effective_date = models.DateField()



    compensation_terms = models.JSONField(

        default=dict,

    )



    created_by = models.ForeignKey(

        User,

        on_delete=models.PROTECT,

        related_name='employee_compensation_plans_created',

    )



    approved_by = models.ForeignKey(

        User,

        null=True,

        blank=True,

        on_delete=models.PROTECT,

        related_name='employee_compensation_plans_approved',

    )



    approved_at = models.DateTimeField(

        null=True,

        blank=True,

    )



    class Meta:

        constraints = [

            models.UniqueConstraint(

                fields=[

                    'employee',

                    'version',

                ],

                name='employee_compensation_version_unique',

            ),

        ]



        ordering = [

            'employee',

            '-version',

        ]



    def __str__(self):

        return (

            f'{self.employee.employee_number} '

            f'Compensation v{self.version}'

        )



class EmployeePayrollRecord(Entity):

    """Auditable employee payroll obligation and settlement record."""





    class Status(models.TextChoices):

        DRAFT = 'DRAFT', 'Draft'

        APPROVED = 'APPROVED', 'Approved'

        PAID = 'PAID', 'Paid'



    class Kind(models.TextChoices):

        SALARY = 'SALARY', 'Salary'

        HOURLY = 'HOURLY', 'Hourly'

        BONUS = 'BONUS', 'Bonus'

        ADJUSTMENT = 'ADJUSTMENT', 'Adjustment'



    employee = models.ForeignKey(

        Employee,

        on_delete=models.PROTECT,

        related_name='payroll_records',

    )



    compensation_plan = models.ForeignKey(

        EmployeeCompensationPlan,

        on_delete=models.PROTECT,

        related_name='payroll_records',

    )



    kind = models.CharField(

        max_length=32,

        choices=Kind.choices,

    )



    status = models.CharField(

        max_length=20,

        choices=Status.choices,

        default=Status.DRAFT,

    )



    payroll_period_start = models.DateField()



    payroll_period_end = models.DateField()



    gross_amount = models.DecimalField(

        max_digits=12,

        decimal_places=2,

    )



    deduction_amount = models.DecimalField(

        max_digits=12,

        decimal_places=2,

        default=0,

    )



    net_amount = models.DecimalField(

        max_digits=12,

        decimal_places=2,

    )



    calculation_snapshot = models.JSONField(

        default=dict,

    )



    created_by = models.ForeignKey(

        User,

        on_delete=models.PROTECT,

        related_name='employee_payroll_records_created',

    )



    approved_by = models.ForeignKey(

        User,

        null=True,

        blank=True,

        on_delete=models.PROTECT,

        related_name='employee_payroll_records_approved',

    )



    approved_at = models.DateTimeField(

        null=True,

        blank=True,

    )



    paid_at = models.DateTimeField(

        null=True,

        blank=True,

    )



    class Meta:

        ordering = [

            '-payroll_period_end',

            '-created_at',

        ]



    def __str__(self):

        return (

            f'{self.employee.employee_number} '

            f'{self.kind} ${self.net_amount}'

        )





class EmployeeProjectAllocation(Entity):

    """Controlled allocation of employee labor cost to projects."""



    class Status(models.TextChoices):

        DRAFT = 'DRAFT', 'Draft'

        APPROVED = 'APPROVED', 'Approved'

        SUPERSEDED = 'SUPERSEDED', 'Superseded'



    employee = models.ForeignKey(

        Employee,

        on_delete=models.PROTECT,

        related_name='project_allocations',

    )



    project = models.ForeignKey(

        Project,

        on_delete=models.PROTECT,

        related_name='employee_allocations',

    )



    allocation_percentage = models.DecimalField(

        max_digits=5,

        decimal_places=2,

    )



    effective_date = models.DateField()



    status = models.CharField(

        max_length=20,

        choices=Status.choices,

        default=Status.DRAFT,

    )



    created_by = models.ForeignKey(

        User,

        on_delete=models.PROTECT,

        related_name='employee_project_allocations_created',

    )



    approved_by = models.ForeignKey(

        User,

        null=True,

        blank=True,

        on_delete=models.PROTECT,

        related_name='employee_project_allocations_approved',

    )



    approved_at = models.DateTimeField(

        null=True,

        blank=True,

    )



    class Meta:

        constraints = [

            models.UniqueConstraint(

                fields=[

                    'employee',

                    'project',

                    'effective_date',

                ],

                name='employee_project_allocation_unique',

            ),

        ]



    def __str__(self):

        return (

            f'{self.employee.legal_name} - '

            f'{self.project.code} - '

            f'{self.allocation_percentage}%'

        )

class PayrollSummary(Entity):

    """Controlled payroll reporting snapshot."""



    class Status(models.TextChoices):

        DRAFT = 'DRAFT', 'Draft'

        APPROVED = 'APPROVED', 'Approved'



    period_start = models.DateField()



    period_end = models.DateField()



    contractor_total = models.DecimalField(

        max_digits=12,

        decimal_places=2,

        default=0,

    )



    employee_total = models.DecimalField(

        max_digits=12,

        decimal_places=2,

        default=0,

    )



    total_payroll_expense = models.DecimalField(

        max_digits=12,

        decimal_places=2,

    )



    summary_snapshot = models.JSONField(

        default=dict,

    )



    status = models.CharField(

        max_length=20,

        choices=Status.choices,

        default=Status.DRAFT,

    )



    created_by = models.ForeignKey(

        User,

        on_delete=models.PROTECT,

        related_name='payroll_summaries_created',

    )



    approved_by = models.ForeignKey(

        User,

        null=True,

        blank=True,

        on_delete=models.PROTECT,

        related_name='payroll_summaries_approved',

    )



    approved_at = models.DateTimeField(

        null=True,

        blank=True,

    )



    class Meta:

        constraints = [

            models.UniqueConstraint(

                fields=[

                    'period_start',

                    'period_end',

                ],

                name='payroll_summary_period_unique',

            ),

        ]



        ordering = [

            '-period_end',

            '-created_at',

        ]



    def __str__(self):

        return (

            f'Payroll Summary '

            f'{self.period_start} to {self.period_end}'

        )



class FinancialReport(Entity):

    """Controlled corporate financial reporting snapshot."""



    class Status(models.TextChoices):

        DRAFT = 'DRAFT', 'Draft'

        APPROVED = 'APPROVED', 'Approved'



    class Kind(models.TextChoices):

        INCOME_STATEMENT = (

            'INCOME_STATEMENT',

            'Income Statement',

        )



        BALANCE_SHEET = (

            'BALANCE_SHEET',

            'Balance Sheet',

        )



        CASH_FLOW = (

            'CASH_FLOW',

            'Cash Flow Statement',

        )



        PROJECT_PROFITABILITY = (

            'PROJECT_PROFITABILITY',

            'Project Profitability',

        )



    kind = models.CharField(

        max_length=32,

        choices=Kind.choices,

    )



    period_start = models.DateField()



    period_end = models.DateField()



    report_snapshot = models.JSONField(

        default=dict,

    )



    status = models.CharField(

        max_length=20,

        choices=Status.choices,

        default=Status.DRAFT,

    )



    created_by = models.ForeignKey(

        User,

        on_delete=models.PROTECT,

        related_name='financial_reports_created',

    )



    approved_by = models.ForeignKey(

        User,

        null=True,

        blank=True,

        on_delete=models.PROTECT,

        related_name='financial_reports_approved',

    )



    approved_at = models.DateTimeField(

        null=True,

        blank=True,

    )



    class Meta:

        constraints = [

            models.UniqueConstraint(

                fields=[

                    'kind',

                    'period_start',

                    'period_end',

                ],

                name='financial_report_period_unique',

            ),

        ]



        ordering = [

            '-period_end',

            'kind',

        ]



    def __str__(self):

        return (

            f'{self.kind} '

            f'{self.period_start} to {self.period_end}'

        )





class EmployeePayrollPaymentIssuance(Entity):

    """Immutable evidence of CEO-issued employee payroll payment."""



    class Method(models.TextChoices):

        ACH = 'ACH', 'ACH'

        WIRE = 'WIRE', 'Wire transfer'

        CHECK = 'CHECK', 'Check'

        OTHER = 'OTHER', 'Other'



    payroll_record = models.OneToOneField(

        EmployeePayrollRecord,

        on_delete=models.PROTECT,

        related_name='payment_issuance',

    )

    issued_by = models.ForeignKey(

        User,

        on_delete=models.PROTECT,

        related_name='employee_payroll_payments_issued',

    )

    issued_at = models.DateTimeField()

    amount = models.DecimalField(

        max_digits=12,

        decimal_places=2,

    )

    payment_method = models.CharField(

        max_length=16,

        choices=Method.choices,

    )

    transaction_reference = models.CharField(max_length=200)

    supporting_evidence = models.TextField(blank=True)



    def __str__(self):

        return f'Payroll payment issuance {self.payroll_record_id}'



class CustomerSignerAuthorization(Entity):

    """Immutable, independently approved customer signing authority."""



    class Group(models.TextChoices):

        COMMERCIAL = 'COMMERCIAL', 'Contract and invoice'

        COMPLETION_FINANCED = 'COMPLETION_FINANCED', 'Financed completion'

        COMPLETION_NON_FINANCED = 'COMPLETION_NON_FINANCED', 'Non-financed completion'



    project = models.ForeignKey(Project, on_delete=models.PROTECT, related_name='customer_signer_authorizations')

    approved_msr = models.ForeignKey(MSR, null=True, blank=True, on_delete=models.PROTECT, related_name='customer_signer_authorizations')

    customer = models.ForeignKey(Customer, on_delete=models.PROTECT, related_name='signer_authorizations')

    group = models.CharField(max_length=32, choices=Group.choices)

    signer_name = models.CharField(max_length=250)

    signer_email = models.EmailField()

    authority_basis = models.TextField()

    evidence_reference = models.TextField()

    requested_by = models.ForeignKey(User, on_delete=models.PROTECT, related_name='customer_signer_requests')

    approved_by = models.ForeignKey(User, on_delete=models.PROTECT, related_name='customer_signer_approvals')

    approved_at = models.DateTimeField()

    digest = models.CharField(max_length=64)



    def save(self, *args, **kwargs):

        if type(self).objects.filter(pk=self.pk).exists():

            raise ValidationError('Customer signer authorizations are immutable.')

        super().save(*args, **kwargs)



    def delete(self, *args, **kwargs):

        raise ValidationError('Customer signer authorizations cannot be deleted.')





class CustomerSignerRevocation(Entity):

    """Immutable revocation; the original approval remains preserved."""



    authorization = models.OneToOneField(

        CustomerSignerAuthorization,

        on_delete=models.PROTECT,

        related_name='revocation',

    )

    revoked_by = models.ForeignKey(User, on_delete=models.PROTECT, related_name='customer_signer_revocations')

    revoked_at = models.DateTimeField()

    reason = models.TextField()

    digest = models.CharField(max_length=64)



    def save(self, *args, **kwargs):

        if type(self).objects.filter(pk=self.pk).exists():

            raise ValidationError('Customer signer revocations are immutable.')

        super().save(*args, **kwargs)



    def delete(self, *args, **kwargs):

        raise ValidationError('Customer signer revocations cannot be deleted.')



from . import msr_delegation_models  # Register proposed evidence models





class EquipmentCatalogItem(Entity):

    """Versioned residential equipment selection reference.



    A catalog revision is a new record. Approved MSRs keep independent

    equipment snapshots, never a live reference to mutable catalog text.

    """



    brand = models.CharField(max_length=120)

    residential_system_type = models.CharField(max_length=200)

    model_number = models.CharField(max_length=120)

    description = models.CharField(max_length=1000)

    revision = models.PositiveIntegerField(default=1)

    is_active = models.BooleanField(default=True)

    supersedes = models.ForeignKey(

        "self", null=True, blank=True,

        on_delete=models.PROTECT, related_name="successor_revisions",

    )

    created_by = models.ForeignKey(

        User, on_delete=models.PROTECT,

        related_name="equipment_catalog_entries_created",

    )



    class Meta:

        constraints = [

            models.UniqueConstraint(

                fields=[

                    "brand", "residential_system_type",

                    "model_number", "revision",

                ],

                name="equipment_catalog_identity_revision_unique",

            ),

        ]

        ordering = ["brand", "residential_system_type", "model_number", "-revision"]



    def __str__(self):

        return f"{self.brand} | {self.model_number} | v{self.revision}"



    def save(self, *args, **kwargs):

        """Existing catalog identities/descriptions are immutable."""

        from django.core.exceptions import ValidationError



        if self._state.adding:

            return super().save(*args, **kwargs)



        original = type(self).objects.filter(pk=self.pk).first()

        if original is None:

            raise ValidationError("Missing catalog history; cannot update.")



        protected = (

            "brand", "residential_system_type", "model_number",

            "description", "revision", "supersedes_id", "created_by_id",

        )

        if any(

            getattr(self, name) != getattr(original, name)

            for name in protected

        ):

            raise ValidationError(

                "Equipment history is immutable. Create a new revision."

            )

        if original.is_active is False and self.is_active is True:

            raise ValidationError(

                "Inactive equipment cannot be reactivated directly."

            )

        return super().save(*args, **kwargs)



    def delete(self, *args, **kwargs):

        from django.core.exceptions import ValidationError

        raise ValidationError(

            "Equipment history cannot be deleted; deactivate it."

        )





class ReceiptSendingObservation(Entity):

    """Append-only Receipt email observation; NEVER verified sending proof.



    A stored observation cannot authorize completion. Future provider

    authentication and independently verified delivery are separate.

    """



    msr = models.ForeignKey(

        MSR, on_delete=models.PROTECT,

        related_name="receipt_sending_observations",

    )

    document = models.ForeignKey(

        Document, on_delete=models.PROTECT,

        related_name="receipt_sending_observations",

    )

    recorded_by = models.ForeignKey(

        User, on_delete=models.PROTECT,

        related_name="receipt_sending_observations_recorded",

    )

    recipient_email = models.EmailField()

    provider_reference = models.CharField(max_length=256)

    sent_at = models.DateTimeField()

    pdf_sha256 = models.CharField(max_length=64)

    observation_source = models.CharField(max_length=40)

    status = models.CharField(max_length=20, default="UNVERIFIED")



    def clean(self):

        import hashlib

        import re

        from django.core.exceptions import ValidationError

        from django.utils import timezone



        errors = {}

        if self.status != "UNVERIFIED":

            errors["status"] = "Observation cannot claim verified delivery."

        if self.observation_source not in (

            "PROVIDER_CANDIDATE", "MANUAL_OBSERVATION",

        ):

            errors["observation_source"] = "Unsupported observation source."

        if not isinstance(self.provider_reference, str) or not self.provider_reference.strip():

            errors["provider_reference"] = "Provider reference required."

        if self.sent_at is None or timezone.is_naive(self.sent_at) or self.sent_at > timezone.now():

            errors["sent_at"] = "A valid past timezone-aware timestamp is required."

        if not isinstance(self.recipient_email, str) or (

            not self.recipient_email.strip()

            or self.recipient_email.strip() != self.recipient_email

        ):

            errors["recipient_email"] = "Recipient email required."

        if self.document_id and self.msr_id:

            doc = self.document

            if doc.msr_id != self.msr_id or doc.kind not in ("INVOICE", "RECEIPT"):

                errors["document"] = "Document must belong to this MSR and have a supported kind."

            else:

                content = bytes(doc.content)

                actual_sha = hashlib.sha256(content).hexdigest()

                if not content.startswith(b"%PDF-") or (

                    not isinstance(self.pdf_sha256, str)

                    or re.fullmatch(r"[0-9a-fA-F]{64}", self.pdf_sha256) is None

                    or actual_sha != self.pdf_sha256.lower()

                ):

                    errors["pdf_sha256"] = "Receipt PDF fingerprint mismatch."

        if errors:

            raise ValidationError(errors)



    def save(self, *args, **kwargs):

        from django.core.exceptions import ValidationError

        if self.pk and type(self).objects.filter(pk=self.pk).exists():

            raise ValidationError("Receipt sending observations are append-only.")

        self.full_clean()

        return super().save(*args, **kwargs)



    def delete(self, *args, **kwargs):

        from django.core.exceptions import ValidationError

        raise ValidationError("Receipt sending observations cannot be deleted.")





# Receipt outbox dependency aliases are explicit and local to this model.

import uuid as receipt_outbox_uuid

from django.utils import timezone as receipt_outbox_timezone





class ReceiptDispatchOutbox(models.Model):

    """Durable intent only: not evidence that an email was sent."""



    id = models.UUIDField(

        primary_key=True,

        default=receipt_outbox_uuid.uuid4,

        editable=False,

    )

    project = models.ForeignKey(

        "Project", on_delete=models.PROTECT,

        related_name="receipt_dispatch_outbox_entries",

    )

    msr = models.ForeignKey(

        "MSR", on_delete=models.PROTECT,

        related_name="receipt_dispatch_outbox_entries",

    )

    document = models.ForeignKey(

        "Document", on_delete=models.PROTECT,

        related_name="receipt_dispatch_outbox_entries",

    )

    requested_by = models.ForeignKey(

        "User", on_delete=models.PROTECT,

        related_name="receipt_dispatch_outbox_requests",

    )

    idempotency_key = models.CharField(max_length=128)

    recipient_email = models.EmailField(max_length=254)

    pdf_sha256 = models.CharField(max_length=64)

    status = models.CharField(max_length=16, default="PENDING")

    created_at = models.DateTimeField(

        default=receipt_outbox_timezone.now, editable=False,

    )



    class Meta:

        constraints = [

            models.UniqueConstraint(

                fields=["project", "idempotency_key"],

                name="receipt_outbox_unique_project_key",

            ),

            models.CheckConstraint(

                condition=models.Q(status="PENDING"),

                name="receipt_outbox_pending_only",

            ),

        ]



    def clean(self):

        import hashlib

        import re

        from django.core.exceptions import ValidationError



        if self.status != "PENDING":

            raise ValidationError("Outbox cannot claim delivery.")

        if not re.fullmatch(

            r"[A-Za-z0-9_-]{8,128}", self.idempotency_key or ""

        ):

            raise ValidationError("Invalid idempotency key.")

        if not re.fullmatch(r"[0-9a-f]{64}", self.pdf_sha256 or ""):

            raise ValidationError("Invalid PDF fingerprint.")



        if self.project_id and self.msr_id:

            if self.msr.project_id != self.project_id:

                raise ValidationError("MSR project mismatch.")



        if self.document_id and self.msr_id:

            document = self.document

            if document.msr_id != self.msr_id:

                raise ValidationError("Document MSR mismatch.")

            content = bytes(document.content)

            if (

                not content.startswith(b"%PDF-")

                or hashlib.sha256(content).hexdigest() != self.pdf_sha256

            ):

                raise ValidationError("Retained PDF mismatch.")



        if self.msr_id:

            snapshot = self.msr.snapshot

            approved = (

                snapshot.get("customer_email")

                if isinstance(snapshot, dict) else None

            )

            if (

                self.msr.status != "APPROVED"

                or not isinstance(approved, str)

                or not approved.strip()

                or self.recipient_email.strip().casefold()

                != approved.strip().casefold()

            ):

                raise ValidationError("Approved MSR email mismatch.")



    def save(self, *args, **kwargs):

        from django.core.exceptions import ValidationError

        if self.pk and type(self).objects.filter(pk=self.pk).exists():

            raise ValidationError("Existing outbox intent is immutable.")

        self.full_clean()

        return super().save(*args, **kwargs)



    def delete(self, *args, **kwargs):

        from django.core.exceptions import ValidationError

        raise ValidationError("Outbox intent cannot be deleted.")





class ProductCatalogCollection(Entity):

    """Named product collection; separate from equipment manufacturer identity."""



    name = models.CharField(max_length=120, unique=True)

    description = models.CharField(max_length=500, blank=True)

    is_active = models.BooleanField(default=True)

    created_by = models.ForeignKey(

        User, on_delete=models.PROTECT,

        related_name="product_catalog_collections_created",

    )



    class Meta:

        ordering = ["name"]



    def __str__(self):

        return self.name



    def save(self, *args, **kwargs):

        from django.core.exceptions import ValidationError



        if not self._state.adding:

            original = type(self).objects.filter(pk=self.pk).first()

            if original is None:

                raise ValidationError("Catalog history is missing.")

            if any(

                getattr(self, field) != getattr(original, field)

                for field in ("name", "description", "created_by_id")

            ):

                raise ValidationError(

                    "Catalog identity and description are immutable."

                )

            if not original.is_active and self.is_active:

                raise ValidationError(

                    "An inactive catalog cannot be directly reactivated."

                )

        return super().save(*args, **kwargs)



    def delete(self, *args, **kwargs):

        from django.core.exceptions import ValidationError

        raise ValidationError(

            "Catalog deletion is prohibited; deactivate instead."

        )





class ProductCatalogMembership(Entity):

    """Historical association of an equipment revision with one catalog."""



    catalog = models.ForeignKey(

        ProductCatalogCollection, on_delete=models.PROTECT,

        related_name="memberships",

    )

    equipment = models.OneToOneField(

        EquipmentCatalogItem, on_delete=models.PROTECT,

        related_name="catalog_membership",

    )

    created_by = models.ForeignKey(

        User, on_delete=models.PROTECT,

        related_name="product_catalog_memberships_created",

    )



    class Meta:

        ordering = ["created_at"]



    def save(self, *args, **kwargs):

        from django.core.exceptions import ValidationError



        if not self._state.adding:

            raise ValidationError(

                "Product catalog membership is immutable."

            )

        return super().save(*args, **kwargs)



    def delete(self, *args, **kwargs):

        from django.core.exceptions import ValidationError

        raise ValidationError(

            "Product catalog membership cannot be deleted."

        )





from django.conf import settings as _exp_settings

from django.core.exceptions import ValidationError as _ExpValidationError

from django.db import models as _exp_models

from uuid import uuid4 as _exp_uuid4





class _ExpeditedImmutableRecord(_exp_models.Model):

    class Meta:

        abstract = True



    def save(self, *args, **kwargs):

        if not self._state.adding or (

            self.pk is not None and

            type(self).objects.filter(pk=self.pk).exists()

        ):

            raise _ExpValidationError(

                "Expedited signing records cannot be updated."

            )

        return super().save(*args, **kwargs)



    def delete(self, *args, **kwargs):

        raise _ExpValidationError(

            "Expedited signing records cannot be deleted."

        )





class ExpeditedSigningAttempt(_ExpeditedImmutableRecord):

    id = _exp_models.UUIDField(

        primary_key=True, default=_exp_uuid4, editable=False

    )

    msr = _exp_models.ForeignKey(

        "core.MSR", on_delete=_exp_models.PROTECT,

        related_name="expedited_signing_attempts"

    )

    initiated_by = _exp_models.ForeignKey(

        _exp_settings.AUTH_USER_MODEL, on_delete=_exp_models.PROTECT,

        related_name="expedited_signing_attempts_initiated"

    )

    snapshot_sha256 = _exp_models.CharField(max_length=64)

    proposed_date = _exp_models.DateField()

    recipient_manifest = _exp_models.JSONField()

    source_digest = _exp_models.CharField(max_length=64)

    created_at = _exp_models.DateTimeField(auto_now_add=True)



    class Meta:

        constraints = [

            _exp_models.UniqueConstraint(

                fields=["msr", "source_digest"],

                name="exp_sign_attempt_source_unique"

            )

        ]





class ExpeditedEnvelopeBinding(_ExpeditedImmutableRecord):

    id = _exp_models.UUIDField(

        primary_key=True, default=_exp_uuid4, editable=False

    )

    attempt = _exp_models.OneToOneField(

        ExpeditedSigningAttempt, on_delete=_exp_models.PROTECT,

        related_name="envelope_binding"

    )

    provider_account_id = _exp_models.UUIDField()

    provider_envelope_id = _exp_models.UUIDField(unique=True)

    bound_by = _exp_models.ForeignKey(

        _exp_settings.AUTH_USER_MODEL, on_delete=_exp_models.PROTECT,

        related_name="expedited_envelopes_bound"

    )

    binding_digest = _exp_models.CharField(max_length=64)

    bound_at = _exp_models.DateTimeField(auto_now_add=True)





class ExpeditedSigningObservation(_ExpeditedImmutableRecord):

    id = _exp_models.UUIDField(

        primary_key=True, default=_exp_uuid4, editable=False

    )

    binding = _exp_models.ForeignKey(

        ExpeditedEnvelopeBinding, on_delete=_exp_models.PROTECT,

        related_name="observations"

    )

    observed_by = _exp_models.ForeignKey(

        _exp_settings.AUTH_USER_MODEL, on_delete=_exp_models.PROTECT,

        related_name="expedited_signing_observations"

    )

    evidence = _exp_models.JSONField()

    digest = _exp_models.CharField(max_length=64)

    observed_at = _exp_models.DateTimeField(auto_now_add=True)





class ExpeditedSigningDocument(_ExpeditedImmutableRecord):

    id = _exp_models.UUIDField(

        primary_key=True, default=_exp_uuid4, editable=False

    )

    observation = _exp_models.ForeignKey(

        ExpeditedSigningObservation, on_delete=_exp_models.PROTECT,

        related_name="retained_documents"

    )

    document_id = _exp_models.CharField(max_length=20)

    filename = _exp_models.CharField(max_length=250)

    content = _exp_models.BinaryField()

    pdf_sha256 = _exp_models.CharField(max_length=64)

    retained_at = _exp_models.DateTimeField(auto_now_add=True)



    class Meta:

        constraints = [

            _exp_models.UniqueConstraint(

                fields=["observation", "document_id"],

                name="exp_sign_document_unique"

            )

        ]



# STEP 1907P-4801: Immutable, non-issuable draft document package.

from uuid import uuid4 as _receipt_draft_uuid4

from hashlib import sha256 as _receipt_draft_sha256

import re as _receipt_draft_re





class ReceiptDraftPackage(models.Model):

    """Exact draft ZIP bytes, never a FINAL Receipt or delivery record."""



    id = models.UUIDField(

        primary_key=True, default=_receipt_draft_uuid4, editable=False

    )

    project = models.ForeignKey(

        "Project", on_delete=models.PROTECT,

        related_name="retained_receipt_draft_packages",

    )

    msr = models.ForeignKey(

        "MSR", on_delete=models.PROTECT,

        related_name="retained_receipt_draft_packages",

    )

    created_by = models.ForeignKey(

        "User", on_delete=models.PROTECT,

        related_name="retained_receipt_draft_packages",

    )

    snapshot_sha256 = models.CharField(max_length=64)

    approved_reference_sha256 = models.CharField(max_length=64)

    receipt_sha256 = models.CharField(max_length=64)

    addendum_sha256 = models.CharField(max_length=64)

    archive_sha256 = models.CharField(max_length=64)

    equipment_count = models.PositiveIntegerField()

    content = models.BinaryField()

    status = models.CharField(

        max_length=24, default="DRAFT_NOT_ISSUED"

    )

    created_at = models.DateTimeField(auto_now_add=True)



    class Meta:

        constraints = [

            models.UniqueConstraint(

                fields=["msr", "archive_sha256"],

                name="receipt_draft_package_unique_bytes",

            ),

            models.CheckConstraint(

                condition=models.Q(status="DRAFT_NOT_ISSUED"),

                name="receipt_draft_package_status_draft",

            ),

        ]



    def clean(self):

        super().clean()



        if self.status != "DRAFT_NOT_ISSUED":

            raise ValidationError(

                "Draft package cannot claim customer issuance."

            )



        for field in (

            "snapshot_sha256",

            "approved_reference_sha256",

            "receipt_sha256",

            "addendum_sha256",

            "archive_sha256",

        ):

            value = getattr(self, field)

            if not isinstance(value, str) or not _receipt_draft_re.fullmatch(

                r"[0-9a-fA-F]{64}", value

            ):

                raise ValidationError({field: "Invalid SHA256."})



        try:

            content = bytes(self.content)

        except (TypeError, ValueError):

            raise ValidationError("Invalid draft archive bytes.") from None



        if (

            len(content) < 16

            or len(content) > 12 * 1024 * 1024

            or not content.startswith(b"PK")

            or _receipt_draft_sha256(content).hexdigest()

                != self.archive_sha256.lower()

        ):

            raise ValidationError("Exact draft ZIP fingerprint required.")



        if self.equipment_count < 1:

            raise ValidationError("At least one equipment unit required.")



        if (

            self.project_id

            and self.msr_id

            and self.msr.project_id != self.project_id

        ):

            raise ValidationError("Project and approved MSR mismatch.")



        if self.msr_id and self.msr.status != "APPROVED":

            raise ValidationError("Approved MSR required.")



    def save(self, *args, **kwargs):

        if self.pk and type(self).objects.filter(pk=self.pk).exists():

            raise ValidationError("Retained draft packages are immutable.")



        self.full_clean()

        return super().save(*args, **kwargs)



    def delete(self, *args, **kwargs):

        raise ValidationError("Retained draft packages cannot be deleted.")





# Installation Inspection: immutable, explicitly UNVERIFIED retention.

# Not the customer Completion Certificate or expedited-signing workflow.

from uuid import uuid4 as _inspection_uuid4

from django.db import models as _inspection_models

from django.conf import settings as _inspection_settings

from django.core.exceptions import ValidationError as _inspection_error





class InstallationInspectionEvidence4969(_inspection_models.Model):

    id = _inspection_models.UUIDField(

        primary_key=True, default=_inspection_uuid4, editable=False

    )

    msr = _inspection_models.ForeignKey(

        "core.MSR", on_delete=_inspection_models.PROTECT,

        related_name="inspection_evidence_4969"

    )

    created_by = _inspection_models.ForeignKey(

        _inspection_settings.AUTH_USER_MODEL,

        on_delete=_inspection_models.PROTECT

    )

    purported_envelope_id = _inspection_models.CharField(max_length=128)

    bundle_digest = _inspection_models.CharField(max_length=64)

    source_digest = _inspection_models.CharField(max_length=64)

    source_data = _inspection_models.JSONField()

    signed_pdf = _inspection_models.BinaryField()

    signed_pdf_sha256 = _inspection_models.CharField(max_length=64)

    certificate_pdf = _inspection_models.BinaryField()

    certificate_sha256 = _inspection_models.CharField(max_length=64)

    created_at = _inspection_models.DateTimeField(auto_now_add=True)



    class Meta:

        constraints = [

            _inspection_models.UniqueConstraint(

                fields=["msr", "purported_envelope_id"],

                name="inspection_envelope_unique_4969"

            ),

        ]



    def save(self, *args, **kwargs):

        if not self._state.adding or type(self).objects.filter(

            pk=self.pk

        ).exists():

            raise _inspection_error(

                "Installation inspection evidence is immutable."

            )

        return super().save(*args, **kwargs)



    def delete(self, *args, **kwargs):

        raise _inspection_error(

            "Installation inspection evidence cannot be deleted."

        )





class ProjectSalesStatusChange(models.Model):

    """Historical record of a commercial opportunity status transition.



    This record does not authorize installation, MSR approval, or completion.

    """



    project = models.ForeignKey(

        "core.Project",

        on_delete=models.PROTECT,

        related_name="sales_status_history",

    )

    changed_by = models.ForeignKey(

        "core.User",

        on_delete=models.PROTECT,

        related_name="sales_status_changes",

    )

    previous_status = models.CharField(

        max_length=16,

        null=True,

        blank=True,

    )

    new_status = models.CharField(

        max_length=16,

        choices=Project.SalesStatus.choices,

    )

    reason = models.TextField()

    changed_at = models.DateTimeField(auto_now_add=True)



    class Meta:

        ordering = ["-changed_at", "-pk"]



    def save(self, *args, **kwargs):

        if self.pk is not None:

            raise ValueError("Sales status audit entries cannot be edited")

        return super().save(*args, **kwargs)



    def delete(self, *args, **kwargs):

        raise ValueError("Sales status audit entries cannot be deleted")





class CommercialSigningAttempt(Entity):

    """Durable commercial send intent; never inferred from sandbox tests."""

    package = models.OneToOneField(

        ReleasePackage, on_delete=models.PROTECT,

        related_name='commercial_attempt',

    )

    actor = models.ForeignKey(User, on_delete=models.PROTECT)

    challenge = models.OneToOneField(

        DocusignChallenge, null=True, blank=True,

        on_delete=models.PROTECT,

    )

    account_id = models.CharField(max_length=36)

    envelope_id = models.CharField(max_length=36, blank=True)

    package_digest = models.CharField(max_length=64)

    state = models.CharField(max_length=32, default='AUTH_PENDING')

    first_send_started_at = models.DateTimeField(null=True, blank=True)





class CommercialSigningObservation(Entity):

    """Immutable verified provider observation, not manual signature proof."""

    attempt = models.ForeignKey(

        CommercialSigningAttempt, on_delete=models.PROTECT,

        related_name='observations',

    )

    challenge = models.OneToOneField(

        DocusignChallenge, on_delete=models.PROTECT,

    )

    created_by = models.ForeignKey(User, on_delete=models.PROTECT)

    evidence = models.JSONField()

    digest = models.CharField(max_length=64)



    def save(self, *args, **kwargs):

        if type(self).objects.filter(pk=self.pk).exists():

            raise ValidationError('Commercial signing observations are immutable.')

        super().save(*args, **kwargs)



    def delete(self, *args, **kwargs):

        raise ValidationError('Commercial signing observations cannot be deleted.')





class CommercialSigningDocument(Entity):

    """Retained commercial provider PDF, bound to its observation."""

    attempt = models.ForeignKey(

        CommercialSigningAttempt, on_delete=models.PROTECT,

        related_name='retained_documents',

    )

    observation = models.ForeignKey(

        CommercialSigningObservation, on_delete=models.PROTECT,

    )

    document_id = models.CharField(max_length=20)

    kind = models.CharField(max_length=32)

    filename = models.CharField(max_length=250)

    content = models.BinaryField()

    pdf_sha256 = models.CharField(max_length=64)



    class Meta:

        constraints = [

            models.UniqueConstraint(

                fields=['attempt', 'document_id'],

                name='commercial_sign_document_unique',

            )

        ]



    def save(self, *args, **kwargs):

        if type(self).objects.filter(pk=self.pk).exists():

            raise ValidationError('Retained commercial signing documents are immutable.')

        super().save(*args, **kwargs)



    def delete(self, *args, **kwargs):

        raise ValidationError('Retained commercial signing documents cannot be deleted.')



# Distributor invoice business source records -- Step 5998.



class DistributorInvoice(Entity):

    """Immutable original distributor invoice and intake metadata.



    Upload does not establish verified project costs, payment,

    installation acceptance, or authority to issue a certificate.

    """



    distributor_name = models.CharField(max_length=250)



    distributor_key = models.CharField(

        max_length=250,

        editable=False,

    )



    invoice_number = models.CharField(max_length=150)



    invoice_number_key = models.CharField(

        max_length=150,

        editable=False,

    )



    invoice_date = models.DateField()



    currency = models.CharField(

        max_length=3,

        default="USD",

    )



    invoice_total = models.DecimalField(

        max_digits=12,

        decimal_places=2,

    )



    original_filename = models.CharField(max_length=250)



    content_type = models.CharField(max_length=100)



    content = models.BinaryField(editable=False)



    content_sha256 = models.CharField(

        max_length=64,

        unique=True,

        editable=False,

    )



    uploaded_by = models.ForeignKey(

        User,

        on_delete=models.PROTECT,

        related_name="distributor_invoices_uploaded",

    )



    class Meta:

        ordering = ["-invoice_date", "-created_at"]



        constraints = [

            models.UniqueConstraint(

                fields=[

                    "distributor_key",

                    "invoice_number_key",

                ],

                name="unique_distributor_invoice_identity",

            ),

            models.CheckConstraint(

                condition=models.Q(invoice_total__gte=0),

                name="distributor_invoice_nonnegative_total",

            ),

        ]



    def save(self, *args, **kwargs):

        from hashlib import sha256



        if type(self).objects.filter(pk=self.pk).exists():

            raise ValidationError(

                "Original distributor invoices are immutable."

            )



        self.distributor_name = self.distributor_name.strip()

        self.invoice_number = self.invoice_number.strip()



        if not self.distributor_name or not self.invoice_number:

            raise ValidationError(

                "Distributor name and invoice number are required."

            )



        self.distributor_key = " ".join(

            self.distributor_name.casefold().split()

        )



        self.invoice_number_key = " ".join(

            self.invoice_number.casefold().split()

        )



        if (

            len(self.distributor_key) > 250

            or len(self.invoice_number_key) > 150

        ):

            raise ValidationError(

                "Normalized invoice identity is too long."

            )



        if self.currency != "USD":

            raise ValidationError(

                "Only USD distributor invoices are currently supported."

            )



        if self.content_type not in (

            "application/pdf",

            "image/jpeg",

            "image/png",

        ):

            raise ValidationError(

                "Upload a PDF, JPEG or PNG invoice."

            )



        content = bytes(self.content or b"")



        if not content or len(content) > 15 * 1024 * 1024:

            raise ValidationError(

                "Invoice content must be between 1 byte and 15 MB."

            )



        signatures = {

            "application/pdf": b"%PDF-",

            "image/jpeg": bytes.fromhex("FFD8FF"),

            "image/png": bytes.fromhex("89504E470D0A1A0A"),

        }



        if not content.startswith(signatures[self.content_type]):

            raise ValidationError(

                "Invoice content does not match its declared file type."

            )



        self.content_sha256 = sha256(content).hexdigest()



        super().save(*args, **kwargs)



    def delete(self, *args, **kwargs):

        raise ValidationError(

            "Original distributor invoices cannot be deleted."

        )





class DistributorInvoiceAllocation(Entity):

    """Project-specific invoice allocation candidate.



    Amounts are retained without automatically posting costs or

    accounts payable. Aggregate allocation controls must be

    enforced by the authorized transactional service.

    """



    invoice = models.ForeignKey(

        DistributorInvoice,

        on_delete=models.PROTECT,

        related_name="project_allocations",

    )



    project = models.ForeignKey(

        Project,

        on_delete=models.PROTECT,

        related_name="distributor_invoice_allocations",

    )



    msr = models.ForeignKey(

        MSR,

        on_delete=models.PROTECT,

        related_name="distributor_invoice_allocations",

    )



    equipment_amount = models.DecimalField(

        max_digits=12,

        decimal_places=2,

        default=0,

    )



    material_amount = models.DecimalField(

        max_digits=12,

        decimal_places=2,

        default=0,

    )



    other_amount = models.DecimalField(

        max_digits=12,

        decimal_places=2,

        default=0,

    )



    allocation_notes = models.TextField(blank=True)



    created_by = models.ForeignKey(

        User,

        on_delete=models.PROTECT,

        related_name="distributor_invoice_allocations_created",

    )



    class Meta:

        constraints = [

            models.UniqueConstraint(

                fields=["invoice", "msr"],

                name="unique_distributor_invoice_msr_allocation",

            ),

            models.CheckConstraint(

                condition=(

                    models.Q(equipment_amount__gte=0)

                    & models.Q(material_amount__gte=0)

                    & models.Q(other_amount__gte=0)

                ),

                name="distributor_allocation_nonnegative",

            ),

        ]



    @property

    def allocated_total(self):

        return (

            self.equipment_amount

            + self.material_amount

            + self.other_amount

        )



    def save(self, *args, **kwargs):

        if type(self).objects.filter(pk=self.pk).exists():

            raise ValidationError(

                "Invoice allocations are immutable."

            )



        if self.msr.project_id != self.project_id:

            raise ValidationError(

                "Allocation project and MSR do not match."

            )



        if (

            self.msr.status != "APPROVED"

            or self.project.current_approved_id != self.msr_id

            or self.project.state == "CANCELLED"

        ):

            raise ValidationError(

                "Allocation requires the current approved MSR."

            )



        super().save(*args, **kwargs)



    def delete(self, *args, **kwargs):

        raise ValidationError(

            "Invoice allocations cannot be deleted."

        )





class DistributorInvoiceVerification(Entity):

    """Immutable review of a specific invoice allocation.



    A verification record does not establish vendor payment,

    installation acceptance, or payroll authorization.

    """



    class Decision(models.TextChoices):

        VERIFIED = "VERIFIED", "Verified"

        REJECTED = "REJECTED", "Rejected"



    allocation = models.ForeignKey(

        DistributorInvoiceAllocation,

        on_delete=models.PROTECT,

        related_name="verification_records",

    )



    decision = models.CharField(

        max_length=20,

        choices=Decision.choices,

    )



    invoice_sha256 = models.CharField(max_length=64)



    snapshot_sha256 = models.CharField(max_length=64)



    review_notes = models.TextField(blank=True)



    verified_by = models.ForeignKey(

        User,

        on_delete=models.PROTECT,

        related_name="distributor_invoice_verifications",

    )



    verified_at = models.DateTimeField(auto_now_add=True)



    class Meta:

        ordering = ["-verified_at", "-id"]



    def save(self, *args, **kwargs):

        if type(self).objects.filter(pk=self.pk).exists():

            raise ValidationError(

                "Invoice verification records are immutable."

            )



        if self.decision not in self.Decision.values:

            raise ValidationError(

                "An explicit verification decision is required."

            )



        if (

            self.decision == self.Decision.REJECTED

            and not self.review_notes.strip()

        ):

            raise ValidationError(

                "Explain why the invoice cannot be verified."

            )



        if (

            self.invoice_sha256

            != self.allocation.invoice.content_sha256

        ):

            raise ValidationError(

                "Invoice verification does not match the original file."

            )



        super().save(*args, **kwargs)



    def delete(self, *args, **kwargs):

        raise ValidationError(

            "Invoice verification records cannot be deleted."

        )





# STEP 1907P-6019: Reviewed distributor equipment evidence.



class DistributorInvoiceEquipmentReview(Entity):

    """Immutable employee review of equipment purchased for a project.



    This record is not evidence of physical installation.

    It cannot change approved MSR pricing or authorize payment.

    """



    allocation = models.OneToOneField(

        DistributorInvoiceAllocation,

        on_delete=models.PROTECT,

        related_name="equipment_review",

    )



    invoice_sha256 = models.CharField(max_length=64)



    snapshot_sha256 = models.CharField(max_length=64)



    equipment_rows = models.JSONField(default=list)



    no_equipment_on_invoice = models.BooleanField(default=False)



    distributor_invoice_confirmed = models.BooleanField(default=False)



    invoice_details_confirmed = models.BooleanField(default=False)



    equipment_information_confirmed = models.BooleanField(default=False)



    reviewed_by = models.ForeignKey(

        User,

        on_delete=models.PROTECT,

        related_name="distributor_equipment_reviews",

    )



    reviewed_at = models.DateTimeField(auto_now_add=True)



    def save(self, *args, **kwargs):

        from django.core.exceptions import ValidationError



        if not self._state.adding:

            raise ValidationError(

                "Distributor equipment reviews are immutable."

            )



        if type(self.equipment_rows) is not list:

            raise ValidationError(

                "Equipment rows must be a list."

            )



        if (

            self.distributor_invoice_confirmed is not True

            or self.invoice_details_confirmed is not True

            or self.equipment_information_confirmed is not True

        ):

            raise ValidationError(

                "Employee invoice and equipment confirmation is required."

            )



        if bool(self.equipment_rows) == self.no_equipment_on_invoice:

            raise ValidationError(

                "Record reviewed equipment or confirm that "

                "the project allocation contains no equipment."

            )



        from .documents import canonical_hash



        if (

            self.invoice_sha256

                != self.allocation.invoice.content_sha256

            or self.snapshot_sha256

                != canonical_hash(self.allocation.msr.snapshot)

        ):

            raise ValidationError(

                "Equipment review evidence does not match its source."

            )



        super().save(*args, **kwargs)



    def delete(self, *args, **kwargs):

        from django.core.exceptions import ValidationError



        raise ValidationError(

            "Distributor equipment reviews cannot be deleted."

        )







class HistoricalPaymentReconciliation(Entity):

    """Independent allocation of an existing payment to a revised MSR.



    This record does not create another payment or another bank deposit.

    Original payment and agreement evidence remain unchanged.

    """



    payment = models.ForeignKey(

        CustomerPayment,

        on_delete=models.PROTECT,

        related_name="historical_reconciliations",

    )



    target_msr = models.ForeignKey(

        MSR,

        on_delete=models.PROTECT,

        related_name="historical_payment_reconciliations",

    )



    source_bank_confirmation = models.ForeignKey(

        CustomerPaymentBankConfirmation,

        on_delete=models.PROTECT,

        related_name="historical_reconciliations",

    )



    approved_by = models.ForeignKey(

        User,

        on_delete=models.PROTECT,

        related_name="historical_payment_reconciliations_approved",

    )



    approved_at = models.DateTimeField()



    amount = models.DecimalField(

        max_digits=12,

        decimal_places=2,

    )



    evidence_reference = models.CharField(max_length=250)



    explanation = models.TextField()



    development_only = models.BooleanField(default=True)



    evidence_digest = models.CharField(max_length=64)



    class Meta:

        constraints = [

            models.UniqueConstraint(

                fields=["payment", "target_msr"],

                name="unique_historical_payment_msr_6127",

            ),

            models.CheckConstraint(

                condition=models.Q(amount__gt=0),

                name="historical_payment_positive_6127",

            ),

        ]



    def save(self, *args, **kwargs):

        if type(self).objects.filter(pk=self.pk).exists():

            raise ValidationError(

                "Historical payment reconciliation is immutable."

            )



        super().save(*args, **kwargs)



    def delete(self, *args, **kwargs):

        raise ValidationError(

            "Historical payment reconciliation cannot be deleted."

        )







class HistoricalPaymentMethodCorrection(Entity):

    """Supplemental payment information; original payment is preserved."""



    payment = models.OneToOneField(

        CustomerPayment,

        on_delete=models.PROTECT,

        related_name="historical_method_correction",

    )



    reconciliation = models.ForeignKey(

        HistoricalPaymentReconciliation,

        on_delete=models.PROTECT,

        related_name="payment_method_corrections",

    )



    original_method = models.CharField(max_length=24)



    corrected_method = models.CharField(

        max_length=24,

        choices=CustomerPayment.Method.choices,

    )



    approved_by = models.ForeignKey(

        User,

        on_delete=models.PROTECT,

        related_name="payment_method_corrections_approved",

    )



    approved_at = models.DateTimeField()



    evidence_reference = models.CharField(max_length=250)



    explanation = models.TextField()



    development_only = models.BooleanField(default=True)



    evidence_digest = models.CharField(max_length=64)



    def save(self, *args, **kwargs):

        if type(self).objects.filter(pk=self.pk).exists():

            raise ValidationError(

                "Payment method correction is immutable."

            )



        super().save(*args, **kwargs)



    def delete(self, *args, **kwargs):

        raise ValidationError(

            "Payment method correction cannot be deleted."

        )





class ProjectCompensationArrangement(Entity):

    """Versioned company project compensation terms.



    Separate from ordinary salary and hourly arrangements.

    Submitted terms are immutable; changes require a new record.

    """



    version = models.PositiveIntegerField(unique=True)



    effective_date = models.DateField(db_index=True)



    terms = models.JSONField(default=dict)



    terms_digest = models.CharField(max_length=64)



    policy_version = models.CharField(max_length=100)



    development_only = models.BooleanField(default=True)



    created_by = models.ForeignKey(

        User,

        on_delete=models.PROTECT,

        related_name="project_compensation_arrangements_created",

    )



    preparer_role = models.CharField(max_length=30)



    explanation = models.TextField()



    class Meta:

        ordering = ["-effective_date", "-version"]



    def save(self, *args, **kwargs):

        if not self._state.adding:

            raise ValueError(

                "Submitted compensation arrangements are immutable."

            )

        return super().save(*args, **kwargs)



    def delete(self, *args, **kwargs):

        raise ValueError(

            "Historical compensation arrangements cannot be deleted."

        )





class ProjectCompensationArrangementApproval(Entity):

    """Independent approval of one exact compensation arrangement."""



    arrangement = models.OneToOneField(

        ProjectCompensationArrangement,

        on_delete=models.PROTECT,

        related_name="independent_approval",

    )



    approved_by = models.ForeignKey(

        User,

        on_delete=models.PROTECT,

        related_name="project_compensation_arrangements_approved",

    )



    reviewer_role = models.CharField(max_length=30)



    approved_at = models.DateTimeField()



    approved_terms_digest = models.CharField(max_length=64)



    evidence_digest = models.CharField(max_length=64)



    development_only = models.BooleanField(default=True)



    def save(self, *args, **kwargs):

        if not self._state.adding:

            raise ValueError(

                "Compensation approvals are immutable."

            )

        return super().save(*args, **kwargs)



    def delete(self, *args, **kwargs):

        raise ValueError(

            "Historical compensation approvals cannot be deleted."

        )





class ProjectCompensationDisposition(Entity):

    """Permanent withdrawal or return of an unapproved arrangement."""



    arrangement = models.OneToOneField(

        ProjectCompensationArrangement,

        on_delete=models.PROTECT,

        related_name="disposition",

    )



    action = models.CharField(

        max_length=30,

        choices=[

            ("WITHDRAWN", "Withdrawn"),

            ("RETURNED", "Returned for correction"),

        ],

    )



    recorded_by = models.ForeignKey(

        User,

        on_delete=models.PROTECT,

        related_name="compensation_dispositions_recorded",

    )



    actor_role = models.CharField(max_length=30)



    recorded_at = models.DateTimeField()



    reason = models.TextField()



    arrangement_digest = models.CharField(max_length=64)



    evidence_digest = models.CharField(max_length=64)



    development_only = models.BooleanField(default=True)



    def save(self, *args, **kwargs):

        if not self._state.adding:

            raise ValueError(

                "Compensation correction history is immutable."

            )

        return super().save(*args, **kwargs)



    def delete(self, *args, **kwargs):

        raise ValueError(

            "Compensation correction history cannot be deleted."

        )







class VendorObligation(Entity):

    """Immutable development-only vendor obligation proposal.



    Exactly one original distributor invoice may establish

    one obligation. Approval is a separate immutable record.

    """



    invoice = models.OneToOneField(

        DistributorInvoice,

        on_delete=models.PROTECT,

        related_name="vendor_obligation",

    )



    amount = models.DecimalField(

        max_digits=12,

        decimal_places=2,

    )



    currency = models.CharField(

        max_length=3,

        default="USD",

    )



    payment_terms = models.CharField(max_length=250)



    payment_due_date = models.DateField()



    source_reference = models.CharField(max_length=250)



    review_explanation = models.TextField()



    invoice_sha256 = models.CharField(max_length=64)



    source_snapshot = models.JSONField()



    source_digest = models.CharField(max_length=64)



    prepared_by = models.ForeignKey(

        User,

        on_delete=models.PROTECT,

        related_name="vendor_obligations_prepared",

    )



    preparer_role = models.CharField(max_length=40)



    development_only = models.BooleanField(default=True)



    class Meta:

        constraints = [

            models.CheckConstraint(

                condition=models.Q(amount__gt=0),

                name="vendor_obligation_positive_amount",

            ),

            models.CheckConstraint(

                condition=models.Q(currency="USD"),

                name="vendor_obligation_usd_only",

            ),

            models.CheckConstraint(

                condition=models.Q(development_only=True),

                name="vendor_obligation_dev_only",

            ),

        ]



    def save(self, *args, **kwargs):



        if not self._state.adding:

            raise ValidationError(

                "Vendor obligation records are immutable."

            )



        if self.development_only is not True:

            raise ValidationError(

                "Operational vendor obligations are not enabled."

            )



        super().save(*args, **kwargs)



    def delete(self, *args, **kwargs):

        raise ValidationError(

            "Vendor obligation records cannot be deleted."

        )





class VendorObligationApproval(Entity):

    """Independent approval of exact retained vendor obligation terms."""



    obligation = models.OneToOneField(

        VendorObligation,

        on_delete=models.PROTECT,

        related_name="independent_approval",

    )



    approved_by = models.ForeignKey(

        User,

        on_delete=models.PROTECT,

        related_name="vendor_obligations_approved",

    )



    reviewer_role = models.CharField(max_length=40)



    approved_at = models.DateTimeField()



    approved_source_digest = models.CharField(max_length=64)



    evidence_digest = models.CharField(max_length=64)



    development_only = models.BooleanField(default=True)



    class Meta:

        constraints = [

            models.CheckConstraint(

                condition=models.Q(development_only=True),

                name="vendor_obligation_approval_dev_only",

            ),

        ]



    def save(self, *args, **kwargs):



        if not self._state.adding:

            raise ValidationError(

                "Vendor obligation approvals are immutable."

            )



        if self.development_only is not True:

            raise ValidationError(

                "Operational vendor approval is not enabled."

            )



        if self.approved_by_id == self.obligation.prepared_by_id:

            raise ValidationError(

                "Self-approval is prohibited."

            )



        if self.reviewer_role == self.obligation.preparer_role:

            raise ValidationError(

                "Approval by the other management officer is required."

            )



        super().save(*args, **kwargs)



    def delete(self, *args, **kwargs):

        raise ValidationError(

            "Vendor obligation approvals cannot be deleted."

        )







class VendorPaymentPreparation(Entity):

    """Immutable fictional payment preparation, not a bank transaction."""



    class Method(models.TextChoices):

        CHECK = "CHECK", "Check"

        ACH = "ACH", "ACH"

        WIRE = "WIRE", "Wire transfer"

        CREDIT_CARD = "CREDIT_CARD", "Credit card"

        DEBIT_CARD = "DEBIT_CARD", "Debit card"

        OTHER = "OTHER", "Other"



    obligation = models.ForeignKey(

        VendorObligation,

        on_delete=models.PROTECT,

        related_name="payment_preparations",

    )



    amount = models.DecimalField(

        max_digits=12,

        decimal_places=2,

    )



    payment_method = models.CharField(

        max_length=20,

        choices=Method.choices,

    )



    proposed_payment_date = models.DateField()



    preparation_reference = models.CharField(

        max_length=150,

        unique=True,

    )



    explanation = models.TextField()



    obligation_approval_digest = models.CharField(max_length=64)



    preparation_digest = models.CharField(max_length=64)



    prepared_by = models.ForeignKey(

        User,

        on_delete=models.PROTECT,

        related_name="vendor_payments_prepared",

    )



    preparer_role = models.CharField(max_length=40)



    development_only = models.BooleanField(default=True)



    class Meta:

        constraints = [

            models.CheckConstraint(

                condition=models.Q(amount__gt=0),

                name="vendor_payment_positive_amount",

            ),

            models.CheckConstraint(

                condition=models.Q(development_only=True),

                name="vendor_payment_preparation_dev_only",

            ),

        ]



    def save(self, *args, **kwargs):

        if not self._state.adding:

            raise ValidationError(

                "Vendor payment preparations are immutable."

            )



        if self.development_only is not True:

            raise ValidationError(

                "Operational vendor payments are not enabled."

            )



        super().save(*args, **kwargs)



    def delete(self, *args, **kwargs):

        raise ValidationError(

            "Vendor payment preparations cannot be deleted."

        )





class VendorPaymentApproval(Entity):

    """Independent fictional payment approval, never payment release."""



    preparation = models.OneToOneField(

        VendorPaymentPreparation,

        on_delete=models.PROTECT,

        related_name="independent_payment_approval",

    )



    approved_by = models.ForeignKey(

        User,

        on_delete=models.PROTECT,

        related_name="vendor_payments_approved",

    )



    reviewer_role = models.CharField(max_length=40)



    approved_at = models.DateTimeField()



    approved_preparation_digest = models.CharField(max_length=64)



    evidence_digest = models.CharField(max_length=64)



    development_only = models.BooleanField(default=True)



    class Meta:

        constraints = [

            models.CheckConstraint(

                condition=models.Q(development_only=True),

                name="vendor_payment_approval_dev_only",

            ),

        ]



    def save(self, *args, **kwargs):

        if not self._state.adding:

            raise ValidationError(

                "Vendor payment approvals are immutable."

            )



        if self.development_only is not True:

            raise ValidationError(

                "Operational vendor payment approval is disabled."

            )



        if (

            self.approved_by_id == self.preparation.prepared_by_id

            or self.reviewer_role == self.preparation.preparer_role

        ):

            raise ValidationError(

                "The other management officer must approve payment."

            )



        super().save(*args, **kwargs)



    def delete(self, *args, **kwargs):

        raise ValidationError(

            "Vendor payment approvals cannot be deleted."

        )







class VendorPaymentTransaction(Entity):

    """Immutable fictional transaction against approved payment preparation."""



    preparation = models.OneToOneField(

        VendorPaymentPreparation,

        on_delete=models.PROTECT,

        related_name="recorded_transaction",

    )



    amount = models.DecimalField(

        max_digits=12,

        decimal_places=2,

    )



    payment_method = models.CharField(

        max_length=20,

        choices=VendorPaymentPreparation.Method.choices,

    )



    payment_date = models.DateField()



    transaction_reference = models.CharField(

        max_length=150,

        unique=True,

    )



    supporting_reference = models.CharField(max_length=250)



    explanation = models.TextField()



    payment_approval_digest = models.CharField(max_length=64)



    transaction_digest = models.CharField(max_length=64)



    recorded_by = models.ForeignKey(

        User,

        on_delete=models.PROTECT,

        related_name="vendor_payment_transactions_recorded",

    )



    recorder_role = models.CharField(max_length=40)



    development_only = models.BooleanField(default=True)



    class Meta:

        constraints = [

            models.CheckConstraint(

                condition=models.Q(amount__gt=0),

                name="vendor_transaction_positive_amount",

            ),

            models.CheckConstraint(

                condition=models.Q(development_only=True),

                name="vendor_transaction_dev_only",

            ),

        ]



    def save(self,*args,**kwargs):



        if not self._state.adding:

            raise ValidationError(

                "Vendor payment transactions are immutable."

            )



        if self.development_only is not True:

            raise ValidationError(

                "Operational vendor transactions are disabled."

            )



        super().save(*args,**kwargs)



    def delete(self,*args,**kwargs):



        raise ValidationError(

            "Vendor payment transactions cannot be deleted."

        )





class VendorPaymentSettlement(Entity):

    """Independent fictional bank settlement confirmation."""



    payment_transaction = models.OneToOneField(

        VendorPaymentTransaction,

        on_delete=models.PROTECT,

        related_name="independent_settlement",

    )



    amount = models.DecimalField(

        max_digits=12,

        decimal_places=2,

    )



    settlement_date = models.DateField()



    bank_reference = models.CharField(

        max_length=150,

        unique=True,

    )



    supporting_reference = models.CharField(max_length=250)



    transaction_digest = models.CharField(max_length=64)



    evidence_digest = models.CharField(max_length=64)



    confirmed_by = models.ForeignKey(

        User,

        on_delete=models.PROTECT,

        related_name="vendor_settlements_confirmed",

    )



    reviewer_role = models.CharField(max_length=40)



    confirmed_at = models.DateTimeField()



    development_only = models.BooleanField(default=True)



    class Meta:

        constraints = [

            models.CheckConstraint(

                condition=models.Q(amount__gt=0),

                name="vendor_settlement_positive_amount",

            ),

            models.CheckConstraint(

                condition=models.Q(development_only=True),

                name="vendor_settlement_dev_only",

            ),

        ]



    def save(self,*args,**kwargs):



        if not self._state.adding:

            raise ValidationError(

                "Vendor settlement confirmations are immutable."

            )



        if self.development_only is not True:

            raise ValidationError(

                "Operational vendor settlement is disabled."

            )



        if (

            self.confirmed_by_id

                == self.payment_transaction.recorded_by_id

            or self.reviewer_role

                == self.payment_transaction.recorder_role

        ):

            raise ValidationError(

                "Independent settlement confirmation is required."

            )



        super().save(*args,**kwargs)



    def delete(self,*args,**kwargs):



        raise ValidationError(

            "Vendor settlement confirmations cannot be deleted."

        )







class CorporateJournalEntry(Entity):

    """Immutable proposed fictional double-entry journal."""



    accounting_date = models.DateField()



    source_type = models.CharField(max_length=40)



    source_reference = models.CharField(

        max_length=150,

        unique=True,

    )



    evidence_reference = models.CharField(max_length=250)



    description = models.TextField()



    catalog_version = models.CharField(max_length=80)



    catalog_sha256 = models.CharField(max_length=64)



    lines = models.JSONField()



    total_debits = models.DecimalField(

        max_digits=16,

        decimal_places=2,

    )



    total_credits = models.DecimalField(

        max_digits=16,

        decimal_places=2,

    )



    journal_digest = models.CharField(max_length=64)



    prepared_by = models.ForeignKey(

        User,

        on_delete=models.PROTECT,

        related_name="corporate_journals_prepared",

    )



    preparer_role = models.CharField(max_length=40)



    development_only = models.BooleanField(default=True)



    class Meta:

        constraints = [

            models.CheckConstraint(

                condition=models.Q(

                    total_debits=models.F("total_credits")

                ),

                name="corporate_journal_balanced",

            ),

            models.CheckConstraint(

                condition=models.Q(total_debits__gt=0),

                name="corporate_journal_positive_total",

            ),

            models.CheckConstraint(

                condition=models.Q(development_only=True),

                name="corporate_journal_dev_only",

            ),

        ]



    def save(self,*args,**kwargs):



        if not self._state.adding:

            raise ValidationError(

                "Corporate journal entries are immutable."

            )



        if self.development_only is not True:

            raise ValidationError(

                "Operational general ledger posting is disabled."

            )



        super().save(*args,**kwargs)



    def delete(self,*args,**kwargs):



        raise ValidationError(

            "Corporate journal entries cannot be deleted."

        )





class CorporateJournalApproval(Entity):

    """Independent approval for fictional ledger inclusion only."""



    journal = models.OneToOneField(

        CorporateJournalEntry,

        on_delete=models.PROTECT,

        related_name="independent_journal_approval",

    )



    approved_by = models.ForeignKey(

        User,

        on_delete=models.PROTECT,

        related_name="corporate_journals_approved",

    )



    reviewer_role = models.CharField(max_length=40)



    approved_at = models.DateTimeField()



    approved_journal_digest = models.CharField(max_length=64)



    evidence_digest = models.CharField(max_length=64)



    development_only = models.BooleanField(default=True)



    class Meta:

        constraints = [

            models.CheckConstraint(

                condition=models.Q(development_only=True),

                name="corporate_journal_approval_dev_only",

            ),

        ]



    def save(self,*args,**kwargs):



        if not self._state.adding:

            raise ValidationError(

                "Corporate journal approvals are immutable."

            )



        if self.development_only is not True:

            raise ValidationError(

                "Operational financial approval is disabled."

            )



        if (

            self.approved_by_id == self.journal.prepared_by_id

            or self.reviewer_role == self.journal.preparer_role

        ):

            raise ValidationError(

                "The other management officer must approve the journal."

            )



        super().save(*args,**kwargs)



    def delete(self,*args,**kwargs):



        raise ValidationError(

            "Corporate journal approvals cannot be deleted."

        )







class CorporateAccountingPeriod(Entity):

    """Immutable proposed monthly fictional accounting period."""



    period_start = models.DateField(unique=True)



    period_end = models.DateField()



    explanation = models.TextField()



    catalog_sha256 = models.CharField(max_length=64)



    period_digest = models.CharField(max_length=64)



    prepared_by = models.ForeignKey(

        User,

        on_delete=models.PROTECT,

        related_name="corporate_periods_prepared",

    )



    preparer_role = models.CharField(max_length=40)



    development_only = models.BooleanField(default=True)



    class Meta:

        constraints = [

            models.CheckConstraint(

                condition=models.Q(

                    period_end__gte=models.F("period_start")

                ),

                name="corporate_period_valid_dates",

            ),

            models.CheckConstraint(

                condition=models.Q(development_only=True),

                name="corporate_period_dev_only",

            ),

        ]



    def save(self,*args,**kwargs):



        if not self._state.adding:

            raise ValidationError(

                "Accounting periods are immutable."

            )



        if self.development_only is not True:

            raise ValidationError(

                "Operational accounting periods are disabled."

            )



        super().save(*args,**kwargs)



    def delete(self,*args,**kwargs):



        raise ValidationError(

            "Accounting periods cannot be deleted."

        )





class CorporateAccountingPeriodEvent(Entity):

    """Append-only opening, closing and approval history."""



    class Action(models.TextChoices):



        OPEN_APPROVED = "OPEN_APPROVED", "Opening approved"
        AUTO_OPENED = "AUTO_OPENED", "Opened automatically by VERIDIAN"



        CLOSE_REQUESTED = "CLOSE_REQUESTED", "Closing requested"



        CLOSE_APPROVED = "CLOSE_APPROVED", "Closing approved"



    period = models.ForeignKey(

        CorporateAccountingPeriod,

        on_delete=models.PROTECT,

        related_name="lifecycle_events",

    )



    action = models.CharField(

        max_length=30,

        choices=Action.choices,

    )



    actor = models.ForeignKey(

        User,

        on_delete=models.PROTECT,

        related_name="corporate_period_events",

    )



    actor_role = models.CharField(max_length=40)



    recorded_at = models.DateTimeField()



    previous_digest = models.CharField(max_length=64)



    snapshot = models.JSONField(default=dict)



    explanation = models.TextField()



    evidence_digest = models.CharField(max_length=64)



    development_only = models.BooleanField(default=True)



    class Meta:

        constraints = [

            models.UniqueConstraint(

                fields=["period","action"],

                name="corporate_period_unique_action",

            ),

            models.CheckConstraint(

                condition=models.Q(development_only=True),

                name="corporate_period_event_dev_only",

            ),

        ]



    def save(self,*args,**kwargs):



        if not self._state.adding:

            raise ValidationError(

                "Accounting period events are immutable."

            )



        if self.development_only is not True:

            raise ValidationError(

                "Operational accounting period events are disabled."

            )



        super().save(*args,**kwargs)



    def delete(self,*args,**kwargs):



        raise ValidationError(

            "Accounting period events cannot be deleted."

        )







class CorporateJournalPurpose(Entity):

    """Immutable classification of special fictional journal entries."""



    class Kind(models.TextChoices):



        OPENING_BALANCE = "OPENING_BALANCE", "Opening balance"



        REVERSAL = "REVERSAL", "Reversing journal"



    journal = models.OneToOneField(

        CorporateJournalEntry,

        on_delete=models.PROTECT,

        related_name="controlled_journal_purpose",

    )



    kind = models.CharField(

        max_length=30,

        choices=Kind.choices,

    )



    original_journal = models.OneToOneField(

        CorporateJournalEntry,

        null=True,

        blank=True,

        on_delete=models.PROTECT,

        related_name="controlled_reversal",

    )



    opening_balance_key = models.CharField(

        max_length=80,

        null=True,

        blank=True,

        unique=True,

    )



    source_digest = models.CharField(max_length=64)



    evidence_digest = models.CharField(max_length=64)



    development_only = models.BooleanField(default=True)



    class Meta:

        constraints = [

            models.CheckConstraint(

                condition=(

                    models.Q(

                        kind="OPENING_BALANCE",

                        original_journal__isnull=True,

                        opening_balance_key="GECC-FICTIONAL-OPENING",

                    )

                    |

                    models.Q(

                        kind="REVERSAL",

                        original_journal__isnull=False,

                        opening_balance_key__isnull=True,

                    )

                ),

                name="corporate_journal_purpose_valid",

            ),

            models.CheckConstraint(

                condition=models.Q(development_only=True),

                name="corporate_journal_purpose_dev_only",

            ),

        ]



    def save(self,*args,**kwargs):



        if not self._state.adding:

            raise ValidationError(

                "Controlled journal classifications are immutable."

            )



        if self.development_only is not True:

            raise ValidationError(

                "Operational accounting corrections are disabled."

            )



        super().save(*args,**kwargs)



    def delete(self,*args,**kwargs):



        raise ValidationError(

            "Controlled journal classifications cannot be deleted."

        )





# STEP 1907P-6437: Pre-installation responsibility assignment.

class InstallationManagerAssignment(Entity):

    """Auditable responsibility, independent of installation scheduling."""



    project = models.ForeignKey(

        Project,

        on_delete=models.PROTECT,

        related_name="installation_manager_assignments",

    )



    msr = models.ForeignKey(

        MSR,

        on_delete=models.PROTECT,

        related_name="installation_manager_assignments",

    )



    release_package = models.ForeignKey(

        ReleasePackage,

        on_delete=models.PROTECT,

        related_name="installation_manager_assignments",

    )



    review_event = models.ForeignKey(

        AuditEvent,

        on_delete=models.PROTECT,

        related_name="installation_manager_assignments",

    )



    installation_manager = models.ForeignKey(

        User,

        on_delete=models.PROTECT,

        related_name="preinstallation_projects",

    )



    assigned_by = models.ForeignKey(

        User,

        on_delete=models.PROTECT,

        related_name="installation_manager_assignments_created",

    )



    sandbox_only = models.BooleanField(default=True)



    ended_at = models.DateTimeField(

        null=True,

        blank=True,

    )



    ended_by = models.ForeignKey(

        User,

        null=True,

        blank=True,

        on_delete=models.PROTECT,

        related_name="installation_manager_assignments_ended",

    )



    end_reason = models.TextField(blank=True)



    class Meta:

        constraints = [

            models.UniqueConstraint(

                fields=["project"],

                condition=models.Q(ended_at__isnull=True),

                name="one_active_installation_manager_assignment",

            ),

            models.CheckConstraint(

                condition=(

                    models.Q(

                        ended_at__isnull=True,

                        ended_by__isnull=True,

                        end_reason="",

                    )

                    |

                    (

                        models.Q(

                            ended_at__isnull=False,

                            ended_by__isnull=False,

                        )

                        & ~models.Q(end_reason="")

                    )

                ),

                name="installation_manager_assignment_end_integrity",

            ),

        ]



    def save(self, *args, **kwargs):



        if not self._state.adding:



            old = type(self).objects.get(pk=self.pk)



            immutable = (

                "project_id",

                "msr_id",

                "release_package_id",

                "review_event_id",

                "installation_manager_id",

                "assigned_by_id",

                "sandbox_only",

                "created_at",

            )



            if any(

                getattr(old, name) != getattr(self, name)

                for name in immutable

            ):

                raise ValidationError(

                    "Historical assignment identity is immutable."

                )



            if old.ended_at is not None:

                raise ValidationError(

                    "Ended assignments are immutable."

                )



            if (

                self.ended_at is None

                or self.ended_by_id is None

                or not self.end_reason.strip()

            ):

                raise ValidationError(

                    "Ending an assignment requires an audited reason."

                )



        return super().save(*args, **kwargs)



    def delete(self, *args, **kwargs):

        raise ValidationError(

            "Historical installation manager assignments cannot be deleted."

        )





# STEP 1907P-6441: Exact permitted duties for temporary IM coverage.

class InstallationManagerCoveragePermission(Entity):

    """Immutable restriction on existing temporary project authority."""



    project_access = models.ForeignKey(

        TemporaryProjectAccessAuthorization,

        on_delete=models.PROTECT,

        related_name="installation_coverage_permissions",

    )



    assignment = models.ForeignKey(

        InstallationManagerAssignment,

        on_delete=models.PROTECT,

        related_name="temporary_coverage_permissions",

    )



    class Duty(models.TextChoices):

        VIEW_PROJECT = "VIEW_PROJECT", "View assigned project"

        RECORD_PAYMENT = "RECORD_PAYMENT", "Record customer payment"

        EQUIPMENT = "EQUIPMENT", "Prepare equipment and materials"

        SCHEDULING = "SCHEDULING", "Manage installation scheduling"

        TECHNICIAN_ASSIGNMENT = (

            "TECHNICIAN_ASSIGNMENT", "Assign technicians"

        )

        INSPECTION = "INSPECTION", "Manage installation inspection"

        COMPLETION_CERTIFICATE = (

            "COMPLETION_CERTIFICATE", "Manage Completion Certificate"

        )



    duty = models.CharField(

        max_length=32,

        choices=Duty.choices,

    )



    approved_by = models.ForeignKey(

        User,

        on_delete=models.PROTECT,

        related_name="installation_coverage_permissions_approved",

    )



    sandbox_only = models.BooleanField(default=True)



    class Meta:

        constraints = [

            models.UniqueConstraint(

                fields=["project_access", "duty"],

                name="unique_installation_coverage_duty",

            ),

            models.CheckConstraint(

                condition=models.Q(

                    duty__in=[

                        "VIEW_PROJECT",

                        "RECORD_PAYMENT",

                        "EQUIPMENT",

                        "SCHEDULING",

                        "TECHNICIAN_ASSIGNMENT",

                        "INSPECTION",

                        "COMPLETION_CERTIFICATE",

                    ]

                ),

                name="valid_installation_coverage_duty",

            ),

        ]



    def save(self, *args, **kwargs):

        if not self._state.adding:

            raise ValidationError(

                "Temporary coverage permissions are immutable."

            )

        return super().save(*args, **kwargs)



    def delete(self, *args, **kwargs):

        raise ValidationError(

            "Historical coverage permissions cannot be deleted."

        )


class EmployeeReportingRelationship(models.Model):
    """Explicit, auditable employee supervision relationship."""

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    employee = models.ForeignKey(
        User,
        on_delete=models.PROTECT,
        related_name="employee_reporting_relationships",
    )

    manager = models.ForeignKey(
        User,
        on_delete=models.PROTECT,
        related_name="managed_employee_relationships",
    )

    employee_role = models.CharField(max_length=32)
    manager_role = models.CharField(max_length=32)

    assigned_by = models.ForeignKey(
        User,
        on_delete=models.PROTECT,
        related_name="reporting_relationships_created",
    )

    effective_at = models.DateTimeField()

    assignment_reason = models.TextField()

    ended_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    ended_by = models.ForeignKey(
        User,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="reporting_relationships_ended",
    )

    end_reason = models.TextField(blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["employee"],
                condition=models.Q(ended_at__isnull=True),
                name="one_active_employee_reporting_6870",
            ),
            models.CheckConstraint(
                condition=~models.Q(
                    employee=models.F("manager")
                ),
                name="reporting_employee_not_manager_6870",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(
                        manager_role="SALES_MANAGER",
                        employee_role="SALES_ASSOCIATE",
                    )
                    | models.Q(
                        manager_role="INSTALLATION_MANAGER",
                        employee_role="TECHNICIAN",
                    )
                ),
                name="valid_reporting_role_pair_6870",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(
                        ended_at__isnull=True,
                        ended_by__isnull=True,
                        end_reason="",
                    )
                    | (
                        models.Q(
                            ended_at__isnull=False,
                            ended_by__isnull=False,
                            ended_at__gte=models.F("effective_at"),
                        )
                        & ~models.Q(end_reason="")
                    )
                ),
                name="reporting_end_integrity_6870",
            ),
        ]

    def save(self, *args, **kwargs):

        from django.core.exceptions import ValidationError

        if not self.assignment_reason.strip():

            raise ValidationError(
                "Employee assignment reason required."
            )

        if not self._state.adding:

            old = type(self).objects.get(pk=self.pk)

            immutable = (
                "employee_id",
                "manager_id",
                "employee_role",
                "manager_role",
                "assigned_by_id",
                "effective_at",
                "assignment_reason",
            )

            if any(
                getattr(old, field) != getattr(self, field)
                for field in immutable
            ):

                raise ValidationError(
                    "Historical employee assignment is immutable."
                )

            if old.ended_at is not None:

                raise ValidationError(
                    "Ended employee assignment is immutable."
                )

            if (
                self.ended_at is None
                or self.ended_by_id is None
                or not self.end_reason.strip()
            ):

                raise ValidationError(
                    "Ending an employee assignment requires an audited reason."
                )

        return super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):

        from django.core.exceptions import ValidationError

        raise ValidationError(
            "Employee reporting history cannot be deleted."
        )




# Shared electronic document distribution - STEP 1907P-7318.
# Sandbox storage foundation. No operational dispatch authority.

import uuid as _email_uuid
from django.db import models as _email_models
from django.core.exceptions import ValidationError as _email_error


class _ImmutableEmailRecord(_email_models.Model):

    class Meta:
        abstract = True

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise _email_error("Email records are immutable.")

        if kwargs.get("force_update"):
            raise _email_error("Email records cannot be updated.")

        kwargs["force_insert"] = True
        return super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise _email_error("Email records cannot be deleted.")


class VeridianEmailIntent(_ImmutableEmailRecord):

    id = _email_models.UUIDField(
        primary_key=True,
        default=_email_uuid.uuid4,
        editable=False,
    )

    project = _email_models.ForeignKey(
        "Project",
        on_delete=_email_models.PROTECT,
        related_name="veridian_email_intents",
    )

    msr = _email_models.ForeignKey(
        "MSR",
        on_delete=_email_models.PROTECT,
        related_name="veridian_email_intents",
    )

    requested_by = _email_models.ForeignKey(
        "User",
        on_delete=_email_models.PROTECT,
        related_name="veridian_email_requests",
    )

    package_id = _email_models.CharField(max_length=128)
    document_kind = _email_models.CharField(max_length=40)
    recipient = _email_models.EmailField(max_length=254)
    sender = _email_models.EmailField(max_length=254)
    subject = _email_models.CharField(max_length=200)

    idempotency_key = _email_models.CharField(
        max_length=64,
        unique=True,
    )

    raw_sha256 = _email_models.CharField(max_length=64)
    raw_message = _email_models.BinaryField()
    attachment_manifest = _email_models.JSONField()

    sandbox_only = _email_models.BooleanField(default=True)

    created_at = _email_models.DateTimeField(
        auto_now_add=True
    )

    class Meta:
        constraints = [
            _email_models.UniqueConstraint(
                fields=[
                    "project", "msr", "package_id",
                    "document_kind", "recipient",
                ],
                name="veridian_email_package_recipient_unique",
            ),
            _email_models.CheckConstraint(
                condition=_email_models.Q(sandbox_only=True),
                name="veridian_email_intent_sandbox_only",
            ),
            _email_models.CheckConstraint(
                condition=_email_models.Q(
                    recipient="doug@sighthill.net",
                    sender="service@sighthill.net",
                ),
                name="veridian_email_restricted_addresses",
            ),
            _email_models.CheckConstraint(
                condition=_email_models.Q(
                    document_kind__in=[
                        "COMMERCIAL_PACKAGE",
                        "COMMERCIAL_PACKAGE_EXP",
                        "EXPEDITED_SERVICE_REQUEST",
                        "COMPLETION_FINANCED",
                        "COMPLETION_NON_FINANCED",
                        "DEPOSIT_RECEIPT",
                        "FINAL_RECEIPT",
                    ]
                ),
                name="veridian_email_supported_package",
            ),
        ]


class VeridianEmailAttempt(_ImmutableEmailRecord):

    id = _email_models.UUIDField(
        primary_key=True,
        default=_email_uuid.uuid4,
        editable=False,
    )

    intent = _email_models.OneToOneField(
        VeridianEmailIntent,
        on_delete=_email_models.PROTECT,
        related_name="submission_attempt",
    )

    claimed_at = _email_models.DateTimeField(
        auto_now_add=True
    )

    raw_sha256 = _email_models.CharField(max_length=64)

    simulated = _email_models.BooleanField(default=True)

    class Meta:
        constraints = [
            _email_models.CheckConstraint(
                condition=_email_models.Q(simulated=True),
                name="veridian_email_attempt_simulated_only",
            ),
        ]


class VeridianEmailOutcome(_ImmutableEmailRecord):

    id = _email_models.UUIDField(
        primary_key=True,
        default=_email_uuid.uuid4,
        editable=False,
    )

    attempt = _email_models.OneToOneField(
        VeridianEmailAttempt,
        on_delete=_email_models.PROTECT,
        related_name="submission_outcome",
    )

    status = _email_models.CharField(max_length=32)

    provider_message_id = _email_models.CharField(
        max_length=512,
        null=True,
        blank=True,
    )

    recorded_at = _email_models.DateTimeField(
        auto_now_add=True
    )

    simulated = _email_models.BooleanField(default=True)

    class Meta:
        constraints = [
            _email_models.CheckConstraint(
                condition=_email_models.Q(simulated=True),
                name="veridian_email_outcome_simulated_only",
            ),
            _email_models.CheckConstraint(
                condition=(
                    (
                        _email_models.Q(
                            status="SIMULATED_ACCEPTED",
                            provider_message_id__isnull=False,
                        )
                        & ~_email_models.Q(provider_message_id="")
                    )
                    | _email_models.Q(
                        status="SIMULATED_UNCERTAIN",
                        provider_message_id__isnull=True,
                    )
                ),
                name="veridian_email_outcome_valid_state",
            ),
        ]



# STEP 1907P-7370: Protected native signing session evidence.


class NativeSigningSession(Entity):
    """Immutable binding for a native document signing session."""

    document = models.OneToOneField(
        Document,
        on_delete=models.PROTECT,
        related_name="native_signing_session",
    )

    employee = models.ForeignKey(
        User,
        on_delete=models.PROTECT,
        related_name="native_signing_sessions",
    )

    binding = models.JSONField()
    binding_sha256 = models.CharField(max_length=64)

    def save(self, *args, **kwargs):
        if type(self).objects.filter(pk=self.pk).exists():
            raise ValidationError(
                "Native signing session binding is immutable."
            )
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValidationError(
            "Native signing sessions cannot be deleted."
        )


class NativeSigningSessionEvent(Entity):
    """Private append-only evidence of a confirmed signing stage."""

    session = models.ForeignKey(
        NativeSigningSession,
        on_delete=models.PROTECT,
        related_name="events",
    )

    class Stage(models.TextChoices):
        DOCUMENT_REVIEWED = "DOCUMENT_REVIEWED", "Document reviewed"
        CUSTOMER_SIGNED = "CUSTOMER_SIGNED", "Customer signed"
        GECC_SIGNED = "GECC_SIGNED", "GECC signed"
        COMPLETED = "COMPLETED", "Completed"

    stage = models.CharField(
        max_length=32,
        choices=Stage.choices,
    )

    sequence = models.PositiveIntegerField()
    server_time = models.DateTimeField()
    payload = models.JSONField()

    previous_digest = models.CharField(max_length=64)
    event_digest = models.CharField(max_length=64)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["session", "sequence"],
                name="native_session_sequence_unique",
            ),
            models.UniqueConstraint(
                fields=["session", "stage"],
                name="native_session_stage_unique",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(
                        sequence=1,
                        stage="DOCUMENT_REVIEWED",
                    )
                    | models.Q(
                        sequence=2,
                        stage="CUSTOMER_SIGNED",
                    )
                    | models.Q(
                        sequence=3,
                        stage__in=("GECC_SIGNED", "COMPLETED"),
                    )
                    | models.Q(
                        sequence=4,
                        stage="COMPLETED",
                    )
                ),
                name="native_session_stage_sequence_valid",
            ),
        ]

    def save(self, *args, **kwargs):
        if type(self).objects.filter(pk=self.pk).exists():
            raise ValidationError(
                "Native signing session events are immutable."
            )
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValidationError(
            "Native signing session events cannot be deleted."
        )



class DistributorInvoiceRevision8024(Entity):
    """Append-only candidate correction of retained invoice evidence.

    A revision alone does not replace authoritative financial
    evidence, approve project costs or authorize vendor payment.
    """

    invoice = models.ForeignKey(
        DistributorInvoice,
        on_delete=models.PROTECT,
        related_name="controlled_revisions_8024",
    )

    revision_number = models.PositiveIntegerField()

    previous_revision = models.ForeignKey(
        "self",
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="subsequent_revisions",
    )

    prepared_by = models.ForeignKey(
        User,
        on_delete=models.PROTECT,
        related_name="invoice_revisions_prepared_8024",
    )

    reason = models.TextField()

    previous_values = models.JSONField()

    proposed_values = models.JSONField()

    original_document_sha256 = models.CharField(max_length=64)

    revision_sha256 = models.CharField(max_length=64)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["invoice", "revision_number"],
                name="invoice_revision_sequence_8024",
            ),
            models.CheckConstraint(
                condition=models.Q(revision_number__gte=1),
                name="invoice_revision_positive_8024",
            ),
        ]

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise ValidationError(
                "Invoice revision history is immutable."
            )
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValidationError(
            "Invoice revision history cannot be deleted."
        )



class DistributorInvoiceRevisionDecision8025(Entity):
    """Immutable independent decision on an invoice correction."""

    class Decision(models.TextChoices):
        APPROVED = "APPROVED", "Approved"
        REJECTED = "REJECTED", "Rejected"

    revision = models.OneToOneField(
        DistributorInvoiceRevision8024,
        on_delete=models.PROTECT,
        related_name="independent_decision",
    )

    decided_by = models.ForeignKey(
        User,
        on_delete=models.PROTECT,
        related_name="invoice_revision_decisions_8025",
    )

    decision = models.CharField(
        max_length=20,
        choices=Decision.choices,
    )

    revision_sha256 = models.CharField(max_length=64)

    decision_notes = models.TextField(blank=True)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=models.Q(
                    decision__in=["APPROVED", "REJECTED"]
                ),
                name="invoice_revision_valid_decision_8025",
            ),
        ]

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise ValidationError(
                "Invoice revision decisions are immutable."
            )

        if self.decision not in self.Decision.values:
            raise ValidationError(
                "An explicit revision decision is required."
            )

        if self.decided_by_id == self.revision.prepared_by_id:
            raise ValidationError(
                "Independent revision verification is required."
            )

        if self.revision_sha256 != self.revision.revision_sha256:
            raise ValidationError(
                "The reviewed revision fingerprint differs."
            )

        if (
            self.decision == self.Decision.REJECTED
            and not self.decision_notes.strip()
        ):
            raise ValidationError(
                "Explain why corrections are required."
            )

        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValidationError(
            "Invoice revision decisions cannot be deleted."
        )


class DistributorInvoiceCurrentRevision8025(Entity):
    """Direct reference to the current independently approved revision.

    Only the controlled transaction service may advance this reference.
    Original invoice evidence remains immutable.
    """

    invoice = models.OneToOneField(
        DistributorInvoice,
        on_delete=models.PROTECT,
        related_name="current_controlled_revision_8025",
    )

    revision = models.OneToOneField(
        DistributorInvoiceRevision8024,
        on_delete=models.PROTECT,
        related_name="current_revision_reference_8025",
    )

    approval = models.OneToOneField(
        DistributorInvoiceRevisionDecision8025,
        on_delete=models.PROTECT,
        related_name="current_revision_approval_8025",
    )

    updated_at = models.DateTimeField(auto_now=True)

    def save(self, *args, **kwargs):
        if self.revision.invoice_id != self.invoice_id:
            raise ValidationError(
                "Revision and original invoice differ."
            )

        if self.approval.revision_id != self.revision_id:
            raise ValidationError(
                "Revision approval identity differs."
            )

        if self.approval.decision != "APPROVED":
            raise ValidationError(
                "Independent revision approval is required."
            )

        if (
            self.approval.revision_sha256
            != self.revision.revision_sha256
        ):
            raise ValidationError(
                "Approved revision fingerprint differs."
            )

        if (
            self.approval.decided_by_id
            == self.revision.prepared_by_id
        ):
            raise ValidationError(
                "Independent revision approval is required."
            )

        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValidationError(
            "The current revision reference cannot be deleted."
        )



# Consolidated Standard Expense payroll, STEP 1907P-8188.
import uuid as _weekly_payroll_uuid


class StandardWeeklyPayrollImmutable(models.Model):
    """Append-only weekly payroll evidence."""

    class Meta:
        abstract = True

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise ValidationError("Weekly payroll evidence is immutable.")
        kwargs["force_insert"] = True
        return super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValidationError("Weekly payroll evidence cannot be deleted.")


class StandardWeeklyPayrollBatch(StandardWeeklyPayrollImmutable):
    """One retained weekly payroll inventory for a pay period."""

    id = models.UUIDField(
        primary_key=True,
        default=_weekly_payroll_uuid.uuid4,
        editable=False,
    )
    period_start = models.DateField()
    period_end = models.DateField(unique=True)
    inventory = models.JSONField()
    inventory_digest = models.CharField(max_length=64)
    created_by = models.ForeignKey(User, on_delete=models.PROTECT)
    created_at = models.DateTimeField(auto_now_add=True)


class StandardWeeklyPayrollClaim(StandardWeeklyPayrollImmutable):
    """Exclusive assignment of a project's compensation obligations."""

    batch = models.ForeignKey(
        StandardWeeklyPayrollBatch,
        on_delete=models.PROTECT,
        related_name="project_claims",
    )
    project = models.OneToOneField(
        Project,
        on_delete=models.PROTECT,
        related_name="standard_weekly_payroll_claim",
    )
    source_digest = models.CharField(max_length=64)
    created_at = models.DateTimeField(auto_now_add=True)


class StandardWeeklyPayrollEvent(StandardWeeklyPayrollImmutable):
    """Retained preparation, independent approval and settlement history."""

    batch = models.ForeignKey(
        StandardWeeklyPayrollBatch,
        on_delete=models.PROTECT,
        related_name="events",
    )
    sequence = models.PositiveIntegerField()
    kind = models.CharField(max_length=32)
    data = models.JSONField()
    digest = models.CharField(max_length=64)
    created_by = models.ForeignKey(User, on_delete=models.PROTECT)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["sequence"]
        constraints = [
            models.UniqueConstraint(
                fields=["batch", "sequence"],
                name="unique_standard_weekly_event_sequence",
            ),
        ]
