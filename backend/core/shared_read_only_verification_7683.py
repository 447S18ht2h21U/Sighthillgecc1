"""Explicitly scoped verification reuse for read-only processing.

No persistent cache, authorization substitution, or cross-request reuse.
Only explicitly selected, read-only verification operations may use it.
"""

from contextlib import contextmanager
from contextvars import ContextVar
from copy import deepcopy
from threading import get_ident


_current_scope = ContextVar(
    "veridian_read_only_verification_7683",
    default=None,
)


@contextmanager
def read_only_verification_scope(*, actor_id):

    identity = str(actor_id).strip()

    if actor_id is None or not identity:
        raise ValueError(
            "A verified employee identity is required."
        )

    if _current_scope.get() is not None:
        raise RuntimeError(
            "Nested verification scopes are not permitted."
        )

    scope = {
        "actor_id": identity,
        "thread_id": get_ident(),
        "active": True,
        "results": {},
        "hits": 0,
        "misses": 0,
    }

    token = _current_scope.set(scope)

    try:
        yield scope

    finally:
        scope["active"] = False
        scope["results"].clear()
        _current_scope.reset(token)


def verified_read(
    *,
    actor_id,
    project_id,
    operation,
    evidence_key,
    verify,
    cache_if=None,
):

    scope = _current_scope.get()

    if scope is None:
        return verify()

    if not scope["active"]:
        return verify()

    if scope["thread_id"] != get_ident():
        raise RuntimeError(
            "Verification scope cannot cross threads."
        )

    if str(actor_id) != scope["actor_id"]:
        raise RuntimeError(
            "Verification scope employee identity differs."
        )

    if project_id is None or not str(project_id).strip():
        raise ValueError(
            "A project identity is required."
        )

    if not isinstance(operation, str) or not operation.strip():
        raise ValueError(
            "A verification operation identity is required."
        )

    if not isinstance(evidence_key, tuple):
        raise TypeError(
            "An explicit immutable evidence key is required."
        )

    key = (
        str(actor_id),
        str(project_id),
        operation,
        evidence_key,
    )

    hash(key)

    if key in scope["results"]:

        scope["hits"] += 1

        return deepcopy(
            scope["results"][key]
        )

    scope["misses"] += 1

    # Verification failures propagate directly.
    # Nothing is retained unless verification succeeds.

    value = verify()

    # Restrict retained results to plain evidence data.
    # Do not retain model instances or lazy querysets.

    if cache_if is not None and not cache_if(value):
        return value

    require_plain_evidence(value)

    scope["results"][key] = deepcopy(value)

    return deepcopy(value)


def require_plain_evidence(value):

    if type(value) in (
        str,
        int,
        float,
        bool,
        bytes,
        type(None),
    ):
        return

    if type(value) in (list, tuple):

        for item in value:
            require_plain_evidence(item)

        return

    if type(value) is dict:

        for key, item in value.items():

            if type(key) is not str:
                raise TypeError(
                    "Evidence dictionary keys must be strings."
                )

            require_plain_evidence(item)

        return

    raise TypeError(
        "Only plain verified evidence may be retained."
    )


@contextmanager
def protected_inventory_scope(*, actor_id):
    """Only broaden reuse on the isolated SQLite memory acceptance database."""
    from django.db import connection, transaction

    if (
        connection.vendor != "sqlite"
        or str(connection.settings_dict["NAME"]) != ":memory:"
        or connection.in_atomic_block
        or not connection.get_autocommit()
    ):
        yield {"hits": 0, "misses": 0}
        return

    with connection.cursor() as cursor:
        cursor.execute("PRAGMA database_list")
        if any(row[2] for row in cursor.fetchall()):
            raise RuntimeError("Inventory database is not exclusively in memory.")
        cursor.execute("PRAGMA query_only")
        previous = cursor.fetchone()[0]
        cursor.execute("PRAGMA query_only=ON")
    try:
        with transaction.atomic():
            with read_only_verification_scope(actor_id=actor_id) as scope:
                scope["snapshot_connection"] = connection.connection
                yield scope
    finally:
        with connection.cursor() as cursor:
            cursor.execute("PRAGMA query_only=" + ("ON" if previous else "OFF"))


def snapshot_read(*, project_id, operation, evidence_key, verify,
                  actor_id=None, cache_if=None):
    from django.db import connection

    scope = _current_scope.get()
    if not scope or "snapshot_connection" not in scope:
        return verify()
    if (scope["thread_id"] != get_ident()
            or scope["snapshot_connection"] is not connection.connection
            or not connection.in_atomic_block):
        raise RuntimeError("Inventory snapshot integrity differs.")
    return verified_read(
        actor_id=scope["actor_id"] if actor_id is None else actor_id,
        project_id=project_id, operation=operation,
        evidence_key=evidence_key, verify=verify, cache_if=cache_if,
    )


def inventory_snapshot_active():
    scope = _current_scope.get()
    return bool(scope and scope["active"] and "snapshot_connection" in scope)


@contextmanager
def protected_revision_read_scope(*, actor_id):
    """A separate read-only verification phase; never span a write.

    Only the isolated memory acceptance connection may reuse evidence.
    Existing inventory scope semantics are unchanged.
    """
    from django.db import connection
    if not connection.in_atomic_block:
        with protected_inventory_scope(actor_id=actor_id) as scope:
            yield scope
        return
    if (connection.vendor != "sqlite"
            or str(connection.settings_dict["NAME"]) != ":memory:"):
        yield None
        return
    with connection.cursor() as cursor:
        cursor.execute("PRAGMA database_list")
        if any(row[2] for row in cursor.fetchall()):
            raise RuntimeError("Revision verification database is not exclusively in memory.")
        cursor.execute("PRAGMA query_only")
        previous = cursor.fetchone()[0]
        cursor.execute("PRAGMA query_only=ON")
    try:
        with read_only_verification_scope(actor_id=actor_id) as scope:
            scope["snapshot_connection"] = connection.connection
            yield scope
    finally:
        with connection.cursor() as cursor:
            cursor.execute("PRAGMA query_only=" + ("ON" if previous else "OFF"))



def approved_master_snapshot_bytes(path):
    """Read immutable document bytes within an existing snapshot.

    Outside that scope, preserve ordinary live filesystem access.
    Original register and document fingerprint validators remain
    responsible for deciding whether the bytes are approved.
    """

    from pathlib import Path

    path = Path(path)

    return snapshot_read(
        project_id="approved-document-masters",
        operation="immutable-master-bytes-7800",
        evidence_key=(str(path.resolve()),),
        verify=path.read_bytes,
    )


def reuse_approved_master_result(function):
    """Reuse only explicitly selected immutable master operations."""

    from functools import wraps
    from inspect import signature

    parameters = signature(function)

    @wraps(function)
    def wrapped(*args, **kwargs):

        if not inventory_snapshot_active():
            return function(*args, **kwargs)

        bound = parameters.bind(*args, **kwargs)
        bound.apply_defaults()

        key = tuple(bound.arguments.items())

        try:
            hash(key)
        except TypeError:
            return function(*args, **kwargs)

        return snapshot_read(
            project_id="approved-document-masters",
            operation=(
                function.__module__ + "." + function.__name__
                + "-7800"
            ),
            evidence_key=key,
            verify=lambda: function(*args, **kwargs),
        )

    return wrapped
