import { FontAwesomeIcon } from "@fortawesome/react-fontawesome";
import type { IconDefinition } from "@fortawesome/fontawesome-svg-core";
import clsx from "clsx";

/** Icône Font Awesome à largeur fixe, alignée sur le texte. */
export default function Icone({ icone, className, spin }: { icone: IconDefinition; className?: string; spin?: boolean }) {
  return <FontAwesomeIcon icon={icone} fixedWidth spin={spin} className={clsx("shrink-0", className)} />;
}
