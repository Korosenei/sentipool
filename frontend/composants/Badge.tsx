import clsx from "clsx";
import { LIBELLES_STATUT, LIBELLES_TYPE, LIBELLES_VERDICT, type Statut, type TypeOperation, type Verdict } from "@/lib/api";

const TONS = {
  rouge: "bg-red-50 text-red-700 ring-red-600/15",
  ambre: "bg-amber-50 text-amber-800 ring-amber-600/20",
  vert: "bg-emerald-50 text-emerald-700 ring-emerald-600/15",
  gris: "bg-zinc-100 text-zinc-600 ring-zinc-500/15",
  bleu: "bg-sky-50 text-sky-700 ring-sky-600/15",
};
export type Ton = keyof typeof TONS;

export function Badge({ ton = "gris", children, className }: { ton?: Ton; children: React.ReactNode; className?: string }) {
  return (
    <span className={clsx("inline-flex items-center rounded px-1.5 py-0.5 text-[11.5px] font-medium whitespace-nowrap ring-1 ring-inset", TONS[ton], className)}>
      {children}
    </span>
  );
}

const TON_STATUT: Record<Statut, Ton> = { OUVERTE: "rouge", A_INVESTIGUER: "ambre", CLOTUREE: "gris" };
const TON_VERDICT: Record<Verdict, Ton> = { FRAUDE_CONFIRMEE: "rouge", FAUX_POSITIF: "vert", A_INVESTIGUER: "ambre" };

export const BadgeStatut = ({ statut }: { statut: Statut }) => <Badge ton={TON_STATUT[statut]}>{LIBELLES_STATUT[statut]}</Badge>;
export const BadgeVerdict = ({ verdict }: { verdict: Verdict }) => <Badge ton={TON_VERDICT[verdict]}>{LIBELLES_VERDICT[verdict]}</Badge>;
export function TypeOp({ type }: { type: TypeOperation }) {
  return <span className="text-zinc-700">{LIBELLES_TYPE[type]}</span>;
}
