import { Guide } from "../guide-content";
import { Footer } from "../landing";
import Link from "next/link";

export default function GuidePage() {
  return (
    <>
      <main id="workspace" tabIndex={-1}>
        <div className="shell guide-return">
          <Link href="/" className="back-link">
            Back to ESCALIORA
          </Link>
        </div>
        <Guide />
      </main>
      <Footer />
    </>
  );
}
