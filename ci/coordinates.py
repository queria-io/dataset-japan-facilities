"""Build のログに取得元別の座標の件数だけを出す。"""

import duckdb

with duckdb.connect("target/japan_facilities.duckdb", read_only=True) as db:
    for row in db.execute("""
        select source, count(*),
            count(geometry) filter (geocoding_level = 3),
            count(geometry) filter (geocoding_level = 8),
            count(geometry) filter (geocoding_level is null),
            count(geometry) filter (geocoding_level not in (3, 8)),
            count(geometry), count(*) - count(geometry)
        from food.permit
        group by source order by source
    """).fetchall():
        print("coverage", *row, sep="|")
