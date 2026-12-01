"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import clsx from "clsx";
import {
  faArrowRightFromBracket, faBars, faBell, faChartSimple, faGaugeHigh, faKey, faLayerGroup, faMagnifyingGlass, faTowerObservation, faXmark,
} from "@fortawesome/free-solid-svg-icons";
import type { IconDefinition } from "@fortawesome/fontawesome-svg-core";
import { entier, type TableauDeBord } from "@/lib/api";
import { precharger, useApi } from "@/lib/donnees";
import { useSession } from "@/lib/session";
import type { Session } from "@/lib/api";
import Icone from "./Icone";
import { Bouton, Dialogue } from "./ui";

export const CLE_TDB = "/dashboard?nb_lots=30";
const CLE_REPLIE = "sentipool_menu_replie";

/** Routes à précharger au survol de chaque lien du menu. */
const PRECHARGE: Record<string, string[]> = {
  "/": [CLE_TDB, "/alerts?statut=OUVERTE&taille=8"],
  "/alertes": ["/alerts?page=1&taille=25&tri=score"],
  "/admin/activite": ["/stats"],
  "/admin/modeles": ["/models"],
  "/admin/utilisateurs": ["/users", "/api-keys"],
};

function Lien({ href, icone, children, compteur, replie }: { href: string; icone: IconDefinition; children: string; compteur?: number; replie?: boolean }) {
  const chemin = usePathname();
  const actif = href === "/" ? chemin === "/" : chemin.startsWith(href);
  const nombre = compteur && compteur > 999 ? "999+" : compteur;
  return (
    <Link href={href} onMouseEnter={() => PRECHARGE[href]?.forEach(precharger)}
      title={replie ? (compteur ? `${children} (${compteur})` : children) : undefined} aria-label={replie ? children : undefined}
      className={clsx("group relative flex h-8 items-center gap-2.5 rounded-md text-[13.5px] transition-colors",
        replie ? "justify-center" : "px-2",
        actif ? "bg-zinc-100 font-medium text-zinc-900" : "text-zinc-600 hover:bg-zinc-50 hover:text-zinc-900")}>
      <Icone icone={icone} className={clsx("text-[13px]", actif ? "text-zinc-800" : "text-zinc-400 group-hover:text-zinc-600")} />
      {!replie && <span className="flex-1 truncate">{children}</span>}
      {!!compteur && (replie
        ? <span className="absolute top-1 right-1.5 size-1.5 rounded-full bg-red-500" aria-hidden />
        : <span className="chiffres rounded bg-zinc-900 px-1.5 text-[11px] leading-[18px] font-medium text-white">{nombre}</span>)}
    </Link>
  );
}

/** Marque SentiPool : une tour de guet (la sentinelle qui surveille les pools de transactions). */
export function Logo({ className, inverse, compact }: { className?: string; inverse?: boolean; compact?: boolean }) {
  return (
    <div className={clsx("flex items-center gap-2.5", className)}>
      <span className={clsx("grid size-7 place-items-center rounded-md text-[13px]",
        inverse ? "bg-white text-accent-700" : "bg-accent-700 text-white")} aria-hidden>
        <Icone icone={faTowerObservation} />
      </span>
      {!compact && <span className={clsx("text-[15px] font-semibold tracking-tight", inverse ? "text-white" : "text-zinc-900")}>SentiPool</span>}
    </div>
  );
}

function Recherche() {
  const router = useRouter();
  const chemin = usePathname();
  const champ = useRef<HTMLInputElement>(null);
  const [valeur, setValeur] = useState("");
  useEffect(() => {
    const f = (e: KeyboardEvent) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") { e.preventDefault(); champ.current?.focus(); }
    };
    window.addEventListener("keydown", f);
    return () => window.removeEventListener("keydown", f);
  }, []);
  return (
    <form className="relative w-full max-w-md" onSubmit={(e) => {
      e.preventDefault();
      const q = valeur.trim();
      if (!q) return;
      const url = `/alertes?q=${encodeURIComponent(q)}`;
      if (chemin === "/alertes") {
        window.history.pushState(window.history.state, "", url);
        window.dispatchEvent(new Event("sentipool:recherche"));
      } else router.push(url);
      setValeur("");
      champ.current?.blur();
    }}>
      <Icone icone={faMagnifyingGlass} className="pointer-events-none absolute top-1/2 left-3 -translate-y-1/2 text-xs text-zinc-400" />
      <input ref={champ} value={valeur} onChange={(e) => setValeur(e.target.value)}
        placeholder="Rechercher une référence ou un compte"
        className="h-8 w-full rounded-md border border-zinc-200 bg-zinc-50 pr-3 pl-8 sm:pr-14 text-[13px] placeholder:text-zinc-400 focus:border-zinc-300 focus:bg-white focus:outline-none" />
      <kbd className="pointer-events-none absolute hidden sm:block top-1/2 right-2 -translate-y-1/2 rounded border border-zinc-200 bg-white px-1.5 text-[10.5px] text-zinc-400">Ctrl K</kbd>
    </form>
  );
}

function EtatMoteur() {
  const { data, error } = useApi<{ modele_charge: boolean; version: string | null }>("/sante", { refreshInterval: 30000 });
  const actif = !!data?.modele_charge && !error;
  return (
    <div className="hidden items-center gap-2 text-xs text-zinc-500 md:flex" title={data?.version ? `Modèle ${data.version}` : undefined}>
      <span className={clsx("size-1.5 rounded-full", data ? (actif ? "bg-emerald-500" : "bg-red-500") : "bg-zinc-300")} />
      {data ? (actif ? "Scoring opérationnel" : "Moteur indisponible") : error ? "API injoignable" : "Connexion…"}
      {data?.version && <span className="font-mono text-[11px] text-zinc-400">{data.version}</span>}
    </div>
  );
}

/** Liens et compte connecté : partagés par le menu latéral (grand écran) et le tiroir (mobile). */
function ContenuMenu({ session, ouvertes, deconnecter, replie }: { session: Session; ouvertes?: number; deconnecter: () => void; replie?: boolean }) {
  const initiales = session.nom.split(/\s+/).map((m) => m[0]).join("").slice(0, 2).toUpperCase();
  return (
    <>
      <nav className="flex flex-1 flex-col gap-0.5 overflow-y-auto px-2 pt-2" aria-label="Menu principal">
        {replie ? <div className="h-2" /> : <p className="px-2 pt-2 pb-1 text-[11px] font-medium text-zinc-400">Supervision</p>}
        <Lien replie={replie} href="/" icone={faGaugeHigh}>Vue d&apos;ensemble</Lien>
        <Lien replie={replie} href="/alertes" icone={faBell} compteur={ouvertes}>Alertes</Lien>
        {session.role === "ADMINISTRATEUR" && (
          <>
            {replie ? <div className="mx-2 my-3 border-t border-zinc-200" />
              : <p className="px-2 pt-5 pb-1 text-[11px] font-medium text-zinc-400">Administration</p>}
            <Lien replie={replie} href="/admin/activite" icone={faChartSimple}>Activité</Lien>
            <Lien replie={replie} href="/admin/modeles" icone={faLayerGroup}>Modèles</Lien>
            <Lien replie={replie} href="/admin/utilisateurs" icone={faKey}>Accès</Lien>
          </>
        )}
      </nav>
      <div className={clsx("border-t border-zinc-200", replie ? "px-2 py-3" : "p-3")}>
        <div className={clsx("flex items-center", replie ? "flex-col gap-2" : "gap-2.5")}>
          <span className="grid size-8 shrink-0 place-items-center rounded-full bg-zinc-100 text-xs font-semibold text-zinc-700"
            title={replie ? session.nom : undefined}>{initiales}</span>
          {!replie && (
            <div className="min-w-0 flex-1 leading-tight">
              <p className="truncate text-[13px] font-medium">{session.nom}</p>
              <p className="text-[11.5px] text-zinc-500">{session.role === "ADMINISTRATEUR" ? "Administrateur" : "Analyste"}</p>
            </div>
          )}
          <button onClick={deconnecter} title="Se déconnecter" aria-label="Se déconnecter"
            className="rounded-md p-1.5 text-zinc-400 transition-colors hover:bg-zinc-100 hover:text-zinc-700">
            <Icone icone={faArrowRightFromBracket} />
          </button>
        </div>
      </div>
    </>
  );
}

/** Coque de l'application : menu latéral et barre supérieure. La page de connexion s'affiche seule. */
export default function Cadre({ children }: { children: React.ReactNode }) {
  const chemin = usePathname();
  const { session, deconnecter } = useSession();
  const [menuOuvert, setMenuOuvert] = useState(false);
  const [replie, setReplie] = useState(false);
  const [confirmerSortie, setConfirmerSortie] = useState(false);
  const demanderDeconnexion = () => { setMenuOuvert(false); setConfirmerSortie(true); };
  // Le choix replié / déplié est retenu dans ce navigateur.
  useEffect(() => { try { setReplie(localStorage.getItem(CLE_REPLIE) === "1"); } catch { /* stockage indisponible */ } }, []);
  const basculer = () => setReplie((r) => {
    try { localStorage.setItem(CLE_REPLIE, r ? "0" : "1"); } catch { /* stockage indisponible */ }
    return !r;
  });
  const hors = chemin === "/connexion" || !session;
  const { data: tdb } = useApi<TableauDeBord>(hors ? null : CLE_TDB, { refreshInterval: 10000 });

  // Le tiroir mobile se ferme quand on change de page ou avec Échap.
  useEffect(() => { setMenuOuvert(false); }, [chemin]);
  useEffect(() => {
    if (!menuOuvert) return;
    const f = (e: KeyboardEvent) => { if (e.key === "Escape") setMenuOuvert(false); };
    window.addEventListener("keydown", f);
    return () => window.removeEventListener("keydown", f);
  }, [menuOuvert]);

  if (hors) return <>{children}</>;

  const ouvertes = tdb ? (tdb.alertes_par_statut.OUVERTE ?? 0) + (tdb.alertes_par_statut.A_INVESTIGUER ?? 0) : undefined;
  return (
    <div className="flex min-h-screen">
      <aside className={clsx("sticky top-0 hidden h-screen shrink-0 flex-col overflow-hidden border-r border-zinc-200 bg-white transition-[width] duration-150 lg:flex",
        replie ? "w-14" : "w-56")}>
        <div className={clsx("flex h-14 items-center", replie ? "justify-center" : "px-3")}>
          <button onClick={basculer} aria-expanded={!replie} aria-label={replie ? "Déplier le menu" : "Replier le menu"}
            title={replie ? "Déplier le menu" : "Replier le menu"} className="rounded-md p-1 hover:bg-zinc-100">
            <Logo compact={replie} />
          </button>
        </div>
        <ContenuMenu session={session} ouvertes={ouvertes} deconnecter={demanderDeconnexion} replie={replie} />
      </aside>

      {menuOuvert && (
        <div className="fixed inset-0 z-50 lg:hidden" role="dialog" aria-modal="true" aria-label="Menu">
          <div className="absolute inset-0 bg-zinc-950/20 animate-fondu" onClick={() => setMenuOuvert(false)} />
          <aside className="relative flex h-full w-64 max-w-[85vw] flex-col border-r border-zinc-200 bg-white shadow-xl">
            <div className="flex h-14 items-center justify-between px-4">
              <Logo />
              <button onClick={() => setMenuOuvert(false)} aria-label="Fermer le menu"
                className="rounded-md p-1.5 text-zinc-400 hover:bg-zinc-100 hover:text-zinc-700">
                <Icone icone={faXmark} />
              </button>
            </div>
            <ContenuMenu session={session} ouvertes={ouvertes} deconnecter={demanderDeconnexion} />
          </aside>
        </div>
      )}

      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-30 flex h-14 items-center gap-3 border-b border-zinc-200 bg-white/85 px-4 backdrop-blur sm:gap-4 sm:px-5">
          <button onClick={() => setMenuOuvert(true)} aria-label="Ouvrir le menu" aria-expanded={menuOuvert}
            className="-ml-1 rounded-md p-1.5 text-zinc-600 hover:bg-zinc-100 hover:text-zinc-900 lg:hidden">
            <Icone icone={faBars} />
          </button>
          <Logo className="hidden sm:flex lg:hidden" />
          <Recherche />
          <div className="ml-auto flex items-center gap-4">
            <EtatMoteur />
            {tdb && <span className="hidden text-xs text-zinc-400 xl:inline">{entier(tdb.nb_transactions)} transactions analysées</span>}
          </div>
        </header>
        <main className="mx-auto w-full max-w-[1400px] flex-1 px-4 py-6 sm:px-5 lg:px-8">{children}</main>
      </div>

      <Dialogue ouvert={confirmerSortie} titre="Se déconnecter" onFermer={() => setConfirmerSortie(false)}
        pied={<><Bouton variante="fantome" onClick={() => setConfirmerSortie(false)}>Annuler</Bouton>
          <Bouton variante="primaire" onClick={deconnecter}>Se déconnecter</Bouton></>}>
        <p className="text-[13px] text-zinc-600">Voulez-vous vraiment quitter cette session ?</p>
      </Dialogue>
    </div>
  );
}
