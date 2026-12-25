import { mockApiClient } from "./mock-client";
import { realApiClient } from "./real-client";
import type { LawExplainerApiClient } from "./types";

/**
 * Without NEXT_PUBLIC_API_BASE_URL the site runs on a few built-in sample
 * laws, so the frontend can be worked on alone. SiteNotice says so on every
 * page when that is the case.
 */
export const usingSampleData = !process.env.NEXT_PUBLIC_API_BASE_URL;

export const apiClient: LawExplainerApiClient = usingSampleData ? mockApiClient : realApiClient;
