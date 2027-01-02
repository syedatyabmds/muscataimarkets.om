"""The website's forms: one model and one route for each.

A model's field names are the form's input names and its table's column names.
Keep the rules in step with the form pages in the website repository.
"""

from typing import Annotated, Literal

from fastapi import APIRouter, Request
from pydantic import AfterValidator, BaseModel, BeforeValidator, ConfigDict, EmailStr, Field

from app.database import save_entry


def reject_control_characters(value: str) -> str:
    if any(ord(c) < 32 and c not in "\t\n\r" for c in value):
        raise ValueError("contains characters that are not allowed")
    return value


def blank_to_none(value: object) -> object:
    return None if isinstance(value, str) and not value.strip() else value


def text(max_length: int):
    return Annotated[
        str,
        Field(min_length=1, max_length=max_length),
        AfterValidator(reject_control_characters),
    ]


ShortText = text(200)
LongText = text(5000)
Phone = text(40)
BlankToNone = BeforeValidator(blank_to_none)
Timeline = Literal["Within 1 month", "1-3 months", "3-6 months", "More than 6 months", "Not decided"]


class Form(BaseModel):
    """Fields that every form has."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    full_name: ShortText
    organization_name: ShortText
    job_title: Annotated[ShortText | None, BlankToNone] = None
    work_email: Annotated[EmailStr, Field(max_length=254)]
    contact_number: Annotated[Phone | None, BlankToNone] = None
    consent: Literal[True]


class BusinessEnquiry(Form):
    enquiry_type: Literal["Services", "Strategic partnership", "General enquiry", "Other"]
    message: LongText


class ProjectConsultation(Form):
    job_title: ShortText
    industry: Literal[
        "Government & Public Institutions",
        "Government Linked Organizations",
        "Enterprise & Private Sector",
        "Oil & Gas",
        "Healthcare",
        "Fintech & Financial Services",
        "Manpower & Workforce Management",
        "Logistics",
        "Infrastructure",
        "Other",
    ]
    services: Annotated[
        list[
            Literal[
                "AI & Intelligent Automation",
                "Enterprise Systems & Business Management",
                "Software Engineering & Architecture",
                "Web, Mobile & Digital Commerce",
                "Data Management & Governance",
                "Business Intelligence & Decision Support",
                "Systems Integration & Cloud Infrastructure",
                "Digital Transformation & Technology Consulting",
                "Industry & Startup Solutions",
                "System Optimization & Technical Support",
                "Not sure yet",
            ]
        ],
        Field(min_length=1, max_length=11),
    ]
    requirements: LongText
    project_stage: Annotated[
        Literal[
            "Exploring options",
            "Planning",
            "Procurement / RFP",
            "Ready for implementation",
            "Existing system modernization",
        ]
        | None,
        BlankToNone,
    ] = None
    expected_timeline: Annotated[Timeline | None, BlankToNone] = None
    estimated_budget: Annotated[
        Literal[
            "Under 5,000",
            "5,000-20,000",
            "20,001-50,000",
            "Above 50,000",
            "Not decided",
            "Prefer not to disclose",
        ]
        | None,
        BlankToNone,
    ] = None


class AiSolutionsEnquiry(Form):
    ai_solutions: Annotated[
        list[
            Literal[
                "Intelligent workflow automation",
                "AI integration & implementation",
                "AI chatbots & virtual assistants",
                "AI powered decision support",
                "Not sure yet",
            ]
        ],
        Field(min_length=1, max_length=5),
    ]
    business_challenge: LongText
    ai_adoption: Annotated[
        Literal["Exploring AI", "Pilot or proof of concept", "Existing AI solution", "Not sure"] | None,
        BlankToNone,
    ] = None
    existing_systems: Annotated[LongText | None, BlankToNone] = None
    expected_timeline: Annotated[Timeline | None, BlankToNone] = None


router = APIRouter(prefix="/muscataimarkets/forms")
SAVED = {"status": "saved"}


@router.post("/business-enquiry", status_code=201)
async def submit_business_enquiry(form: BusinessEnquiry, request: Request) -> dict[str, str]:
    await save_entry(request.app.state.pool, "business_enquiry", form.model_dump())
    return SAVED


@router.post("/project-consultation", status_code=201)
async def submit_project_consultation(form: ProjectConsultation, request: Request) -> dict[str, str]:
    await save_entry(request.app.state.pool, "project_consultation", form.model_dump())
    return SAVED


@router.post("/ai-solutions-enquiry", status_code=201)
async def submit_ai_solutions_enquiry(form: AiSolutionsEnquiry, request: Request) -> dict[str, str]:
    await save_entry(request.app.state.pool, "ai_solutions_enquiry", form.model_dump())
    return SAVED
