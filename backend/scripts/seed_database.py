"""Database seeding script for initial series data."""

import asyncio
import sys
from pathlib import Path

# Add backend to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import async_session_factory
from app.db.models import Series, Grade
from app.repositories import SeriesRepository, GradeRepository


# Series definitions with correct Vietnamese names
SERIES_DATA = [
    {
        "code": "HTLT",
        "name": "Hành Trình Lý Tưởng Tuổi trẻ Việt Nam",
        "description": "Bộ sách giáo dục lý tưởng cách mạng và truyền thống yêu nước cho tuổi trẻ Việt Nam.",
        "grades": list(range(1, 13)),  # Grades 1-12
    },
    {
        "code": "SĐ",
        "name": "Sống đẹp theo gương bác Hồ",
        "description": "Bộ sách giáo dục đạo đức, lối sống theo tấm gương đạo đức Hồ Chí Minh.",
        "grades": list(range(1, 13)),  # Grades 1-12
    },
    {
        "code": "TTNT",
        "name": "Trí tuệ nhân tạo",
        "description": "Bộ sách giáo dục về trí tuệ nhân tạo và công nghệ số.",
        "grades": list(range(1, 13)),  # Grades 1-12
    },
    {
        "code": "VHNT",
        "name": "Văn hóa - Nghệ Thuật",
        "description": "Bộ sách giáo dục về văn hóa và nghệ thuật Việt Nam.",
        "grades": list(range(1, 13)),  # Grades 1-12
    },
]


async def seed_series(session: AsyncSession) -> None:
    """Seed series data."""
    series_repo = SeriesRepository(session)
    grade_repo = GradeRepository(session)

    for series_data in SERIES_DATA:
        # Check if series already exists
        existing = await series_repo.get_by_code(series_data["code"])

        if existing:
            print(f"Series '{series_data['code']}' already exists, skipping...")
            continue

        # Create series
        series = await series_repo.create({
            "code": series_data["code"],
            "name": series_data["name"],
            "description": series_data["description"],
        })
        print(f"Created series: {series_data['code']} - {series_data['name']}")

        # Create grades for this series
        for grade_num in series_data["grades"]:
            grade_name = f"Lớp {grade_num}"
            await grade_repo.create({
                "series_id": series.id,
                "grade_number": grade_num,
                "name": grade_name,
                "description": f"{series_data['name']} - {grade_name}",
            })

        print(f"  Created {len(series_data['grades'])} grades for {series_data['code']}")

    await session.commit()


async def main():
    """Main seeding function."""
    print("Starting database seeding...")
    print("=" * 50)

    async with async_session_factory() as session:
        await seed_series(session)

    print("=" * 50)
    print("Database seeding completed!")


if __name__ == "__main__":
    asyncio.run(main())
