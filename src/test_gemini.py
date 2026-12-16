import os
from pathlib import Path

from dotenv import load_dotenv
from google import genai

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

api_key = os.getenv("GEMINI_API_KEY")
model = os.getenv("GEMINI_MODEL")

if not api_key or not model:
    raise SystemExit("Falta GEMINI_API_KEY o GEMINI_MODEL en el .env")

client = genai.Client(api_key=api_key)

print(f"Modelo configurado: {model}")

try:
    print("\nModelos de texto 'flash' disponibles para tu clave:")
    skip = ("image", "tts", "live", "audio", "transcribe", "robotics")
    for m in client.models.list():
        name = m.name.replace("models/", "")
        actions = getattr(m, "supported_actions", None) or []
        if "generateContent" in actions and "flash" in name \
                and not any(s in name for s in skip):
            print(f" - {name}")

    print("\nProbando una llamada...")
    response = client.models.generate_content(
        model=model,
        contents="Responde solo con la palabra: listo",
    )
    print(f"Respuesta: {response.text}")

except Exception as error:
    print(f"\nError ({type(error).__name__}): {error}")