import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  // Finish the title, description and canonical address before sending the
  // page, so they are in <head> for every reader. By default Next sends them
  // late, in <body>, to all but a short list of crawlers.
  htmlLimitedBots: /.*/,
  // Cache Components (Next 16's new default caching model) requires every
  // dynamic data access to be explicitly wrapped in Suspense or "use cache".
  // Left off for now since this app reads from an in-memory mock API
  // client (see src/lib/api/client.ts) rather than a real cached data
  // source — revisit once apps/api is live and real caching semantics
  // matter.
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

import('@opennextjs/cloudflare').then(m => m.initOpenNextCloudflareForDev());
