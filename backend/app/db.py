from collections.abc import AsyncIterator
from typing import Any, ClassVar, Self

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import settings
from app.orm import Manager, ObjectDoesNotExist, bind_session, current_session

engine = create_engine(settings.database_url, pool_pre_ping=True)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


class Base(DeclarativeBase):
    objects: ClassVar[Any] = Manager()
    DoesNotExist: ClassVar[type[ObjectDoesNotExist]] = ObjectDoesNotExist

    def __init_subclass__(cls, **kwargs: Any) -> None:
        super().__init_subclass__(**kwargs)
        # Per-model exception, like Django: User.DoesNotExist
        cls.DoesNotExist = type(f"{cls.__name__}.DoesNotExist", (ObjectDoesNotExist,), {})

    def save(self) -> Self:
        session = current_session()
        session.add(self)
        session.commit()
        session.refresh(self)
        return self

    def delete(self) -> None:
        session = current_session()
        session.delete(self)
        session.commit()


async def get_db() -> AsyncIterator[Session]:
    """Opens one session per request and makes it the one `Model.objects` uses.

    Async so the context variable it sets is visible to the rest of the request.
    """
    with SessionLocal() as db:
        bind_session(db)
        try:
            yield db
        finally:
            bind_session(None)
