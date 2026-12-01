"use client";

import { createContext, useCallback, useContext, useEffect, useRef, useState } from "react";
import clsx from "clsx";
import { faCircleCheck, faCircleExclamation, faXmark } from "@fortawesome/free-solid-svg-icons";
import type { IconDefinition } from "@fortawesome/fontawesome-svg-core";
import Icone from "./Icone";

// ------------------------------------------------------------------- boutons
type Variante = "primaire" | "secondaire" | "fantome" | "danger";
const VARIANTES: Record<Variante, string> = {
  primaire: "bg-zinc-900 text-white hover:bg-zinc-800 border-zinc-900 shadow-xs",
  secondaire: "bg-white text-zinc-800 hover:bg-zinc-50 border-zinc-300 shadow-xs",
  fantome: "bg-transparent text-zinc-600 hover:bg-zinc-100 hover:text-zinc-900 border-transparent",
  danger: "bg-red-600 text-white hover:bg-red-700 border-red-600 shadow-xs",
};

export function Bouton({ variante = "secondaire", taille = "normal", icone, chargement, className, children, ...reste }:
  React.ButtonHTMLAttributes<HTMLButtonElement> & { variante?: Variante; taille?: "petit" | "normal"; icone?: IconDefinition; chargement?: boolean }) {
  return (
    <button
      {...reste}
      disabled={reste.disabled || chargement}
      className={clsx(
        "inline-flex items-center justify-center gap-2 rounded-md border font-medium whitespace-nowrap transition-colors",
        "disabled:cursor-not-allowed disabled:opacity-50",
        taille === "petit" ? "h-8 px-2.5 text-[13px]" : "h-9 px-3.5 text-[13.5px]",
        VARIANTES[variante], className)}>
      {chargement ? <span className="size-3.5 animate-spin rounded-full border-2 border-current border-r-transparent" />
        : icone && <Icone icone={icone} className="text-[0.9em] opacity-80" />}
      {children}
    </button>
  );
}

// -------------------------------------------------------------------- cartes
export function Carte({ titre, description, actions, children, className, corps = true }: {
  titre?: React.ReactNode; description?: React.ReactNode; actions?: React.ReactNode;
  children: React.ReactNode; className?: string; corps?: boolean;
}) {
  return (
    <section className={clsx("rounded-lg border border-zinc-200 bg-white shadow-xs", className)}>
      {(titre || actions) && (
        <header className="flex items-start justify-between gap-4 border-b border-zinc-100 px-4 py-3">
          <div className="min-w-0">
            <h2 className="text-[13.5px] font-semibold text-zinc-900">{titre}</h2>
            {description && <p className="mt-0.5 text-xs text-zinc-500">{description}</p>}
          </div>
          {actions && <div className="flex shrink-0 items-center gap-2">{actions}</div>}
        </header>
      )}
      {corps ? <div className="p-4">{children}</div> : children}
    </section>
  );
}

export function EnTetePage({ titre, description, actions, avant }: {
  titre: React.ReactNode; description?: React.ReactNode; actions?: React.ReactNode; avant?: React.ReactNode;
}) {
  return (
    <div className="mb-5 flex flex-wrap items-end justify-between gap-3">
      <div className="min-w-0">
        {avant}
        <h1 className="text-xl font-semibold tracking-tight text-zinc-900">{titre}</h1>
        {description && <p className="mt-1 text-[13px] text-zinc-500">{description}</p>}
      </div>
      {actions && <div className="flex items-center gap-2">{actions}</div>}
    </div>
  );
}

export function Squelette({ className }: { className?: string }) {
  return <div className={clsx("animate-pulse rounded bg-zinc-100", className)} />;
}

export function Vide({ icone, titre, texte, className }: { icone?: IconDefinition; titre: string; texte?: string; className?: string }) {
  return (
    <div className={clsx("flex flex-col items-center justify-center px-6 py-10 text-center", className)}>
      {icone && <Icone icone={icone} className="mb-3 text-lg text-zinc-300" />}
      <p className="text-[13.5px] font-medium text-zinc-700">{titre}</p>
      {texte && <p className="mt-1 max-w-sm text-xs text-zinc-500">{texte}</p>}
    </div>
  );
}

export function Erreur({ message }: { message: string }) {
  return (
    <div className="mb-4 flex items-start gap-2.5 rounded-md border border-red-200 bg-red-50 px-3 py-2.5 text-[13px] text-red-800">
      <Icone icone={faCircleExclamation} className="mt-0.5 text-red-500" />{message}
    </div>
  );
}

/** Contrôle segmenté (choix exclusif compact). */
export function Segments<T extends string>({ valeur, options, onChange }: {
  valeur: T; options: { valeur: T; libelle: React.ReactNode }[]; onChange: (v: T) => void;
}) {
  return (
    <div className="inline-flex rounded-md border border-zinc-200 bg-zinc-100/70 p-0.5">
      {options.map((o) => (
        <button key={o.valeur} type="button" onClick={() => onChange(o.valeur)}
          className={clsx("flex h-7 items-center gap-1.5 rounded px-2.5 text-[12.5px] font-medium transition-colors",
            valeur === o.valeur ? "bg-white text-zinc-900 shadow-xs ring-1 ring-zinc-200" : "text-zinc-500 hover:text-zinc-800")}>
          {o.libelle}
        </button>
      ))}
    </div>
  );
}

// ------------------------------------------------------------------ dialogue
export function Dialogue({ ouvert, titre, onFermer, children, pied }: {
  ouvert: boolean; titre: string; onFermer: () => void; children: React.ReactNode; pied?: React.ReactNode;
}) {
  useEffect(() => {
    if (!ouvert) return;
    const f = (e: KeyboardEvent) => { if (e.key === "Escape") onFermer(); };
    window.addEventListener("keydown", f);
    return () => window.removeEventListener("keydown", f);
  }, [ouvert, onFermer]);
  if (!ouvert) return null;
  return (
    <div className="fixed inset-0 z-50 flex items-start justify-center overflow-y-auto bg-zinc-950/30 p-4 pt-[12vh] animate-fondu" onMouseDown={onFermer}>
      <div role="dialog" aria-modal="true" aria-label={titre} data-confirmation=""
        className="w-full max-w-md rounded-lg border border-zinc-200 bg-white shadow-xl animate-entree" onMouseDown={(e) => e.stopPropagation()}>
        <div className="flex items-center justify-between border-b border-zinc-100 px-4 py-3">
          <h2 className="text-sm font-semibold">{titre}</h2>
          <button onClick={onFermer} className="rounded p-1 text-zinc-400 hover:bg-zinc-100 hover:text-zinc-700" aria-label="Fermer">
            <Icone icone={faXmark} />
          </button>
        </div>
        <div className="p-4">{children}</div>
        {pied && <div className="flex justify-end gap-2 border-t border-zinc-100 bg-zinc-50/60 px-4 py-3">{pied}</div>}
      </div>
    </div>
  );
}

// ------------------------------------------------------------ notifications
type Notification = { id: number; texte: string; type: "ok" | "erreur" };
const ContexteNotif = createContext<(texte: string, type?: "ok" | "erreur") => void>(() => undefined);
export const useNotifier = () => useContext(ContexteNotif);

export function FournisseurNotifications({ children }: { children: React.ReactNode }) {
  const [liste, setListe] = useState<Notification[]>([]);
  const suivant = useRef(0);
  const notifier = useCallback((texte: string, type: "ok" | "erreur" = "ok") => {
    const id = ++suivant.current;
    setListe((l) => [...l, { id, texte, type }]);
    setTimeout(() => setListe((l) => l.filter((n) => n.id !== id)), 3800);
  }, []);
  return (
    <ContexteNotif.Provider value={notifier}>
      {children}
      <div className="pointer-events-none fixed right-4 bottom-4 z-[60] flex flex-col gap-2">
        {liste.map((n) => (
          <div key={n.id} className="pointer-events-auto flex min-w-64 items-center gap-2.5 rounded-md border border-zinc-200 bg-white px-3 py-2.5 text-[13px] shadow-lg animate-entree">
            <Icone icone={n.type === "ok" ? faCircleCheck : faCircleExclamation} className={n.type === "ok" ? "text-emerald-600" : "text-red-600"} />
            {n.texte}
          </div>
        ))}
      </div>
    </ContexteNotif.Provider>
  );
}
