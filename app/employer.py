from fastapi import APIRouter, Request, Form, Depends
from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session
from app.database import get_db
from app import models

router = APIRouter(prefix="/employer", tags=["employer"])
templates = Jinja2Templates(directory="app/templates")

def get_current_user(request: Request, db: Session):
    uid = request.session.get("user_id")
    if not uid:
        return None
    return db.query(models.User).get(uid)

@router.get("/")
def employer_home(request: Request, db: Session = Depends(get_db)):
    user = get_current_user(request, db)
    if not user or user.role != "employer":
        return RedirectResponse(url="/login")
    projects = db.query(models.Project).filter(models.Project.employer_id == user.id).all()
    return templates.TemplateResponse("employer.html", {"request": request, "projects": projects})

@router.get("/create")
def create_page(request: Request):
    return templates.TemplateResponse("create_project.html", {"request": request})

@router.post("/create")
def create_project(request: Request, title: str = Form(...), description: str = Form(""), budget: float = Form(0.0), db: Session = Depends(get_db)):
    uid = request.session.get("user_id")
    new = models.Project(title=title, description=description, budget=budget, employer_id=uid)
    db.add(new); db.commit(); db.refresh(new)
    return RedirectResponse(url="/employer/", status_code=302)

@router.get("/project/{project_id}")
def project_detail(request: Request, project_id: int, db: Session = Depends(get_db)):
    project = db.query(models.Project).get(project_id)
    proposals = db.query(models.Proposal).filter(models.Proposal.project_id == project_id).all()
    return templates.TemplateResponse("project_detail.html", {"request": request, "project": project, "proposals": proposals})

@router.post("/accept/{project_id}/{proposal_id}")
def accept_proposal(project_id: int, proposal_id: int, db: Session = Depends(get_db)):
    proposal = db.query(models.Proposal).get(proposal_id)
    if proposal:
        proposal.accepted = True
        project = db.query(models.Project).get(project_id)
        project.status = "assigned"
        db.commit()
    return RedirectResponse(url=f"/employer/project/{project_id}", status_code=302)

@router.post("/close/{project_id}")
def close_project(project_id: int, action: str = Form(...), db: Session = Depends(get_db)):
    project = db.query(models.Project).get(project_id)
    if action == "close":
        project.status = "closed"
    elif action == "return":
        project.status = "returned"
    db.commit()
    return RedirectResponse(url=f"/employer/project/{project_id}", status_code=302)
