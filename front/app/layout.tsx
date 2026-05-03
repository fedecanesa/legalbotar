import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "LegalBot AR — Defensa del Consumidor",
  description: "Asistente legal de Defensa del Consumidor para consumidores finales en Argentina.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="es">
      <body className="min-h-screen antialiased">{children}</body>
    </html>
  );
}
