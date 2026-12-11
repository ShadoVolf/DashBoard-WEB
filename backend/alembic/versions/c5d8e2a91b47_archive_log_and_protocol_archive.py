"""archive log + deleted log + psi_protokol_archive (issues #13, #15)

Revision ID: c5d8e2a91b47
Revises: f7d406050471
Create Date: 2026-12-11 20:10:00.000000

Новые таблицы этапов 5–6:
- psidata_actions_log — журнал действий архива (Archive_ActionsLog.py);
- psidata_deleted_resonators_log — журнал удалений с JSON-снимком (Archive_Delete.py);
- psi_protokol_archive — снапшот строк протокола (Protocol_Data.py).
"""
from __future__ import annotations

import sqlalchemy as sa

from alembic import op

revision: str = 'c5d8e2a91b47'
down_revision: str | None = 'f7d406050471'
branch_labels: str | None = None
depends_on: str | None = None

# На SQLite автоинкремент требует INTEGER PK, для MySQL — BIGINT (как в моделях)
PK_BIGINT = sa.Integer().with_variant(sa.BigInteger(), 'mysql')


def upgrade() -> None:
    op.create_table(
        'psidata_actions_log',
        sa.Column('id', PK_BIGINT, autoincrement=True, nullable=False),
        sa.Column('action', sa.String(32), nullable=False),
        sa.Column('source_table', sa.String(64), nullable=False, server_default='psidata'),
        sa.Column('target_table', sa.String(64), nullable=False, server_default=''),
        sa.Column('msk', sa.String(50), nullable=True),
        sa.Column('measure_id', sa.Integer(), nullable=True),
        sa.Column('n_numbers', sa.String(500), nullable=False, server_default=''),
        sa.Column('rows_main', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('rows_temp', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('operator', sa.String(128), nullable=False, server_default=''),
        sa.Column('action_date', sa.DateTime(), server_default=sa.func.current_timestamp(), nullable=False),
        sa.Column('status', sa.String(32), nullable=False, server_default='completed'),
        sa.Column('restored', sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column('restored_at', sa.DateTime(), nullable=True),
        sa.Column('restored_by', sa.String(128), nullable=True),
        sa.Column('notes', sa.Text(), nullable=False, server_default=''),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_psidata_actions_log_action', 'psidata_actions_log', ['action'])
    op.create_index('ix_psidata_actions_log_action_date', 'psidata_actions_log', ['action_date'])

    op.create_table(
        'psidata_deleted_resonators_log',
        sa.Column('id', PK_BIGINT, autoincrement=True, nullable=False),
        sa.Column('measure_id', sa.Integer(), nullable=True),
        sa.Column('msk', sa.String(64), nullable=False, server_default=''),
        sa.Column('n_number', sa.String(64), nullable=False, server_default=''),
        sa.Column('operator', sa.String(128), nullable=False, server_default=''),
        sa.Column('deleted_at', sa.DateTime(), server_default=sa.func.current_timestamp(), nullable=False),
        sa.Column('restored', sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column('restored_at', sa.DateTime(), nullable=True),
        sa.Column('restored_by', sa.String(128), nullable=True),
        sa.Column('row_data', sa.Text(), nullable=False, server_default=''),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_psidata_deleted_resonators_log_measure_id', 'psidata_deleted_resonators_log', ['measure_id'])
    op.create_index('ix_psidata_deleted_resonators_log_n_number', 'psidata_deleted_resonators_log', ['n_number'])

    op.create_table(
        'psi_protokol_archive',
        sa.Column('id', PK_BIGINT, autoincrement=True, nullable=False),
        sa.Column('Measure_Protokol_ID', sa.Integer(), nullable=False),
        sa.Column('Measure_ID', sa.Integer(), nullable=False),
        sa.Column('N', sa.String(64), nullable=False, server_default=''),
        sa.Column('MSK', sa.String(64), nullable=False, server_default=''),
        sa.Column('Spc', sa.String(255), nullable=False, server_default=''),
        sa.Column('Date', sa.String(50), nullable=False, server_default=''),
        sa.Column('File', sa.String(255), nullable=False, server_default=''),
        sa.Column('F', sa.Float(), nullable=False, server_default='0'),
        sa.Column('Fs_Ppm', sa.Float(), nullable=False, server_default='0'),
        sa.Column('FL_Ppm', sa.Float(), nullable=False, server_default='0'),
        sa.Column('Fmax', sa.Float(), nullable=False, server_default='0'),
        sa.Column('Fmin', sa.Float(), nullable=False, server_default='0'),
        sa.Column('Fptp', sa.Float(), nullable=False, server_default='0'),
        sa.Column('Slope', sa.Float(), nullable=False, server_default='0'),
        sa.Column('Mono', sa.Float(), nullable=False, server_default='0'),
        sa.Column('MonoT', sa.Float(), nullable=False, server_default='0'),
        sa.Column('TurnOver_1', sa.Float(), nullable=False, server_default='0'),
        sa.Column('R', sa.Float(), nullable=False, server_default='0'),
        sa.Column('Q', sa.Float(), nullable=False, server_default='0'),
        sa.Column('C0', sa.Float(), nullable=False, server_default='0'),
        sa.Column('Cq', sa.Float(), nullable=False, server_default='0'),
        sa.Column('L', sa.Float(), nullable=False, server_default='0'),
        sa.Column('Rb', sa.Float(), nullable=False, server_default='0'),
        sa.Column('Rc_Rb', sa.Float(), nullable=False, server_default='0'),
        sa.Column('extr_1', sa.Float(), nullable=False, server_default='0'),
        sa.Column('extr_2', sa.Float(), nullable=False, server_default='0'),
        sa.Column('Spur', sa.Float(), nullable=False, server_default='0'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_psi_protokol_archive_Measure_Protokol_ID', 'psi_protokol_archive', ['Measure_Protokol_ID'])
    op.create_index('ix_psi_protokol_archive_Measure_ID', 'psi_protokol_archive', ['Measure_ID'])
    op.create_index('ix_psi_protokol_archive_N', 'psi_protokol_archive', ['N'])


def downgrade() -> None:
    op.drop_index('ix_psi_protokol_archive_N', table_name='psi_protokol_archive')
    op.drop_index('ix_psi_protokol_archive_Measure_ID', table_name='psi_protokol_archive')
    op.drop_index('ix_psi_protokol_archive_Measure_Protokol_ID', table_name='psi_protokol_archive')
    op.drop_table('psi_protokol_archive')
    op.drop_index('ix_psidata_deleted_resonators_log_n_number', table_name='psidata_deleted_resonators_log')
    op.drop_index('ix_psidata_deleted_resonators_log_measure_id', table_name='psidata_deleted_resonators_log')
    op.drop_table('psidata_deleted_resonators_log')
    op.drop_index('ix_psidata_actions_log_action_date', table_name='psidata_actions_log')
    op.drop_index('ix_psidata_actions_log_action', table_name='psidata_actions_log')
    op.drop_table('psidata_actions_log')
