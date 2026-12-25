const LOCAL_WORDS = /\b(county|counties|city|cities|town|township|village|borough|parish|municipal|ordinances?)\b/i;

/** Whether a search seems to be about county or city law, which we don't hold. */
export const looksLocal = (query: string) => LOCAL_WORDS.test(query);
