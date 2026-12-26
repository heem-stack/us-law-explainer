/**
 * The 50 states, then DC (docs/design-system.md §6.6). `codeUrl` is where the
 * state itself points readers for its laws. It is where we send people when we
 * don't hold a state's laws.
 */
export interface StateEntry {
  code: string;
  name: string;
  codeUrl: string;
}

export const STATES: StateEntry[] = [
  { code: "AL", name: "Alabama", codeUrl: "https://alaleg.gov/" },
  { code: "AK", name: "Alaska", codeUrl: "https://www.akleg.gov/basis/statutes.asp" },
  { code: "AZ", name: "Arizona", codeUrl: "https://www.azleg.gov/arstitle/" },
  { code: "AR", name: "Arkansas", codeUrl: "https://arkleg.state.ar.us/Home/Laws" },
  { code: "CA", name: "California", codeUrl: "https://leginfo.legislature.ca.gov/faces/codes.xhtml" },
  { code: "CO", name: "Colorado", codeUrl: "https://leg.colorado.gov/colorado-revised-statutes" },
  { code: "CT", name: "Connecticut", codeUrl: "https://www.cga.ct.gov/current/pub/titles.htm" },
  { code: "DE", name: "Delaware", codeUrl: "https://delcode.delaware.gov/" },
  { code: "FL", name: "Florida", codeUrl: "https://www.flsenate.gov/Laws/Statutes/" },
  { code: "GA", name: "Georgia", codeUrl: "https://www.legis.ga.gov/legislation/laws" },
  { code: "HI", name: "Hawaii", codeUrl: "https://data.capitol.hawaii.gov/hrsall/" },
  { code: "ID", name: "Idaho", codeUrl: "https://legislature.idaho.gov/statutesrules/idstat/" },
  { code: "IL", name: "Illinois", codeUrl: "https://ilga.gov/legislation/ilcs/ilcs4.asp" },
  { code: "IN", name: "Indiana", codeUrl: "https://iga.in.gov/" },
  { code: "IA", name: "Iowa", codeUrl: "https://www.legis.iowa.gov/law/iowaCode" },
  { code: "KS", name: "Kansas", codeUrl: "https://www.ksrevisor.gov/ksa.html" },
  { code: "KY", name: "Kentucky", codeUrl: "https://apps.legislature.ky.gov/law/statutes/" },
  { code: "LA", name: "Louisiana", codeUrl: "https://www.legis.la.gov/legis/Laws_Toc.aspx?folder=75" },
  { code: "ME", name: "Maine", codeUrl: "https://legislature.maine.gov/statutes/" },
  { code: "MD", name: "Maryland", codeUrl: "https://mgaleg.maryland.gov/" },
  { code: "MA", name: "Massachusetts", codeUrl: "https://malegislature.gov/Laws/GeneralLaws" },
  { code: "MI", name: "Michigan", codeUrl: "https://www.legislature.mi.gov/" },
  { code: "MN", name: "Minnesota", codeUrl: "https://www.revisor.mn.gov/statutes/" },
  { code: "MS", name: "Mississippi", codeUrl: "https://www.sos.ms.gov/communications-publications/mississippi-law" },
  { code: "MO", name: "Missouri", codeUrl: "https://revisor.mo.gov/main/Home.aspx" },
  { code: "MT", name: "Montana", codeUrl: "https://mca.legmt.gov/bills/mca/" },
  { code: "NE", name: "Nebraska", codeUrl: "https://nebraskalegislature.gov/laws/browse-statutes.php" },
  { code: "NV", name: "Nevada", codeUrl: "https://www.leg.state.nv.us/NRS/" },
  { code: "NH", name: "New Hampshire", codeUrl: "https://gc.nh.gov/rsa/html/NHTOC/NHTOC-I.htm" },
  { code: "NJ", name: "New Jersey", codeUrl: "https://njleg.state.nj.us/" },
  { code: "NM", name: "New Mexico", codeUrl: "https://nmonesource.com/" },
  { code: "NY", name: "New York", codeUrl: "https://legislation.nysenate.gov/" },
  { code: "NC", name: "North Carolina", codeUrl: "https://ncleg.gov/Laws/GeneralStatutes" },
  { code: "ND", name: "North Dakota", codeUrl: "https://ndlegis.gov/general-information/north-dakota-century-code" },
  { code: "OH", name: "Ohio", codeUrl: "https://codes.ohio.gov/ohio-revised-code" },
  { code: "OK", name: "Oklahoma", codeUrl: "https://www.oklegislature.gov/osstatuestitle.html" },
  { code: "OR", name: "Oregon", codeUrl: "https://www.oregonlegislature.gov/bills_laws/Pages/ORS.aspx" },
  { code: "PA", name: "Pennsylvania", codeUrl: "https://www.palegis.us/statutes/unconsolidated" },
  { code: "RI", name: "Rhode Island", codeUrl: "https://webserver.rilegislature.gov/Statutes/Statutes.html" },
  { code: "SC", name: "South Carolina", codeUrl: "https://www.scstatehouse.gov/code/statmast.php" },
  { code: "SD", name: "South Dakota", codeUrl: "https://sdlegislature.gov/Statutes/1" },
  { code: "TN", name: "Tennessee", codeUrl: "https://www.tncourts.gov/Tennessee%20Code" },
  { code: "TX", name: "Texas", codeUrl: "https://statutes.capitol.texas.gov/" },
  { code: "UT", name: "Utah", codeUrl: "https://le.utah.gov/" },
  { code: "VT", name: "Vermont", codeUrl: "https://legislature.vermont.gov/statutes" },
  { code: "VA", name: "Virginia", codeUrl: "https://law.lis.virginia.gov/law-library" },
  { code: "WA", name: "Washington", codeUrl: "https://app.leg.wa.gov/RCW/" },
  { code: "WV", name: "West Virginia", codeUrl: "https://code.wvlegislature.gov/" },
  { code: "WI", name: "Wisconsin", codeUrl: "https://docs.legis.wisconsin.gov/statutes" },
  { code: "WY", name: "Wyoming", codeUrl: "https://www.wyoleg.gov/StateStatutes/StatutesConstitution" },
  { code: "DC", name: "District of Columbia", codeUrl: "https://code.dccouncil.gov" },
];

/** We hold no law for these and have no checked link to send people to. */
const TERRITORIES = [
  { code: "AS", name: "American Samoa" },
  { code: "GU", name: "Guam" },
  { code: "MP", name: "Northern Mariana Islands" },
  { code: "PR", name: "Puerto Rico" },
  { code: "VI", name: "U.S. Virgin Islands" },
];

export function findState(code: string): Omit<StateEntry, "codeUrl"> & { codeUrl?: string } | undefined {
  return [...STATES, ...TERRITORIES].find((s) => s.code === code.toUpperCase());
}

/** The name of the territory a search mentions. */
export const territoryIn = (query: string) =>
  TERRITORIES.find((t) => query.toLowerCase().includes(t.name.replace("U.S. ", "").toLowerCase()))?.name;
