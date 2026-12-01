"use client";

import { useState } from "react";
import clsx from "clsx";
import { faCopy, faKey, faPlus, faUserPlus } from "@fortawesome/free-solid-svg-icons";
import { appel, dateHeure, type CleApi, type Role, type Utilisateur } from "@/lib/api";
import { useApi } from "@/lib/donnees";
import { useAcces } from "@/lib/session";
import { Badge } from "@/composants/Badge";
import Icone from "@/composants/Icone";
import { Bouton, Carte, Dialogue, EnTetePage, Erreur, Squelette, useNotifier } from "@/composants/ui";

const VIDE = { nom: "", email: "", mot_de_passe: "", role: "ANALYSTE" as Role };
const th = "h-9 px-4 text-left text-[11.5px] font-medium text-zinc-500";

export default function Acces() {
  const session = useAcces(["ADMINISTRATEUR"]);
  const notifier = useNotifier();
  const { data: comptes, mutate: majComptes, error } = useApi<Utilisateur[]>(session ? "/users" : null);
  const { data: cles, mutate: majCles } = useApi<CleApi[]>(session ? "/api-keys" : null);
  const [dialogue, setDialogue] = useState<"compte" | "cle" | null>(null);
  const [nouveau, setNouveau] = useState(VIDE);
  const [libelle, setLibelle] = useState("");
  const [cleCreee, setCleCreee] = useState<string | null>(null);
  const [envoi, setEnvoi] = useState(false);
  const [erreurDialogue, setErreurDialogue] = useState<string | null>(null);
  // Action sensible en attente de confirmation (désactivation d'un compte, révocation d'une clé).
  const [aConfirmer, setAConfirmer] = useState<{ titre: string; texte: string; libelle: string; action: () => Promise<unknown>; message: string } | null>(null);
  const [confirmation, setConfirmation] = useState(false);
  async function confirmer() {
    if (!aConfirmer) return;
    setConfirmation(true);
    const ok = await executer(aConfirmer.action, aConfirmer.message);
    setConfirmation(false);
    if (ok) setAConfirmer(null);
  }

  async function executer(action: () => Promise<unknown>, message: string) {
    try { await action(); notifier(message); return true; }
    catch (e) { notifier(e instanceof Error ? e.message : "Erreur", "erreur"); return false; }
  }
  const fermer = () => { setDialogue(null); setErreurDialogue(null); setCleCreee(null); setNouveau(VIDE); setLibelle(""); };

  async function creerCompte(e: React.FormEvent) {
    e.preventDefault(); setEnvoi(true); setErreurDialogue(null);
    try {
      await appel("/users", { method: "POST", body: JSON.stringify(nouveau) });
      await majComptes(); notifier(`Compte ${nouveau.email} créé.`); fermer();
    } catch (err) { setErreurDialogue(err instanceof Error ? err.message : "Erreur"); }
    finally { setEnvoi(false); }
  }
  async function creerCle(e: React.FormEvent) {
    e.preventDefault(); setEnvoi(true); setErreurDialogue(null);
    try {
      const c = await appel<CleApi>("/api-keys", { method: "POST", body: JSON.stringify({ libelle }) });
      setCleCreee(c.cle ?? null); await majCles();
    } catch (err) { setErreurDialogue(err instanceof Error ? err.message : "Erreur"); }
    finally { setEnvoi(false); }
  }

  if (!session) return null;
  const initiales = (nom: string) => nom.split(/\s+/).map((m) => m[0]).join("").slice(0, 2).toUpperCase();

  return (
    <div className="animate-entree space-y-5">
      <EnTetePage titre="Accès" description="Comptes des analystes et clés des systèmes autorisés à envoyer des transactions." />
      {error && <Erreur message={error.message} />}

      <Carte titre="Comptes" corps={false} actions={<Bouton taille="petit" icone={faUserPlus} onClick={() => setDialogue("compte")}>Nouveau compte</Bouton>}>
        <div className="overflow-x-auto">
        <table className="w-full text-[13px]">
          <thead className="border-b border-zinc-200 bg-zinc-50/70"><tr><th className={th}>Nom</th><th className={clsx(th, "hidden md:table-cell")}>Rôle</th><th className={th}>État</th><th className={clsx(th, "hidden md:table-cell")}>Créé le</th><th className={th}><span className="sr-only">Actions</span></th></tr></thead>
          <tbody className="divide-y divide-zinc-100">
            {!comptes && [1, 2].map((i) => <tr key={i}><td colSpan={5} className="px-4 py-3"><Squelette className="h-5" /></td></tr>)}
            {comptes?.map((u) => (
              <tr key={u.id}>
                <td className="px-4 py-2.5">
                  <div className="flex items-center gap-3">
                    <span className="grid size-7 place-items-center rounded-full bg-zinc-100 text-[11px] font-semibold text-zinc-600">{initiales(u.nom)}</span>
                    <div className="min-w-0"><p className="font-medium">{u.nom}</p><p className="truncate text-xs text-zinc-500">{u.email}</p>
                      <p className="text-xs text-zinc-500 md:hidden">{u.role === "ADMINISTRATEUR" ? "Administrateur" : "Analyste"}</p></div>
                  </div>
                </td>
                <td className="hidden px-4 py-2.5 text-zinc-700 md:table-cell">{u.role === "ADMINISTRATEUR" ? "Administrateur" : "Analyste"}</td>
                <td className="px-4 py-2.5">{u.actif ? <Badge ton="vert">Actif</Badge> : <Badge>Désactivé</Badge>}</td>
                <td className="hidden px-4 py-2.5 whitespace-nowrap text-zinc-500 md:table-cell">{dateHeure(u.cree_le)}</td>
                <td className="px-4 py-2.5 text-right">
                  {(() => {
                    const basculer = async () => {
                      await appel(`/users/${u.id}`, { method: "PATCH", body: JSON.stringify({ actif: !u.actif }) }); await majComptes();
                    };
                    return u.actif ? (
                      <Bouton taille="petit" variante="fantome" onClick={() => setAConfirmer({
                        titre: "Désactiver le compte", libelle: "Désactiver", action: basculer, message: `${u.nom} (${u.email}) désactivé.`,
                        texte: `${u.nom} (${u.email}) ne pourra plus se connecter. Ses décisions passées sont conservées. Le compte pourra être réactivé.`,
                      })}>Désactiver</Bouton>
                    ) : (
                      <Bouton taille="petit" variante="fantome" onClick={() => executer(basculer, `${u.nom} (${u.email}) réactivé.`)}>Réactiver</Bouton>
                    );
                  })()}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
        </div>
      </Carte>

      <Carte titre="Clés d'API" description="Chaque système source s'authentifie avec l'en-tête X-API-Key." corps={false}
        actions={<Bouton taille="petit" icone={faPlus} onClick={() => setDialogue("cle")}>Nouvelle clé</Bouton>}>
        <div className="overflow-x-auto">
        <table className="w-full text-[13px]">
          <thead className="border-b border-zinc-200 bg-zinc-50/70"><tr><th className={th}>Système source</th><th className={th}>État</th><th className={clsx(th, "hidden md:table-cell")}>Créée le</th><th className={th}><span className="sr-only">Actions</span></th></tr></thead>
          <tbody className="divide-y divide-zinc-100">
            {cles?.map((c) => (
              <tr key={c.id}>
                <td className="px-4 py-2.5"><span className="flex items-center gap-2.5 font-medium"><Icone icone={faKey} className="text-xs text-zinc-400" />{c.libelle}</span>
                  <p className="pl-[22px] text-xs text-zinc-500 md:hidden">Créée le {dateHeure(c.cree_le)}</p></td>
                <td className="px-4 py-2.5">{c.active ? <Badge ton="vert">Active</Badge> : <Badge ton="rouge">Révoquée</Badge>}</td>
                <td className="hidden px-4 py-2.5 whitespace-nowrap text-zinc-500 md:table-cell">{dateHeure(c.cree_le)}</td>
                <td className="px-4 py-2.5 text-right">
                  {c.active && <Bouton taille="petit" variante="fantome" className="text-red-600 hover:text-red-700" onClick={() => setAConfirmer({
                    titre: "Révoquer la clé", libelle: "Révoquer", message: `Clé « ${c.libelle} » révoquée.`,
                    texte: `Le système « ${c.libelle} » (clé créée le ${dateHeure(c.cree_le)}) ne pourra plus envoyer de transactions. Une clé révoquée ne peut pas être réactivée : il faudra en créer une nouvelle.`,
                    action: async () => { await appel(`/api-keys/${c.id}`, { method: "DELETE" }); await majCles(); },
                  })}>Révoquer</Bouton>}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
        </div>
      </Carte>

      <Dialogue ouvert={!!aConfirmer} titre={aConfirmer?.titre ?? ""} onFermer={() => setAConfirmer(null)}
        pied={<><Bouton variante="fantome" onClick={() => setAConfirmer(null)}>Annuler</Bouton>
          <Bouton variante="danger" onClick={confirmer} chargement={confirmation}>{aConfirmer?.libelle}</Bouton></>}>
        <p className="text-[13px] text-zinc-600">{aConfirmer?.texte}</p>
      </Dialogue>

      <Dialogue ouvert={dialogue === "compte"} titre="Nouveau compte" onFermer={fermer}
        pied={<><Bouton variante="fantome" onClick={fermer}>Annuler</Bouton><Bouton variante="primaire" type="submit" form="form-compte" chargement={envoi}>Créer le compte</Bouton></>}>
        {erreurDialogue && <Erreur message={erreurDialogue} />}
        <form id="form-compte" onSubmit={creerCompte} className="space-y-3">
          <div><label className="etiquette">Nom complet</label><input className="champ" required value={nouveau.nom} onChange={(e) => setNouveau({ ...nouveau, nom: e.target.value })} autoFocus /></div>
          <div><label className="etiquette">Adresse e-mail</label><input className="champ" type="email" required value={nouveau.email} onChange={(e) => setNouveau({ ...nouveau, email: e.target.value })} /></div>
          <div className="grid grid-cols-2 gap-3">
            <div><label className="etiquette">Mot de passe</label><input className="champ" type="password" minLength={8} required value={nouveau.mot_de_passe} onChange={(e) => setNouveau({ ...nouveau, mot_de_passe: e.target.value })} /></div>
            <div><label className="etiquette">Rôle</label>
              <select className="champ" value={nouveau.role} onChange={(e) => setNouveau({ ...nouveau, role: e.target.value as Role })}>
                <option value="ANALYSTE">Analyste</option><option value="ADMINISTRATEUR">Administrateur</option>
              </select></div>
          </div>
          <p className="text-xs text-zinc-500">8 caractères minimum. Le mot de passe est transmis à l&apos;intéressé par vos soins.</p>
        </form>
      </Dialogue>

      <Dialogue ouvert={dialogue === "cle"} titre={cleCreee ? "Clé créée" : "Nouvelle clé d'API"} onFermer={fermer}
        pied={cleCreee ? <Bouton variante="primaire" onClick={fermer}>Terminé</Bouton> :
          <><Bouton variante="fantome" onClick={fermer}>Annuler</Bouton><Bouton variante="primaire" type="submit" form="form-cle" chargement={envoi}>Créer la clé</Bouton></>}>
        {erreurDialogue && <Erreur message={erreurDialogue} />}
        {cleCreee ? (
          <div>
            <p className="mb-3 text-[13px] text-zinc-600">Copiez cette clé maintenant. Elle ne sera plus affichée.</p>
            <div className="flex items-center gap-2 rounded-md border border-zinc-200 bg-zinc-50 p-2">
              <code className="flex-1 truncate px-1 font-mono text-[12.5px]">{cleCreee}</code>
              <Bouton taille="petit" icone={faCopy} onClick={() => { navigator.clipboard?.writeText(cleCreee); notifier("Clé copiée."); }}>Copier</Bouton>
            </div>
          </div>
        ) : (
          <form id="form-cle" onSubmit={creerCle}>
            <label className="etiquette">Nom du système source</label>
            <input className="champ" required value={libelle} onChange={(e) => setLibelle(e.target.value)} placeholder="Plateforme mobile money" autoFocus />
          </form>
        )}
      </Dialogue>
    </div>
  );
}
