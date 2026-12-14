import type { Metadata, Viewport } from "next";
import { IBM_Plex_Mono, Schibsted_Grotesk } from "next/font/google";
import "./globals.css";

const sans = Schibsted_Grotesk({ subsets: ["latin"], variable: "--font-sans" });
const mono = IBM_Plex_Mono({ subsets: ["latin"], weight: ["400"], variable: "--font-mono" });

export const metadata: Metadata = {
  title: "CoDi Gateway para Shopify en producción",
  description: "Compra de prueba real: un pedido de Shopify pagado con CoDi.",
};

export const viewport: Viewport = { colorScheme: "light", themeColor: "#b79cf5" };

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="es-MX" className={`${sans.variable} ${mono.variable}`}>
      <body>{children}</body>
    </html>
  );
}
