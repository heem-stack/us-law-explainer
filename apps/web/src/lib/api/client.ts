import type { LawExplainerApiClient } from "./types";
import { mockApiClient } from "./mock-client";
import { realApiClient } from "./real-client";

/**
 * The single place pages/components get an API client from.
 *
 * apps/api is now live (see docs/infra-deployment.md) -- when
 * NEXT_PUBLIC_API_BASE_URL is set, every page uses the real client against
 * real ingested data. When it's unset (e.g. a contributor running the
 * frontend alone with no backend to point at), this falls back to the mock
 * client so local dev still works -- the DemoDataBanner component covers
 * that case explicitly so a visitor is never misled either way.
 */
export const apiClient: LawExplainerApiClient = process.env.NEXT_PUBLIC_API_BASE_URL
  ? realApiClient
  : mockApiClient;

export type { LawExplainerApiClient } from "./types";
export * from "./types";
