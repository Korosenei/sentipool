"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { faEnvelope, faLock, faUser } from "@fortawesome/free-solid-svg-icons";
import type { IconDefinition } from "@fortawesome/fontawesome-svg-core";
import { ErreurApi } from "@/lib/api";
import { useSession } from "@/lib/session";
import { Bouton, Erreur } from "@/composants/ui";
import Icone from "@/composants/Icone";

/** Message affiché selon la cause de l'échec : serveur absent ou identifiants refusés. */
function messageErreur(err: unknown): string {
  if (err instanceof ErreurApi) {
    if (err.statut === 0) return "Le serveur SentiPool ne répond pas. Vérifiez que l'API est démarrée.";
    if (err.statut === 401) return "Adresse e-mail ou mot de passe incorrect.";
    return err.message;
  }
  return "Connexion impossible.";
}

/** Champ de saisie précédé d'une icône, comme sur la maquette. */
function ChampIcone({ id, icone, ...reste }: React.InputHTMLAttributes<HTMLInputElement> & { id: string; icone: IconDefinition }) {
  return (
    <div className="flex h-10 overflow-hidden rounded-md border border-zinc-300 bg-white
                    focus-within:border-accent-600 focus-within:ring-3 focus-within:ring-accent-600/15">
      <span className="grid w-10 shrink-0 place-items-center border-r border-zinc-200 bg-zinc-50 text-zinc-500" aria-hidden>
        <Icone icone={icone} />
      </span>
      <input id={id} {...reste}
        className="min-w-0 flex-1 px-3 text-[14px] text-zinc-900 placeholder:text-zinc-400 focus:outline-none" />
    </div>
  );
}

export default function PageConnexion() {
  const { session, pret, connecter } = useSession();
  const router = useRouter();
  const [email, setEmail] = useState("");
  const [motDePasse, setMotDePasse] = useState("");
  const [erreur, setErreur] = useState<string | null>(null);
  const [envoi, setEnvoi] = useState(false);

  // Déjà connecté : inutile de rester ici.
  useEffect(() => { if (pret && session) router.replace("/"); }, [pret, session, router]);

  async function soumettre(e: React.FormEvent) {
    e.preventDefault();
    setErreur(null);
    setEnvoi(true);
    try {
      await connecter(email.trim(), motDePasse);
    } catch (err) {
      setErreur(messageErreur(err));
      setEnvoi(false);
    }
  }

  return (
    <main className="grid min-h-dvh place-items-center bg-zinc-100 px-4 py-12">
      <div className="w-full max-w-sm">
        <div className="relative rounded-lg border border-zinc-200 bg-white px-6 pt-12 pb-6 shadow-sm">
          <span className="absolute -top-8 left-1/2 grid size-16 -translate-x-1/2 place-items-center rounded-full
                           border-4 border-zinc-100 bg-accent-700 text-2xl text-white" aria-hidden>
            <Icone icone={faUser} />
          </span>

          <h1 className="text-center text-lg font-semibold text-zinc-900">SentiPool</h1>
          <p className="mb-6 text-center text-[13px] text-zinc-500">Connectez-vous pour accéder aux alertes.</p>

          {erreur && <Erreur message={erreur} />}

          <form onSubmit={soumettre} className="space-y-4">
            <div>
              <label htmlFor="email" className="sr-only">Adresse e-mail</label>
              <ChampIcone id="email" icone={faEnvelope} type="email" autoComplete="username" required autoFocus
                placeholder="Adresse e-mail" value={email} onChange={(e) => setEmail(e.target.value)} />
            </div>
            <div>
              <label htmlFor="mdp" className="sr-only">Mot de passe</label>
              <ChampIcone id="mdp" icone={faLock} type="password" autoComplete="current-password" required
                placeholder="Mot de passe" value={motDePasse} onChange={(e) => setMotDePasse(e.target.value)} />
            </div>
            <Bouton type="submit" variante="primaire" chargement={envoi} className="h-10 w-full">
              Se connecter
            </Bouton>
          </form>
        </div>
        <p className="mt-4 text-center text-xs text-zinc-500">
          Mot de passe oublié : contactez votre administrateur.
        </p>
      </div>
    </main>
  );
}
