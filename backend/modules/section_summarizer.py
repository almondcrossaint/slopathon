import vertexai
from vertexai.generative_models import GenerativeModel

SECTION_PROMPT = (
    "Summarize this section in 4 lines. "
    "Extract explicit risks, opportunities, and financial numbers.\n\n{content}"
)

MODEL_NAME = "gemini-1.5-flash"


def _invoke(project: str, location: str, prompt: str) -> str:
    """Call Vertex AI Gemini and return the response text."""
    vertexai.init(project=project, location=location)
    model = GenerativeModel(MODEL_NAME)
    response = model.generate_content(prompt)
    return response.text


def summarize_section(chunk: dict, project: str, location: str = "us-central1") -> dict:
    """
    Call Vertex AI with SECTION_PROMPT for a single chunk.
    Retries once on failure. Returns { "heading": str, "summary": str } or marks unavailable.
    """
    prompt = SECTION_PROMPT.format(content=chunk["content"])
    heading = chunk["heading"]

    for attempt in range(2):
        try:
            summary = _invoke(project, location, prompt)
            return {"heading": heading, "summary": summary}
        except Exception:
            if attempt == 1:
                return {"heading": heading, "summary": "[Section unavailable]"}
