import os
import secrets
import shutil
from fastapi import Depends, FastAPI, File, Form, Request, UploadFile
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from sqlalchemy import Column, Float, ForeignKey, Integer, String, Text, create_engine
from sqlalchemy.orm import Session, declarative_base, sessionmaker
from starlette.middleware.sessions import SessionMiddleware
from werkzeug.utils import secure_filename


# ==================== SETUP ====================

UPLOAD_FOLDER = "static/uploads/books"
ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "webp"}
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

# New session version every time the application restarts
SESSION_VERSION = secrets.token_hex(16)

app = FastAPI()

# Gives us request.session (needed for login and flash messages)
app.add_middleware(SessionMiddleware, secret_key="your-secret-key-change-this")

# Serves your css, js and uploaded images at /static
app.mount("/static", StaticFiles(directory="static"), name="static")

templates = Jinja2Templates(directory="templates")


# ==================== DATABASE ====================

engine = create_engine("sqlite:///app.db", connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(bind=engine)
Base = declarative_base()


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True)
    name = Column(String(100), nullable=False)
    email = Column(String(120), unique=True, nullable=False)
    phone = Column(String(15), nullable=False)
    password = Column(String(255), nullable=False)


class Book(Base):
    __tablename__ = "books"

    id = Column(Integer, primary_key=True)
    # Owner of the book
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    title = Column(String(200), nullable=False)
    author = Column(String(150), nullable=False)
    price = Column(Float, nullable=False)
    category = Column(String(100))
    description = Column(Text)
    image = Column(String(255))


Base.metadata.create_all(bind=engine)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


# ==================== HELPERS ====================

def allowed_file(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS


def is_logged_in(request):
    return (
        "user_id" in request.session
        and request.session.get("session_version") == SESSION_VERSION
    )


def flash(request, message, category="message"):
    request.session.setdefault("_flashes", []).append([category, message])



def go_to_login(request, message="Please login first."):
    request.session.clear()
    flash(request, message, "warning")
    return RedirectResponse("/login", status_code=302)


def save_image(image):
    image_name = secure_filename(image.filename)
    with open(os.path.join(UPLOAD_FOLDER, image_name), "wb") as f:
        shutil.copyfileobj(image.file, f)
    return image_name

def render_template(request, name, **context):
    messages = request.session.pop("_flashes", [])

    # A login from before a restart is no longer valid
    if not is_logged_in(request):
        request.session.clear()

    def get_flashed_messages(with_categories=False):
        if with_categories:
            return messages
        return [message for category, message in messages]

    def url_for(endpoint, **values):
        # Flask templates say filename=..., FastAPI calls it path=...
        if "filename" in values:
            values["path"] = values.pop("filename")
        return request.app.url_path_for(endpoint, **values)

    context["session"] = request.session
    context["url_for"] = url_for
    context["get_flashed_messages"] = get_flashed_messages
    return templates.TemplateResponse(request=request, name=name, context=context)


# ==================== HOME ====================

# "/" and "/books" show the same page
@app.get("/")
@app.get("/books", name="list_books")
def home(request: Request, db: Session = Depends(get_db)):
    if not is_logged_in(request):
        return go_to_login(request, "Please login to view the books.")

    # ONLY books belonging to the logged-in user
    books = db.query(Book).filter_by(
        user_id=request.session["user_id"]
    ).order_by(Book.id.desc()).all()

    return render_template(request, "home.html", books=books)


# ==================== REGISTER ====================

@app.get("/register")
def register(request: Request):
    return render_template(request, "register.html")


@app.post("/register")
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

@app.get("/login")
def login(request: Request):
    return render_template(request, "login.html")


@app.post("/login")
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
    return render_template(request, "login.html")


@app.get("/logout")
def logout(request: Request):
    request.session.clear()
    return RedirectResponse("/login", status_code=302)


# ==================== PROFILE ====================

@app.get("/profile")
def profile(request: Request, db: Session = Depends(get_db)):
    if not is_logged_in(request):
        return go_to_login(request, "Please login again.")

    user = db.get(User, request.session["user_id"])
    if not user:
        return go_to_login(request, "User account not found.")

    # ONLY show books uploaded by the current logged-in user
    books = db.query(Book).filter_by(user_id=user.id).order_by(Book.id.desc()).all()

    return render_template(request, "profile.html", user=user, books=books)
   


# ==================== ADD BOOK ====================

@app.get("/books/add")
def add_book(request: Request):
    if not is_logged_in(request):
        return go_to_login(request)

    return render_template(request, "add_book.html")


@app.post("/books/add")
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
        return render_template(request, "add_book.html")

    try:
        price = float(price)
    except ValueError:
        flash(request, "Please enter a valid price.", "danger")
        return render_template(request, "add_book.html")

    image_name = None
    if image and image.filename:
        if not allowed_file(image.filename):
            flash(request, "Only PNG, JPG, JPEG and WEBP images are allowed.", "danger")
            return render_template(request, "add_book.html")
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

@app.get("/books/edit/{id}")
def edit_book(id: int, request: Request, db: Session = Depends(get_db)):
    if not is_logged_in(request):
        return go_to_login(request)

    # Only find a book that belongs to the current user
    book = db.query(Book).filter_by(id=id, user_id=request.session["user_id"]).first()
    if not book:
        flash(request, "Book not found or you do not have permission to edit it.", "danger")
        return RedirectResponse("/profile", status_code=303)

    return render_template(request, "edit_book.html", book=book)



@app.post("/books/edit/{id}")
def edit_book_submit(
    id: int,
    request: Request,
    title: str = Form(""),
    author: str = Form(""),
    price: str = Form(""),
    category: str = Form(""),
    description: str = Form(""),
    image: UploadFile = File(None),
    db: Session = Depends(get_db)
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
        return render_template(request, "edit_book.html", book=book)

    try:
        price = float(price)
    except ValueError:
        flash(request, "Please enter a valid price.", "danger")
        return render_template(request, "edit_book.html", book=book)

    if image and image.filename:
        if not allowed_file(image.filename):
            flash(request, "Only PNG, JPG, JPEG and WEBP images are allowed.", "danger")
            return render_template(request, "edit_book.html", book=book)
        book.image = save_image(image)

    book.title = title
    book.author = author
    book.price = price
    book.category = category.strip()
    book.description = description.strip()
    db.commit()

    return RedirectResponse("/profile", status_code=303)


# ==================== DELETE BOOK ====================

@app.get("/books/delete/{id}")
def delete_book(id: int, request: Request, db: Session = Depends(get_db)):
    if not is_logged_in(request):
        return go_to_login(request, "Please login to delete a book.")

    # Only find a book that belongs to the current user
    book = db.query(Book).filter_by(id=id, user_id=request.session["user_id"]).first()
    if not book:
        flash(request, "Book not found or you do not have permission to delete it.", "danger")
        return RedirectResponse("/profile", status_code=303)

    return render_template(request, "delete_book.html", book=book)


@app.post("/books/delete/{id}")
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