"""
Alembic migration environment for VitalSense
-------------------------------------------

Key points
* Loads DATABASE_URL from backend.database.
* Turns on batch mode automatically for SQLite so ALTER-table ops work.
* Sets compare_type=True so Alembic notices column-type changes.
"""

from __future__ import annotations

from logging.config import fileConfig
from typing import Any, Dict

from alembic import context
from sqlalchemy import engine_from_config, pool

from backend.database import DATABASE_URL
from backend.models import Base

# --------------------------------------------------------------------------- #
# Alembic config & logging                                                    #
# --------------------------------------------------------------------------- #
config = context.config
config.set_main_option("sqlalchemy.url", DATABASE_URL)

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata


# --------------------------------------------------------------------------- #
# Helpers                                                                     #
# --------------------------------------------------------------------------- #
def _configure_opts(connection) -> Dict[str, Any]:
    """Common kwargs for context.configure."""
    opts: Dict[str, Any] = {
        "connection": connection,
        "target_metadata": target_metadata,
        "compare_type": True,
    }
    # SQLite needs batch mode
    if connection.dialect.name == "sqlite":
        opts["render_as_batch"] = True
    return opts


# --------------------------------------------------------------------------- #
# Offline & online migration runners                                          #
# --------------------------------------------------------------------------- #
def run_migrations_offline() -> None:
    """Generate SQL script without a DB connection (rare)."""
    url = config.get_main_option("sqlalchemy.url")
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        compare_type=True,
        render_as_batch=True,  # safe for all dialects
        dialect_opts={"paramstyle": "named"},
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """Run migrations with a live connection."""
    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )

    with connectable.connect() as connection:
        context.configure(**_configure_opts(connection))
        with context.begin_transaction():
            context.run_migrations()


# --------------------------------------------------------------------------- #
# Entrypoint                                                                  #
# --------------------------------------------------------------------------- #
if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
