from dataclasses import dataclass, field
from typing import List


@dataclass
class Analysis:
    company_name: str
    year: str
    overview: str
    strengths: List[str]
    risks: List[str]
    red_flags: List[str]
    credibility_score: int          # 1–10 inclusive
    credibility_reason: str
    created_at: str                 # ISO 8601
