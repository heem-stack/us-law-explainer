"""Tells which everyday topics a question is about, and the main laws on them.

People tell stories: "My landlord says the pipes are my problem", "Bosses
withholding final check". No law says it that way, and a search for the words
finds hundreds of sections that merely share some of them. So each topic lists
the ideas that give it away, and `main_laws.json` lists each state's main law
on it. Those laws lead the results, in front of whatever else is found.

An idea is a few terms that must all be said, in any order. In a term, | means
or, * any ending, _ the next word, and @NAME one of the word lists below.

The laws were each looked up in our own copy, and their heading or text checked
to be on the topic, on 2026-12-26. A law we do not hold is left out.
`scripts/check_search.py` asks for every line."""

import json
import re
from functools import cache
from pathlib import Path

# topic -> state -> citations, the main law first
STATE_LAWS: dict[str, dict[str, list[str]]] = json.loads(Path(__file__).with_name("main_laws.json").read_text("utf-8"))

_LISTS = {
    "LL": "landlord*|landlady|lessor*|property_manager*|slumlord*|property_manage*|apartment_manage*|apartment_complex|leasing_office|property_owner",
    "TT": "tenant*|renter*|subleaser*|subtenant*|sublessee*|roommate*|lodger*|squatter*|girlfriend|boyfriend|occupant*",
    "EMP": "employer*|boss*|company|job|work|manager*|supervisor*",
    "REFUSE": "wont|refus*|havent|hasnt|not|didnt|doesnt|never|isnt|ignor*",
    "KID": "child*|kid|kids|son|daughter*|baby|grandchild*",
    "EX": "ex|father*|mother*|dad*|mom*|wife*|husband*|spouse*|parent*|fiance*",
}

# Where two topics fit equally well, the one listed first leads.
IDEAS: dict[str, list[str]] = {
    "violating a protective order": [
        "violat* restraining_order*|protective_order*|protection_order*|order_of_protection|no_contact_order*",
        "violating_a_protective_order",
    ],
    "changing child support": [
        "child_support modif*|mod|chang*|lower*|reduc*|increas*|adjust*|dependents|raise*",
        "changing_child_support",
    ],
    "changing a custody order": [
        "chang*|modif*|switch* custody|visitation|parenting_plan",
        "custody|parenting order modif*|chang*",
        "changing_a_custody_order",
    ],
    "grandparents' rights": [
        "grandparent*",
        "grandmother*|grandfather*|grandma*|grandpa*|grandchild*|grandkid*|grandson*|granddaughter* custody|visit*|rights|see",
        "grandparents'_rights",
    ],
    "taking a child without permission": [
        "parental_kidnap*",
        "kidnap* @KID",
        "took|take*|taking|left|leave*|refus*|keep* @KID|kids|children return|country|without_permission|state|away|japan|mexico|abroad",
        "custodial_interference",
        "taking_a_child_without_permission",
    ],
    "moving away with a child": [
        "relocat* @KID|custody",
        "mov* @KID|custody out_of_state|away|another_state|out_of_the_state|different_state|different_country",
        "moving_away_with_a_child",
    ],
    "ending parental rights": [
        "terminat*|revok*|sign*_over|sign*_away|give_up|relinquish* parental_rights|rights @KID|parental*|father*|mother*",
        "terminat*|revok* parental",
        "absent|deadbeat|uninvolved father*|dad|parent|mother* rights",
        "ending_parental_rights",
    ],
    "dividing property in a divorce": [
        "divorc*|separat* house|property|assets|debt*|account*|retirement|pension|401k|car|refinanc*|mortgage|split*|business",
        "dividing_property_in_a_divorce",
    ],
    "prenuptial agreement": [
        "prenup*|premarital|postnup*",
        "prenuptial_agreement",
    ],
    "paying for a child's college": [
        "college|tuition|university ex|father*|dad|divorc*|child_support|parent*",
        "paying_for_a_child's_college",
    ],
    "leaving a child alone in a car": [
        "@KID|child*|kids|toddler|infant alone|unattended|locked car|vehicle",
        "leaving_a_child_alone_in_a_car",
    ],
    "divorce residency requirement": [
        "divorce_residency",
        "residency_requirement_for_divorce",
        "residency_requirements_for_divorce",
        "residency_for_divorce",
        "live_in_the_state_to_get_a_divorce",
        "divorc* resident|residency|lived|living_in|moved",
        "divorce_residency_requirement",
    ],
    "child support": [
        "child_support",
    ],
    "child custody": [
        "custody",
        "visitation",
        "parenting_time|parenting_plan",
        "get|see|keep* @KID back|custody|visit*",
        "father*_rights|mother*_rights|parental_rights",
        "child_custody",
    ],
    "alimony": [
        "alimony|spousal_support|spousal_maintenance",
        "alimony",
    ],
    "divorce": [
        "divorc*",
        "separat* wife*|husband*|spouse*|marriage",
        "divorce",
    ],
    "time limit to sue on a contract": [
        "statute_of_limitation* debt*|contract*|breach|loan|bill|owe*",
        "verbal|oral|written|handshake contract*|agreement*",
        "breach_of_contract",
        "old debt*",
        "time_limit_to_sue_on_a_contract",
    ],
    "statute of limitations personal injury": [
        "statute_of_limitations_personal_injury",
        "personal_injury_statute_of_limitations",
        "statute_of_limitations_for_personal_injury",
        "statute_of_limitations_on_personal_injury",
        "personal_injury",
        "injury_lawsuit",
        "i_have_to_sue",
        "statute_of_limitation* injur*|accident|negligence",
        "how_long|time_limit sue* injur*|accident|crash",
    ],
    "changed the locks": [
        "change_the_locks",
        "changed_the_locks",
        "changing_the_locks",
        "change_my_locks",
        "changed_my_locks",
        "lock_me_out",
        "locked_me_out",
        "tenant_lockout",
        "illegal_lockout",
        "self_help_eviction",
        "illegal_eviction",
        "shut_off_my_utilities",
        "shut_off_utilities",
        "shutting_off_utilities",
        "turn_off_my_utilities",
        "turn_off_utilities",
        "turned_off_my_utilities",
        "turned_off_utilities",
        "cut_off_my_utilities",
        "@LL shut*_off|turn*_off|cut*_off|disconnect* water|power|heat*|electric*|gas|utilit*",
        "@LL turn*|shut*|cut* off water|power|heat*|electric*|gas|utilit*",
        "@LL illegal*|unlawful* evict*",
        "@LL lock*_out|locks|lockout",
    ],
    "landlord harassment": [
        "@LL harass*|threaten*|bully*|intimidat*",
        "landlord_harassment",
    ],
    "landlord retaliation": [
        "@LL retaliat*|revenge|harass*|threaten*|intimidat*|bully*",
        "landlord_retaliation",
    ],
    "rent increase": [
        "rais*|increas*|hik* rent|my_rent",
        "rent goes_up|went_up|going_up|increase*",
        "decreas*|lower* rent",
        "@LL additional|extra|more rent|month*",
        "rent_increase",
    ],
    "late rent fees": [
        "late_fee*|late_charge*",
        "late rent fee*|charg*|penalt*",
        "late_rent_fees",
    ],
    "belongings left behind by a tenant": [
        "belongings|possessions|abandoned_property|left_behind|abandoned_items|stuff|furniture @LL|@TT|apartment*|moved|evict*",
        "belongings_left_behind_by_a_tenant",
    ],
    "breaking a lease early": [
        "break*|broke|terminat*|end*|get*_out_of|cancel* lease",
        "lease early",
        "@TT moved_out|mid_lease|abandon*|left_early",
        "break*|broke|terminat*|end*|get*_out lease|rental_agreement|rental_contract",
        "breaking_a_lease_early",
    ],
    "subletting": [
        "sublet*|subleas*",
        "subletting",
    ],
    "security deposit": [
        "security_deposit",
        "security_deposits",
        "deposit_back",
        "my_deposit",
        "rental_deposit",
        "damage_deposit",
        "@LL deposit",
        "deposit apartment|rent*|lease|moved|cleaning|return*|back|withh*|kept|keep*|deduct*",
        "deposit apartment|landlord*|tenant*|lease|rent*|move*|moving|return*|refund*|situation",
        "@LL|lessor charg*|charges|bill*|fee* moved|move_out|after|carpet|damage*|clean*|former|previous",
    ],
    "landlord won't make repairs": [
        "make_repairs",
        "landlord_repairs",
        "landlord_repair",
        "repair_and_deduct",
        "withhold_rent",
        "habitability",
        "uninhabitable",
        "landlord_fix",
        "landlord_refuses_to_fix",
        "landlord_wont_fix",
        "no_heat",
        "@LL|apartment*|rental @REFUSE fix*|repair*",
        "@LL|apartment*|rental|renting mold|roach*|cockroach*|bed_bugs|bedbugs|bugs|infest*|sewage|leak*|heat*|ac|air_conditioning|hot_water|plumbing|carbon_monoxide|fire_alarm|stove*|unsafe|unhealthy|uninhabitable|unlivable|mice|rats|pest*|pipes|electric*|gas|asbestos",
        "@TT repair*",
        "roach*|cockroach*|bed_bugs|bedbugs|mold apartment*|rent*|landlord*",
        "slumlord*",
        "withhold* rent",
        "repairs apartment*|rent*|landlord*|lease",
        "roach*|cockroach*|bed_bugs|bedbugs|mold|infest*|leak*|flood* apartment*|rent*|landlord*|lease|tenant*",
        "apartment*|rental|rented repair*|leak*|leaky|leaking|broken|flood*|roof|inhabitable|uninhabitable|unlivable",
        "property_manage*|management|maintenance repair*|plumbing|fix*|mold|leak*",
        "no|runny|running|without|cold|hot water|heat|heating apartment*|landlord*|rent*|tenant*|lease",
        "not_paying_rent|stop_paying_rent|rent_strike",
        "landlord_won't_make_repairs",
    ],
    "landlord entry": [
        "landlord_entry",
        "landlord_enter",
        "landlord_enters",
        "landlord_entering",
        "landlord_come_in",
        "landlord_walk_in",
        "landlord_access",
        "right_of_entry",
        "@LL enter*|entry|walk*_in|come*_in|came_in|coming_in|barge*|access|let_himself|showing* apartment|unit|home|house|room|notice|permission|without",
    ],
    "eviction notice": [
        "evict",
        "evicts",
        "evicted",
        "evicting",
        "eviction",
        "evictions",
        "notice_to_quit",
        "pay_or_quit",
        "behind_on_rent",
        "@LL kick*|remov*|vacate|move_out",
        "kick* @TT",
        "remov*|kick* occupant*|roommate*|girlfriend|boyfriend|tenant*|someone|squatter*|houseguest* house|home|out|property|lease",
        "legally_remov* home|house",
        "@TT refuse*|wont leave|move",
        "@TT not|isnt|arent|doesnt|didnt|wont|behind|stopped|refus*|havent pay*|paid|rent",
        "behind rent",
        "unpaid_rent",
        "nonpayment rent",
        "possession_notice",
        "remov*|kick*|get*|mak* @EX|boyfriend*|girlfriend*|friend*|son|daughter|brother|sister|guest|someone|person|cousin*|uncle*|aunt* home|house|place|out|leave house|home|apartment|property|owns",
        "refuse*_to_leave|wont_leave|wont_move_out|will_not_leave|overstay*",
        "evict*",
        "claim* residence|residency",
        "establish* residence|residency|tenancy",
        "make|get|force* someone|somebody|him|her|them|guest|person|roommate* move|leave|vacate|out property|house|home|place|apartment",
        "kicked_out|kicking_me_out|kick_me_out|throw*_me_out",
        "eviction_notice",
    ],
    "ending a month to month tenancy": [
        "month_to_month",
        "notice move*_out|vacate|leave|moving_out|leaving|terminat* @LL|@TT|apartment*|lease|rent*|room",
        "@TT without|no|short notice leav*|left|mov*",
        "no_lease|not_on_a_lease|without_a_lease rent*|@LL|@TT",
        "30_day*_notice|60_day*_notice|days_notice",
        "@LL|homeowner ask*|want*|tell*|told me|us leave|move|vacate|out",
        "lease_expir*|lease_end*",
        "notice give|giv*|before|need|have_to moving_out|move_out|moving|vacate",
        "ending_a_month_to_month_tenancy",
    ],
    "vacation pay": [
        "pto",
        "vacation pay*|payout|accrued|unused|balance|days|time @EMP|quit*|fired|terminat*|accrued|unused|hours",
        "paid_time_off",
        "vacation @EMP|company|policy|accru*|pay*",
        "vacation_pay",
    ],
    "overtime": [
        "overtime",
        "over_40|40_hours|50_hours|60_hours work*|pay|paid",
        "work* hours a_day|per_day|per_week|a_week",
        "@EMP ot",
    ],
    "minimum wage": [
        "minimum_wage",
        "below|under|less minimum_wage",
    ],
    "sick leave": [
        "sick_leave|sick_days|sick_time|sick_pay|sick_day",
        "sick @EMP call*|fired|note|leave|write*",
        "doctor*_note",
        "sick_leave",
    ],
    "pregnancy leave": [
        "pregnan*|maternity|paternity|parental|birth_of leave|@EMP|employee*|accommodat*|fired",
        "maternity_leave|paternity_leave|parental_leave",
        "pregnan* @EMP|telework|supervisor|accommodat*",
        "pregnancy_leave",
    ],
    "meal and rest breaks": [
        "meal*|lunch|rest|bathroom break*|period*",
        "breaks work*|@EMP|hour*|shift*",
        "meal_and_rest_breaks",
    ],
    "wage deductions": [
        "deduct*|overpay*|overpaid|garnish*|dock*|docking pay*|wage*|check",
        "@EMP charg*|deduct*|pay_back|pay_for|repay uniform*|drawer|damage*|broke*|draw|training|shortage",
        "wage_deductions",
    ],
    "work expenses": [
        "reimburse* @EMP|work*|employee*|expense*",
        "expenses working_from_home|work_from_home|remote*",
        "work_expenses|business_expenses",
        "work_expenses",
    ],
    "final paycheck": [
        "final_paycheck",
        "last_paycheck",
        "final_pay",
        "final_wages",
        "last_pay",
        "final|last paycheck*|check|pay|wages|paystub",
        "quit|fired|terminat*|laid_off paycheck*|check|wages|paid|owed|pay",
        "commission*|bonus* dismiss*|quit*|fired|terminat*|after",
    ],
    "unpaid wages": [
        "unpaid wage*|work|hours|overtime|training|commission*|salary",
        "@EMP refus*|wont|not|didnt|hasnt|havent|never|withh*|owe*|unpaid|late pay|paid|paycheck*|wage*|check|commission*",
        "without_pay|no_pay @EMP|early|training|meeting*",
        "off_the_clock",
        "wage_theft",
        "withh* paycheck*|check|wages|pay",
        "stole* wages",
        "@EMP mandatory|early|required meeting*|arriv* pay|paid|unpaid",
        "@EMP wrong|short*|missing pay*|hours",
        "mandatory|required|training meeting*|training pay|paid|unpaid|get_paid",
        "@EMP fail*|late|missed|bounced|messing*|delay* pay*|paid|paycheck*|wage*|check|checks",
        "payday @EMP|late|miss*|pay*",
        "unpaid_wages",
    ],
    "dui": [
        "dui",
        "dwi",
        "owi",
        "ovi",
        "drunk_driving",
        "driving_drunk",
        "driving_while_intoxicated",
        "driving_under_the_influence",
        "drunk driv*|pulled_over|behind_the_wheel",
        "drinking driving",
        "operating|driving|driver intoxicated|influence|impaired",
    ],
    "self defense": [
        "self_defense",
        "stand_your_ground",
        "defend_myself",
        "castle_doctrine",
        "self_defence",
        "defend* myself|himself|herself",
        "fight|attacked defend*|hit_back|hit_first",
    ],
    "shoplifting": [
        "shoplifting",
        "shoplift",
        "shoplifted",
        "shoplifter",
        "retail_theft",
        "shoplift*",
        "stole*|steal*|theft|stealing store|walmart|target|retail*",
    ],
    "trespassing": [
        "trespass",
        "trespassing",
        "trespasser",
        "trespassers",
        "trespassed",
        "trespass*",
    ],
    "recording phone calls": [
        "recording_phone_calls",
        "record_phone_calls",
        "record_a_phone_call",
        "recording_a_phone_call",
        "record_a_call",
        "recording_calls",
        "recording_a_call",
        "record_calls",
        "record_a_conversation",
        "recording_a_conversation",
        "recording_conversations",
        "record_conversations",
        "wiretapping",
        "two_party_consent",
        "one_party_consent",
        "record* conversation*|call|calls|phone*|audio",
        "wiretap*",
    ],
    "dog bite": [
        "dog_bite",
        "dog_bites",
        "dog_bit",
        "bitten_by_a_dog",
        "dog_attack",
        "dog_attacked",
        "dog|dogs bit|bite*|attack*|bitten|mauled",
    ],
    "expungement": [
        "expunge",
        "expunged",
        "expungement",
        "expunction",
        "seal_my_record",
        "seal_my_criminal_record",
        "clear_my_record",
        "record_expunged",
        "record_sealed",
        "expung*",
        "seal* record*|conviction*|eviction_record",
        "clear*|clean* record",
        "record sealed|cleared",
    ],
    "unemployment benefits": [
        "unemployment",
        "overpay*|waiver uia|edd|unemployment|benefit*",
        "unemployment_benefits",
    ],
    "noncompete agreement": [
        "non_compete*|noncompete*|non_competition|compete_clause",
        "noncompete_agreement",
    ],
    "job discrimination": [
        "discriminat* @EMP|hir*|fired|promot*|race|age|disab*",
        "@EMP racis*|sexis*|race|gender|religio*|because_i|disabilit*|disabled",
        "sexual*_harass* @EMP|coworker*",
        "hostile_work_environment",
        "race_based",
        "@EMP accommodat*",
        "discriminat* coworker*|co_worker*|peers|workplace|skinned|at_work",
        "job_discrimination",
    ],
    "retaliation by employer": [
        "retaliat* @EMP|fired|hr|complain*|report*",
        "fired|terminat*|demoted|cut_my_hours after|for complain*|report*|complaint|hr|osha|whistle*",
        "whistleblow*",
        "wrongful*_terminat*|wrongful*_fired|wrongful*_dismiss*",
        "retaliation_by_employer",
    ],
    "workers compensation": [
        "workers_comp*|workmans_comp*|workers'_comp*|worker's_comp*",
        "hurt|injur*|accident work|job|on_the_job|@EMP",
        "injured_at_work|hurt_at_work",
        "workers_compensation",
    ],
    "squatters": [
        "squat*",
        "adverse_possession",
        "squatters",
    ],
    "homeowners association": [
        "hoa|homeowners_association|homeowner's_association|condo_association|condo_board|property_owners_association",
        "homeowners_association",
    ],
    "paternity": [
        "paternity",
        "not_the_father|dna_test|prove_father|birth_certificate father*|dad|child*|@KID",
    ],
    "protective order": [
        "restraining_order*|protective_order*|protection_order*|order_of_protection|no_contact_order*",
        "abus*|violent @EX|roommate*|partner|husband* protect*|safe|leave*|away",
        "domestic_violence",
        "abused|abusive|abuser @EX|friend|boyfriend|girlfriend|leave|help|get",
        "protective_order",
    ],
    "harassment or stalking": [
        "stalk*",
        "harass* online|text*|ex|neighbor*|call*|phone|facebook|social_media|me|criminal*|police",
        "keeps texting|calling|contacting|following|messaging",
        "wont_stop|keeps|stop contact*|texting|calling|messag*|following|showing_up",
        "harassment_or_stalking",
    ],
    "criminal threats": [
        "threat*|threaten* kill*|hurt|gun|knife|me|violence|physical*|shoot*|beat*",
        "death_threat*",
        "criminal_threats",
    ],
    "assault or battery": [
        "assault*|battery",
        "punch*|hit_me|slapped|beat_up|beat_me|shoved|pushed_me|attacked_me|fist_fight|fight_me",
        "assault_or_battery",
    ],
    "age of consent": [
        "age_of_consent",
        "statutory*",
        "year_old|yo|minor|17|16|15|underage dat*|sex*|pregnant|relationship|boyfriend|girlfriend year_old|man|adult|older|legal|26|25|24|23|22|21|20|19|18",
        "sleep*_with|role_played minor|year_old",
    ],
    "drug possession": [
        "possess* drug*|cocaine|meth*|heroin|controlled*|pills|narcotic*|fentanyl|lsd|mushrooms|adderall|xanax|paraphernalia",
        "caught|arrested|charged|busted cocaine|meth|heroin|pills|drugs|fentanyl",
        "drug_possession|drug_charge*",
        "drug_possession",
    ],
    "marijuana": [
        "marijuana|weed|cannabis|pot_farm|thc|edibles",
        "marijuana",
    ],
    "carrying a concealed gun": [
        "conceal* carry*|permit*|weapon*|gun*|handgun*|pistol*|firearm*",
        "ccw|cpl|ltc|chl",
        "carry*|permit* gun*|handgun*|pistol*|firearm*",
        "carrying_a_concealed_gun",
    ],
    "felon with a gun": [
        "felon*|convict* gun*|firearm*|weapon*|rifle*",
        "gun_rights|firearm_rights restor*|back|felon*|lost",
        "felon_with_a_gun",
    ],
    "burglary": [
        "burglar*|burgled",
        "broke*_in*|break*_in* house|home|apartment*|store|garage",
        "break*_into|broke_into|broken_into|breaking_into car|cars|house|home|garage|vehicle*|truck|shed",
        "burglary",
    ],
    "theft": [
        "theft|larceny",
        "stole|steal*|stolen",
        "embezzl*",
        "theft",
    ],
    "vandalism": [
        "vandal*|graffiti|keyed",
        "damag*|destroy*|broke*|smash* property|car|window*|fence|mailbox intentional*|purpose|neighbor*|ex",
        "vandalism",
    ],
    "nude photos shared": [
        "nude*|naked|intimate|explicit|sexual photo*|pic*|video*|image*|law|post*|shar*|sent",
        "revenge_porn|sextort*",
        "nudes",
        "dick*_pic*|dickpic*|unsolicited_*",
        "nude_photos_shared",
    ],
    "animal cruelty": [
        "animal*|dog|dogs|cat|cats|puppy|horse*|pet abus*|cruel*|neglect*|killed|starv*|beat*|poison*",
        "animal_cruelty",
    ],
    "dying without a will": [
        "intestate",
        "no_will|without_a_will|no_testament",
        "inherit*|heir|heirs|inheritance",
        "estate laws|law|split|sibling*|aunt*|siblings",
        "passed_away|died|deceased house|property|belongings|estate|inherit*|will",
        "passed_away|died|deceased home|house|deed|title|name",
        "dying_without_a_will",
    ],
    "making a will": [
        "make|write|writing|making|valid*|witness*|handwritten|notariz* will|wills",
        "last_will",
        "wills",
        "making_a_will",
    ],
    "small estate": [
        "small_estate",
        "without|avoid* probate",
        "died|passed_away|deceased|dead car|title|bank_account|account|vehicle",
        "passed_away|died|deceased home|house|deed|title name|transfer*|put",
    ],
    "debts after someone dies": [
        "died|dies|passed*|deceased|dead|death debt*|loan*|bills|owed|mortgage|credit_card*",
        "debts_after_someone_dies",
    ],
    "power of attorney": [
        "power_of_attorney|poa",
        "power_of_attorney",
    ],
    "guardianship": [
        "guardian*",
        "conservator*",
        "incapacitat*|dementia|alzheimer* parent*|mother*|father*|decision*|care|contract",
        "guardianship",
    ],
    "changing your name": [
        "name_change*|change_name|changing_my_name|change_my_name|legally_change|change*_*_name",
        "last|legal|first name chang*",
        "changing_your_name",
    ],
    "small claims court": [
        "small_claims",
        "small_claims_court",
    ],
    "speeding": [
        "speeding",
        "speed limit|ticket|trap|camera|over",
        "going|driving|mph over|zone|mph",
    ],
    "reckless or careless driving": [
        "reckless*",
        "careless driv*|operation",
        "negligent_driv*",
        "too_fast",
        "reckless_or_careless_driving",
    ],
    "driving without a license": [
        "driv* no|without|expired|get license*|licence",
        "get*|need*|new driver*_license|drivers_licence",
        "foreign|international|canadian|mexican|romanian|european|indian|out_of_country dl|license|licence|driv*",
        "not_allowed_to_drive",
        "driving_without_a_license",
    ],
    "driving on a suspended license": [
        "suspend*|revok* license|licence|driv*",
        "dwls*",
        "driving_on_a_suspended_license",
    ],
    "hit and run": [
        "hit_and_run",
        "hit parked_car|parked left|leav*|left_scene|court|note",
        "left_the_scene|leaving_the_scene|fled_the_scene|left_scene|leave_the_scene",
    ],
    "car insurance": [
        "car|auto|vehicle|driv*|motor insur*|uninsured",
        "no_insurance|without_insurance|uninsured",
        "car_insurance",
    ],
    "towing": [
        "tow|towed|towing|impound*",
        "towing",
    ],
    "red light or stop sign": [
        "red_light*|stop_sign*|stoplight*",
        "turn*_on_red|on_red",
        "running|ran light|stop",
        "red_light_or_stop_sign",
    ],
    "seat belt": [
        "seat_belt*|seatbelt*",
        "seat_belt",
    ],
    "child car seat": [
        "car_seat*|booster_seat*|carseat*",
        "child_car_seat",
    ],
    "texting while driving": [
        "text*|phone|cell*|headphones driv*",
        "texting_while_driving",
    ],
    "lemon law": [
        "lemon",
        "new_car|used_car|bought_a_car|car_i_bought|dealer*|dealership* break*|broke*|problem*|defect*|lemon|unsafe|wrong|return*|transmission|engine|repair*",
        "lemon_law",
    ],
    "homeschooling": [
        "homeschool*|home_school*",
        "homeschooling",
    ],
    "dropping out or skipping school": [
        "drop*_out|dropout|truan*",
        "absence*|absences|skip* school",
        "drop out school|16|17|parent*",
        "dropping_out_or_skipping_school",
    ],
    "child abuse": [
        "child_abuse|child_neglect|cps|dcf|dcfs|dhs",
        "abus*|neglect*|molest* child*|kid|kids|son|daughter*|stepson*",
        "child_abuse",
    ],
    "unfair or deceptive sales": [
        "scam*|rip*_off|ripped_off|false_advertis*|misleading|deceptive|fake_reviews|spot_delivery",
        "dealer*|dealership*|contractor*|company|store|business refund*|lied|fraud*|sold_me|cheat*|continuity_billing",
        "faulty_installation",
        "unfair_or_deceptive_sales",
    ],
    "notice of pay or hours": [
        "@EMP cut*|reduc*|drop|dropping|lower*|chang* pay|hours|part_time|salary|wage*|rate",
        "part_time full_time|drop|cut|consent",
        "notice_of_pay_or_hours",
    ],
    "blacklisting": [
        "blacklist*",
        "bad_reference*|bad_mouth*",
        "blacklisting",
    ],
    "getting a copy of a will": [
        "copy|find|see|read will|trust",
        "executor* refus*|wont|not|show*",
        "hiding|withh* will|trust",
        "getting_a_copy_of_a_will",
    ],
    "car registration": [
        "regist* car|vehicle|truck|motorcycle|plates|scooter",
        "license_plate*|out_of_state_plates|expired_registration|expired_tags",
        "car_registration",
    ],
    "vehicle inspection": [
        "inspection_sticker*|state_inspection|vehicle_inspection|car_inspection|safety_inspection",
        "vehicle_inspection",
    ],
    "pulling over for police": [
        "pull*_over driver*|police|cop*|officer|how|safe*|where",
        "elud*|fleeing police|cop*|officer",
        "pulling_over_for_police",
    ],
    "probation violations": [
        "probation",
        "probation_violations",
    ],
    "warrants and missed court dates": [
        "warrant*",
        "miss*|show*_up|appear*|fail* court|court_date",
        "warrants_and_missed_court_dates",
    ],
    "how soon you see a judge after arrest": [
        "hold|held|jail see*|before|without judge|charg*|arraign*",
        "arraignment",
        "how_soon_you_see_a_judge_after_arrest",
    ],
    "neighbor's trees and fences": [
        "neighbor*|neighbour* tree*|fence*|branch*|property_line|boundary",
        "tree fell|fall*",
        "neighbor's_trees_and_fences",
    ],
    "home contractors": [
        "contractor*|roofer*|plumber*|handyman|remodel* money|deposit|finish*|unfinished|never|didnt|quit|paid|scam*|licens*|abandon*|bad|walked|ghost*",
        "home_improvement",
        "home_contractors",
    ],
    "business licence": [
        "business_licen*",
        "business home|run|start* licen*",
        "business_licence",
    ],
    "hunting": [
        "hunt*|poach*|spotlighting",
        "deer|elk|moose|bear|turkey|game tag|tags|kill*|season|shoot*|shot",
        "game_warden",
        "hunting",
    ],
    "city small claims": [
        "small_claims city|new_york",
        "city_small_claims",
    ],
    "tips": [
        "tip|tips|tipped|tipout*|tip_out*|gratuit*",
        "tip_pool*|tip_share*",
        "tips",
    ],
    "criminal record and jobs": [
        "criminal_record*|conviction*|arrest_record*|background_check*|felony|misdemeanor job|jobs|hir*|@EMP|employ*|application*",
        "ban_the_box",
        "felon|felons job|jobs|hir*|employ*",
        "criminal_record_and_jobs",
    ],
    "verbal contracts": [
        "verbal|oral|handshake contract*|agreement*|lease|deal",
        "contract*|agreement* written|in_writing|unsigned|not_signed|never_signed",
        "statute_of_frauds",
        "verbal_contracts",
    ],
    "community and separate property": [
        "community_property|separate_property|marital_property",
        "house|property|car|assets|savings before marriage|married|marrying",
        "own*|bought|inherit*|premarital before|separate divorc*|marriage|marri*",
        "community_and_separate_property",
    ],
    "shooting an intruder": [
        "shoot*|shot|kill* intruder*|burglar*|robber*|home_invader*|trespasser*",
        "intruder*",
        "castle_doctrine|stand_your_ground",
        "shoot* someone|person breaking_in*|broke*_in*|breaks_in*|on_my_property|in_my_house|in_my_home",
        "shooting_an_intruder",
    ],
    "street racing": [
        "drag_rac*|street_rac*|racing",
        "street_takeover*",
        "street_racing",
    ],
    "child labor": [
        "minor|minors|teen*|14|15|16|17|underage|@KID work*|job @EMP|hours|legal|age|permit*|old_enough",
        "child_labor|working_papers|work_permit",
        "how_old work|job",
        "child_labor",
    ],
    "car accidents": [
        "car|auto|vehicle|traffic|rear|motorcycle accident*|crash*|wreck*|collision|ended",
        "at_fault|no_fault|comparative_negligence|contributory_negligence",
        "rear_ended|hit_my_car|totaled|t_boned|sideswiped",
        "car_accidents",
    ],
    "licence points and tickets": [
        "points licen*|driv*|dmv|ticket*",
        "traffic_ticket*",
        "traffic_school|defensive_driving",
        "points traffic|speeding|reduce|ticket*|record|violation",
        "licence_points_and_tickets",
    ],
    "defamation": [
        "defam*|slander*|libel*",
        "false|lies|lying|rumor*|rumour* spread*|post*|reputation|online|telling",
        "defamation",
    ],
    "jury duty and jobs": [
        "jury_duty|juror*|jury @EMP|jobs|pay|paid|fire*",
        "jury_duty_and_jobs",
    ],
    "elder abuse": [
        "elder*|senior|grandm*|grandf*|grandparent*|nursing_home abus*|scam*|exploit*|neglect*|stole*|steal*|mistreat*|tak*_advantage",
        "adult_protective_services",
        "nursing_home",
        "elder_abuse",
    ],
    "identity theft": [
        "identity_theft|stolen_identity|stole_my_identity",
        "my_name|my_ssn|my_social|my_information|my_identity loan*|credit*|account*|opened|used|using",
        "identity_theft",
    ],
    "emancipation": [
        "emancipat*",
        "emancipation",
    ],
    "getting married": [
        "marr* licen*|courthouse|age|cousin*|online|officiant|minor|legally",
        "get*_married",
        "getting_married",
    ],
    "adoption": [
        "adopt* @KID|child*|stepchild*|stepparent*|step*|baby|adult|parent*|niece|nephew",
        "adoption",
    ],
    "foreclosure": [
        "foreclos*",
        "behind|missed|miss|late mortgage",
        "foreclosure",
    ],
    "tenants when the landlord is foreclosed": [
        "@LL|@TT|rent*|lease foreclos*",
        "@LL|rental bank|auction sold|repossess*|took",
        "tenants_when_the_landlord_is_foreclosed",
    ],
    "mechanics liens and unpaid contractors": [
        "mechanic*_lien*|contractor*_lien*|property_lien*|construction_lien*",
        "lien contractor*|subcontractor*|roofer*|house|home|property",
        "client*|customer*|homeowner* refus*|wont|didnt|never|hasnt pay*|paid",
        "mechanics_liens_and_unpaid_contractors",
    ],
    "disorderly conduct and noise": [
        "disorderly*",
        "disturb*_the_peace|disturbing_peace|breach_of_peace|breach_of_the_peace",
        "loud|noise|noisy|barking neighbor*|music|party|dog*|upstairs|complaint*",
        "disorderly_conduct_and_noise",
    ],
    "resisting arrest": [
        "resist*|obstruct* arrest*|police|officer|cop*|justice",
        "resisting_arrest",
    ],
    "false police reports": [
        "false|fake|lied|lying|filed police*|report*|accus* police|report*|accus*|cops",
        "false_report*|false_police_report*|false_accusation*|falsely_accus*",
        "false_police_reports",
    ],
    "sex offender registration": [
        "sex_offender*|sexual_offender*|sex_offense*",
        "offender registry|registration|register",
        "sex_offender_registration",
    ],
    "underage drinking": [
        "minor|underage|under_21|18|19|20|17|teen* alcohol|drink*|beer|bar|wine|liquor",
        "mip",
        "underage_drinking",
    ],
    "selling or buying a used car privately": [
        "private*|craigslist|marketplace|title|bill_of_sale|sold|bought car|truck|vehicle|motorcycle title|seller|private*|bill_of_sale|as_is",
        "lost_title|no_title|title_transfer|without_a_title|without_title",
        "selling_or_buying_a_used_car_privately",
    ],
    "title for a salvage or abandoned vehicle": [
        "salvage|junk* title|car|vehicle|truck",
        "abandon* car|cars|vehicle*|truck|boat",
        "non_functioning|inoperable|non_running|broken_down|abandoned|unregistered|parked_on_the_street|street_parked car|cars|vehicle*|truck",
        "title_for_a_salvage_or_abandoned_vehicle",
    ],
    "mobile homes": [
        "mobile_home*|trailer_park*|manufactured_home*|lot_rent",
        "trailer lot|park",
        "mobile_homes",
    ],
    "harassment by debt collectors under state law": [
        "debt_collect*|collection_agenc*|bill_collector*",
        "collections|collector* call*|harass*|threat*|debt|bill",
        "harassment_by_debt_collectors_under_state_law",
    ],
    "self checkout refund and returns": [
        "store|retailer|shop|website refund*|return* refus*|policy|wont|item*|receipt|merchandise|charged",
        "refund_policy|return_policy",
        "self_checkout_refund_and_returns",
    ],
    "failing to yield and pedestrians": [
        "pedestrian*|crosswalk*|jaywalk*",
        "yield*|right_of_way driv*|car|turn*|ticket|intersection|traffic",
        "left_turn|turning_left",
        "failing_to_yield_and_pedestrians",
    ],
    "indecent exposure": [
        "topless|naked|nude|streak*|bottomless public|outside|legal|run*|yard|beach|walking|seen|college",
        "indecent_exposure|public_nudity|exposed_himself|exposing_himself|flashed",
        "urinat* public*",
        "indecent_exposure",
    ],
    "trustees who won't give an account": [
        "trust|trustee*|trust_fund account*|documentation|records|reports|yearly|statement*|refus*|wont|information|copy",
        "trustee*",
        "trustees_who_won't_give_an_account",
    ],
    "fake id": [
        "fake_id*|false_id*|fake_license|fake_drivers_license|fake_identification",
        "fake_id",
    ],
    "emotional support and service animals": [
        "esa|esas|emotional_support*|service_animal*|service_dog*|support_animal*|support_dog*",
        "emotional_support_and_service_animals",
    ],
    "bullying at school": [
        "bully*|bullied school|class*|son|daughter|kid|@KID|student*|teacher*|cyber*",
        "cyberbull*",
        "bullying_at_school",
    ],
    "gym and health club contracts": [
        "gym|fitness|health_club|planet_fitness cancel*|membership|contract*|charg*",
        "gym_and_health_club_contracts",
    ],
    "suing or being cheated on by a spouse": [
        "bigam*|polygam*",
        "married another|two|already|still another_woman|another_man|another_person|someone_else|two_people|two_wives|other_woman|to_another",
        "affair|adulter*|cheat*|infidelity|mistress sue|suing|legal|illegal|crime|wife*|husband*|spouse*",
        "alienation_of_affection*|homewrecker*",
        "suing_or_being_cheated_on_by_a_spouse",
    ],
    "unsafe work": [
        "unsafe|dangerous|hazard*|safety|osha @EMP|working|workplace|conditions",
        "unsafe_work",
    ],
    "food stamp fraud": [
        "food_stamp*|snap|ebt|welfare fraud|lying|lied|report*|sell*|trad*|overpay*",
        "welfare_fraud|benefits_fraud",
        "food_stamp_fraud",
    ],
    "llc": [
        "llc|llcs start*|form*|fil*|dissol*|creat*|set_up|register*|name|member*|close|own|open*",
        "llc",
    ],
    "loud exhaust": [
        "exhaust*|muffler*|straight_pipe*|catalytic*",
        "loud_exhaust",
    ],
    "passing a stopped school bus": [
        "school_bus*|stop_arm* pass*|stop*|driver|ticket|citation|camera",
        "passing_a_stopped_school_bus",
    ],
    "co-owned property and partition": [
        "inherit*|own*|bought house|home|property|land|together sister|brother|sibling*|siblings|together|co_own*|jointly|cousin*",
        "partition* property|house|land|sale|action|home|force*",
        "co_owner*|joint_owner*",
        "co-owned_property_and_partition",
    ],
    "school vaccines": [
        "vaccin*|immuniz* school|student*|child*|kid|kids|daycare|college|parent*|exemption*",
        "school_vaccines",
    ],
    "abortion": [
        "abortion*|abort",
        "terminate|terminating|end|ending|termination_of a_pregnancy|my_pregnancy|her_pregnancy|the_pregnancy|pregnancy_at|pregnancy_after",
        "roe_v_wade|dobbs",
        "mifepristone|misoprostol",
    ],
    "same-sex marriage": [
        "same_sex|gay|lesbian*|homosexual* marriage|marri*|marry|wedding|spouse*|couple*",
        "marriage_equality",
        "two men|women marry|marriage|married",
    ],
    "gender transition care for minors": [
        "gender_transition*|gender_affirming*|puberty_blocker*|gender_reassign*|cross_sex_hormone*",
        "trans care|healthcare|hormone*|surgery|treatment*|minor*|teen*|youth|@KID|rights",
        "transgender",
    ],
    "changing the sex on a birth certificate": [
        "chang*|correct*|amend*|update* gender|sex|gender_marker birth_certificate*|id|license",
        "chang* gender_marker|legal_sex|legal_gender|sex_marker",
        "trans|transgender birth_certificate*|id|passport|marker|name|rights",
    ],
    "who can vote": [
        "who|eligib*|qualif*|old|age|regist*|right vote|voting|voter*",
        "can|may|do i_vote|you_vote|he_vote|she_vote|they_vote|someone_vote|citizens_vote|noncitizens_vote",
        "voter_registration",
    ],
    "voter id": [
        "id|identification|photo_id|license|licence vote|voting|voter*|polls|polling|ballot",
    ],
    "voting by mail": [
        "mail|mailed|absentee|early|drop_box* vote|voting|ballot*|voter*",
        "absentee",
    ],
    "voting after a felony": [
        "felon|felons|felony|felonies|convict*|prison|jail|parole|probation|ex_con vote|voting|voter*|ballot",
    ],
}

# Federal laws, told the same way. `EVERYWHERE` are matters only federal law
# decides, so they answer a question that names a state too.
FEDERAL: list[tuple[list[str], list[str]]] = [
    (["same_sex|gay|lesbian*|homosexual* marriage|marri*|marry", "marriage_equality"], ["28 U.S.C. § 1738C", "1 U.S.C. § 7", "U.S. Const. amend. XIV"]),
    (["trans|transgender rights|job|work|fired|@EMP|discriminat*|law|laws"], ["42 U.S.C. § 2000e-2"]),
    (["voting|vote discriminat*|race|language|rights", "voting_rights_act"], ["52 U.S.C. § 10301"]),
    (["regist* vote|voter*", "voter_registration"], ["52 U.S.C. § 20507", "52 U.S.C. § 21083"]),
    (["overseas|military|abroad|deployed vote|voting|ballot*"], ["52 U.S.C. § 20302"]),
    (["military|deployed|deployment|navy|army|marine*|pcs|servicemember* lease"], ["50 U.S.C. § 3955"]),
    (["take|taken|taking|garnish* paycheck*|wages|pay|check"], ["15 U.S.C. § 1673"]),
    (["record* call|calls|conversation*"], ["18 U.S.C. § 2511"]),
    (["off_the_clock", "unpaid overtime|hours|training", "unpaid_wages", "mandatory|required meeting*"], ["29 U.S.C. § 207", "29 U.S.C. § 206"]),
    (["disab*|wheelchair|medical_condition|illness @EMP accommodat*|fired", "reasonable_accommodation*"], ["42 U.S.C. § 12112"]),
    (["denied|refus*|wont|deny rent|housing|apartment|lease kids|children|race|disab*|religion|family|pregnan*"], ["42 U.S.C. § 3604"]),
    (["police|cop|cops|officer*|dea took|take|seiz*|kept|keep cash|money|car", "civil_forfeiture", "asset_forfeiture"], ["18 U.S.C. § 981", "21 U.S.C. § 881"]),
    (["fired|retaliat*|demoted|punish* report*|complain*|whistle*"], ["18 U.S.C. § 1514A", "29 U.S.C. § 660", "5 U.S.C. § 2302"]),
    (["retaliat*|fired|report* safety|osha|unsafe"], ["29 U.S.C. § 660"]),
    (["hospital|er|emergency_room turn*_me_away|turned_away|refus*|denied|without"], ["42 U.S.C. § 1395dd"]),
    (["medical_records|patient_records|health_records get|copy|request*|access|see|refus*|from"], ["45 C.F.R. § 164.524"]),
    (["lost|lose|losing|quit|fired|laid_off|after job|work|@EMP health_insurance|insurance"], ["29 U.S.C. § 1161"]),
    (["police|cop|cops|officer* phone|cell*|laptop|computer look|search*|go_through|take|unlock"], ["U.S. Const. amend. IV"]),
    (["payday|loan|loans|interest military|soldier*|servicemember*|navy|army"], ["10 U.S.C. § 987"]),
    (["sexual*_harass*", "discriminat* @EMP|hir*|fired|promot*"], ["42 U.S.C. § 2000e-2"]),
]
EVERYWHERE: list[tuple[list[str], list[str]]] = [
    (["copyright*"], ["17 U.S.C. § 102", "17 U.S.C. § 408", "17 U.S.C. § 501"]),
    (["trademark*"], ["15 U.S.C. § 1051", "15 U.S.C. § 1114"]),
    (["patent|patents|patented|patenting"], ["35 U.S.C. § 101", "35 U.S.C. § 271"]),
    (["bankruptcy|bankrupt"], ["11 U.S.C. § 109", "11 U.S.C. § 362"]),
    (["green_card*", "adjustment_of_status"], ["8 U.S.C. § 1255", "8 U.S.C. § 1154"]),
    (["deport*"], ["8 U.S.C. § 1227"]),
    (["naturaliz*", "become*|apply* citizen|citizenship"], ["8 U.S.C. § 1427"]),
    (["fmla", "family_medical_leave", "family_and_medical_leave"], ["29 U.S.C. § 2612"]),
    (["hipaa"], ["45 C.F.R. § 164.502"]),
    (["title_ix"], ["20 U.S.C. § 1681"]),
    (["ferpa"], ["20 U.S.C. § 1232g"]),
    (["credit_report*"], ["15 U.S.C. § 1681i", "15 U.S.C. § 1681b"]),
    (["debt_collector*", "debt_collection", "collection_agency|collections"], ["15 U.S.C. § 1692d", "15 U.S.C. § 1692c"]),
    (["military|deployed|deployment|navy|army|servicemember* lease"], ["50 U.S.C. § 3955"]),
    (["mail stolen|steal*|theft|opened|opening|stole"], ["18 U.S.C. § 1708", "18 U.S.C. § 1702"]),
    (["cobra"], ["29 U.S.C. § 1161"]),
    (["robocall*", "telemarket*", "spam_call*"], ["47 U.S.C. § 227"]),
    (["emergency_room|er refus*|denied|turned_away"], ["42 U.S.C. § 1395dd"]),
]
# Federal law on a topic, for the states that have no law of their own.
FEDERAL_FLOOR: dict[str, list[str]] = {
    "overtime": ["29 U.S.C. § 207"],
    "minimum wage": ["29 U.S.C. § 206"],
    "unpaid wages": ["29 U.S.C. § 206", "29 U.S.C. § 207"],
    "wage deductions": ["29 U.S.C. § 206"],
    "final paycheck": ["29 U.S.C. § 206"],
    "job discrimination": ["42 U.S.C. § 2000e-2"],
    "pregnancy leave": ["42 U.S.C. § 2000gg-1", "29 U.S.C. § 2612"],
    "unsafe work": ["29 U.S.C. § 654", "29 U.S.C. § 660"],
    "emotional support and service animals": ["42 U.S.C. § 3604", "28 C.F.R. § 35.136"],
    "food stamp fraud": ["7 U.S.C. § 2015", "7 U.S.C. § 2024"],
    "retaliation by employer": ["29 U.S.C. § 660", "29 U.S.C. § 215"],
}
# A story can be about several things at once.
MOST_TOPICS = 4
MOST_LAWS = 6


@cache
def _pattern(term: str) -> re.Pattern[str]:
    options = "|".join(_LISTS[o[1:]] if o[0] == "@" else o for o in term.split("|"))
    return re.compile(rf" (?:{options.replace('*', '[a-z0-9]*(?:%s[a-z]+)?' % chr(39)).replace('_', ' ')}) ")


def _fit(said: str, ideas: list[str]) -> int:
    """How closely the best of `ideas` fits: the number of words it took."""
    best = 0
    for idea in ideas:
        found = [_pattern(term).search(said) for term in idea.split()]
        if all(found):
            best = max(best, sum(len(m[0].split()) for m in found if m))
    return best


def laws_for(said: str, place: str | None) -> list[str]:
    """Citations of the main laws on what was said, best first: those of the
    state `place`, or federal ones when it is None."""
    known: list[tuple[int, list[str]]] = []
    if place:
        for topic, ideas in IDEAS.items():
            laws = STATE_LAWS[topic].get(place) or FEDERAL_FLOOR.get(topic)
            if laws and (fit := _fit(said, ideas)):
                known.append((fit, laws))
    known += [(fit, laws) for ideas, laws in EVERYWHERE + ([] if place else FEDERAL) if (fit := _fit(said, ideas))]
    known.sort(key=lambda k: -k[0])
    found: list[str] = []
    for _, laws in known[:MOST_TOPICS]:
        found += [law for law in laws[:3] if law not in found]
    return found[:MOST_LAWS]
