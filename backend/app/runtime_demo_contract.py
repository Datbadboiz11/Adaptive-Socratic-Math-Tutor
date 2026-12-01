"""Internal public shape for reviewed demo content in final-answer sessions."""

from typing import Annotated, Literal

from pydantic import Field

from app.curriculum import AuthoredProblem, DraftMathTask
from app.member2_contracts import ConceptId
from app.member2_problem_contract import PublicProblemV3


class RuntimeDemoTask(DraftMathTask):
    """Task projection for approved internal demo content across all batches."""
    variable_value: Annotated[str, Field(min_length=1, max_length=160)] | None = None


class RuntimeDemoProblem(PublicProblemV3):
    """Expanded task contract for approved final-answer demo sessions."""
    contract_version: Literal["member2-final-answer-1.0.0"] = "member2-final-answer-1.0.0"
    task: RuntimeDemoTask


class PublicProblemV4(RuntimeDemoProblem):
    """Expanded proposal shape used by the team intake."""

    contract_version: Literal["member2-proposal-0.4.0"] = "member2-proposal-0.4.0"
    concept_id: ConceptId


def project_demo_problem(problem: AuthoredProblem, content_version: str, *, model=RuntimeDemoProblem) -> RuntimeDemoProblem:
    """Project a reviewed final-answer demo task without widening PublicProblemV3."""
    return model(
        problem_id=problem.case_id,
        content_version=content_version,
        concept_id=problem.concept_id,
        primary_skill_id=problem.primary_skill_id,
        family_id=problem.family_id,
        prompt=problem.prompt,
        difficulty=problem.difficulty,
        task=RuntimeDemoTask.model_validate(problem.task.model_dump()),
    )
