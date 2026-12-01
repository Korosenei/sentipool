"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import clsx from "clsx";
import { faChevronLeft, faChevronRight, faFilter, faInbox, faMagnifyingGlass, faXmark } from "@fortawesome/free-solid-svg-icons";
import { entier, LIBELLES_TYPE, score, TYPES, type PageAlertes, type TableauDeBord } from "@/lib/api";
import { useApi } from "@/lib/donnees";
import { useAcces } from "@/lib/session";
import { CLE_TDB } from "@/composants/Cadre";
import TableauAlertes from "@/composants/TableauAlertes";
import PanneauAlerte from "@/composants/PanneauAlerte";
import Icone from "@/composants/Icone";
import { Bouton, EnTetePage, Erreur, Vide } from "@/composants/ui";

const TAILLE = 25;
interface Filtres { statut: string; q: string; type: string; tri: string; scoreMin: string; debut: string; fin: string }
const VIDES: Filtres = { statut: "OUVERTE", q: "", type: "", tri: "score", scoreMin: "", debut: "", fin: "" };
const ONGLETS = [
  { valeur: "OUVERTE", libelle: "À traiter" },
  { valeur: "A_INVESTIGUER", libelle: "En investigation" },
  { valeur: "CLOTUREE", libelle: "Clôturées" },
  { valeur: "", libelle: "Toutes" },
];

function lireAdresse(): Filtres {
  const p = new URLSearchParams(window.location.search);
  return { ...VIDES, statut: p.has("statut") ? p.get("statut")! : p.has("q") ? "" : "OUVERTE", q: p.get("q") ?? "" };
}

export default function PageAlertes() {
  const session = useAcces();
  const [f, setF] = useState<Filtres | null>(null);
  const [saisie, setSaisie] = useState("");
  const [page, setPage] = useState(1);
  const [plus, setPlus] = useState(false);
  const [ouverte, setOuverte] = useState<string | null>(null);

  useEffect(() => { const init = lireAdresse(); setF(init); setSaisie(init.q); }, []);
  // La barre de recherche du haut change l'adresse : on relit les paramètres.
  useEffect(() => {
    const relire = () => { const init = lireAdresse(); setF(init); setSaisie(init.q); setPage(1); };
    window.addEventListener("popstate", relire);
    window.addEventListener("sentipool:recherche", relire);
    return () => { window.removeEventListener("popstate", relire); window.removeEventListener("sentipool:recherche", relire); };
  }, []);
  useEffect(() => {
    if (!f) return;
    const minuteur = setTimeout(() => { if (saisie !== f.q) { setF({ ...f, q: saisie }); setPage(1); } }, 300);
    return () => clearTimeout(minuteur);
  }, [saisie, f]);
  useEffect(() => {
    if (!f) return;
    const p = new URLSearchParams();
    if (f.statut !== "OUVERTE") p.set("statut", f.statut);
    if (f.q) p.set("q", f.q);
    window.history.replaceState(null, "", `/alertes${p.size ? `?${p}` : ""}`);
  }, [f]);

  const chemin = useMemo(() => {
    if (!f) return null;
    const p = new URLSearchParams({ page: String(page), taille: String(TAILLE), tri: f.tri });
    if (f.statut) p.set("statut", f.statut);
    if (f.q) p.set("q", f.q);
    if (f.type) p.set("type", f.type);
    if (f.scoreMin) p.set("score_min", f.scoreMin);
    if (f.debut) p.set("debut", new Date(f.debut).toISOString());
    if (f.fin) p.set("fin", new Date(f.fin).toISOString());
    return `/alerts?${p}`;
  }, [f, page]);

  const { data, error, isValidating } = useApi<PageAlertes>(session ? chemin : null, { refreshInterval: 15000 });
  const { data: tdb } = useApi<TableauDeBord>(session ? CLE_TDB : null);

  // Navigation au clavier dans le panneau : flèches haut et bas.
  const deplacer = useCallback((sens: 1 | -1) => {
    if (!data || !ouverte) return;
    const i = data.alertes.findIndex((a) => a.id === ouverte);
    const cible = data.alertes[i + sens];
    if (cible) setOuverte(cible.id);
  }, [data, ouverte]);
  useEffect(() => {
    if (!ouverte) return;
    const touche = (e: KeyboardEvent) => {
      if ((e.target as HTMLElement).closest("input, textarea, select")) return;
      if (e.key === "ArrowDown" || e.key === "j") { e.preventDefault(); deplacer(1); }
      if (e.key === "ArrowUp" || e.key === "k") { e.preventDefault(); deplacer(-1); }
    };
    window.addEventListener("keydown", touche);
    return () => window.removeEventListener("keydown", touche);
  }, [ouverte, deplacer]);

  if (!session || !f) return null;
  const maj = (partiel: Partial<Filtres>) => { setF({ ...f, ...partiel }); setPage(1); };
  const pages = data ? Math.max(1, Math.ceil(data.total / TAILLE)) : 1;
  const compte = (s: string) => {
    const st = tdb?.alertes_par_statut; if (!st) return null;
    return s ? st[s] ?? 0 : Object.values(st).reduce((a, b) => a + b, 0);
  };
  const avances = [f.scoreMin, f.debut, f.fin].filter(Boolean).length;

  return (
    <div className="animate-entree">
      <EnTetePage titre="Alertes" description="Transactions dont le score dépasse le seuil appliqué au moment de leur réception." />

      {/* Une seule ligne d'onglets ; défilement horizontal sur les écrans étroits. */}
      <div className="-mx-4 mb-4 overflow-x-auto px-4 sm:mx-0 sm:px-0">
      <div className="flex min-w-max gap-5 border-b border-zinc-200">
        {ONGLETS.map((o) => {
          const n = compte(o.valeur);
          return (
            <button key={o.libelle} onClick={() => maj({ statut: o.valeur })}
              className={clsx("-mb-px flex shrink-0 items-center gap-2 border-b-2 pb-2.5 text-[13.5px] whitespace-nowrap transition-colors",
                f.statut === o.valeur ? "border-zinc-900 font-medium text-zinc-900" : "border-transparent text-zinc-500 hover:text-zinc-800")}>
              {o.libelle}
              {n !== null && <span className={clsx("chiffres rounded px-1.5 text-[11px] leading-[18px]", f.statut === o.valeur ? "bg-zinc-900 text-white" : "bg-zinc-100 text-zinc-600")}>{entier(n)}</span>}
            </button>
          );
        })}
      </div>
      </div>

      <div className="mb-3 flex flex-wrap items-center gap-2">
        <div className="relative w-full max-w-xs">
          <Icone icone={faMagnifyingGlass} className="pointer-events-none absolute top-1/2 left-3 -translate-y-1/2 text-xs text-zinc-400" />
          <input className="champ pl-8" placeholder="Référence ou compte" value={saisie} onChange={(e) => setSaisie(e.target.value)} />
          {saisie && <button onClick={() => setSaisie("")} aria-label="Effacer" className="absolute top-1/2 right-2 -translate-y-1/2 p-1 text-xs text-zinc-400 hover:text-zinc-700"><Icone icone={faXmark} /></button>}
        </div>
        <select className="champ w-auto min-w-40" value={f.type} onChange={(e) => maj({ type: e.target.value })} aria-label="Type d'opération">
          <option value="">Toutes les opérations</option>
          {TYPES.map((t) => <option key={t} value={t}>{LIBELLES_TYPE[t]}</option>)}
        </select>
        <select className="champ w-auto min-w-44" value={f.tri} onChange={(e) => maj({ tri: e.target.value })} aria-label="Tri">
          <option value="score">Tri : score le plus élevé</option>
          <option value="recent">Tri : plus récentes</option>
          <option value="montant">Tri : montant le plus élevé</option>
        </select>
        <Bouton icone={faFilter} onClick={() => setPlus(!plus)} className={clsx(plus && "bg-zinc-100")}>
          Filtres{avances > 0 && <span className="chiffres rounded bg-zinc-900 px-1.5 text-[11px] text-white">{avances}</span>}
        </Bouton>
        {(f.q || f.type || avances > 0) && (
          <Bouton variante="fantome" onClick={() => { setSaisie(""); maj({ ...VIDES, statut: f.statut }); }}>Réinitialiser</Bouton>
        )}
      </div>
      {plus && (
        <div className="mb-3 grid max-w-3xl gap-3 rounded-lg border border-zinc-200 bg-white p-3 shadow-xs sm:grid-cols-3 animate-entree">
          <div><label className="etiquette">Score minimal</label>
            <input className="champ" type="number" step="0.0001" min="0" max="1" placeholder="0.9990" value={f.scoreMin} onChange={(e) => maj({ scoreMin: e.target.value })}
              aria-describedby="aide-score" />
            <p id="aide-score" className="mt-1 text-[11.5px] text-zinc-500">
              {tdb?.dernier_seuil != null ? <>Seuil du dernier lot : <span className="chiffres font-mono">{score(tdb.dernier_seuil)}</span></> : "Valeur entre 0 et 1"}
            </p></div>
          <div><label className="etiquette">Levée après le</label>
            <input className="champ" type="datetime-local" value={f.debut} onChange={(e) => maj({ debut: e.target.value })} /></div>
          <div><label className="etiquette">Levée avant le</label>
            <input className="champ" type="datetime-local" value={f.fin} onChange={(e) => maj({ fin: e.target.value })} /></div>
        </div>
      )}

      {error && <Erreur message={error.message} />}
      <div className="overflow-hidden rounded-lg border border-zinc-200 bg-white shadow-xs">
        {data?.total === 0 ? (
          <Vide icone={faInbox} titre="Aucune alerte" texte={f.q || f.type || avances ? "Aucun résultat pour ces critères." : "Rien à traiter dans cette file."} className="py-16" />
        ) : (
          <TableauAlertes alertes={data?.alertes} chargement={isValidating} onOuvrir={(a) => setOuverte(a.id)} selection={ouverte} lignesSquelette={12} />
        )}
        {data && data.total > 0 && (
          <div className="flex items-center justify-between border-t border-zinc-200 px-4 py-2.5 text-xs text-zinc-500">
            <span className="chiffres">{entier((page - 1) * TAILLE + 1)} à {entier(Math.min(page * TAILLE, data.total))} sur {entier(data.total)}</span>
            <div className="flex items-center gap-1">
              <Bouton taille="petit" variante="fantome" icone={faChevronLeft} disabled={page <= 1} onClick={() => setPage(page - 1)} aria-label="Page précédente" />
              <span className="chiffres px-2">Page {page} / {entier(pages)}</span>
              <Bouton taille="petit" variante="fantome" icone={faChevronRight} disabled={page >= pages} onClick={() => setPage(page + 1)} aria-label="Page suivante" />
            </div>
          </div>
        )}
      </div>
      {ouverte && <p className="mt-2 text-right text-[11.5px] text-zinc-400">Flèches haut et bas pour passer d&apos;une alerte à l&apos;autre, Échap pour fermer.</p>}

      <PanneauAlerte id={ouverte} onFermer={() => setOuverte(null)} />
    </div>
  );
}
