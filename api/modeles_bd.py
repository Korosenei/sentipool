"""Tables de la base, reprises du diagramme de classes (classes.puml)."""
from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy import JSON, Boolean, DateTime, Float, ForeignKey, Index, Integer, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import Base


def _uuid() -> str:
    return str(uuid.uuid4())


def maintenant() -> datetime:
    return datetime.now(timezone.utc)


# Énumérations (stockées en texte pour rester lisibles en base)
ROLES = ("ANALYSTE", "ADMINISTRATEUR")
TYPES_OPERATION = ("CASH_IN", "CASH_OUT", "DEBIT", "PAYMENT", "TRANSFER")
METHODES_SEUIL = ("SOM", "DERNIER_SEUIL_CONNU", "SEUIL_FIXE")
STATUTS_ALERTE = ("OUVERTE", "A_INVESTIGUER", "CLOTUREE")
VERDICTS = ("FRAUDE_CONFIRMEE", "FAUX_POSITIF", "A_INVESTIGUER")


class Utilisateur(Base):
    __tablename__ = "utilisateur"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    nom: Mapped[str] = mapped_column(String(100))
    email: Mapped[str] = mapped_column(String(200), unique=True, index=True)
    mot_de_passe_hache: Mapped[str] = mapped_column(String(300))
    role: Mapped[str] = mapped_column(String(20))
    actif: Mapped[bool] = mapped_column(Boolean, default=True)
    cree_le: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=maintenant)


class CleApi(Base):
    __tablename__ = "cle_api"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    libelle: Mapped[str] = mapped_column(String(100))
    cle_hachee: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    cree_le: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=maintenant)


class VersionModele(Base):
    __tablename__ = "version_modele"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    numero: Mapped[str] = mapped_column(String(40), unique=True)
    active: Mapped[bool] = mapped_column(Boolean, default=False)
    cree_le: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=maintenant)
    alpha: Mapped[float] = mapped_column(Float)
    seuil_fixe: Mapped[float] = mapped_column(Float)
    parametres_if: Mapped[dict] = mapped_column(JSON)
    parametres_ae: Mapped[dict] = mapped_column(JSON)
    parametres_som: Mapped[dict] = mapped_column(JSON)
    chemin_artefacts: Mapped[str] = mapped_column(String(500))
    metriques_validation: Mapped[dict | None] = mapped_column(JSON, nullable=True)


class Lot(Base):
    __tablename__ = "lot"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    recu_le: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=maintenant, index=True)
    nb_transactions: Mapped[int] = mapped_column(Integer)
    seuil: Mapped[float] = mapped_column(Float)
    methode_seuil: Mapped[str] = mapped_column(String(25))
    poids_local: Mapped[float | None] = mapped_column(Float, nullable=True)
    nb_alertes: Mapped[int] = mapped_column(Integer, default=0)
    duree_traitement_ms: Mapped[float] = mapped_column(Float, default=0.0)
    cle_api_id: Mapped[str] = mapped_column(ForeignKey("cle_api.id"))
    version_id: Mapped[str] = mapped_column(ForeignKey("version_modele.id"))


class Transaction(Base):
    __tablename__ = "transactions"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    id_externe: Mapped[str | None] = mapped_column(String(100), nullable=True, index=True)
    step: Mapped[int] = mapped_column(Integer)
    type: Mapped[str] = mapped_column(String(10), index=True)
    montant: Mapped[float] = mapped_column(Numeric(18, 2))
    compte_origine: Mapped[str] = mapped_column(String(50), index=True)
    ancien_solde_origine: Mapped[float] = mapped_column(Numeric(18, 2))
    nouveau_solde_origine: Mapped[float] = mapped_column(Numeric(18, 2))
    compte_destination: Mapped[str] = mapped_column(String(50), index=True)
    ancien_solde_destination: Mapped[float] = mapped_column(Numeric(18, 2))
    nouveau_solde_destination: Mapped[float] = mapped_column(Numeric(18, 2))
    recue_le: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=maintenant, index=True)
    lot_id: Mapped[str | None] = mapped_column(ForeignKey("lot.id"), nullable=True)
    cle_api_id: Mapped[str] = mapped_column(ForeignKey("cle_api.id"))

    resultat: Mapped["ResultatScoring"] = relationship(back_populates="transaction", uselist=False)


class ResultatScoring(Base):
    __tablename__ = "resultat_scoring"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    transaction_id: Mapped[str] = mapped_column(ForeignKey("transactions.id", ondelete="CASCADE"), unique=True)
    version_id: Mapped[str] = mapped_column(ForeignKey("version_modele.id"))
    score_if: Mapped[float] = mapped_column(Float)
    score_ae: Mapped[float] = mapped_column(Float)
    score_hybride: Mapped[float] = mapped_column(Float, index=True)
    seuil_applique: Mapped[float] = mapped_column(Float)
    est_anomalie: Mapped[bool] = mapped_column(Boolean, index=True)
    duree_traitement_ms: Mapped[float] = mapped_column(Float)
    calcule_le: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=maintenant)

    transaction: Mapped[Transaction] = relationship(back_populates="resultat")
    alerte: Mapped["Alerte | None"] = relationship(back_populates="resultat", uselist=False)


class Alerte(Base):
    __tablename__ = "alerte"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    resultat_id: Mapped[str] = mapped_column(ForeignKey("resultat_scoring.id", ondelete="CASCADE"), unique=True)
    statut: Mapped[str] = mapped_column(String(15), default="OUVERTE", index=True)
    creee_le: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=maintenant, index=True)
    cloturee_le: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    resultat: Mapped[ResultatScoring] = relationship(back_populates="alerte")
    qualifications: Mapped[list["Qualification"]] = relationship(
        back_populates="alerte", order_by="Qualification.qualifiee_le")


class Qualification(Base):
    __tablename__ = "qualification"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    alerte_id: Mapped[str] = mapped_column(ForeignKey("alerte.id", ondelete="CASCADE"), index=True)
    utilisateur_id: Mapped[str] = mapped_column(ForeignKey("utilisateur.id"))
    verdict: Mapped[str] = mapped_column(String(20))
    commentaire: Mapped[str | None] = mapped_column(Text, nullable=True)
    qualifiee_le: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=maintenant)

    alerte: Mapped[Alerte] = relationship(back_populates="qualifications")
    auteur: Mapped[Utilisateur] = relationship()


Index("ix_alerte_statut_date", Alerte.statut, Alerte.creee_le)
