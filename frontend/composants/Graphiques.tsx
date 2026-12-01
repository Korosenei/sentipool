"use client";

import { Bar, BarChart, CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { dateHeure, entier, LIBELLES_TYPE, ms, type LotResume, type TypeOperation } from "@/lib/api";

const ACCENT = "#0d9488";
const AXE = { fontSize: 11, fill: "#a1a1aa" };

type Point = LotResume & { rang: number; taux: number };

function Bulle({ active, payload, rendu }: { active?: boolean; payload?: { payload: Point }[]; rendu: (p: Point) => React.ReactNode }) {
  if (!active || !payload?.length) return null;
  const p = payload[0].payload;
  return (
    <div className="rounded-md border border-zinc-200 bg-white px-3 py-2 text-xs shadow-lg">
      <p className="mb-1 text-zinc-500">Lot reçu le {dateHeure(p.recu_le)}</p>
      {rendu(p)}
    </div>
  );
}

export type Mesure = "alertes" | "seuil" | "duree";

const fmtHeure = new Intl.DateTimeFormat("fr-FR", { hour: "2-digit", minute: "2-digit" });
const fmtJourHeure = new Intl.DateTimeFormat("fr-FR", { day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit" });

/** Historique des derniers lots : alertes levées, seuil appliqué ou durée de traitement. */
export function GraphiqueLots({ lots, mesure, hauteur = 240 }: { lots: LotResume[]; mesure: Mesure; hauteur?: number }) {
  const donnees: Point[] = lots.map((l, i) => ({ ...l, rang: i + 1, taux: l.nb_transactions ? (l.nb_alertes / l.nb_transactions) * 100 : 0 }));
  // Axe en heure de réception ; le jour n'est ajouté que si les lots couvrent plusieurs journées.
  const jours = new Set(lots.map((l) => new Date(l.recu_le).toDateString()));
  const fmtAxe = jours.size > 1 ? fmtJourHeure : fmtHeure;
  const heures = donnees.map((d) => fmtAxe.format(new Date(d.recu_le)));
  // Une heure n'est écrite qu'au premier lot de chaque minute, pour éviter « 12:27 12:27 12:27… ».
  const etiquette = (rang: number) => (rang >= 1 && heures[rang - 1] !== heures[rang - 2] ? heures[rang - 1] ?? "" : "");
  const commun = { data: donnees, margin: { top: 8, right: 8, bottom: 0, left: 0 } };
  const axes = (
    <>
      <CartesianGrid vertical={false} stroke="#f4f4f5" />
      <XAxis dataKey="rang" tick={AXE} tickLine={false} axisLine={{ stroke: "#e4e4e7" }} interval={0}
             tickFormatter={etiquette} />
    </>
  );

  if (mesure === "seuil") {
    return (
      <ResponsiveContainer width="100%" height={hauteur}>
        <LineChart {...commun}>
          {axes}
          <YAxis tick={AXE} tickLine={false} axisLine={false} width={64} domain={["dataMin", "dataMax"]}
                 tickFormatter={(v: number) => v.toFixed(4)} tickCount={4} padding={{ top: 12, bottom: 12 }} />
          <Tooltip cursor={{ stroke: "#d4d4d8", strokeDasharray: "3 3" }}
                   content={<Bulle rendu={(p) => <>
                     <p className="chiffres font-mono text-[13px] font-semibold text-zinc-900">{p.seuil.toFixed(6)}</p>
                     <p className="text-zinc-500">{p.methode_seuil === "SOM" ? "Calculé sur le lot" : "Dernier seuil connu"}</p>
                   </>} />} />
          <Line type="monotone" dataKey="seuil" stroke={ACCENT} strokeWidth={2} dot={false}
                activeDot={{ r: 4, stroke: "#fff", strokeWidth: 2 }} isAnimationActive={false} />
        </LineChart>
      </ResponsiveContainer>
    );
  }

  const cle = mesure === "alertes" ? "nb_alertes" : "duree_traitement_ms";
  return (
    <ResponsiveContainer width="100%" height={hauteur}>
      <BarChart {...commun} barCategoryGap="22%">
        {axes}
        <YAxis tick={AXE} tickLine={false} axisLine={false} width={44} allowDecimals={false}
               tickFormatter={(v: number) => entier(v)} />
        <Tooltip cursor={{ fill: "#f4f4f5" }}
                 content={<Bulle rendu={(p) => mesure === "alertes" ? <>
                   <p className="chiffres text-[13px] font-semibold text-zinc-900">{entier(p.nb_alertes)} alerte{p.nb_alertes > 1 ? "s" : ""}</p>
                   <p className="chiffres text-zinc-500">sur {entier(p.nb_transactions)} transactions ({p.taux.toLocaleString("fr-FR", { maximumFractionDigits: 2 })} %)</p>
                 </> : <>
                   <p className="chiffres text-[13px] font-semibold text-zinc-900">{ms(p.duree_traitement_ms)}</p>
                   <p className="chiffres text-zinc-500">{entier(p.nb_transactions)} transactions</p>
                 </>} />} />
        <Bar dataKey={cle} fill={ACCENT} radius={[3, 3, 0, 0]} maxBarSize={28} isAnimationActive={false} />
      </BarChart>
    </ResponsiveContainer>
  );
}

/** Liste triée avec barre proportionnelle (une seule série). */
export function RepartitionTypes({ valeurs }: { valeurs: Record<string, number> }) {
  const entrees = Object.entries(valeurs).sort((a, b) => b[1] - a[1]);
  const total = entrees.reduce((s, [, v]) => s + v, 0);
  const max = Math.max(1, ...entrees.map(([, v]) => v));
  return (
    <ul className="space-y-3">
      {entrees.map(([type, n]) => (
        <li key={type}>
          <div className="mb-1 flex items-baseline justify-between text-[13px]">
            <span className="text-zinc-700">{LIBELLES_TYPE[type as TypeOperation] ?? type}</span>
            <span className="chiffres text-zinc-900">{entier(n)} <span className="ml-1 text-xs text-zinc-400">{total ? Math.round((n / total) * 100) : 0} %</span></span>
          </div>
          <div className="h-1.5 rounded-sm bg-zinc-100"><div className="h-full rounded-sm bg-accent-600" style={{ width: `${(n / max) * 100}%` }} /></div>
        </li>
      ))}
    </ul>
  );
}

/** Barre empilée des états, chaque segment accompagné de son libellé dans la légende. */
export function BarreEtats({ elements }: { elements: { libelle: string; valeur: number; couleur: string }[] }) {
  const total = elements.reduce((s, e) => s + e.valeur, 0);
  return (
    <div>
      <div className="flex h-2 gap-0.5 overflow-hidden rounded-sm bg-zinc-100">
        {total > 0 && elements.filter((e) => e.valeur > 0).map((e) => (
          <div key={e.libelle} style={{ width: `${(e.valeur / total) * 100}%`, background: e.couleur }} />
        ))}
      </div>
      <dl className="mt-3 grid grid-cols-3 gap-2">
        {elements.map((e) => (
          <div key={e.libelle}>
            <dt className="flex items-center gap-1.5 text-xs text-zinc-500"><span className="size-2 rounded-[2px]" style={{ background: e.couleur }} />{e.libelle}</dt>
            <dd className="chiffres mt-0.5 text-[15px] font-semibold">{entier(e.valeur)}</dd>
          </div>
        ))}
      </dl>
    </div>
  );
}
