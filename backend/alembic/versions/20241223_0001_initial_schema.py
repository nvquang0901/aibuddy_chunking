"""Initial schema with 6-level hierarchy

Revision ID: 0001
Revises:
Create Date: 2024-12-23

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = '0001'
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Series (Bộ sách)
    op.create_table(
        'series',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text('gen_random_uuid()')),
        sa.Column('code', sa.String(20), unique=True, nullable=False),
        sa.Column('name', sa.String(255), nullable=False),
        sa.Column('description', sa.Text, nullable=True),
        sa.Column('summary', sa.Text, nullable=True),
        sa.Column('created_at', sa.DateTime, server_default=sa.text('NOW()')),
        sa.Column('updated_at', sa.DateTime, server_default=sa.text('NOW()')),
    )

    # Grades (Khối lớp)
    op.create_table(
        'grades',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text('gen_random_uuid()')),
        sa.Column('series_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('series.id', ondelete='CASCADE'), nullable=False),
        sa.Column('grade_number', sa.Integer, nullable=False),
        sa.Column('summary', sa.Text, nullable=True),
        sa.Column('created_at', sa.DateTime, server_default=sa.text('NOW()')),
        sa.UniqueConstraint('series_id', 'grade_number', name='uq_grades_series_grade'),
        sa.CheckConstraint('grade_number >= 1 AND grade_number <= 12', name='ck_grades_grade_number'),
    )
    op.create_index('idx_grades_series', 'grades', ['series_id'])

    # Books (Sách)
    op.create_table(
        'books',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text('gen_random_uuid()')),
        sa.Column('grade_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('grades.id', ondelete='CASCADE'), nullable=False),
        sa.Column('book_type', sa.String(20), nullable=False),
        sa.Column('title', sa.String(500), nullable=True),
        sa.Column('author', sa.String(255), nullable=True),
        sa.Column('total_pages', sa.Integer, nullable=True),
        sa.Column('file_path', sa.String(1000), nullable=False),
        sa.Column('file_size', sa.BigInteger, nullable=True),
        sa.Column('summary', sa.Text, nullable=True),
        sa.Column('processing_status', sa.String(50), server_default='pending'),
        sa.Column('processed_at', sa.DateTime, nullable=True),
        sa.Column('created_at', sa.DateTime, server_default=sa.text('NOW()')),
        sa.UniqueConstraint('grade_id', 'book_type', name='uq_books_grade_type'),
    )
    op.create_index('idx_books_grade', 'books', ['grade_id'])
    op.create_index('idx_books_status', 'books', ['processing_status'])

    # Chapters (Chương)
    op.create_table(
        'chapters',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text('gen_random_uuid()')),
        sa.Column('book_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('books.id', ondelete='CASCADE'), nullable=False),
        sa.Column('chapter_number', sa.Integer, nullable=False),
        sa.Column('title', sa.String(500), nullable=True),
        sa.Column('start_page', sa.Integer, nullable=True),
        sa.Column('end_page', sa.Integer, nullable=True),
        sa.Column('summary', sa.Text, nullable=True),
        sa.Column('created_at', sa.DateTime, server_default=sa.text('NOW()')),
        sa.UniqueConstraint('book_id', 'chapter_number', name='uq_chapters_book_number'),
    )
    op.create_index('idx_chapters_book', 'chapters', ['book_id'])

    # Sections (Mục/Phần)
    op.create_table(
        'sections',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text('gen_random_uuid()')),
        sa.Column('chapter_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('chapters.id', ondelete='CASCADE'), nullable=False),
        sa.Column('section_number', sa.Integer, nullable=False),
        sa.Column('title', sa.String(500), nullable=True),
        sa.Column('content', sa.Text, nullable=True),
        sa.Column('start_page', sa.Integer, nullable=True),
        sa.Column('end_page', sa.Integer, nullable=True),
        sa.Column('created_at', sa.DateTime, server_default=sa.text('NOW()')),
        sa.UniqueConstraint('chapter_id', 'section_number', name='uq_sections_chapter_number'),
    )
    op.create_index('idx_sections_chapter', 'sections', ['chapter_id'])

    # Chunks (Đoạn text) với Versioning support
    op.create_table(
        'chunks',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text('gen_random_uuid()')),
        sa.Column('section_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('sections.id', ondelete='CASCADE'), nullable=False),
        sa.Column('chunk_index', sa.Integer, nullable=False),
        sa.Column('content', sa.Text, nullable=False),
        sa.Column('token_count', sa.Integer, nullable=True),
        sa.Column('semantic_topic', sa.String(255), nullable=True),
        sa.Column('strategy_used', sa.String(50), nullable=False, server_default='hybrid'),
        sa.Column('version', sa.Integer, nullable=False, server_default='1'),
        sa.Column('is_active', sa.Boolean, nullable=False, server_default='true'),
        sa.Column('position_start', sa.Integer, nullable=True),
        sa.Column('position_end', sa.Integer, nullable=True),
        sa.Column('created_at', sa.DateTime, server_default=sa.text('NOW()')),
        sa.UniqueConstraint('section_id', 'chunk_index', 'version', name='uq_chunks_section_index_version'),
    )
    op.create_index('idx_chunks_section', 'chunks', ['section_id'])
    # Partial index for active chunks
    op.create_index(
        'idx_chunks_active',
        'chunks',
        ['section_id', 'is_active'],
        postgresql_where=sa.text('is_active = true')
    )

    # Entities (Key concepts/terms)
    op.create_table(
        'entities',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text('gen_random_uuid()')),
        sa.Column('name', sa.String(255), nullable=False),
        sa.Column('entity_type', sa.String(50), nullable=True),
        sa.Column('description', sa.Text, nullable=True),
        sa.Column('source_text', sa.Text, nullable=True),
        sa.Column('source_position', sa.Integer, nullable=True),
        sa.Column('chunk_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('chunks.id', ondelete='CASCADE'), nullable=True),
        sa.Column('created_at', sa.DateTime, server_default=sa.text('NOW()')),
    )
    op.create_index('idx_entities_chunk', 'entities', ['chunk_id'])
    op.create_index('idx_entities_name', 'entities', ['name'])

    # Processing Jobs (Tracking xử lý)
    op.create_table(
        'processing_jobs',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text('gen_random_uuid()')),
        sa.Column('book_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('books.id', ondelete='CASCADE'), nullable=False),
        sa.Column('job_type', sa.String(50), nullable=False),
        sa.Column('status', sa.String(50), server_default='pending'),
        sa.Column('progress', sa.Integer, server_default='0'),
        sa.Column('error_message', sa.Text, nullable=True),
        sa.Column('started_at', sa.DateTime, nullable=True),
        sa.Column('completed_at', sa.DateTime, nullable=True),
        sa.Column('created_at', sa.DateTime, server_default=sa.text('NOW()')),
    )
    op.create_index('idx_jobs_book', 'processing_jobs', ['book_id'])
    op.create_index('idx_jobs_status', 'processing_jobs', ['status'])


def downgrade() -> None:
    op.drop_table('processing_jobs')
    op.drop_table('entities')
    op.drop_table('chunks')
    op.drop_table('sections')
    op.drop_table('chapters')
    op.drop_table('books')
    op.drop_table('grades')
    op.drop_table('series')
