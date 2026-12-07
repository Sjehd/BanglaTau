import type { Metadata } from "next";
import { Space_Grotesk, Inter, JetBrains_Mono, Hind_Siliguri } from "next/font/google";
import "./globals.css";

const spaceGrotesk = Space_Grotesk({
  subsets: ["latin"],
  variable: "--font-space-grotesk",
  display: "swap",
});

const inter = Inter({
  subsets: ["latin"],
  variable: "--font-inter",
  display: "swap",
});

const jetbrainsMono = JetBrains_Mono({
  subsets: ["latin"],
  variable: "--font-jetbrains-mono",
  display: "swap",
});

const hindSiliguri = Hind_Siliguri({
  subsets: ["bengali", "latin"],
  weight: ["400", "500", "600", "700"],
  variable: "--font-hind-siliguri",
  display: "swap",
});

export const metadata: Metadata = {
  title: "BanglaTau-2000 · v20.0.0 Sovereign AI Evaluation Observatory",
  description:
    "2,071 oracle-verified, policy-bound tasks across 8 synthetic domains & C0–C23 with MCP+A2A zero-trust, formal trajectory invariants, 10-locale South Asian parity, and Merkle attestations.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html
      lang="en"
      className={`${spaceGrotesk.variable} ${inter.variable} ${jetbrainsMono.variable} ${hindSiliguri.variable}`}
    >
      <body className="font-sans antialiased">{children}</body>
    </html>
  );
}
