import time
import uuid
from datetime import UTC, date, datetime
import re

from sqlalchemy import Float, and_, cast, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.integrations.embeddings_provider import EmbeddingsProvider, create_embeddings_provider
from app.models.knowledge import KnowledgeChunk, KnowledgeQuery, KnowledgeQueryResult, KnowledgeSource, KnowledgeSourceStatus
from app.schemas.knowledge import KnowledgeSearchRequest, KnowledgeSearchResponse, KnowledgeSearchResult
from app.services.audit import add_audit_log

settings = get_settings()
LEXICAL_STOPWORDS = {
    "a", "an", "and", "are", "can", "does", "for", "from", "how", "in",
    "is", "it", "of", "on", "the", "this", "to", "what", "when", "where",
    "which", "who", "why", "with",
}


def _lexical_query(value: str) -> str:
    terms = []
    for term in re.findall(r"[a-z0-9]+", value.lower()):
        if term not in LEXICAL_STOPWORDS and term not in terms:
            terms.append(term)
    return " | ".join(terms[:32]) or "knowledge"


def _query_terms(value: str) -> list[str]:
    return _lexical_query(value).split(" | ")


def _select_coverage_aware_rows(rows: list, terms: list[str], limit: int) -> list:
    remaining = list(rows)
    selected = []
    uncovered = set(terms)
    while remaining and uncovered and len(selected) < limit:
        best_index = -1
        best_coverage: set[str] = set()
        best_key = (-1, -1, -1)
        for index, row in enumerate(remaining):
            chunk, source = row[0], row[1]
            searchable_text = f"{source.title} {chunk.content}".lower()
            coverage = {term for term in uncovered if term in searchable_text}
            key = (
                len(coverage),
                int(bool(re.search(r"\d", chunk.content))),
                len(chunk.content),
            )
            if key > best_key:
                best_index = index
                best_coverage = coverage
                best_key = key
        if best_index < 0 or not best_coverage:
            break
        selected.append(remaining.pop(best_index))
        uncovered -= best_coverage
    selected.extend(remaining[: max(0, limit - len(selected))])
    return selected


async def search_knowledge(
    db: AsyncSession,
    organization_id: uuid.UUID,
    user_id: uuid.UUID,
    payload: KnowledgeSearchRequest,
    provider: EmbeddingsProvider | None = None,
) -> KnowledgeSearchResponse:
    started = time.perf_counter()
    normalized = " ".join(payload.query.split())
    embedding_provider = provider or create_embeddings_provider()
    owns_provider = provider is None
    try:
        query_vector = (await embedding_provider.embed([normalized]))[0]
    finally:
        if owns_provider:
            await embedding_provider.close()
    vector_score = (1 - KnowledgeChunk.embedding.cosine_distance(query_vector)).label("vector_score")
    lexical_tsquery = func.to_tsquery("simple", _lexical_query(normalized))
    lexical_score = (
        func.ts_rank_cd(func.to_tsvector("simple", KnowledgeChunk.content), lexical_tsquery)
        + func.ts_rank_cd(func.to_tsvector("simple", KnowledgeSource.title), lexical_tsquery)
    ).label("lexical_score")
    combined_score = (cast(vector_score, Float) * 0.7 + cast(lexical_score, Float) * 0.3).label("combined_score")
    searchable_statuses = (
        [KnowledgeSourceStatus.INDEXED, KnowledgeSourceStatus.SUPERSEDED, KnowledgeSourceStatus.ARCHIVED]
        if payload.include_history
        else [KnowledgeSourceStatus.INDEXED]
    )
    conditions = [
        KnowledgeChunk.organization_id == organization_id,
        KnowledgeSource.organization_id == organization_id,
        KnowledgeSource.status.in_(searchable_statuses),
        KnowledgeSource.deleted_at.is_(None),
    ]
    if not payload.include_history:
        conditions.extend([
            or_(KnowledgeSource.effective_from.is_(None), KnowledgeSource.effective_from <= date.today()),
            or_(KnowledgeSource.effective_until.is_(None), KnowledgeSource.effective_until >= date.today()),
        ])
    if payload.product_id:
        conditions.append(KnowledgeSource.product_id == payload.product_id)
    if payload.policy_category:
        conditions.append(KnowledgeSource.policy_category == payload.policy_category)
    if payload.source_type:
        conditions.append(KnowledgeSource.source_type == payload.source_type)
    if payload.language:
        conditions.append(KnowledgeSource.language == payload.language)
    limit = payload.top_k or settings.knowledge_search_top_k
    statement = (
        select(KnowledgeChunk, KnowledgeSource, vector_score, lexical_score, combined_score)
        .join(KnowledgeSource, KnowledgeSource.id == KnowledgeChunk.source_id)
        .where(and_(*conditions))
        .order_by(combined_score.desc(), KnowledgeSource.id, KnowledgeChunk.chunk_index)
        .limit(min(max(settings.knowledge_search_vector_candidates, settings.knowledge_search_lexical_candidates), limit * 5))
    )
    rows = _select_coverage_aware_rows(
        list((await db.execute(statement.limit(max(200, limit * 10)))).all()),
        _query_terms(normalized),
        limit,
    )
    elapsed = int((time.perf_counter() - started) * 1000)
    query = KnowledgeQuery(
        organization_id=organization_id, user_id=user_id, query_text=payload.query,
        normalized_query=normalized, filters_json=payload.model_dump(mode="json", exclude={"query"}),
        embedding_model=embedding_provider.model_name, result_count=len(rows), latency_ms=elapsed,
        created_at=datetime.now(UTC),
    )
    db.add(query)
    await db.flush()
    results = []
    for rank, (chunk, source, vector_value, lexical_value, combined_value) in enumerate(rows, 1):
        excerpt = chunk.content[:500]
        result = KnowledgeSearchResult(
            chunk_id=chunk.id, source_id=source.id, source_title=source.title,
            source_type=source.source_type, source_version=source.version,
            supporting_excerpt=excerpt, page_number=chunk.page_number,
            section_name=chunk.section_name, heading_path=chunk.heading_path,
            source_row_number=chunk.source_row_number, product_id=source.product_id,
            policy_category=source.policy_category, effective_from=source.effective_from,
            effective_until=source.effective_until, vector_score=max(0.0, float(vector_value or 0)),
            lexical_score=max(0.0, float(lexical_value or 0)),
            combined_score=max(0.0, float(combined_value or 0)), source_status=source.status,
        )
        results.append(result)
        db.add(KnowledgeQueryResult(
            query_id=query.id, chunk_id=chunk.id, rank=rank,
            vector_score=result.vector_score, lexical_score=result.lexical_score,
            combined_score=result.combined_score, used_in_answer=False, created_at=datetime.now(UTC),
        ))
    add_audit_log(db, organization_id, user_id, "knowledge_search_performed", "knowledge_query", query.id, {"result_count": len(results), "latency_ms": elapsed})
    await db.commit()
    return KnowledgeSearchResponse(query_id=query.id, results=results)
