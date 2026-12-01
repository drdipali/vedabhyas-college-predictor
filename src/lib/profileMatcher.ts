import type { AACCCInstituteProfile, College } from '../types';

export const AACCC_OFFICIAL_PROFILE_URL =
  'https://aaccc.admissions.nic.in/Applicant/Report/ViewInstituteProfileDynamic.aspx?agencyid=141&boardid=141022621';

// Direct mapping from Vedabhyas canonical college ID -> exact AACCC institute_code or identifying keywords
const COLLEGE_ID_TO_KEYWORDS: Record<string, { codes?: string[]; keywords: string[] }> = {
  'bhu-varanasi': { codes: ['700184'], keywords: ['banaras hindu university', 'ims, banaras'] },
  'aiia-delhi': { codes: ['700222'], keywords: ['all india institute of ayurveda, sarita vihar', 'aiia, new delhi'] },
  'nia-jaipur': { codes: ['700217'], keywords: ['national institute of ayurveda, jaipur'] },
  'itra-jamnagar': { codes: ['700072'], keywords: ['institute of teaching and research in ayurveda', 'jamnagar'] },
  'aiia-goa': { codes: ['900267'], keywords: ['all india institute of ayurveda goa', 'all india institute of ayurveda, north goa', 'dhargal'] },
  'neiah-shillong': { codes: ['900186'], keywords: ['north eastern institute of ayurveda'] },
  'nia-panchkula': { codes: ['900280'], keywords: ['national institute of ayurveda, panchkula'] },
  'kle-belagavi': { codes: ['700120'], keywords: ['kankanawadi', 'kle university'] },
  'mgac-wardha': { codes: ['700123'], keywords: ['mahatma gandhi ayurved college', 'wardha'] },
  'bvdu-pune': { codes: ['700204'], keywords: ['bharati vidyapeeth deemed university, college of ayurveda', 'b.v.d.u'] },
  'dypatil-pune': { codes: ['700158'], keywords: ['dr.d.y.patil college of ayurved and research centre, pimpri', 'pimpri'] },
  'dypatil-mumbai': { codes: ['700159'], keywords: ['padamshri dr d y patil college of ayurved', 'nerul'] },
  'sjsac-chennai': { codes: ['700219'], keywords: ['jayendra saraswathi ayurveda'] },
  'amrita-kerala': { codes: ['700233'], keywords: ['amrita school of ayurveda'] },
  'smbt-nashik': { codes: ['900274'], keywords: ['smbt ayurved'] },
  'kottakkal-malappuram': { codes: ['700196'], keywords: ['vaidyaratnam p.s.varier', 'kottakkal'] },
  'vaidyaratnam-thrissur': { codes: ['700191'], keywords: ['vaidyaratnam ayurveda college'] },
  'podar-mumbai': { codes: ['700147'], keywords: ['podar ayurvedic'] },
  'tilak-pune': { keywords: ['tilak ayurved'] },
  'cbpacs-delhi': { codes: ['700035'], keywords: ['brahm prakash'] },
  'tibbia-delhi': { codes: ['700232'], keywords: ['tibbia college'] },
  'hadapsar-pune': { keywords: ['sumatibhai', 'hadapsar'] },
  'gac-nanded': { codes: ['700155'], keywords: ['ayurved college, nanded'] },
  'gac-osmanabad': { codes: ['700212'], keywords: ['dharashiv', 'osmanabad'] },
  'gac-nagpur': { codes: ['900177'], keywords: ['ayurved college,nagpur', 'ayurved college, nagpur'] },
  'akhandanand-ahmedabad': { codes: ['700076'], keywords: ['akhandanand'] },
  'gac-vadodara': { codes: ['700054'], keywords: ['ayurveda college, vadodara'] },
  'sheth-jp-bhavnagar': { codes: ['900277'], keywords: ['bhavnagar', 'sheth j. p.'] },
  'gac-junagadh': { codes: ['900259'], keywords: ['ayurved college junagadh'] },
  'gac-trivandrum': { codes: ['700193'], keywords: ['thiruvananthapuram'] },
  'gac-kannur': { codes: ['700194'], keywords: ['ayurveda college, kannur'] },
  'gac-tripunithura': { codes: ['700075'], keywords: ['thripunithura', 'tripunithura'] },
  'sac-lucknow': { codes: ['700182'], keywords: ['state ayurvedic college, lucknow'] },
  'sac-lucknow-state': { codes: ['700182'], keywords: ['state ayurvedic college, lucknow'] },
  'gac-varanasi': { codes: ['700181'], keywords: ['varanasi uttar pradesh', 'chaukaghat'] },
  'gac-varanasi-state': { codes: ['700181'], keywords: ['varanasi uttar pradesh', 'chaukaghat'] },
  'lalit-hari-pilibhit': { codes: ['700195'], keywords: ['lalit hari', 'pilibhit'] },
  'lalit-hari-pilibhit-state': { codes: ['700195'], keywords: ['lalit hari', 'pilibhit'] },
  'jhansi-up': { keywords: ['bundelkhand', 'jhansi'] },
  'rishikul-haridwar': { codes: ['700092'], keywords: ['rishikul'] },
  'gurukul-haridwar': { codes: ['700198'], keywords: ['gurukul ayurved'] },
  'gac-patna': { codes: ['700029'], keywords: ['ayurvedic college, patna'] },
  'pk-sharma-bhopal': { codes: ['700116'], keywords: ['khushilal'] },
  'gac-gwalior': { codes: ['700095'], keywords: ['ayurved college and hospital, gwalior'] },
  'dhanwantari-ujjain': { codes: ['700080'], keywords: ['dhanwantari ayurved'] },
  'gac-rewa': { codes: ['900176'], keywords: ['ayurved college,  rewa', 'rewa, madhya pradesh'] },
  'rewa-mp': { codes: ['900176'], keywords: ['ayurved college,  rewa', 'rewa, madhya pradesh'] },
  'mmm-udaipur': { codes: ['700174'], keywords: ['madan mohan malviya'] },
  'dsrrau-jodhpur': { codes: ['700171'], keywords: ['sarvepalli', 'dsrrau'] },
  'gamc-bangalore': { codes: ['700170'], keywords: ['ayurveda medical college, bangalore'] },
  'gamc-mysuru': { codes: ['700177'], keywords: ['ayurveda medical college & hospital, mysuru'] },
  'taranath-bellary': { codes: ['700111'], keywords: ['taranath'] },
  'sv-tirupati': { codes: ['900182'], keywords: ['venkateswara ayurvedic'] },
  'nrs-vijayawada': { codes: ['700017'], keywords: ['n.r.s.government ayurvedic'] },
  'brkr-hyderabad': { codes: ['700179'], keywords: ['burugula rama krishna rao'] },
  'gopabandhu-puri': { codes: ['700214'], keywords: ['gopabandhu'] },
  'gac-balangir': { codes: ['700213'], keywords: ['balangir'] },
  'gac-guwahati': { codes: ['700023'], keywords: ['ayurvedic college, guwahati'] },
  'gac-patiala': { codes: ['700215'], keywords: ['ayurvedic college, patiala'] },
  'skgac-kurukshetra': { codes: ['700079'], keywords: ['ayurved studies and research', 'kurukshetra'] },
  'skau-iasr-kurukshetra-state': { codes: ['700079'], keywords: ['ayurved studies and research', 'kurukshetra'] },
  'bkgac-sonipat': { codes: ['900264'], keywords: ['maru singh'] },
  'msm-sonipat-state': { codes: ['900264'], keywords: ['maru singh'] },
  'npa-raipur': { codes: ['700030'], keywords: ['narayan prasad'] },
  'rg-paprola': { codes: ['700083'], keywords: ['paprola'] },
  'ipgaer-kolkata': { codes: ['700167'], keywords: ['post-graduate ayurved education and research'] },
  'shyamadas-kolkata': { codes: ['700167'], keywords: ['post-graduate ayurved education and research'] },
  'yenepoya-mangalore': { keywords: ['yenepoya'] },
  'patanjali-haridwar': { keywords: ['patanjali'] },
  'sgt-gurugram': { keywords: ['sgt university', 'indian medical system'] },
};

const STOP_WORDS = new Set([
  'government', 'govt', 'ayurveda', 'ayurvedic', 'ayurved', 'college', 'and', 'of',
  'hospital', 'research', 'institute', 'centre', 'center', 'medical', 'mahavidyalaya',
  'the', 'for', 'in', 'at', 'shri', 'sri', 'dr', 'pt', 'university', 'deemed',
  'autonomous', 'sansthan', 'academy', 'india', 'all', 'pg', 'post', 'graduate',
]);

function normalizeText(str: string): string {
  return (str || '')
    .toLowerCase()
    .replace(/[^a-z0-9\s]/g, ' ')
    .replace(/\s+/g, ' ')
    .trim();
}

function getDistinctiveTokens(str: string): string[] {
  return normalizeText(str)
    .split(' ')
    .filter((t) => t.length >= 3 && !STOP_WORDS.has(t));
}

/**
 * Find the matching AACCC PG 2026 Institute Profile for a given College record.
 */
export function findMatchingProfile(
  college: College,
  profiles: AACCCInstituteProfile[]
): AACCCInstituteProfile | undefined {
  if (!profiles || profiles.length === 0) return undefined;

  // 1. Exact institute_code / ncism_code match
  const rawCode = (college.institute_code || college.ncism_code || '').trim();
  if (rawCode) {
    const codeMatch = profiles.find((p) => p.institute_code?.trim() === rawCode);
    if (codeMatch) return codeMatch;
  }

  // Filter to Ayurveda-compatible profiles for keyword/name matching (prevent Homoeo/Unani/Siddha collisions)
  const ayurProfiles = profiles.filter((p) => {
    const nm = (p.institute_name || '').toLowerCase();
    const isOtherStream =
      nm.includes('homoeopath') || nm.includes('homeopath') || nm.includes('unani') || nm.includes('siddha');
    return !isOtherStream || nm.includes('ayurved');
  });

  // 2. Canonical college ID -> code or exact keyword match
  const mapping = COLLEGE_ID_TO_KEYWORDS[college.id];
  if (mapping) {
    if (mapping.codes) {
      for (const code of mapping.codes) {
        const found = profiles.find((p) => p.institute_code?.trim() === code);
        if (found) return found;
      }
    }
    for (const kw of mapping.keywords) {
      const found = ayurProfiles.find((p) =>
        normalizeText(p.institute_name).includes(normalizeText(kw)) ||
        normalizeText(p.contact_details).includes(normalizeText(kw))
      );
      if (found) return found;
    }
  }

  // 3. Normalized exact/substring name match (in same state if available)
  const colNorm = normalizeText(college.name);
  const colState = normalizeText(college.state);
  const exactName = ayurProfiles.find((p) => {
    const pNorm = normalizeText(p.institute_name);
    return pNorm === colNorm || (colNorm.length > 14 && (pNorm.includes(colNorm) || colNorm.includes(pNorm)));
  });
  if (exactName) return exactName;

  // 4. Distinctive token overlap within same state
  const colTokens = getDistinctiveTokens(`${college.name} ${college.city}`);
  if (colTokens.length === 0) return undefined;

  let bestMatch: AACCCInstituteProfile | undefined;
  let bestScore = 0;

  for (const prof of ayurProfiles) {
    const pState = normalizeText(prof.state);
    if (colState && pState && colState !== pState && !pState.includes(colState) && !colState.includes(pState)) {
      continue;
    }
    const profText = normalizeText(`${prof.institute_name} ${prof.contact_details}`);
    let hits = 0;
    for (const tok of colTokens) {
      if (profText.includes(tok)) hits += 1;
    }
    // Require strong overlap (at least 2 distinctive tokens or 60% of tokens)
    const ratio = hits / colTokens.length;
    if (hits >= 2 && ratio >= 0.5 && hits > bestScore) {
      bestScore = hits;
      bestMatch = prof;
    }
  }

  return bestMatch;
}

/**
 * Format INR numbers compactly: e.g. 54040 -> ₹54,040, 495000 -> ₹4.95L
 */
function formatCompactINR(num: number): string {
  if (num >= 100000) {
    const lakhs = num / 100000;
    return `₹${Number.isInteger(lakhs) ? lakhs : lakhs.toFixed(2).replace(/\.?0+$/, '')}L`;
  }
  return `₹${Math.round(num).toLocaleString('en-IN')}`;
}

function extractNumbersFromCurrencyString(raw?: string): number[] {
  if (!raw) return [];
  const lower = raw.toLowerCase();
  if (['na', 'n/a', 'nil', 'not available', 'not specified', '-'].includes(lower.trim())) {
    return [];
  }

  // Handle explicit equation totals like "19160+5700+1600+1000 = 27460"
  const eqMatch = raw.match(/=\s*(?:₹|rs\.?|inr)?\s*([\d,]+(?:\.\d+)?)/i);
  if (eqMatch) {
    const eqVal = parseFloat(eqMatch[1].replace(/,/g, ''));
    if (!isNaN(eqVal) && eqVal >= 500) {
      return [eqVal];
    }
  }

  // Handle written lakh phrases like "Rupees Ten Lakhs"
  const wordMap: Record<string, number> = {
    one: 1, two: 2, three: 3, four: 4, five: 5,
    six: 6, seven: 7, eight: 8, nine: 9, ten: 10,
    fifteen: 15, twenty: 20, twentyfive: 25, thirty: 30, fifty: 50,
  };
  const wordLakh = lower.match(/\b(one|two|three|four|five|six|seven|eight|nine|ten|fifteen|twenty|thirty|fifty)\s+lakhs?\b/);
  if (wordLakh && wordMap[wordLakh[1]]) {
    return [wordMap[wordLakh[1]] * 100000];
  }

  const matches = Array.from(raw.matchAll(/(?:₹|rs\.?|inr)?\s*([\d,]+(?:\.\d+)?)\s*(lakh|lakhs|lac|lacs)?/gi));
  const nums: number[] = [];
  for (const m of matches) {
    const base = parseFloat(m[1].replace(/,/g, ''));
    if (isNaN(base)) continue;
    const unit = (m[2] || '').toLowerCase();
    const val = unit.startsWith('la') ? base * 100000 : base;
    if (val >= 500) {
      nums.push(val);
    }
  }
  return nums;
}

function resolveRawFeeText(college: College): string | undefined {
  let raw = college.aaccc_profile?.tuition_fee || college.annual_fee || college.annualFee;
  if (raw && raw.toLowerCase().includes('same as above') && college.aaccc_profile?.other_fees) {
    const admMatch = college.aaccc_profile.other_fees.match(/At Admission:\s*([^|]+)/i);
    if (admMatch) {
      raw = admMatch[1].trim();
    }
  }
  return raw;
}

function getCleanFeeNumbers(raw?: string): number[] {
  if (!raw) return [];
  const lower = raw.toLowerCase();
  // When a single fee includes breakdown like "Rs 24000 (Including Rs 2000 Admission Fee...)"
  if (
    (lower.includes('including') || lower.includes('caution') || lower.includes('security')) &&
    !lower.includes('kayachikitsa') &&
    !lower.includes('dravyaguna')
  ) {
    const firstNums = extractNumbersFromCurrencyString(raw);
    return firstNums.length > 0 ? [firstNums[0]] : [];
  }
  return extractNumbersFromCurrencyString(raw);
}

/**
 * Return representative minimum annual fee in INR (or null if unavailable) for Max Annual Fee filter.
 */
export function getAnnualFeeNumeric(college: College): number | null {
  const raw = resolveRawFeeText(college);
  if (!raw) return null;
  const nums = getCleanFeeNumbers(raw);
  if (nums.length > 0) {
    return Math.min(...nums);
  }
  if (/^\s*0+(?:\.0+)?\s*$/.test(raw) || raw.toLowerCase().includes('free')) {
    return 0;
  }
  return null;
}

/**
 * Return compact pill text for CollegeCard Fee badge.
 */
export function getFeePillLabel(college: College): string {
  const raw = resolveRawFeeText(college);
  if (!raw || ['na', 'n/a', 'not available', 'not specified', '-'].includes(raw.trim().toLowerCase())) {
    return 'Fee: Check Portal';
  }
  const nums = getCleanFeeNumbers(raw);
  if (nums.length > 1) {
    const min = Math.min(...nums);
    const max = Math.max(...nums);
    if (min !== max) {
      return `${formatCompactINR(min)}–${formatCompactINR(max)}/yr`;
    }
  }
  if (nums.length >= 1) {
    return `${formatCompactINR(nums[0])}/yr`;
  }
  return raw.length > 22 ? `${raw.slice(0, 20)}…` : raw;
}

/**
 * Determine whether stipend is available (> 0) for the Stipend Available filter.
 */
export function hasStipendAvailable(college: College): boolean {
  const raw = college.aaccc_profile?.stipend_year1 || college.monthly_stipend || college.stipend;
  if (!raw) return false;
  const low = raw.trim().toLowerCase();
  if (
    !low ||
    ['na', 'n/a', 'nil', 'no', 'none', '0', '0.00', 'not available', 'not applicable', '-'].includes(low) ||
    low.startsWith('no stipend')
  ) {
    return false;
  }
  if (college.stipendAmount && college.stipendAmount > 0) return true;
  const nums = extractNumbersFromCurrencyString(raw);
  return nums.some((n) => n > 0);
}

/**
 * Return compact pill text for CollegeCard Stipend badge.
 */
export function getStipendPillLabel(college: College): string {
  const raw = college.aaccc_profile?.stipend_year1 || college.monthly_stipend || college.stipend;
  if (!raw) return 'Stipend: Check';
  const low = raw.trim().toLowerCase();
  if (['na', 'n/a', 'nil', 'no', 'none', '0', '0.00', 'not available', 'not applicable', '-'].includes(low)) {
    return 'No Stipend';
  }
  const nums = extractNumbersFromCurrencyString(raw);
  if (nums.length > 0) {
    const hasDa = /\+\s*da\b/i.test(raw);
    return `${formatCompactINR(nums[0])}${hasDa ? '+DA' : ''}/mo`;
  }
  return raw.length > 20 ? `${raw.slice(0, 18)}…` : raw;
}

/**
 * Return true if the college explicitly has NO service/discontinuation bond.
 */
export function isNoBondCollege(college: College): boolean {
  const p = college.aaccc_profile;
  if (!p) return false;
  const app = (p.bond_applicable || '').trim().toLowerCase();
  if (app === 'no' || app === 'nil' || app === 'none') return true;
  const raw = (p.bond_terms_raw || p.bond_penalty_amount || '').trim().toLowerCase();
  if (raw === 'nil' || raw === 'no' || raw === 'none' || raw === 'not applicable' || raw.includes('no bond')) {
    return true;
  }
  return false;
}

/**
 * Return compact pill text for CollegeCard Bond badge (e.g., "No Bond" or "2 Yr / ₹10L").
 */
export function getBondPillLabel(college: College): string {
  const p = college.aaccc_profile;
  if (!p) return 'Bond: Check';

  if (isNoBondCollege(college)) {
    return 'No Bond';
  }

  const app = (p.bond_applicable || '').trim().toLowerCase();
  if (app === 'check bond pdf') {
    return 'Bond PDF Listed';
  }

  const yrs = (p.bond_years || '').trim();
  const pen = (p.bond_penalty_amount || '').trim();
  const raw = (p.bond_terms_raw || '').trim();

  const hasCleanYears = yrs && !['see terms', 'refer bond terms', 'none'].includes(yrs.toLowerCase());
  const shortYears = hasCleanYears
    ? yrs.replace(/Years?/i, 'Yr').replace(/Months?/i, 'Mo').trim()
    : '';

  // Try to format penalty cleanly
  const penNums = extractNumbersFromCurrencyString(pen);
  const shortPenalty = penNums.length > 0 ? formatCompactINR(penNums[0]) : '';

  if (shortYears && shortPenalty) {
    return `${shortYears} / ${shortPenalty}`;
  }
  if (shortYears) {
    return `${shortYears} Bond`;
  }
  if (shortPenalty) {
    return `${shortPenalty} Bond`;
  }
  if (raw.toLowerCase().includes('stipend')) {
    return 'Stipend Refund Bond';
  }
  if (raw.toLowerCase().includes('university')) {
    return 'Univ Bond Terms';
  }
  return 'Bond Applicable';
}
