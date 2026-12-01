"""Connexion à la base de données (SQLAlchemy)."""
from __future__ import annotations

from collections.abc import Iterator

from fastapi import Request
from sqlalchemy import create_engine, event
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker


class Base(DeclarativeBase):
    pass


def creer_fabrique_sessions(url: str) -> sessionmaker:
    options = {"check_same_thread": False, "timeout": 30} if url.startswith("sqlite") else {}
    moteur = create_engine(url, connect_args=options, pool_pre_ping=True)
    if url.startswith("sqlite"):
        @event.listens_for(moteur, "connect")
        def _pragmas(connexion, _):
            cur = connexion.cursor()
            cur.execute("PRAGMA foreign_keys=ON")
            cur.execute("PRAGMA journal_mode=WAL")
            cur.close()
    return sessionmaker(bind=moteur, autoflush=False, expire_on_commit=False)


def obtenir_session(request: Request) -> Iterator[Session]:
    """Dépendance FastAPI : une session par requête."""
    session = request.app.state.fabrique_sessions()
    try:
        yield session
    finally:
        session.close()
