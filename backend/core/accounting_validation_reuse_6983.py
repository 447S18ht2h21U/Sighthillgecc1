"""Bounded reuse of fictional accounting source validation.

Explicitly restricted to a disposable SQLite connection.
No persistent database or production caching is enabled.

Each independent financial operation owns its reuse scope.
Live authorization checks remain mandatory.
"""

from contextlib import contextmanager
from contextvars import ContextVar
from copy import deepcopy
from functools import wraps
from inspect import signature
from threading import get_ident

from django.db import connection

from .models import User


_scope = ContextVar(
    "accounting_validation_reuse_6983",
    default=None,
)

MAX_ENTRIES = 32


def isolated_connection():

    return (
        connection.vendor == "sqlite"
        and connection.settings_dict["NAME"] == ":memory:"
        and connection.connection is not None
    )


@contextmanager
def accounting_validation_scope():

    if not isolated_connection():

        yield None

        return

    if _scope.get() is not None:

        raise RuntimeError(
            "Independent accounting validation scope already active."
        )

    raw = connection.connection

    state = {
        "raw": raw,
        "thread": get_ident(),
        "generation": raw.total_changes,
        "cache": {},
        "hits": 0,
        "misses": 0,
        "invalidations": 0,
    }

    def invalidate():

        state["cache"].clear()

        state["invalidations"] += 1

    def observe_sql(execute, sql, params, many, context):

        statement = sql.lstrip().upper()

        # Rollbacks can restore earlier values without
        # decreasing SQLite's total_changes counter.

        if statement.rstrip(";").strip() != "BEGIN" and not statement.startswith((
            "SELECT ",
            "SELECT\\n",
            "SAVEPOINT ",
            "RELEASE SAVEPOINT ",
        )):

            # Permit only explicitly recognized read-only
            # database protection queries. Assignments and
            # unrecognized PRAGMA statements still invalidate.
            normalized = " ".join(
                statement.rstrip(";").split()
            )

            if normalized not in {
                "PRAGMA DATABASE_LIST",
                "PRAGMA QUERY_ONLY",
                "PRAGMA FOREIGN_KEYS",
            }:

                invalidate()

        try:

            return execute(sql, params, many, context)

        except BaseException:

            invalidate()

            raise

    token = _scope.set(state)

    try:

        with connection.execute_wrapper(observe_sql):

            yield state

    finally:

        state["cache"].clear()

        _scope.reset(token)


def reusable_accounting_reader(function):

    parameters = signature(function)

    @wraps(function)
    def wrapped(*args, **kwargs):

        state = _scope.get()

        if state is None or not isolated_connection():

            return function(*args, **kwargs)

        if (
            connection.connection is not state["raw"]
            or get_ident() != state["thread"]
            or connection.needs_rollback
        ):

            state["cache"].clear()

            return function(*args, **kwargs)

        bound = parameters.bind(*args, **kwargs)

        actor = bound.arguments["actor"]

        project_id = bound.arguments["project_id"]

        actor_id = getattr(actor, "pk", None)

        if actor_id is None:

            return function(*args, **kwargs)

        current = User.objects.filter(
            pk=actor_id,
            is_active=True,
        ).first()

        if (
            current is None
            or current.role not in ("COMPTROLLER", "CEO")
            or current.role != getattr(actor, "role", None)
        ):

            return function(*args, **kwargs)

        raw = state["raw"]

        if state["generation"] != raw.total_changes:

            state["cache"].clear()

            state["generation"] = raw.total_changes

            state["invalidations"] += 1

        key = (
            function.__module__,
            function.__qualname__,
            str(current.pk),
            current.role,
            str(project_id),
        )

        if key in state["cache"]:

            state["hits"] += 1

            return deepcopy(state["cache"][key])

        state["misses"] += 1

        generation = raw.total_changes

        invalidations = state["invalidations"]

        result = function(*args, **kwargs)

        if (
            isinstance(result, dict)
            and raw.total_changes == generation
            and state["invalidations"] == invalidations
            and not connection.needs_rollback
            and len(state["cache"]) < MAX_ENTRIES
        ):

            state["cache"][key] = deepcopy(result)

        return result

    return wrapped
