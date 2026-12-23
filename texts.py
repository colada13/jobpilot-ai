def build_candidate_text(profile: dict) -> str:

    return "\n".join([

        "Professional summary: " +
        profile.get("professional_summary", ""),

        "Technical skills: " +
        ", ".join(profile.get("skills", [])),

        "Work experience: " +
        " ".join(profile.get("work_experience", [])),

        "Projects: " +
        " ".join(profile.get("projects", [])),

        "Domain expertise: " +
        ", ".join(profile.get("domain_expertise", []))

    ])


# ==========================================
# JOB DOCUMENT
# ==========================================

def build_job_text(job: dict) -> str:

    return (
        f"Job title: {job['title']}\n"
        f"Description: {job['description'][:4000]}"
    )


