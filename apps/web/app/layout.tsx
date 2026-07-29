import type { Metadata } from "next";
import { applicationName } from "@/lib/config";
import "./globals.css";

export const metadata: Metadata = {
  title: applicationName,
  description: "Development status dashboard",
};

export default function RootLayout({
  children,
}: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="en" suppressHydrationWarning>
      <body>{children}</body>
    </html>
  );
}
