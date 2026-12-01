#!/usr/bin/env python3
"""
scripts/export_aaccc_profiles.py

Polite Python Playwright exporter for AACCC PG 2026 Institute Profiles.
Target URL:
  https://aaccc.admissions.nic.in/Applicant/Report/ViewInstituteProfileDynamic.aspx?agencyid=141&boardid=141022621

Features:
  - Visible Chromium browser mode by default (pass --headless to run headless)
  - Iterates through each Type of the Institute (AIC, DUN, AIG, CNI)
  - Waits cleanly for ASP.NET full-page __doPostBack refreshes
  - Polite 1.5-second delay between institute requests
  - Captures available Programs per institute + downloads & parses the official
    ViewInstituteProfileDetailsDynamic.ashx PDF via pdfplumber
  - Extracts structured columns:
      institute_type, institute_name, institute_code, state, program,
      tuition_fee, other_fees, hostel_available, hostel_fee,
      stipend_year1, stipend_year2, stipend_year3,
      bond_applicable, bond_years, bond_penalty_amount,
      website, contact_details, raw_profile_text
  - Incremental save after every 10 colleges to:
      - aaccc_pg_2026_profiles.json (plus public/data/ and src/data/)
      - aaccc_pg_2026_profiles.csv
  - Automatic resume support (skips already-exported institute codes)
"""

import argparse
import csv
import io
import json
import os
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

try:
    import pdfplumber
except ImportError:
    print("[ERROR] pdfplumber is required. Install with: pip install pdfplumber")
    sys.exit(1)

try:
    from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeoutError
except ImportError:
    print("[ERROR] playwright is required. Install with: pip install playwright && playwright install chromium")
    sys.exit(1)

TARGET_URL = "https://aaccc.admissions.nic.in/Applicant/Report/ViewInstituteProfileDynamic.aspx?agencyid=141&boardid=141022621"
BASE_URL = "https://aaccc.admissions.nic.in"

PROJECT_ROOT = Path(__file__).resolve().parent.parent
JSON_ROOT_PATH = PROJECT_ROOT / "aaccc_pg_2026_profiles.json"
CSV_ROOT_PATH = PROJECT_ROOT / "aaccc_pg_2026_profiles.csv"
PUBLIC_JSON_PATH = PROJECT_ROOT / "public" / "data" / "aaccc_pg_2026_profiles.json"
SRC_JSON_PATH = PROJECT_ROOT / "src" / "data" / "aaccc_pg_2026_profiles.json"

POLITE_DELAY_SECONDS = 1.5
SAVE_EVERY_N = 10

CSV_COLUMNS = [
    "institute_type",
    "institute_name",
    "institute_code",
    "state",
    "program",
    "tuition_fee",
    "other_fees",
    "hostel_available",
    "hostel_fee",
    "stipend_year1",
    "stipend_year2",
    "stipend_year3",
    "bond_applicable",
    "bond_years",
    "bond_penalty_amount",
    "website",
    "contact_details",
    "raw_profile_text",
]

# NIC / Census 2011 State & UT code mapping
STATE_CODE_MAP = {
    "1": "Jammu & Kashmir",
    "01": "Jammu & Kashmir",
    "2": "Himachal Pradesh",
    "02": "Himachal Pradesh",
    "3": "Punjab",
    "03": "Punjab",
    "4": "Chandigarh",
    "04": "Chandigarh",
    "5": "Uttarakhand",
    "05": "Uttarakhand",
    "6": "Haryana",
    "06": "Haryana",
    "7": "Delhi",
    "07": "Delhi",
    "8": "Rajasthan",
    "08": "Rajasthan",
    "9": "Uttar Pradesh",
    "09": "Uttar Pradesh",
    "10": "Bihar",
    "11": "Sikkim",
    "12": "Arunachal Pradesh",
    "13": "Nagaland",
    "14": "Manipur",
    "15": "Mizoram",
    "16": "Tripura",
    "17": "Meghalaya",
    "18": "Assam",
    "19": "West Bengal",
    "20": "Jharkhand",
    "21": "Odisha",
    "22": "Chhattisgarh",
    "23": "Madhya Pradesh",
    "24": "Gujarat",
    "25": "Dadra & Nagar Haveli and Daman & Diu",
    "26": "Dadra & Nagar Haveli and Daman & Diu",
    "27": "Maharashtra",
    "28": "Andhra Pradesh",
    "29": "Karnataka",
    "30": "Goa",
    "31": "Lakshadweep",
    "32": "Kerala",
    "33": "Tamil Nadu",
    "34": "Puducherry",
    "35": "Andaman & Nicobar Islands",
    "36": "Telangana",
    "37": "Andhra Pradesh",
    "38": "Ladakh",
}

INDIAN_STATES = [
    "Andhra Pradesh", "Arunachal Pradesh", "Assam", "Bihar", "Chandigarh",
    "Chhattisgarh", "Delhi", "New Delhi", "Goa", "Gujarat", "Haryana",
    "Himachal Pradesh", "Jammu & Kashmir", "Jammu and Kashmir", "Jharkhand",
    "Karnataka", "Kerala", "Ladakh", "Madhya Pradesh", "Maharashtra",
    "Manipur", "Meghalaya", "Mizoram", "Nagaland", "Odisha", "Orissa",
    "Puducherry", "Pondicherry", "Punjab", "Rajasthan", "Sikkim",
    "Tamil Nadu", "Telangana", "Tripura", "Uttar Pradesh", "Uttarakhand",
    "West Bengal",
]

INSTITUTE_TYPES = [
    ("CNI", "Central Universities / National Institutions"),
    ("DUN", "Deemed University"),
    ("AIG", "All India Government Aided"),
    ("AIC", "All India except Central University"),
    ("All", "All Institutes"),
]


def clean_pdf_text(text: Optional[str]) -> str:
    """Clean NIC PDF font artifacts (e.g. '?' rendered in place of rupee symbol) and collapse whitespace."""
    if not text:
        return ""
    s = str(text).replace("\r", " ")
    # Fix missing Rupee glyph rendered as '?' before amounts (e.g., ?54040 -> ₹54040)
    s = re.sub(r"\?(?=\s*[\d,.])", "₹", s)
    s = re.sub(r"[ \t]+", " ", s)
    s = re.sub(r"\n+", " ", s)
    return s.strip()


def infer_state(raw_state_val: str, address: str, option_text: str) -> str:
    """Resolve state name from Census code, mailing address, or dropdown text."""
    s_val = clean_pdf_text(raw_state_val)
    if s_val in STATE_CODE_MAP:
        return STATE_CODE_MAP[s_val]
    if s_val and not s_val.isdigit() and s_val.upper() not in ("NA", "N/A", "-"):
        return s_val.title()

    combined = f"{address} {option_text}".lower()
    # Check common typos in NIC data (e.g., Maharastra)
    typo_fixes = {
        "maharastra": "Maharashtra",
        "maharashtra": "Maharashtra",
        "new delhi": "Delhi",
        "delhi": "Delhi",
        "uttarakhand": "Uttarakhand",
        "uttranchal": "Uttarakhand",
        "orissa": "Odisha",
        "pondicherry": "Puducherry",
        "tamilnadu": "Tamil Nadu",
        "jammu": "Jammu & Kashmir",
    }
    for key, canonical in typo_fixes.items():
        if key in combined:
            return canonical

    for st in INDIAN_STATES:
        if st.lower() in combined:
            return "Delhi" if st == "New Delhi" else st

    return s_val or "Unknown"


def parse_bond_details(bond_text: str) -> Tuple[str, str, str]:
    """
    Parse bond_applicable ('Yes'/'No'/'Verify'), bond_years, and bond_penalty_amount
    from the PDF bond field.
    """
    cleaned = clean_pdf_text(bond_text)
    lowered = cleaned.lower().strip()

    if not cleaned or lowered in ("na", "n/a", "nil", "no", "none", "no bond", "0", "0.00", "-", "not applicable"):
        return "No", "None", "₹0"

    if any(phrase in lowered for phrase in ("no bond", "not applicable", "there is no bond", "bond is not applicable")):
        return "No", "None", "₹0"

    # Extract years if mentioned
    years_match = re.search(r"(\d+(?:\.\d+)?)\s*(?:year|yr|years|yrs)", lowered)
    months_match = re.search(r"(\d+)\s*(?:month|months)", lowered)
    bond_years = ""
    if years_match:
        yr_num = years_match.group(1)
        bond_years = f"{yr_num} Year{'s' if yr_num != '1' else ''}"
    elif months_match:
        bond_years = f"{months_match.group(1)} Months"
    elif "month" in lowered or "year" in lowered or "service" in lowered:
        bond_years = "Refer Bond Terms"
    else:
        bond_years = "See Terms"

    # Extract penalty amount if mentioned
    amt_match = re.search(
        r"(?:₹|rs\.?|inr)?\s*([\d,]+(?:\.\d+)?)\s*(lakh|lakhs|lac|lacs|cr|crore|thousand)?",
        cleaned,
        flags=re.I,
    )
    penalty = ""
    # Find largest credible monetary token (>= 1000 or tagged lakh/cr)
    candidates = re.findall(
        r"(?:₹|rs\.?|inr)?\s*([\d,]+(?:\.\d+)?)\s*(lakh|lakhs|lac|lacs|cr|crore)?",
        cleaned,
        flags=re.I,
    )
    best_amt = ""
    for num_str, unit in candidates:
        raw_num = num_str.replace(",", "")
        try:
            val = float(raw_num)
        except ValueError:
            continue
        if unit:
            best_amt = f"₹{num_str} {unit.title()}"
            break
        if val >= 10000:
            best_amt = f"₹{int(val):,}" if val.is_integer() else f"₹{val:,.0f}"
            break

    if best_amt:
        penalty = best_amt
    else:
        penalty = cleaned[:120]

    # Special case: "Terms of University of Delhi applicable" or "As per State Govt"
    return "Yes", bond_years, penalty


def parse_hostel_info(male_cap: str, female_cap: str, hostel_fee_raw: str) -> Tuple[str, str]:
    """Derive clean hostel_available and hostel_fee strings."""
    m = clean_pdf_text(male_cap)
    f = clean_pdf_text(female_cap)
    fee = clean_pdf_text(hostel_fee_raw)

    def is_empty_or_no(val: str) -> bool:
        low = val.lower().strip()
        return (
            not val
            or low in ("na", "n/a", "-", "0", "nil", "no", "none")
            or "not avail" in low
            or "not avaial" in low
            or "no hostel" in low
            or "unavailable" in low
        )

    cap_parts = []
    if not is_empty_or_no(m):
        cap_parts.append(f"Male: {m}")
    if not is_empty_or_no(f):
        cap_parts.append(f"Female: {f}")

    combined_lower = f"{m} {f} {fee}".lower()
    if "in process" in combined_lower or "under construction" in combined_lower:
        available = "In Process"
    elif "not avail" in combined_lower or "not avaial" in combined_lower or "no hostel" in combined_lower:
        available = "No"
    elif cap_parts:
        available = f"Yes ({', '.join(cap_parts)})"
    elif is_empty_or_no(m) and is_empty_or_no(f):
        available = "No / Not Specified"
    else:
        available = "Check College"

    if not fee or fee.lower() in ("na", "n/a", "-"):
        clean_fee = "Not Specified"
    elif re.fullmatch(r"0+(?:\.0+)?", fee):
        clean_fee = "₹0 / Included or Check"
    elif re.fullmatch(r"[\d,]+(?:\.\d+)?", fee):
        clean_fee = f"₹{fee} / year"
    else:
        clean_fee = fee

    return available, clean_fee


def format_amount_text(val: str, suffix: str = "") -> str:
    cleaned = clean_pdf_text(val)
    if not cleaned or cleaned.upper() in ("NA", "N/A", "-"):
        return "Not Available"
    if re.fullmatch(r"[\d,]+(?:\.\d+)?", cleaned):
        try:
            num = float(cleaned.replace(",", ""))
            formatted = f"₹{int(num):,}" if num.is_integer() else f"₹{num:,.2f}"
            return f"{formatted}{suffix}"
        except ValueError:
            pass
    if cleaned.startswith("₹") and suffix and suffix.strip() not in cleaned.lower():
        return f"{cleaned}{suffix}"
    return cleaned


def parse_profile_pdf(
    pdf_bytes: bytes,
    institute_type: str,
    institute_code: str,
    dropdown_name: str,
    programs: List[str],
    bond_doc_available: bool = False,
) -> Dict[str, Any]:
    """Extract all table key-value pairs and full text from the official AACCC profile PDF."""
    kv: Dict[str, str] = {}
    ordered_kv: List[Tuple[str, str]] = []
    pages_text: List[str] = []

    with pdfplumber.open(io.BytesIO(pdf_bytes)) as pdf:
        for page in pdf.pages:
            txt = page.extract_text() or ""
            pages_text.append(clean_pdf_text_multiline(txt))
            tables = page.extract_tables() or []
            for table in tables:
                for row in table:
                    if not row or len(row) < 2:
                        continue
                    key = clean_pdf_text(row[0]).rstrip(":")
                    val = clean_pdf_text(row[1])
                    if key:
                        k_low = key.lower()
                        ordered_kv.append((k_low, val))
                        if k_low not in kv:
                            kv[k_low] = val

    raw_text = "\n".join(pages_text).strip()

    def get_field(*substrs: str) -> str:
        for k, v in kv.items():
            for sub in substrs:
                if sub in k:
                    return v
        return ""

    inst_name = get_field("name of the college") or re.sub(r"\s*\(\d+\)\s*$", "", dropdown_name).strip()
    address = get_field("complete mailing address")
    raw_state = get_field("state")
    state = infer_state(raw_state, address, dropdown_name)

    website = get_field("college website address")
    if website and website.upper() not in ("NA", "N/A", "-") and not website.startswith("http"):
        website = f"https://{website.lstrip('/')}"
    elif website.upper() in ("NA", "N/A", "-"):
        website = ""

    fee_1st = get_field("1st year")
    fee_2nd = get_field("2nd year")
    fee_3rd = get_field("3rd year")
    admission_fee = get_field("time of admission")
    mess_fee = get_field("mess availability")
    nri_fee = get_field("annual fee for nri")
    refund_policy = get_field("refund policy")

    tuition_fee = format_amount_text(fee_1st, " / year" if fee_1st and re.fullmatch(r"[\d,.]+", fee_1st.replace("₹", "")) else "")

    other_fee_parts = []
    if admission_fee and admission_fee.upper() not in ("NA", "N/A", "-"):
        other_fee_parts.append(f"At Admission: {admission_fee}")
    if fee_2nd and fee_2nd != fee_1st and fee_2nd.upper() not in ("NA", "N/A", "-"):
        other_fee_parts.append(f"2nd Yr: {fee_2nd}")
    if fee_3rd and fee_3rd != fee_1st and fee_3rd.upper() not in ("NA", "N/A", "-"):
        other_fee_parts.append(f"3rd Yr: {fee_3rd}")
    if mess_fee and mess_fee.upper() not in ("NA", "N/A", "-"):
        other_fee_parts.append(f"Mess/Other: {mess_fee}")
    if nri_fee and nri_fee not in ("0", "NA", "N/A", "-"):
        other_fee_parts.append(f"NRI: {nri_fee}")
    if refund_policy and refund_policy.upper() not in ("NA", "N/A", "-"):
        other_fee_parts.append(f"Refund: {refund_policy}")
    other_fees = " | ".join(other_fee_parts) if other_fee_parts else "Not Specified"

    stipend_y1 = format_amount_text(get_field("stipend paid to the students/month in 1st year", "1st year (inr)"))
    stipend_y2 = format_amount_text(get_field("stipend paid to the students/month in 2nd year", "2nd year (inr)"))
    stipend_y3 = format_amount_text(get_field("stipend paid to the students/month in 3rd year", "3rd year (inr)"))

    male_cap = get_field("hostel accommodation capacity for male")
    female_cap = get_field("hostel accommodation capacity for female")
    hostel_fee_raw = get_field("hostel fees per annum")
    hostel_available, hostel_fee = parse_hostel_info(male_cap, female_cap, hostel_fee_raw)

    bond_raw = get_field("bond amount with its term")
    bond_applicable, bond_years, bond_penalty = parse_bond_details(bond_raw)
    if bond_doc_available and bond_applicable == "No":
        bond_applicable = "Check Bond PDF"

    # Build clean contact details preserving section context from ordered_kv
    def get_section_contact(anchor_substr: str) -> Dict[str, str]:
        section: Dict[str, str] = {}
        in_sec = False
        for k, v in ordered_kv:
            if anchor_substr in k:
                in_sec = True
                section["name"] = v
                continue
            if in_sec:
                if any(stop in k for stop in ("name of registrar", "name of secretary", "name of head", "name of nodal")):
                    break
                if "designation" in k:
                    section["designation"] = v
                elif "tele no" in k:
                    section["tel"] = v
                elif "mobile no" in k:
                    section["mobile"] = v
                elif "e-mail" in k or "email" in k:
                    section["email"] = v
        return section

    dean_sec = get_section_contact("name of dean/principal/director")
    nodal_sec = get_section_contact("name of nodal officer")

    dean_name = dean_sec.get("name", "")
    dean_desig = dean_sec.get("designation", "")
    dean_tel = dean_sec.get("tel", "")
    dean_mob = dean_sec.get("mobile", "")
    dean_email = dean_sec.get("email", "")

    contact_lines = []
    if address:
        contact_lines.append(f"Address: {address}")
    if dean_name and dean_name.upper() != "NA":
        contact_lines.append(f"Head ({dean_desig or 'Principal/Director'}): {dean_name}")
    phones = [x for x in [dean_tel, dean_mob] if x and x.upper() != "NA"]
    if phones:
        contact_lines.append(f"Phone: {' / '.join(phones)}")
    if dean_email and dean_email.upper() != "NA":
        contact_lines.append(f"Email: {dean_email}")
    if nodal_sec.get("name") and nodal_sec["name"].upper() != "NA":
        nodal_str = f"Nodal Officer: {nodal_sec['name']}"
        if nodal_sec.get("mobile") and nodal_sec["mobile"].upper() != "NA":
            nodal_str += f" ({nodal_sec['mobile']})"
        if nodal_sec.get("email") and nodal_sec["email"].upper() != "NA":
            nodal_str += f" [{nodal_sec['email']}]"
        contact_lines.append(nodal_str)
    contact_details = " | ".join(contact_lines) if contact_lines else "See Official Profile"

    # Program string: join Ayurveda PG branches (or all programs)
    ay_programs = [p for p in programs if p not in ("--Select--", "All", "")]
    program_str = ", ".join(ay_programs) if ay_programs else "All PG Programs"

    return {
        "institute_type": institute_type,
        "institute_name": inst_name,
        "institute_code": institute_code,
        "state": state,
        "program": program_str,
        "tuition_fee": tuition_fee,
        "other_fees": other_fees,
        "hostel_available": hostel_available,
        "hostel_fee": hostel_fee,
        "stipend_year1": stipend_y1,
        "stipend_year2": stipend_y2,
        "stipend_year3": stipend_y3,
        "bond_applicable": bond_applicable,
        "bond_years": bond_years,
        "bond_penalty_amount": bond_penalty,
        "bond_terms_raw": clean_pdf_text(bond_raw),
        "website": website,
        "contact_details": contact_details,
        "raw_profile_text": raw_text,
    }


def clean_pdf_text_multiline(text: str) -> str:
    if not text:
        return ""
    s = re.sub(r"\?(?=\s*[\d,.])", "₹", text)
    return s.strip()


def save_progress(records: List[Dict[str, Any]]) -> None:
    """Save JSON and CSV atomically across project root and data directories."""
    PUBLIC_JSON_PATH.parent.mkdir(parents=True, exist_ok=True)
    SRC_JSON_PATH.parent.mkdir(parents=True, exist_ok=True)

    payload = {
        "metadata": {
            "source": "AACCC PG 2026 Official Institute Profile Portal",
            "source_url": TARGET_URL,
            "total_institutes": len(records),
            "exported_at": datetime.now(timezone.utc).isoformat(),
        },
        "profiles": records,
    }

    for path in (JSON_ROOT_PATH, PUBLIC_JSON_PATH, SRC_JSON_PATH):
        tmp_path = path.with_suffix(".json.tmp")
        with open(tmp_path, "w", encoding="utf-8") as f:
            json.dump(payload, f, indent=2, ensure_ascii=False)
        os.replace(tmp_path, path)

    tmp_csv = CSV_ROOT_PATH.with_suffix(".csv.tmp")
    with open(tmp_csv, "w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=CSV_COLUMNS, extrasaction="ignore")
        writer.writeheader()
        for r in records:
            writer.writerow(r)
    os.replace(tmp_csv, CSV_ROOT_PATH)
    print(f"  [SAVED] {len(records)} profiles -> {JSON_ROOT_PATH.name} & {CSV_ROOT_PATH.name}", flush=True)


def load_existing_progress() -> Tuple[List[Dict[str, Any]], Dict[str, Dict[str, Any]]]:
    """Load existing JSON output if present to support clean resume."""
    for candidate in (JSON_ROOT_PATH, PUBLIC_JSON_PATH):
        if candidate.exists():
            try:
                with open(candidate, "r", encoding="utf-8") as f:
                    data = json.load(f)
                profiles = data.get("profiles", []) if isinstance(data, dict) else data
                by_code = {str(p["institute_code"]): p for p in profiles if p.get("institute_code")}
                return profiles, by_code
            except Exception as e:
                print(f"[WARN] Could not load existing progress from {candidate}: {e}", flush=True)
    return [], {}


def select_and_wait_postback(page, select_id: str, value: str, timeout_ms: int = 30000) -> None:
    """Set chosen/ASP.NET dropdown value and wait for full-page __doPostBack navigation."""
    with page.expect_navigation(wait_until="domcontentloaded", timeout=timeout_ms):
        page.evaluate(
            """([sid, val]) => {
                const el = document.getElementById(sid);
                if (!el) throw new Error('Select element not found: ' + sid);
                el.value = val;
                if (typeof $ !== 'undefined') {
                    $('#' + sid).val(val).trigger('chosen:updated').trigger('change');
                } else {
                    el.dispatchEvent(new Event('change'));
                }
            }""",
            [select_id, value],
        )
    page.wait_for_selector(f"#{select_id}", state="attached", timeout=timeout_ms)


def get_dropdown_options(page, select_id: str) -> List[Dict[str, str]]:
    return page.eval_on_selector_all(
        f"#{select_id} option",
        "opts => opts.map(o => ({ value: o.value, text: (o.textContent || '').trim() }))",
    )


def run_exporter(headless: bool = False, delay_sec: float = POLITE_DELAY_SECONDS, limit: Optional[int] = None) -> None:
    print("=" * 72, flush=True)
    print("  AACCC PG 2026 Institute Profile Exporter (Playwright)", flush=True)
    print(f"  Target: {TARGET_URL}", flush=True)
    print(f"  Mode: {'Headless' if headless else 'Visible Browser'} | Delay: {delay_sec}s", flush=True)
    print("=" * 72, flush=True)

    existing_list, existing_by_code = load_existing_progress()
    if existing_by_code:
        print(f"[RESUME] Found {len(existing_by_code)} previously exported institutes. Skipping those.", flush=True)

    results_by_code: Dict[str, Dict[str, Any]] = dict(existing_by_code)
    new_count = 0

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=headless, slow_mo=50 if not headless else 0)
        context = browser.new_context(
            ignore_https_errors=True,
            viewport={"width": 1366, "height": 860},
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
        )
        page = context.new_page()

        try:
            page.goto(TARGET_URL, wait_until="domcontentloaded", timeout=45000)
            page.wait_for_selector("#ctl00_ContentPlaceHolder1_ddlInstType", state="attached", timeout=30000)

            for type_code, type_label in INSTITUTE_TYPES:
                print(f"\n[TYPE] Switching to: {type_label} ({type_code})", flush=True)
                try:
                    select_and_wait_postback(page, "ctl00_ContentPlaceHolder1_ddlInstType", type_code)
                except Exception as e:
                    print(f"  [WARN] Retry loading page for type {type_code}: {e}", flush=True)
                    page.goto(TARGET_URL, wait_until="domcontentloaded", timeout=45000)
                    select_and_wait_postback(page, "ctl00_ContentPlaceHolder1_ddlInstType", type_code)

                inst_options = get_dropdown_options(page, "ctl00_ContentPlaceHolder1_ddlInstitutes")
                institutes = [
                    opt for opt in inst_options
                    if opt["value"] not in ("--Select--", "All", "0", "")
                ]
                print(f"  Found {len(institutes)} institutes under {type_label}.", flush=True)

                for idx, inst in enumerate(institutes, start=1):
                    if limit is not None and new_count >= limit:
                        print(f"[LIMIT] Reached limit of {limit} new institutes.", flush=True)
                        break

                    inst_code = inst["value"].strip()
                    inst_label = inst["text"]

                    if inst_code in results_by_code:
                        print(f"  [{idx}/{len(institutes)}] SKIP (cached): {inst_code} - {inst_label[:55]}", flush=True)
                        continue

                    print(f"  [{idx}/{len(institutes)}] Fetching {inst_code}: {inst_label[:65]}", flush=True)

                    success = False
                    for attempt in range(1, 4):
                        try:
                            # Ensure Institute Type is still selected on current page
                            cur_type = page.eval_on_selector("#ctl00_ContentPlaceHolder1_ddlInstType", "el => el.value")
                            if cur_type != type_code:
                                select_and_wait_postback(page, "ctl00_ContentPlaceHolder1_ddlInstType", type_code)

                            # 1. Select Institute -> ASP.NET Postback populates ddlprogram
                            select_and_wait_postback(page, "ctl00_ContentPlaceHolder1_ddlInstitutes", inst_code)

                            prog_options = get_dropdown_options(page, "ctl00_ContentPlaceHolder1_ddlprogram")
                            prog_names = [
                                o["text"] for o in prog_options
                                if o["value"] not in ("--Select--", "All", "0", "")
                            ]

                            # Select 'All' programs (or first valid program) before Submit
                            prog_values = [o["value"] for o in prog_options]
                            target_prog = "All" if "All" in prog_values else (prog_options[-1]["value"] if prog_options else "")
                            if target_prog:
                                page.evaluate(
                                    """(val) => {
                                        const el = document.getElementById('ctl00_ContentPlaceHolder1_ddlprogram');
                                        if (el) {
                                            el.value = val;
                                            if (typeof $ !== 'undefined') $('#ctl00_ContentPlaceHolder1_ddlprogram').val(val).trigger('chosen:updated');
                                        }
                                    }""",
                                    target_prog,
                                )

                            # 2. Click Submit -> Postback renders GrViewInstitute
                            with page.expect_navigation(wait_until="domcontentloaded", timeout=30000):
                                page.click("#ctl00_ContentPlaceHolder1_btnsubmit")

                            # Check if Bond Document link is available in row
                            bond_doc_available = page.locator("#ctl00_ContentPlaceHolder1_GrViewInstitute_ctl02_lnkviewBond").count() > 0

                            # 3. Click View Profile -> Postback opens ModalPopup with <object data="...ashx">
                            view_btn = page.locator("#ctl00_ContentPlaceHolder1_GrViewInstitute_ctl02_lnkviewprofile")
                            if view_btn.count() == 0:
                                print(f"    [WARN] No 'View Profile' button found for {inst_code}", flush=True)
                                break

                            with page.expect_navigation(wait_until="domcontentloaded", timeout=30000):
                                view_btn.click()

                            obj_loc = page.locator("#ctl00_ContentPlaceHolder1_pnlImg object")
                            pdf_rel_url = obj_loc.get_attribute("data") if obj_loc.count() > 0 else None
                            if not pdf_rel_url:
                                pdf_rel_url = f"/Applicant/Handler/ViewInstituteProfileDetailsDynamic.ashx?boardId=141022621&InstituteId={inst_code}"

                            full_pdf_url = BASE_URL + pdf_rel_url if pdf_rel_url.startswith("/") else pdf_rel_url
                            resp = context.request.get(full_pdf_url, timeout=30000)
                            if resp.status != 200 or len(resp.body()) < 200:
                                raise RuntimeError(f"Unexpected PDF response status={resp.status}, size={len(resp.body())}")

                            record = parse_profile_pdf(
                                pdf_bytes=resp.body(),
                                institute_type=type_label,
                                institute_code=inst_code,
                                dropdown_name=inst_label,
                                programs=prog_names,
                                bond_doc_available=bond_doc_available,
                            )

                            results_by_code[inst_code] = record
                            new_count += 1
                            success = True

                            print(
                                f"    ✓ {record['state']} | Fee: {record['tuition_fee'][:35]} | "
                                f"Stipend Y1: {record['stipend_year1']} | Bond: {record['bond_applicable']}",
                                flush=True,
                            )

                            if new_count % SAVE_EVERY_N == 0:
                                save_progress(list(results_by_code.values()))

                            time.sleep(delay_sec)
                            break

                        except (PlaywrightTimeoutError, Exception) as exc:
                            print(f"    [RETRY {attempt}/3] Error for {inst_code}: {exc}", flush=True)
                            time.sleep(2.5 * attempt)
                            try:
                                page.goto(TARGET_URL, wait_until="domcontentloaded", timeout=45000)
                                select_and_wait_postback(page, "ctl00_ContentPlaceHolder1_ddlInstType", type_code)
                            except Exception:
                                pass

                    if not success:
                        print(f"    [FAILED] Skipping {inst_code} after retries (will retry on next resume).", flush=True)

                if limit is not None and new_count >= limit:
                    break

        finally:
            if results_by_code:
                save_progress(list(results_by_code.values()))
            browser.close()

    print("\n" + "=" * 72, flush=True)
    print(f"  Export Complete! Total Institutes Saved: {len(results_by_code)} (New this run: {new_count})", flush=True)
    print(f"  JSON: {JSON_ROOT_PATH}", flush=True)
    print(f"  CSV : {CSV_ROOT_PATH}", flush=True)
    print("=" * 72, flush=True)


def main():
    parser = argparse.ArgumentParser(description="Export AACCC PG 2026 Institute Profiles using Playwright.")
    parser.add_argument("--headless", action="store_true", help="Run Chromium in headless mode (default is visible browser)")
    parser.add_argument("--delay", type=float, default=POLITE_DELAY_SECONDS, help="Polite delay in seconds between requests (default: 1.5)")
    parser.add_argument("--limit", type=int, default=None, help="Optional limit on number of new colleges to fetch")
    args = parser.parse_args()

    run_exporter(headless=args.headless, delay_sec=args.delay, limit=args.limit)


if __name__ == "__main__":
    main()
