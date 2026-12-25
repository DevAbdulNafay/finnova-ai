import type { NextConfig } from "next";

const hosting = process.env.FIREBASE_STATIC === "1";

const nextConfig: NextConfig = {
  poweredByHeader: false,
  // Vercel Services forwards /api requests on the same domain as the UI.
  ...(process.env.VERCEL === "1" && !process.env.NEXT_PUBLIC_API_URL
    ? { env: { NEXT_PUBLIC_API_URL: "/" } }
    : {}),
  ...(hosting ? { output: "export" as const } : {
    cacheComponents: true,
    partialPrefetching: true,
    async headers() {
      return [{
        source: "/:path*",
        headers: [
          { key: "Referrer-Policy", value: "no-referrer" },
          { key: "X-Content-Type-Options", value: "nosniff" },
          { key: "X-Frame-Options", value: "DENY" },
        ],
      }];
    },
  }),
  turbopack: {
    rules: {
      "*.css": {
        loaders: ["@tailwindcss/turbopack"],
        as: "*.css",
      },
    },
  },
};

export default nextConfig;
