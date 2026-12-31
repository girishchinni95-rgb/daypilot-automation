"""Unknown Caller ID Lookup Engine (India-first offline + directory + optional API).

Identifies caller Name, Place (city/state/telecom circle), Operator hint, and Spam risk.
Zero external dependencies (pure Python 3.12 stdlib).
"""
from __future__ import annotations

import json
import os
import re
import urllib.parse
import urllib.request
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Dict, List, Optional


# Major Indian STD landline codes -> Place
STD_CODES: Dict[str, str] = {
    "011": "New Delhi, Delhi NCR",
    "022": "Mumbai, Maharashtra",
    "033": "Kolkata, West Bengal",
    "044": "Chennai, Tamil Nadu",
    "040": "Hyderabad, Telangana",
    "080": "Bengaluru, Karnataka",
    "020": "Pune, Maharashtra",
    "079": "Ahmedabad, Gujarat",
    "0120": "Noida, Uttar Pradesh",
    "0124": "Gurugram, Haryana",
    "0129": "Faridabad, Haryana",
    "0141": "Jaipur, Rajasthan",
    "0161": "Ludhiana, Punjab",
    "0172": "Chandigarh",
    "0175": "Patiala, Punjab",
    "0250": "Vasai-Virar, Maharashtra",
    "0251": "Kalyan-Dombivli, Maharashtra",
    "0253": "Nashik, Maharashtra",
    "0261": "Surat, Gujarat",
    "0265": "Vadodara, Gujarat",
    "0281": "Rajkot, Gujarat",
    "0361": "Guwahati, Assam",
    "0413": "Puducherry",
    "0416": "Vellore, Tamil Nadu",
    "0421": "Tiruppur, Tamil Nadu",
    "0422": "Coimbatore, Tamil Nadu",
    "0427": "Salem, Tamil Nadu",
    "0431": "Tiruchirappalli, Tamil Nadu",
    "0452": "Madurai, Tamil Nadu",
    "0462": "Tirunelveli, Tamil Nadu",
    "0471": "Thiruvananthapuram, Kerala",
    "0484": "Kochi, Kerala",
    "0487": "Thrissur, Kerala",
    "0495": "Kozhikode, Kerala",
    "0512": "Kanpur, Uttar Pradesh",
    "0522": "Lucknow, Uttar Pradesh",
    "0542": "Varanasi, Uttar Pradesh",
    "0562": "Agra, Uttar Pradesh",
    "0612": "Patna, Bihar",
    "0651": "Ranchi, Jharkhand",
    "0674": "Bhubaneswar, Odisha",
    "0712": "Nagpur, Maharashtra",
    "0731": "Indore, Madhya Pradesh",
    "0755": "Bhopal, Madhya Pradesh",
    "0771": "Raipur, Chhattisgarh",
    "0821": "Mysuru, Karnataka",
    "0824": "Mangaluru, Karnataka",
    "0836": "Hubballi-Dharwad, Karnataka",
    "0861": "Nellore, Andhra Pradesh",
    "0863": "Guntur, Andhra Pradesh",
    "0866": "Vijayawada, Andhra Pradesh",
    "0870": "Warangal, Telangana",
    "0877": "Tirupati, Andhra Pradesh",
    "0883": "Rajahmundry, Andhra Pradesh",
    "0891": "Visakhapatnam, Andhra Pradesh",
}

# Representative 2-digit / 3-digit / 4-digit Indian mobile circle prefix hints
MOBILE_PREFIX_MAP: Dict[str, Dict[str, str]] = {
    "9848": {"place": "Andhra Pradesh & Telangana (Hyderabad Circle)", "operator": "Airtel"},
    "9849": {"place": "Andhra Pradesh & Telangana (Hyderabad Circle)", "operator": "Airtel"},
    "9949": {"place": "Andhra Pradesh & Telangana", "operator": "Airtel"},
    "9701": {"place": "Andhra Pradesh & Telangana", "operator": "Airtel"},
    "9000": {"place": "Andhra Pradesh & Telangana", "operator": "Airtel"},
    "9989": {"place": "Andhra Pradesh & Telangana", "operator": "Airtel"},
    "9866": {"place": "Andhra Pradesh & Telangana", "operator": "Vi / Airtel"},
    "9959": {"place": "Andhra Pradesh & Telangana", "operator": "Airtel"},
    "9845": {"place": "Karnataka (Bengaluru Circle)", "operator": "Airtel"},
    "9900": {"place": "Karnataka (Bengaluru Circle)", "operator": "Airtel"},
    "9980": {"place": "Karnataka (Bengaluru Circle)", "operator": "Airtel"},
    "9740": {"place": "Karnataka", "operator": "Airtel"},
    "9844": {"place": "Karnataka", "operator": "Vi"},
    "9820": {"place": "Mumbai, Maharashtra", "operator": "Vi"},
    "9821": {"place": "Mumbai, Maharashtra", "operator": "Airtel"},
    "9833": {"place": "Mumbai, Maharashtra", "operator": "Vi"},
    "9892": {"place": "Mumbai, Maharashtra", "operator": "Airtel"},
    "9822": {"place": "Maharashtra & Goa (Pune Circle)", "operator": "Vi"},
    "9823": {"place": "Maharashtra & Goa", "operator": "Vi"},
    "9890": {"place": "Maharashtra & Goa", "operator": "Airtel"},
    "9810": {"place": "Delhi NCR", "operator": "Airtel"},
    "9811": {"place": "Delhi NCR", "operator": "Vi"},
    "9818": {"place": "Delhi NCR", "operator": "Airtel"},
    "9871": {"place": "Delhi NCR", "operator": "Airtel"},
    "9840": {"place": "Chennai, Tamil Nadu", "operator": "Airtel"},
    "9841": {"place": "Chennai, Tamil Nadu", "operator": "Airtel"},
    "9842": {"place": "Tamil Nadu (Coimbatore Circle)", "operator": "Airtel"},
    "9894": {"place": "Tamil Nadu", "operator": "Airtel"},
    "9825": {"place": "Gujarat (Ahmedabad Circle)", "operator": "Vi"},
    "9898": {"place": "Gujarat", "operator": "Airtel"},
    "9846": {"place": "Kerala (Kochi Circle)", "operator": "Vi"},
    "9847": {"place": "Kerala", "operator": "Airtel"},
    "9830": {"place": "Kolkata, West Bengal", "operator": "Vi"},
    "9831": {"place": "Kolkata, West Bengal", "operator": "Airtel"},
    "9829": {"place": "Rajasthan (Jaipur Circle)", "operator": "Airtel"},
    "9814": {"place": "Punjab (Chandigarh Circle)", "operator": "Vi"},
    "9815": {"place": "Punjab", "operator": "Airtel"},
    "9839": {"place": "Uttar Pradesh (East)", "operator": "Vi"},
    "9837": {"place": "Uttar Pradesh (West)", "operator": "Vi"},
    "9826": {"place": "Madhya Pradesh & Chhattisgarh", "operator": "Airtel"},
    "9431": {"place": "Bihar & Jharkhand", "operator": "BSNL"},
    "9437": {"place": "Odisha", "operator": "BSNL"},
    "9435": {"place": "Assam", "operator": "BSNL"},
    "9440": {"place": "Andhra Pradesh & Telangana", "operator": "BSNL"},
    "9444": {"place": "Chennai, Tamil Nadu", "operator": "BSNL"},
    "9448": {"place": "Karnataka", "operator": "BSNL"},
    "9422": {"place": "Maharashtra & Goa", "operator": "BSNL"},
}

SERIES_FALLBACK: Dict[str, Dict[str, str]] = {
    "6": {"place": "India (Jio / Airtel / Vi Circle)", "operator": "Reliance Jio"},
    "7": {"place": "India (Mobile Circle)", "operator": "Jio / Airtel / Vi"},
    "8": {"place": "India (Mobile Circle)", "operator": "Airtel / Jio / Vi"},
    "9": {"place": "India (Mobile Circle)", "operator": "Airtel / Vi / BSNL"},
}

DEFAULT_DIRECTORY: List[Dict[str, object]] = [
    {
        "number": "+919848012345",
        "name": "Ravi Kumar (Delivery)",
        "place": "Madhapur, Hyderabad, Telangana",
        "operator": "Airtel",
        "spam_risk": "LOW",
        "tag": "Verified Delivery",
    },
    {
        "number": "+911408882345",
        "name": "Telemarketer — Personal Loan Offer",
        "place": "Mumbai Telecom Circle (140 Series)",
        "operator": "Telemarketer",
        "spam_risk": "HIGH",
        "tag": "Spam / Sales",
    },
    {
        "number": "+918045671234",
        "name": "HDFC Bank Customer Care",
        "place": "Bengaluru, Karnataka",
        "operator": "Landline",
        "spam_risk": "LOW",
        "tag": "Verified Bank",
    },
    {
        "number": "+911600991122",
        "name": "Service Alert — Bank / OTP Verification",
        "place": "India (TRAI 160 Service Series)",
        "operator": "Service Line",
        "spam_risk": "LOW",
        "tag": "Official Service",
    },
]


@dataclass
class CallerLookupResult:
    raw_number: str
    normalized: str
    name: str
    place: str
    operator: str
    line_type: str  # MOBILE | LANDLINE | TELEMARKETER | SERVICE | TOLL_FREE | UNKNOWN
    spam_risk: str  # LOW | MEDIUM | HIGH
    tag: str
    source: str  # directory | api | offline_india_db
    notes: str = ""


def normalize_number(raw: str) -> str:
    digits = re.sub(r"\D+", "", raw or "")
    if not digits:
        return ""
    if digits.startswith("0091") and len(digits) == 14:
        return f"+91{digits[4:]}"
    if digits.startswith("91") and len(digits) == 12:
        return f"+{digits}"
    if digits.startswith("140") and len(digits) == 10:
        return f"+91{digits}"
    if digits.startswith("160") and len(digits) == 10:
        return f"+91{digits}"
    if len(digits) == 10 and digits[0] in "6789":
        return f"+91{digits}"
    if digits.startswith("0") and len(digits) in (10, 11):
        return f"+91{digits[1:]}" if digits[1] in "6789" and len(digits) == 11 else digits
    if raw.strip().startswith("+"):
        return f"+{digits}"
    return digits


def _try_optional_api(normalized: str) -> Optional[Dict[str, str]]:
    """Optional live lookup using NUMVERIFY_API_KEY or ABSTRACT_PHONE_API_KEY."""
    abstract_key = os.getenv("ABSTRACT_PHONE_API_KEY", "").strip()
    if abstract_key:
        qs = urllib.parse.urlencode({"api_key": abstract_key, "phone": normalized})
        url = f"https://phonevalidation.abstractapi.com/v1/?{qs}"
        try:
            with urllib.request.urlopen(url, timeout=6) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                if data.get("valid"):
                    return {
                        "place": ", ".join(filter(None, [data.get("location"), data.get("country", {}).get("name")])),
                        "operator": data.get("carrier") or "Unknown",
                        "line_type": (data.get("type") or "MOBILE").upper(),
                        "source": "abstract_api",
                    }
        except Exception:
            pass

    numverify_key = os.getenv("NUMVERIFY_API_KEY", "").strip()
    if numverify_key:
        qs = urllib.parse.urlencode({"access_key": numverify_key, "number": normalized.lstrip("+")})
        url = f"http://apilayer.net/api/validate?{qs}"
        try:
            with urllib.request.urlopen(url, timeout=6) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                if data.get("valid"):
                    return {
                        "place": ", ".join(filter(None, [data.get("location"), data.get("country_name")])),
                        "operator": data.get("carrier") or "Unknown",
                        "line_type": (data.get("line_type") or "MOBILE").upper(),
                        "source": "numverify_api",
                    }
        except Exception:
            pass
    return None


def load_directory(directory_path: Optional[Path] = None) -> List[Dict[str, object]]:
    if directory_path and directory_path.exists():
        try:
            return json.loads(directory_path.read_text(encoding="utf-8"))
        except Exception:
            pass
    return list(DEFAULT_DIRECTORY)


def lookup_caller(
    raw_number: str,
    directory: Optional[List[Dict[str, object]]] = None,
    use_external_api: bool = True,
) -> CallerLookupResult:
    normalized = normalize_number(raw_number)
    digits = normalized.lstrip("+")
    dir_entries = directory if directory is not None else DEFAULT_DIRECTORY

    # 1. Local saved directory lookup
    for entry in dir_entries:
        if normalize_number(str(entry.get("number", ""))) == normalized and normalized:
            line_type = "TELEMARKETER" if entry.get("spam_risk") == "HIGH" else "MOBILE"
            return CallerLookupResult(
                raw_number=raw_number,
                normalized=normalized,
                name=str(entry.get("name", "Unknown Caller")),
                place=str(entry.get("place", "India")),
                operator=str(entry.get("operator", "Unknown")),
                line_type=line_type,
                spam_risk=str(entry.get("spam_risk", "LOW")),
                tag=str(entry.get("tag", "Saved Contact")),
                source="directory",
                notes="Matched in local DayPilot directory",
            )

    # 2. Optional external API enrichment
    api_info = _try_optional_api(normalized) if (use_external_api and normalized) else None

    national = digits[2:] if digits.startswith("91") and len(digits) == 12 else digits

    # 3. TRAI telemarketer / service / toll-free rules
    if national.startswith("140"):
        return CallerLookupResult(
            raw_number=raw_number,
            normalized=normalized,
            name="Suspected Telemarketer (Promo Call)",
            place="India (TRAI 140 Promotional Series)",
            operator="Registered Telemarketer",
            line_type="TELEMARKETER",
            spam_risk="HIGH",
            tag="Spam / Promo",
            source="offline_india_db",
            notes="140-series numbers are promotional/sales calls in India.",
        )

    if national.startswith("160"):
        return CallerLookupResult(
            raw_number=raw_number,
            normalized=normalized,
            name="Service / Transactional Caller",
            place="India (TRAI 160 Service Series)",
            operator="Bank / Govt / Service",
            line_type="SERVICE",
            spam_risk="LOW",
            tag="Official Service",
            source="offline_india_db",
            notes="160-series is reserved for transactional & service calls.",
        )

    if national.startswith(("1800", "1860")):
        return CallerLookupResult(
            raw_number=raw_number,
            normalized=normalized,
            name="Toll-Free Customer Care",
            place="India (National Toll-Free)",
            operator="Toll-Free",
            line_type="TOLL_FREE",
            spam_risk="LOW",
            tag="Customer Support",
            source="offline_india_db",
            notes="Verify bank/company identity before sharing any OTP.",
        )

    # 4. Indian STD Landline lookup (supports 040..., +9140..., 0866...)
    std_candidate = national if national.startswith("0") else f"0{national}"
    for code_len in (4, 3):
        prefix = std_candidate[:code_len]
        if prefix in STD_CODES:
            return CallerLookupResult(
                raw_number=raw_number,
                normalized=normalized,
                name=f"Unknown Landline ({STD_CODES[prefix].split(',')[0]})",
                place=STD_CODES[prefix],
                operator=api_info["operator"] if api_info else "Fixed Landline",
                line_type="LANDLINE",
                spam_risk="LOW",
                tag="Landline",
                source=api_info["source"] if api_info else "offline_india_db",
                notes=f"Matched Indian STD code {prefix}",
            )

    # 5. Indian mobile series lookup
    if len(national) == 10 and national[0] in "6789":
        p4 = national[:4]
        meta = MOBILE_PREFIX_MAP.get(p4) or SERIES_FALLBACK.get(national[0], {"place": "India", "operator": "Unknown"})
        repeated = bool(re.search(r"(\d)\1{4,}", national))
        spam_risk = "MEDIUM" if repeated else "LOW"
        place = api_info["place"] if api_info and api_info.get("place") else meta["place"]
        operator = api_info["operator"] if api_info and api_info.get("operator") else meta["operator"]
        return CallerLookupResult(
            raw_number=raw_number,
            normalized=normalized,
            name="Unknown Caller" if not repeated else "Suspicious Pattern Caller",
            place=place,
            operator=operator,
            line_type="MOBILE",
            spam_risk=spam_risk,
            tag="Unverified Mobile" if not repeated else "Check Before Answer",
            source=api_info["source"] if api_info else "offline_india_db",
            notes="Add to directory or connect optional Numverify/Abstract API key for live CNAM.",
        )

    # 6. International / unrecognized fallback
    if normalized.startswith("+") and not normalized.startswith("+91"):
        return CallerLookupResult(
            raw_number=raw_number,
            normalized=normalized,
            name="Unknown International Caller",
            place=api_info["place"] if api_info and api_info.get("place") else f"International ({normalized[:4]}...)",
            operator=api_info["operator"] if api_info else "International Carrier",
            line_type="UNKNOWN",
            spam_risk="MEDIUM",
            tag="International / Caution",
            source=api_info["source"] if api_info else "offline_india_db",
            notes="Unrecognized international number — beware of callback scams.",
        )

    return CallerLookupResult(
        raw_number=raw_number,
        normalized=normalized or raw_number,
        name="Unknown Caller",
        place="Location Unavailable",
        operator="Unknown",
        line_type="UNKNOWN",
        spam_risk="MEDIUM",
        tag="Unverified",
        source="offline_india_db",
        notes="Could not match Indian prefix or STD code.",
    )


SAMPLE_CALL_LOG = [
    "+919848012345",
    "+911408882345",
    "+918045671234",
    "+919845112233",
    "04023456789",
    "+911600991122",
    "+919810445566",
    "+919820778899",
    "08662421234",
    "+14155550199",
]


def run_demo_call_log() -> Dict[str, object]:
    results = [asdict(lookup_caller(num, use_external_api=False)) for num in SAMPLE_CALL_LOG]
    return {
        "total_calls": len(results),
        "high_spam": sum(1 for r in results if r["spam_risk"] == "HIGH"),
        "verified": sum(1 for r in results if r["source"] == "directory" and r["spam_risk"] == "LOW"),
        "calls": results,
    }


if __name__ == "__main__":
    print(json.dumps(run_demo_call_log(), indent=2))
