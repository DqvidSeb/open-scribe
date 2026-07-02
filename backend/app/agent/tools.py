"""
Tool definitions passed to the AI on every loop iteration.

These are in OpenAI tool format. The AnthropicProvider adapter converts them
automatically when needed.
"""
from __future__ import annotations

ANALYSIS_TOOLS: list[dict] = [
    {
        "type": "function",
        "function": {
            "name": "get_pending_criteria",
            "description": (
                "Returns the list of criterion numbers that have NOT been evaluated yet. "
                "Call this at the start and after each mark_criterion() to know what's left. "
                "When this returns an empty list, call complete_analysis()."
            ),
            "parameters": {"type": "object", "properties": {}, "required": []},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_article_section",
            "description": (
                "Retrieves a specific section of the article by its Markdown heading keyword, "
                "or the full article if no keyword is provided. "
                "Use this to focus on the relevant part before evaluating a criterion."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "section_keyword": {
                        "type": "string",
                        "description": (
                            "Keyword to search for in Markdown headings (e.g., 'abstract', "
                            "'introduction', 'methodology', 'results', 'discussion', 'conclusion', "
                            "'references'). Case-insensitive. Leave empty to retrieve the full article."
                        ),
                    }
                },
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "mark_criterion",
            "description": (
                "Persists the evaluation result for one criterion to the database. "
                "MUST be called for every criterion before calling complete_analysis(). "
                "Call this immediately after evaluating each criterion — do not batch."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "criterion_number": {
                        "type": "integer",
                        "description": "Criterion number (1-15).",
                    },
                    "status": {
                        "type": "string",
                        "enum": ["present", "absent", "needs_improvement", "not_applicable"],
                        "description": (
                            "present: criterion fully met. "
                            "absent: criterion completely missing. "
                            "needs_improvement: criterion present but with significant gaps. "
                            "not_applicable: criterion does not apply to this type of article."
                        ),
                    },
                    "score": {
                        "type": "number",
                        "minimum": 1.0,
                        "maximum": 10.0,
                        "description": (
                            "Numeric score 1.0-10.0. "
                            "Omit or set to null only if status is 'not_applicable'."
                        ),
                    },
                    "findings": {
                        "type": "string",
                        "description": (
                            "Detailed explanation of what you found. Be specific. "
                            "Reference exact parts of the article. Minimum 3 sentences."
                        ),
                    },
                    "evidence_quote": {
                        "type": "string",
                        "description": (
                            "Exact verbatim quote from the article that best supports your finding. "
                            "Required unless status is 'absent' or 'not_applicable'."
                        ),
                    },
                    "suggestions": {
                        "type": "string",
                        "description": (
                            "Concrete, actionable recommendations for improvement. "
                            "Required if status is 'absent' or 'needs_improvement'. "
                            "Be specific about what to add, remove, or change."
                        ),
                    },
                },
                "required": ["criterion_number", "status", "findings"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "propose_change",
            "description": (
                "Proposes a specific, surgical text change to the article. "
                "The original_text must be an EXACT verbatim fragment from the article "
                "that can be found and replaced. "
                "Call this for each concrete improvement you want to suggest — "
                "can be called multiple times per criterion."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "criterion_number": {
                        "type": "integer",
                        "description": "Which criterion (1-15) this change addresses.",
                    },
                    "original_text": {
                        "type": "string",
                        "description": (
                            "The EXACT text from the article to be replaced. "
                            "Must be verbatim — copy-paste from the article. "
                            "Keep it as short as possible while being unique in the document."
                        ),
                    },
                    "replacement_text": {
                        "type": "string",
                        "description": "The improved version of the text.",
                    },
                    "rationale": {
                        "type": "string",
                        "description": "Why this specific change improves the article academically.",
                    },
                    "change_type": {
                        "type": "string",
                        "enum": ["rewrite", "add", "remove", "restructure"],
                        "description": (
                            "rewrite: replacing existing text with better version. "
                            "add: inserting new content (use empty string for original_text). "
                            "remove: deleting content (use empty string for replacement_text). "
                            "restructure: reorganizing existing content."
                        ),
                    },
                },
                "required": [
                    "criterion_number",
                    "original_text",
                    "replacement_text",
                    "rationale",
                    "change_type",
                ],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "complete_analysis",
            "description": (
                "Finalizes the analysis. Call ONLY when all 15 criteria have been marked "
                "(get_pending_criteria() returns empty list). "
                "Computes the weighted overall score and stores the final summary."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "summary": {
                        "type": "string",
                        "description": (
                            "A comprehensive editorial summary of the article (300-500 words). "
                            "Cover: overall quality, main strengths, critical weaknesses, "
                            "and the most important actions the author must take before resubmission. "
                            "Write in the same language as the article."
                        ),
                    }
                },
                "required": ["summary"],
            },
        },
    },
]


# Tools exposed during a focused per-group evaluation. The orchestrator
# controls progress and finalization, so the group agent only needs to read
# sections, mark its criteria, and propose changes.
_GROUP_TOOL_NAMES = frozenset({"get_article_section", "mark_criterion", "propose_change"})

GROUP_TOOLS: list[dict] = [
    t for t in ANALYSIS_TOOLS if t["function"]["name"] in _GROUP_TOOL_NAMES
]
