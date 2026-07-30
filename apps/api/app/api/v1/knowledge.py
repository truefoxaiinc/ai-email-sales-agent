import uuid
from datetime import UTC, date, datetime

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from fastapi.responses import Response
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_current_user, require_roles
from app.core.config import get_settings
from app.db.session import get_db
from app.models.knowledge import KnowledgeSource, KnowledgeSourceStatus
from app.models.product import Product
from app.models.user import User, UserRole
from app.schemas.knowledge import (
    GroundedAnswerRequest, GroundedAnswerResponse, KnowledgeSearchRequest,
    KnowledgeSearchResponse, KnowledgeSourcePage, KnowledgeSourceResponse,
    RejectKnowledgeSource,
)
from app.services.audit import add_audit_log
from app.services.grounded_answer import answer_from_knowledge
from app.services.knowledge_ingestion import ingest_source
from app.services.knowledge_retrieval import search_knowledge
from app.services.knowledge_upload import KnowledgeStorage, UnsafeKnowledgeUpload, validate_upload

router = APIRouter(prefix="/knowledge", tags=["knowledge"])
settings = get_settings()
UPLOADERS = (UserRole.ADMIN, UserRole.SALES_MANAGER)
REVIEWERS = (UserRole.ADMIN, UserRole.REVIEWER)
MANAGERS = (UserRole.ADMIN,)


async def _source(db: AsyncSession, organization_id: uuid.UUID, source_id: uuid.UUID, lock: bool = False) -> KnowledgeSource:
    statement = select(KnowledgeSource).where(
        KnowledgeSource.id == source_id,
        KnowledgeSource.organization_id == organization_id,
        KnowledgeSource.deleted_at.is_(None),
    )
    if lock:
        statement = statement.with_for_update()
    source = await db.scalar(statement)
    if source is None:
        raise HTTPException(404, "Knowledge source not found")
    return source


@router.post("/sources", response_model=KnowledgeSourceResponse, status_code=201)
async def upload_source(
    title: str = Form(min_length=1, max_length=300),
    source_type: str = Form(),
    file: UploadFile = File(),
    description: str | None = Form(default=None, max_length=5000),
    product_id: uuid.UUID | None = Form(default=None),
    policy_category: str | None = Form(default=None, max_length=100),
    effective_from: date | None = Form(default=None),
    effective_until: date | None = Form(default=None),
    language: str | None = Form(default=None, max_length=20),
    user: User = Depends(require_roles(*UPLOADERS)),
    db: AsyncSession = Depends(get_db),
) -> KnowledgeSource:
    data = await file.read(settings.knowledge_max_file_size + 1)
    try:
        validated = validate_upload(file.filename or "document", file.content_type or "", data)
    except UnsafeKnowledgeUpload as error:
        raise HTTPException(422, str(error)) from error
    if source_type != validated.source_type:
        raise HTTPException(422, "Declared source type does not match the uploaded file")
    if effective_from and effective_until and effective_until < effective_from:
        raise HTTPException(422, "Effective-until date cannot precede effective-from")
    if product_id and not await db.scalar(select(Product.id).where(Product.id == product_id, Product.organization_id == user.organization_id)):
        raise HTTPException(404, "Product not found")
    duplicate = await db.scalar(select(KnowledgeSource.id).where(
        KnowledgeSource.organization_id == user.organization_id,
        KnowledgeSource.file_hash == validated.file_hash,
        KnowledgeSource.deleted_at.is_(None),
    ))
    if duplicate:
        raise HTTPException(409, "This file already exists in the organization knowledge base")
    storage_key = KnowledgeStorage().save(user.organization_id, validated.safe_filename, data)
    source = KnowledgeSource(
        organization_id=user.organization_id, source_type=validated.source_type,
        title=title.strip(), description=description, original_filename=file.filename or "document",
        safe_filename=validated.safe_filename, mime_type=validated.mime_type,
        file_size=validated.size, file_hash=validated.file_hash, storage_key=storage_key,
        status=KnowledgeSourceStatus.UPLOADED, version=1, language=language,
        product_id=product_id, policy_category=policy_category,
        effective_from=effective_from, effective_until=effective_until,
        uploaded_by_user_id=user.id,
    )
    db.add(source)
    await db.flush()
    add_audit_log(db, user.organization_id, user.id, "knowledge_source_uploaded", "knowledge_source", source.id, {"source_type": source.source_type, "file_size": source.file_size})
    await db.commit()
    await db.refresh(source)
    return source


@router.get("/sources", response_model=KnowledgeSourcePage)
async def list_sources(
    status: KnowledgeSourceStatus | None = None,
    source_type: str | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(25, ge=1, le=100),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> KnowledgeSourcePage:
    filters = [KnowledgeSource.organization_id == user.organization_id, KnowledgeSource.deleted_at.is_(None)]
    if status:
        filters.append(KnowledgeSource.status == status)
    if source_type:
        filters.append(KnowledgeSource.source_type == source_type)
    total = await db.scalar(select(func.count()).select_from(KnowledgeSource).where(*filters)) or 0
    items = list((await db.scalars(select(KnowledgeSource).where(*filters).order_by(KnowledgeSource.created_at.desc()).offset((page - 1) * page_size).limit(page_size))).all())
    return KnowledgeSourcePage(items=items, total=total, page=page, page_size=page_size)


@router.get("/sources/{source_id}", response_model=KnowledgeSourceResponse)
async def source_detail(source_id: uuid.UUID, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)) -> KnowledgeSource:
    return await _source(db, user.organization_id, source_id)


@router.post("/sources/{source_id}/submit-review", response_model=KnowledgeSourceResponse)
async def submit_review(source_id: uuid.UUID, user: User = Depends(require_roles(*UPLOADERS)), db: AsyncSession = Depends(get_db)) -> KnowledgeSource:
    source = await _source(db, user.organization_id, source_id, True)
    if source.status != KnowledgeSourceStatus.UPLOADED:
        raise HTTPException(409, "Only uploaded sources can be submitted for review")
    source.status = KnowledgeSourceStatus.PENDING_REVIEW
    add_audit_log(db, user.organization_id, user.id, "knowledge_source_submitted_for_review", "knowledge_source", source.id)
    await db.commit()
    await db.refresh(source)
    return source


@router.post("/sources/{source_id}/approve", response_model=KnowledgeSourceResponse)
async def approve(source_id: uuid.UUID, user: User = Depends(require_roles(*REVIEWERS)), db: AsyncSession = Depends(get_db)) -> KnowledgeSource:
    source = await _source(db, user.organization_id, source_id, True)
    if source.status != KnowledgeSourceStatus.PENDING_REVIEW:
        raise HTTPException(409, "Only pending-review sources can be approved")
    if source.uploaded_by_user_id == user.id and not settings.knowledge_allow_self_approval:
        raise HTTPException(403, "Self-approval is disabled")
    source.status = KnowledgeSourceStatus.APPROVED
    source.approved_by_user_id = user.id
    source.approved_at = datetime.now(UTC)
    add_audit_log(db, user.organization_id, user.id, "knowledge_source_approved", "knowledge_source", source.id)
    await db.commit()
    await db.refresh(source)
    return source


@router.post("/sources/{source_id}/reject", response_model=KnowledgeSourceResponse)
async def reject(source_id: uuid.UUID, payload: RejectKnowledgeSource, user: User = Depends(require_roles(*REVIEWERS)), db: AsyncSession = Depends(get_db)) -> KnowledgeSource:
    source = await _source(db, user.organization_id, source_id, True)
    if source.status != KnowledgeSourceStatus.PENDING_REVIEW:
        raise HTTPException(409, "Only pending-review sources can be rejected")
    source.status = KnowledgeSourceStatus.REJECTED
    source.rejected_by_user_id = user.id
    source.rejected_at = datetime.now(UTC)
    source.rejection_reason = payload.reason
    add_audit_log(db, user.organization_id, user.id, "knowledge_source_rejected", "knowledge_source", source.id)
    await db.commit()
    await db.refresh(source)
    return source


@router.post("/sources/{source_id}/process", response_model=KnowledgeSourceResponse)
async def process(source_id: uuid.UUID, user: User = Depends(require_roles(*REVIEWERS)), db: AsyncSession = Depends(get_db)) -> KnowledgeSource:
    try:
        return await ingest_source(db, user.organization_id, source_id, user.id)
    except LookupError as error:
        raise HTTPException(404, str(error)) from error
    except ValueError as error:
        raise HTTPException(409, str(error)) from error
    except Exception as error:
        raise HTTPException(502, "Knowledge processing failed and may be retried") from error


@router.post("/sources/{source_id}/reprocess", response_model=KnowledgeSourceResponse)
async def reprocess(source_id: uuid.UUID, user: User = Depends(require_roles(*REVIEWERS)), db: AsyncSession = Depends(get_db)) -> KnowledgeSource:
    source = await _source(db, user.organization_id, source_id)
    if source.status not in {KnowledgeSourceStatus.FAILED, KnowledgeSourceStatus.INDEXED}:
        raise HTTPException(409, "Only failed or indexed sources can be reprocessed")
    add_audit_log(db, user.organization_id, user.id, "knowledge_source_reprocessed", "knowledge_source", source.id)
    await db.commit()
    return await process(source_id, user, db)


@router.post("/sources/{source_id}/archive", response_model=KnowledgeSourceResponse)
async def archive(source_id: uuid.UUID, user: User = Depends(require_roles(*MANAGERS)), db: AsyncSession = Depends(get_db)) -> KnowledgeSource:
    source = await _source(db, user.organization_id, source_id, True)
    if source.status in {KnowledgeSourceStatus.PROCESSING, KnowledgeSourceStatus.ARCHIVED}:
        raise HTTPException(409, "Source cannot be archived from its current state")
    source.status = KnowledgeSourceStatus.ARCHIVED
    add_audit_log(db, user.organization_id, user.id, "knowledge_source_archived", "knowledge_source", source.id)
    await db.commit()
    await db.refresh(source)
    return source


@router.get("/sources/{source_id}/download")
async def download(source_id: uuid.UUID, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)) -> Response:
    source = await _source(db, user.organization_id, source_id)
    if user.role == UserRole.SALES_AGENT and source.status != KnowledgeSourceStatus.INDEXED:
        raise HTTPException(404, "Knowledge source not found")
    try:
        data = KnowledgeStorage().open(source.storage_key, source.file_hash)
    except (FileNotFoundError, UnsafeKnowledgeUpload) as error:
        raise HTTPException(410, "Knowledge file is unavailable") from error
    add_audit_log(db, user.organization_id, user.id, "knowledge_source_downloaded", "knowledge_source", source.id)
    await db.commit()
    return Response(data, media_type=source.mime_type, headers={
        "Content-Disposition": f'attachment; filename="{source.safe_filename}"',
        "X-Content-Type-Options": "nosniff",
    })


@router.post("/search", response_model=KnowledgeSearchResponse)
async def search(payload: KnowledgeSearchRequest, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)) -> KnowledgeSearchResponse:
    return await search_knowledge(db, user.organization_id, user.id, payload)


@router.post("/answer", response_model=GroundedAnswerResponse)
async def answer(payload: GroundedAnswerRequest, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)) -> GroundedAnswerResponse:
    return await answer_from_knowledge(db, user.organization_id, user.id, payload)
