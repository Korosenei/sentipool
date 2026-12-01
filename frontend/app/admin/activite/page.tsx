"use client";

import { entier, ms, score, type Statistiques, type TableauDeBord } from "@/lib/api";
import { useApi } from "@/lib/donnees";
import { useAcces } from "@/lib/session";
import { CLE_TDB } from "@/composants/Cadre";
import { BarreEtats, GraphiqueLots } from "@/composants/Graphiques";
import { Carte, EnTetePage, Erreur, Squelette, Vide } from "@/composants/ui";

function Bande({ elements }: { elements: [string, React.ReactNode | undefined, string?][] }) {
  return (
    <div className="grid grid-cols-2 gap-px overflow-hidden rounded-lg border border-zinc-200 bg-zinc-200 shadow-xs md:grid-cols-4">
      {elements.map(([libelle, valeur, detail]) => (
        <div key={libelle} className="bg-white px-4 py-3.5">
          <p className="text-xs text-zinc-500">{libelle}</p>
          {valeur === undefined ? <Squelette className="mt-1.5 h-6 w-20" /> :
            <p className="chiffres mt-1 text-[22px] font-semibold tracking-tight">{valeur}</p>}
          {detail && <p className="mt-0.5 text-xs text-zinc-500">{detail}</p>}
        </div>
      ))}
    </div>
  );
}

export default function Activite() {
  const session = useAcces(["ADMINISTRATEUR"]);
  const { data: s, error } = useApi<Statistiques>(session ? "/stats" : null, { refreshInterval: 10000 });
  const { data: tdb } = useApi<TableauDeBord>(session ? CLE_TDB : null, { refreshInterval: 10000 });
  if (!session) return null;
  const v = s?.qualifications_par_verdict ?? {};
  const st = s?.alertes_par_statut ?? {};

  return (
    <div className="animate-entree space-y-5">
      <EnTetePage titre="Activité" description="Volumes traités et temps de réponse mesurés par l'API." />
      {error && <Erreur message={error.message} />}
      <Bande elements={[
        ["Transactions analysées", s && entier(s.nb_transactions)],
        ["Lots traités", s && entier(s.nb_lots)],
        ["Alertes levées", s && entier(s.nb_alertes)],
        ["Alertes non clôturées", s && entier(s.nb_alertes_ouvertes)],
      ]} />
      <Bande elements={[
        ["Transaction unitaire", s && ms(s.duree_moyenne_unitaire_ms), "temps moyen de réponse"],
        ["Lot complet", s && ms(s.duree_moyenne_lot_ms), "temps moyen par lot"],
        ["Temps par transaction en lot", s && (s.duree_moyenne_par_transaction_lot_ms == null ? "n/d" : `${s.duree_moyenne_par_transaction_lot_ms.toLocaleString("fr-FR", { maximumFractionDigits: 2 })} ms`)],
        ["Seuil en vigueur", s && (s.dernier_seuil == null ? "n/d" : <span className="font-mono text-[18px]">{score(s.dernier_seuil)}</span>)],
      ]} />
      <div className="grid gap-5 xl:grid-cols-[1fr_340px]">
        <Carte titre="Durée de traitement par lot" description="Les 30 derniers lots reçus, en millisecondes.">
          {!tdb ? <Squelette className="h-60" /> : tdb.lots.length === 0 ? <Vide titre="Aucun lot reçu" className="h-60" /> : <GraphiqueLots lots={tdb.lots} mesure="duree" />}
        </Carte>
        <div className="flex flex-col gap-5">
          <Carte titre="Décisions des analystes">
            {!s ? <Squelette className="h-16" /> : <BarreEtats elements={[
              { libelle: "Fraudes", valeur: v.FRAUDE_CONFIRMEE ?? 0, couleur: "#dc2626" },
              { libelle: "Faux positifs", valeur: v.FAUX_POSITIF ?? 0, couleur: "#10b981" },
              { libelle: "Investigations", valeur: v.A_INVESTIGUER ?? 0, couleur: "#f59e0b" },
            ]} />}
            {s && (v.FRAUDE_CONFIRMEE || v.FAUX_POSITIF) ? (
              <p className="mt-3 border-t border-zinc-100 pt-3 text-xs text-zinc-500">
                Précision observée sur les alertes tranchées : <span className="chiffres font-medium text-zinc-800">
                  {(((v.FRAUDE_CONFIRMEE ?? 0) / ((v.FRAUDE_CONFIRMEE ?? 0) + (v.FAUX_POSITIF ?? 0))) * 100).toLocaleString("fr-FR", { maximumFractionDigits: 1 })} %</span>
              </p>
            ) : null}
          </Carte>
          <Carte titre="Alertes par état">
            {!s ? <Squelette className="h-16" /> : <BarreEtats elements={[
              { libelle: "Ouvertes", valeur: st.OUVERTE ?? 0, couleur: "#dc2626" },
              { libelle: "En cours", valeur: st.A_INVESTIGUER ?? 0, couleur: "#f59e0b" },
              { libelle: "Clôturées", valeur: st.CLOTUREE ?? 0, couleur: "#a1a1aa" },
            ]} />}
          </Carte>
        </div>
      </div>
    </div>
  );
}
