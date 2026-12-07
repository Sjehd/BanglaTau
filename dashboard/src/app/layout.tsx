import type { Metadata } from "next";
import { Space_Grotesk, Inter, JetBrains_Mono, Hind_Siliguri } from "next/font/google";
import { withBasePath } from "@/lib/observatory";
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

function resolveMetadataBase(): URL {
  const explicit = process.env.NEXT_PUBLIC_SITE_URL?.trim();
  if (explicit) {
    return new URL(explicit);
  }
  const vercelProd = process.env.VERCEL_PROJECT_PRODUCTION_URL?.trim();
  if (vercelProd) {
    return new URL(vercelProd.startsWith("http") ? vercelProd : `https://${vercelProd}`);
  }
  return new URL("http://localhost:3000");
}

const METADATA_BASE = resolveMetadataBase();
const SITE_URL = new URL(withBasePath("/"), METADATA_BASE).toString();
const OG_IMAGE_PATH = withBasePath("/og-banglatau-v20.png");

export const metadata: Metadata = {
  metadataBase: METADATA_BASE,
  title: "BanglaTau-2000 · v20.0.0 Sovereign AI Evaluation Observatory",
  description:
    "2,071 oracle-verified, policy-bound tasks across 8 synthetic domains and 24 conditions (C0–C23) with MCP+A2A zero-trust, formal trajectory invariants, 10-locale South Asian parity, and Merkle attestations at $0 local API cost.",
  keywords: [
    "BanglaTau",
    "BanglaTau-2000",
    "Bangla LLM benchmark",
    "Banglish AI agents",
    "MCP",
    "A2A",
    "tau-bench",
    "multilingual agent evaluation",
    "policy-rag",
  ],
  alternates: {
    canonical: SITE_URL,
  },
  openGraph: {
    title: "BanglaTau-2000 · v20.0.0 Federated Living Standard Observatory",
    description:
      "2,071 deterministic oracle tasks across 24 conditions (C0–C23) and 27 SHA-256 frozen manifests. Zero fabricated leaderboard scores.",
    url: SITE_URL,
    siteName: "BanglaTau Observatory",
    type: "website",
    images: [
      {
        url: OG_IMAGE_PATH,
        width: 1200,
        height: 630,
        alt: "BanglaTau-2000 v20.0.0 Sovereign AI Evaluation Observatory",
      },
    ],
  },
  twitter: {
    card: "summary_large_image",
    title: "BanglaTau-2000 · v20.0.0 Sovereign AI Evaluation Observatory",
    description:
      "2,071 oracle-verified Bangla, Banglish & South Asian AI agent tasks across C0–C23 at $0 local API cost.",
    images: [OG_IMAGE_PATH],
  },
};

const JSON_LD = {
  "@context": "https://schema.org",
  "@graph": [
    {
      "@type": "SoftwareApplication",
      name: "BanglaTau-2000 Observatory",
      applicationCategory: "DeveloperApplication",
      operatingSystem: "Cross-platform",
      softwareVersion: "20.0.0",
      url: SITE_URL,
      codeRepository: "https://github.com/nurunnobejisan/BanglaTau",
      license: "https://opensource.org/licenses/MIT",
      author: {
        "@type": "Person",
        name: "Nurunnobe Jisan",
        url: "https://github.com/nurunnobejisan",
      },
      description:
        "Executable multilingual AI agent evaluation benchmark and visual observatory spanning 2,071 oracle-verified tasks, 24 conditions (C0-C23), MCP+A2A zero-trust interop, formal trajectory invariants, and Merkle attestations.",
    },
    {
      "@type": "Dataset",
      name: "BanglaTau-2000 Benchmark Tasksets (v1.0-v20.0)",
      version: "20.0.0",
      url: "https://github.com/nurunnobejisan/BanglaTau",
      license: "https://creativecommons.org/licenses/by/4.0/",
      isAccessibleForFree: true,
      description:
        "2,071 synthetic, leakage-audited, SHA-256 frozen evaluation tasks across 8 domains + cross_domain and 24 conditions (C0-C23) in Bangla, Banglish, and South Asian scripts, plus 262 bilingual policy circulars.",
      creator: {
        "@type": "Person",
        name: "Nurunnobe Jisan",
      },
    },
  ],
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
      <body className="font-sans antialiased">
        <script
          type="application/ld+json"
          dangerouslySetInnerHTML={{ __html: JSON.stringify(JSON_LD) }}
        />
        {children}
      </body>
    </html>
  );
}
