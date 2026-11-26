import logging
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from robot_assistant.rag.routes import upload
from pydantic import BaseModel

class Question(BaseModel):
    query: str
# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')

app = FastAPI(
    title="Robot Assistant d'Étude API",
    description="Backend AI server for the Raspberry Pi 4 smart study robot",
    version="1.0.0"
)

# Enable CORS for the React dashboard
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register routes
app.include_router(upload.router)

@app.get("/")
def read_root():
    return {"message": "Study Robot AI Backend is running"}
@app.post("/ask")
def ask_question(question: Question):
    from robot_assistant.rag.rag import run_rag_pipeline
    result = run_rag_pipeline(question.query)
    return {"answer": result}



if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8001)

