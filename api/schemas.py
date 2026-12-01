"""Formats d'entrée et de sortie de l'API (validation automatique par Pydantic)."""
from __future__ import annotations

from datetime import datetime
from typing import Literal

from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

TypeOperation = Literal["CASH_IN", "CASH_OUT", "DEBIT", "PAYMENT", "TRANSFER"]
Verdict = Literal["FRAUDE_CONFIRMEE", "FAUX_POSITIF", "A_INVESTIGUER"]
StatutAlerte = Literal["OUVERTE", "A_INVESTIGUER", "CLOTUREE"]
Role = Literal["ANALYSTE", "ADMINISTRATEUR"]
# Adresse e-mail simple : accepte aussi les domaines internes comme « sentipool.local »
Email = Annotated[str, StringConstraints(strip_whitespace=True, to_lower=True, max_length=200,
                                         pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")]


# ------------------------------------------------------------------- scoring
class TransactionEntree(BaseModel):
    """Une transaction au format PaySim (sans isFraud ni isFlaggedFraud)."""
    model_config = ConfigDict(json_schema_extra={"example": {
        "id_externe": "TX-000001", "step": 400, "type": "TRANSFER", "amount": 181000.0,
        "nameOrig": "C1305486145", "oldbalanceOrg": 181000.0, "newbalanceOrig": 0.0,
        "nameDest": "C553264065", "oldbalanceDest": 0.0, "newbalanceDest": 0.0}})

    id_externe: str | None = Field(default=None, max_length=100)
    step: int = Field(ge=1)
    type: TypeOperation
    amount: float = Field(ge=0)
    nameOrig: str = Field(min_length=1, max_length=50)
    oldbalanceOrg: float = Field(ge=0)
    newbalanceOrig: float = Field(ge=0)
    nameDest: str = Field(min_length=1, max_length=50)
    oldbalanceDest: float = Field(ge=0)
    newbalanceDest: float = Field(ge=0)


class LotEntree(BaseModel):
    transactions: list[TransactionEntree] = Field(min_length=1)


class ResultatTransaction(BaseModel):
    id: str
    id_externe: str | None
    score: float
    est_anomalie: bool
    alerte_id: str | None


class ReponseScore(ResultatTransaction):
    seuil: float
    methode_seuil: str
    duree_ms: float


class ReponseLot(BaseModel):
    id_lot: str
    nb_transactions: int
    nb_alertes: int
    seuil: float
    methode_seuil: str
    poids_local: float | None
    duree_ms: float
    resultats: list[ResultatTransaction]


# ------------------------------------------------------------ authentification
class Connexion(BaseModel):
    email: Email
    mot_de_passe: str


class Jeton(BaseModel):
    jeton: str
    type: str = "bearer"
    role: Role
    nom: str


# -------------------------------------------------------------------- alertes
class AlerteResume(BaseModel):
    id: str
    statut: StatutAlerte
    creee_le: datetime
    score: float
    seuil: float
    type: TypeOperation
    montant: float
    step: int
    id_externe: str | None
    compte_origine: str
    compte_destination: str


class PageAlertes(BaseModel):
    total: int
    page: int
    taille: int
    alertes: list[AlerteResume]


class QualificationSortie(BaseModel):
    id: str
    verdict: Verdict
    commentaire: str | None
    qualifiee_le: datetime
    auteur: str


class TransactionDetail(BaseModel):
    id: str
    id_externe: str | None
    step: int
    type: TypeOperation
    montant: float
    compte_origine: str
    ancien_solde_origine: float
    nouveau_solde_origine: float
    compte_destination: str
    ancien_solde_destination: float
    nouveau_solde_destination: float
    recue_le: datetime
    lot_id: str | None


class AlerteDetail(BaseModel):
    id: str
    statut: StatutAlerte
    creee_le: datetime
    cloturee_le: datetime | None
    score_if: float
    score_ae: float
    score_hybride: float
    seuil: float
    version_modele: str
    transaction: TransactionDetail
    qualifications: list[QualificationSortie]
    historique_compte: list["TransactionHistorique"] = []


class TransactionHistorique(BaseModel):
    id_externe: str | None
    step: int
    type: str
    montant: float
    compte_destination: str
    score: float
    alerte_id: str | None


class QualificationEntree(BaseModel):
    verdict: Verdict
    commentaire: str | None = Field(default=None, max_length=2000)


# ------------------------------------------------------------ administration
class UtilisateurEntree(BaseModel):
    nom: str = Field(min_length=1, max_length=100)
    email: Email
    mot_de_passe: str = Field(min_length=8)
    role: Role


class UtilisateurSortie(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    nom: str
    email: str
    role: Role
    actif: bool
    cree_le: datetime


class UtilisateurModification(BaseModel):
    actif: bool | None = None
    role: Role | None = None


class CleApiEntree(BaseModel):
    libelle: str = Field(min_length=1, max_length=100)


class CleApiSortie(BaseModel):
    id: str
    libelle: str
    active: bool
    cree_le: datetime
    cle: str | None = None       # renvoyée une seule fois, à la création


class VersionSortie(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    numero: str
    active: bool
    cree_le: datetime
    alpha: float
    seuil_fixe: float
    parametres_if: dict
    parametres_ae: dict
    parametres_som: dict
    metriques_validation: dict | None


class Statistiques(BaseModel):
    nb_transactions: int
    nb_alertes: int
    nb_alertes_ouvertes: int
    nb_lots: int
    duree_moyenne_unitaire_ms: float | None
    duree_moyenne_lot_ms: float | None
    duree_moyenne_par_transaction_lot_ms: float | None
    dernier_seuil: float | None
    alertes_par_statut: dict[str, int]
    qualifications_par_verdict: dict[str, int]


class LotResume(BaseModel):
    id: str
    recu_le: datetime
    nb_transactions: int
    nb_alertes: int
    seuil: float
    methode_seuil: str
    duree_traitement_ms: float


class ActiviteRecente(BaseModel):
    alerte_id: str
    verdict: str
    auteur: str
    quand: datetime
    type: str
    montant: float
    id_externe: str | None


class TableauDeBord(BaseModel):
    nb_transactions: int
    nb_alertes: int
    nb_lots: int
    dernier_seuil: float | None
    alertes_par_statut: dict[str, int]
    alertes_par_type: dict[str, int]
    lots: list[LotResume]        # du plus ancien au plus récent
    montant_alertes_ouvertes: float
    duree_moyenne_unitaire_ms: float | None
    duree_moyenne_lot_ms: float | None
    activite_recente: list[ActiviteRecente]
