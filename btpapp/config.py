from pydantic import BaseModel
import os
from dotenv import load_dotenv, find_dotenv
from langchain_openai import ChatOpenAI

# 1) Load the .env next to your project AND allow override of any existing env var
load_dotenv(find_dotenv(filename=".env", usecwd=True), override=True)

class Settings(BaseModel):
    api_key: str | None = os.getenv("OPENAI_API_KEY")
    openai_model: str = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
    temperature: float = float(os.getenv("OPENAI_TEMPERATURE", "0.2"))

settings = Settings()

