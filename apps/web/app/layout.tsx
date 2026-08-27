import type { Metadata } from "next";
import type { ReactNode } from "react";
import "./globals.css";
import { Sidebar } from "@/components/Sidebar";

export const metadata: Metadata = { title: "RAGBench", description: "RAG evaluation and experimentation laboratory" };
export default function RootLayout({children}:{children:ReactNode}) {
  return <html lang="en"><body><div className="shell"><Sidebar/><main>{children}</main></div></body></html>;
}
