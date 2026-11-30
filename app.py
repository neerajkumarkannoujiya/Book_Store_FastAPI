from pathlib import Path
import asyncio
import time
from fastapi import Depends, FastAPI, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy import Column, Float, Integer, String, create_engine
from sqlalchemy.orm import Session, declarative_base, sessionmaker

BASE_DIR = Path(__file__).resolve().parent

app = FastAPI()

# ---------- Database ----------
engine = create_engine("sqlite:///app.db", connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(bind=engine)
Base = declarative_base()


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True)
    name = Column(String(100), nullable=False)
    email = Column(String(120), nullable=False, unique=True)
    age = Column(Integer, nullable=False)


class Book(Base):
    __tablename__ = "books"

    id = Column(Integer, primary_key=True)
    title = Column(String(150), nullable=False)
    category = Column(String(50), nullable=False)
    author = Column(String(100), nullable=False)
    price = Column(Float, nullable=False)


Base.metadata.create_all(bind=engine)


# Add the starter books once, if the table is empty
db = SessionLocal()
if db.query(Book).count() == 0:
    db.add_all([
        Book(title="The Quiet Garden", category="Fiction", author="Elena Rivers", price=18.00),
        Book(title="Small Hours", category="Essays", author="James Avery", price=14.50),
        Book(title="Beyond the Map", category="Adventure", author="Mira Lane", price=21.00),
    ])
    db.commit()
db.close()


templates = Jinja2Templates(directory=BASE_DIR / "templates")


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


# ---------- Home page ----------
@app.get("/", response_class=HTMLResponse)
async def home(request: Request, db: Session = Depends(get_db)):
    await asyncio.sleep(4)
    books = db.query(Book).order_by(Book.id).all()
    return templates.TemplateResponse(
        request=request, name="index.html", context={"books": books}
    )


# ---------- Users ----------
@app.post("/add-user")
def add_user(name: str, email: str, age: int, db: Session = Depends(get_db)):
    user = User(name=name, email=email, age=age)
    db.add(user)
    db.commit()
    db.refresh(user)
    return {"message": "User added", "data": user}


@app.get("/get-user/{id}")
def get_user(id: int, db: Session = Depends(get_db)):
    user = db.get(User, id)
    if not user:
        return {"message": "User not found"}
    return {"data": user}


@app.put("/update-user/{id}")
def update_user(id: int, name: str, email: str, age: int, db: Session = Depends(get_db)):
    user = db.get(User, id)
    if not user:
        return {"message": "User not found"}
    user.name = name
    user.email = email
    user.age = age
    db.commit()
    db.refresh(user)
    return {"message": "User updated", "data": user}


@app.delete("/delete-user/{id}")
def delete_user(id: int, db: Session = Depends(get_db)):
    user = db.get(User, id)
    if not user:
        return {"message": "User not found"}
    db.delete(user)
    db.commit()
    return {"message": "User deleted"}


# ---------- Books ----------
@app.post("/add-book")
def add_book(title: str, category: str, author: str, price: float, db: Session = Depends(get_db)):
    book = Book(title=title, category=category, author=author, price=price)
    db.add(book)
    db.commit()
    db.refresh(book)
    return {"message": "Book added", "data": book}


@app.get("/get-books")
def get_books(db: Session = Depends(get_db)):
    books = db.query(Book).all()
    return {"total": len(books), "data": books}


@app.get("/get-book/{id}")
def get_book(id: int, db: Session = Depends(get_db)):
    book = db.get(Book, id)
    if not book:
        return {"message": "Book not found"}
    return {"data": book}


@app.put("/update-book/{id}")
def update_book(id: int, title: str, category: str, author: str, price: float, db: Session = Depends(get_db)):
    book = db.get(Book, id)
    if not book:
        return {"message": "Book not found"}
    book.title = title
    book.category = category
    book.author = author
    book.price = price
    db.commit()
    db.refresh(book)
    return {"message": "Book updated", "data": book}


@app.delete("/delete-book/{id}")
def delete_book(id: int, db: Session = Depends(get_db)):
    book = db.get(Book, id)
    if not book:
        return {"message": "Book not found"}
    db.delete(book)
    db.commit()
    return {"message": "Book deleted"}