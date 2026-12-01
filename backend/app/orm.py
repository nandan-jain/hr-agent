"""Django-style query API on top of SQLAlchemy.

    User.objects.filter(role__name="admin", is_active=True).order_by("-id").all()
    User.objects.filter(Q(email__icontains=q) | Q(full_name__icontains=q))[0:20].all()
    User.objects.get(id=1)              # raises User.DoesNotExist
    User.objects.filter(id=1).first()   # or None
    User.objects.create(email=..., ...)
    user.save(); user.delete()

Field lookups: exact (default), iexact, ne, contains, icontains, startswith,
istartswith, in, gt, gte, lt, lte, isnull. Relationships can be traversed with
`__`, e.g. `roles__name="admin"` or `role__name="viewer"`.

The session is the one opened for the current request (see `app.db.get_db`);
outside a request, wrap code in `with session_scope():`.
"""

from __future__ import annotations

import contextvars
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from typing import Any, Generic, TypeVar

from sqlalchemy import ColumnElement, Select, and_, func, not_, or_, select
from sqlalchemy.orm import RelationshipProperty, Session

T = TypeVar("T")

_session: contextvars.ContextVar[Session | None] = contextvars.ContextVar(
    "db_session", default=None
)


def current_session() -> Session:
    session = _session.get()
    if session is None:
        raise RuntimeError(
            "No database session is active. Inside a request it is opened by get_db; "
            "elsewhere use `with session_scope():`."
        )
    return session


def bind_session(session: Session | None) -> None:
    _session.set(session)


@contextmanager
def session_scope() -> Iterator[Session]:
    """Open a session for scripts, tests and background jobs."""
    from app.db import SessionLocal

    with SessionLocal() as session:
        token = _session.set(session)
        try:
            yield session
        finally:
            _session.reset(token)


class ObjectDoesNotExist(Exception):
    pass


class MultipleObjectsReturned(Exception):
    pass


# --- Lookups ---
OPERATORS: dict[str, Callable[[Any, Any], ColumnElement[bool]]] = {
    "exact": lambda c, v: c.is_(None) if v is None else c == v,
    "iexact": lambda c, v: func.lower(c) == str(v).lower(),
    "ne": lambda c, v: c.is_not(None) if v is None else c != v,
    "contains": lambda c, v: c.contains(v),
    "icontains": lambda c, v: c.ilike(f"%{v}%"),
    "startswith": lambda c, v: c.startswith(v),
    "istartswith": lambda c, v: c.ilike(f"{v}%"),
    "in": lambda c, v: c.in_(list(v)),
    "gt": lambda c, v: c > v,
    "gte": lambda c, v: c >= v,
    "lt": lambda c, v: c < v,
    "lte": lambda c, v: c <= v,
    "isnull": lambda c, v: c.is_(None) if v else c.is_not(None),
}


def _lookup(model: type, path: list[str], value: Any) -> ColumnElement[bool]:
    name, rest = path[0], path[1:]
    attr = getattr(model, name, None)
    prop = getattr(attr, "property", None)
    if prop is None:
        raise AttributeError(f"{model.__name__} has no field '{name}'")

    if isinstance(prop, RelationshipProperty):
        if not rest:  # filter(role=role_obj) / filter(roles=role_obj)
            return attr.contains(value) if prop.uselist else attr == value
        inner = _lookup(prop.mapper.class_, rest, value)
        return attr.any(inner) if prop.uselist else attr.has(inner)

    op = rest[0] if rest else "exact"
    if len(rest) > 1 or op not in OPERATORS:
        raise ValueError(f"Unsupported lookup '{'__'.join(path)}'")
    return OPERATORS[op](attr, value)


def _conditions(model: type, args: tuple, kwargs: dict) -> list[ColumnElement[bool]]:
    conds = [a.resolve(model) if isinstance(a, Q) else a for a in args]
    conds += [_lookup(model, key.split("__"), value) for key, value in kwargs.items()]
    return conds


class Q:
    """Combine lookups with | (or), & (and) and ~ (not)."""

    def __init__(self, *children: Q, _op: str = "and", _negated: bool = False, **lookups: Any):
        self.children = list(children)
        self.lookups = lookups
        self.op = _op
        self.negated = _negated

    def __or__(self, other: Q) -> Q:
        return Q(self, other, _op="or")

    def __and__(self, other: Q) -> Q:
        return Q(self, other, _op="and")

    def __invert__(self) -> Q:
        return Q(self, _negated=True)

    def resolve(self, model: type) -> ColumnElement[bool]:
        parts = [c.resolve(model) for c in self.children]
        parts += [_lookup(model, k.split("__"), v) for k, v in self.lookups.items()]
        expr = or_(*parts) if self.op == "or" else and_(*parts)
        return not_(expr) if self.negated else expr


# --- QuerySet ---
class QuerySet(Generic[T]):
    def __init__(self, model: type[T], stmt: Select | None = None):
        self.model = model
        self._stmt = stmt if stmt is not None else select(model)

    def _clone(self, stmt: Select) -> QuerySet[T]:
        return QuerySet(self.model, stmt)

    # Building
    def filter(self, *args: Any, **kwargs: Any) -> QuerySet[T]:
        return self._clone(self._stmt.where(*_conditions(self.model, args, kwargs)))

    def exclude(self, *args: Any, **kwargs: Any) -> QuerySet[T]:
        return self._clone(self._stmt.where(not_(and_(*_conditions(self.model, args, kwargs)))))

    def order_by(self, *fields: str) -> QuerySet[T]:
        clauses = []
        for f in fields:
            col = getattr(self.model, f.lstrip("-"))
            clauses.append(col.desc() if f.startswith("-") else col.asc())
        return self._clone(self._stmt.order_by(None).order_by(*clauses))

    def __getitem__(self, key: slice) -> QuerySet[T]:
        if not isinstance(key, slice) or key.step is not None:
            raise TypeError("QuerySet only supports [start:stop] slicing")
        start = key.start or 0
        stmt = self._stmt.offset(start)
        if key.stop is not None:
            stmt = stmt.limit(max(key.stop - start, 0))
        return self._clone(stmt)

    # Executing
    def all(self) -> list[T]:
        return list(current_session().scalars(self._stmt).unique())

    def __iter__(self) -> Iterator[T]:
        return iter(self.all())

    def first(self) -> T | None:
        return current_session().scalars(self._stmt.limit(1)).unique().first()

    def get(self, *args: Any, **kwargs: Any) -> T:
        rows = self.filter(*args, **kwargs)._clone_limit(2)
        if not rows:
            raise self.model.DoesNotExist(f"{self.model.__name__} matching query does not exist")
        if len(rows) > 1:
            raise MultipleObjectsReturned(f"get() returned more than one {self.model.__name__}")
        return rows[0]

    def _clone_limit(self, n: int) -> list[T]:
        return list(current_session().scalars(self._stmt.limit(n)).unique())

    def count(self) -> int:
        sub = self._stmt.order_by(None).subquery()
        return current_session().scalar(select(func.count()).select_from(sub)) or 0

    def exists(self) -> bool:
        return bool(current_session().scalar(select(self._stmt.exists())))

    def create(self, **kwargs: Any) -> T:
        obj = self.model(**kwargs)
        obj.save()
        return obj


class Manager:
    """`Model.objects` — returns a fresh QuerySet for the model."""

    def __get__(self, instance: Any, owner: type[T]) -> QuerySet[T]:
        if instance is not None:
            raise AttributeError("Manager isn't accessible via model instances")
        return QuerySet(owner)
