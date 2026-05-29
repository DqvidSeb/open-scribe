"""Orchestrates the analysis workflow: enqueue, retrieve, compare, apply changes, export."""
from __future__ import annotations

import logging
import re
import tempfile
import uuid
from pathlib import Path
from typing import Literal

from arq import ArqRedis
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.ai_catalog import requires_tool_calling
from app.core.exceptions import ConflictError, NotFoundError, UnprocessableError
from app.repositories.analysis_repository import AnalysisRepository
from app.repositories.article_repository import ArticleRepository
from app.repositories.processing_job_repository import ProcessingJobRepository
from app.schemas.analysis import (
    AnalysisJobDetail,
    AnalysisJobRead,
    ApplyChangesResponse,
    CompareResponse,
    CriterionCompare,
    ProposedChangeRead,
)

logger = logging.getLogger(__name__)


class AnalysisService:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session
        self._analysis_repo = AnalysisRepository(session)
        self._article_repo = ArticleRepository(session)
        self._job_repo = ProcessingJobRepository(session)

    # ── Enqueue ───────────────────────────────────────────────────────────────

    async def enqueue_analysis(
        self,
        article_id: uuid.UUID,
        arq: ArqRedis,
        rewrite_mode: str = "moderate",
    ) -> AnalysisJobRead:
        """
        Validate the article is ready, create a ProcessingJob + AnalysisJob,
        and enqueue the ARQ analysis task.
        """
        from app.services.ai_key_service import AIKeyService

        article = await self._article_repo.get_by_id(article_id)
        if not article:
            raise NotFoundError(f"Article {article_id} not found")
        if not article.markdown_content:
            raise UnprocessableError(
                "Article has no Markdown content. Run /convert first."
            )
        if article.status not in ("converted", "analyzed"):
            raise UnprocessableError(
                f"Article status is '{article.status}'. Must be 'converted' to analyze."
            )

        # Guard: reject if a job is already pending/running for this article
        active_job = await self._analysis_repo.get_active_job_for_article(article_id)
        if active_job:
            raise ConflictError(
                f"An analysis job is already {active_job.status} for this article "
                f"(job_id={active_job.id}). Wait for it to finish or check its status."
            )

        # Resolve active AI key + model
        ai_service = AIKeyService(self._session)
        client_config = await ai_service.get_active_client_config()

        # Guard: model must support tool calling (agent loop depends on it)
        try:
            requires_tool_calling(client_config["provider"], client_config["model_id"])
        except ValueError as exc:
            raise UnprocessableError(str(exc)) from exc

        # Create ProcessingJob (for queue tracking)
        proc_job = await self._job_repo.create(
            article_id=article_id, job_type="analysis"
        )

        # Create AnalysisJob (for detailed agent state)
        analysis_job = await self._analysis_repo.create_job(
            processing_job_id=proc_job.id,
            article_id=article_id,
            provider=client_config["provider"],
            model_id=client_config["model_id"],
            rewrite_mode=rewrite_mode,
        )
        await self._session.commit()

        # Enqueue ARQ task
        await arq.enqueue_job(
            "run_analysis",
            analysis_job_id=str(analysis_job.id),
            processing_job_id=str(proc_job.id),
            article_id=str(article_id),
        )
        logger.info(
            "Enqueued analysis job %s for article %s (provider=%s, model=%s, mode=%s)",
            analysis_job.id,
            article_id,
            client_config["provider"],
            client_config["model_id"],
            rewrite_mode,
        )

        return AnalysisJobRead.model_validate(analysis_job)

    # ── Read ──────────────────────────────────────────────────────────────────

    async def get_analysis_job(self, analysis_job_id: uuid.UUID) -> AnalysisJobDetail:
        job = await self._analysis_repo.get_job_by_id(analysis_job_id)
        if not job:
            raise NotFoundError(f"Analysis job {analysis_job_id} not found")
        return AnalysisJobDetail.model_validate(job)

    async def list_analysis_jobs(self, article_id: uuid.UUID) -> list[AnalysisJobRead]:
        jobs = await self._analysis_repo.list_jobs_by_article(article_id)
        return [AnalysisJobRead.model_validate(j) for j in jobs]

    async def list_proposed_changes(
        self, analysis_job_id: uuid.UUID
    ) -> list[ProposedChangeRead]:
        job = await self._analysis_repo.get_job_by_id(analysis_job_id)
        if not job:
            raise NotFoundError(f"Analysis job {analysis_job_id} not found")
        changes = await self._analysis_repo.get_proposed_changes(analysis_job_id)
        return [ProposedChangeRead.model_validate(c) for c in changes]

    # ── Apply changes ─────────────────────────────────────────────────────────

    async def apply_changes(
        self,
        analysis_job_id: uuid.UUID,
        change_ids: list[uuid.UUID],
    ) -> ApplyChangesResponse:
        """
        Apply selected proposed changes to the article's Markdown content.

        If change_ids is empty, applies all pending (not yet applied) changes.
        Returns the updated Markdown plus applied/skipped counts.
        """
        job = await self._analysis_repo.get_job_by_id(analysis_job_id)
        if not job:
            raise NotFoundError(f"Analysis job {analysis_job_id} not found")
        if job.status != "completed":
            raise UnprocessableError("Can only apply changes from a completed analysis.")

        article = await self._article_repo.get_by_id(job.article_id)
        if not article or not article.markdown_content:
            raise NotFoundError("Article or its Markdown content not found.")

        # Determine which changes to apply
        all_changes = await self._analysis_repo.get_proposed_changes(analysis_job_id)
        if change_ids:
            id_set = set(change_ids)
            changes_to_apply = [c for c in all_changes if c.id in id_set and not c.is_applied]
        else:
            changes_to_apply = [c for c in all_changes if not c.is_applied]

        if not changes_to_apply:
            return ApplyChangesResponse(
                applied_count=0,
                skipped_count=0,
                updated_markdown=article.markdown_content,
            )

        # Apply changes surgically to Markdown
        updated_markdown = article.markdown_content
        applied_count = 0
        skipped_count = 0

        for change in changes_to_apply:
            if change.change_type == "add":
                updated_markdown += f"\n\n{change.replacement_text}"
                await self._analysis_repo.apply_change(change.id)
                applied_count += 1

            elif change.change_type == "remove":
                if change.original_text in updated_markdown:
                    updated_markdown = updated_markdown.replace(change.original_text, "", 1)
                    await self._analysis_repo.apply_change(change.id)
                    applied_count += 1
                else:
                    logger.warning(
                        "Change %s (remove): original_text not found verbatim — skipping.",
                        change.id,
                    )
                    skipped_count += 1

            else:
                # rewrite / restructure
                if change.original_text in updated_markdown:
                    updated_markdown = updated_markdown.replace(
                        change.original_text, change.replacement_text, 1
                    )
                    await self._analysis_repo.apply_change(change.id)
                    applied_count += 1
                else:
                    logger.warning(
                        "Change %s (rewrite): original_text not found verbatim — skipping.",
                        change.id,
                    )
                    skipped_count += 1

        # Persist updated Markdown and mark article as analyzed
        await self._article_repo.update_markdown(job.article_id, updated_markdown)
        article_obj = await self._article_repo.get_by_id(job.article_id)
        if article_obj:
            article_obj.status = "analyzed"
        await self._session.commit()

        logger.info(
            "Applied %d/%d changes to article %s (%d skipped)",
            applied_count,
            len(changes_to_apply),
            job.article_id,
            skipped_count,
        )

        return ApplyChangesResponse(
            applied_count=applied_count,
            skipped_count=skipped_count,
            updated_markdown=updated_markdown,
        )

    # ── Compare ───────────────────────────────────────────────────────────────

    async def compare_analyses(
        self,
        baseline_id: uuid.UUID,
        revised_id: uuid.UUID,
    ) -> CompareResponse:
        """
        Compare two completed analysis jobs for the same article.
        Returns overall and per-criterion score deltas.
        """
        baseline = await self._analysis_repo.get_job_by_id(baseline_id)
        revised = await self._analysis_repo.get_job_by_id(revised_id)

        if not baseline:
            raise NotFoundError(f"Baseline analysis job {baseline_id} not found")
        if not revised:
            raise NotFoundError(f"Revised analysis job {revised_id} not found")

        if baseline.status != "completed":
            raise UnprocessableError(
                f"Baseline job {baseline_id} is '{baseline.status}', must be 'completed'."
            )
        if revised.status != "completed":
            raise UnprocessableError(
                f"Revised job {revised_id} is '{revised.status}', must be 'completed'."
            )
        if baseline.article_id != revised.article_id:
            raise UnprocessableError(
                "Both analysis jobs must belong to the same article. "
                f"baseline.article_id={baseline.article_id}, "
                f"revised.article_id={revised.article_id}"
            )
        if baseline_id == revised_id:
            raise UnprocessableError("baseline and revised must be different jobs.")

        # Build per-criterion lookup: criterion_number → score
        baseline_scores: dict[int, tuple[str, float | None]] = {
            cc.criterion_number: (cc.criterion_name, cc.score)
            for cc in baseline.criterion_checks
        }
        revised_scores: dict[int, tuple[str, float | None]] = {
            cc.criterion_number: (cc.criterion_name, cc.score)
            for cc in revised.criterion_checks
        }

        all_numbers = sorted(set(baseline_scores) | set(revised_scores))
        criteria: list[CriterionCompare] = []

        for num in all_numbers:
            b_name, b_score = baseline_scores.get(num, ("", None))
            r_name, r_score = revised_scores.get(num, (b_name, None))
            name = b_name or r_name

            if b_score is not None and r_score is not None:
                delta: float | None = round(r_score - b_score, 2)
                if delta > 0:
                    direction = "improved"
                elif delta < 0:
                    direction = "declined"
                else:
                    direction = "unchanged"
            else:
                delta = None
                direction = "unavailable"

            criteria.append(CriterionCompare(
                criterion_number=num,
                criterion_name=name,
                baseline_score=b_score,
                revised_score=r_score,
                delta=delta,
                direction=direction,
            ))

        overall_delta: float | None = None
        if baseline.overall_score is not None and revised.overall_score is not None:
            overall_delta = round(revised.overall_score - baseline.overall_score, 2)

        return CompareResponse(
            baseline_id=baseline_id,
            revised_id=revised_id,
            article_id=baseline.article_id,
            baseline_score=baseline.overall_score,
            revised_score=revised.overall_score,
            overall_delta=overall_delta,
            baseline_rewrite_mode=baseline.rewrite_mode,
            revised_rewrite_mode=revised.rewrite_mode,
            criteria=criteria,
        )

    # ── Export ────────────────────────────────────────────────────────────────

    async def export_document(
        self,
        analysis_job_id: uuid.UUID,
        fmt: str,
    ) -> tuple[Path, str]:
        """
        Export the article's current Markdown as the requested format.

        Returns (temp_file_path, media_type). The caller is responsible for
        deleting the temp file after serving it (use BackgroundTask).

        Supported formats: md, txt, docx, pdf
        """
        job = await self._analysis_repo.get_job_by_id(analysis_job_id)
        if not job:
            raise NotFoundError(f"Analysis job {analysis_job_id} not found")

        article = await self._article_repo.get_by_id(job.article_id)
        if not article or not article.markdown_content:
            raise NotFoundError("Article Markdown content not found.")

        markdown = article.markdown_content
        stem = Path(article.original_filename).stem if article.original_filename else "document"
        # Sanitise filename
        stem = re.sub(r"[^\w\-]", "_", stem)[:80]

        if fmt == "md":
            return await self._export_as_md(markdown, stem)
        elif fmt == "txt":
            return await self._export_as_txt(markdown, stem)
        elif fmt == "docx":
            return await self._export_as_docx(markdown, stem)
        elif fmt == "pdf":
            return await self._export_as_pdf(markdown, stem)
        else:
            raise UnprocessableError(f"Unsupported export format '{fmt}'. Use md, txt, docx, pdf.")

    # ── Export helpers ────────────────────────────────────────────────────────

    @staticmethod
    async def _export_as_md(markdown: str, stem: str) -> tuple[Path, str]:
        tmp = tempfile.NamedTemporaryFile(
            suffix=".md", prefix=f"{stem}_", delete=False
        )
        tmp.write(markdown.encode("utf-8"))
        tmp.flush()
        tmp.close()
        return Path(tmp.name), "text/markdown; charset=utf-8"

    @staticmethod
    async def _export_as_txt(markdown: str, stem: str) -> tuple[Path, str]:
        # Strip Markdown syntax to plain text
        plain = re.sub(r"#{1,6}\s+", "", markdown)          # headers
        plain = re.sub(r"\*{1,2}(.+?)\*{1,2}", r"\1", plain)  # bold/italic
        plain = re.sub(r"`{1,3}[^`]*`{1,3}", "", plain)     # code
        plain = re.sub(r"!\[.*?\]\(.*?\)", "", plain)        # images
        plain = re.sub(r"\[(.+?)\]\(.*?\)", r"\1", plain)   # links
        plain = re.sub(r"^\s*[-*+]\s+", "• ", plain, flags=re.MULTILINE)  # bullets
        plain = re.sub(r"\n{3,}", "\n\n", plain).strip()

        tmp = tempfile.NamedTemporaryFile(
            suffix=".txt", prefix=f"{stem}_", delete=False
        )
        tmp.write(plain.encode("utf-8"))
        tmp.flush()
        tmp.close()
        return Path(tmp.name), "text/plain; charset=utf-8"

    @staticmethod
    async def _export_as_docx(markdown: str, stem: str) -> tuple[Path, str]:
        try:
            import pypandoc
        except ImportError as exc:
            raise UnprocessableError(
                "DOCX export requires pypandoc. Install it and ensure pandoc is on PATH."
            ) from exc

        tmp = tempfile.NamedTemporaryFile(
            suffix=".docx", prefix=f"{stem}_", delete=False
        )
        tmp.close()
        output_path = Path(tmp.name)

        try:
            pypandoc.convert_text(
                markdown,
                "docx",
                format="md",
                outputfile=str(output_path),
                extra_args=["--standalone"],
            )
        except Exception as exc:
            output_path.unlink(missing_ok=True)
            raise UnprocessableError(f"DOCX conversion failed: {exc}") from exc

        return output_path, (
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
        )

    @staticmethod
    async def _export_as_pdf(markdown: str, stem: str) -> tuple[Path, str]:
        """
        Converts Markdown → HTML → PDF via WeasyPrint (no LaTeX required).
        WeasyPrint must be installed: pip install weasyprint
        """
        try:
            import markdown as md_lib
            from weasyprint import HTML
        except ImportError as exc:
            raise UnprocessableError(
                "PDF export requires weasyprint and markdown. "
                "Install them and their system dependencies."
            ) from exc

        # Markdown → HTML with academic-friendly styling
        html_body = md_lib.markdown(
            markdown,
            extensions=["extra", "toc", "tables", "fenced_code"],
        )

        html_doc = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<style>
  body {{ font-family: "Georgia", serif; font-size: 12pt; line-height: 1.6;
          max-width: 750px; margin: 40px auto; color: #111; }}
  h1, h2, h3, h4 {{ font-family: "Helvetica Neue", Arial, sans-serif; color: #222; }}
  h1 {{ font-size: 20pt; border-bottom: 2px solid #ccc; padding-bottom: 6px; }}
  h2 {{ font-size: 16pt; margin-top: 28px; }}
  h3 {{ font-size: 13pt; }}
  p {{ margin: 10px 0; text-align: justify; }}
  table {{ border-collapse: collapse; width: 100%; margin: 16px 0; }}
  th, td {{ border: 1px solid #ccc; padding: 6px 10px; text-align: left; }}
  th {{ background: #f0f0f0; font-weight: bold; }}
  code {{ background: #f5f5f5; padding: 2px 4px; font-family: monospace; font-size: 10pt; }}
  pre code {{ display: block; padding: 10px; overflow-x: auto; }}
  blockquote {{ border-left: 4px solid #ccc; margin: 0; padding-left: 16px; color: #555; }}
  @page {{ margin: 2.5cm; }}
</style>
</head>
<body>
{html_body}
</body>
</html>"""

        tmp = tempfile.NamedTemporaryFile(
            suffix=".pdf", prefix=f"{stem}_", delete=False
        )
        tmp.close()
        output_path = Path(tmp.name)

        try:
            HTML(string=html_doc).write_pdf(str(output_path))
        except Exception as exc:
            output_path.unlink(missing_ok=True)
            raise UnprocessableError(f"PDF conversion failed: {exc}") from exc

        return output_path, "application/pdf"
