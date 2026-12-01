"use client";

import { SWRConfig } from "swr";
import { chargeur } from "@/lib/donnees";
import { FournisseurSession } from "@/lib/session";
import { FournisseurNotifications } from "./ui";

export default function Fournisseurs({ children }: { children: React.ReactNode }) {
  return (
    <SWRConfig value={{ fetcher: chargeur, dedupingInterval: 2000, errorRetryCount: 2, revalidateOnFocus: true }}>
      <FournisseurSession>
        <FournisseurNotifications>{children}</FournisseurNotifications>
      </FournisseurSession>
    </SWRConfig>
  );
}
