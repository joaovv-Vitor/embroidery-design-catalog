from functools import lru_cache

from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncEngine

from app.core.config import BACKEND_DIR


@lru_cache
def expected_migration_heads() -> frozenset[str]:
    config = Config(str(BACKEND_DIR / "alembic.ini"))
    config.set_main_option(
        "script_location",
        str(BACKEND_DIR / "alembic"),
    )
    return frozenset(ScriptDirectory.from_config(config).get_heads())


async def database_schema_is_current(engine: AsyncEngine) -> bool:
    try:
        async with engine.connect() as connection:
            result = await connection.execute(text("SELECT version_num FROM alembic_version"))
            current_revisions = frozenset(result.scalars())
    except SQLAlchemyError:
        return False

    return current_revisions == expected_migration_heads()
