import type { Metadata } from "next";
import "@fontsource-variable/inter";
import "@fortawesome/fontawesome-svg-core/styles.css";
import { config } from "@fortawesome/fontawesome-svg-core";
import "./globals.css";
import Fournisseurs from "@/composants/Fournisseurs";
import Cadre from "@/composants/Cadre";

config.autoAddCss = false;

export const metadata: Metadata = {
  title: { default: "SentiPool", template: "%s · SentiPool" },
  description: "Supervision des alertes de fraude transactionnelle",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="fr" suppressHydrationWarning>
      <body suppressHydrationWarning>
        <Fournisseurs>
          <Cadre>{children}</Cadre>
        </Fournisseurs>
      </body>
    </html>
  );
}
