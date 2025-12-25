from fastapi import APIRouter, Request, Form, Depends, UploadFile, File
from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session
import aiofiles, os
from app.database import get_db
from app import models

templates = Jinja2Templates(directory="app/templates")
router = APIRouter(prefix="/freelancer", tags=["freelancer"])

def ensure_uploads_dir():
    os.makedirs("app/uploads", exist_ok=True)

@router.get("/")
def freelancer_home(request: Request, db: Session = Depends(get_db)):
    # 列出所有 open 的專案
    projects = db.query(models.Project).filter(models.Project.status == "open").all()
    return templates.TemplateResponse("freelancer.html", {"request": request, "projects": projects})

@router.get("/project/{project_id}")
def project_view(request: Request, project_id: int, db: Session = Depends(get_db)):
    project = db.query(models.Project).get(project_id)
    proposals = db.query(models.Proposal).filter(models.Proposal.project_id == project_id).all()
    return templates.TemplateResponse("project_view.html", {"request": request, "project": project, "proposals": proposals})

@router.post("/project/{project_id}/propose")
async def propose(project_id: int, request: Request, price: float = Form(...), message: str = Form(""), db: Session = Depends(get_db)):
    uid = request.session.get("user_id")
    new = models.Proposal(project_id=project_id, freelancer_id=uid, price=price, message=message)
    db.add(new); db.commit(); db.refresh(new)
    return RedirectResponse(url=f"/freelancer/project/{project_id}", status_code=302)

@router.post("/project/{project_id}/deliver", response_class=RedirectResponse)
async def deliver(project_id: int, request: Request, file: UploadFile = File(...), db: Session = Depends(get_db)):
    ensure_uploads_dir()
    uid = request.session.get("user_id")
    filename = f"{project_id}_{uid}_{file.filename}"
    path = os.path.join("app/uploads", filename)
    async with aiofiles.open(path, 'wb') as out_file:
        content = await file.read()
        await out_file.write(content)
    new = models.Deliverable(project_id=project_id, freelancer_id=uid, file_path=path)
    db.add(new); db.commit(); db.refresh(new)
    # 完成後可改 status（例如 assigned -> closed）視需求
    return RedirectResponse(url=f"/freelancer/project/{project_id}", status_code=302)
