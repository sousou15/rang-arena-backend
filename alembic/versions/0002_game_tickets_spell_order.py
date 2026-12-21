"""Game tickets and fixed Godot spell order

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-21 22:00:00
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = '0002'
down_revision: Union[str, Sequence[str], None] = '0001'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

# Frozen copy of the V0.4 catalogue: a migration must not depend on later code.
CLASSES = {
    "flambeur": ["flambade", "sang_brulant", "aura_sang", "ruee", "rage", "fournaise"],
    "lieur": ["eclat", "grace", "rayon", "halo", "lueur", "jugement"],
    "siphon": ["ponction", "aspiration", "carapace", "onde", "etau", "garde"],
    "lumpen": ["dard", "bave", "peau", "miasmes", "venin", "crachat"],
    "farba": ["chaos", "dissonance", "pesanteur", "echo", "distorsion", "voile"],
}


def upgrade() -> None:
    op.create_table('game_tickets',
    sa.Column('digest', sa.String(length=64), nullable=False),
    sa.Column('account_id', sa.Uuid(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('expires_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('used_at', sa.DateTime(timezone=True), nullable=True),
    sa.ForeignKeyConstraint(['account_id'], ['accounts.id'], name=op.f('fk_game_tickets_account_id_accounts'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('digest', name=op.f('pk_game_tickets'))
    )
    op.create_index(op.f('ix_game_tickets_account_id'), 'game_tickets', ['account_id'], unique=False)
    op.create_index(op.f('ix_game_tickets_expires_at'), 'game_tickets', ['expires_at'], unique=False)

    # V0.5 accepted any order of the ten spells. V0.6 uses the fixed Godot order:
    # class spells in catalogue order, then the common spells in their chosen order.
    connection = op.get_bind()
    characters = sa.table(
        'characters',
        sa.column('id', sa.Uuid()),
        sa.column('class_id', sa.String()),
        sa.column('spells', postgresql.JSONB()),
    )
    for row in connection.execute(sa.select(characters.c.id, characters.c.class_id, characters.c.spells)):
        class_spells = CLASSES.get(row.class_id)
        if class_spells is None:
            continue
        commons = [spell for spell in row.spells if spell not in class_spells]
        ordered = [*class_spells, *commons]
        if ordered != row.spells:
            connection.execute(
                characters.update().where(characters.c.id == row.id).values(spells=ordered)
            )


def downgrade() -> None:
    # The fixed order is also valid for V0.5: spells are left as they are.
    op.drop_index(op.f('ix_game_tickets_expires_at'), table_name='game_tickets')
    op.drop_index(op.f('ix_game_tickets_account_id'), table_name='game_tickets')
    op.drop_table('game_tickets')
