from sqlalchemy import create_engine, Column, Integer, String
from sqlalchemy.orm import sessionmaker, declarative_base, Session
from fastapi import FastAPI, Depends, HTTPException
import asyncio

app = FastAPI()

DATABASE_URL = "sqlite:///test.db"

engine = create_engine(
    DATABASE_URL,
    connect_args={"check_same_thread":False}
)

sessionLocal = sessionmaker(bind=engine)

Base = declarative_base()

class Book(Base):
    __tablename__ = "books"
    
    id = Column(Integer, primary_key=True, index=True)
    title = Column(String)
    price = Column(Integer)
    description = Column(String)



Base.metadata.create_all(bind=engine)

def get_db():
    db = sessionLocal()
    try:
        yield db
    finally:
        db.close()
        
        
@app.get("/")
def home(db: Session = Depends(get_db)):
    return{
        "message":"DB Connected Fine"
    }
    
    
#Create a new book
@app.post("/add-book")
def add_book(title:str, price:int, description:str, db: Session = Depends(get_db)):
    book = Book(title=title, price=price, description=description)
    db.add(book)
    db.commit()
    db.refresh(book)
    return{
        "message":"Book Added",
        "data":book
    }
    
    
    
# Read All Book
@app.get("/get-books")
async def get_books(db: Session = Depends(get_db)):
    await asyncio.sleep(3)
    books = db.query(Book).all()
    
    return {
        "Total": len(books),
        "data": books
    }
    
    
#Read Book by id
@app.get("/get-book/{id}")
def get_books(id:int, db: Session = Depends(get_db)):
    # books = db.query(Book).all()
    # for book in books:
    #     if book.id == id:
    #         return book
    
    book = db.query(Book).filter(Book.id == id).first()
    if not book:
        raise HTTPException(
            status_code=404,
            detail="The Book not Found"
        )  
    return book  
    
    
#Update Book 
@app.put("/update-book/{id}")
def update_book(id:int, title:str, price:int, description:str, db: Session = Depends(get_db)):
    book = db.query(Book).filter(Book.id==id).first()
    
    if not book:
        raise HTTPException(
            status_code=404,
            detail="The Book not Found"
        )
    
    book.title = title
    book.price = price
    book.description = description
    
    db.commit()
    db.refresh(book)
        
    return book



#Delete Book
@app.delete("/delete-book/{id}")
def delete_book(id:int, db: Session = Depends(get_db)):
    book = db.query(Book).filter(Book.id == id).first()
    
    if not book:
        raise HTTPException(
            status_code=404,
            detail= "The Book Not Available"
        )
    
    db.delete(book)
    db.commit()
    
    return {
        "message":"The deleted Book is",
        "book": book
    }
    