/**
 * The 50 states + DC, grouped by U.S. Census region, for the jurisdiction
 * picker. County/city are explicitly out of scope for MVP
 * (docs/mvp-tech-spec.md §1.2) — this list stops at the state level.
 */

export interface StateEntry {
  code: string;
  name: string;
}

export interface Region {
  name: string;
  states: StateEntry[];
}

export const US_REGIONS: Region[] = [
  {
    name: "Northeast",
    states: [
      { code: "CT", name: "Connecticut" },
      { code: "ME", name: "Maine" },
      { code: "MA", name: "Massachusetts" },
      { code: "NH", name: "New Hampshire" },
      { code: "NJ", name: "New Jersey" },
      { code: "NY", name: "New York" },
      { code: "PA", name: "Pennsylvania" },
      { code: "RI", name: "Rhode Island" },
      { code: "VT", name: "Vermont" },
    ],
  },
  {
    name: "Midwest",
    states: [
      { code: "IL", name: "Illinois" },
      { code: "IN", name: "Indiana" },
      { code: "IA", name: "Iowa" },
      { code: "KS", name: "Kansas" },
      { code: "MI", name: "Michigan" },
      { code: "MN", name: "Minnesota" },
      { code: "MO", name: "Missouri" },
      { code: "NE", name: "Nebraska" },
      { code: "ND", name: "North Dakota" },
      { code: "OH", name: "Ohio" },
      { code: "SD", name: "South Dakota" },
      { code: "WI", name: "Wisconsin" },
    ],
  },
  {
    name: "South",
    states: [
      { code: "AL", name: "Alabama" },
      { code: "AR", name: "Arkansas" },
      { code: "DE", name: "Delaware" },
      { code: "DC", name: "District of Columbia" },
      { code: "FL", name: "Florida" },
      { code: "GA", name: "Georgia" },
      { code: "KY", name: "Kentucky" },
      { code: "LA", name: "Louisiana" },
      { code: "MD", name: "Maryland" },
      { code: "MS", name: "Mississippi" },
      { code: "NC", name: "North Carolina" },
      { code: "OK", name: "Oklahoma" },
      { code: "SC", name: "South Carolina" },
      { code: "TN", name: "Tennessee" },
      { code: "TX", name: "Texas" },
      { code: "VA", name: "Virginia" },
      { code: "WV", name: "West Virginia" },
    ],
  },
  {
    name: "West",
    states: [
      { code: "AK", name: "Alaska" },
      { code: "AZ", name: "Arizona" },
      { code: "CA", name: "California" },
      { code: "CO", name: "Colorado" },
      { code: "HI", name: "Hawaii" },
      { code: "ID", name: "Idaho" },
      { code: "MT", name: "Montana" },
      { code: "NV", name: "Nevada" },
      { code: "NM", name: "New Mexico" },
      { code: "OR", name: "Oregon" },
      { code: "UT", name: "Utah" },
      { code: "WA", name: "Washington" },
      { code: "WY", name: "Wyoming" },
    ],
  },
];

export const ALL_STATES: StateEntry[] = US_REGIONS.flatMap((r) => r.states);

/**
 * States A-Z, with DC listed last rather than interleaved alphabetically —
 * matches the jurisdiction-picker ordering in docs/design-system.md §6.6
 * ("Federal, then states alphabetically, then DC").
 */
export const STATES_ALPHABETICAL_THEN_DC: StateEntry[] = [
  ...ALL_STATES.filter((s) => s.code !== "DC").sort((a, b) => a.name.localeCompare(b.name)),
  ...ALL_STATES.filter((s) => s.code === "DC"),
];

export function stateNameForCode(code: string): string | undefined {
  const normalized = code.toUpperCase();
  return ALL_STATES.find((s) => s.code === normalized)?.name;
}
