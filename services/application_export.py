from io import BytesIO
from zipfile import ZipFile, ZIP_DEFLATED
from xml.sax.saxutils import escape
import re

from docx import Document
from docx.shared import Inches, Pt

from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer
)
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.pagesizes import letter


# ==========================================
# HELPER FUNCTIONS
# ==========================================

def text(value):
    return str(value or "")


def items(values):
    return (
        "\n".join(f"- {v}" for v in (values or []))
        or "None reported."
    )


# ==========================================
# WORD DOCUMENT GENERATOR
# ==========================================

def docx_bytes(title, sections):

    doc = Document()

    section = doc.sections[0]

    section.top_margin = Inches(0.75)
    section.bottom_margin = Inches(0.75)
    section.left_margin = Inches(0.85)
    section.right_margin = Inches(0.85)

    normal = doc.styles["Normal"]
    normal.font.name = "Calibri"
    normal.font.size = Pt(11)

    if title:
        doc.add_heading(title, 0)

    for heading, body in sections:

        if heading:
            doc.add_heading(heading, level=2)

        for line in text(body).splitlines():
            doc.add_paragraph(line)

    output = BytesIO()

    doc.save(output)

    return output.getvalue()


# ==========================================
# PDF DOCUMENT GENERATOR
# ==========================================

def pdf_bytes(title, sections):

    output = BytesIO()

    styles = getSampleStyleSheet()

    story = []

    if title:
        story.append(
            Paragraph(
                escape(title),
                styles["Title"]
            )
        )

    for heading, body in sections:

        if heading:
            story.append(
                Paragraph(
                    escape(heading),
                    styles["Heading2"]
                )
            )

        for line in text(body).splitlines():

            if line.strip():

                story.append(
                    Paragraph(
                        escape(line),
                        styles["BodyText"]
                    )
                )

            else:
                story.append(Spacer(1, 8))

    if not story:
        story.append(
            Paragraph(
                "No content provided.",
                styles["BodyText"]
            )
        )

    document = SimpleDocTemplate(
        output,
        pagesize=letter,
        leftMargin=60,
        rightMargin=60,
        topMargin=54,
        bottomMargin=54
    )

    document.build(story)

    return output.getvalue()


# ==========================================
# ZIP FILENAME
# ==========================================

def package_filename(result):

    company = result.get("company", "")
    title = result.get("title", "")

    filename = re.sub(
        r"[^A-Za-z0-9_-]+",
        "_",
        f"{company}_{title}"
    ).strip("_")[:100]

    return f'{filename or "JobPilot"}_Application.zip'


# ==========================================
# COMPLETE APPLICATION PACKAGE
# ==========================================

def build_application_zip(result):

    package = result["package"]

    analysis = result.get("skill_analysis") or {}

    context = (
        f"{result.get('title', '')} | "
        f"{result.get('company', '')}\n"
        f"Resume: {result.get('resume_name', '')}"
    )

    review = (
        "AI-generated draft. "
        "Verify all claims before use."
    )

    intro = [
        ("Opportunity", context),
        ("Review note", review)
    ]

    # --------------------------------------
    # RESUME TAILORING
    # --------------------------------------

    resume = intro + [
        (
            "Suggested Professional Summary",
            package.get("professional_summary", "")
        )
    ]

    for index, suggestion in enumerate(
        package.get("resume_suggestions") or [],
        1
    ):

        resume.append(
            (
                f"Suggestion {index}",
                (
                    f"Original: "
                    f"{text(suggestion.get('original_bullet'))}\n\n"
                    f"Revised: "
                    f"{text(suggestion.get('suggested_bullet'))}\n\n"
                    f"Reason: "
                    f"{text(suggestion.get('reasoning'))}"
                )
            )
        )

    # --------------------------------------
    # ATS ALIGNMENT
    # --------------------------------------

    coverage = analysis.get("skill_coverage")

    coverage_text = (
        f"{coverage * 100:.1f}%"
        if isinstance(coverage, (int, float))
        else "Unknown"
    )

    ats = intro + [
        (
            "Detected Required Skill Coverage",
            coverage_text
            + "\nHeuristic analysis, not an employer ATS score."
        ),
        (
            "Matched Skills",
            items(analysis.get("matched_skills"))
        ),
        (
            "Missing Skills",
            items(analysis.get("missing_skills"))
        ),
        (
            "Relevant Keywords",
            items(package.get("relevant_keywords"))
        ),
        (
            "Potential Qualification Gaps",
            items(package.get("missing_qualifications"))
        )
    ]

    # --------------------------------------
    # INTERVIEW PREPARATION
    # --------------------------------------

    interview = intro.copy()

    for index, question in enumerate(
        package.get("interview_questions") or [],
        1
    ):

        interview.append(
            (
                f"{index}. {text(question.get('question'))}",
                (
                    f"Category: "
                    f"{text(question.get('category'))}\n\n"
                    f"Answer guidance:\n"
                    f"{text(question.get('answer_guidance'))}"
                )
            )
        )

    # --------------------------------------
    # APPLICATION READINESS
    # --------------------------------------

    readiness = intro + [
        (
            "Strengths",
            items(package.get("strengths"))
        ),
        (
            "Concerns",
            items(package.get("concerns"))
        ),
        (
            "Recommended Next Actions",
            items(package.get("recommended_actions"))
        )
    ]

    # --------------------------------------
    # COVER LETTER
    # --------------------------------------

    cover_letter = [
        ("", package.get("cover_letter", ""))
    ]

    # --------------------------------------
    # RECRUITER OUTREACH
    # --------------------------------------

    recruiter_email = (
        f"Subject: "
        f"{text(package.get('recruiter_email_subject'))}"
        f"\n\n"
        f"{text(package.get('recruiter_email'))}"
    )

    linkedin_message = text(
        package.get("linkedin_message")
    )

    # --------------------------------------
    # BUILD ZIP ARCHIVE
    # --------------------------------------

    output = BytesIO()

    with ZipFile(
        output,
        "w",
        ZIP_DEFLATED
    ) as archive:

        archive.writestr(
            "Resume_Tailoring.docx",
            docx_bytes(
                "Resume Tailoring",
                resume
            )
        )

        archive.writestr(
            "Cover_Letter.docx",
            docx_bytes(
                "",
                cover_letter
            )
        )

        archive.writestr(
            "Cover_Letter.pdf",
            pdf_bytes(
                "",
                cover_letter
            )
        )

        archive.writestr(
            "Recruiter_Email.txt",
            recruiter_email
        )

        archive.writestr(
            "LinkedIn_Message.txt",
            linkedin_message
        )

        archive.writestr(
            "ATS_Alignment_Report.pdf",
            pdf_bytes(
                "ATS Alignment Report",
                ats
            )
        )

        archive.writestr(
            "Interview_Preparation.docx",
            docx_bytes(
                "Interview Preparation",
                interview
            )
        )

        archive.writestr(
            "Application_Readiness.pdf",
            pdf_bytes(
                "Application Readiness",
                readiness
            )
        )

    return output.getvalue()