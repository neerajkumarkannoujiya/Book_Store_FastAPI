import os

from fastapi import APIRouter, Depends, File, Form, Request, UploadFile
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session

from config import SESSION_VERSION, UPLOAD_FOLDER
from database import get_db
from helpers import (
    allowed_file,
    templates,
    flash,
    go_to_login,
    is_logged_in,
    save_image,
)
from models import Book, User

router = APIRouter()


# ==================== HOME ====================

# "/" and "/books" show the same page
@router.get("/")
@router.get("/books", name="list_books")
def home(request: Request, db: Session = Depends(get_db)):
    if not is_logged_in(request):
        return go_to_login(request, "Please login to view the books.")

    # ONLY books belonging to the logged-in user
    books = db.query(Book).filter_by(
        user_id=request.session["user_id"]
    ).order_by(Book.id.desc()).all()

    return templates.TemplateResponse(request=request, name="home.html", context={"books": books})


# ==================== REGISTER ====================

@router.get("/register")
def register(request: Request):
    return templates.TemplateResponse(request=request, name="register.html", context={})


@router.post("/register")
def register_submit(
    request: Request,
    name: str = Form(""),
    email: str = Form(""),
    phone: str = Form(""),
    password: str = Form(""),
    confirm_password: str = Form(""),
    db: Session = Depends(get_db),
):
    if not all([name, email, phone, password]):
        flash(request, "Please fill in all required fields.", "danger")
        return RedirectResponse("/register", status_code=303)

    if password != confirm_password:
        flash(request, "Passwords do not match.", "danger")
        return RedirectResponse("/register", status_code=303)

    if db.query(User).filter_by(email=email).first():
        flash(request, "Email is already registered.", "warning")
        return RedirectResponse("/register", status_code=303)

    db.add(User(name=name, email=email, phone=phone, password=password))
    db.commit()

    flash(request, "Registration successful. Please login.", "success")
    return RedirectResponse("/login", status_code=303)


# ==================== LOGIN / LOGOUT ====================

@router.get("/login")
def login(request: Request):
    return templates.TemplateResponse(request=request, name="login.html", context={})


@router.post("/login")
def login_submit(
    request: Request,
    email: str = Form(""),
    password: str = Form(""),
    db: Session = Depends(get_db),
):
    user = db.query(User).filter_by(email=email).first()

    if user and user.password == password:
        request.session["user_id"] = user.id
        request.session["session_version"] = SESSION_VERSION
        return RedirectResponse("/", status_code=302)

    flash(request, "Invalid email or password. Please try again.", "danger")
    return templates.TemplateResponse(request=request, name="login.html", context={})


@router.get("/logout")
def logout(request: Request):
    request.session.clear()
    return RedirectResponse("/login", status_code=302)


# ==================== PROFILE ====================

@router.get("/profile")
def profile(request: Request, db: Session = Depends(get_db)):
    if not is_logged_in(request):
        return go_to_login(request, "Please login again.")

    user = db.get(User, request.session["user_id"])
    if not user:
        return go_to_login(request, "User account not found.")

    # ONLY show books uploaded by the current logged-in user
    books = db.query(Book).filter_by(user_id=user.id).order_by(Book.id.desc()).all()

    return templates.TemplateResponse(request=request, name="profile.html", context={"user": user, "books": books})


# ==================== ADD BOOK ====================

@router.get("/books/add")
def add_book(request: Request):
    if not is_logged_in(request):
        return go_to_login(request)

    return templates.TemplateResponse(request=request, name="add_book.html", context={})


@router.post("/books/add")
def add_book_submit(
    request: Request,
    title: str = Form(""),
    author: str = Form(""),
    price: str = Form(""),
    category: str = Form(""),
    description: str = Form(""),
    image: UploadFile = File(None),
    db: Session = Depends(get_db),
):
    if not is_logged_in(request):
        return go_to_login(request)

    title = title.strip()
    author = author.strip()
    price = price.strip()

    if not title or not author or not price:
        flash(request, "Title, author and price are required.", "danger")
        return templates.TemplateResponse(request=request, name="add_book.html", context={})

    try:
        price = float(price)
    except ValueError:
        flash(request, "Please enter a valid price.", "danger")
        return templates.TemplateResponse(request=request, name="add_book.html", context={})

    image_name = None
    if image and image.filename:
        if not allowed_file(image.filename):
            flash(request, "Only PNG, JPG, JPEG and WEBP images are allowed.", "danger")
            return templates.TemplateResponse(request=request, name="add_book.html", context={})
        image_name = save_image(image)

    # Associate this book with the current logged-in user
    book = Book(
        user_id=request.session["user_id"],
        title=title,
        author=author,
        price=price,
        category=category.strip(),
        description=description.strip(),
        image=image_name,
    )
    db.add(book)
    db.commit()

    return RedirectResponse("/profile", status_code=303)


# ==================== EDIT BOOK ====================

@router.get("/books/edit/{id}")
def edit_book(id: int, request: Request, db: Session = Depends(get_db)):
    if not is_logged_in(request):
        return go_to_login(request)

    # Only find a book that belongs to the current user
    book = db.query(Book).filter_by(id=id, user_id=request.session["user_id"]).first()
    if not book:
        flash(request, "Book not found or you do not have permission to edit it.", "danger")
        return RedirectResponse("/profile", status_code=303)

    return templates.TemplateResponse(request=request, name="edit_book.html", context={"book": book})


@router.post("/books/edit/{id}")
def edit_book_submit(
    id: int,
    request: Request,
    title: str = Form(""),
    author: str = Form(""),
    price: str = Form(""),
    category: str = Form(""),
    description: str = Form(""),
    image: UploadFile = File(None),
    db: Session = Depends(get_db),
):
    if not is_logged_in(request):
        return go_to_login(request)

    # Only find a book that belongs to the current user
    book = db.query(Book).filter_by(id=id, user_id=request.session["user_id"]).first()
    if not book:
        flash(request, "Book not found or you do not have permission to edit it.", "danger")
        return RedirectResponse("/profile", status_code=303)

    title = title.strip()
    author = author.strip()
    price = price.strip()

    if not title or not author or not price:
        flash(request, "Title, author and price are required.", "danger")
        return templates.TemplateResponse(request=request, name="edit_book.html", context={"book": book})

    try:
        price = float(price)
    except ValueError:
        flash(request, "Please enter a valid price.", "danger")
        return templates.TemplateResponse(request=request, name="edit_book.html", context={"book": book})

    if image and image.filename:
        if not allowed_file(image.filename):
            flash(request, "Only PNG, JPG, JPEG and WEBP images are allowed.", "danger")
            return templates.TemplateResponse(request=request, name="edit_book.html", context={"book": book})
        book.image = save_image(image)

    book.title = title
    book.author = author
    book.price = price
    book.category = category.strip()
    book.description = description.strip()
    db.commit()

    return RedirectResponse("/profile", status_code=303)


# ==================== DELETE BOOK ====================

@router.get("/books/delete/{id}")
def delete_book_confirm(id: int, request: Request, db: Session = Depends(get_db)):
    if not is_logged_in(request):
        return go_to_login(request, "Please login to delete a book.")

    # Only find a book that belongs to the current user
    book = db.query(Book).filter_by(id=id, user_id=request.session["user_id"]).first()
    if not book:
        flash(request, "Book not found or you do not have permission to delete it.", "danger")
        return RedirectResponse("/profile", status_code=303)

    return templates.TemplateResponse(request=request, name="delete_book.html", context={"book": book})


@router.post("/books/delete/{id}")
def delete_book(id: int, request: Request, db: Session = Depends(get_db)):
    if not is_logged_in(request):
        return go_to_login(request, "Please login to delete a book.")

    # Only allow the current user to delete THEIR OWN book
    book = db.query(Book).filter_by(id=id, user_id=request.session["user_id"]).first()
    if not book:
        flash(request, "Book not found or you do not have permission to delete it.", "danger")
        return RedirectResponse("/profile", status_code=303)

    # Delete image from uploads folder
    if book.image:
        image_path = os.path.join(UPLOAD_FOLDER, book.image)
        if os.path.exists(image_path):
            os.remove(image_path)

    db.delete(book)
    db.commit()

    return RedirectResponse("/profile", status_code=303)