import csv
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from pipelines import facilities, food


class FacilityTest(unittest.TestCase):
    def test_blank_name_when_it_holds_the_operator(self):
        header = ["name", "name_kana", "address", "sources"]
        blanked = sorted(food.OPERATOR_IN_NAME)
        with TemporaryDirectory(dir=".") as tmp:
            src, dst = Path(tmp) / "in.csv", Path(tmp) / "out.csv"
            with src.open("w", newline="") as fh:
                writer = csv.writer(fh)
                writer.writerow(header)
                for source in [*blanked, "対象外"]:
                    writer.writerow(["営業者甲", "エイギョウシャ", "○○市中央", source])
            with patch.object(food, "municipal_rows", return_value=[]):
                food.combine(src, dst, "2026-12-27")
            with dst.open(newline="") as fh:
                *rows, other = csv.DictReader(fh)
        self.assertEqual([r["sources"] for r in rows], blanked)
        for r in rows:
            self.assertEqual((r["name"], r["name_kana"], r["address"]), ("", "", "○○市中央"))
        self.assertEqual((other["name"], other["name_kana"]), ("営業者甲", "エイギョウシャ"))

    def test_replace_all_direct_sources(self):
        sources = list(facilities.REGISTERS)
        self.assertEqual(len(sources), 18)
        header = [
            "sources",
            "licenses",
            "name",
            "address",
            "business_type",
            "license_no",
            "license_date",
            "expire_date",
            "phone",
            "name_kana",
            "city",
            "city_raw",
            "prefecture",
            "lat",
            "lng",
            "geocoding_level",
        ]
        with TemporaryDirectory(dir=".") as tmp:
            src, dst = Path(tmp) / "in.csv", Path(tmp) / "out.csv"
            with src.open("w", newline="") as fh:
                writer = csv.DictWriter(fh, fieldnames=header)
                writer.writeheader()
                for source in [*sources, *sources, "対象外"]:
                    writer.writerow({"sources": source, "name": "集約版", "address": "集約版の住所"})
            direct = [
                {
                    "sources": s,
                    "name": "施設",
                    "address": "○○市",
                    "source_url": "https://example.org/list.csv",
                    "fetched_at": "2026-12-22",
                }
                for s in sources
            ]
            with patch.object(food, "municipal_rows", return_value=direct):
                food.combine(src, dst, "2026-12-21")
            with dst.open(newline="") as fh:
                other, *rows = csv.DictReader(fh)
            self.assertEqual(
                (other["sources"], other["source_url"], other["fetched_at"]),
                ("対象外", food.CSV_URL, "2026-12-21"),
            )
            self.assertCountEqual([r["sources"] for r in rows], sources)
            for r in rows:
                self.assertEqual((r["name"], r["address"], r["fetched_at"]), ("施設", "○○市", "2026-12-22"))
                self.assertNotEqual(r["source_url"], food.CSV_URL)

    def test_facility_columns_by_heading(self):
        spec = facilities.REGISTERS["高松市食品等営業許可施設一覧"]
        sheet = [
            [
                "営業者名",
                "施設所在地２",
                "施設名称２",
                "許可番号",
                "業種",
                "施設名称１",
                "営業者住所",
                "施設所在地１",
                "施設名称かな",
                "許可開始日",
                "許可終了日",
                "施設電話番号",
            ],
            [
                "営業者甲",
                "別館",
                "本店",
                "001",
                "菓子製造業",
                "テスト堂",
                "営業者宅",
                "○○市中央",
                "てすとどう",
                "R 3. 6. 2",
                "R9.6.30",
                "",
            ],
            ["営業者乙", "", "", "002", "飲食店営業", "", "営業者宅", "", "", "20230401", "2029/3/31", ""],
        ]
        a, b = facilities.read_sheet(iter(sheet), spec)
        self.assertEqual(
            a,
            {
                "name": "テスト堂本店",
                "address": "○○市中央 別館",
                "business_type": "菓子製造業",
                "license_no": "001",
                "license_date": "2021-06-02",
                "expire_date": "2027-06-30",
                "name_kana": "てすとどう",
                "phone": "",
            },
        )
        self.assertEqual((b["name"], b["address"], b["license_date"]), ("", "", "2023-04-01"))

    def test_notification(self):
        spec = facilities.REGISTERS["大分市食品営業許可・届出施設一覧"]
        sheet = [
            [
                "届出管理№",
                "業種名",
                "営業所屋号",
                "営業所カナ屋号",
                "営業所住所１",
                "営業所住所２",
                "営業所電話番号",
                "届出者氏名",
                "届出者住所１",
                "届出日",
            ],
            ["123", "販売業", "北店", "", "○○市北", "", "", "営業者", "営業者宅", "R8.5.1"],
        ]
        (row,) = facilities.read_sheet(iter(sheet), spec)
        self.assertEqual((row["name"], row["address"], row["license_date"]), ("北店", "○○市北", "2026-05-01"))
        self.assertNotIn("license_no", row)

    def test_merged_address(self):
        spec = facilities.REGISTERS["富山市食品営業許可施設"]
        sheet = [
            [
                "営業者住所",
                None,
                "施設住所",
                None,
                None,
                None,
                "営業の種類",
                "許可番号",
                "施設名",
                "許可年月日",
                "許可満了日",
            ],
            ["営業者宅", "建物", "○○市", "中央", "一丁目", "別館", "飲食店営業", "1", "店舗", "", ""],
            [],
        ]
        (row,) = facilities.read_sheet(iter(sheet), spec)
        self.assertEqual(row["address"], "○○市中央一丁目別館")

    def test_oita_prefecture_coordinates(self):
        spec = facilities.REGISTERS["大分県食品営業許可施設一覧"]
        body = (
            "施設名称,施設名称_カナ,所在地_連結表記,施設所在地_市区町村,営業の種類,許可番号,"
            "許可年月日,許可開始日,許可満了日,施設電話番号,経度,緯度\n"
            "北店,,○○市中央,○○市,飲食店営業,001,,2024/6/1,,,131.5,33.2\n"
        ).encode("utf-8-sig")
        (row,) = facilities.records(body, spec.url, spec)
        self.assertEqual((row["license_date"], row["lat"], row["lng"]), ("2024-06-01", "33.2", "131.5"))

    def test_koshigaya_facility_only(self):
        spec = facilities.REGISTERS["越谷市食品営業許可・届出施設一覧"]
        sheet = [
            ["申請者名", "申請者住所", "申請者電話番号", "業種", "屋号", "営業所所在地", "営業所電話番号",
             "許可番号", "許可年月日", "終了年月日"],
            ["営業者甲", "営業者宅", "111", "給食施設", "食堂", "○○市中央", "222", "001", "R3.6.1", ""],
        ]
        (row,) = facilities.read_sheet(iter(sheet), spec)
        self.assertEqual((row["name"], row["address"], row["phone"]), ("食堂", "○○市中央", "222"))
        self.assertFalse({"営業者甲", "営業者宅", "111"} & set(row.values()))

    def test_fujisawa_utf16_tsv(self):
        spec = facilities.REGISTERS["藤沢市食品営業許可施設一覧"]
        body = (
            "施行日\t営業所所在地2\t営業所名1\t営業所所在地1\t申請者名\t業種\t許可番号\t営業所電話番号1\n"
            "2026/09/01 0:00:00\t別館\t南店\t○○市中央\t営業者甲\t飲食店営業\t001\t\n"
        ).encode("utf-16")
        (row,) = facilities.records(body, spec.url, spec)
        self.assertEqual((row["name"], row["address"], row["license_date"]), ("南店", "○○市中央 別館", "2026-09-01"))
        self.assertNotIn("営業者甲", row.values())

    def test_saitama_xls_without_extension(self):
        spec = facilities.REGISTERS["埼玉県食品営業許可・届出施設一覧"]
        with patch.object(facilities.xlrd, "open_workbook") as book:
            sheet = book.return_value.sheet_by_index.return_value
            sheet.nrows = 3
            sheet.row_values.side_effect = [
                ["業種", "申請者_氏名", "許可番号", "施設_名称", "施設_電話番号", "開始年月日", "施設_所在地", "終了年月日"],
                ["飲食店営業", "営業者甲", "001", "本店", "", "R3.6.1", "", "R8.3.31"],
                ["米穀類販売業", "営業者乙", "002", "支店", "", "", "○○市中央", ""],
            ]
            a, b = facilities.records(bytes.fromhex("d0cf11e0a1b11ae1"), spec.url, spec)
        self.assertEqual((a["name"], a["address"], a["expire_date"]), ("本店", "", "2026-03-31"))
        self.assertEqual((b["license_no"], b["expire_date"]), ("002", ""))
        self.assertNotIn("営業者甲", a.values())

    def test_missing_heading(self):
        with self.assertRaises(ValueError):
            list(
                facilities.read_sheet(
                    iter([["申請者氏名", "申請者住所"]]), facilities.REGISTERS["青森市食品営業許可施設一覧"]
                )
            )

    def test_sasebo_selects_latest_pair_then_monthly(self):
        resources = [
            {"name": f"（令和{year}年4月末時点）法改正{kind}", "url": f"{year}{kind}"}
            for year in (8, 7)
            for kind in ("前", "後")
        ]
        resources.extend({"name": f"（令和８年{month}月分）", "url": str(month)} for month in (5, 4))
        self.assertEqual(facilities.sasebo_files(resources), ["8前", "8後", "5"])
