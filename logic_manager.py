"""Logic Manager: validates AI-parsed criteria and applies the business rules.

Layer 3 of the pipeline. Pure functions only: no printing, no files, no API calls.
Rules are evaluated in order; the first match sets the label, flags accumulate.
"""

THIN_EVIDENCE_COUNT = 5          # if the number of flats that appear is below 5, the result is "thin evidence", too few to be sure
WELL_SUPPORTED_COUNT = 20        # if the number of flats that appear is 20 and aboove, the result is "well supported"
EVIDENCE_FULL_COUNT = 10         # evidence score is matching sales / 10, capped at 1.0 (10+ sales = full marks)
HIGH_CONFIDENCE = 0.70           # to reach 0.70 (high), you need at least 7 sales (7 ÷ 10 = 0.7)
LOW_CONFIDENCE = 0.50            # to reach 0.50 (not low), you need at least 5 sales (5 ÷ 10 = 0.5).
LEASE_ADVISORY_YEARS = 60        # warning if matching flats have under 60 years left on the lease

LABEL_BUDGET = "Budget unrealistic"        # too few matches and price is the main problem
LABEL_NO_MATCHES = "No matches"            # zero matching sales
LABEL_INSUFFICIENT = "Insufficient data"   # 1 to 4 matching sales, too few to judge
LABEL_LOW_CONFIDENCE = "Low confidence"    # AI failed or confidence below 0.50
LABEL_ACHIEVABLE = "Achievable"            # 20+ matching sales and confidence 0.70 or above
LABEL_TIGHT = "Tight but viable"           # everything else: possible but not strongly supported

FLAG_LEASE = "Lease advisory: median remaining lease of matching flats is under 60 years."  # extra warning, shown alongside any label

CRITERION_FIELDS = {        
    "town": ["towns"],
    "flat_type": ["flat_types"],
    "storey": ["min_storey", "max_storey"],
    "floor_area": ["min_area", "max_area"],
    "lease": ["min_lease_years"],
    "price": ["min_price", "max_price"],
}
BOUND_LIMITS = {
    "min_storey": (1, 50), "max_storey": (1, 50),
    "min_area": (10, 400), "max_area": (10, 400),
    "min_lease_years": (1, 99),
    "min_price": (10_000, 10_000_000), "max_price": (10_000, 10_000_000),
}
BOUND_PAIRS = [("min_storey", "max_storey"), ("min_area", "max_area"), ("min_price", "max_price")]

def to_number(value):
    """Convert a value to a number, or None if it is missing or not numeric."""
    if value is None or isinstance(value, bool):
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None

def active_criteria(criteria):
    """Names of the criteria the buyer actually specified, in a fixed order."""
    names = []
    for name, fields in CRITERION_FIELDS.items():
        for field in fields:
            value = criteria.get(field)
            if value not in (None, []):
                names.append(name)
                break
    return names
 
def needs_relaxation(match_count):
    """True when the result is empty or thin, so the binding constraint must be found."""
    return match_count < THIN_EVIDENCE_COUNT    # fewer than 5 matching sales: trigger relaxation to find which criteria is too strict

def validate_criteria(criteria, vocabulary):
    """Check AI-parsed criteria against the dataset vocabulary and sane numeric bounds.

    Returns (clean_criteria, notes, error). Invalid values are dropped and recorded in
    'unresolved'; `error` is set only when no usable criterion remains.
    """
    notes = []
    unresolved = [str(item) for item in criteria.get("unresolved", [])]
    clean = {"towns": [], "flat_types": [], "unresolved": unresolved}
 
    for key, label in (("towns", "town"), ("flat_types", "flat type")):
        for value in criteria.get(key, []):
            name = str(value).strip().upper()
            if name in vocabulary[key]:
                if name not in clean[key]:
                    clean[key].append(name)
            else:
                notes.append(f"Ignored unknown {label} '{value}'.")
                unresolved.append(f"{label} '{value}'")
 
    for field, (low, high) in BOUND_LIMITS.items():
        value = to_number(criteria.get(field))
        if value is not None and not low <= value <= high:
            notes.append(f"Ignored {field.replace('_', ' ')} {value:g}: outside {low:g} to {high:g}.")
            unresolved.append(field)
            value = None
        clean[field] = value
 
    for low_key, high_key in BOUND_PAIRS:
        if clean[low_key] is not None and clean[high_key] is not None and clean[low_key] > clean[high_key]:
            notes.append(f"Ignored {low_key} and {high_key}: minimum is above maximum.")
            unresolved.append(f"{low_key}/{high_key}")
            clean[low_key] = None
            clean[high_key] = None
 
    names = active_criteria(clean)
    clean["firm"] = [name for name in criteria.get("firm", []) if name in names]
    if not names:
        return clean, notes, "No usable search criteria were found in the request."
    return clean, notes, None

def compute_confidence(ai_confidence, active_count, unresolved_count, evidence_count):
    """Blend the AI's self-reported confidence with a measure computed from the data.
 
    The computed measure is (share of request resolved cleanly) x (evidence volume).
    The lower of the two governs. Returns (confidence, cause of any limitation).
    """
    if ai_confidence is None:
        return 0.0, "the AI analysis was unavailable"
    total = active_count + unresolved_count
    clarity = active_count / total if total else 0.0
    evidence = min(1.0, evidence_count / EVIDENCE_FULL_COUNT)
    computed = round(clarity * evidence, 2)
    claimed = round(min(1.0, max(0.0, ai_confidence)), 2)
    final = min(claimed, computed)
    if final == computed and computed < 1.0:
        if clarity < evidence:
            return final, "some parts of the request could not be matched to the data"
        return final, "few transactions support this result"
    if final < 1.0:
        return final, "the AI judged the result to be uncertain"
    return final, ""

def decide_label(match_count, binding, confidence, ai_failed):
    """Apply rules 1, 2, 3, 5, 6, 7 in order; the first match wins."""
    if match_count < THIN_EVIDENCE_COUNT and binding == "price" and confidence >= HIGH_CONFIDENCE:
        return LABEL_BUDGET                                    # rule 1 (multi-condition)
    if match_count == 0:
        return LABEL_NO_MATCHES                                # rule 2
    if match_count < THIN_EVIDENCE_COUNT:
        return LABEL_INSUFFICIENT                              # rule 3
    if ai_failed or confidence < LOW_CONFIDENCE:
        return LABEL_LOW_CONFIDENCE                            # rule 5
    if match_count >= WELL_SUPPORTED_COUNT and confidence >= HIGH_CONFIDENCE:
        return LABEL_ACHIEVABLE                                # rule 6
    return LABEL_TIGHT                                         # rule 7

def assess_result(criteria, stats, relaxation, analysis):
    """Combine search statistics, relaxation counts and the AI analysis into a final result."""
    count = stats.get("count", 0)
    ai_failed = analysis is None
    binding = analysis["binding_constraint"]["criterion"] if analysis else None                                 # How many sales matched? Did the AI fail? Which wish does the AI say is the main problem?
    relaxed = next((item for item in relaxation if item["criterion"] == binding), None)                         # Looks through the relaxation list for the one matching the problem wish
    evidence = count if count >= THIN_EVIDENCE_COUNT else (relaxed["matches_if_relaxed"] if relaxed else 0)     # 5 or more sales -> use the real count; fewer than 5 -> use the count after loosening the problem wish
 
    confidence, cause = compute_confidence(
        analysis["confidence"] if analysis else None,
        len(active_criteria(criteria)), len(criteria.get("unresolved", [])), evidence,
    )
    label = decide_label(count, binding, confidence, ai_failed)
 
    flags = []
    if count > 0 and stats["median_lease_years"] < LEASE_ADVISORY_YEARS:                                        # if the typical matching flat has under 60 years of lease left, show warning
        flags.append(FLAG_LEASE)                                                                                # rule 4 (independent flag)
 
    caveats = []    
    if ai_failed:                                                                                               # tells the buyer if the AI failed, or why confidence is low
        caveats.append("The AI analysis could not be completed, so no assessment is given.")
    if confidence < LOW_CONFIDENCE and cause and not ai_failed:
        caveats.append(f"Low confidence because {cause}.")
 
    shortfall = None                                                                                            # Only for “Budget unrealistic.” Typical price without the budget limit, minus the buyer’s budget.
    if label == LABEL_BUDGET and relaxed and relaxed["median_price"] is not None:
        gap = relaxed["median_price"] - (criteria.get("max_price") or 0)
        shortfall = gap if gap > 0 else None
 
    enough = count >= THIN_EVIDENCE_COUNT
    replace_assessment = label == LABEL_LOW_CONFIDENCE                                                          # rule 5 replaces the assessment
    price_range = None
    profile = None
    if enough:                                                                                                  # rule 3: suppress thin evidence
        price_range = {**stats["price"],                                                                        # Only shown with 5 or more sales. With fewer, they stay None, because a price range from 2 sales would be misleading.
                       "per_sqm_p25": stats["price_per_sqm"]["p25"],
                       "per_sqm_p75": stats["price_per_sqm"]["p75"]}
        profile = {
            "summary": analysis["profile_summary"] if analysis else "",
            "median_floor_area_sqm": stats["median_floor_area_sqm"],
            "median_lease_years": stats["median_lease_years"],
            "common_town": stats["common_town"],
            "common_flat_type": stats["common_flat_type"],
            "common_flat_model": stats["common_flat_model"],
            "typical_storey_band": stats["typical_storey_band"],
            "representative": stats["representative"],
        }
 
    binding_constraint = None
    if analysis and binding != "none":                                                                          # If the AI found a problem wish, describe it: which one, why, and how many matches you’d get by loosening it.
        binding_constraint = {
            "criterion": binding,
            "explanation": analysis["binding_constraint"]["explanation"],
            "matches_if_relaxed": relaxed["matches_if_relaxed"] if relaxed else None,
        }
 
    return {
        "label": label,
        "flags": flags,
        "caveats": caveats,
        "confidence": confidence,
        "confidence_cause": cause,
        "match_count": count,
        "price_range": price_range,
        "profile": profile,
        "binding_constraint": binding_constraint,
        "relaxation_triggered": needs_relaxation(count),
        "relaxation": relaxation,
        "shortfall": shortfall,
        "pros": [] if (ai_failed or replace_assessment) else analysis["pros"],
        "cons": [] if (ai_failed or replace_assessment) else analysis["cons"],
        "reasoning": "" if (ai_failed or replace_assessment) else analysis["reasoning"],
    }