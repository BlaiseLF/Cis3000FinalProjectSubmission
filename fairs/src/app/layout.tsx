import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "FAIRS",
  description: "CIS 3000 Final Project",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
