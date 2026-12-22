"""Build のログに取得元別の座標・施設情報・許可区分の件数を出す。"""

import duckdb

with duckdb.connect("target/japan_facilities.duckdb", read_only=True) as db:
    for row in db.execute("""
        select source, count(*),
            count(geometry) filter (geocoding_level = 3),
            count(geometry) filter (geocoding_level = 8),
            count(geometry) filter (geocoding_level is null),
            count(geometry) filter (geocoding_level not in (3, 8)),
            count(geometry), count(*) - count(geometry),
            count(address), count(name),
            countif(permit_type = '許可'), countif(permit_type = '届出'), source_url
        from food.permit
        group by grouping sets ((source), (source, source_url))
        having grouping(source_url) = 1 or count(permit_type) > 0
        order by source, source_url
    """).fetchall():
        if row[-1] is None:
            print("coverage", *row[:-1], sep="|")
        else:
            print("file", *row, sep="|")
