"use client";

import { useEffect } from "react";
import Link from "next/link";
import { faUpRightFromSquare, faXmark } from "@fortawesome/free-solid-svg-icons";
import type { AlerteDetail } from "@/lib/api";
import { useApi } from "@/lib/donnees";
import DetailAlerte, { EnTeteAlerte } from "./DetailAlerte";
import Icone from "./Icone";
import { Squelette } from "./ui";

/** Panneau latéral : consulter et qualifier une alerte sans quitter la liste. */
export default function PanneauAlerte({ id, onFermer }: { id: string | null; onFermer: () => void }) {
  const { data } = useApi<AlerteDetail>(id ? `/alerts/${id}` : null);
  useEffect(() => {
    if (!id) return;
    // Échap ferme d'abord une boîte de confirmation ouverte, pas le panneau.
    const f = (e: KeyboardEvent) => { if (e.key === "Escape" && !document.querySelector("[data-confirmation]")) onFermer(); };
    window.addEventListener("keydown", f);
    return () => window.removeEventListener("keydown", f);
  }, [id, onFermer]);
  if (!id) return null;
  return (
    <div className="fixed inset-0 z-40 flex justify-end">
      <div className="absolute inset-0 bg-zinc-950/15 animate-fondu" onClick={onFermer} />
      <aside className="relative flex h-full w-full max-w-[560px] flex-col border-l border-zinc-200 bg-white shadow-2xl animate-panneau">
        <header className="flex items-start justify-between gap-3 border-b border-zinc-200 px-5 py-4">
          {data && data.id === id ? <EnTeteAlerte a={data} /> : <Squelette className="h-9 w-48" />}
          <div className="flex shrink-0 items-center gap-1">
            <Link href={`/alertes/${id}`} title="Ouvrir en pleine page" className="rounded-md p-1.5 text-zinc-400 hover:bg-zinc-100 hover:text-zinc-700">
              <Icone icone={faUpRightFromSquare} className="text-[13px]" />
            </Link>
            <button onClick={onFermer} aria-label="Fermer" className="rounded-md p-1.5 text-zinc-400 hover:bg-zinc-100 hover:text-zinc-700">
              <Icone icone={faXmark} />
            </button>
          </div>
        </header>
        <div className="flex-1 overflow-y-auto px-5 pt-4 pb-8"><DetailAlerte key={id} id={id} /></div>
      </aside>
    </div>
  );
}
