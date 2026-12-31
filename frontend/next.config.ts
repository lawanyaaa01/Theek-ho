import type { NextConfig } from "next";

const apiOrigin = process.env.API_ORIGIN || "http://localhost:8000";

const securityHeaders = [
  { key: "X-Content-Type-Options", value: "nosniff" },
  { key: "X-Frame-Options", value: "DENY" },
  { key: "Referrer-Policy", value: "strict-origin-when-cross-origin" },
  { key: "Permissions-Policy", value: "camera=(self), microphone=(), geolocation=(self)" },
  { key: "Strict-Transport-Security", value: "max-age=31536000; includeSubDomains" },
];

const nextConfig: NextConfig = {
  poweredByHeader: false,
  // The browser only ever talks to this site. Vercel passes /api calls on to Render,
  // so the sign-in cookie is first-party and works in every browser.
  rewrites: async () => [{ source: "/api/v1/:path*", destination: `${apiOrigin}/api/v1/:path*` }],
  headers: async () => [{ source: "/:path*", headers: securityHeaders }],
};

export default nextConfig;
