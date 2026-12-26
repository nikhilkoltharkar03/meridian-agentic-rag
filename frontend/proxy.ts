import { NextResponse } from "next/server";
import type { NextRequest } from "next/server";

/**
 * Next.js 16 request proxy (replaces legacy middleware.ts).
 * Attaches lightweight security headers without blocking local API calls.
 */
export function proxy(request: NextRequest) {
  const response = NextResponse.next();
  response.headers.set("X-Frame-Options", "DENY");
  response.headers.set("X-Content-Type-Options", "nosniff");
  response.headers.set("Referrer-Policy", "strict-origin-when-cross-origin");
  response.headers.set("X-Meridian-Path", request.nextUrl.pathname);
  return response;
}

export const config = {
  matcher: ["/((?!_next/static|_next/image|favicon.ico).*)"],
};
