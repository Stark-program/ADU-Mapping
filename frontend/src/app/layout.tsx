import type { Metadata } from "next";
import { Geist, Geist_Mono } from "next/font/google";
import "./globals.css";

const geistSans = Geist({
  variable: "--font-geist-sans",
  subsets: ["latin"],
});

const geistMono = Geist_Mono({
  variable: "--font-geist-mono",
  subsets: ["latin"],
});

export const metadata: Metadata = {
  title: "ADU Marketing Tool",
  description: "Find ADU-eligible properties and generate leads for contractors",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html
      lang="en"
      className={`${geistSans.variable} ${geistMono.variable} h-full antialiased`}
    >
      <body className="min-h-full flex flex-col bg-gray-950 text-gray-100">
        <nav className="bg-gray-900 border-b border-gray-800 px-6 py-3 flex items-center gap-6">
          <a href="/" className="text-lg font-semibold text-blue-400">ADU Tool</a>
          <a href="/scans" className="text-sm text-gray-400 hover:text-gray-100">Scans</a>
          <a href="/properties" className="text-sm text-gray-400 hover:text-gray-100">Properties</a>
        </nav>
        <main className="flex-1">{children}</main>
      </body>
    </html>
  );
}
