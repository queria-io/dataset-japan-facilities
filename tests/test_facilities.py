import csv
import io
import subprocess
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import call, patch
from zipfile import ZipFile

from pipelines import facilities, food


CITIES = [
    ("岐阜県", "", "郡上市"),
    ("長崎県", "", "大村市"),
    ("三重県", "", "四日市市"),
    ("東京都", "", "東村山市"),
    ("東京都", "", "渋谷区"),
    ("富山県", "中新川郡", "上市町"),
    ("石川県", "河北郡", "内灘町"),
    ("沖縄県", "", "沖縄市"),
    ("沖縄県", "", "宮古島市"),
    ("沖縄県", "中頭郡", "北谷町"),
    ("埼玉県", "", "鴻巣市"),
]


def setUpModule():
    facilities.municipalities.cache_clear()
    patcher = patch.object(facilities, "official_municipalities", return_value=CITIES)
    patcher.start()
    unittest.addModuleCleanup(patcher.stop)


@patch("pipelines.facilities.time.sleep")
@patch("pipelines.facilities.subprocess.run")
class ToyamaFetchTest(unittest.TestCase):
    url = "https://opdt.city.toyama.lg.jp/download/test.xlsx"

    def test_retries_from_scratch(self, run, sleep):
        buf = io.BytesIO()
        with ZipFile(buf, "w") as archive:
            archive.writestr("data", b"ok")
        body = buf.getvalue()
        responses = iter([(22, "500"), (22, "502"), (56, "200"), (0, "200"), (0, "200")])

        def download(args, **kwargs):
            code, status = next(responses)
            target = Path(args[args.index("--output") + 1])
            self.assertFalse(target.exists())
            target.write_bytes(body if run.call_count == 5 else body[:10])
            return subprocess.CompletedProcess(args, code, stdout=status)

        run.side_effect = download
        with self.assertLogs(level="WARNING"):
            self.assertEqual(facilities.fetch(self.url), body)
        self.assertEqual(sleep.call_args_list, [call(n) for n in (2, 5, 10, 20, 40)])

    def test_empty_response_stops_after_five_attempts(self, run, sleep):
        run.return_value = subprocess.CompletedProcess(["curl"], 52, stdout="000")
        with self.assertLogs(level="WARNING"), self.assertRaises(subprocess.CalledProcessError):
            facilities.fetch(facilities.REGISTERS["富山市食品営業許可施設"].url)
        self.assertEqual(run.call_count, 5)

    def test_does_not_retry_missing_file(self, run, sleep):
        run.return_value = subprocess.CompletedProcess(["curl"], 22, stdout="404")
        with self.assertRaises(subprocess.CalledProcessError):
            facilities.fetch(self.url)
        self.assertEqual(run.call_count, 1)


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
        self.assertEqual(len(sources), 27)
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

    def test_full_list_links(self):
        cases = {
            "岐阜県食品営業許可施設情報": (
                '<a href="/resource/download/202603syokuhin.csv">月別</a>'
                '<a href="/resource/download/20260331syokuhin.csv">年度末</a>',
                "/download/20260331syokuhin.csv",
            ),
            "川崎市食品営業許可施設情報": (
                '<a href="new.csv">食品営業許可新規施設一覧（11月）</a>'
                '<a href="all.csv"><img alt="">食品営業許可施設一覧（11月末）</a>',
                "/all.csv",
            ),
        }
        for source, (html, path) in cases.items():
            with self.subTest(source=source), patch.object(facilities, "fetch", return_value=html.encode()):
                (url,) = facilities.files(source, facilities.REGISTERS[source])
                self.assertTrue(url.endswith(path))

    def test_reject_multiple_snapshots(self):
        source = "長崎県 食品営業許可一覧"
        spec = facilities.REGISTERS[source]
        with (
            patch.dict(facilities.REGISTERS, {source: spec}, clear=True),
            patch.object(facilities, "files", return_value=["old.xlsx", "new.xlsx"]),
            self.assertRaises(ValueError),
        ):
            list(facilities.municipal_rows())

    def test_fukui_all_categories(self):
        spec = facilities.REGISTERS["福井県食品営業許可取得施設"]
        body = (
            "営業種別・業種,施設名,施設住所,施設・電話番号,許可番号,許可日,有効期限日,営業者氏名\n"
            "菓子製造業,北店,○○市中央,222,001,R7.1.2,R13.3.31,営業者甲\n"
        ).encode("cp932")
        (row,) = facilities.records(body, spec.url, spec)
        self.assertEqual((row["name"], row["license_date"], row["expire_date"]), ("北店", "2025-01-02", "2031-03-31"))
        self.assertNotIn("営業者甲", row.values())

    def test_fukui_repeated_address(self):
        spec = facilities.REGISTERS["福井県食品営業許可取得施設"]
        header = list(spec.columns.values())
        for address, expected in [
            ("福井県○○市中央1丁目○○市中央1丁目2-3", "福井県○○市中央1丁目2-3"),
            ("福井県○○市中央福井県○○市中央2-3", "福井県○○市中央2-3"),
            ("福井県○○市中央2-3", "福井県○○市中央2-3"),
            ("県下一円", "県下一円"),
        ]:
            with self.subTest(address=address):
                values = [address if h == "施設住所" else "" for h in header]
                (row,) = facilities.read_sheet(iter([header, values]), spec)
                self.assertEqual(row["address"], expected)

    def test_akita_excel_dates(self):
        spec = facilities.REGISTERS["秋田市食品営業許可施設一覧"]
        sheet = [
            ["営業所名", "営業所住所", "営業所電話番号", "申請者名", "指令番号", "業種名", "許可年月日", "許可期間（満了）"],
            ["北店", "○○市中央", "222", "営業者甲", "001", "飲食店営業", 45958, 45959],
        ]
        (row,) = facilities.read_sheet(iter(sheet), spec)
        self.assertEqual((row["license_date"], row["expire_date"]), ("2025-10-28", "2025-10-29"))
        self.assertNotIn("営業者甲", row.values())

    def test_kanagawa_dates_and_facility_phone(self):
        self.assertEqual(facilities.as_date("令和8年11月1日"), "2026-11-01")
        source = next(s for s in facilities.REGISTERS if s.startswith("横須賀市"))
        sheet = [
            ["営業所名称", "営業所所在地", "業種", "許可番号", "初施行日", "営業所電話番号", "営業者電話番号"],
            ["北店", "○○市中央", "飲食店営業", "001", "2026/11/1 0:00", "222", "111"],
        ]
        (row,) = facilities.read_sheet(iter(sheet), facilities.REGISTERS[source])
        self.assertEqual((row["phone"], row["license_date"]), ("222", "2026-11-01"))
        self.assertNotIn("111", row.values())

    def test_toyama_unquoted_commas(self):
        spec = facilities.REGISTERS["富山県食品営業許可施設一覧"]
        header = (
            "法人区分,施設屋号,施設郵便番号,施設都道府県,施設市町村,施設住所１,施設住所２,"
            "施設電話番号,許可番号,枝番,業種名,細分類名,新規許可日,許可開始日,許可終了日,廃止日,抹消日\n"
        )
        tail = ",,222,001,1,飲食店営業,,,20261101,20310331,,\n"
        body = header + "1,北,店,000-0000,富山県,○○市,中央" + tail + "1,南店,000-0000,富山県,○○市,中央,別館" + tail
        a, b = facilities.records(body.encode(), spec.url, spec)
        self.assertEqual((a["name"], b["address"], b["license_no"]), ("北,店", "○○市 中央,別館", "001"))
        with self.assertRaises(ValueError):
            list(facilities.records(body.replace("富山県", "不明").encode(), spec.url, spec))

    def test_municipality_matches_official_names(self):
        for prefecture, city in [
            ("岐阜県", "郡上市"),
            ("長崎県", "大村市"),
            ("三重県", "四日市市"),
            ("東京都", "東村山市"),
            ("富山県", "上市町"),
        ]:
            for prefix in ("", prefecture):
                with self.subTest(city=city, prefix=prefix):
                    row = {"address": prefix + city + "中央"}
                    self.assertEqual(facilities.municipality(prefecture + "食品営業許可", prefecture, row), city)

    def test_municipality_prefers_facility_column_and_handles_county(self):
        source = "沖縄県食品営業許可・届出"
        row = {"city_raw": "中頭郡北谷町", "address": "沖縄県沖縄市"}
        self.assertEqual(facilities.municipality(source, "沖縄県", row), "北谷町")
        for address, expected in [
            ("沖縄県 中頭郡 北谷町", "北谷町"),
            ("宮古保健所管内　（宮古島市）", "宮古島市"),
            ("宮古保健所管内　宮古島市", "宮古島市"),
            ("○○市", "不明"),
            ("", "不明"),
        ]:
            with self.subTest(address=address):
                row = {"city_raw": "", "address": address}
                self.assertEqual(facilities.municipality(source, "沖縄県", row), expected)

    def test_municipality_matches_prefecture_and_former_village(self):
        self.assertEqual(facilities.municipality("岐阜県台帳", "岐阜県", {"address": "大村市"}), "不明")
        self.assertEqual(facilities.municipality("埼玉県台帳", "埼玉県", {"address": "埼玉県北埼玉郡川里村"}), "鴻巣市")
        row = {"address": "石川県河北郡内灘町"}
        prefecture = facilities.facility_prefecture("富山県", row)
        self.assertEqual(prefecture, "石川県")
        self.assertEqual(facilities.municipality("富山県台帳", prefecture, row), "内灘町")

    def test_shibuya_reads_city_raw_after_csv_generation(self):
        source = "東京都渋谷区食品等営業許可・届出一覧"
        spec = facilities.REGISTERS[source]
        body = (
            "施設名称,施設所在地_連結表記,施設所在地_市区町村,営業の種類もしくは営業の形態,"
            "許可番号,許可決定日,許可満了日,廃業日,施設電話番号,緯度,経度\n"
            "北店,中央,東京都渋谷区,飲食店営業,001,2024/11/1,2030/11/30,2026/10/1,,,\n"
        ).encode()
        with (
            patch.dict(facilities.REGISTERS, {source: spec}, clear=True),
            patch.object(facilities, "fetch", side_effect=[b'\xef\xbb\xbf {"status":"InProgress"}', body]),
            patch.object(facilities.time, "sleep"),
        ):
            (row,) = facilities.municipal_rows()
        self.assertEqual((row["city_raw"], row["city"]), ("東京都渋谷区", "渋谷区"))
        self.assertEqual((row["expire_date"], row["closed_date"]), ("2030-11-30", "2026-10-01"))

    def test_register_retries_invalid_header_once(self):
        spec = facilities.Register("https://example.org/data.csv", "東京都", "CC BY", {"name": "施設名称", "address": "住所"})
        with (
            patch.object(facilities, "fetch", side_effect=[b"<html>", "施設名称,住所\n北店,中央\n".encode()]),
            patch.object(facilities.time, "sleep"),
        ):
            self.assertEqual(list(facilities.register_records("台帳", spec.url, spec)), [{"name": "北店", "address": "中央"}])
        with (
            patch.object(facilities, "fetch", return_value="施設名,住所\n".encode()),
            patch.object(facilities.time, "sleep"),
            self.assertRaisesRegex(facilities.MissingHeader, "台帳.*施設名称"),
        ):
            list(facilities.register_records("台帳", spec.url, spec))

    def test_shibuya_ward(self):
        source = "東京都渋谷区食品等営業許可・届出一覧"
        self.assertEqual(facilities.municipality(source, "東京都", {}), "渋谷区")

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
            "許可年月日,許可開始日,許可満了日,廃業年月日,施設電話番号,経度,緯度\n"
            "北店,,○○市中央,○○市,飲食店営業,001,,2024/6/1,,2026/9/30,,131.5,33.2\n"
        ).encode("utf-8-sig")
        (row,) = facilities.records(body, spec.url, spec)
        self.assertEqual((row["license_date"], row["closed_date"], row["lat"], row["lng"]), ("2024-06-01", "2026-09-30", "33.2", "131.5"))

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
