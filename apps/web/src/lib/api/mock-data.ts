import type { Jurisdiction, StatuteDetail } from "./types";

/**
 * Sample data standing in for the real database until apps/api is live.
 * See docs/mvp-tech-spec.md §2 for the real data sources these statutes
 * will eventually come from, and §6 for the human-review gates every field
 * here already assumes have been passed (only "human_reviewed" plain-language
 * summaries and "human_verified" case impacts are modeled — there is no
 * "unreviewed" variant in this app's types at all).
 */

const US: Jurisdiction = { id: "us", level: "federal", name: "United States", abbreviation: "US" };
const TX: Jurisdiction = { id: "tx", level: "state", name: "Texas", abbreviation: "TX" };

export const MOCK_STATUTES: StatuteDetail[] = [
  {
    id: "us-const-amend-iv",
    citation: "U.S. Const. amend. IV",
    heading: "Protection from unreasonable searches and seizures",
    jurisdiction: US,
    topics: ["police"],
    snippet:
      "Police generally need a warrant or a good reason before they can search you, your car, or your home.",
    plainLanguageSummary:
      "The Fourth Amendment says the government can't search you, your home, your car, or your things without a good reason. Most of the time, police need a judge's permission (a \"warrant\") first. There are some exceptions — like if they see something illegal in plain view, or if you say yes to a search.",
    readingGradeLevel: 5.1,
    originalText:
      "The right of the people to be secure in their persons, houses, papers, and effects, against unreasonable searches and seizures, shall not be violated, and no Warrants shall issue, but upon probable cause, supported by Oath or affirmation, and particularly describing the place to be searched, and the persons or things to be seized.",
    sourceUrl: "https://constitution.congress.gov/constitution/amendment-4/",
    effectiveDate: "1791-12-15",
    legalStatus: { statuteStatus: "active", caseImpact: null },
    disparityFindings: [],
  },
  {
    id: "us-code-18-3553",
    citation: "18 U.S.C. § 3553",
    heading: "Factors a federal judge must weigh when sentencing someone",
    jurisdiction: US,
    topics: ["police"],
    snippet:
      "Sets out what a federal judge must consider when deciding how long someone's prison sentence should be.",
    plainLanguageSummary:
      "When a federal judge decides how long someone should go to prison, this law tells the judge what to think about — like how serious the crime was, and making sure similar crimes get similar punishments. Studies have found that, in practice, sentences don't always come out the same for everyone — see the \"Who does this affect\" section below.",
    readingGradeLevel: 5.8,
    originalText:
      "The court, in determining the particular sentence to be imposed, shall consider— (1) the nature and circumstances of the offense and the history and characteristics of the defendant; (2) the need for the sentence imposed— (A) to reflect the seriousness of the offense, to promote respect for the law, and to provide just punishment for the offense...",
    sourceUrl: "https://www.law.cornell.edu/uscode/text/18/3553",
    effectiveDate: "1987-11-01",
    legalStatus: { statuteStatus: "active", caseImpact: null },
    disparityFindings: [
      {
        id: "ussc-2023-demographic-sentencing",
        dimension: "race",
        findingText:
          "In comparable federal cases, Black male defendants received prison sentences 13.4% longer, on average, than white male defendants. The Commission's own analysis notes its statistical model can show that this difference exists, but cannot establish why it exists.",
        sourceName: "U.S. Sentencing Commission",
        sourceUrl: "https://www.ussc.gov/research/research-reports/2023-demographic-differences-federal-sentencing",
        sourceYear: 2023,
        populationStudied:
          "Federal criminal defendants sentenced in U.S. district courts, comparable-offense multivariate analysis.",
      },
    ],
  },
  {
    id: "tx-penal-21-06-struck-down",
    citation: "Tex. Penal Code § 21.06 (as enacted)",
    heading: "Former \"Homosexual Conduct\" criminal statute",
    jurisdiction: TX,
    topics: ["family"],
    snippet:
      "Still printed in the Texas code, but courts have ruled it can't be enforced — a \"zombie law.\"",
    plainLanguageSummary:
      "Texas once had a law making certain private, consensual sexual conduct between adults of the same sex a crime. In 2003, the U.S. Supreme Court ruled this kind of law is unconstitutional. The Texas Legislature never formally erased the text from the printed code, so you may still see it listed — but it cannot legally be enforced.",
    readingGradeLevel: 5.4,
    originalText:
      "(a) A person commits an offense if he engages in deviate sexual intercourse with another individual of the same sex. (b) An offense under this section is a Class C misdemeanor.",
    sourceUrl: "https://statutes.capitol.texas.gov/Docs/PE/htm/PE.21.htm",
    effectiveDate: "1973-01-01",
    legalStatus: {
      statuteStatus: "active",
      caseImpact: {
        caseName: "Lawrence v. Texas",
        caseCitation: "539 U.S. 558",
        court: "Supreme Court of the United States",
        decisionDate: "2003-06-26",
        impactType: "struck_down_whole",
      },
    },
    disparityFindings: [],
  },
  {
    id: "us-code-52-20501",
    citation: "52 U.S.C. § 20501 et seq.",
    heading: "National Voter Registration Act",
    jurisdiction: US,
    topics: ["voting"],
    snippet: "Makes it easier to register to vote, including when getting or renewing a driver's license.",
    plainLanguageSummary:
      "This law, sometimes called the \"Motor Voter\" law, makes it easier for people to register to vote. You can register when you get or renew a driver's license, or by mail. States also have to keep their voter lists accurate and can't remove people from the list just because they didn't vote in an election.",
    readingGradeLevel: 5.6,
    originalText:
      "The purpose of this chapter is to establish procedures that will increase the number of eligible citizens who register to vote in elections for Federal office...",
    sourceUrl: "https://www.law.cornell.edu/uscode/text/52/20501",
    effectiveDate: "1993-05-20",
    legalStatus: { statuteStatus: "active", caseImpact: null },
    disparityFindings: [],
  },
  {
    id: "tx-educ-25-085",
    citation: "Tex. Educ. Code § 25.085",
    heading: "Do I have to go to school? (Compulsory attendance)",
    jurisdiction: TX,
    topics: ["school"],
    snippet: "Yes — most Texas kids ages 6 through 18 have to go to school.",
    plainLanguageSummary:
      "If you live in Texas and you're between 6 and 18 years old, the law says you have to go to school. There are some exceptions, like if you already graduated, or if your parents are legally homeschooling you.",
    readingGradeLevel: 4.3,
    originalText:
      "(a) Unless specifically exempted by Section 25.086, a child who is required to attend school under this section shall attend school... (b) In this section, 'child' means a person who is at least six years of age and who has not yet reached the person's 19th birthday...",
    sourceUrl: "https://statutes.capitol.texas.gov/Docs/ED/htm/ED.25.htm",
    effectiveDate: "1995-05-30",
    legalStatus: { statuteStatus: "active", caseImpact: null },
    disparityFindings: [],
  },
  {
    id: "us-code-29-206",
    citation: "29 U.S.C. § 206",
    heading: "Federal minimum wage",
    jurisdiction: US,
    topics: ["work"],
    snippet: "Sets the lowest hourly wage most employers can legally pay most workers.",
    plainLanguageSummary:
      "This law sets a minimum hourly wage that most employers have to pay most workers. States and cities can set a higher minimum wage, and if they do, employers have to pay the higher amount.",
    readingGradeLevel: 4.9,
    originalText:
      "Every employer shall pay to each of his employees who in any workweek is engaged in commerce or in the production of goods for commerce... wages at the following rates...",
    sourceUrl: "https://www.law.cornell.edu/uscode/text/29/206",
    effectiveDate: "1938-10-24",
    legalStatus: { statuteStatus: "active", caseImpact: null },
    disparityFindings: [],
  },
  {
    id: "us-code-29-2601",
    citation: "29 U.S.C. § 2601 et seq.",
    heading: "Family and Medical Leave Act (FMLA)",
    jurisdiction: US,
    topics: ["family", "work"],
    snippet: "Lets eligible workers take unpaid, job-protected time off for family or medical reasons.",
    plainLanguageSummary:
      "If you work for a large enough employer and have been there long enough, this law lets you take up to 12 weeks of unpaid leave for things like having a baby, adopting a child, or caring for a seriously ill family member — and your job is protected while you're out.",
    readingGradeLevel: 5.3,
    originalText:
      "An eligible employee shall be entitled to a total of 12 workweeks of leave during any 12-month period for one or more of the following: (A) Because of the birth of a son or daughter of the employee and in order to care for such son or daughter...",
    sourceUrl: "https://www.law.cornell.edu/uscode/text/29/2601",
    effectiveDate: "1993-08-05",
    legalStatus: { statuteStatus: "active", caseImpact: null },
    disparityFindings: [],
  },
];

export const MOCK_JURISDICTIONS: Jurisdiction[] = [US, TX];
