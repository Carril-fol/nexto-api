"""Delete bucket PDFs that have no curriculum row.

They appear when the commit fails after the upload, or when deleting a user's files fails.
Dry run by default; schedule it (cron, platform job) with --delete:

    uv run python -m tracker.curriculums.cleanup [--delete]
"""

import argparse
import asyncio
import logging
from datetime import UTC, datetime, timedelta

from tracker.curriculums.repository import CurriculumsRepository
from tracker.shared.core.database import AsyncSessionLocal, engine
from tracker.shared.infrastructure.storage import delete_file, list_files

# A fresh upload has no row until its request commits; give it time before calling it orphan
MIN_AGE = timedelta(hours=1)

logger = logging.getLogger(__name__)


def find_orphans(objects: list[dict], known_keys: set[str], now: datetime) -> list[str]:
    return [
        obj["Key"]
        for obj in objects
        if obj["Key"] not in known_keys and obj["LastModified"] < now - MIN_AGE
    ]


async def cleanup(delete: bool) -> list[str]:
    async with AsyncSessionLocal() as db:
        known_keys = await CurriculumsRepository(db).get_all_file_keys()
    objects = await list_files()
    orphans = find_orphans(objects, known_keys, datetime.now(UTC))

    # A wrong DATABASE_URL (empty DB) would flag every file: never wipe the whole bucket
    if delete and orphans and len(orphans) == len(objects):
        raise RuntimeError(f"All {len(objects)} files look orphaned; refusing. Check DATABASE_URL")

    for key in orphans:
        logger.info("%s %s", "Deleting" if delete else "Would delete", key)
        if delete:
            await delete_file(key)
    logger.info("%d orphan files of %d in the bucket", len(orphans), len(objects))
    return orphans


async def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--delete", action="store_true", help="delete them (default: dry run)")
    args = parser.parse_args()
    try:
        await cleanup(args.delete)
    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
