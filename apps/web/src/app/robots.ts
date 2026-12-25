import type { MetadataRoute } from "next";
import { SITE_URL } from "@/lib/site";

/** Nothing is blocked: a blocked page's "don't list this" would never be read. */
export default function robots(): MetadataRoute.Robots {
  return { rules: { userAgent: "*", allow: "/" }, sitemap: `${SITE_URL}/sitemap.xml` };
}
