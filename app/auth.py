from fastapi import APIRouter, Depends, Form, HTTPException, Request
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session
from .database import get_db
from .models import User
from werkzeug.security import generate_password_hash, check_password_hash

# ✅ 這行非常重要！要在所有 @router 之前
router = APIRouter()

# ✅ 註冊
@router.post("/register")
def register(
    username: str = Form(...),
    email: str = Form(...),
    password: str = Form(...),
    db: Session = Depends(get_db)
):
    # 檢查帳號是否重複
    existing_user = db.query(User).filter(User.username == username).first()
    if existing_user:
        # 已註冊 → 直接導向登入頁
        return RedirectResponse(url="/login", status_code=303)

    # 加密密碼
    hashed_pw = generate_password_hash(password)

    # 新增使用者
    new_user = User(
        username=username,
        email=email,
        password=hashed_pw,
        role="freelancer" 
    )

    db.add(new_user)
    db.commit()
    db.refresh(new_user)

    # ✅ 註冊成功 → 導向登入頁
    return RedirectResponse(url="/login", status_code=303)


@router.post("/login")
def login(
    request: Request,
    username: str = Form(...),
    password: str = Form(...),
    db: Session = Depends(get_db)
):
    user = db.query(User).filter(User.username == username).first()
    if not user:
        raise HTTPException(status_code=400, detail="帳號不存在")

    if not check_password_hash(user.password, password):
        raise HTTPException(status_code=400, detail="密碼錯誤")

    # ✅ 登入成功 → 將使用者資訊存入 session
    request.session["username"] = user.username
    request.session["role"] = user.role

    # ✅ 導向首頁
    return RedirectResponse(url="/", status_code=303)
