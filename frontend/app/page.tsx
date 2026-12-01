"use client";

import Link from "next/link";
import clsx from "clsx";
import { useEffect, useState } from "react";
import { faArrowRight, faInbox, faRotateRight } from "@fortawesome/free-solid-svg-icons";
import { entier, ilYA, montant, montantCompact, ms, type PageAlertes, type TableauDeBord } from "@/lib/api";
import { useApi } from "@/lib/donnees";
import { useAcces } from "@/lib/session";
import { CLE_TDB } from "@/composants/Cadre";
import { BadgeVerdict } from "@/composants/Badge";
import { BarreEtats, GraphiqueLots, RepartitionTypes, type Mesure } from "@/composants/Graphiques";
import TableauAlertes from "@/composants/TableauAlertes";
import PanneauAlerte from "@/composants/PanneauAlerte";
import Icone from "@/composants/Icone";
import { Carte, EnTetePage, Erreur, Segments, Squelette, Vide } from "@/composants/ui";

function Indicateur({ libelle, valeur, detail, className }: { libelle: string; valeur?: React.ReactNode; detail?: React.ReactNode; className?: string }) {
  return (
    <div className={clsx("min-w-0 bg-white px-4 py-3.5", className)}>
      <p className="text-xs text-zinc-500">{libelle}</p>
      {valeur === undefined ? <Squelette className="mt-1.5 h-6 w-20" /> :
        <p className="chiffres mt-1 truncate text-[19px] font-semibold sm:text-[22px] tracking-tight text-zinc-900">{valeur}</p>}
      {detail && <p className="chiffres mt-0.5 truncate text-xs text-zinc-500">{detail}</p>}
    </div>
  );
}

function useHorloge(pas = 5000) {
  const [t, setT] = useState(() => Date.now());
  useEffect(() => { const i = setInterval(() => setT(Date.now()), pas); return () => clearInterval(i); }, [pas]);
  return t;
}

export default function VueEnsemble() {
  const session = useAcces();
  const { data: tdb, error, mutate, isValidating } = useApi<TableauDeBord>(session ? CLE_TDB : null, { refreshInterval: 10000 });
  const { data: file, mutate: mutateFile } = useApi<PageAlertes>(session ? "/alerts?statut=OUVERTE&taille=8" : null, { refreshInterval: 10000 });
  const [mesure, setMesure] = useState<Mesure>("alertes");
  const [ouverte, setOuverte] = useState<string | null>(null);
  const [majLe, setMajLe] = useState<number | null>(null);
  const maintenant = useHorloge();
  useEffect(() => { if (tdb) setMajLe(Date.now()); }, [tdb]);

  if (!session) return null;
  const st = tdb?.alertes_par_statut ?? {};
  const aTraiter = (st.OUVERTE ?? 0) + (st.A_INVESTIGUER ?? 0);
  const taux = tdb && tdb.nb_transactions ? (tdb.nb_alertes / tdb.nb_transactions) * 100 : 0;

  const dernierLot = tdb?.lots.at(-1);

  return (
    <div className="animate-entree">
      <EnTetePage
        titre="Vue d'ensemble"
        description={!tdb ? "Chargement…" : dernierLot ? `Dernier lot reçu : ${ilYA(dernierLot.recu_le, maintenant)}` : "Aucun lot reçu pour le moment."}
        actions={
          <button onClick={() => { mutate(); mutateFile(); }} className="flex items-center gap-2 rounded-md px-2 py-1 text-xs text-zinc-500 hover:bg-zinc-100 hover:text-zinc-800">
            <Icone icone={faRotateRight} spin={isValidating} className="text-[11px]" />
            {majLe ? `Actualisé ${ilYA(new Date(majLe), maintenant)}` : "Chargement"}
          </button>
        }
      />
      {error && !tdb && <Erreur message={error.message} />}

      {/* Bordures par l'écart de 1 px : elles restent justes quel que soit le nombre de colonnes. */}
      <div className="mb-5 grid grid-cols-2 gap-px overflow-hidden rounded-lg border border-zinc-200 bg-zinc-200 shadow-xs lg:grid-cols-5">
        <Indicateur libelle="Alertes à traiter" valeur={tdb && entier(aTraiter)} detail={tdb && `dont ${entier(st.A_INVESTIGUER ?? 0)} en investigation`} className="col-span-2 lg:col-span-1" />
        <Indicateur libelle="Montant en attente de revue" valeur={tdb && montantCompact(tdb.montant_alertes_ouvertes)} detail={tdb && montant(tdb.montant_alertes_ouvertes)} />
        <Indicateur libelle="Transactions analysées" valeur={tdb && entier(tdb.nb_transactions)} detail={tdb && `${entier(tdb.nb_lots)} lots reçus`} />
        <Indicateur libelle="Taux d'alerte" valeur={tdb && `${taux.toLocaleString("fr-FR", { maximumFractionDigits: 2 })} %`} detail={tdb && `${entier(tdb.nb_alertes)} alertes au total`} />
        <Indicateur libelle="Temps par transaction" valeur={tdb && ms(tdb.duree_moyenne_unitaire_ms)} detail={tdb && `lot moyen ${ms(tdb.duree_moyenne_lot_ms)}`} />
      </div>

      <Carte className="mb-5" titre="Lots reçus" description="Les 30 derniers lots, par heure de réception."
        actions={<Segments valeur={mesure} onChange={setMesure} options={[
          { valeur: "alertes", libelle: "Alertes" }, { valeur: "seuil", libelle: "Seuil" }, { valeur: "duree", libelle: "Durée" }]} />}>
        {!tdb ? <Squelette className="h-[260px]" /> : tdb.lots.length === 0 ? <Vide icone={faInbox} titre="Aucun lot reçu" texte="Les lots envoyés par les systèmes sources apparaîtront ici." className="h-[260px]" /> :
          <GraphiqueLots lots={tdb.lots} mesure={mesure} hauteur={260} />}
      </Carte>

      <div className="grid grid-cols-1 gap-5 lg:grid-cols-2">
        <div className="flex min-w-0 flex-col gap-5">
          <Carte className="flex-1" titre="Alertes par opération">
            {!tdb ? <Squelette className="h-36" /> : tdb.nb_alertes === 0 ? <Vide titre="Aucune alerte" /> : <RepartitionTypes valeurs={tdb.alertes_par_type} />}
          </Carte>
          <Carte className="flex-1" titre="Traitement">
            {!tdb ? <Squelette className="h-16" /> : <BarreEtats elements={[
              { libelle: "Ouvertes", valeur: st.OUVERTE ?? 0, couleur: "#dc2626" },
              { libelle: "En cours", valeur: st.A_INVESTIGUER ?? 0, couleur: "#f59e0b" },
              { libelle: "Clôturées", valeur: st.CLOTUREE ?? 0, couleur: "#a1a1aa" },
            ]} />}
          </Carte>
        </div>
        <Carte className="min-w-0" titre="Dernières décisions" corps={false}>
          {!tdb ? <div className="space-y-3 p-4">{[1, 2, 3].map((i) => <Squelette key={i} className="h-9" />)}</div> :
            tdb.activite_recente.length === 0 ? <Vide titre="Aucune décision" texte="Les qualifications des analystes s'afficheront ici." /> : (
              <ul className="divide-y divide-zinc-100">
                {tdb.activite_recente.slice(0, 5).map((x, i) => (
                  <li key={i}>
                    <button onClick={() => setOuverte(x.alerte_id)} className="w-full px-4 py-2.5 text-left hover:bg-zinc-50">
                      <div className="flex items-center justify-between gap-2">
                        <BadgeVerdict verdict={x.verdict} />
                        <span className="text-[11.5px] text-zinc-400">{ilYA(x.quand, maintenant)}</span>
                      </div>
                      <p className="mt-1 truncate text-[12.5px] text-zinc-600">
                        <span className="font-medium text-zinc-800">{x.auteur}</span> sur {x.id_externe ?? "une alerte"}, <span className="chiffres">{montant(x.montant)}</span>
                      </p>
                    </button>
                  </li>
                ))}
              </ul>
            )}
        </Carte>
      </div>

      <Carte className="mt-5" titre="À traiter en priorité" description="Alertes ouvertes, les plus sévères en premier." corps={false}
        actions={<Link href="/alertes?statut=OUVERTE" className="flex items-center gap-1.5 text-xs font-medium whitespace-nowrap text-zinc-600 hover:text-zinc-900">Toutes les alertes<Icone icone={faArrowRight} className="text-[10px]" /></Link>}>
        {file?.alertes.length === 0 ? <Vide icone={faInbox} titre="File vide" texte="Aucune alerte ouverte pour le moment." /> :
          <TableauAlertes alertes={file?.alertes} onOuvrir={(a) => setOuverte(a.id)} selection={ouverte} compact lignesSquelette={6} />}
      </Carte>

      <PanneauAlerte id={ouverte} onFermer={() => setOuverte(null)} />
    </div>
  );
}
