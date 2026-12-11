import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "AIClipping — Turn long videos into standout moments",
  description: "A local-first AI clipping studio with Urdu subtitles.",
};

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
