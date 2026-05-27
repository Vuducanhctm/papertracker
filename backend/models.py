from pydantic import BaseModel, EmailStr
from typing import Optional, List
from datetime import datetime

# ===== AUTH =====
class UserRegister(BaseModel):
    email: EmailStr
    password: str
    full_name: Optional[str] = None

class UserLogin(BaseModel):
    email: EmailStr
    password: str

class UserOut(BaseModel):
    id: int
    email: str
    full_name: Optional[str]
    created_at: str

class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"

# ===== TOPICS =====
class TopicCreate(BaseModel):
    name: str
    keywords: str  # comma-separated, e.g. "machine learning, neural network"

class TopicUpdate(BaseModel):
    name: Optional[str] = None
    keywords: Optional[str] = None

class TopicOut(BaseModel):
    id: int
    user_id: int
    name: str
    keywords: str
    created_at: str

# ===== PAPERS =====
class PaperOut(BaseModel):
    id: int
    arxiv_id: str
    title: str
    authors: str
    abstract: Optional[str]
    summary: Optional[str]
    published_date: Optional[str]
    url: Optional[str]
    topic_id: Optional[int]
    is_favorite: bool = False
    created_at: str

class PaperSearch(BaseModel):
    keyword: str
    topic_id: Optional[int] = None

# ===== FAVORITES =====
class FavoriteToggle(BaseModel):
    paper_id: int

# ===== RESPONSE =====
class MessageResponse(BaseModel):
    message: str
    success: bool = True
