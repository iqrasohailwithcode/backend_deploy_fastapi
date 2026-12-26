import type { Metadata, Viewport } from "next";
import type { ReactNode } from "react";

import "./globals.css";

export const metadata: Metadata = {
  title: "Next.js + FastAPI AI Starter",
  description:
    "A production-hardened Next.js chat interface and live FastAPI inspector, powered by Groq (Llama 3.3 70B) and the OpenAI Agents SDK.",
};

export const viewport: Viewport = {
  themeColor: "#0B0E13",
  colorScheme: "dark",
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
