"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { faArrowLeft } from "@fortawesome/free-solid-svg-icons";
import type { AlerteDetail } from "@/lib/api";
import { useApi } from "@/lib/donnees";
import { useAcces } from "@/lib/session";
import DetailAlerte, { EnTeteAlerte } from "@/composants/DetailAlerte";
import Icone from "@/composants/Icone";
import { Squelette } from "@/composants/ui";

export default function PageAlerte() {
  const session = useAcces();
  const { id } = useParams<{ id: string }>();
  const { data } = useApi<AlerteDetail>(session ? `/alerts/${id}` : null);
  if (!session) return null;
  return (
    <div className="animate-entree">
      <Link href="/alertes" className="mb-3 inline-flex items-center gap-2 text-xs text-zinc-500 hover:text-zinc-900">
        <Icone icone={faArrowLeft} className="text-[10px]" />Alertes
      </Link>
      <div className="mb-5">{data ? <EnTeteAlerte a={data} /> : <Squelette className="h-10 w-64" />}</div>
      <DetailAlerte id={id} disposition="page" />
    </div>
  );
}
