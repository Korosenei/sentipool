"use client";

import { createContext, useCallback, useContext, useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { appel, ecrireSession, lireSession, type Role, type Session } from "./api";

interface ContexteSession {
  session: Session | null;
  pret: boolean;
  connecter: (email: string, motDePasse: string) => Promise<void>;
  deconnecter: () => void;
}

const Contexte = createContext<ContexteSession | null>(null);

export function FournisseurSession({ children }: { children: React.ReactNode }) {
  const [session, setSession] = useState<Session | null>(null);
  const [pret, setPret] = useState(false);
  const router = useRouter();

  useEffect(() => { setSession(lireSession()); setPret(true); }, []);

  const connecter = useCallback(async (email: string, motDePasse: string) => {
    const r = await appel<Session & { type: string }>("/auth/login", {
      method: "POST", body: JSON.stringify({ email, mot_de_passe: motDePasse }),
    });
    const s: Session = { jeton: r.jeton, role: r.role, nom: r.nom };
    ecrireSession(s);
    setSession(s);
    router.push("/");
  }, [router]);

  const deconnecter = useCallback(() => {
    ecrireSession(null);
    // rechargement complet : vide le cache des données de la session précédente
    window.location.href = "/connexion";
  }, []);

  return <Contexte.Provider value={{ session, pret, connecter, deconnecter }}>{children}</Contexte.Provider>;
}

export function useSession(): ContexteSession {
  const c = useContext(Contexte);
  if (!c) throw new Error("useSession hors FournisseurSession");
  return c;
}

/** Redirige vers la connexion si besoin ; renvoie la session quand l'accès est autorisé. */
export function useAcces(roles?: Role[]): Session | null {
  const { session, pret } = useSession();
  const router = useRouter();
  const autorise = !!session && (!roles || roles.includes(session.role));
  useEffect(() => {
    if (!pret) return;
    if (!session) router.replace("/connexion");
    else if (!autorise) router.replace("/");
  }, [pret, session, autorise, router]);
  return autorise ? session : null;
}
