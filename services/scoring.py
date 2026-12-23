
import re
import math

from services.skill_normalizer import compare_skills


SCORING_WEIGHTS = {
    "semantic": 0.35,
    "skills": 0.25,
    "experience": 0.15,
    "role": 0.10,
    "seniority": 0.10,
    "location": 0.05
}


def clamp(value):
    return max(0.0, min(float(value), 1.0))


def normalize_text(text):

    return re.sub(
        r"[^a-z0-9]+",
        " ",
        (text or "").lower()
    ).strip()


def contains_phrase(text, phrase):

    text = normalize_text(text)
    phrase = normalize_text(phrase)

    if not phrase:
        return False

    return f" {phrase} " in f" {text} "


# ==========================================
# EXPERIENCE ALIGNMENT
# ==========================================

def score_experience(
    candidate_years,
    required_years
):

    if (
        candidate_years is None
        or required_years is None
    ):
        return None

    candidate_years = float(candidate_years)
    required_years = float(required_years)

    if not (
        math.isfinite(candidate_years)
        and math.isfinite(required_years)
    ):
        return None

    if candidate_years < 0 or required_years < 0:
        return None

    if required_years == 0:
        return 1.0

    return clamp(
        candidate_years / required_years
    )


# ==========================================
# ROLE ALIGNMENT
# ==========================================

def score_role(title, target_roles):

    if not target_roles or not title:
        return None

    title = normalize_text(title)

    title_tokens = set(title.split())

    scores = []

    for role in target_roles:

        normalized = normalize_text(role)

        if not normalized:
            continue

        if contains_phrase(title, normalized):

            scores.append(1.0)
            continue

        role_tokens = set(normalized.split())

        overlap = (
            len(title_tokens & role_tokens)
            / len(role_tokens)
        )

        # Partial token matches are weaker
        # than exact role matches.

        scores.append(overlap * 0.6)

    return max(scores) if scores else None


# ==========================================
# SENIORITY ALIGNMENT
# ==========================================

def score_seniority(
    preferred_level,
    job_level
):

    if preferred_level in (
        None, "", "Any", "Unknown"
    ):
        return None

    if job_level in (
        None, "", "Unknown"
    ):
        return None

    levels = {
        "Internship": 0,
        "Entry-level": 1,
        "Mid-level": 2,
        "Senior": 3,
        "Staff+": 4
    }

    if job_level == "Management":
        return 0.0

    if (
        preferred_level not in levels
        or job_level not in levels
    ):
        return None

    distance = abs(
        levels[preferred_level]
        - levels[job_level]
    )

    return {
        0: 1.0,
        1: 0.6,
        2: 0.2
    }.get(distance, 0.0)


# ==========================================
# LOCATION ALIGNMENT
# ==========================================

def score_location(
    job_location,
    preferred_locations,
    open_to_relocation=True,
    work_mode="Unknown"
):

    if not preferred_locations:
        return None

    if not job_location:
        return None

    for location in preferred_locations:

        if contains_phrase(
            job_location,
            location
        ):
            return 1.0

    # Remote does not automatically mean
    # the candidate can work from anywhere.

    if work_mode == "Remote":
        return None

    if open_to_relocation:
        return 0.5

    return 0.0


# ==========================================
# CAREER CONSTRAINTS
# ==========================================

def evaluate_constraints(
    job,
    intelligence,
    preferences
):

    exclusions = []
    warnings = []

    company = normalize_text(
        job.get("company", "")
    )

    excluded_companies = {
        normalize_text(item)
        for item in preferences.get(
            "excluded_companies", []
        )
        if item.strip()
    }

    if company in excluded_companies:

        exclusions.append(
            "Company is excluded by candidate."
        )

    sponsorship = intelligence.get(
        "sponsorship", {}
    ).get("status", "Unknown")

    if preferences.get(
        "requires_sponsorship", False
    ):

        if sponsorship == "Not offered":

            exclusions.append(
                "Posting indicates sponsorship "
                "is not offered."
            )

        elif sponsorship != "Offered":

            warnings.append(
                "Visa sponsorship needs verification."
            )

    preferred_mode = preferences.get(
        "work_mode", "Any"
    )

    actual_mode = intelligence.get(
        "work_mode", "Unknown"
    )

    if preferred_mode != "Any":

        if actual_mode == "Unknown":

            warnings.append(
                "Work arrangement is not specified."
            )

        elif actual_mode != preferred_mode:

            warnings.append(
                f"Preferred work arrangement: "
                f"{preferred_mode}; posting: "
                f"{actual_mode}."
            )

    if preferences.get("minimum_salary"):

        warnings.append(
            "Salary compatibility not yet verified."
        )

    return {
        "eligible": not exclusions,
        "exclusion_reasons": exclusions,
        "warnings": warnings,
        "sponsorship_status": sponsorship
    }


# ==========================================
# WEIGHTED SCORING
# ==========================================

def calculate_weighted_score(scores):

    active_weights = {
        key: weight
        for key, weight in SCORING_WEIGHTS.items()
        if scores.get(key) is not None
    }

    total_weight = sum(
        active_weights.values()
    )

    if total_weight == 0:
        return 0.0

    weighted_score = sum(
        clamp(scores[key]) * weight
        for key, weight in active_weights.items()
    )

    return round(
        weighted_score / total_weight * 100,
        2
    )


# ==========================================
# EXPLAINABLE MATCHING
# ==========================================

def generate_explanation(
    scores,
    skill_result,
    intelligence,
    constraints
):

    strengths = []
    gaps = []

    if (
        scores["semantic"] is not None
        and scores["semantic"] >= 0.7
    ):
        strengths.append(
            "Strong semantic alignment "
            "with the job description."
        )

    matched = skill_result["matched_skills"]

    missing = skill_result["missing_skills"]

    if matched:

        strengths.append(
            "Matching required skills: "
            + ", ".join(matched)
        )

    if missing:

        gaps.append(
            "Detected required skills not "
            "listed in the profile: "
            + ", ".join(missing)
        )

    if scores["skills"] is None:

        gaps.append(
            "Required skill coverage could "
            "not be determined."
        )

    if scores["experience"] == 1.0:

        strengths.append(
            "Meets the extracted minimum "
            "experience requirement."
        )

    elif scores["experience"] is not None:

        gaps.append(
            "Candidate experience is below "
            "the extracted requirement."
        )

    if scores["role"] == 1.0:

        strengths.append(
            "Matches a target role."
        )

    if scores["seniority"] == 1.0:

        strengths.append(
            "Matches preferred seniority."
        )

    if scores["location"] == 1.0:

        strengths.append(
            "Matches a preferred location."
        )

    return {
        "strengths": strengths,
        "gaps": gaps,
        "warnings": constraints["warnings"],
        "exclusion_reasons":
            constraints["exclusion_reasons"]
    }


# ==========================================
# MAIN SCORING FUNCTION
# ==========================================

def score_job(
    profile,
    job,
    intelligence,
    semantic_similarity,
    preferences=None,
    target_role="",
    location=""
):

    preferences = preferences or {}

    target_roles = (
        [target_role]
        if target_role
        else preferences.get("target_roles", [])
    )

    preferred_locations = (
        [location]
        if location
        else preferences.get(
            "preferred_locations", []
        )
    )

    skill_result = compare_skills(
        profile.get("skills", []),
        intelligence.get("required_skills", [])
    )

    preferred_skill_result = compare_skills(
        profile.get("skills", []),
        intelligence.get("preferred_skills", [])
    )

    scores = {

        "semantic": clamp(
            semantic_similarity
        ),

        "skills": skill_result[
            "skill_coverage"
        ],

        "experience": score_experience(
            profile.get("experience_years"),
            intelligence.get(
                "minimum_experience_years"
            )
        ),

        "role": score_role(
            job.get("title", ""),
            target_roles
        ),

        "seniority": score_seniority(
            preferences.get("seniority", "Any"),
            intelligence.get(
                "seniority", "Unknown"
            )
        ),

        "location": score_location(
            job.get("location", ""),
            preferred_locations,
            preferences.get(
                "open_to_relocation", True
            ),
            intelligence.get(
                "work_mode", "Unknown"
            )
        )
    }

    constraints = evaluate_constraints(
        job,
        intelligence,
        preferences
    )

    relevance_score = calculate_weighted_score(
        scores
    )

    explanation = generate_explanation(
        scores,
        skill_result,
        intelligence,
        constraints
    )

    return {

        "relevance_score": relevance_score,

        "score_breakdown": {
            key: round(value * 100, 2)
            if value is not None
            else None
            for key, value in scores.items()
        },

        "evidence_coverage": round(
            sum(
                SCORING_WEIGHTS[key]
                for key, value in scores.items()
                if value is not None
            ) * 100,
            2
        ),

        "matched_skills":
            skill_result["matched_skills"],

        "missing_skills":
            skill_result["missing_skills"],

        "skill_coverage":
            skill_result["skill_coverage"],

        "matched_preferred_skills":
            preferred_skill_result[
                "matched_skills"
            ],

        "missing_preferred_skills":
            preferred_skill_result[
                "missing_skills"
            ],

        "eligible": constraints["eligible"],

        "sponsorship_status":
            constraints["sponsorship_status"],

        "explanation": explanation
    }
