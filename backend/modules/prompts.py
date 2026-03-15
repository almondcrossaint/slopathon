"""
Prompt templates for financial annual report analysis.
The output schema is designed to match the frontend AnalysisDashboard component.
"""

ANALYSIS_PROMPT_TEMPLATE = """You are a senior financial analyst. Analyze the following excerpt from a company's annual report and return a structured JSON response.

ANNUAL REPORT TEXT:
{text}

Return ONLY a valid JSON object (no markdown, no explanation) with this exact structure:

{{
  "company": "<company name>",
  "year": "<fiscal year, e.g. FY 2024>",
  "sentiment": "<one of: bullish, bearish, neutral>",
  "sentimentSummary": "<2-3 sentence plain-English summary of overall sentiment>",
  "stats": [
    {{"label": "<metric name>", "value": "<formatted value>", "delta": "<YoY change or note>", "dir": "<up or down>"}}
  ],
  "overview": "<3-5 sentence company overview based on the report>",
  "strengths": [
    "<specific strength with supporting evidence from the report>"
  ],
  "risks": [
    "<specific risk factor mentioned or implied in the report>"
  ],
  "redFlags": [
    "<vague claim, buzzword overuse, or unsubstantiated assertion found in the text>"
  ],
  "bsScore": <integer 0-100 representing how much spin/vague language is present>,
  "bsLabel": "<short label like 'Low Spin', 'Moderate Spin', or 'High Spin'>",
  "sections": [
    {{"heading": "<section name>", "summary": "<2-3 sentence summary of that section>"}}
  ],
  "consistency": [
    {{
      "claim": "<a specific management claim from the report>",
      "verdict": "<one of: match, mismatch, unclear>",
      "label": "<short label: 'Verified ✓', 'Mismatch', or 'Unclear'>"
    }}
  ]
}}

Guidelines:
- Extract at least 3 strengths, 3 risks, and 2 red flags.
- Include 3-5 key financial stats if numbers are present; otherwise use qualitative placeholders.
- For consistency check, pick 3 management claims and verify them against data in the text.
- bsScore: 0-30 = Low Spin, 31-60 = Moderate Spin, 61-100 = High Spin.
- Be specific — cite actual numbers, percentages, or named initiatives from the text.
"""


def build_analysis_prompt(text: str) -> str:
    return ANALYSIS_PROMPT_TEMPLATE.format(text=text)
