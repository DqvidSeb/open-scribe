"""
The 15 academic criteria used by the analysis agent.

Each criterion defines what the agent must look for, how to score it (1-10),
and what status values are valid. These definitions are injected into the
agent's system prompt so the AI has full context for every evaluation.

Score scale (applies to all criteria):
    9-10  Excellent — fully present, well developed, meets top-tier standards
    7-8   Good — present and adequate, minor improvements possible
    5-6   Acceptable — present but clearly improvable, notable gaps
    3-4   Weak — partially present or poorly executed
    1-2   Critical — absent or so deficient it compromises the article
    N/A   Not applicable to this type of article
"""
from __future__ import annotations

from typing import TypedDict


class Criterion(TypedDict):
    number: int
    name: str
    description: str          # what the agent must evaluate
    what_to_look_for: str     # concrete signals in the text
    common_failures: str      # typical mistakes to flag
    weight: float             # contribution to overall_score (all weights sum to 1.0)


CRITERIA: list[Criterion] = [
    {
        "number": 1,
        "name": "Planteamiento del problema",
        "description": (
            "The article must clearly identify and describe the specific problem or gap "
            "that motivates the research. The problem must be concrete, bounded, and "
            "academically relevant — not a general topic but a precise deficiency, "
            "contradiction, or unanswered question in the field."
        ),
        "what_to_look_for": (
            "Explicit problem statement (usually in Introduction). "
            "Description of the gap or deficiency in current knowledge. "
            "Evidence that the problem is real (citations, data, observable facts). "
            "Boundaries of the problem (what it includes and excludes)."
        ),
        "common_failures": (
            "Confusing the topic with the problem ('This article studies X' is not a problem statement). "
            "Problem too broad or vague ('the lack of research on X'). "
            "No evidence that the problem exists. "
            "Problem stated only implicitly, never directly."
        ),
        "weight": 0.09,
    },
    {
        "number": 2,
        "name": "Justificación e impacto",
        "description": (
            "The article must argue WHY the problem deserves to be solved: its theoretical, "
            "practical, social, or economic significance. A strong justification makes the "
            "reader understand what would be lost if this research did not exist."
        ),
        "what_to_look_for": (
            "Explicit justification section or paragraphs. "
            "Arguments about relevance: scientific contribution, practical applications, "
            "social or economic impact. "
            "References to prior work that validates the importance of the problem."
        ),
        "common_failures": (
            "Justification limited to 'this topic is important' without evidence. "
            "No distinction between theoretical and practical relevance. "
            "Justification buried in or merged with problem statement. "
            "Circular reasoning ('it is important because it hasn't been studied')."
        ),
        "weight": 0.06,
    },
    {
        "number": 3,
        "name": "Objetivos de investigación",
        "description": (
            "The article must state a general objective and at least two specific objectives. "
            "Objectives must be SMART: Specific, Measurable, Achievable, Relevant, Time-bound. "
            "They define exactly what the research intends to achieve."
        ),
        "what_to_look_for": (
            "Explicit general objective (one). "
            "Specific objectives (minimum two, logically derived from the general). "
            "Objectives written with action verbs (analyze, determine, evaluate, compare, design). "
            "Direct correspondence between objectives and conclusions."
        ),
        "common_failures": (
            "Objectives written as activities ('conduct surveys') instead of outcomes. "
            "Only one objective, or objectives not differentiated from general to specific. "
            "Vague verbs ('study', 'examine' without measurable outcome). "
            "Conclusions that address objectives not stated in the article."
        ),
        "weight": 0.08,
    },
    {
        "number": 4,
        "name": "Hipótesis o pregunta de investigación",
        "description": (
            "Empirical research must state a testable hypothesis or a precise research question. "
            "The hypothesis must be falsifiable (can be proven wrong) and directly linked to the "
            "objectives and methodology."
        ),
        "what_to_look_for": (
            "Explicit hypothesis statement ('It is hypothesized that...', 'H1:', etc.) or "
            "a clearly formulated research question. "
            "Logical connection between hypothesis/question and the stated problem. "
            "For qualitative research: guiding questions are acceptable."
        ),
        "common_failures": (
            "No hypothesis or research question stated. "
            "Hypothesis stated as a fact ('X affects Y') rather than a testable proposition. "
            "Hypothesis not revisited in Discussion or Conclusions. "
            "Multiple hypotheses that contradict each other."
        ),
        "weight": 0.06,
    },
    {
        "number": 5,
        "name": "Estado del arte / Revisión de literatura",
        "description": (
            "The article must demonstrate mastery of prior work by synthesizing — not just listing — "
            "relevant studies. The literature review must identify trends, gaps, contradictions, "
            "and open questions that justify the current research."
        ),
        "what_to_look_for": (
            "Organized review covering key prior studies (ideally last 5-10 years for fast-moving fields). "
            "Synthesis: comparison, contrast, and grouping of related works. "
            "Identification of the gap that the current article fills. "
            "Adequate volume of references (typically 20+ for research articles). "
            "Both seminal works and recent publications cited."
        ),
        "common_failures": (
            "Annotated bibliography style (each paragraph = one citation, no synthesis). "
            "References older than 10 years dominating without justification. "
            "Gap not explicitly identified. "
            "No connection between reviewed works and the current study. "
            "Missing important authors or canonical works in the field."
        ),
        "weight": 0.09,
    },
    {
        "number": 6,
        "name": "Marco teórico / Conceptual",
        "description": (
            "The article must establish the theoretical and conceptual foundations it builds upon. "
            "This includes defining key concepts, choosing theoretical lenses, and explaining "
            "how the theory connects to the research problem and methodology."
        ),
        "what_to_look_for": (
            "Definition of core concepts used throughout the article. "
            "Identification of the theoretical framework (e.g., constructivism, systems theory, etc.). "
            "Explanation of how the theory informs the methodology and analysis. "
            "Consistency: concepts defined in the framework used consistently throughout."
        ),
        "common_failures": (
            "Framework is a dictionary-style list of definitions with no integration. "
            "Theory never mentioned again after the framework section. "
            "Key concepts used in Results never defined. "
            "Framework misaligned with methodology (e.g., positivist framework + purely interpretive methods)."
        ),
        "weight": 0.07,
    },
    {
        "number": 7,
        "name": "Análisis causal y variables",
        "description": (
            "The article must identify the cause-effect relationships, variables (independent, "
            "dependent, control/confounding), and their relationships. "
            "For quantitative research, an explicit causal model or conceptual diagram is ideal. "
            "For qualitative, causal mechanisms must be discussed."
        ),
        "what_to_look_for": (
            "Identification of independent and dependent variables. "
            "Causal logic explained: why does X cause Y? "
            "Causal diagram, Ishikawa, or conceptual model (for quantitative). "
            "Control variables or confounders acknowledged. "
            "Operationalization: how each variable is measured."
        ),
        "common_failures": (
            "Variables mentioned but never formally defined or operationalized. "
            "Correlation claimed as causation without justification. "
            "No acknowledgment of confounding variables. "
            "Causal model in diagram form but never explained in text."
        ),
        "weight": 0.07,
    },
    {
        "number": 8,
        "name": "Metodología",
        "description": (
            "The methodology must be described with sufficient detail for the study to be "
            "replicated by another researcher. It must be appropriate for the research objectives "
            "and the philosophical stance of the work."
        ),
        "what_to_look_for": (
            "Research paradigm or approach stated (quantitative / qualitative / mixed). "
            "Research design (experimental, survey, case study, ethnography, etc.). "
            "Population, sample, and sampling method described. "
            "Data collection instruments and procedures explained. "
            "Data analysis procedures (statistical tests, coding, thematic analysis, etc.). "
            "Ethical considerations mentioned if applicable."
        ),
        "common_failures": (
            "Methodology described as a list of steps without justifying design choices. "
            "Sample size not justified statistically or theoretically. "
            "Data collection instruments not described (what questions? what scale?). "
            "Analysis procedure so vague it's not replicable. "
            "Mismatch between stated approach (e.g., 'qualitative') and analysis performed."
        ),
        "weight": 0.10,
    },
    {
        "number": 9,
        "name": "Presentación de resultados",
        "description": (
            "Results must be presented clearly, objectively, and completely — separate from "
            "interpretation. Tables and figures must be self-explanatory. "
            "Every result must connect to an objective or hypothesis."
        ),
        "what_to_look_for": (
            "Results organized to answer each research objective/hypothesis. "
            "Tables and figures properly titled, labeled, and numbered. "
            "Statistical results include effect sizes and confidence intervals (not just p-values). "
            "No interpretation mixed into Results section. "
            "Negative or null results reported honestly."
        ),
        "common_failures": (
            "Results and discussion merged without distinction. "
            "Tables duplicating what's in the text (redundancy). "
            "Missing confidence intervals or effect sizes in quantitative studies. "
            "Results not organized around the stated objectives. "
            "Selective reporting (only significant results shown)."
        ),
        "weight": 0.08,
    },
    {
        "number": 10,
        "name": "Discusión e interpretación",
        "description": (
            "The discussion must interpret results in the context of prior literature, "
            "explain unexpected findings, acknowledge limitations, and articulate "
            "the theoretical and practical implications of the work."
        ),
        "what_to_look_for": (
            "Explicit comparison of results with prior studies. "
            "Explanation of why results confirm, extend, or contradict prior work. "
            "Honest acknowledgment of limitations (sample, method, scope). "
            "Theoretical implications: what does this add to the field? "
            "Practical implications: who should act on this and how?"
        ),
        "common_failures": (
            "Discussion is a restatement of results without interpretation. "
            "No comparison with prior literature. "
            "Limitations not mentioned or minimized. "
            "Implications stated as vague recommendations with no specificity. "
            "Discussion introduces new data not shown in Results."
        ),
        "weight": 0.09,
    },
    {
        "number": 11,
        "name": "Conclusiones",
        "description": (
            "Conclusions must directly answer each stated objective and the research question "
            "or hypothesis. They must be derived from results — not opinions. "
            "Future research directions should be suggested."
        ),
        "what_to_look_for": (
            "Each specific objective addressed in conclusions. "
            "Hypothesis confirmed, refuted, or partially supported with evidence. "
            "No new claims not supported by Results or Discussion. "
            "Future research lines suggested. "
            "Contribution of the article to the field stated explicitly."
        ),
        "common_failures": (
            "Conclusions repeat discussion without synthesizing. "
            "Objectives stated in Introduction never addressed in Conclusions. "
            "Conclusions make claims beyond what results support (overgeneralization). "
            "No future research suggestions. "
            "Article's contribution to the field never stated."
        ),
        "weight": 0.08,
    },
    {
        "number": 12,
        "name": "Coherencia global del artículo",
        "description": (
            "The article must form a coherent whole: problem → objectives → methodology → "
            "results → conclusions must be a logical, traceable chain. "
            "Each section must fulfill its role and connect to the rest."
        ),
        "what_to_look_for": (
            "The problem addressed in Conclusions is the same stated in Introduction. "
            "Methodology directly serves the stated objectives. "
            "Results answer the objectives. "
            "Conclusions derived from Results + Discussion, not from the Introduction alone. "
            "Consistent terminology throughout (no concept renamed mid-article)."
        ),
        "common_failures": (
            "Methodology studies something different from what the objectives stated. "
            "Conclusions address a different problem than the one in the Introduction. "
            "Key terms change meaning across sections. "
            "Gaps in the chain: objectives exist but no corresponding results."
        ),
        "weight": 0.07,
    },
    {
        "number": 13,
        "name": "Abstract / Resumen",
        "description": (
            "The abstract must be a complete, self-contained summary: problem, objective, "
            "method, key results, and main conclusion — in 150-300 words. "
            "A reader should understand the full contribution without reading the article."
        ),
        "what_to_look_for": (
            "Problem or motivation stated. "
            "Objective or research question stated. "
            "Method briefly described. "
            "Key results (with numbers/specifics if quantitative). "
            "Main conclusion or contribution stated. "
            "Word count approximately 150-300 words. "
            "No citations in abstract."
        ),
        "common_failures": (
            "Abstract missing one or more of the five components above. "
            "Abstract too long (>300 words) or too short (<100 words). "
            "Abstract includes citations. "
            "Results stated vaguely ('results were positive') without specifics. "
            "Abstract inconsistent with the actual content of the article."
        ),
        "weight": 0.06,
    },
    {
        "number": 14,
        "name": "Calidad de escritura académica",
        "description": (
            "The article must be written in clear, precise, objective academic language. "
            "It must avoid colloquialisms, emotional language, first-person subjectivity, "
            "redundancy, and ambiguous claims."
        ),
        "what_to_look_for": (
            "Formal, precise vocabulary appropriate to the discipline. "
            "Objective voice (passive or third-person where appropriate). "
            "Coherent paragraph structure: topic sentence + development + transition. "
            "Absence of colloquialisms, informal expressions, or hedging language. "
            "Sentences clear and not excessively long or complex."
        ),
        "common_failures": (
            "Excessive use of first-person opinion ('I believe', 'In my view'). "
            "Vague hedging ('it seems like', 'more or less'). "
            "Redundant sentences that repeat what was just said. "
            "Colloquialisms or informal language. "
            "Paragraphs lacking a clear topic sentence."
        ),
        "weight": 0.07,
    },
    {
        "number": 15,
        "name": "Referencias y citas",
        "description": (
            "All citations in text must appear in references and vice versa. "
            "The citation style must be consistent throughout. "
            "References must be sufficient in number, academically credible, and well integrated."
        ),
        "what_to_look_for": (
            "Consistent citation format (APA, IEEE, Vancouver, etc.) throughout. "
            "Every in-text citation has a corresponding reference entry. "
            "Adequate volume (typically 20+ for research articles). "
            "Mix of recent (last 5 years) and seminal works. "
            "References from credible sources (peer-reviewed journals, not blogs or Wikipedia). "
            "Citations integrated into the text (not just appended at end of paragraphs)."
        ),
        "common_failures": (
            "Mixed citation styles (APA and IEEE in the same document). "
            "Citations in text without a reference entry (ghost citations). "
            "References listed but never cited in text. "
            "Over-reliance on grey literature (websites, reports, non-peer-reviewed sources). "
            "Excessive self-citation by the authors."
        ),
        "weight": 0.03,
    },
]

# Quick lookup by criterion number
CRITERIA_BY_NUMBER: dict[int, Criterion] = {c["number"]: c for c in CRITERIA}

# Validate weights sum to 1.0
_total_weight = sum(c["weight"] for c in CRITERIA)
assert abs(_total_weight - 1.0) < 1e-9, f"Criterion weights must sum to 1.0, got {_total_weight}"

VALID_STATUSES = frozenset({"present", "absent", "needs_improvement", "not_applicable"})
