"use client";

import { useState } from "react";
import clsx from "clsx";
import { useSWRConfig } from "swr";
import { faArrowDown, faBan, faCheck, faMagnifyingGlass } from "@fortawesome/free-solid-svg-icons";
import {
  appel, dateComplete, ilYA, LIBELLES_TYPE, LIBELLES_VERDICT, montant, score, surprise,
  type AlerteDetail, type Verdict,
} from "@/lib/api";
import { useApi } from "@/lib/donnees";
import { BadgeStatut, BadgeVerdict, TypeOp } from "./Badge";
import Icone from "./Icone";
import { ecart, niveauSeverite } from "./TableauAlertes";
import { Bouton, Dialogue, Erreur, Squelette, useNotifier } from "./ui";

function Section({ titre, children, className }: { titre: string; children: React.ReactNode; className?: string }) {
  return (
    <section className={clsx("py-4", className)}>
      <h3 className="mb-3 text-xs font-medium text-zinc-500">{titre}</h3>
      {children}
    </section>
  );
}

/** Score et seuil sur l'échelle −ln(1 − s) ; le trait vertical marque le seuil appliqué. */
function Jauge({ valeur, seuil }: { valeur: number; seuil: number }) {
  const max = Math.max(surprise(valeur), surprise(seuil)) * 1.1;
  const pos = (s: number) => `${Math.min(100, (surprise(s) / max) * 100)}%`;
  return (
    <div>
      <div className="relative h-2 rounded-sm bg-zinc-100">
        <div className="absolute inset-y-0 left-0 rounded-sm bg-red-500/85" style={{ width: pos(valeur) }} />
        <div className="absolute -top-1.5 -bottom-1.5 w-0.5 bg-zinc-900" style={{ left: pos(seuil) }} />
      </div>
      <div className="relative mt-2 h-4 text-[11px] text-zinc-500">
        <span className="absolute -translate-x-1/2 whitespace-nowrap" style={{ left: pos(seuil) }}>seuil {score(seuil)}</span>
      </div>
    </div>
  );
}

function Compte({ titre, compte, avant, apres }: { titre: string; compte: string; avant: number; apres: number }) {
  const d = apres - avant;
  return (
    <div className="rounded-md border border-zinc-200 px-3 py-2.5">
      <div className="flex items-baseline justify-between gap-2">
        <span className="text-xs text-zinc-500">{titre}</span>
        <span className="font-mono text-[12px] text-zinc-800">{compte}</span>
      </div>
      <div className="chiffres mt-1.5 flex items-baseline justify-between gap-2 text-[13px]">
        <span className="text-zinc-500">{montant(avant)} <span className="mx-1 text-zinc-300">›</span> <span className="text-zinc-900">{montant(apres)}</span></span>
        {d !== 0 && <span className={clsx("font-medium", d < 0 ? "text-red-600" : "text-emerald-700")}>{d > 0 ? "+" : ""}{montant(d)}</span>}
      </div>
    </div>
  );
}

const ACTIONS: { v: Verdict; libelle: string; icone: typeof faCheck; variante: "danger" | "secondaire" }[] = [
  { v: "FRAUDE_CONFIRMEE", libelle: "Confirmer la fraude", icone: faBan, variante: "danger" },
  { v: "FAUX_POSITIF", libelle: "Faux positif", icone: faCheck, variante: "secondaire" },
  { v: "A_INVESTIGUER", libelle: "Investiguer", icone: faMagnifyingGlass, variante: "secondaire" },
];

export function EnTeteAlerte({ a }: { a: AlerteDetail }) {
  return (
    <div className="min-w-0">
      <div className="flex items-center gap-2">
        <h2 className="truncate text-[15px] font-semibold">{a.transaction.id_externe ?? a.id.slice(0, 8)}</h2>
        <BadgeStatut statut={a.statut} />
      </div>
      <p className="mt-0.5 text-xs text-zinc-500">Alerte levée {ilYA(a.creee_le)} · modèle <span className="font-mono">{a.version_modele}</span></p>
    </div>
  );
}

export default function DetailAlerte({ id, disposition = "panneau" }: { id: string; disposition?: "panneau" | "page" }) {
  const { data: a, error, mutate } = useApi<AlerteDetail>(`/alerts/${id}`);
  const { mutate: mutateGlobal } = useSWRConfig();
  const notifier = useNotifier();
  const [commentaire, setCommentaire] = useState("");
  const [envoi, setEnvoi] = useState<Verdict | null>(null);
  const [aConfirmer, setAConfirmer] = useState<Verdict | null>(null);

  async function qualifier(verdict: Verdict) {
    setEnvoi(verdict);
    try {
      const maj = await appel<AlerteDetail>(`/alerts/${id}/qualification`, {
        method: "POST", body: JSON.stringify({ verdict, commentaire: commentaire.trim() || null }),
      });
      await mutate(maj, { revalidate: false });
      mutateGlobal((cle) => typeof cle === "string" && (cle.startsWith("/alerts?") || cle.startsWith("/dashboard")));
      setCommentaire("");
      notifier(`${LIBELLES_VERDICT[verdict]} enregistré.`);
      setAConfirmer(null);
    } catch (e) {
      notifier(e instanceof Error ? e.message : "Erreur", "erreur");
    } finally {
      setEnvoi(null);
    }
  }

  if (error) return <Erreur message={error.message} />;
  if (!a) return <div className="space-y-4 py-2">{[1, 2, 3, 4].map((i) => <Squelette key={i} className="h-16" />)}</div>;
  const t = a.transaction;
  const cloturee = a.statut === "CLOTUREE";
  const r = ecart(a.score_hybride, a.seuil);

  const resume = (
    <div className="grid grid-cols-2 gap-px overflow-hidden rounded-md border border-zinc-200 bg-zinc-200">
      {[
        ["Montant", <span key="m" className="chiffres">{montant(t.montant)}</span>],
        ["Opération", <TypeOp key="t" type={t.type} />],
        ["Sévérité", <span key="s" className={niveauSeverite(r).texte}>{niveauSeverite(r).libelle}
          <span className="ml-2 chiffres font-mono text-[12px] font-normal text-zinc-500">score {score(a.score_hybride)}</span></span>],
        ["Reçue le", <span key="d" className="text-[13px]">{dateComplete(t.recue_le)}</span>],
      ].map(([l, v]) => (
        <div key={l as string} className="bg-white px-3 py-2.5">
          <p className="text-[11.5px] text-zinc-500">{l}</p>
          <p className="mt-0.5 text-[14px] font-semibold text-zinc-900">{v}</p>
        </div>
      ))}
    </div>
  );

  const analyse = (
    <Section titre="Analyse du score">
      <Jauge valeur={a.score_hybride} seuil={a.seuil} />
      <p className="mt-2 text-[13px] text-zinc-600">
        Score {r.toLocaleString("fr-FR", { maximumFractionDigits: 1 })} fois au-dessus du seuil sur l&apos;échelle logarithmique.
        Seuil {t.lot_id ? "calculé pour le lot de réception" : "repris du dernier lot traité"}.
      </p>
      <dl className="mt-3 grid grid-cols-2 gap-2 text-[13px]">
        <div className="rounded-md bg-zinc-50 px-3 py-2"><dt className="text-[11.5px] text-zinc-500">Isolation Forest</dt><dd className="chiffres font-mono">{a.score_if.toFixed(4)}</dd></div>
        <div className="rounded-md bg-zinc-50 px-3 py-2"><dt className="text-[11.5px] text-zinc-500">Autoencodeur, erreur de reconstruction</dt><dd className="chiffres font-mono">{a.score_ae.toExponential(3)}</dd></div>
      </dl>
    </Section>
  );

  const fonds = (
    <Section titre="Mouvement de fonds">
      <div className="space-y-1.5">
        <Compte titre="Émetteur" compte={t.compte_origine} avant={t.ancien_solde_origine} apres={t.nouveau_solde_origine} />
        <div className="flex justify-center text-[11px] text-zinc-300"><Icone icone={faArrowDown} /></div>
        <Compte titre="Bénéficiaire" compte={t.compte_destination} avant={t.ancien_solde_destination} apres={t.nouveau_solde_destination} />
      </div>
    </Section>
  );

  const historique = (
    <Section titre={`Autres opérations de ${t.compte_origine}`}>
      {a.historique_compte.length === 0 ? (
        <p className="text-[13px] text-zinc-500">Première opération de ce compte reçue par SentiPool.</p>
      ) : (
        <table className="w-full text-[12.5px]">
          <tbody className="divide-y divide-zinc-100">
            {a.historique_compte.map((h, i) => (
              <tr key={i}>
                <td className="py-1.5 text-zinc-500">Pas {h.step}</td>
                <td className="py-1.5">{LIBELLES_TYPE[h.type] ?? h.type}</td>
                <td className="chiffres py-1.5 text-right">{montant(h.montant)}</td>
                <td className="chiffres py-1.5 pl-3 text-right font-mono text-zinc-500">{h.score.toFixed(4)}</td>
                <td className="py-1.5 pl-3 text-right">{h.alerte_id && <span className="text-[11px] font-medium text-red-600">Alerte</span>}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </Section>
  );

  const decision = (
    <Section titre="Décision">
      {cloturee ? (
        <p className="rounded-md bg-zinc-50 px-3 py-2.5 text-[13px] text-zinc-600">Alerte clôturée le {dateComplete(a.cloturee_le!)}.</p>
      ) : (
        <>
          <textarea className="champ" rows={3} placeholder="Note pour le dossier (facultatif)" value={commentaire}
                    onChange={(e) => setCommentaire(e.target.value)} />
          <div className="mt-2.5 flex flex-wrap gap-2">
            {ACTIONS.map((x) => (
              <Bouton key={x.v} variante={x.variante} icone={x.icone} chargement={envoi === x.v} disabled={!!envoi}
                      onClick={() => setAConfirmer(x.v)}>{x.libelle}</Bouton>
            ))}
          </div>
        </>
      )}
      <Dialogue ouvert={!!aConfirmer} titre={aConfirmer ? (ACTIONS.find((x) => x.v === aConfirmer)?.libelle ?? "") : ""}
        onFermer={() => { if (!envoi) setAConfirmer(null); }}
        pied={<><Bouton variante="fantome" disabled={!!envoi} onClick={() => setAConfirmer(null)}>Annuler</Bouton>
          <Bouton variante={aConfirmer === "FRAUDE_CONFIRMEE" ? "danger" : "primaire"} chargement={!!envoi}
            onClick={() => aConfirmer && qualifier(aConfirmer)}>Confirmer</Bouton></>}>
        <div className="space-y-3 text-[13px] text-zinc-600">
          <p>
            Alerte <span className="font-medium text-zinc-900">{t.id_externe ?? a.id.slice(0, 8)}</span>, {LIBELLES_TYPE[t.type] ?? t.type} de{" "}
            <span className="chiffres font-medium text-zinc-900">{montant(t.montant)}</span>.
          </p>
          <p>{aConfirmer === "A_INVESTIGUER"
            ? "L'alerte passe « En cours » et reste ouverte à une décision finale."
            : `L'alerte sera clôturée comme « ${aConfirmer ? LIBELLES_VERDICT[aConfirmer] : ""} ». Cette décision ne pourra plus être modifiée.`}</p>
          {commentaire.trim()
            ? <p className="rounded-md bg-zinc-50 px-3 py-2 text-zinc-700">Note jointe : {commentaire.trim()}</p>
            : <p className="text-zinc-500">Aucune note jointe.</p>}
        </div>
      </Dialogue>
      {a.qualifications.length > 0 && (
        <ol className="mt-4 space-y-3 border-l border-zinc-200 pl-4">
          {[...a.qualifications].reverse().map((q) => (
            <li key={q.id} className="relative text-[13px]">
              <span className="absolute top-1.5 -left-[20.5px] size-2 rounded-full border-2 border-white bg-zinc-400 ring-1 ring-zinc-200" />
              <div className="flex flex-wrap items-center gap-2"><BadgeVerdict verdict={q.verdict} /><span className="font-medium">{q.auteur}</span>
                <span className="text-xs text-zinc-400">{ilYA(q.qualifiee_le)}</span></div>
              {q.commentaire && <p className="mt-1 text-zinc-600">{q.commentaire}</p>}
            </li>
          ))}
        </ol>
      )}
    </Section>
  );

  if (disposition === "page") {
    return (
      <div className="grid gap-5 xl:grid-cols-[1fr_380px]">
        <div className="rounded-lg border border-zinc-200 bg-white px-5 pt-5 shadow-xs">
          {resume}
          <div className="divide-y divide-zinc-100">{analyse}{fonds}{historique}</div>
        </div>
        <div className="h-fit rounded-lg border border-zinc-200 bg-white px-5 shadow-xs">{decision}</div>
      </div>
    );
  }
  return <div className="divide-y divide-zinc-100">{<div className="pb-2">{resume}</div>}{analyse}{decision}{fonds}{historique}</div>;
}
