# Import all models here so Alembic can discover them via Base.metadata
from app.models.analysis_job import AnalysisJob  # noqa: F401
from app.models.api_key import ApiKey, UserAiPreference  # noqa: F401
from app.models.article import Article  # noqa: F401
from app.models.criterion_check import CriterionCheck  # noqa: F401
from app.models.processing_job import ProcessingJob  # noqa: F401
from app.models.proposed_change import ProposedChange  # noqa: F401
