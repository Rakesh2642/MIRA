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
        className="antialiased min-h-screen bg-[#080613] text-[#F7F4FF] selection:bg-violet-500/35 selection:text-white"
        suppressHydrationWarning
      >
        {children}
      </body>
    </html>
  );
}
