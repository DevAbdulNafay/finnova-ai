import type { Metadata } from "next";
import type { ReactNode } from "react";
import "./globals.css";

import { AuthProvider } from "@/lib/auth-context";
import { CopyProvider } from "@/lib/copy";
import { HostingPreview } from "@/components/hosting-preview";

export const metadata: Metadata = {
  title: "Client Translator — Smart Financial Memos",
  description: "Numbers-locked financial memos that turn an accountant's reports into clear client decisions.",
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="en">
      <body>
        <AuthProvider>
          {process.env.NEXT_PUBLIC_ACCOUNT_PREVIEW === "1"
            ? <HostingPreview />
            : <CopyProvider>{children}</CopyProvider>}
        </AuthProvider>
      </body>
    </html>
  );
}
