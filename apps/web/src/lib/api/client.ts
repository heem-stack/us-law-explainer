import type { LawExplainerApiClient } from "./types";
import { mockApiClient } from "./mock-client";

/**
 * The single place pages/components get an API client from. Swap this for
 * a real `fetch`-based implementation of `LawExplainerApiClient` (hitting
 * the endpoints in docs/mvp-tech-spec.md §8) once apps/api is live — no
 * page or component needs to change, since they only ever import
 * `apiClient` from here and depend on the `LawExplainerApiClient` type.
 */
export const apiClient: LawExplainerApiClient = mockApiClient;

export type { LawExplainerApiClient } from "./types";
export * from "./types";
