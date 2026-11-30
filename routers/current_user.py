from fastapi import APIRouter , Depends , Request , File , UploadFile
from database import get_db
from sqlalchemy.orm import Session
from fastapi.templating import Jinja2Templates
from auth import get_current_user
from schema import ApplicationListingResponse , job_description
import models
import uuid
import shutil
import os
from state import State  # kept for any future direct use
from workflow import graph

router = APIRouter()

templates = Jinja2Templates(directory="templates")

@router.get("/health")
def activate():
    return {"status": "OK"}

@router.head("/health", include_in_schema=False)
def health_check():
    return Response(status_code=200)

@router.get("/listing")
async def index(request : Request):
    return templates.TemplateResponse(
        request=request,
        name="listings.html"
    )

@router.get(
    "/listing/all",
    response_model=list[ApplicationListingResponse]
)
def get_all_listings(
    db: Session = Depends(get_db),
    current_user = Depends(get_current_user)
):

    applications = (
        db.query(models.Application)
        .filter(
            models.Application.user_id ==
            current_user.id
        )
        .order_by(
            models.Application.applied_at.desc()
        )
        .all()
    )


    return applications 


@router.get('/user/resume')
def index(request : Request):
    return templates.TemplateResponse(
        request=request,
        name="resume_upload.html"
    )

async def save_resume(
    resume: UploadFile 
):
    resume_uuid = str(uuid.uuid4()) 
    os.makedirs("resume" , exist_ok=True)
    path = f"resume/{resume_uuid}.pdf"

    with open(path, "wb") as f:
        shutil.copyfileobj(resume.file, f)
    
    return resume_uuid

@router.post('/user/resume')
async def upload_resume(
    resume: UploadFile = File(...),
    current_user = Depends(get_current_user)
):
    
    resume_uuid = await save_resume(
        resume 
    )


    return {
        "resume_uuid": resume_uuid 
    }

@router.get("/user/job_description")
def index(request : Request):
    return templates.TemplateResponse(
        request=request,
        name="job_description.html"
    )

@router.post("/user/job_description")
async def create_job_description(
    job_description : job_description,
    current_user = Depends(get_current_user)
):
    os.makedirs("description" , exist_ok=True)
    with open(f"description/{job_description.resume_uuid}.txt" , "w" , encoding="utf-8") as f:
        f.write(job_description.job_description)
    
    return job_description

@router.get("/user/analyse_resume")
def index(request : Request):
    return templates.TemplateResponse(
        request=request,
        name="application_analysis.html"
    )

@router.get("/user/analyse_resume/{uuid}") 
async def index(uuid : str , current_user = Depends(get_current_user) , db : Session = Depends(get_db)):

    # Read the job description that was saved during the JD upload step
    jd_path = f"description/{uuid}.txt"
    with open(jd_path, "r", encoding="utf-8") as f:
        raw_jd = f.read()

    # Invoke the async pipeline
    responce = await graph.ainvoke({
        "uuid": uuid,
        "raw_jd": raw_jd,
    })

    match_results   = responce.get("match_results") or []
    jd_requirements = responce.get("jd_requirements") or []

    matched_skills = [m["skill"] for m in match_results if m.get("matched")]
    missing_skills = [m["skill"] for m in match_results if not m.get("matched")]

    # Use the semantic final_score from the scoring node (0-100)
    match_score = round(responce.get("final_score") or 0)

    application = models.Application(
        user_id         = current_user.id,
        company_name    = responce.get("company_name") or "Unknown",
        role            = responce.get("role") or "Unknown",
        job_description = raw_jd,
        required_skills = jd_requirements,
        matched_skills  = matched_skills,
        missing_skills  = missing_skills,
        match_score     = match_score,
        recommendation  = responce.get("candidate_summary"),
        analysis_json   = {
            "role":            responce.get("role") or "Unknown",
            "company_name":    responce.get("company_name") or "Unknown",
            "match_score":     match_score,
            "required_skills": jd_requirements,
            "matched_skills":  matched_skills,
            "missing_skills":  missing_skills,
            "recommendation":  responce.get("candidate_summary"),
            "strengths":       responce.get("strengths") or [],
            "conflicts":       responce.get("conflicts") or [],
            "score_breakdown": responce.get("score_breakdown") or {},
        },
    )

    db.add(application)
    db.commit()
    db.refresh(application)

    # Return enriched response so the frontend gets the full scoring breakdown
    return {
        "id":              application.id,
        "company_name":    application.company_name,
        "role":            application.role,
        "match_score":     application.match_score,
        "required_skills": application.required_skills,
        "matched_skills":  application.matched_skills,
        "missing_skills":  application.missing_skills,
        "recommendation":  application.recommendation,
        "strengths":       responce.get("strengths") or [],
        "conflicts":       responce.get("conflicts") or [],
        "score_breakdown": responce.get("score_breakdown") or {},
        "applied_at":      application.applied_at,
    }

@router.get("/listing/details/{listing_id}")
def index(request : Request):
    return templates.TemplateResponse(
        request=request,
        name="application_details.html"
    ) 


@router.get("/listing/{listing_id}")
def get_listing(listing_id : int , current_user = Depends(get_current_user) , db : Session = Depends(get_db)):
    application = db.query(models.Application).filter(
        models.Application.id == listing_id,
        models.Application.user_id == current_user.id,
    ).first()

    if not application:
        from fastapi import HTTPException
        raise HTTPException(status_code=404, detail="Application not found")

    # Return saved analysis_json if available, falling back to flat columns
    saved = application.analysis_json or {}
    return {
        "id":              application.id,
        "company_name":    saved.get("company_name") or application.company_name,
        "role":            saved.get("role")         or application.role,
        "match_score":     saved.get("match_score")  or application.match_score,
        "required_skills": saved.get("required_skills") or application.required_skills or [],
        "matched_skills":  saved.get("matched_skills")  or application.matched_skills  or [],
        "missing_skills":  saved.get("missing_skills")  or application.missing_skills  or [],
        "recommendation":  saved.get("recommendation")  or application.recommendation,
        "strengths":       saved.get("strengths")        or [],
        "conflicts":       saved.get("conflicts")        or [],
        "score_breakdown": saved.get("score_breakdown")  or {},
        "applied_at":      application.applied_at,
    }

@router.delete("/listing/{listing_id}")
def index(listing_id : int , current_user = Depends(get_current_user) , db : Session = Depends(get_db)):

    application = db.query(models.Application).filter(models.Application.id == listing_id) 

    application.delete(synchronize_session=False)
    db.commit()

    return application