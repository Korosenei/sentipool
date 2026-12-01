// Accès à l'API SentiPool (FastAPI). Le jeton JWT est conservé dans le navigateur.

export const URL_API = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

export type Role = "ANALYSTE" | "ADMINISTRATEUR";
export type Statut = "OUVERTE" | "A_INVESTIGUER" | "CLOTUREE";
export type Verdict = "FRAUDE_CONFIRMEE" | "FAUX_POSITIF" | "A_INVESTIGUER";
export type TypeOperation = "CASH_IN" | "CASH_OUT" | "DEBIT" | "PAYMENT" | "TRANSFER";

export interface Session { jeton: string; role: Role; nom: string }

export interface AlerteResume {
  id: string; statut: Statut; creee_le: string; score: number; seuil: number;
  type: TypeOperation; montant: number; step: number; id_externe: string | null;
  compte_origine: string; compte_destination: string;
}
export interface PageAlertes { total: number; page: number; taille: number; alertes: AlerteResume[] }

export interface Qualification {
  id: string; verdict: Verdict; commentaire: string | null; qualifiee_le: string; auteur: string;
}
export interface TransactionHistorique {
  id_externe: string | null; step: number; type: TypeOperation; montant: number;
  compte_destination: string; score: number; alerte_id: string | null;
}
export interface AlerteDetail {
  id: string; statut: Statut; creee_le: string; cloturee_le: string | null;
  score_if: number; score_ae: number; score_hybride: number; seuil: number; version_modele: string;
  transaction: {
    id: string; id_externe: string | null; step: number; type: TypeOperation; montant: number;
    compte_origine: string; ancien_solde_origine: number; nouveau_solde_origine: number;
    compte_destination: string; ancien_solde_destination: number; nouveau_solde_destination: number;
    recue_le: string; lot_id: string | null;
  };
  qualifications: Qualification[];
  historique_compte: TransactionHistorique[];
}
export interface Version {
  id: string; numero: string; active: boolean; cree_le: string; alpha: number; seuil_fixe: number;
  parametres_if: Record<string, unknown>; parametres_ae: Record<string, unknown>;
  parametres_som: Record<string, unknown>; metriques_validation: Record<string, unknown> | null;
}
export interface Statistiques {
  nb_transactions: number; nb_alertes: number; nb_alertes_ouvertes: number; nb_lots: number;
  duree_moyenne_unitaire_ms: number | null; duree_moyenne_lot_ms: number | null;
  duree_moyenne_par_transaction_lot_ms: number | null; dernier_seuil: number | null;
  alertes_par_statut: Record<string, number>; qualifications_par_verdict: Record<string, number>;
}
export interface LotResume {
  id: string; recu_le: string; nb_transactions: number; nb_alertes: number; seuil: number;
  methode_seuil: string; duree_traitement_ms: number;
}
export interface ActiviteRecente {
  alerte_id: string; verdict: Verdict; auteur: string; quand: string; type: TypeOperation;
  montant: number; id_externe: string | null;
}
export interface TableauDeBord {
  nb_transactions: number; nb_alertes: number; nb_lots: number; dernier_seuil: number | null;
  alertes_par_statut: Record<string, number>; alertes_par_type: Record<string, number>; lots: LotResume[];
  montant_alertes_ouvertes: number; duree_moyenne_unitaire_ms: number | null; duree_moyenne_lot_ms: number | null;
  activite_recente: ActiviteRecente[];
}
export interface Utilisateur { id: string; nom: string; email: string; role: Role; actif: boolean; cree_le: string }
export interface CleApi { id: string; libelle: string; active: boolean; cree_le: string; cle?: string | null }

const CLE_SESSION = "sentipool_session";

export function lireSession(): Session | null {
  if (typeof window === "undefined") return null;
  try {
    const brut = window.localStorage.getItem(CLE_SESSION);
    return brut ? (JSON.parse(brut) as Session) : null;
  } catch {
    return null;
  }
}

export function ecrireSession(s: Session | null): void {
  try {
    if (s) window.localStorage.setItem(CLE_SESSION, JSON.stringify(s));
    else window.localStorage.removeItem(CLE_SESSION);
  } catch {
    /* navigateur sans stockage : la session reste en mémoire */
  }
}

export class ErreurApi extends Error {
  constructor(public statut: number, message: string) { super(message); }
}

export async function appel<T>(chemin: string, options: RequestInit = {}): Promise<T> {
  const session = lireSession();
  const entetes: Record<string, string> = { "Content-Type": "application/json" };
  if (session) entetes.Authorization = `Bearer ${session.jeton}`;
  let reponse: Response;
  try {
    reponse = await fetch(`${URL_API}${chemin}`, { ...options, headers: { ...entetes, ...(options.headers ?? {}) } });
  } catch {
    throw new ErreurApi(0, `Impossible de joindre l'API (${URL_API}).`);
  }
  if (reponse.status === 401 && session) {
    ecrireSession(null);
    if (typeof window !== "undefined") window.location.href = "/connexion";
  }
  if (!reponse.ok) {
    let message = `Erreur ${reponse.status}`;
    try {
      const corps = await reponse.json();
      if (typeof corps.detail === "string") message = corps.detail;
      else if (Array.isArray(corps.detail) && corps.detail[0]?.msg) message = `Donnée invalide : ${corps.detail[0].msg}`;
    } catch { /* corps non JSON */ }
    throw new ErreurApi(reponse.status, message);
  }
  if (reponse.status === 204) return undefined as T;
  return (await reponse.json()) as T;
}

// ---------------------------------------------------------------- libellés
export const LIBELLES_STATUT: Record<Statut, string> = {
  OUVERTE: "Ouverte", A_INVESTIGUER: "En cours", CLOTUREE: "Clôturée",
};
export const LIBELLES_VERDICT: Record<Verdict, string> = {
  FRAUDE_CONFIRMEE: "Fraude confirmée", FAUX_POSITIF: "Faux positif", A_INVESTIGUER: "Mise en investigation",
};
export const LIBELLES_TYPE: Record<TypeOperation, string> = {
  CASH_IN: "Dépôt", CASH_OUT: "Retrait", DEBIT: "Débit", PAYMENT: "Paiement", TRANSFER: "Virement",
};
export const TYPES: TypeOperation[] = ["TRANSFER", "CASH_OUT", "PAYMENT", "CASH_IN", "DEBIT"];

// ------------------------------------------------------------- mise en forme
// Le franc CFA n'a pas de subdivision en usage : montants arrondis à l'unité.
const fmtMontant = new Intl.NumberFormat("fr-FR", { maximumFractionDigits: 0 });
const fmtCompact = new Intl.NumberFormat("fr-FR", { notation: "compact", maximumFractionDigits: 1 });
export const DEVISE = "FCFA";
export const montant = (v: number) => `${fmtMontant.format(v)} ${DEVISE}`;
export const compact = (v: number) => fmtCompact.format(v);
export const montantCompact = (v: number) => `${fmtCompact.format(v)} ${DEVISE}`;
export const entier = (v: number) => v.toLocaleString("fr-FR");
export const score = (v: number) => v.toFixed(6);
export const ms = (v: number | null | undefined) =>
  v == null ? "n/d" : v >= 1000 ? `${(v / 1000).toLocaleString("fr-FR", { maximumFractionDigits: 2 })} s` : `${Math.round(v)} ms`;
export const dateHeure = (v: string) =>
  new Intl.DateTimeFormat("fr-FR", { day: "2-digit", month: "short", hour: "2-digit", minute: "2-digit" }).format(new Date(v));
export const dateComplete = (v: string) =>
  new Intl.DateTimeFormat("fr-FR", { dateStyle: "medium", timeStyle: "medium" }).format(new Date(v));

export function ilYA(v: string | Date, maintenant = Date.now()): string {
  const s = Math.max(0, Math.round((maintenant - new Date(v).getTime()) / 1000));
  if (s < 45) return "à l'instant";
  if (s < 3600) return `il y a ${Math.round(s / 60)} min`;
  if (s < 86400) return `il y a ${Math.round(s / 3600)} h`;
  return dateHeure(typeof v === "string" ? v : v.toISOString());
}

/** Surprise t = −ln(1 − s) : étire la zone des scores proches de 1, où se jouent les décisions. */
export const surprise = (s: number) => -Math.log(Math.max(1 - s, 1e-12));
