"""
Criteria are evaluated in section-scoped GROUPS rather than in one giant
conversation. Each group bundles the criteria that depend on the same part
of the article, so the agent only needs that part in context.

This keeps every AI call small and bounded, which is what lets the system
handle long (30+ page) articles without blowing the context window.
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class AnalysisGroup:
    key: str                       # stable identifier for logging
    label: str                     # human-readable name
    criteria: tuple[int, ...]      # criterion numbers evaluated in this group
    # Heading keywords (EN + ES, matched case-insensitively) used to pull the
    # relevant sections. Empty for transversal groups.
    keywords: tuple[str, ...] = ()
    transversal: bool = False      # True => needs a whole-article outline, not one section


# Order matters: groups run sequentially, front-matter first.
ANALYSIS_GROUPS: tuple[AnalysisGroup, ...] = (
    AnalysisGroup(
        key="abstract",
        label="Abstract / Resumen",
        criteria=(13,),
        keywords=("abstract", "resumen", "summary"),
    ),
    AnalysisGroup(
        key="introduction",
        label="Problem, justification, objectives, hypothesis & literature",
        criteria=(1, 2, 3, 4, 5),
        keywords=(
            "introduction", "introducción", "background", "antecedentes",
            "problema", "problem", "justif", "objetiv", "objective",
            "hypothes", "hipótesis", "hipotesis", "pregunta",
            "literature", "estado del arte", "related work", "revisión",
            "revision", "state of the art",
        ),
    ),
    AnalysisGroup(
        key="framework",
        label="Theoretical framework & causal analysis",
        criteria=(6, 7),
        keywords=(
            "marco teórico", "marco teorico", "theoretical", "framework",
            "marco conceptual", "conceptual", "variables", "teoría", "theory",
        ),
    ),
    AnalysisGroup(
        key="methodology",
        label="Methodology",
        criteria=(8,),
        keywords=(
            "method", "método", "metodo", "metodología", "metodologia",
            "materials", "materiales", "procedure", "procedimiento",
            "design", "diseño", "muestra", "sample",
        ),
    ),
    AnalysisGroup(
        key="results",
        label="Results",
        criteria=(9,),
        keywords=(
            "result", "resultado", "findings", "hallazgos", "análisis",
            "analisis", "analysis",
        ),
    ),
    AnalysisGroup(
        key="discussion",
        label="Discussion & conclusions",
        criteria=(10, 11),
        keywords=(
            "discussion", "discusión", "discusion", "conclusion",
            "conclusión", "conclusiones", "conclusions", "implications",
            "implicaciones", "limitations", "limitaciones",
        ),
    ),
    AnalysisGroup(
        key="references",
        label="References & citations",
        criteria=(15,),
        keywords=(
            "reference", "referencia", "bibliography", "bibliografía",
            "bibliografia", "works cited", "citas", "citations",
        ),
    ),
    AnalysisGroup(
        key="transversal",
        label="Global coherence & academic writing quality",
        criteria=(12, 14),
        transversal=True,
    ),
)
