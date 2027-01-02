"""Dummy entries, in the shape the form pages send."""

from app.forms import AiSolutionsEnquiry, BusinessEnquiry, ProjectConsultation

PERSON = {
    "full_name": "Test Person",
    "organization_name": "Example Organization",
    "job_title": "Tester",
    "work_email": "person@example.com",
    "contact_number": "+968 0000 0000",
    "consent": True,
}

# route and table name: model, web page, sample entry with every field filled in
FORMS = {
    "business_enquiry": (BusinessEnquiry, "contact.html", PERSON | {
        "enquiry_type": "Services",
        "message": "A test message",
    }),
    "project_consultation": (ProjectConsultation, "project.html", PERSON | {
        "industry": "Oil & Gas",
        "services": ["AI & Intelligent Automation", "Web, Mobile & Digital Commerce"],
        "requirements": "Test requirements",
        "project_stage": "Procurement / RFP",
        "expected_timeline": "1-3 months",
        "estimated_budget": "5,000-20,000",
    }),
    "ai_solutions_enquiry": (AiSolutionsEnquiry, "ai-requirements.html", PERSON | {
        "ai_solutions": ["Not sure yet"],
        "business_challenge": "A test challenge",
        "ai_adoption": "Exploring AI",
        "existing_systems": "Test systems",
        "expected_timeline": "Not decided",
    }),
}


def url(form: str) -> str:
    return "/muscataimarkets/forms/" + form.replace("_", "-")


def fields(required: bool) -> list[tuple[str, str]]:
    return [
        (form, name)
        for form, (model, _, _) in FORMS.items()
        for name, field in model.model_fields.items()
        if field.is_required() == required
    ]
