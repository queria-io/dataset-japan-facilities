import io
import json
import unittest
from pathlib import Path
from unittest.mock import patch

import duckdb
import jinja2

from models.food.intermediate import int_geocode
from pipelines import geocode


class GeocodeTest(unittest.TestCase):
    @patch.dict("os.environ", {"QUERIA_GEOCODE_OFFLINE": "1"})
    def test_offline(self):
        with patch.object(geocode, "request") as request:
            rows = geocode.geocode(["a", "b"])
            request.assert_not_called()
            self.assertEqual(rows.schema, geocode.SCHEMA)
            self.assertEqual(rows["address"].to_pylist(), ["a", "b"])
            self.assertEqual(rows["latitude"].null_count, 2)

    @patch.object(geocode.queria_token, "geocoder_token", lambda: "test", create=True)
    @patch("pipelines.geocode.time.sleep")
    def test_retry_and_batch_size(self, sleep):
        addresses = [f"○○市中央{i}" for i in range(26)]
        sizes = []

        def respond(req, timeout):
            chunk = json.loads(req.data)["addresses"]
            self.assertEqual(req.get_header("Authorization"), "Bearer test")
            sizes.append(len(chunk))
            if len(sizes) == 1:
                raise TimeoutError()
            return io.BytesIO(
                json.dumps({"results": [{"address": a, "results": []} for a in chunk]}).encode()
            )

        with patch("shared.fetch.urlopen", side_effect=respond), patch.object(geocode, "WORKERS", 1):
            result = geocode.geocode(addresses)
        self.assertEqual(sizes, [25, 25, 1])
        self.assertEqual(result["address"].to_pylist(), addresses)

    @patch.object(geocode.queria_token, "geocoder_token", lambda: "test", create=True)
    @patch("pipelines.geocode.time.sleep")
    def test_failure_limit(self, sleep):
        def batch(chunk):
            if chunk[0] == "0":
                raise TimeoutError()
            return [{"address": a} for a in chunk]

        addresses = [str(i) for i in range(500)]
        with patch.object(geocode, "batch", batch):
            self.assertEqual(geocode.geocode(addresses).num_rows, 500)
            with self.assertRaisesRegex(RuntimeError, "1/19"):
                geocode.geocode(addresses[:475])

    def test_levels_and_source_coordinates(self):
        db = duckdb.connect()
        self.addCleanup(db.close)
        db.execute("load spatial")
        db.execute("""
            create table raw_permit as select '奈良県' prefecture, '奈良市' city, null city_raw,
              i::varchar as name, null name_kana, null::varchar business_type,
              case when i <= 2 then '中央' when i < 8 then '町' || i end as address,
              case when i=0 then '34' end lat, case when i=0 then '135' end lng,
              null geocoding_level, null phone, null license_no, null license_date, null expire_date,
              '市' sources, 'CC BY' licenses, null closed_date, null source_url, null fetched_at
            from range(9) t(i)
        """)
        macros = Path("macros/jff.sql").read_text()

        def render(path):
            return jinja2.Template(macros + Path(path).read_text()).render(ref=lambda name: name)

        db.execute("create table stg_permit as " + render("models/food/stg/stg_permit.sql"))
        self.assertEqual(
            db.sql("select name from stg_permit where geocode_address is null order by name").fetchall(),
            [("0",), ("8",)],
        )
        levels = {
            "中央": "chome",
            "町3": "city",
            "町4": "prefecture",
            "町5": "land_number",
            "町6": "unknown",
            "町7": "parent_land_number",
        }

        def stub(addresses):
            self.assertCountEqual(addresses, ["奈良県奈良市" + k for k in levels])
            return geocode.pa.Table.from_pylist(
                [
                    {
                        "address": a,
                        "latitude": 35.0,
                        "longitude": 139.0,
                        "coordinates_level": levels[a.removeprefix("奈良県奈良市")],
                        "match_level": "residence_number",
                    }
                    for a in addresses
                ],
                schema=geocode.SCHEMA,
            )

        with patch.object(geocode, "geocode", stub):
            db.register("int_geocode", int_geocode.model(type("DBT", (), {"ref": db.table}), db))
        db.execute("create table permit as " + render("models/food/mart/permit.sql"))
        self.assertEqual(
            db.sql("select lat, lon, geocoding_level from permit order by name").fetchall(),
            [
                (34, 135, None),
                (35, 139, 3),
                (35, 139, 3),
                (None, None, None),
                (None, None, None),
                (35, 139, 8),
                (None, None, None),
                (35, 139, 8),
                (None, None, None),
            ],
        )
