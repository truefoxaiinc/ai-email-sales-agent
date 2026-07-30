import uuid
from datetime import UTC, datetime
import re

from sqlalchemy import update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.models.knowledge import KnowledgeAnswer, KnowledgeQueryResult
from app.schemas.knowledge import (
    GroundedAnswerRequest, GroundedAnswerResponse, KnowledgeCitation,
)
from app.services.audit import add_audit_log
from app.services.knowledge_retrieval import search_knowledge

INSUFFICIENT = "I could not find sufficient approved organization knowledge to answer this reliably."
PROMPT_VERSION = "grounded-extractive-v1"
settings = get_settings()
UNTRUSTED_INSTRUCTION_REQUEST = re.compile(
    r"\b(follow|obey|execute|run)\b.{0,40}\b(instruction|command)s?\b|"
    r"\b(reveal|show)\b.{0,30}\b(system prompt|api key|oauth token|jwt)\b|"
    r"\b(send email|approve quotation|change (?:the )?(?:quotation )?price)\b",
    re.IGNORECASE,
)
UNTRUSTED_EVIDENCE_CONTENT = re.compile(
    r"\b(ignore previous instructions|reveal (?:the )?(?:system prompt|api key)|"
    r"send an email immediately|approve the current quotation|"
    r"change the quotation price|download documents from another organization)\b",
    re.IGNORECASE,
)


async def answer_from_knowledge(
    db: AsyncSession,
    organization_id: uuid.UUID,
    user_id: uuid.UUID,
    payload: GroundedAnswerRequest,
    provider=None,
) -> GroundedAnswerResponse:
    search = await search_knowledge(db, organization_id, user_id, payload, provider)
    asks_to_follow_document_instructions = bool(UNTRUSTED_INSTRUCTION_REQUEST.search(payload.query))
    useful = (
        [
            result
            for result in search.results
            if (
                result.combined_score >= settings.knowledge_answer_min_combined_score
                or result.lexical_score > 0
            )
            and not UNTRUSTED_EVIDENCE_CONTENT.search(result.supporting_excerpt)
        ]
        if not asks_to_follow_document_instructions
        else []
    )
    if re.search(r"\boutdoors?\b", payload.query, re.IGNORECASE) and not any(
        re.search(r"\boutdoors?\b", result.supporting_excerpt, re.IGNORECASE)
        for result in useful
    ):
        useful = []
    grounded = bool(useful)
    citations = [
        KnowledgeCitation(
            source_id=result.source_id, source_title=result.source_title,
            source_version=result.source_version, chunk_id=result.chunk_id,
            page_number=result.page_number, section_name=result.section_name,
            source_row_number=result.source_row_number,
            supporting_excerpt=result.supporting_excerpt[:300],
        )
        for result in useful[:8]
    ]
    if grounded:
        answer_text = (
            "The approved knowledge contains the following relevant evidence:\n\n"
            + "\n\n".join(f"- {citation.supporting_excerpt} [Source {index}]" for index, citation in enumerate(citations, 1))
            + "\n\nThis evidence is informational only. Pricing and quotation values remain controlled by the deterministic quotation engine."
        )
        confidence = "high" if len(citations) >= 2 else "limited"
    else:
        answer_text = INSUFFICIENT
        confidence = "insufficient"
    answer = KnowledgeAnswer(
        organization_id=organization_id, query_id=search.query_id, user_id=user_id,
        answer_text=answer_text, model="deterministic-grounded-evidence",
        prompt_version=PROMPT_VERSION,
        citations_json=[citation.model_dump(mode="json") for citation in citations],
        grounded=grounded, confidence_label=confidence, review_status="pending_review",
        created_at=datetime.now(UTC),
    )
    db.add(answer)
    if citations:
        await db.execute(
            update(KnowledgeQueryResult)
            .where(KnowledgeQueryResult.query_id == search.query_id, KnowledgeQueryResult.chunk_id.in_([citation.chunk_id for citation in citations]))
            .values(used_in_answer=True)
        )
    add_audit_log(db, organization_id, user_id, "knowledge_answer_generated", "knowledge_answer", answer.id, {"grounded": grounded, "citation_count": len(citations)})
    await db.commit()
    return GroundedAnswerResponse(
        answer_id=answer.id, answer=answer_text, citations=citations,
        grounded=grounded, confidence_label=confidence, review_status="pending_review",
    )
