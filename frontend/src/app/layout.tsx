import type { Metadata } from "next";
import "@livekit/components-styles";
import "./globals.css";

export const metadata: Metadata = {
  title: "MIRA — Memory Intelligence & Response Assistant",
  description: "Your Memory. Your Intelligence. Your Personal Assistant.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en" className="dark" suppressHydrationWarning>
      <body
        className="antialiased min-h-screen bg-[#050811] text-zinc-100"
        suppressHydrationWarning
      >
        {children}
      </body>
    </html>
  );
}
