import type { Metadata } from "next";
import type { ReactNode } from "react";
import "@fontsource-variable/inter/wght.css";
import "./globals.css";

export const metadata: Metadata = {
  title: "ESCALIORA",
  description: "Record consumer complaints, organize evidence and prepare an escalation.",
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="en">
      <body>
        <a className="skip-link" href="#workspace">Skip to workspace</a>
        <header className="masthead">
          <div className="shell mast-inner"><span className="brand-sign" aria-hidden="true"><i/><i/><i/></span>
            <span className="wordmark">ESCALIORA</span><span className="mast-label">Complaint workspace</span>
          </div>
        </header>
        {children}
      </body>
    </html>
  );
}
