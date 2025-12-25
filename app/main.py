from starlette.middleware.sessions import SessionMiddleware
from fastapi.responses import RedirectResponse
from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
import os

# ✅ 匯入資料庫與模型
from .database import Base, engine
from . import models

# ✅ 匯入 router（要在 app 建立後 include）
from .auth import router as auth_router

# ✅ 一定要先建立 app
app = FastAPI()
app.add_middleware(SessionMiddleware, secret_key="your_secret_key_here")

# ✅ SessionMiddleware (登入狀態用)


# ✅ 建立資料表
Base.metadata.create_all(bind=engine)

# ✅ 設定 templates 與 static
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
templates = Jinja2Templates(directory=os.path.join(BASE_DIR, "templates"))
app.mount("/static", StaticFiles(directory=os.path.join(BASE_DIR, "static")), name="static")

# ✅ 匯入 router
app.include_router(auth_router)


# ✅ --- 頁面路由 ---

# 首頁（顯示登入狀態）
@app.get("/", response_class=HTMLResponse)
async def home(request: Request):
    username = request.session.get("username")
    role = request.session.get("role")
    return templates.TemplateResponse("index.html", {
        "request": request,
        "username": username,
        "role": role
    })

# 登入頁
@app.get("/login", response_class=HTMLResponse)
async def login_page(request: Request):
    return templates.TemplateResponse("login.html", {"request": request})

# 註冊頁
@app.get("/register", response_class=HTMLResponse)
async def register_page(request: Request):
    return templates.TemplateResponse("register.html", {"request": request})

# 登出
@app.get("/logout")
async def logout(request: Request):
    request.session.clear()
    return RedirectResponse(url="/", status_code=303)


# 委託人首頁
@app.get("/employer/", response_class=HTMLResponse)
async def employer_home(request: Request):
    username = request.session.get("username")
    if not username:
        return RedirectResponse(url="/login", status_code=303)
    return templates.TemplateResponse("employer.html", {
        "request": request,
        "username": username
    })

# 接案人首頁
@app.get("/freelancer/", response_class=HTMLResponse)
async def freelancer_home(request: Request):
    username = request.session.get("username")
    if not username:
        return RedirectResponse(url="/login", status_code=303)
    return templates.TemplateResponse("freelancer.html", {
        "request": request,
        "username": username
    })

from sqlalchemy.orm import Session
from fastapi import Depends, Form
from .database import get_db
from .models import Project, User, Rating
from fastapi.responses import RedirectResponse

# 顯示建立專案頁面
@app.get("/employer/new", response_class=HTMLResponse)
async def new_project_page(request: Request):
    username = request.session.get("username")
    if not username:
        return RedirectResponse(url="/login", status_code=303)
    return templates.TemplateResponse("employer_new.html", {"request": request})

# 處理專案建立
@app.post("/employer/new")
async def create_project(
    request: Request,
    title: str = Form(...),
    description: str = Form(...),
    db: Session = Depends(get_db)
):
    username = request.session.get("username")
    if not username:
        return RedirectResponse(url="/login", status_code=303)

    employer = db.query(User).filter(User.username == username).first()
    new_project = Project(title=title, description=description, employer_id=employer.id)
    db.add(new_project)
    db.commit()

    return RedirectResponse(url="/employer/", status_code=303)

from sqlalchemy import func

def calc_average_rating(db, target_user_id: int, target_role: str):
    result = (
        db.query(
            func.avg(
                (Rating.score1 + Rating.score2 + Rating.score3) / 3.0
            ),
            func.count(Rating.id)
        )
        .filter(
            Rating.target_id == target_user_id,
            Rating.target_role == target_role
        )
        .first()
    )

    avg = round(result[0], 2) if result[0] is not None else None
    cnt = result[1]

    return avg, cnt













# 查看可接專案
from sqlalchemy.orm import Session
from fastapi import Request, Depends
from fastapi.responses import HTMLResponse, RedirectResponse

@app.get("/freelancer/view", response_class=HTMLResponse)
async def view_projects(request: Request, db: Session = Depends(get_db)):
    username = request.session.get("username")
    if not username:
        return RedirectResponse(url="/login", status_code=303)

    # 1️⃣ 撈可接的專案
    projects = (
        db.query(Project)
        .filter(Project.status == "open")
        .all()
    )

    # 2️⃣ 收集所有雇主 id
    employer_ids = {p.employer_id for p in projects if p.employer_id}

    employer_ratings = {}

    # 3️⃣ 幫每個雇主算評價
    for eid in employer_ids:
        avg, cnt = calc_average_rating(db, eid, "employer")

        comments_rows = (
            db.query(Rating.comment)
            .filter(
                Rating.target_id == eid,
                Rating.target_role == "employer",
                Rating.comment.isnot(None),
                Rating.comment != ""
            )
            .order_by(Rating.created_at.desc())
            .limit(3)
            .all()
        )

        employer_ratings[eid] = {
            "avg": avg,
            "count": cnt,
            "comments": [c[0] for c in comments_rows]
        }

    # 4️⃣ 一次回傳
    return templates.TemplateResponse(
        "freelancer_projects.html",
        {
            "request": request,
            "projects": projects,
            "employer_ratings": employer_ratings,
        },
    )






# 顯示專案修改頁面
@app.get("/employer/edit/{project_id}", response_class=HTMLResponse)
async def edit_project_page(request: Request, project_id: int, db: Session = Depends(get_db)):
    username = request.session.get("username")
    if not username:
        return RedirectResponse(url="/login", status_code=303)

    project = db.query(Project).filter(Project.id == project_id).first()

    # 只能修改「尚未被接案」的專案
    if not project or project.status != "open":
        return RedirectResponse(url="/employer/manage", status_code=303)

    return templates.TemplateResponse("employer_edit.html", {
        "request": request,
        "project": project
    })


# 處理專案修改提交
@app.post("/employer/edit/{project_id}")
async def update_project(
    request: Request,
    project_id: int,
    title: str = Form(...),
    description: str = Form(...),
    db: Session = Depends(get_db)
):
    username = request.session.get("username")
    if not username:
        return RedirectResponse(url="/login", status_code=303)

    project = db.query(Project).filter(Project.id == project_id).first()
    if not project or project.status != "open":
        return RedirectResponse(url="/employer/manage", status_code=303)

    # 更新內容
    project.title = title
    project.description = description
    db.commit()

    return RedirectResponse(url="/employer/manage", status_code=303)


# 接案功能
@app.post("/freelancer/take/{project_id}")
async def take_project(
    request: Request,
    project_id: int,
    quote: float = Form(...),
    db: Session = Depends(get_db)
):
    username = request.session.get("username")
    if not username:
        return RedirectResponse(url="/login", status_code=303)

    project = db.query(Project).filter(Project.id == project_id).first()
    freelancer = db.query(User).filter(User.username == username).first()

    if project and project.status == "open":
        project.status = "offered"
        project.freelancer_id = freelancer.id
        project.quote = quote
        db.commit()

    return RedirectResponse(url="/freelancer/view", status_code=303)



from sqlalchemy import and_
from fastapi.responses import HTMLResponse
from fastapi import Depends, Request
from fastapi.responses import RedirectResponse

@app.get("/employer/manage", response_class=HTMLResponse)
async def manage_projects(request: Request, db: Session = Depends(get_db)):
    username = request.session.get("username")
    if not username:
        return RedirectResponse(url="/login", status_code=303)

    employer = db.query(User).filter(User.username == username).first()
    if not employer:
        return RedirectResponse(url="/login", status_code=303)

    projects = db.query(Project).filter(Project.employer_id == employer.id).all()

    # ---------- 1. 建 freelancer_ratings：接案人的平均評價與評論 ----------
    freelancer_ids = {p.freelancer_id for p in projects if p.freelancer_id}
    freelancer_ratings = {}

    if freelancer_ids:
        ratings = (
            db.query(Rating)
            .filter(
                Rating.target_id.in_(freelancer_ids),
                Rating.target_role == "freelancer"
            )
            .all()
        )

        tmp = {}
        for r in ratings:
            # 計算平均分數
            avg_score = round((r.score1 + r.score2 + r.score3) / 3, 2)
            data = tmp.setdefault(r.target_id, {
                "sum": 0.0,
                "count": 0,
                "comments": []
            })
            data["sum"] += avg_score
            data["count"] += 1
            if r.comment:
                data["comments"].append(r.comment)

        for uid, data in tmp.items():
            freelancer_ratings[uid] = {
                "avg": round(data["sum"] / data["count"], 1),
                "comments": data["comments"][:3]  # 取前三則
            }

    # ---------- 2. 建 can_rate_freelancer：這個專案委託人能不能評價接案人 ----------
    can_rate_freelancer = {}
    for p in projects:
        # 只有在「已結案」且有接案人時可以評價
        if p.status != "done" or not p.freelancer_id:
            can_rate_freelancer[p.id] = False
            continue

        existing = (
            db.query(Rating)
            .filter(
                Rating.project_id == p.id,
                Rating.rater_id == employer.id,
                Rating.target_role == "freelancer"
            )
            .first()
        )
        can_rate_freelancer[p.id] = (existing is None)

    return templates.TemplateResponse("employer_manage.html", {
        "request": request,
        "projects": projects,
        "freelancer_ratings": freelancer_ratings,
        "can_rate_freelancer": can_rate_freelancer,
    })




# 委託人接受報價（結案）
@app.get("/employer/accept/{project_id}")
async def accept_project(request: Request, project_id: int, db: Session = Depends(get_db)):
    project = db.query(Project).filter(Project.id == project_id).first()
    if project and project.status == "offered":
        project.status = "done"
        db.commit()
    return RedirectResponse(url="/employer/manage", status_code=303)


# 委託人退件（專案回到可接狀態）
@app.get("/employer/reject/{project_id}")
async def reject_project(request: Request, project_id: int, db: Session = Depends(get_db)):
    project = db.query(Project).filter(Project.id == project_id).first()
    if project and project.status == "offered":
        project.status = "open"
        project.freelancer_id = None
        project.quote = None
        db.commit()
    return RedirectResponse(url="/employer/manage", status_code=303)

from fastapi import Form, Depends, Request
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session

@app.post("/employer/rate/{project_id}")
def rate_freelancer(
    project_id: int,
    score1: int = Form(...),
    score2: int = Form(...),
    score3: int = Form(...),
    comment: str = Form(None),
    request: Request = None,
    db: Session = Depends(get_db),
):
    # ---------- 驗證登入 ----------
    username = request.session.get("username")
    if not username:
        return RedirectResponse("/login", status_code=303)

    employer = db.query(User).filter(User.username == username).first()
    if not employer:
        return RedirectResponse("/login", status_code=303)

    employer_id = employer.id

    # ---------- 專案檢查 ----------
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project or not project.freelancer_id:
        return RedirectResponse("/employer/manage", status_code=303)

    freelancer_id = project.freelancer_id  # ✅ 關鍵：這一行一定要有

    # ---------- 防止重複評價 ----------
    exists = (
        db.query(Rating)
        .filter(
            Rating.project_id == project_id,
            Rating.rater_id == employer_id,
            Rating.rater_role == "employer",
            Rating.target_id == freelancer_id,
            Rating.target_role == "freelancer",
        )
        .first()
    )
    if exists:
        return RedirectResponse("/employer/manage", status_code=303)

    # ---------- 建立評價 ----------
    rating = Rating(
        score1=score1,
        score2=score2,
        score3=score3,
        comment=comment,
        rater_id=employer_id,
        rater_role="employer",
        target_id=freelancer_id,
        target_role="freelancer",
        project_id=project_id,
    )

    db.add(rating)
    db.commit()

    return RedirectResponse("/employer/manage", status_code=303)





from fastapi.responses import HTMLResponse
from fastapi import Request, Depends
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session
from sqlalchemy import and_

@app.get("/freelancer/history", response_class=HTMLResponse)
async def freelancer_history(request: Request, db: Session = Depends(get_db)):
    username = request.session.get("username")
    if not username:
        return RedirectResponse(url="/login", status_code=303)

    # 找出目前登入的接案人
    freelancer = db.query(User).filter(User.username == username).first()
    if not freelancer:
        return RedirectResponse(url="/login", status_code=303)

    # 撈出「這個接案人參與過、且不是 open 的專案」
    projects = (
        db.query(Project)
        .filter(
            Project.freelancer_id == freelancer.id,
            Project.status != "open"
        )
        .all()
    )

    # --------- 1. 建立 employer_ratings：給模板看的委託人平均評價與評論 ---------
    employer_ids = {p.employer_id for p in projects if p.employer_id}
    employer_ratings = {}

    if employer_ids:
        ratings = (
            db.query(Rating)
            .filter(
                Rating.target_id.in_(employer_ids),
                Rating.target_role == "employer"
            )
            .all()
        )

        tmp = {}
        for r in ratings:
            avg_score = round((r.score1 + r.score2 + r.score3) / 3, 2)
            data = tmp.setdefault(r.target_id, {
                "sum": 0.0,
                "count": 0,
                "comments": []
            })
            data["sum"] += avg_score
            data["count"] += 1
            if r.comment:
                data["comments"].append(r.comment)

        # 算出平均，取到小數點一位
        for uid, data in tmp.items():
            employer_ratings[uid] = {
                "avg": round(data["sum"] / data["count"], 1),
                "comments": data["comments"][:3]  # 只顯示前三筆評論
            }

    # --------- 2. 建立 can_rate_employer：這個專案接案人能不能評價委託人 ---------
    can_rate_employer = {}
    for p in projects:
        # 僅允許在「已結案」狀態評價
        if p.status != "done":
            can_rate_employer[p.id] = False
            continue

        # 查這個接案人是否已經評過這個專案的委託人
        existing = (
            db.query(Rating)
            .filter(
                Rating.project_id == p.id,
                Rating.rater_id == freelancer.id,
                Rating.target_role == "employer"
            )
            .first()
        )
        can_rate_employer[p.id] = (existing is None)

    return templates.TemplateResponse("freelancer_history.html", {
        "request": request,
        "projects": projects,
        "employer_ratings": employer_ratings,
        "can_rate_employer": can_rate_employer,
    })


from fastapi import Form, Depends, Request
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session

@app.post("/freelancer/rate/{project_id}")
async def rate_employer(
    request: Request,
    project_id: int,
    score1: int = Form(...),
    score2: int = Form(...),
    score3: int = Form(...),
    comment: str = Form(""),
    db: Session = Depends(get_db)
):
    # 取得登入使用者
    username = request.session.get("username")
    if not username:
        return RedirectResponse(url="/login", status_code=303)

    freelancer = db.query(User).filter(User.username == username).first()
    if not freelancer:
        return RedirectResponse(url="/login", status_code=303)

    # 找出專案並確認是該接案人的已完成專案
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project or project.freelancer_id != freelancer.id or project.status != "done":
        return RedirectResponse(url="/freelancer/history", status_code=303)

    # 檢查是否已經評價過
    existing = (
        db.query(Rating)
        .filter(
            Rating.project_id == project_id,
            Rating.rater_id == freelancer.id,
            Rating.target_role == "employer"
        )
        .first()
    )
    if existing:
        return RedirectResponse(url="/freelancer/history", status_code=303)

    # 新增評價
    rating = Rating(
        project_id=project_id,
        rater_id=freelancer.id,
        rater_role="freelancer",
        target_id=project.employer_id,
        target_role="employer",
        score1=score1,
        score2=score2,
        score3=score3,
        comment=comment
    )

    db.add(rating)
    db.commit()

    return RedirectResponse(url="/freelancer/history", status_code=303)



