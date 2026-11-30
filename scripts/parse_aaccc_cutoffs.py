#!/usr/bin/env python3
"""
scripts/parse_aaccc_cutoffs.py

Official AACCC Allotment PDF-to-JSON Cutoff Parser for Vedabhyas College Predictor.
Reads official AACCC PG Ayurveda Allotment Result PDFs placed in raw_pdfs/ folder
(e.g., aaccc_2026_r2.pdf, aaccc_2025_r1.pdf, etc.),
extracts allotment rows using pdfplumber, normalizes colleges, branches, categories,
groups by (College, Branch, Quota, Allotted Category, Round), and calculates:
  - opening_rank (minimum AIR)
  - closing_rank (maximum AIR)
  - seats_allotted (row count)

Exports clean aggregated dataset to public/data/aaccc_2026_r2_cutoffs.json,
public/data/aaccc_2025_cutoffs.json, and their src/ counterparts.
"""

import os
import re
import json
import glob
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import List, Dict, Any, Optional, Tuple

try:
    import pdfplumber
except ImportError:
    print("[ERROR] pdfplumber is not installed. Please install it with: pip install pdfplumber")
    sys.exit(1)

PROJECT_ROOT = Path(__file__).resolve().parent.parent
RAW_PDFS_DIR = PROJECT_ROOT / "raw_pdfs"
PUBLIC_DATA_DIR = PROJECT_ROOT / "public" / "data"
SRC_DATA_DIR = PROJECT_ROOT / "src" / "data"
COLLEGES_JSON_PATH = SRC_DATA_DIR / "colleges.json"

# Standard AYUSH Branches normalization mapping
BRANCH_MAP = {
    "kayachikitsa": "Kayachikitsa",
    "kaya chikitsa": "Kayachikitsa",
    "shalya": "Shalya Tantra",
    "shalya tantra": "Shalya Tantra",
    "samanya shalya": "Shalya Tantra",
    "kshar karma": "Shalya Tantra",
    "prasuti": "Prasuti Tantra / Stri Roga",
    "stri roga": "Prasuti Tantra / Stri Roga",
    "stree roga": "Prasuti Tantra / Stri Roga",
    "stree roga-prasuti tantra": "Prasuti Tantra / Stri Roga",
    "prasuti tantra": "Prasuti Tantra / Stri Roga",
    "panchakarma": "Panchakarma",
    "pancha karma": "Panchakarma",
    "kaumarbhritya": "Kaumarbhritya / Bala Roga",
    "kaumarabhritya": "Kaumarbhritya / Bala Roga",
    "bala roga": "Kaumarbhritya / Bala Roga",
    "shalakya": "Shalakya Tantra",
    "shalakya tantra": "Shalakya Tantra",
    "shalakya-netra": "Shalakya Tantra",
    "shalakya-karna": "Shalakya Tantra",
    "netra roga": "Shalakya Tantra",
    "shiroroga": "Shalakya Tantra",
    "dravyaguna": "Dravyaguna Vijnana",
    "dravyaguna vijana": "Dravyaguna Vijnana",
    "dravyaguna vigyana": "Dravyaguna Vijnana",
    "dravyaguna vijnana": "Dravyaguna Vijnana",
    "rasa shastra": "Rasa Shastra & BK",
    "rasashastra": "Rasa Shastra & BK",
    "rasa shastra & bhaishajya kalpana": "Rasa Shastra & BK",
    "rasashastra evum bhaishajya kalpana": "Rasa Shastra & BK",
    "bhaishajya kalpana": "Rasa Shastra & BK",
    "roga nidana": "Roga Nidana",
    "roganidana": "Roga Nidana",
    "roganidana-vikritivijnana": "Roga Nidana",
    "roga nidana & vikriti vigyana": "Roga Nidana",
    "vikriti vijnana": "Roga Nidana",
    "agada tantra": "Agada Tantra",
    "agada tantra and vidhi vaidyaka": "Agada Tantra",
    "agada tantra evum vidhi vaidhyaka": "Agada Tantra",
    "swasthavritta": "Swasthavritta",
    "swasthavritta and yoga": "Swasthavritta",
    "swasthavritta & yoga": "Swasthavritta",
    "samhita": "Samhita & Siddhanta",
    "ayurveda samhita": "Samhita & Siddhanta",
    "ayurveda samhita and siddhanta": "Samhita & Siddhanta",
    "samhita & siddhanta": "Samhita & Siddhanta",
    "siddhanta": "Samhita & Siddhanta",
    "kriya sharir": "Kriya Sharira",
    "kriya sharira": "Kriya Sharira",
    "rachana sharir": "Rachana Sharira",
    "rachana sharira": "Rachana Sharira",
    "manasaroga": "Manovigyana & Manasroga",
    "manovijnana": "Manovigyana & Manasroga",
    "manasaroga and manovijnana": "Manovigyana & Manasroga",
    "rasayana": "Rasayana & Vajikarana",
    "vajikarana": "Rasayana & Vajikarana",
    "rasayana and vajikarana": "Rasayana & Vajikarana",
}

# Category normalization mapping
CATEGORY_MAP = {
    "open": ("General", "OPEN"),
    "general": ("General", "OPEN"),
    "ur": ("General", "OPEN"),
    "gen": ("General", "OPEN"),
    "unreserved": ("General", "OPEN"),
    "obc": ("OBC", "OBC"),
    "bc": ("OBC", "OBC"),
    "obc-ncl": ("OBC", "OBC"),
    "ews": ("EWS", "EWS"),
    "ew": ("EWS", "EWS"),
    "sc": ("SC", "SC"),
    "st": ("ST", "ST"),
    "open pwd": ("General", "OPEN PwD"),
    "obc pwd": ("OBC", "OBC PwD"),
    "sc pwd": ("SC", "SC PwD"),
    "st pwd": ("ST", "ST PwD"),
    "ews pwd": ("EWS", "EWS PwD"),
    "pwd": ("General", "PwD"),
    "gnyes": ("General", "OPEN PwD"),
}

# Quota normalization mapping
QUOTA_MAP = {
    "central universites": ("Central Universities / National Institutes", "AIQ"),
    "national institutions": ("Central Universities / National Institutes", "AIQ"),
    "national institute": ("Central Universities / National Institutes", "AIQ"),
    "banaras hindu university": ("Banaras Hindu University (BHU)", "AIQ"),
    "all india quota goverment": ("All India Quota (Govt)", "AIQ"),
    "all india quota govt aided": ("All India Quota (Govt-Aided)", "AIQ"),
    "all india": ("All India Quota", "AIQ"),
    "aiq": ("All India Quota", "AIQ"),
    "management": ("Deemed / Paid Seats Quota", "Deemed/Mgt"),
    "paid": ("Deemed / Paid Seats Quota", "Deemed/Mgt"),
    "state": ("State Quota", "State"),
}


def load_known_colleges() -> List[Dict[str, Any]]:
    """Loads known colleges from colleges.json for canonical mapping."""
    if COLLEGES_JSON_PATH.exists():
        try:
            with open(COLLEGES_JSON_PATH, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception as e:
            print(f"[WARN] Could not load colleges.json: {e}")
    return []


def match_college(raw_name: str, known_colleges: List[Dict[str, Any]]) -> Tuple[str, Optional[str]]:
    """
    Matches raw institute string from PDF to canonical name and id.
    Returns (canonical_name, college_id).
    """
    clean_raw = re.sub(r"\s+", " ", raw_name).strip()
    lowered = clean_raw.lower()

    # Exact keywords for AACCC official allotment institute names (specific institutes before generic cities)
    keywords = [
        ("panchkula", "nia-panchkula", "National Institute of Ayurveda Satellite Campus, Panchkula"),
        ("dhargal", "aiia-goa", "All India Institute of Ayurveda (AIIA), Dhargal, Goa"),
        ("north goa", "aiia-goa", "All India Institute of Ayurveda (AIIA), Dhargal, Goa"),
        ("sarita vihar", "aiia-delhi", "All India Institute of Ayurveda (AIIA), New Delhi"),
        ("all india institute of ayurveda, sarita", "aiia-delhi", "All India Institute of Ayurveda (AIIA), New Delhi"),
        ("banaras hindu university", "bhu-varanasi", "Faculty of Ayurveda, IMS, Banaras Hindu University"),
        ("faculty of ayurveda, institute of medical sciences", "bhu-varanasi", "Faculty of Ayurveda, IMS, Banaras Hindu University"),
        ("national institute of ayurveda, jaipur", "nia-jaipur", "National Institute of Ayurveda (Deemed to be University), Jaipur"),
        ("nia, jaipur", "nia-jaipur", "National Institute of Ayurveda (Deemed to be University), Jaipur"),
        ("institute of teaching and research in ayurveda", "itra-jamnagar", "Institute of Teaching and Research in Ayurveda (ITRA), Jamnagar"),
        ("jamnagar", "itra-jamnagar", "Institute of Teaching and Research in Ayurveda (ITRA), Jamnagar"),
        ("north eastern institute", "neiah-shillong", "North Eastern Institute of Ayurveda & Homoeopathy (NEIAH), Shillong"),
        ("shillong", "neiah-shillong", "North Eastern Institute of Ayurveda & Homoeopathy (NEIAH), Shillong"),
        ("tibbia", "tibbia-delhi", "Ayurvedic & Unani Tibbia College, Karol Bagh, New Delhi"),
        ("brahm prakash", "cbpacs-delhi", "Ch. Brahm Prakash Ayurved Charak Sansthan, New Delhi"),
        ("podar", "podar-mumbai", "R.A. Podar Ayurvedic Medical College, Worli, Mumbai"),
        ("tilak", "tilak-pune", "Tilak Ayurved Mahavidyalaya, Pune"),
        ("sumatibhai", "hadapsar-pune", "Sumatibhai Shah Ayurved Mahavidyalaya, Malwadi, Hadapsar, Pune"),
        ("akhandanand", "akhandanand-ahmedabad", "Govt. Akhandanand Ayurved College, Ahmedabad"),
        ("khushilal", "khushilal-bhopal", "Pt. Khushilal Sharma Govt. Ayurveda College, Bhopal"),
        ("rishikul", "rishikul-haridwar", "Rishikul Govt. PG Ayurvedic College & Hospital, Haridwar"),
        ("gurukul", "gurukul-haridwar", "Uttarakhand Ayurved University, Gurukul Campus, Haridwar"),
        ("state ayurvedic college, lucknow", "sac-lucknow", "State Ayurvedic College & Hospital, Lucknow"),
        ("tudiyaganj lucknow", "sac-lucknow", "State Ayurvedic College & Hospital, Lucknow"),
        ("jayendra saraswathi", "sjsac-chennai", "Sri Jayendra Saraswathi Ayurveda College, Chennai"),
        ("patna", "gac-patna", "Govt. Ayurvedic College & Hospital, Patna"),
        ("guwahati", "gac-guwahati", "Govt. Ayurvedic College, Jalukbari, Guwahati"),
        ("raipur", "gac-raipur", "Shri Narayan Prasad Awasthi Govt. Ayurveda College, Raipur"),
        ("thiruvananthapuram", "gac-trivandrum", "Govt. Ayurveda College, Thiruvananthapuram"),
        ("tripunithura", "gac-tripunithura", "Govt. Ayurveda College, Tripunithura, Ernakulam"),
        ("kannur", "gac-kannur", "Govt. Ayurveda College, Kannur, Kerala"),
        ("mysuru", "gamc-mysuru", "Govt. Ayurveda Medical College, Mysuru"),
        ("bengaluru", "gamc-bengaluru", "Govt. Ayurveda Medical College, Bangalore"),
        ("bangalore", "gamc-bengaluru", "Govt. Ayurveda Medical College, Bangalore"),
        ("nanded", "gac-nanded", "Govt. Ayurved College, Nanded"),
        ("nagpur", "gac-nagpur", "Govt. Ayurved College, Sakkardara, Nagpur"),
        ("osmanabad", "gac-osmanabad", "Govt. Ayurved College, Osmanabad"),
        ("patiala", "gac-patiala", "Govt. Ayurvedic College, Patiala"),
        ("kurukshetra", "skgac-kurukshetra", "Shri Krishna Govt. Ayurvedic College, Kurukshetra"),
        ("gwalior", "gac-gwalior", "Govt. Autonomous Ayurved College, Gwalior"),
        ("jabalpur", "gac-jabalpur", "Govt. Autonomous Ayurved College, Jabalpur"),
        ("rewa", "gac-rewa", "Govt. Autonomous Ayurved College, Rewa"),
        ("ujjain", "gac-ujjain", "Govt. Dhanwantari Ayurved College, Ujjain"),
        ("indore", "gac-indore", "Govt. Autonomous Ashtang Ayurved College, Indore"),
        ("jb roy", "jbroy-kolkata", "J.B. Roy State Ayurvedic Medical College & Hospital, Kolkata"),
        ("post-graduate ayurved education and research, kolkatta", "ipgaer-kolkata", "Institute of Post-Graduate Ayurved Education & Research (IPGAE&R), Kolkata"),
        ("dsrrau", "dsrrau-jodhpur", "University College of Ayurveda, DSRRAU, Jodhpur"),
        ("sarvepalli", "dsrrau-jodhpur", "University College of Ayurveda, DSRRAU, Jodhpur"),
        ("madan mohan malviya", "mmm-udaipur", "Madan Mohan Malviya Govt. Ayurved College, Udaipur"),
        ("varanasi uttar pradesh", "gac-varanasi", "Govt. Ayurveda College & Hospital, Chaukaghat, Varanasi"),
        ("bareilly", "gac-bareilly", "State Ayurvedic College, Bareilly"),
        ("banda", "gac-banda", "State Ayurvedic College, Atarra, Banda"),
        ("jhansi", "gac-jhansi", "Bundelkhand Govt. Ayurvedic College, Jhansi"),
        ("sdm udupi", "sdm-udupi", "SDM College of Ayurveda, Kuthpady, Udupi"),
        ("sdm hassan", "sdm-hassan", "SDM College of Ayurveda & Hospital, Hassan"),
        ("kankanawadi", "kle-belagavi", "KLE Shri B.M. Kankanawadi Ayurveda Mahavidyalaya, Belagavi"),
        ("kle university", "kle-belagavi", "KLE Shri B.M. Kankanawadi Ayurveda Mahavidyalaya, Belagavi"),
        ("jss", "jss-mysuru", "JSS Ayurveda Medical College, Mysuru"),
        ("amrita", "amrita-kollam", "Amrita School of Ayurveda, Vallikkavu, Kollam"),
        ("bharati vidyapeeth", "bvdu-pune", "Bharati Vidyapeeth Deemed University College of Ayurved, Pune"),
        ("pimpri", "dypatil-pune", "Dr. D.Y. Patil College of Ayurved & Research Centre, Pimpri, Pune"),
        ("nerul", "dypatil-navi-mumbai", "Dr. D.Y. Patil College of Ayurved & Research Institute, Navi Mumbai"),
        ("padamshri dr. dy patil", "dypatil-navi-mumbai", "Dr. D.Y. Patil College of Ayurved & Research Institute, Navi Mumbai"),
        ("parul", "parul-vadodara", "Parul Institute of Ayurved, Vadodara"),
        ("datta meghe", "datta-meghe-wardha", "Mahatma Gandhi Ayurved College (Datta Meghe), Wardha"),
        ("mahatma gandhi ayurved", "datta-meghe-wardha", "Mahatma Gandhi Ayurved College (Datta Meghe), Wardha"),
        ("salod hirapur", "datta-meghe-wardha", "Mahatma Gandhi Ayurved College (Datta Meghe), Wardha"),
        ("vijayawada", "gac-vijayawada", "Dr. N.R.S. Govt. Ayurvedic College, Vijayawada"),
        ("dr. burugula rama krishna rao", "brkr-hyderabad", "Dr. BRKR Govt. Ayurvedic Medical College, Hyderabad"),
        ("balangir", "gac-balangir", "Govt. Ayurvedic College, Balangir, Odisha"),
        ("akhnoor", "gamc-akhnoor", "Govt. Ayurvedic Medical College, Akhnoor, Jammu"),
        ("kaviraj ananta tripathy", "kats-berhampur", "KATS Ayurvedic College & Hospital, Ankushpur, Berhampur"),
        ("pilibhit", "lalithari-pilibhit", "Lalit Hari State PG Ayurveda College, Pilibhit"),
        ("gorakhnath", "mggau-gorakhpur", "Mahayogi Guru Gorakhnath AYUSH University, Gorakhpur"),
        ("paprola", "paprola-hp", "Rajiv Gandhi Govt. PG Ayurvedic College, Paprola"),
        ("smbt", "smbt-nashik", "SMBT Ayurved College & Hospital, Igatpuri, Nashik"),
        ("bhavnagar", "shethjp-bhavnagar", "Sheth J.P. Govt. Ayurved College, Bhavnagar"),
        ("maru singh", "msm-sonipat", "Shri Maru Singh Memorial Institute of Ayurved, Sonipat"),
        ("venkateswara", "sv-tirupati", "Sri Venkateswara Ayurvedic College, Tirupati"),
        ("bellary", "taranath-bellary", "Taranath Govt. Ayurvedic Medical College, Bellary"),
        ("taranath", "taranath-bellary", "Taranath Govt. Ayurvedic Medical College, Bellary"),
        ("kottakkal", "vpsv-kottakkal", "Vaidyaratnam P.S. Varier Ayurveda College, Kottakkal"),
        ("vaidyaratnam p.s.varier", "vpsv-kottakkal", "Vaidyaratnam P.S. Varier Ayurveda College, Kottakkal"),
        ("ollur", "vaidyaratnam-ollur", "Vaidyaratnam Ayurveda College, Ollur, Thrissur"),
        ("thaikattussery", "vaidyaratnam-ollur", "Vaidyaratnam Ayurveda College, Ollur, Thrissur"),
        ("junagadh", "gac-junagadh", "Govt. Ayurved College, Junagadh"),
        ("puri", "gopabandhu-puri", "Gopabandhu Ayurveda Mahavidyalaya, Puri"),
        ("gopabandhu", "gopabandhu-puri", "Gopabandhu Ayurveda Mahavidyalaya, Puri"),
        ("vadodara", "gac-vadodara", "Govt. Ayurveda College, Vadodara"),
    ]

    for item in keywords:
        kw = item[0]
        cid = item[1]
        cname_fallback = item[2] if len(item) > 2 else clean_raw
        if kw in lowered:
            # Check in known colleges for matching ID
            match = next((c for c in known_colleges if c.get("id") == cid), None)
            if match:
                return match["name"], cid
            return cname_fallback, cid

    # Fallback substring match in known_colleges
    for col in known_colleges:
        c_name = col.get("name", "").lower()
        c_short = col.get("shortName", "").lower()
        if (c_short and len(c_short) > 3 and c_short in lowered) or (c_name and len(c_name) > 6 and (c_name in lowered or lowered in c_name)):
            return col["name"], col["id"]

    return clean_raw, None


def normalize_branch(raw_branch: str) -> str:
    """Normalizes raw course/branch string from AACCC PDF to canonical specialty."""
    clean = re.sub(r"^(m\.?d\.?|m\.?s\.?)\s*(ayurveda|ayur)?\s*(-|–|in)?\s*", "", raw_branch, flags=re.IGNORECASE)
    clean = clean.replace("(", " ").replace(")", " ").replace("/", " ").strip()
    lowered = clean.lower()

    for k, v in BRANCH_MAP.items():
        if k in lowered:
            return v

    return clean.title() if clean else "General Ayurveda"


def normalize_category(raw_cat: str) -> Tuple[str, str]:
    """
    Normalizes category code to (display_category, canonical_code).
    e.g., 'Open' -> ('General', 'OPEN')
    """
    clean = raw_cat.strip()
    lowered = clean.lower()

    if lowered in CATEGORY_MAP:
        return CATEGORY_MAP[lowered]

    for k, (disp, code) in CATEGORY_MAP.items():
        if k in lowered:
            return disp, code

    return "General", "OPEN"


def normalize_quota(raw_quota: str) -> Tuple[str, str]:
    """
    Normalizes quota string to (quota_name, quota_type).
    e.g., 'Central Universites...' -> ('Central Universities / National Institutes', 'AIQ')
    """
    lowered = raw_quota.lower().strip()
    for k, (name, qtype) in QUOTA_MAP.items():
        if k in lowered:
            return name, qtype
    return "All India Quota", "AIQ"


def infer_round(filename: str, doc_text: str = "") -> str:
    """Infers the counselling round from filename or document content."""
    fname = filename.lower()
    if "svr" in fname or "stray" in fname or "vacancy" in fname:
        return "Stray Vacancy Round"
    if "r3" in fname or "round_3" in fname or "round 3" in fname or "round3" in fname:
        return "Round 3"
    if "r2" in fname or "round_2" in fname or "round 2" in fname or "round2" in fname:
        return "Round 2"
    if "r1" in fname or "round_1" in fname or "round 1" in fname or "round1" in fname:
        return "Round 1"

    lowered_doc = doc_text.lower()
    if "round 2" in lowered_doc or "round-2" in lowered_doc:
        return "Round 2"
    if "round 3" in lowered_doc or "round-3" in lowered_doc:
        return "Round 3"
    if "round 1" in lowered_doc or "round-1" in lowered_doc:
        return "Round 1"

    return "Round 2"


def parse_aaccc_pdf(pdf_path: Path, known_colleges: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """
    Extracts allotment rows from an AACCC Allotment PDF using pdfplumber.
    Handles both single-round and multi-column Round 2 layouts.
    """
    print(f"\n[PARSER] Processing: {pdf_path.name}")
    raw_records = []
    
    round_name = infer_round(pdf_path.name)
    total_pages = 0

    with pdfplumber.open(pdf_path) as pdf:
        total_pages = len(pdf.pages)
        print(f"  • Total Pages: {total_pages} | Target Round: {round_name}")

        for page_idx, page in enumerate(pdf.pages):
            tables = page.extract_tables()
            if not tables:
                continue

            for table in tables:
                if not table:
                    continue

                for row in table:
                    if not row or len(row) < 7:
                        continue

                    # Check for S.No in col 0
                    sno_str = str(row[0] or "").strip()
                    if not sno_str.isdigit():
                        continue

                    # Rank is in col 1
                    raw_rank_str = str(row[1] or "").replace(",", "").strip()
                    rank_match = re.search(r"\b(\d+(\.\d+)?)\b", raw_rank_str)
                    if not rank_match:
                        continue
                    try:
                        rank = float(rank_match.group(1))
                    except ValueError:
                        continue

                    # Check if this is the standard Round 2 layout (len >= 13)
                    if len(row) >= 13:
                        raw_quota = str(row[7] or "").replace("\n", " ").strip()
                        raw_inst = str(row[-6] or "").replace("\n", " ").strip()
                        raw_course = str(row[-5] or "").replace("\n", " ").strip()
                        raw_allot_cat = str(row[-4] or "").replace("\n", " ").strip()
                        raw_cand_cat = str(row[-3] or "").replace("\n", " ").strip()
                    else:
                        # Fallback for standard 7-8 column single-round PDFs
                        raw_quota = str(row[3] or "All India Quota").replace("\n", " ").strip()
                        raw_inst = str(row[4] or "").replace("\n", " ").strip()
                        raw_course = str(row[5] or "").replace("\n", " ").strip()
                        raw_allot_cat = str(row[6] or "OPEN").replace("\n", " ").strip()
                        raw_cand_cat = str(row[7] if len(row) > 7 else raw_allot_cat).replace("\n", " ").strip()

                    if not raw_inst or len(raw_inst) < 3 or raw_inst == "-":
                        continue

                    # Check if PwD / Divyangjan
                    is_pwd = (
                        "pwd" in raw_allot_cat.lower()
                        or "pwd" in raw_cand_cat.lower()
                        or "gnyes" in raw_cand_cat.lower()
                        or "gnyes" in raw_allot_cat.lower()
                    )

                    # Normalize fields
                    canon_college, college_id = match_college(raw_inst, known_colleges)
                    canon_branch = normalize_branch(raw_course)
                    category, allot_cat_code = normalize_category(raw_allot_cat)
                    if is_pwd and "pwd" not in allot_cat_code.lower():
                        allot_cat_code = f"{allot_cat_code} PwD"
                    quota_name, quota_type = normalize_quota(raw_quota)

                    raw_records.append({
                        "sno": int(sno_str),
                        "rank": rank,
                        "college": canon_college,
                        "college_id": college_id,
                        "branch": canon_branch,
                        "quota": quota_name,
                        "quota_type": quota_type,
                        "category": category,
                        "allotted_category": allot_cat_code,
                        "is_pwd": is_pwd,
                        "round": round_name
                    })

    print(f"  ✓ Parsed {len(raw_records)} valid allotment records from {pdf_path.name}")
    return raw_records


def aggregate_cutoffs(records: List[Dict[str, Any]]) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    """
    Groups allotment rows by (College, Branch, Quota, Category, Allotted Category, Round, Is PwD)
    and calculates:
      - opening_rank (min AIR)
      - closing_rank (max AIR)
      - seats_allotted (count)
    Also constructs a college_summary lookup dictionary where non-PwD and PwD cutoffs are strictly separated.
    """
    grouped: Dict[Tuple[str, str, str, str, str, str, bool], Dict[str, Any]] = {}

    for r in records:
        key = (
            r["college"],
            r["branch"],
            r["quota"],
            r["category"],
            r.get("allotted_category", "OPEN"),
            r["round"],
            r.get("is_pwd", False)
        )

        rank = r.get("rank")
        if rank is not None:
            if key not in grouped:
                grouped[key] = {
                    "college": r["college"],
                    "college_id": r.get("college_id"),
                    "branch": r["branch"],
                    "quota": r["quota"],
                    "quota_type": r.get("quota_type", "AIQ"),
                    "category": r["category"],
                    "allotted_category": r.get("allotted_category", "OPEN"),
                    "is_pwd": r.get("is_pwd", False),
                    "round": r["round"],
                    "ranks": [rank]
                }
            else:
                grouped[key]["ranks"].append(rank)

    aggregated = []
    college_summary: Dict[str, Dict[str, Any]] = {}

    for item in grouped.values():
        ranks = sorted(item["ranks"])
        out_item = {
            "college": item["college"],
            "college_id": item["college_id"],
            "branch": item["branch"],
            "quota": item["quota"],
            "quota_type": item["quota_type"],
            "category": item["category"],
            "allotted_category": item["allotted_category"],
            "is_pwd": item["is_pwd"],
            "round": item["round"],
            "opening_rank": ranks[0],
            "closing_rank": ranks[-1],
            "seats_allotted": len(ranks)
        }
        aggregated.append(out_item)

        cid = out_item.get("college_id")
        if cid:
            if cid not in college_summary:
                college_summary[cid] = {
                    "name": out_item["college"],
                    "closing_ranks_by_category": {},
                    "pwd_closing_ranks": {},
                    "branches": set(),
                    "total_seats": 0
                }
            
            # CRITICAL: Standard closing_ranks_by_category reflects ONLY regular non-PwD seats!
            if not out_item["is_pwd"]:
                cat = out_item["category"]
                c_rank = out_item["closing_rank"]
                curr_max = college_summary[cid]["closing_ranks_by_category"].get(cat, 0)
                if c_rank > curr_max:
                    college_summary[cid]["closing_ranks_by_category"][cat] = c_rank
            else:
                # PwD seats tracked separately to avoid polluting standard merit cutoffs
                pwd_cat = out_item["allotted_category"]
                c_rank = out_item["closing_rank"]
                curr_max = college_summary[cid]["pwd_closing_ranks"].get(pwd_cat, 0)
                if c_rank > curr_max:
                    college_summary[cid]["pwd_closing_ranks"][pwd_cat] = c_rank

            college_summary[cid]["branches"].add(out_item["branch"])
            college_summary[cid]["total_seats"] += out_item["seats_allotted"]

    for cid, summ in college_summary.items():
        summ["branches"] = sorted(list(summ["branches"]))

    return aggregated, college_summary


def main():
    print("=" * 70)
    print("  Official AACCC Allotment PDF-to-JSON Cutoff Parser")
    print("  Vedabhyas AIAPGET 2026 Engine")
    print("=" * 70)

    RAW_PDFS_DIR.mkdir(parents=True, exist_ok=True)
    PUBLIC_DATA_DIR.mkdir(parents=True, exist_ok=True)
    SRC_DATA_DIR.mkdir(parents=True, exist_ok=True)

    known_colleges = load_known_colleges()
    print(f"[INIT] Loaded {len(known_colleges)} known reference colleges.")

    # Target specific real PDFs (prioritizing 2026 Round 2 if present)
    pdf_files = sorted(list(RAW_PDFS_DIR.glob("*.pdf")))
    # Filter out tiny dummy mock files under 10KB
    valid_pdfs = [p for p in pdf_files if p.stat().st_size > 10000]
    print(f"[SCAN] Found {len(valid_pdfs)} valid PDF(s) in {RAW_PDFS_DIR.name}/")

    all_records = []
    rounds_loaded = set()

    for p in valid_pdfs:
        recs = parse_aaccc_pdf(p, known_colleges)
        all_records.extend(recs)
        rounds_loaded.add(infer_round(p.name))

    if not all_records:
        print("[ERROR] No records parsed from PDFs!")
        return

    # Aggregate cutoffs
    aggregated_cutoffs, college_summary = aggregate_cutoffs(all_records)
    total_seats = sum(item["seats_allotted"] for item in aggregated_cutoffs)

    dataset_2026 = {
        "metadata": {
            "year": 2026,
            "rounds_loaded": sorted(list(rounds_loaded)),
            "total_seats": total_seats,
            "total_records": len(aggregated_cutoffs),
            "source": "AACCC Official Allotment - 2026 Round 2",
            "generated_at": datetime.now(timezone.utc).isoformat()
        },
        "cutoffs": aggregated_cutoffs,
        "college_summary": college_summary
    }

    # Save to public/data/aaccc_2026_r2_cutoffs.json
    out_2026_pub = PUBLIC_DATA_DIR / "aaccc_2026_r2_cutoffs.json"
    with open(out_2026_pub, "w", encoding="utf-8") as f:
        json.dump(dataset_2026, f, indent=2, ensure_ascii=False)
    print(f"\n[EXPORT] Saved -> {out_2026_pub.relative_to(PROJECT_ROOT)}")

    # Sync to src/data/aaccc_2026_r2_cutoffs.json
    out_2026_src = SRC_DATA_DIR / "aaccc_2026_r2_cutoffs.json"
    with open(out_2026_src, "w", encoding="utf-8") as f:
        json.dump(dataset_2026, f, indent=2, ensure_ascii=False)
    print(f"[EXPORT] Synced -> {out_2026_src.relative_to(PROJECT_ROOT)}")

    # Also update aaccc_2025_cutoffs.json so existing frontend instantly uses real 2026 verified data!
    for target in [PUBLIC_DATA_DIR / "aaccc_2025_cutoffs.json", SRC_DATA_DIR / "aaccc_2025_cutoffs.json"]:
        with open(target, "w", encoding="utf-8") as f:
            json.dump(dataset_2026, f, indent=2, ensure_ascii=False)
        print(f"[EXPORT] Updated active predictor dataset -> {target.relative_to(PROJECT_ROOT)}")

    print("\n" + "=" * 70)
    print(f"  Successfully Generated Official 2026 Round 2 Cutoff Dataset!")
    print(f"  • Total Allotment Rows: {len(all_records)}")
    print(f"  • Total Cutoff Rules: {len(aggregated_cutoffs)}")
    print(f"  • Total Seats Allotted: {total_seats}")
    print(f"  • Rounds Covered: {', '.join(sorted(list(rounds_loaded)))}")
    print(f"  • Unique Colleges Mapped: {len(college_summary)}")
    print("=" * 70)


if __name__ == "__main__":
    main()
