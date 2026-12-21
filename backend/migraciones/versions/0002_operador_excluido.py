"""Conserva la exclusión del operador anterior hasta la siguiente asignación (RN-05)."""

from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        "ALTER TABLE crm.conversacion ADD COLUMN operador_excluido_id "
        "integer REFERENCES crm.usuario(id) ON DELETE SET NULL"
    )


def downgrade() -> None:
    op.execute("ALTER TABLE crm.conversacion DROP COLUMN operador_excluido_id")
