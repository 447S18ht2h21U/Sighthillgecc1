"""Comptroller-controlled customer payment workflow API."""
from decimal import Decimal, InvalidOperation
from django.db import transaction
from django.db.models import Sum
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework import serializers, status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from .customer_payment_recording_4714 import (
    record_pending_customer_payment,
)
from .customer_payment_bank_confirmation_services import (
    confirm_customer_payment_bank_availability,
)
from .payment_services import verify_customer_payment
from .customer_payment_confirmation_choices_6111 import (
    confirmation_choices,
)
from .models import CustomerPayment, CustomerPaymentAdjustment
from .customer_payment_authority_6088 import (
    require_payment_reader,
    require_payment_verifier,
    payment_project_scope,
)


class RecordPaymentInput(serializers.Serializer):
    project = serializers.UUIDField()
    kind = serializers.ChoiceField(
        choices=CustomerPayment.Kind.choices
    )
    amount = serializers.DecimalField(
        max_digits=12, decimal_places=2
    )
    payment_method = serializers.ChoiceField(
        choices=[
            (value, label)
            for value, label in CustomerPayment.Method.choices
            if value != CustomerPayment.Method.UNKNOWN
        ]
    )
    payment_method_description = serializers.CharField(
        max_length=100,
        required=False,
        allow_blank=True,
        default="",
    )
    received_date = serializers.DateField()
    payment_reference = serializers.CharField(
        max_length=150, allow_blank=False, trim_whitespace=True
    )


class BankConfirmationInput(serializers.Serializer):
    bank_reference = serializers.CharField(max_length=150)
    confirmation_date = serializers.DateField()
    confirmation_method = serializers.CharField(max_length=100)
    confirmation_note = serializers.CharField(
        max_length=2000,
        required=False,
        allow_blank=True,
        default="",
    )


def payment_details(payment):
    confirmation = getattr(payment, "bank_confirmation", None)

    return {
        "id": str(payment.pk),
        "project": str(payment.project_id),
        "msr": str(payment.msr_id),
        "kind": payment.kind,
        "amount": str(payment.amount),
        "received_date": payment.received_date.isoformat(),
        "payment_method": payment.payment_method,
        "payment_method_label": payment.get_payment_method_display(),
        "confirmation_choices": confirmation_choices(
            payment.payment_method
        ),
        "payment_method_description": payment.payment_method_description,
        "payment_reference": payment.payment_reference,
        "status": payment.status,
        "recorded_by_id": str(payment.recorded_by_id),
        "bank_confirmed": confirmation is not None,
        "confirmation_date": (
            confirmation.confirmation_date.isoformat()
            if confirmation is not None else None
        ),
    }


class CustomerPaymentViewSet(viewsets.GenericViewSet):
    permission_classes = [IsAuthenticated]
    http_method_names = ["get", "post", "head", "options"]
    queryset = CustomerPayment.objects.none()

    def get_queryset(self):
        require_payment_reader(self.request.user)
        return (
            CustomerPayment.objects
            .filter(
                project__in=payment_project_scope(
                    self.request.user
                )
            )
            .select_related("bank_confirmation")
            .order_by("-created_at", "-pk")
        )

    @action(
        detail=False,
        methods=["get", "post"],
        url_path="compensation-arrangements",
    )
    def compensation_arrangements_6170(self, request):
        from .project_compensation_arrangements_6168 import (
            require_management,
            available_recipients,
        )

        from .project_compensation_approval_6169 import (
            list_arrangements,
            submit_arrangement,
            approve_arrangement,
        )

        require_management(request.user)

        if request.method == "GET":

            selected_project = request.query_params.get("project")

            if selected_project:

                from .compensation_project_context_8071 import (
                    compensation_project_context,
                )

                response = Response(
                    compensation_project_context(
                        request.user,
                        selected_project,
                    )
                )

                response["Cache-Control"] = "private, no-store"

                return response

            from .shared_project_eligibility_6703 import financial_project_directory, require_approved_project_record
            from .project_expense_categories_6845 import category_inventory
            projects = []
            for project in financial_project_directory(request.user).select_related("customer"):
                if project.state == "COMPLETED" or project.pending_id is not None:
                    continue
                try:
                    require_approved_project_record(project)
                except ValidationError:
                    continue
                projects.append({"project_id": str(project.pk), "project_code": project.code,
                                 "customer_name": project.customer.legal_name})
            records = list_arrangements(request.user)

            for item in records:
                item["approval_available"] = (
                    item["approval"] is None
                    and item["disposition"] is None
                    and item["created_by"] != str(request.user.pk)
                    and item["preparer_role"] != request.user.role
                )

            for item in records:
                item["withdrawal_available"] = (
                    item["approval"] is None
                    and item["disposition"] is None
                    and item["created_by"] == str(request.user.pk)
                    and item["preparer_role"] == request.user.role
                )

                item["return_available"] = item["approval_available"]

            response = Response({
                "actor_role": request.user.role,
                "recipients": available_recipients(request.user),
                "projects": projects,
                "expense_categories": [row for row in category_inventory() if not row["source_controlled"]],
                "arrangements": records,
                "development_only": True,
                "payroll_authorized": False,
                "financial_posting_authorized": False,
                "payment_release_authorized": False,
            })

        else:
            operation = request.data.get("operation")

            if request.data.get("fictional_confirmed") is not True:
                raise ValidationError(
                    "Explicit fictional confirmation required."
                )

            if operation == "submit":
                class ArrangementInput(serializers.Serializer):
                    scope = serializers.ChoiceField(choices=("STANDARD", "PROJECT_SPECIFIC"), required=False)
                    project_id = serializers.UUIDField(required=False, allow_null=True)
                    terms_format = serializers.ChoiceField(choices=("CATEGORIZED_COMPENSATION_6849",), required=False)
                    additional_categories = serializers.ListField(child=serializers.DictField(), required=False, max_length=100)
                    effective_date = serializers.DateField()
                    rows = serializers.ListField(
                        child=serializers.DictField(),
                        min_length=1,
                        max_length=100,
                    )
                    explanation = serializers.CharField(
                        max_length=2000
                    )

                serializer = ArrangementInput(data=request.data)
                serializer.is_valid(raise_exception=True)

                values = dict(serializer.validated_data)

                if values.get("scope") == "PROJECT_SPECIFIC":

                    from datetime import date
                    from .compensation_project_context_8071 import (
                        compensation_project_context,
                    )

                    context = compensation_project_context(
                        request.user,
                        values.get("project_id"),
                    )

                    if not context["preparation_available"]:
                        raise ValidationError(
                            context["review_reasons"]
                            or ["Project compensation preparation is unavailable."]
                        )

                    verified_date = date.fromisoformat(
                        context["contract_signed_date"]
                    )

                    if values["effective_date"] != verified_date:
                        raise ValidationError(
                            "The Contract signed date has changed or differs "
                            "from verified evidence. Refresh project information."
                        )

                    values["effective_date"] = verified_date

                result = submit_arrangement(
                    actor=request.user,
                    fictional_confirmed=True,
                    **values,
                )

            elif operation in ("withdraw", "return"):
                from .compensation_correction_6175 import (
                    record_disposition,
                )

                class CorrectionInput(serializers.Serializer):
                    arrangement_id = serializers.UUIDField()
                    expected_terms_digest = serializers.CharField(
                        min_length=64,
                        max_length=64,
                    )
                    reason = serializers.CharField(max_length=2000)

                serializer = CorrectionInput(data=request.data)
                serializer.is_valid(raise_exception=True)

                result = record_disposition(
                    actor=request.user,
                    action=(
                        "WITHDRAWN" if operation == "withdraw"
                        else "RETURNED"
                    ),
                    fictional_confirmed=True,
                    **serializer.validated_data,
                )

            elif operation == "approve":
                if request.data.get("reviewed") is not True:
                    raise ValidationError(
                        "Explicit independent review required."
                    )

                class ApprovalInput(serializers.Serializer):
                    arrangement_id = serializers.UUIDField()
                    expected_terms_digest = serializers.CharField(
                        min_length=64,
                        max_length=64,
                    )

                serializer = ApprovalInput(data=request.data)
                serializer.is_valid(raise_exception=True)

                result = approve_arrangement(
                    actor=request.user,
                    reviewed=True,
                    fictional_confirmed=True,
                    **serializer.validated_data,
                )

            else:
                raise ValidationError(
                    "Select a supported compensation operation."
                )

            response = Response(result, status=201)

        response["Cache-Control"] = "private, no-store"
        return response


    @action(
        detail=False,
        methods=["get"],
        url_path="compensation-preview",
    )
    def compensation_preview_6163(self, request):
        from uuid import UUID
        from django.shortcuts import get_object_or_404
        from .models import Project

        from .customer_payment_authority_6088 import (
            require_payment_actor,
        )

        from .historical_payment_reconciliation_6127 import (
            require_development_reconciliation,
        )

        from .fictional_compensation_preview_6163 import (
            compensation_preview,
            DEFAULT_SCENARIO,
        )

        require_development_reconciliation()

        require_payment_actor(
            request.user, ("COMPTROLLER", "CEO")
        )

        try:
            project_id = UUID(
                str(request.query_params.get("project", ""))
            )
        except (ValueError, TypeError):
            raise ValidationError("Select a valid project.")

        project = get_object_or_404(
            Project, pk=project_id
        )

        supplied = {
            key: request.query_params[key]
            for key in DEFAULT_SCENARIO
            if key in request.query_params
        }

        scenario = supplied if supplied else None

        response = Response(
            compensation_preview(
                request.user,
                project,
                scenario,
            )
        )

        response["Cache-Control"] = "private, no-store"

        return response


    @action(
        detail=False,
        methods=["get"],
        url_path="management-payroll-forecast",
    )
    def management_payroll_forecast_6201(self, request):
        from .project_compensation_arrangements_6168 import (
            require_management,
        )

        from .management_payroll_forecast_6206 import (
            management_payroll_forecast,
        )

        require_management(request.user)

        value = request.query_params.get("days", "30")

        if value == "all":
            days = None

        elif value in ("7", "30", "60", "90"):
            days = int(value)

        else:
            raise ValidationError(
                "Select a valid forecast period."
            )

        response = Response(
            management_payroll_forecast(
                request.user,
                horizon_days=days,
            )
        )

        response["Cache-Control"] = "private, no-store"

        return response


    @action(
        detail=False,
        methods=["get", "post"],
        url_path="forecast-estimates",
    )
    def forecast_estimates_6200(self, request):
        from uuid import UUID
        from django.shortcuts import get_object_or_404

        from .models import Project

        from .project_compensation_arrangements_6168 import (
            require_management,
        )

        from .project_forecast_estimates_6199 import (
            require_project,
            estimate_history,
            submit_forecast_estimate,
            approve_forecast_estimate,
            FALSE_FLAGS,
        )

        require_management(request.user)

        if request.method == "GET":

            project_id = request.query_params.get("project")

            if project_id:

                try:
                    project_id = UUID(str(project_id))
                except (ValueError, TypeError):
                    raise ValidationError(
                        "Select a valid project."
                    )

                project = get_object_or_404(
                    Project, pk=project_id
                )

                result = estimate_history(
                    request.user, project
                )

            else:
                projects = []
                review_required = []

                candidates = (
                    Project.objects.filter(
                        current_approved__isnull=False
                    )
                    .exclude(
                        state__in=(
                            "CANCELLED",
                            "LOST",
                            "INACTIVE",
                            "COMPLETED",
                        )
                    )
                    .exclude(
                        sales_status__in=(
                            "CANCELLED",
                            "LOST",
                            "INACTIVE",
                        )
                    )
                    .select_related(
                        "current_approved",
                        "customer",
                    )
                    .order_by("code")
                )

                for project in candidates:

                    try:
                        msr, price = require_project(project)

                        history = estimate_history(
                            request.user,
                            project,
                            include_category_inventory=False,
                        )

                    except ValidationError:

                        review_required.append({
                            "project_id": str(project.pk),
                            "project_code": project.code,
                            "reason": (
                                "Project estimate sources "
                                "require review."
                            ),
                        })

                        continue

                    latest = history["latest_estimate"]
                    approved = history[
                        "current_approved_estimate"
                    ]

                    projects.append({
                        "project_id": str(project.pk),
                        "project_code": project.code,
                        "customer_name": (
                            project.customer.legal_name
                        ),
                        "msr_id": str(msr.pk),
                        "retail_price": format(price, ".2f"),
                        "latest_version": (
                            latest["version"]
                            if latest else None
                        ),
                        "approved_version": (
                            approved["version"]
                            if approved else None
                        ),
                        "approval_available": history[
                            "approval_available"
                        ],
                        "newer_estimate_awaiting_approval":
                            history[
                                "newer_estimate_awaiting_approval"
                            ],
                    })

                result = {
                    "actor_role": request.user.role,
                    "projects": projects,
                    "review_required": review_required,
                    "development_only": True,
                    **FALSE_FLAGS,
                }

            response = Response(result)

        else:

            operation = request.data.get("operation")

            class CommonInput(serializers.Serializer):
                project_id = serializers.UUIDField()
                msr_id = serializers.UUIDField()

            class SubmitInput(CommonInput):
                expenses = serializers.DictField()
                expected_eligibility_date = (
                    serializers.DateField(
                        required=False,
                        allow_null=True,
                        default=None,
                    )
                )
                explanation = serializers.CharField(
                    max_length=2000
                )

            class ApproveInput(CommonInput):
                estimate_id = serializers.UUIDField()
                expected_estimate_digest = (
                    serializers.CharField(
                        min_length=64,
                        max_length=64,
                    )
                )

            if request.data.get(
                "fictional_confirmed"
            ) is not True:
                raise ValidationError(
                    "Explicit fictional confirmation required."
                )

            if operation == "submit":

                serializer = SubmitInput(
                    data=request.data
                )

            elif operation == "approve":

                if request.data.get("reviewed") is not True:
                    raise ValidationError(
                        "Independent review confirmation required."
                    )

                serializer = ApproveInput(
                    data=request.data
                )

            else:
                raise ValidationError(
                    "Select a valid forecast operation."
                )

            serializer.is_valid(raise_exception=True)

            get_object_or_404(
                Project,
                pk=serializer.validated_data["project_id"],
            )

            if operation == "submit":

                result = submit_forecast_estimate(
                    actor=request.user,
                    fictional_confirmed=True,
                    **serializer.validated_data,
                )

            else:

                result = approve_forecast_estimate(
                    actor=request.user,
                    fictional_confirmed=True,
                    reviewed=True,
                    **serializer.validated_data,
                )

            response = Response(result, status=201)

        response["Cache-Control"] = "private, no-store"

        return response


    @action(
        detail=False,
        methods=["get"],
        url_path="management-project-payroll",
    )
    def management_project_payroll_6193(self, request):
        from .management_project_payroll_6193 import (
            management_project_payroll,
        )

        response = Response(
            management_project_payroll(request.user)
        )

        response["Cache-Control"] = "private, no-store"

        return response


    @action(
        detail=False,
        methods=["get", "post"],
        url_path="project-payroll-approval",
    )
    def project_payroll_approval_6191(self, request):
        from uuid import UUID
        from django.shortcuts import get_object_or_404

        from .models import Project

        from .project_compensation_arrangements_6168 import (
            require_management,
        )

        from .fictional_payroll_approval_6191 import (
            payroll_approval_review,
            approve_fictional_payroll,
        )

        require_management(request.user)

        if request.method == "GET":
            try:
                project_id = UUID(
                    str(request.query_params.get("project", ""))
                )
            except (ValueError, TypeError):
                raise ValidationError("Select a valid project.")

            project = get_object_or_404(
                Project, pk=project_id
            )

            response = Response(
                payroll_approval_review(request.user, project)
            )

        else:
            if (
                request.data.get("reviewed") is not True
                or request.data.get("fictional_confirmed") is not True
            ):
                raise ValidationError(
                    "Explicit independent fictional review required."
                )

            class ApprovalInput(serializers.Serializer):
                project_id = serializers.UUIDField()
                msr_id = serializers.UUIDField()
                expected_review_digest = serializers.CharField(
                    min_length=64,
                    max_length=64,
                )

            serializer = ApprovalInput(data=request.data)

            serializer.is_valid(raise_exception=True)

            get_object_or_404(
                Project,
                pk=serializer.validated_data["project_id"],
            )

            response = Response(
                approve_fictional_payroll(
                    actor=request.user,
                    reviewed=True,
                    fictional_confirmed=True,
                    **serializer.validated_data,
                ),
                status=201,
            )

        response["Cache-Control"] = "private, no-store"

        return response


    @action(
        detail=False,
        methods=["get", "post"],
        url_path="project-payroll-preparation",
    )
    def project_payroll_preparation_6189(self, request):
        from uuid import UUID
        from django.shortcuts import get_object_or_404

        from .models import Project

        from .project_compensation_arrangements_6168 import (
            require_management,
        )

        from .fictional_payroll_preparation_6189 import (
            payroll_preparation_review,
            retain_payroll_preparation,
        )

        require_management(request.user)

        if request.method == "GET":
            try:
                project_id = UUID(
                    str(request.query_params.get("project", ""))
                )
            except (ValueError, TypeError):
                raise ValidationError("Select a valid project.")

            project = get_object_or_404(
                Project, pk=project_id
            )

            response = Response(
                payroll_preparation_review(
                    request.user, project
                )
            )

        else:
            if request.data.get("fictional_confirmed") is not True:
                raise ValidationError(
                    "Explicit fictional confirmation required."
                )

            class PreparationInput(serializers.Serializer):
                project_id = serializers.UUIDField()
                msr_id = serializers.UUIDField()
                expected_preparation_digest = serializers.CharField(
                    min_length=64,
                    max_length=64,
                )

            serializer = PreparationInput(
                data=request.data
            )

            serializer.is_valid(raise_exception=True)

            get_object_or_404(
                Project,
                pk=serializer.validated_data["project_id"],
            )

            response = Response(
                retain_payroll_preparation(
                    actor=request.user,
                    fictional_confirmed=True,
                    **serializer.validated_data,
                ),
                status=201,
            )

        response["Cache-Control"] = "private, no-store"

        return response


    @action(
        detail=False,
        methods=["get", "post"],
        url_path="retain-project-compensation",
    )
    def retain_project_compensation_6187(self, request):
        from uuid import UUID
        from django.shortcuts import get_object_or_404

        from .models import Project

        from .project_compensation_arrangements_6168 import (
            require_management,
        )

        from .retained_project_compensation_6187 import (
            retention_review,
            retain_project_calculation,
        )

        require_management(request.user)

        if request.method == "GET":
            try:
                project_id = UUID(
                    str(request.query_params.get("project", ""))
                )
            except (ValueError, TypeError):
                raise ValidationError("Select a valid project.")

            project = get_object_or_404(
                Project, pk=project_id
            )

            response = Response(
                retention_review(request.user, project)
            )

        else:
            if request.data.get("fictional_confirmed") is not True:
                raise ValidationError(
                    "Explicit fictional retention confirmation required."
                )

            class RetentionInput(serializers.Serializer):
                project_id = serializers.UUIDField()
                msr_id = serializers.UUIDField()
                expected_calculation_digest = serializers.CharField(
                    min_length=64,
                    max_length=64,
                )

            serializer = RetentionInput(data=request.data)

            serializer.is_valid(raise_exception=True)

            get_object_or_404(
                Project,
                pk=serializer.validated_data["project_id"],
            )

            response = Response(
                retain_project_calculation(
                    actor=request.user,
                    fictional_confirmed=True,
                    **serializer.validated_data,
                ),
                status=201,
            )

        response["Cache-Control"] = "private, no-store"

        return response


    @action(
        detail=False,
        methods=["get"],
        url_path="shared-project-approvals",
    )
    def shared_project_approvals_6746(self, request):

        from .shared_project_approvals_6746 import (
            approval_inventory,
        )

        result = approval_inventory(
            request.user,
            request.query_params.get("kind", ""),
        )

        response = Response(result)

        response["Cache-Control"] = "private, no-store"

        return response


    @action(
        detail=False,
        methods=["get"],
        url_path="approved-project-compensation",
    )
    def approved_project_compensation_6182(self, request):
        from uuid import UUID
        from django.shortcuts import get_object_or_404
        from .models import Project

        from .project_compensation_arrangements_6168 import (
            require_management,
        )

        from .project_compensation_source_6670 import (
            approved_project_calculation,
        )

        require_management(request.user)

        try:
            project_id = UUID(
                str(request.query_params.get("project", ""))
            )
        except (ValueError, TypeError):
            raise ValidationError("Select a valid project.")

        project = get_object_or_404(
            Project, pk=project_id
        )

        response = Response(
            approved_project_calculation(request.user, project)
        )

        response["Cache-Control"] = "private, no-store"

        return response


    @action(
        detail=False,
        methods=["get"],
        url_path="financial-distributor-invoice",
    )
    def financial_distributor_invoice_6184(self, request):
        import base64

        from hashlib import sha256
        from uuid import UUID

        from django.shortcuts import get_object_or_404

        from .models import Project

        from .project_compensation_arrangements_6168 import (
            require_management,
        )

        from .fictional_project_expenses_6160 import (
            prepare_project_expenses,
        )

        require_management(request.user)

        try:
            project_id = UUID(
                str(request.query_params.get("project", ""))
            )
        except (ValueError, TypeError):
            raise ValidationError("Select a valid project.")

        project = get_object_or_404(
            Project, pk=project_id
        )

        expenses = prepare_project_expenses(
            request.user, project
        )

        sources = expenses["distributor_sources"]

        if (
            expenses["development_only"] is not True
            or expenses["project_id"] != str(project.pk)
            or expenses["msr_id"] != str(project.current_approved_id)
            or expenses["financial_posting_authorized"] is not False
        ):
            raise ValidationError(
                "Distributor expense evidence requires review."
            )

        payload = {
            "project_id": str(project.pk),
            "msr_id": str(project.current_approved_id),
            "development_only": True,
            "internal_financial_document": True,
            "financial_posting_authorized": False,
            "distributor_sources": sources,
        }

        document = request.query_params.get("document")

        if document is not None:
            matches = [
                source for source in sources
                if document == (
                    "invoice:" + source["allocation_id"]
                )
            ]

            if len(matches) != 1:
                raise ValidationError(
                    "Invoice is not an established expense "
                    "source for this project."
                )

            source = matches[0]

            # Reuse the existing protected original-document
            # retrieval service, including its authorization,
            # project binding and retained fingerprint checks.

            original = self.completion_review_document_6144(
                request
            )

            if original.status_code != 200:
                raise ValidationError(
                    "Original distributor invoice unavailable."
                )

            media = original["Content-Type"].split(";")[0]

            if media not in (
                "application/pdf",
                "image/jpeg",
                "image/png",
            ):
                raise ValidationError(
                    "Unsupported invoice document format."
                )

            content = bytes(original.content)

            if not content or len(content) > 15 * 1024 * 1024:
                raise ValidationError(
                    "Invoice document size requires review."
                )

            digest = sha256(content).hexdigest()

            if digest != source["invoice_sha256"].lower():
                raise ValidationError(
                    "Original invoice fingerprint differs "
                    "from the established expense source."
                )

            payload["document"] = {
                "allocation_id": source["allocation_id"],
                "invoice_id": source["invoice_id"],
                "invoice_number": source["invoice_number"],
                "content_type": media,
                "sha256": digest,
                "size": len(content),
                "content_base64": base64.b64encode(
                    content
                ).decode("ascii"),
            }

        response = Response(payload)

        response["Cache-Control"] = "private, no-store"
        response["X-Content-Type-Options"] = "nosniff"

        return response


    @action(
        detail=False,
        methods=["get", "post"],
        url_path="project-expense-approval",
    )
    def project_expense_approval_6180(self, request):
        from uuid import UUID
        from django.shortcuts import get_object_or_404
        from .models import Project

        from .project_compensation_arrangements_6168 import (
            require_management,
        )

        from .fictional_expense_approval_6180 import (
            expense_approval_review,
            approve_fictional_expenses,
        )

        require_management(request.user)

        if request.method == "GET":
            try:
                project_id = UUID(
                    str(request.query_params.get("project", ""))
                )
            except (ValueError, TypeError):
                raise ValidationError("Select a valid project.")

            project = get_object_or_404(
                Project, pk=project_id
            )

            result = expense_approval_review(
                request.user, project
            )

            response = Response(result)

        else:
            if (
                request.data.get("reviewed") is not True
                or request.data.get("fictional_confirmed") is not True
            ):
                raise ValidationError(
                    "Explicit independent expense review required."
                )

            class ExpenseApprovalInput(serializers.Serializer):
                project_id = serializers.UUIDField()
                msr_id = serializers.UUIDField()
                expected_review_digest = serializers.CharField(
                    min_length=64,
                    max_length=64,
                )

            serializer = ExpenseApprovalInput(
                data=request.data
            )

            serializer.is_valid(raise_exception=True)

            get_object_or_404(
                Project,
                pk=serializer.validated_data["project_id"],
            )

            result = approve_fictional_expenses(
                actor=request.user,
                reviewed=True,
                fictional_confirmed=True,
                **serializer.validated_data,
            )

            response = Response(result, status=201)

        response["Cache-Control"] = "private, no-store"

        return response


    @action(
        detail=False,
        methods=["get", "post"],
        url_path="project-expense-statement",
    )
    def project_expense_statement_6161(self, request):
        from uuid import UUID
        from django.shortcuts import get_object_or_404
        from .models import Project

        from .customer_payment_authority_6088 import (
            require_payment_actor,
        )

        from .historical_payment_reconciliation_6127 import (
            require_development_reconciliation,
        )

        from .fictional_expense_statement_6161 import (
            expense_statement_review,
            record_expense_statement,
        )

        require_development_reconciliation()

        require_payment_actor(
            request.user, ("COMPTROLLER", "CEO")
        )

        if request.method == "GET":
            try:
                project_id = UUID(
                    str(request.query_params.get("project", ""))
                )
            except (ValueError, TypeError):
                raise ValidationError("Select a valid project.")

            project = get_object_or_404(Project, pk=project_id)

            response = Response(
                expense_statement_review(request.user, project)
            )

        else:
            class ExpenseInput(serializers.Serializer):
                project_id = serializers.UUIDField()
                msr_id = serializers.UUIDField()
                preparation_digest = serializers.CharField(
                    min_length=64, max_length=64
                )
                entered_expenses = serializers.DictField()
                fictional_confirmed = serializers.BooleanField()

            serializer = ExpenseInput(data=request.data)
            serializer.is_valid(raise_exception=True)

            if request.data.get("fictional_confirmed") is not True:
                raise ValidationError(
                    "Explicit fictional confirmation required."
                )

            get_object_or_404(
                Project, pk=serializer.validated_data["project_id"]
            )

            response = Response(
                record_expense_statement(
                    actor=request.user,
                    **serializer.validated_data,
                ),
                status=201,
            )

        response["Cache-Control"] = "private, no-store"

        return response


    @action(
        detail=False,
        methods=["get"],
        url_path="project-expenses",
    )
    def project_expenses_6160(self, request):
        from uuid import UUID
        from django.shortcuts import get_object_or_404

        from .models import Project

        from .customer_payment_authority_6088 import (
            require_payment_actor,
        )

        from .historical_payment_reconciliation_6127 import (
            require_development_reconciliation,
        )

        from .fictional_project_expenses_6160 import (
            prepare_project_expenses,
        )

        require_development_reconciliation()

        require_payment_actor(
            request.user,
            ("COMPTROLLER", "CEO"),
        )

        try:
            project_id = UUID(
                str(request.query_params.get("project", ""))
            )
        except (ValueError, TypeError):
            raise ValidationError("Select a valid project.")

        project = get_object_or_404(
            Project, pk=project_id
        )

        response = Response(
            prepare_project_expenses(
                request.user,
                project,
            )
        )

        response["Cache-Control"] = "private, no-store"

        return response


    @action(
        detail=False,
        methods=["get", "post"],
        url_path="fictional-receipt-delivery",
    )
    def fictional_receipt_delivery_6155(self, request):
        from uuid import UUID
        from django.shortcuts import get_object_or_404

        from .models import Project

        from .fictional_receipt_dispatch_6154 import (
            require_dispatch_authority,
            dispatch_review,
            record_test_dispatch,
        )

        require_dispatch_authority(request.user)

        if request.method == "GET":
            try:
                project_id = UUID(
                    str(request.query_params.get("project", ""))
                )
            except (ValueError, TypeError):
                raise ValidationError("Select a valid project.")

            project = get_object_or_404(
                Project, pk=project_id
            )

            result = dispatch_review(
                request.user, project
            )

            response = Response(result)

        else:
            class DispatchInput(serializers.Serializer):
                project_id = serializers.UUIDField()
                msr_id = serializers.UUIDField()
                receipt_evidence_id = serializers.UUIDField()
                expected_pdf_sha256 = serializers.CharField(
                    min_length=64,
                    max_length=64,
                )
                recipient = serializers.EmailField()
                test_recipient_confirmed = serializers.BooleanField()

            serializer = DispatchInput(data=request.data)
            serializer.is_valid(raise_exception=True)

            if request.data.get(
                "test_recipient_confirmed"
            ) is not True:
                raise ValidationError(
                    "Explicit test recipient confirmation required."
                )

            values = dict(serializer.validated_data)

            project = get_object_or_404(
                Project,
                pk=values["project_id"],
            )

            if (
                values.pop("msr_id")
                != project.current_approved_id
            ):
                raise ValidationError(
                    "Approved agreement changed. Refresh and review."
                )

            result = record_test_dispatch(
                actor=request.user,
                **values,
            )

            response = Response(result, status=201)

        response["Cache-Control"] = "private, no-store"

        return response


    @action(
        detail=False,
        methods=["get", "post"],
        url_path="fictional-receipt",
    )
    def fictional_receipt_6152(self, request):
        import base64

        from uuid import UUID
        from django.shortcuts import get_object_or_404

        from .models import Project

        from .customer_payment_authority_6088 import (
            require_payment_actor,
        )

        from .historical_payment_reconciliation_6127 import (
            require_development_reconciliation,
        )

        from .fictional_receipt_retention_6151 import (
            APPROVED_PDF_SHA256,
            authorize,
            verify_pdf,
            retained_receipt,
            retain_approved_fictional_receipt,
        )

        from .fictional_receipt_layout_6148 import (
            render_revised_fictional_receipt,
        )

        require_development_reconciliation()

        require_payment_actor(
            request.user,
            ("COMPTROLLER", "CEO"),
        )

        if request.method == "POST":
            class RetentionInput(serializers.Serializer):
                project_id = serializers.UUIDField()
                msr_id = serializers.UUIDField()
                expected_pdf_sha256 = serializers.CharField(
                    min_length=64,
                    max_length=64,
                )
                visual_acceptance_confirmed = (
                    serializers.BooleanField()
                )

            serializer = RetentionInput(data=request.data)

            serializer.is_valid(raise_exception=True)

            if request.data.get(
                "visual_acceptance_confirmed"
            ) is not True:
                raise ValidationError(
                    "Explicit visual acceptance is required."
                )

            values = dict(serializer.validated_data)

            project = get_object_or_404(
                Project,
                pk=values["project_id"],
            )

            authorize(request.user, project)

            if (
                values.pop("msr_id")
                != project.current_approved_id
            ):
                raise ValidationError(
                    "Approved project agreement changed."
                )

            result = retain_approved_fictional_receipt(
                actor=request.user,
                **values,
            )

            response = Response({
                key: value
                for key, value in result.items()
                if key != "pdf_bytes"
            }, status=201)

            response["Cache-Control"] = "private, no-store"

            return response

        try:
            project_id = UUID(
                str(request.query_params.get("project", ""))
            )
        except (ValueError, TypeError):
            raise ValidationError("Select a valid project.")

        project = get_object_or_404(
            Project,
            pk=project_id,
        )

        authorize(request.user, project)

        result = retained_receipt(
            request.user,
            project,
        )

        retained = result is not None

        if not retained:
            result = render_revised_fictional_receipt(
                request.user,
                project,
            )

        content = verify_pdf(
            result["pdf_bytes"],
            APPROVED_PDF_SHA256,
        )

        for flag in (
            "receipt_issuance_authorized",
            "customer_delivery_verified",
            "financial_posting_authorized",
            "project_completion_authorized",
        ):
            if result.get(flag) is not False:
                raise ValidationError(
                    "Unexpected operational authority."
                )

        payload = {
            key: value
            for key, value in result.items()
            if key != "pdf_bytes"
        }

        payload["retained"] = retained

        payload["pdf_base64"] = (
            base64.b64encode(content).decode("ascii")
        )

        response = Response(payload)

        response["Cache-Control"] = "private, no-store"

        return response


    @action(
        detail=False,
        methods=["get", "post"],
        url_path="project-completion-review",
    )
    def project_completion_review_6144(self, request):
        from uuid import UUID

        from django.shortcuts import get_object_or_404

        from .models import Project, ProjectEvidence

        from .documents import canonical_hash

        from .customer_payment_authority_6088 import (
            require_payment_actor,
        )

        from .historical_payment_reconciliation_6127 import (
            require_development_reconciliation,
        )

        from .fictional_receipt_evidence_approval_6143 import (
            APPROVAL_KIND,
            independent_review,
            approve_independent_review,
        )

        require_development_reconciliation()

        require_payment_actor(
            request.user,
            ("COMPTROLLER", "CEO"),
        )

        if request.method == "GET":
            try:
                project_id = UUID(
                    str(request.query_params.get("project", ""))
                )
            except (ValueError, TypeError):
                raise ValidationError(
                    "Select a valid project."
                )

            project = get_object_or_404(
                Project,
                pk=project_id,
            )

            review = independent_review(
                request.user,
                project,
            )

            retained = None

            if review["existing_approval_id"]:
                record = ProjectEvidence.objects.get(
                    pk=review["existing_approval_id"],
                    msr=project.current_approved,
                    kind=APPROVAL_KIND,
                )

                if (
                    record.digest != canonical_hash(record.data)
                    or record.data.get("reviewed_by")
                        != str(record.created_by_id)
                    or record.data.get("development_only")
                        is not True
                    or record.data.get("receipt_issuance_authorized")
                        is not False
                    or record.data.get("project_completion_authorized")
                        is not False
                ):
                    raise ValidationError(
                        "Retained review integrity requires attention."
                    )

                retained = {
                    "id": str(record.pk),
                    "digest": record.digest,
                    "reviewed_at": record.data["reviewed_at"],
                    "reviewed_by": str(record.created_by_id),
                    "status": record.data["status"],
                }

            return Response({
                "review": review,
                "retained_approval": retained,
                "development_only": True,
                "receipt_issuance_authorized": False,
                "project_completion_authorized": False,
            })

        class ReviewInput(serializers.Serializer):
            project_id = serializers.UUIDField()
            review_digest = serializers.CharField(
                min_length=64,
                max_length=64,
            )
            distributor_examined = serializers.BooleanField()
            certificate_examined = serializers.BooleanField()
            exceptions_acknowledged = serializers.BooleanField()
            fictional_acceptance_confirmed = serializers.BooleanField()

        serializer = ReviewInput(data=request.data)

        serializer.is_valid(raise_exception=True)

        for field in (
            "distributor_examined",
            "certificate_examined",
            "exceptions_acknowledged",
            "fictional_acceptance_confirmed",
        ):
            if request.data.get(field) is not True:
                raise ValidationError(
                    "Explicit review confirmations are required."
                )

        record = approve_independent_review(
            actor=request.user,
            **serializer.validated_data,
        )

        return Response({
            "approval_id": str(record.pk),
            "approval_digest": record.digest,
            "development_only": True,
            "receipt_issuance_authorized": False,
            "project_completion_authorized": False,
        }, status=201)


    @action(
        detail=False,
        methods=["get"],
        url_path="completion-review-document",
    )
    def completion_review_document_6144(self, request):
        import base64

        from hashlib import sha256
        from uuid import UUID

        from django.http import HttpResponse
        from django.shortcuts import get_object_or_404

        from .models import (
            Project,
            ProjectEvidence,
            DistributorInvoiceAllocation,
        )

        from .fictional_receipt_evidence_approval_6143 import (
            independent_review,
        )

        from .customer_payment_authority_6088 import (
            require_payment_actor,
        )

        from .historical_payment_reconciliation_6127 import (
            require_development_reconciliation,
        )

        require_development_reconciliation()

        require_payment_actor(
            request.user,
            ("COMPTROLLER", "CEO"),
        )

        try:
            project_id = UUID(
                str(request.query_params.get("project", ""))
            )
        except (ValueError, TypeError):
            raise ValidationError("Invalid project.")

        project = get_object_or_404(
            Project,
            pk=project_id,
        )

        review = independent_review(
            request.user,
            project,
        )

        key = request.query_params.get("document", "")

        certificate = review["certificate"]

        comparison = review["certificate_comparison"]

        if key.startswith("invoice:"):
            allocation_id = key.split(":", 1)[1]

            matches = [
                item
                for item in review["distributor_reviews"]
                if item["allocation_id"] == allocation_id
            ]

            if len(matches) != 1:
                raise ValidationError(
                    "Distributor document not available."
                )

            allocation = DistributorInvoiceAllocation.objects.get(
                pk=allocation_id,
                project=project,
                msr=project.current_approved,
            )

            invoice = allocation.invoice
            content = bytes(invoice.content)
            expected = matches[0]["invoice_sha256"]

            media = invoice.content_type

            extensions = {
                "application/pdf": ".pdf",
                "image/jpeg": ".jpg",
                "image/png": ".png",
            }

            if media not in extensions:
                raise ValidationError(
                    "Unsupported internal invoice type."
                )

            filename = (
                "Internal-Distributor-Invoice"
                + extensions[media]
            )

        elif key == "original-certificate":
            original = ProjectEvidence.objects.get(
                pk=certificate["original_evidence_id"],
                msr=project.current_approved,
            )

            content = base64.b64decode(
                original.data["pdf_base64"],
                validate=True,
            )

            expected = comparison["original_pdf_sha256"]

            media = "application/pdf"
            filename = "Original-Completion-Certificate.pdf"

        elif key in (
            "signed-certificate",
            "provider-completion",
        ):
            retained = ProjectEvidence.objects.get(
                pk=certificate["retained_evidence_id"],
                msr=project.current_approved,
            )

            documents = retained.data["documents"]

            entries = (
                list(documents.values())
                if isinstance(documents, dict)
                else documents
            )

            digest_key = (
                "signed_pdf_sha256"
                if key == "signed-certificate"
                else "completion_pdf_sha256"
            )

            expected = comparison[digest_key]

            matches = [
                entry
                for entry in entries
                if entry["pdf_sha256"].lower()
                    == expected.lower()
            ]

            if len(matches) != 1:
                raise ValidationError(
                    "Retained provider document requires review."
                )

            content = base64.b64decode(
                matches[0]["pdf_base64"],
                validate=True,
            )

            media = "application/pdf"

            filename = (
                "Signed-Sandbox-Completion-Certificate.pdf"
                if key == "signed-certificate"
                else "DocuSign-Certificate-of-Completion.pdf"
            )

        else:
            raise ValidationError(
                "Unknown review document."
            )

        if sha256(content).hexdigest() != expected.lower():
            raise ValidationError(
                "Review document fingerprint mismatch."
            )

        response = HttpResponse(
            content,
            content_type=media,
        )

        response["Content-Disposition"] = (
            'inline; filename="' + filename + '"'
        )

        response["Cache-Control"] = "private, no-store"
        response["X-Content-Type-Options"] = "nosniff"

        return response

    @action(
        detail=False,
        methods=["post"],
        url_path="historical-payment-method",
    )
    def historical_payment_method_6136(self, request):
        from .payment_method_correction_6135 import (
            approve_payment_method_correction,
            ALLOWED_METHODS,
        )

        from .customer_payment_authority_6088 import (
            require_payment_actor,
        )

        from .historical_payment_reconciliation_6127 import (
            require_development_reconciliation,
        )

        require_development_reconciliation()

        require_payment_actor(
            request.user,
            ("COMPTROLLER", "CEO"),
        )

        class CorrectionInput(serializers.Serializer):
            payment_id = serializers.UUIDField()
            reconciliation_id = serializers.UUIDField()
            corrected_method = serializers.ChoiceField(
                choices=sorted(ALLOWED_METHODS)
            )
            evidence_reference = serializers.CharField(
                max_length=250
            )
            explanation = serializers.CharField(
                max_length=2000
            )
            reviewed = serializers.BooleanField()

        serializer = CorrectionInput(data=request.data)
        serializer.is_valid(raise_exception=True)

        if request.data.get("reviewed") is not True:
            raise ValidationError(
                "Explicit review confirmation is required."
            )

        record = approve_payment_method_correction(
            request.user,
            **serializer.validated_data,
        )

        return Response({
            "correction_id": str(record.pk),
            "payment_id": str(record.payment_id),
            "reconciliation_id": str(record.reconciliation_id),
            "corrected_method": record.corrected_method,
            "development_only": True,
            "receipt_authorized": False,
        }, status=201)

    @action(
        detail=False,
        methods=["get", "post"],
        url_path="historical-reconciliation",
    )
    def historical_reconciliation_6130(self, request):
        from .customer_payment_authority_6088 import (
            require_payment_actor,
        )

        from .historical_payment_reconciliation_6127 import (
            reconciliation_review,
            approve_historical_payment,
            require_development_reconciliation,
        )

        require_development_reconciliation()

        require_payment_actor(
            request.user,
            ("COMPTROLLER", "CEO"),
        )

        if request.method == "GET":
            if "project" in request.query_params:
                project_id = serializers.UUIDField().run_validation(
                    request.query_params.get("project")
                )

                project = (
                    payment_project_scope(request.user)
                    .select_related("current_approved")
                    .filter(pk=project_id)
                    .first()
                )

                if project is None:
                    raise PermissionDenied(
                        "Project is outside your authorized scope."
                    )

                if (
                    project.current_approved is None
                    or project.current_approved.status != "APPROVED"
                ):
                    raise ValidationError(
                        "A current approved agreement is required."
                    )

                candidates = (
                    CustomerPayment.objects
                    .filter(project=project)
                    .exclude(msr_id=project.current_approved_id)
                    .exclude(status=CustomerPayment.Status.REJECTED)
                    .select_related(
                        "msr",
                        "project__current_approved",
                        "bank_confirmation",
                    )
                    .order_by("received_date", "pk")
                )

                from .reconciled_payment_eligibility_6132 import (
                    fictional_reconciled_financial_assessment,
                )

                assessment = fictional_reconciled_financial_assessment(
                    project
                )

                financial_review = {
                    key: str(assessment[key])
                    for key in (
                        "approved_total",
                        "qualifying_funds",
                        "historical_reconciled_funds",
                        "outstanding_balance",
                    )
                }

                financial_review.update({
                    "simulated_full_payment": assessment[
                        "simulated_full_payment"
                    ],
                    "payment_details_complete": assessment[
                        "payment_details_complete"
                    ],
                    "financial_integrity_blockers": assessment[
                        "financial_integrity_blockers"
                    ],
                    "payment_information_warnings": assessment[
                        "payment_information_warnings"
                    ],
                    "receipt_authorized": False,
                    "installation_authorized": False,
                    "project_completion_authorized": False,
                })

                return Response({
                    "project_id": str(project.pk),
                    "current_msr_id": str(project.current_approved_id),
                    "financial_assessment": financial_review,
                    "reviews": [
                        reconciliation_review(request.user, payment)
                        for payment in candidates
                    ],
                    "development_only": True,
                    "receipt_authorized": False,
                })

            payment_id = serializers.UUIDField().run_validation(
                request.query_params.get("payment")
            )

            payment = CustomerPayment.objects.filter(
                pk=payment_id
            ).first()

            if payment is None:
                raise ValidationError("Payment is unavailable.")

            return Response(
                reconciliation_review(
                    request.user,
                    payment,
                )
            )

        class ReconciliationInput(serializers.Serializer):
            payment_id = serializers.UUIDField()
            target_msr_id = serializers.UUIDField()
            review_digest = serializers.RegexField(
                regex=r"^[a-f0-9]{64}$"
            )
            evidence_reference = serializers.CharField(
                max_length=250
            )
            explanation = serializers.CharField(
                max_length=2000
            )
            reviewed = serializers.BooleanField()

        serializer = ReconciliationInput(data=request.data)
        serializer.is_valid(raise_exception=True)

        if request.data.get("reviewed") is not True:
            raise ValidationError(
                "Explicit review confirmation is required."
            )

        record = approve_historical_payment(
            request.user,
            **serializer.validated_data,
        )

        return Response({
            "reconciliation_id": str(record.pk),
            "payment_id": str(record.payment_id),
            "target_msr_id": str(record.target_msr_id),
            "amount": str(record.amount),
            "approved_by": str(record.approved_by_id),
            "approved_at": record.approved_at.isoformat(),
            "development_only": True,
            "receipt_authorized": False,
        }, status=201)

    @action(
        detail=False,
        methods=["get"],
        url_path="management-report",
    )
    def management_report_6119(self, request):
        from .management_financial_reporting_6119 import (
            management_financial_report,
        )

        return Response(
            management_financial_report(
                request.user,
                request.query_params.get("period", "month"),
            )
        )

    @action(detail=False, methods=["get"], url_path="projects")
    def projects(self, request):
        projects = (
            payment_project_scope(request.user)
            .exclude(state="CANCELLED")
            .filter(current_approved__status="APPROVED")
            .select_related("customer", "current_approved")
            .order_by("customer__legal_name", "code")
        )

        return Response([
            {
                "id": str(project.pk),
                "code": project.code,
                "customer_name": project.customer.legal_name,
                "location": project.location,
                "msr_id": str(project.current_approved_id),
                "approved_total": str(
                    project.current_approved.snapshot.get(
                        "total_price", ""
                    )
                ),
            }
            for project in projects
        ])

    @action(detail=False, methods=["get"], url_path="summary")
    def summary(self, request):
        project_id = serializers.UUIDField().run_validation(
            request.query_params.get("project")
        )

        project = (
            payment_project_scope(request.user)
            .select_related("current_approved")
            .filter(pk=project_id)
            .first()
        )

        if project is None:
            raise PermissionDenied("Project is outside your authorized scope.")

        msr = project.current_approved

        if msr is None or msr.status != "APPROVED":
            raise ValidationError("An approved customer agreement is required.")

        try:
            total = Decimal(str(msr.snapshot["total_price"]))
        except (KeyError, TypeError, ValueError, InvalidOperation):
            raise ValidationError("The approved customer price requires review.")

        if not total.is_finite() or total <= 0:
            raise ValidationError("The approved customer price requires review.")

        payments = list(
            CustomerPayment.objects.filter(project=project)
            .exclude(status=CustomerPayment.Status.REJECTED)
            .select_related("bank_confirmation")
        )

        recorded = Decimal("0.00")
        confirmed = Decimal("0.00")
        adjustments = Decimal("0.00")
        blockers = set()
        references = set()
        reference_counts = {}

        for payment in payments:
            reference = payment.payment_reference.strip().casefold()

            if reference:
                reference_counts[reference] = (
                    reference_counts.get(reference, 0) + 1
                )

        excluded_payment_count = 0
        excluded_recorded_amount = Decimal("0.00")

        for payment in payments:
            reference = payment.payment_reference.strip().casefold()

            if (
                not reference
                or reference_counts.get(reference, 0) != 1
            ):
                blockers.add(
                    "Payment references require reconciliation."
                )

                excluded_payment_count += 1
                excluded_recorded_amount += payment.amount

                # Neither duplicate is presumed to be the
                # authoritative payment. Preserve both records
                # but exclude both from reliable financial totals.
                continue

            references.add(reference)

            adjusted = (
                CustomerPaymentAdjustment.objects.filter(
                    payment=payment,
                    status=CustomerPaymentAdjustment.Status.APPROVED,
                ).aggregate(total=Sum("amount"))["total"]
                or Decimal("0.00")
            )

            if adjusted < 0 or adjusted > payment.amount:
                blockers.add("A payment adjustment requires review.")
                continue

            net = payment.amount - adjusted

            if net < 0:
                blockers.add("A payment amount requires review.")
                continue

            recorded += net
            adjustments += adjusted

            if payment.msr_id != msr.pk:
                blockers.add(
                    "An earlier payment requires operational reconciliation. A fictional reconciliation does not establish production authority."
                )

            confirmation = getattr(payment, "bank_confirmation", None)

            if (
                payment.status == CustomerPayment.Status.VERIFIED
                and payment.verified_by_id
                and payment.verified_by_id != payment.recorded_by_id
                and payment.verified_at
                and confirmation is not None
                and confirmation.confirmed_by_id != payment.recorded_by_id
                and confirmation.confirmed_at
                and confirmation.confirmed_at >= payment.verified_at
                and confirmation.confirmation_date >= payment.received_date
                and confirmation.bank_reference.strip()
            ):
                confirmed += net
            elif net > 0:
                blockers.add("The Comptroller or CEO must confirm the recorded funds.")

        if recorded > total:
            blockers.add("Recorded payments exceed the approved customer price.")

        from django.utils import timezone
        from zoneinfo import ZoneInfo

        operational_date = timezone.localdate(
            timezone=ZoneInfo("America/New_York")
        )

        return Response({
            "operational_date": operational_date.isoformat(),
            "project_id": str(project.pk),
            "msr_id": str(msr.pk),
            "approved_total": str(total),
            "net_recorded": str(recorded),
            "payment_totals_complete": excluded_payment_count == 0,
            "excluded_payment_count": excluded_payment_count,
            "excluded_recorded_amount": str(excluded_recorded_amount),
            "bank_confirmed_recorded": str(confirmed),
            "approved_adjustments": str(adjustments),
            "provisional_balance": str(max(total-recorded, Decimal("0.00"))),
            "review_messages": sorted(blockers),
            "receipt_authorized": False,
        })

    def list(self, request):
        rows = self.get_queryset()
        project_id = request.query_params.get("project")

        if project_id:
            project_id = serializers.UUIDField().run_validation(
                project_id
            )
            rows = rows.filter(project_id=project_id)

        return Response([
            payment_details(payment)
            for payment in rows[:250]
        ])

    def create(self, request):
        require_payment_reader(request.user)
        fields = RecordPaymentInput(data=request.data)
        fields.is_valid(raise_exception=True)

        payment = record_pending_customer_payment(
            actor=request.user,
            project_id=fields.validated_data["project"],
            kind=fields.validated_data["kind"],
            amount=fields.validated_data["amount"],
            received_date=fields.validated_data["received_date"],
            payment_reference=fields.validated_data["payment_reference"],
            payment_method=fields.validated_data["payment_method"],
            payment_method_description=fields.validated_data[
                "payment_method_description"
            ],
        )

        return Response(
            payment_details(payment),
            status=status.HTTP_201_CREATED,
        )

    @action(
        detail=False,
        methods=["get", "post"],
        url_path="discrepancy-review",
    )
    def discrepancy_review_7156(self, request):

        from .payment_discrepancy_resolution_7156 import (
            payment_discrepancy_review,
            reject_pending_discrepancy,
        )

        require_payment_verifier(request.user)

        if request.method == "GET":

            payment_id = serializers.UUIDField().run_validation(
                request.query_params.get("payment")
            )

            return Response(
                payment_discrepancy_review(
                    request.user, payment_id
                )
            )

        class ResolutionInput(serializers.Serializer):

            payment_id = serializers.UUIDField()
            project_id = serializers.UUIDField()
            review_digest = serializers.RegexField(
                regex=r"^[a-f0-9]{64}$"
            )
            evidence_reference = serializers.CharField(
                max_length=250
            )
            explanation = serializers.CharField(
                max_length=2000
            )
            reviewed = serializers.BooleanField()
            fictional_confirmed = serializers.BooleanField()

        if (
            request.data.get("reviewed") is not True
            or request.data.get("fictional_confirmed") is not True
        ):
            raise ValidationError(
                "Explicit review and fictional confirmation are required."
            )

        fields = ResolutionInput(data=request.data)
        fields.is_valid(raise_exception=True)

        return Response(
            reject_pending_discrepancy(
                actor=request.user,
                **fields.validated_data,
            ),
            status=201,
        )

    @action(detail=True, methods=["post"], url_path="verify")
    def verify(self, request, pk=None):
        require_payment_verifier(request.user)

        with transaction.atomic():
            payment = self.get_object()
            result = verify_customer_payment(
                request.user, payment.pk
            )

        return Response(payment_details(result))

    @action(
        detail=True,
        methods=["post"],
        url_path="bank-confirm",
    )
    def bank_confirm(self, request, pk=None):
        require_payment_verifier(request.user)
        fields = BankConfirmationInput(data=request.data)
        fields.is_valid(raise_exception=True)

        with transaction.atomic():
            payment = self.get_object()
            confirm_customer_payment_bank_availability(
                actor=request.user,
                payment_id=payment.pk,
                **fields.validated_data,
            )

        payment.refresh_from_db()
        return Response(payment_details(payment))
