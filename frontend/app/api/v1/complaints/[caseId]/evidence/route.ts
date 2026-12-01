import { NextResponse } from "next/server";
import { forwardEvidenceUpload } from "../../../../../../lib/evidence-upload";

export const runtime = "nodejs";

type RouteContext = { params: Promise<{ caseId: string }> };

export async function POST(request: Request, { params }: RouteContext) {
  const { caseId } = await params;
  const origin = process.env.INTERNAL_API_ORIGIN ?? "http://localhost:8000";
  const destination = new URL(`/api/v1/complaints/${encodeURIComponent(caseId)}/evidence`, origin);
  return forwardEvidenceUpload(request, destination, process.env.MAX_EVIDENCE_BYTES);
}

// Next handles this pathname before fallback rewrites. Listing still uses the private API.
export async function GET(request: Request, { params }: RouteContext) {
  const { caseId } = await params;
  const origin = process.env.INTERNAL_API_ORIGIN ?? "http://localhost:8000";
  const destination = new URL(`/api/v1/complaints/${encodeURIComponent(caseId)}/evidence`, origin);
  destination.search = new URL(request.url).search;
  const headers = new Headers();
  const cookie = request.headers.get("cookie");
  if (cookie !== null) headers.set("cookie", cookie);
  try {
    const response = await fetch(destination, { headers, redirect: "error", cache: "no-store", signal: request.signal });
    return new Response(response.body, {
      status: response.status,
      headers: {
        "Cache-Control": "no-store",
        "Content-Type": response.headers.get("content-type") ?? "application/json",
      },
    });
  } catch {
    return NextResponse.json({ detail: "Evidence list is temporarily unavailable. Try again." }, {
      status: 503, headers: { "Cache-Control": "no-store" },
    });
  }
}
