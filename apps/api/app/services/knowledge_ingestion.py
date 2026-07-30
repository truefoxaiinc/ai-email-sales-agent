import logging
import uuid
from datetime import UTC, datetime

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.integrations.embeddings_provider import EmbeddingsProvider, create_embeddings_provider
from app.models.knowledge import KnowledgeChunk, KnowledgeDocument, KnowledgeSource, KnowledgeSourceStatus
from app.services.audit import add_audit_log
from app.services.knowledge_chunking import CHUNKING_VERSION, chunk_document
from app.services.knowledge_extraction import EXTRACTION_VERSION, extract_document
from app.services.knowledge_upload import KnowledgeStorage

logger = logging.getLogger(__name__)
settings = get_settings()


async def ingest_source(
    db: AsyncSession,
    organization_id: uuid.UUID,
    source_id: uuid.UUID,
    actor_id: uuid.UUID,
    provider: EmbeddingsProvider | None = None,
) -> KnowledgeSource:
    source = await db.scalar(
        select(KnowledgeSource)
        .where(KnowledgeSource.id == source_id, KnowledgeSource.organization_id == organization_id)
        .with_for_update()
    )
    if source is None:
        raise LookupError("Knowledge source not found")
    if source.status not in {KnowledgeSourceStatus.APPROVED, KnowledgeSourceStatus.FAILED, KnowledgeSourceStatus.INDEXED}:
        raise ValueError("Only approved, failed, or indexed knowledge sources can be processed")
    source.status = KnowledgeSourceStatus.PROCESSING
    source.processing_started_at = datetime.now(UTC)
    source.processing_completed_at = None
    source.ingestion_error = None
    add_audit_log(db, organization_id, actor_id, "knowledge_processing_started", "knowledge_source", source.id)
    await db.commit()

    embedding_provider = provider or create_embeddings_provider()
    owns_provider = provider is None
    try:
        data = KnowledgeStorage().open(source.storage_key, source.file_hash)
        extracted = extract_document(source.source_type, data)
        chunk_data = chunk_document(extracted)
        if not chunk_data:
            raise ValueError("No searchable chunks were produced")
        vectors: list[list[float]] = []
        for start in range(0, len(chunk_data), settings.knowledge_embedding_batch_size):
            vectors.extend(await embedding_provider.embed([item.content for item in chunk_data[start:start + settings.knowledge_embedding_batch_size]]))
        now = datetime.now(UTC)
        await db.execute(delete(KnowledgeDocument).where(KnowledgeDocument.source_id == source.id))
        document = KnowledgeDocument(
            organization_id=organization_id,
            source_id=source.id,
            source_version=source.version,
            document_type=source.source_type,
            title=source.title,
            normalized_text=extracted.normalized_text,
            metadata_json={"chunking_version": CHUNKING_VERSION, "section_count": len(extracted.sections)},
            extraction_method=extracted.method,
            extraction_version=EXTRACTION_VERSION,
            quality_status=extracted.quality_status,
            created_at=now,
        )
        db.add(document)
        await db.flush()
        for item, vector in zip(chunk_data, vectors, strict=True):
            db.add(KnowledgeChunk(
                organization_id=organization_id,
                source_id=source.id,
                document_id=document.id,
                chunk_index=item.index,
                content=item.content,
                content_hash=item.content_hash,
                token_count=item.token_count,
                heading_path=item.heading_path,
                section_name=item.heading_path[-1] if item.heading_path else None,
                page_number=item.page_number,
                source_row_number=item.source_row_number,
                metadata_json={"chunking_version": CHUNKING_VERSION},
                embedding=vector,
                embedding_model=embedding_provider.model_name,
                embedding_dimensions=embedding_provider.dimensions,
                created_at=now,
            ))
        source.status = KnowledgeSourceStatus.INDEXED
        source.processing_completed_at = now
        add_audit_log(db, organization_id, actor_id, "knowledge_processing_completed", "knowledge_source", source.id, {"chunk_count": len(chunk_data)})
        await db.commit()
        await db.refresh(source)
        logger.info("Knowledge processing completed", extra={"source_id": str(source.id), "chunk_count": len(chunk_data)})
        return source
    except Exception as error:
        await db.rollback()
        failed = await db.scalar(
            select(KnowledgeSource)
            .where(KnowledgeSource.id == source_id, KnowledgeSource.organization_id == organization_id)
            .with_for_update()
        )
        if failed:
            failed.status = KnowledgeSourceStatus.FAILED
            failed.processing_completed_at = datetime.now(UTC)
            failed.ingestion_error = str(error)[:1000]
            add_audit_log(db, organization_id, actor_id, "knowledge_processing_failed", "knowledge_source", source_id, {"error_type": type(error).__name__})
            await db.commit()
        logger.warning("Knowledge processing failed", extra={"source_id": str(source_id), "error_type": type(error).__name__})
        raise
    finally:
        if owns_provider:
            await embedding_provider.close()
