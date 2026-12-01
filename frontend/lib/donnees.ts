"use client";

import useSWR, { preload, type SWRConfiguration } from "swr";
import { appel } from "./api";

export const chargeur = <T,>(chemin: string) => appel<T>(chemin);

/**
 * Lecture d'une route de l'API avec cache : une page déjà visitée s'affiche immédiatement
 * avec les données en mémoire, puis se met à jour en arrière-plan.
 */
export function useApi<T>(chemin: string | null, options: SWRConfiguration = {}) {
  return useSWR<T>(chemin, chargeur, { keepPreviousData: true, ...options });
}

/** Précharge une route (survol d'un lien) pour que la page suivante s'ouvre sans attente. */
export const precharger = (chemin: string) => { preload(chemin, chargeur).catch(() => undefined); };
