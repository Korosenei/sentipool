"use client";

import clsx from "clsx";
import { faArrowRightLong } from "@fortawesome/free-solid-svg-icons";
import { ilYA, montant, score, surprise, type AlerteResume } from "@/lib/api";
import { BadgeStatut, TypeOp } from "./Badge";
import Icone from "./Icone";
import { Squelette } from "./ui";

/** Écart au seuil sur l'échelle de surprise : 1 = au seuil, 2 = deux fois plus « surprenant ». */
export const ecart = (s: number, seuil: number) => surprise(s) / surprise(seuil);

/** Niveau lisible tiré de l'écart au seuil (mêmes paliers que la jauge de couleur). */
export function niveauSeverite(r: number) {
  if (r >= 2) return { libelle: "Élevée", couleur: "bg-red-500", texte: "text-red-700" };
  if (r >= 1.4) return { libelle: "Moyenne", couleur: "bg-orange-400", texte: "text-orange-700" };
  return { libelle: "Faible", couleur: "bg-amber-300", texte: "text-amber-800" };
}

export function Severite({ valeur, seuil }: { valeur: number; seuil: number }) {
  const r = ecart(valeur, seuil);
  const n = niveauSeverite(r);
  const largeur = Math.min(100, ((r - 1) / 2) * 100 + 12);
  return (
    <div className="flex items-center gap-2.5" title={`Score ${score(valeur)}, seuil ${score(seuil)}`}>
      <span className="h-1.5 w-12 shrink-0 overflow-hidden rounded-sm bg-zinc-100" aria-hidden>
        <span className={clsx("block h-full", n.couleur)} style={{ width: `${largeur}%` }} />
      </span>
      <span className={clsx("text-[12.5px] font-medium", n.texte)}>{n.libelle}</span>
    </div>
  );
}

const reference = (a: AlerteResume) => a.id_externe ?? a.id.slice(0, 8);

export default function TableauAlertes({ alertes, onOuvrir, selection, chargement, lignesSquelette = 8, compact }: {
  alertes?: AlerteResume[]; onOuvrir: (a: AlerteResume) => void; selection?: string | null;
  chargement?: boolean; lignesSquelette?: number; compact?: boolean;
}) {
  const th = "h-9 px-3 text-left text-[11.5px] font-medium text-zinc-500 whitespace-nowrap";
  const attenue = chargement && alertes && "opacity-60";
  return (
    <>
      {/* Petits écrans : une ligne empilée par alerte, sans défilement horizontal. */}
      <ul className={clsx("divide-y divide-zinc-100 transition-opacity sm:hidden", attenue)}>
        {!alertes && Array.from({ length: lignesSquelette }).map((_, i) => (
          <li key={i} className="px-4 py-3"><Squelette className="h-10" /></li>
        ))}
        {alertes?.map((a) => (
          <li key={a.id}>
            <button onClick={() => onOuvrir(a)}
              className={clsx("w-full px-4 py-3 text-left", selection === a.id ? "bg-accent-50/70" : "active:bg-zinc-50")}>
              <div className="flex items-baseline justify-between gap-3">
                <span className="truncate text-[13.5px] font-medium text-zinc-900">{reference(a)}</span>
                <span className="chiffres shrink-0 text-[13.5px] font-medium">{montant(a.montant)}</span>
              </div>
              <div className="mt-1.5 flex items-center justify-between gap-3 text-[12px] text-zinc-500">
                <Severite valeur={a.score} seuil={a.seuil} />
                <span className="flex min-w-0 items-center gap-2">
                  <span className="truncate"><TypeOp type={a.type} /> · {ilYA(a.creee_le)}</span>
                  <BadgeStatut statut={a.statut} />
                </span>
              </div>
            </button>
          </li>
        ))}
      </ul>

      <div className="hidden overflow-x-auto sm:block">
        <table className="w-full border-collapse text-[13px]">
          <thead className="border-b border-zinc-200 bg-zinc-50/70">
            <tr>
              <th className={clsx(th, "pl-4")}>Sévérité</th>
              <th className={th}>Référence</th>
              <th className={th}>Type</th>
              <th className={clsx(th, "text-right")}>Montant</th>
              {!compact && <th className={th}>Émetteur et bénéficiaire</th>}
              <th className={clsx(th, "pr-4")}>Statut</th>
            </tr>
          </thead>
          <tbody className={clsx("divide-y divide-zinc-100 transition-opacity", attenue)}>
            {!alertes && Array.from({ length: lignesSquelette }).map((_, i) => (
              <tr key={i}><td colSpan={compact ? 5 : 6} className="px-4 py-3"><Squelette className="h-4" /></td></tr>
            ))}
            {alertes?.map((a) => (
              <tr key={a.id} onClick={() => onOuvrir(a)}
                className={clsx("cursor-pointer transition-colors", selection === a.id ? "bg-accent-50/70" : "hover:bg-zinc-50")}>
                <td className="py-2.5 pr-3 pl-4"><Severite valeur={a.score} seuil={a.seuil} /></td>
                <td className="px-3 py-2.5">
                  <p className="font-medium text-zinc-900">{reference(a)}</p>
                  <p className="text-[11.5px] text-zinc-400">{ilYA(a.creee_le)}</p>
                </td>
                <td className="px-3 py-2.5"><TypeOp type={a.type} /></td>
                <td className="chiffres px-3 py-2.5 text-right font-medium whitespace-nowrap">{montant(a.montant)}</td>
                {!compact && (
                  <td className="px-3 py-2.5 font-mono text-[12px] whitespace-nowrap text-zinc-600">
                    {a.compte_origine}<Icone icone={faArrowRightLong} className="mx-2 text-[10px] text-zinc-300" />{a.compte_destination}
                  </td>
                )}
                <td className="py-2.5 pr-4 pl-3"><BadgeStatut statut={a.statut} /></td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </>
  );
}
