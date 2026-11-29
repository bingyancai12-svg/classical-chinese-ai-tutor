import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "典籍智境｜AI 文學角色互動與高中學測國文學習系統",
  description:
    "以《史記·鴻門宴》為示範，結合原典錨定、逐幕認知隔離 Multi-Agent 與高中學測素養檢核的互動學習平台。",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="zh-Hant">
      <body className="min-h-screen antialiased">{children}</body>
    </html>
  );
}
