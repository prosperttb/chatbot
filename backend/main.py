from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import List, Optional
from dotenv import load_dotenv
import httpx
import os

# Load environment variables from .env file
load_dotenv()

app = FastAPI(title="Grok Chatbot API")

# CORS middleware to allow frontend requests
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Pydantic models for request/response
class Message(BaseModel):
    role: str
    content: str

class ChatRequest(BaseModel):
    messages: List[Message]
    model: Optional[str] = "grok-beta"
    temperature: Optional[float] = 0.7
    max_tokens: Optional[int] = 1000

class ChatResponse(BaseModel):
    response: str
    usage: Optional[dict] = None

# Load API key from .env file
GROQ_API_KEY = os.getenv("GROQ_API_KEY")
GROQ_API_URL = "https://api.groq.com/openai/v1/chat/completions"

@app.get("/")
async def root():
    return {
        "message": "Grok Chatbot API is running!",
        "status": "active",
        "api_key_loaded": bool(GROQ_API_KEY)
    }

@app.get("/health")
async def health_check():
    return {
        "status": "healthy",
        "service": "grok-chatbot-api",
        "api_key_configured": bool(GROQ_API_KEY)
    }

@app.post("/chat", response_model=ChatResponse)
async def chat(request: ChatRequest):
    """
    Send messages to Grok API and get a response
    """
    if not GROQ_API_KEY:
        raise HTTPException(
            status_code=500,
            detail="API key not configured. Add GROQ_API_KEY to your .env file."
        )
    
    # Prepare the request payload for Groq API
    payload = {
        "messages": [{"role": msg.role, "content": msg.content} for msg in request.messages],
        "model": "llama-3.3-70b-versatile",
        "temperature": request.temperature,
        "max_tokens": request.max_tokens,
        "stream": False
    }
    
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {GROQ_API_KEY}"
    }
    
    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(
                GROQ_API_URL,
                json=payload,
                headers=headers
            )
            
            if response.status_code != 200:
                error_detail = response.text
                print(f"Groq API Error: {response.status_code} - {error_detail}")
                raise HTTPException(
                    status_code=response.status_code,
                    detail=f"Groq API error: {error_detail}"
                )
            
            data = response.json()
            
            # Extract the assistant's response
            assistant_message = data["choices"][0]["message"]["content"]
            usage_info = data.get("usage", {})
            
            return ChatResponse(
                response=assistant_message,
                usage=usage_info
            )
    
    except httpx.TimeoutException:
        print("Timeout connecting to Groq API")
        raise HTTPException(
            status_code=504,
            detail="Request to Groq API timed out"
        )
    except httpx.RequestError as e:
        print(f"Request error: {str(e)}")
        raise HTTPException(
            status_code=500,
            detail=f"Error connecting to Groq API: {str(e)}"
        )
    except KeyError as e:
        print(f"Unexpected response format: {str(e)}")
        raise HTTPException(
            status_code=500,
            detail="Unexpected response format from Groq API"
        )
    except Exception as e:
        print(f"Unexpected error: {str(e)}")
        raise HTTPException(
            status_code=500,
            detail=f"Unexpected error: {str(e)}"
        )

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)