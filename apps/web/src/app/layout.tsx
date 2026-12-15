import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "DrillSense — Drilling Anomaly Analytics",
  description:
    "Physics-informed drilling anomaly detection, operational-state conditioning, and telemetry replay dashboard.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="az" data-theme="dark" suppressHydrationWarning>
      <body className="min-h-screen antialiased">{children}</body>
    </html>
  );
}
