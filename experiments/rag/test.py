from fastapi import FastAPI, File, UploadFile, Form, BackgroundTasks
from pydantic import BaseModel

class Item(BaseModel):
    name: str
    description: str = None
    price: float
    tax: float = None


app = FastAPI()


@app.get("/")
def read_root():
    return {"message": "Hello, World!"}

@app.get("/items/{item_id}")
def read_item(item_id: int):
    # Because we typed item_id as an 'int', FastAPI will automatically 
    # validate that the URL contains a number. 
    # If a user goes to /items/foo, FastAPI throws a helpful error automatically.
    return {"item_id": item_id, "status": "Found"}
@app.get("/search/")
def search_items(skip: int = 0, limit: int = 10):
    return {"skip": skip, "limit": limit, "results": ["item1", "item2"]}

@app.post("/items/")
def create_item(item: Item):
    return {"name": item.name, "price": item.price}



@app.post("/login")
def login(username: str = Form(...), password: str = Form(...)):
    return {"username": username, "password": password}

@app.post("/uploadfile/")
async def update_file(file: UploadFile = File(...)):
    return{"filename": file.filename}