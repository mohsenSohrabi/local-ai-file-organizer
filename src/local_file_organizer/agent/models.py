from enum import Enum
from pydantic import BaseModel, Field

class FileCategory(str, Enum):
    DOCUMENTS = "documents"
    IMAGES = "images"
    VIDEOS = "videos"
    AUDIO = "audio"
    ARCHIVES = "archives"
    CODE = "code"
    SPREADSHEETS = "spreadsheets"
    PRESENTATIONS = "presentations"
    OTHER = "other"

class FileClassification(BaseModel):
    category: FileCategory

    subcategory: str = Field(
        description=" A more specific category, such as finance, work, or personel.",
        min_length=1,
        max_length=50
    )

    confidence: float = Field(
        ge=0.0,
        le=1.0,
        description="Confidence in the classification, from 0 to 1"
    )

    reason: str = Field(
        min_length=1,
        max_length=300,
        description="Brief explanation based only on available metadata"
    )