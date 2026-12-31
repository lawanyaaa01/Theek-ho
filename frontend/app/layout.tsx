import type { Metadata, Viewport } from "next";
import type { ReactNode } from "react";
import { RememberedTextSize } from "@/components/text-size";
import { SessionProvider } from "@/lib/session";
import { site } from "@/lib/site";
import "./globals.css";

export const metadata: Metadata = {
  title: { default: site.name, template: `%s, ${site.name}` },
  description: site.tagline,
};
export const viewport: Viewport = { themeColor: "#ffb91d" };

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="en">
      <body>
        <RememberedTextSize />
        <SessionProvider>{children}</SessionProvider>
      </body>
    </html>
  );
}
