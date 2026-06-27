from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi import APIRouter, Form, Request
from fastapi.encoders import jsonable_encoder
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel
from werkzeug.security import check_password_hash

from .database import (
    answer_question,
    count_faqs,
    count_history,
    count_users,
    create_faq,
    delete_faq,
    fetch_user,
    fetch_user_by_id,
    get_faq,
    list_faqs,
    list_history,
    save_history,
    update_faq,
)

PROJECT_ROOT = Path(__file__).resolve().parent.parent
templates = Jinja2Templates(directory=str(PROJECT_ROOT / "templates"))

router = APIRouter()


class ChatPayload(BaseModel):
    question: str


def add_flash(request: Request, message: str, category: str = "success") -> None:
    flashes = request.session.setdefault("flash_messages", [])
    flashes.append({"category": category, "message": message})
    request.session["flash_messages"] = flashes


def consume_flashes(request: Request) -> list[dict[str, str]]:
    return request.session.pop("flash_messages", [])


def current_user(request: Request) -> dict[str, Any] | None:
    user_id = request.session.get("user_id")
    if not user_id:
        return None
    return fetch_user_by_id(int(user_id))


def render_page(request: Request, template_name: str, **context: Any):
    context.setdefault("messages", consume_flashes(request))
    context.setdefault("current_user", current_user(request))
    return templates.TemplateResponse(template_name, {"request": request, **context})


def redirect_to(path: str) -> RedirectResponse:
    return RedirectResponse(url=path, status_code=303)


def require_login(request: Request):
    if not request.session.get("user_id"):
        return redirect_to("/login")
    return None


def require_admin(request: Request):
    login_redirect = require_login(request)
    if login_redirect:
        return login_redirect
    if request.session.get("role") != "admin":
        add_flash(request, "Admin access required.", "error")
        return redirect_to("/chat")
    return None


@router.get("/", response_class=HTMLResponse)
def index(request: Request):
    if request.session.get("user_id"):
        return redirect_to("/chat")
    return redirect_to("/login")


@router.get("/login", response_class=HTMLResponse)
def login_page(request: Request):
    if request.session.get("user_id"):
        return redirect_to("/chat")
    return render_page(request, "login.html", title="Login")


@router.post("/login")
def login_submit(
    request: Request,
    username: str = Form(...),
    password: str = Form(...),
):
    user = fetch_user(username.strip())

    if user and check_password_hash(user["password_hash"], password):
        request.session["user_id"] = user["id"]
        request.session["username"] = user["username"]
        request.session["full_name"] = user["full_name"]
        request.session["role"] = user["role"]
        add_flash(request, f"Welcome back, {user['full_name']}!", "success")
        return redirect_to("/chat")

    add_flash(request, "Invalid username or password.", "error")
    return redirect_to("/login")


@router.get("/logout")
def logout(request: Request):
    request.session.clear()
    request.session["flash_messages"] = [{"category": "success", "message": "You have been logged out."}]
    return redirect_to("/login")


@router.get("/chat", response_class=HTMLResponse)
def chat(request: Request):
    login_redirect = require_login(request)
    if login_redirect:
        return login_redirect

    user_id = int(request.session["user_id"])
    return render_page(request, "chat.html", history=list_history(user_id), faqs=list_faqs(), title="Chat")


@router.post("/api/chat")
def api_chat(request: Request, payload: ChatPayload):
    login_redirect = require_login(request)
    if login_redirect:
        return JSONResponse({"error": "Not authenticated."}, status_code=401)

    question = payload.question.strip()
    if not question:
        return JSONResponse({"error": "Question is required."}, status_code=400)

    answer, faq_id = answer_question(question)
    save_history(int(request.session["user_id"]), question, answer, faq_id)

    return JSONResponse(jsonable_encoder({"question": question, "answer": answer, "matched_faq_id": faq_id}))


@router.get("/history", response_class=HTMLResponse)
def history(request: Request):
    login_redirect = require_login(request)
    if login_redirect:
        return login_redirect

    user_id = int(request.session["user_id"])
    return render_page(request, "history.html", history=list_history(user_id), title="My Chat History")


@router.get("/admin", response_class=HTMLResponse)
def admin_dashboard(request: Request):
    admin_redirect = require_admin(request)
    if admin_redirect:
        return admin_redirect

    return render_page(
        request,
        "admin.html",
        counts={"users": count_users(), "faqs": count_faqs(), "history": count_history()},
        title="Admin Dashboard",
    )


@router.get("/admin/faqs", response_class=HTMLResponse)
def admin_faqs_page(request: Request, edit_id: int | None = None):
    admin_redirect = require_admin(request)
    if admin_redirect:
        return admin_redirect

    edit_item = get_faq(edit_id) if edit_id else None
    return render_page(request, "faqs.html", faqs=list_faqs(), edit_item=edit_item, title="Manage FAQs")


@router.post("/admin/faqs")
def admin_faqs_submit(
    request: Request,
    action: str = Form("add"),
    faq_id: str = Form(""),
    question: str = Form(""),
    answer: str = Form(""),
    category: str = Form("General"),
    keywords: str = Form(""),
):
    admin_redirect = require_admin(request)
    if admin_redirect:
        return admin_redirect

    faq_id_value = int(faq_id) if faq_id.strip() else None
    clean_category = category.strip() or "General"
    clean_keywords = keywords.strip() or None

    if action == "delete" and faq_id_value:
        delete_faq(faq_id_value)
        add_flash(request, "FAQ deleted.", "success")
        return redirect_to("/admin/faqs")

    if not question.strip() or not answer.strip():
        add_flash(request, "Question and answer are required.", "error")
        if faq_id_value:
            return redirect_to(f"/admin/faqs?edit_id={faq_id_value}")
        return redirect_to("/admin/faqs")

    if faq_id_value:
        update_faq(faq_id_value, question.strip(), answer.strip(), clean_category, clean_keywords)
        add_flash(request, "FAQ updated.", "success")
    else:
        create_faq(question.strip(), answer.strip(), clean_category, clean_keywords)
        add_flash(request, "FAQ added.", "success")

    return redirect_to("/admin/faqs")


@router.get("/admin/history", response_class=HTMLResponse)
def admin_history(request: Request):
    admin_redirect = require_admin(request)
    if admin_redirect:
        return admin_redirect

    return render_page(request, "history.html", history=list_history(), title="All Chat History", admin_view=True)


