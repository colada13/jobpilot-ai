
import re
import html

from bs4 import BeautifulSoup

from services.skill_normalizer import extract_skills


def clean_description(description: str) -> str:

    decoded = html.unescape(description or "")

    soup = BeautifulSoup(decoded, "html.parser")

    for tag in soup(["script", "style"]):
        tag.decompose()

    return soup.get_text(
        separator="\n",
        strip=True
    )


def extract_experience(text: str) -> dict:

    patterns = [

        # Examples: 3-5 years, 3 to 5 years
        (
            r"(\d{1,2})\s*(?:-|–|—|to)\s*"
            r"(\d{1,2})\s*(?:years?|yrs?)"
            r"\s+(?:of\s+)?"
            r"(?:[\w-]+\s+){0,5}experience"
        ),

        # Examples: 3+ years, 5 years of experience
        (
            r"(\d{1,2})\s*\+?\s*"
            r"(?:years?|yrs?)\s+"
            r"(?:of\s+)?"
            r"(?:[\w-]+\s+){0,5}experience"
        )
    ]

    evidence = []

    for pattern in patterns:

        for match in re.finditer(
            pattern,
            text,
            re.IGNORECASE
        ):

            years = int(match.group(1))

            if years <= 30:

                evidence.append({
                    "years": years,
                    "text": match.group(0)
                })

    values = [
        item["years"]
        for item in evidence
    ]

    return {
        "minimum_years": min(values)
        if values else None,

        "experience_mentions": evidence
    }


def extract_seniority(title: str) -> str:

    title = title.lower()

    if re.search(
        r"\b(intern|internship)\b", title
    ):
        return "Internship"

    if re.search(
        r"\b(principal|staff|distinguished)\b",
        title
    ):
        return "Staff+"

    if re.search(
        r"\b(manager|director|head|vp)\b",
        title
    ):
        return "Management"

    if re.search(
        r"\b(senior|sr\.?|lead|iii|iv)\b",
        title
    ):
        return "Senior"

    if re.search(
        r"\b(junior|jr\.?|associate|entry.level|"
        r"new grad|graduate|i)\b",
        title
    ):
        return "Entry-level"

    if re.search(r"\bii\b", title):
        return "Mid-level"

    return "Unknown"


def extract_work_mode(
    title: str,
    location: str,
    description: str
) -> str:

    text = f"{title}\n{location}".lower()

    if re.search(r"\bhybrid\b", text):
        return "Hybrid"

    if re.search(
        r"\bremote\b", text
    ):
        return "Remote"

    if re.search(
        r"\b(on-site|onsite|in-office)\b",
        text
    ):
        return "On-site"

    # Only use relatively explicit statements
    # from the description.

    text = description.lower()

    if re.search(
        r"\b(this is a hybrid|"
        r"hybrid work arrangement|"
        r"hybrid position)\b",
        text
    ):
        return "Hybrid"

    if re.search(
        r"\b(fully remote|"
        r"this is a remote position|"
        r"100% remote)\b",
        text
    ):
        return "Remote"

    if re.search(
        r"\b(this is an on-site|"
        r"this is an onsite|"
        r"on-site position)\b",
        text
    ):
        return "On-site"

    return "Unknown"


def extract_sponsorship(text: str) -> dict:

    negative_patterns = [
        r"(?:we|company)\s+(?:do not|does not|"
        r"cannot|will not)\s+"
        r"(?:provide|offer|support)?\s*"
        r"(?:visa\s+)?sponsorship",

        r"not eligible for visa sponsorship",

        r"without\s+(?:current or future\s+)?"
        r"(?:visa|employment)?\s*sponsorship",

        r"visa sponsorship is not available",

        r"unable to sponsor"
    ]

    positive_patterns = [
        r"visa sponsorship is available",

        r"we offer visa sponsorship",

        r"we provide visa sponsorship",

        r"eligible for visa sponsorship"
    ]

    negative = []

    positive = []

    for pattern in negative_patterns:

        match = re.search(
            pattern, text, re.IGNORECASE
        )

        if match:
            negative.append(match.group())

    for pattern in positive_patterns:

        match = re.search(
            pattern, text, re.IGNORECASE
        )

        if match:
            positive.append(match.group())

    if negative and positive:

        status = "Conflicting evidence"

    elif negative:

        status = "Not offered"

    elif positive:

        status = "Offered"

    else:

        status = "Unknown"

    return {
        "status": status,
        "evidence": negative + positive
    }


def extract_requirement_sections(
    description: str
) -> dict:

    required = []
    preferred = []
    other = []

    current = "other"

    required_heading = re.compile(
        r"^(?:minimum qualifications|"
        r"basic qualifications|"
        r"required qualifications|"
        r"required skills|requirements|"
        r"what you bring|what you'll need)"
        r"\s*:?\s*$",
        re.IGNORECASE
    )

    preferred_heading = re.compile(
        r"^(?:preferred qualifications|"
        r"preferred skills|nice to have|"
        r"bonus points|desired qualifications)"
        r"\s*:?\s*$",
        re.IGNORECASE
    )

    other_heading = re.compile(
        r"^(?:responsibilities|benefits|"
        r"about us|about the role|"
        r"what you'll do|compensation|"
        r"equal opportunity)"
        r"\s*:?\s*$",
        re.IGNORECASE
    )

    for line in description.splitlines():

        line = line.strip()

        if not line:
            continue

        if required_heading.match(line):
            current = "required"
            continue

        if preferred_heading.match(line):
            current = "preferred"
            continue

        if other_heading.match(line):
            current = "other"
            continue

        if current == "required":
            required.append(line)

        elif current == "preferred":
            preferred.append(line)

        else:
            other.append(line)

    return {
        "required_text": "\n".join(required),
        "preferred_text": "\n".join(preferred),
        "other_text": "\n".join(other)
    }


def analyze_job(job: dict) -> dict:

    description = clean_description(
        job.get("description", "")
    )

    title = job.get("title", "")

    location = job.get("location", "")

    sections = extract_requirement_sections(
        description
    )

    required_skills = extract_skills(
        sections["required_text"]
    )

    preferred_skills = extract_skills(
        sections["preferred_text"]
    )

    mentioned_skills = extract_skills(
        description
    )

    preferred_skills = [
        skill for skill in preferred_skills
        if skill not in required_skills
    ]

    experience = extract_experience(
        sections["required_text"]
        or description
    )

    return {
        "job_id": job.get("job_id"),

        "title": title,

        "company": job.get("company", ""),

        "location": location,

        "required_skills": required_skills,

        "preferred_skills": preferred_skills,

        "mentioned_skills": mentioned_skills,

        "requirement_section_found": bool(
            sections["required_text"]
        ),

        "minimum_experience_years":
            experience["minimum_years"],

        "experience_evidence":
            experience["experience_mentions"],

        "seniority": extract_seniority(title),

        "work_mode": extract_work_mode(
            title,
            location,
            description
        ),

        "sponsorship": extract_sponsorship(
            description
        )
    }
