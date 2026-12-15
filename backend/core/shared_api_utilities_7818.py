"""Shared API response and authorization utilities."""

from django.shortcuts import get_object_or_404
from rest_framework.exceptions import PermissionDenied
from .models import Role, SigningPlan


def private(response):
    response['Cache-Control'] = 'private, no-store'
    response['Referrer-Policy'] = 'no-referrer'
    response['X-Content-Type-Options'] = 'nosniff'
    return response


def authorized_reader(actor, project):
    if not actor or not actor.is_active:
        raise PermissionDenied('An active GECC user is required.')
    if actor.role in {Role.COMPTROLLER, Role.CEO}:
        return
    if (
        actor.role == Role.SALES_MANAGER
        and project.reviewer_id == actor.id
    ):
        return
    raise PermissionDenied(
        'Commercial signing verification requires an authorized project reviewer.'
    )


def scoped_plan(request, plan_id):
    from .api import project_scope

    return get_object_or_404(SigningPlan.objects.select_related('msr__project'),
                            pk=plan_id, msr__project__in=project_scope(request.user))
