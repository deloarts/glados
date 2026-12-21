"""rename the seaweedfs storage provider to s3

Revision ID: 40d7e2d28448
Revises: a6945dbd9cfe
Create Date: 2026-12-20 16:00:00.000000

The storage connection now comes from the env, and the S3 adapter serves any
S3 service, so the provider value seaweedfs, which named the bundled
SeaweedFS, becomes s3. The S3 connection columns of admin_storage_settings
stay: the startup check compares them with the env once, and a later
revision drops them. Any other value is left as it is; the startup check
refuses a provider it does not know, such as azure, without changing data.

Downgrade turns s3 back into seaweedfs, which earlier code treated the same
way through one S3 adapter.
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "40d7e2d28448"
down_revision: str | None = "a6945dbd9cfe"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_TABLE = "admin_storage_settings"

_storage = sa.table(_TABLE, sa.column("provider", sa.String))


def _rename(old: str, new: str) -> None:
    if not sa.inspect(op.get_bind()).has_table(_TABLE):
        return
    op.execute(_storage.update().where(_storage.c.provider == old).values(provider=new))


def upgrade() -> None:
    _rename("seaweedfs", "s3")


def downgrade() -> None:
    _rename("s3", "seaweedfs")
