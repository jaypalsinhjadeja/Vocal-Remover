import "./globals.css";
import type { Metadata } from "next";

export const metadata: Metadata = {
  title: "Ultimate Local AI Vocal Remover",
  description: "High-quality, offline-first source separation for vocals and instrumentals.",
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en" className="dark">
      <body className="antialiased min-h-screen bg-background text-zinc-100">
        <div className="fixed inset-0 bg-[radial-gradient(ellipse_at_top,_var(--tw-gradient-stops))] from-brand-dark/10 via-background to-background -z-50" />
        {children}
      </body>
    </html>
  );
}
