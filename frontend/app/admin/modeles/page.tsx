"use client";

import { useState } from "react";
import clsx from "clsx";
import { dateComplete, entier, score, type Version } from "@/lib/api";
import { useApi } from "@/lib/donnees";
import { useAcces } from "@/lib/session";
import { Badge } from "@/composants/Badge";
import { faChevronDown, faChevronUp } from "@fortawesome/free-solid-svg-icons";
import { Bouton, EnTetePage, Erreur, Squelette, Vide } from "@/composants/ui";

type Ligne = Record<string, string | number>;
type Colonne = { cle: string; libelle: string; format?: (v: number) => string; inverse?: boolean };
const f4 = (v: number) => v.toFixed(4);

const DETECTEURS: Colonne[] = [
  { cle: "precision", libelle: "Précision" }, { cle: "rappel", libelle: "Rappel" }, { cle: "f1", libelle: "F1" },
  { cle: "auc_roc", libelle: "AUC ROC" }, { cle: "auc_pr", libelle: "AUC PR" },
  { cle: "far_rappel_90", libelle: "Fausses alertes à 90 % de rappel", inverse: true },
];
const SEUILS: Colonne[] = [
  { cle: "precision", libelle: "Précision" }, { cle: "rappel", libelle: "Rappel" }, { cle: "f1", libelle: "F1" }, { cle: "mcc", libelle: "MCC" },
  { cle: "alertes_par_lot", libelle: "Alertes par lot", format: (v) => v.toFixed(1) },
  { cle: "cout_pondere", libelle: "Coût pondéré", format: (v) => entier(Math.round(v)), inverse: true },
  { cle: "stabilite_seuil", libelle: "Stabilité" },
];

function valeur(v: unknown): string {
  if (typeof v === "number") return Number.isInteger(v) ? entier(v) : Math.abs(v) < 1e-3 ? v.toExponential(2) : String(Number(v.toFixed(4)));
  if (Array.isArray(v)) return v.map(valeur).join(", ");
  if (typeof v === "boolean") return v ? "oui" : "non";
  return String(v);
}

/** Noms lisibles des paramètres enregistrés avec chaque version (clés produites par le module ml). */
const LIBELLES_PARAMETRES: Record<string, string> = {
  n_arbres: "Nombre d'arbres",
  taille_echantillon: "Échantillon par arbre",
  d: "Variables en entrée",
  couches: "Couches cachées (neurones)",
  latent: "Dimension latente",
  epoques: "Époques d'entraînement",
  taille_lot: "Taille de mini-lot",
  taux_apprentissage: "Taux d'apprentissage",
  patience: "Patience (arrêt anticipé)",
  k: "Coefficient k",
  robuste: "Variante robuste (médiane, MAD)",
  part_normale: "Part jugée normale dans le lot",
  cote: "Côté de la carte (unités)",
  iterations: "Itérations de la carte",
  taille_apprentissage: "Échantillon d'apprentissage de la carte",
  taille_lot_steps: "Durée d'un lot (pas horaires)",
  taille_min_lot: "Taille minimale d'un lot",
  reference: "Profil normal de référence",
  n0: "Taille de lot à poids égal (n0)",
};

function Parametres({ titre, valeurs }: { titre: string; valeurs: Record<string, unknown> }) {
  return (
    <div>
      <h3 className="mb-2 text-xs font-medium text-zinc-500">{titre}</h3>
      <dl className="divide-y divide-zinc-100 rounded-md border border-zinc-200">
        {Object.entries(valeurs).map(([k, v]) => (
          <div key={k} className="flex items-baseline justify-between gap-4 px-3 py-2 text-[13px]">
            <dt className="text-zinc-600" title={k}>{LIBELLES_PARAMETRES[k] ?? k.replaceAll("_", " ")}</dt>
            <dd className="chiffres text-right font-mono text-[12.5px] text-zinc-900">{valeur(v)}</dd>
          </div>
        ))}
      </dl>
    </div>
  );
}

function Comparaison({ lignes, cleNom, colonnes, intitule }: { lignes: Ligne[]; cleNom: string; colonnes: Colonne[]; intitule: string }) {
  const meilleurs = Object.fromEntries(colonnes.map((c) => {
    const vals = lignes.map((l) => Number(l[c.cle]));
    return [c.cle, c.inverse ? Math.min(...vals) : Math.max(...vals)];
  }));
  const meilleureLigne = lignes.reduce((a, b) => (Number(b.f1) > Number(a.f1) ? b : a));
  return (
    <div className="overflow-x-auto">
      <table className="w-full text-[13px]">
        <thead className="border-y border-zinc-200 bg-zinc-50/70">
          <tr>
            <th className="h-9 px-4 text-left text-[11.5px] font-medium text-zinc-500">{intitule}</th>
            {colonnes.map((c) => <th key={c.cle} className="h-9 px-3 text-right text-[11.5px] font-medium whitespace-nowrap text-zinc-500">{c.libelle}</th>)}
          </tr>
        </thead>
        <tbody className="divide-y divide-zinc-100">
          {lignes.map((l, i) => (
            <tr key={i} className={clsx(l === meilleureLigne && "bg-accent-50/60")}>
              <td className="px-4 py-2.5 font-medium whitespace-nowrap">
                {String(l[cleNom])}
                {l === meilleureLigne && <Badge ton="vert" className="ml-2">F1 le plus élevé</Badge>}
              </td>
              {colonnes.map((c) => {
                const v = Number(l[c.cle]);
                return <td key={c.cle} className={clsx("chiffres px-3 py-2.5 text-right font-mono text-[12.5px]", v === meilleurs[c.cle] ? "font-semibold text-zinc-900" : "text-zinc-600")}>{(c.format ?? f4)(v)}</td>;
              })}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function CarteVersion({ v }: { v: Version }) {
  const [onglet, setOnglet] = useState<"config" | "detecteurs" | "seuils">("config");
  // Les versions archivées sont repliées : seule la version en production est détaillée d'emblée.
  const [ouverte, setOuverte] = useState(v.active);
  const m = v.metriques_validation as { H1_test?: Ligne[]; H2_test?: Ligne[] } | null;
  const k = (v.parametres_som as { k?: number }).k;
  const onglets = [
    { id: "config" as const, libelle: "Configuration" },
    ...(m?.H1_test ? [{ id: "detecteurs" as const, libelle: "Comparaison des détecteurs" }] : []),
    ...(m?.H2_test ? [{ id: "seuils" as const, libelle: "Stratégies de seuil" }] : []),
  ];
  return (
    <section className="overflow-hidden rounded-lg border border-zinc-200 bg-white shadow-xs">
      <header className="flex flex-wrap items-center justify-between gap-3 px-4 pt-4">
        <div className="flex items-center gap-2.5">
          <h2 className="font-mono text-[14px] font-semibold">{v.numero}</h2>
          {v.active ? <Badge ton="vert">En production</Badge> : <Badge>Archivée</Badge>}
        </div>
        <div className="flex items-center gap-3">
          <p className="text-xs text-zinc-500">Déployée le {dateComplete(v.cree_le)}</p>
          {!v.active && (
            <Bouton taille="petit" variante="fantome" icone={ouverte ? faChevronUp : faChevronDown}
              onClick={() => setOuverte(!ouverte)} aria-expanded={ouverte}>{ouverte ? "Masquer" : "Détails"}</Bouton>
          )}
        </div>
      </header>
      {!ouverte && <div className="h-4" />}
      {ouverte && (<>
      <dl className="mx-4 mt-4 grid grid-cols-2 gap-px overflow-hidden rounded-md border border-zinc-200 bg-zinc-200 md:grid-cols-4">
        {[["Poids Isolation Forest", v.alpha.toFixed(2)], ["Poids autoencodeur", (1 - v.alpha).toFixed(2)],
          ["Seuil de référence", score(v.seuil_fixe)], ["Coefficient k du seuil adaptatif", k != null ? String(k) : "n/d"]].map(([l, x]) => (
          <div key={l} className="bg-white px-3 py-2.5"><dt className="text-[11.5px] text-zinc-500">{l}</dt><dd className="chiffres mt-0.5 font-mono text-[14px] font-semibold">{x}</dd></div>
        ))}
      </dl>
      <nav className="mt-4 flex gap-5 overflow-x-auto border-b border-zinc-200 px-4">
        {onglets.map((o) => (
          <button key={o.id} onClick={() => setOnglet(o.id)}
            className={clsx("-mb-px shrink-0 border-b-2 pb-2.5 text-[13px] whitespace-nowrap transition-colors", onglet === o.id ? "border-zinc-900 font-medium text-zinc-900" : "border-transparent text-zinc-500 hover:text-zinc-800")}>
            {o.libelle}
          </button>
        ))}
      </nav>
      {onglet === "config" && (
        <div className="grid gap-5 p-4 lg:grid-cols-3">
          <Parametres titre="Isolation Forest" valeurs={v.parametres_if} />
          <Parametres titre="Autoencodeur" valeurs={v.parametres_ae} />
          <Parametres titre="Seuil adaptatif (carte SOM)" valeurs={v.parametres_som} />
        </div>
      )}
      {onglet === "detecteurs" && m?.H1_test && (
        <div className="pb-2">
          <p className="px-4 py-3 text-xs text-zinc-500">Mesuré sur la période de test, jamais utilisée pour le réglage.</p>
          <Comparaison lignes={m.H1_test} cleNom="modele" colonnes={DETECTEURS} intitule="Détecteur" />
        </div>
      )}
      {onglet === "seuils" && m?.H2_test && (
        <div className="pb-2">
          <p className="px-4 py-3 text-xs text-zinc-500">Lots de 24 heures sur la période de test. Coût : 50 par fraude manquée, 1 par fausse alerte.</p>
          <Comparaison lignes={m.H2_test} cleNom="strategie" colonnes={SEUILS} intitule="Stratégie" />
        </div>
      )}
      </>)}
    </section>
  );
}

export default function Modeles() {
  const session = useAcces(["ADMINISTRATEUR"]);
  const { data, error } = useApi<Version[]>(session ? "/models" : null);
  if (!session) return null;
  return (
    <div className="animate-entree">
      <EnTetePage titre="Modèles" description="Versions déployées, configuration et performances mesurées hors ligne." />
      {error && <Erreur message={error.message} />}
      {!data ? <Squelette className="h-80 rounded-lg" /> : data.length === 0 ? <Vide titre="Aucune version enregistrée" /> :
        <div className="space-y-5">{data.map((v) => <CarteVersion key={v.id} v={v} />)}</div>}
    </div>
  );
}
