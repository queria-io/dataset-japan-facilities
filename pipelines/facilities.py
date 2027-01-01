"""自治体の食品営業許可・届出台帳から施設に関する列だけを読み取る。"""

import csv
import io
import json
import logging
import re
import subprocess
import time
import unicodedata
from dataclasses import dataclass
from datetime import date, datetime
from functools import cache
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import urljoin
from zipfile import is_zipfile
from zoneinfo import ZoneInfo

import duckdb
import openpyxl
import xlrd


@dataclass(frozen=True)
class Register:
    url: str
    prefecture: str
    license: str
    columns: dict[str, str]
    links: str = ""
    skip: int = 0
    extra: tuple[str, ...] = ()
    merged: tuple[str, int] | None = None
    single_file: bool = False


ADDRESS_CATALOG = "https://data.queria.io/datasets/queria/address_br/metadata.db"

REGISTERS = {
    "福井県食品営業許可取得施設": Register(
        "https://www.pref.fukui.lg.jp/doc/dx-suishin/opendata/list_11_d/fil/eigyoukyoka.csv",
        "福井県",
        "CC BY 4.0",
        {
            "name": "施設名",
            "address": "施設住所",
            "business_type": "営業種別・業種",
            "license_no": "許可番号",
            "license_date": "許可日",
            "expire_date": "有効期限日",
            "phone": "施設・電話番号",
        },
    ),
    "沖縄県食品営業許可・届出": Register(
        "https://data.bodik.jp/dataset/1491f4e0-4631-45c2-b5d9-ecbce3206a01/resource/9339840f-f0e7-4a03-b56c-56bf811410c1/download/1_suisyou_syokuhin-r7.csv",
        "沖縄県",
        "CC BY 4.0",
        {
            "name": "施設名称",
            "address": "所在地_連結表記",
            "business_type": "営業の種類",
            "license_no": "許可番号",
            "license_date": "許可年月日",
            "expire_date": "許可満了日",
            "closed_date": "廃業年月日",
            "phone": "施設電話番号",
            "name_kana": "施設名称_カナ",
            "city_raw": "施設所在地_市区町村",
        },
    ),
    "岐阜県食品営業許可施設情報": Register(
        "https://gifu-opendata.pref.gifu.lg.jp/dataset/c11222-058",
        "岐阜県",
        "CC BY 4.0",
        {
            "name": "屋号(漢字) 屋号２(漢字)",
            "address": "営業所住所",
            "business_type": "許可業種名",
            "license_no": "許可番号",
            "license_date": "現在の許可年月日",
            "expire_date": "現在の有効年月日",
            "phone": "営業所電話番号",
            "name_kana": "屋号(カナ)",
        },
        links=r'href="([^"]+/download/\d{8}syokuhin\.csv)"',
        single_file=True,
    ),
    "川崎市食品営業許可施設情報": Register(
        "https://www.city.kawasaki.jp/350/page/0000093741.html",
        "神奈川県",
        "CC BY 4.0",
        {
            "name": "営業所の名称",
            "address": "営業所の所在地 営業所の所在地方書",
            "business_type": "営業種目",
            "license_no": "許可番号",
            "license_date": "許可年月日",
            "phone": "営業所の電話番号",
        },
        links=r'href="([^"]+\.csv)"[^>]*>\s*(?:<img[^>]*>)?食品営業許可施設一覧（',
        single_file=True,
    ),
    "横須賀市 【横須賀市】食品営業許可施設公開情報 （食品営業許可を取得している全施設）": Register(
        "https://data.bodik.jp/api/3/action/package_show?id=3a1aaf46-e6ca-41fa-8977-3388f3b7e3ba",
        "神奈川県",
        "CC BY 4.0",
        {
            "name": "営業所名称",
            "address": "営業所所在地",
            "business_type": "業種",
            "license_no": "許可番号",
            "license_date": "初施行日",
            "phone": "営業所電話番号",
        },
        single_file=True,
    ),
    "秋田市食品営業許可施設一覧": Register(
        "https://www.city.akita.lg.jp/kurashi/kenko/1005368/1010019/1017339.html",
        "秋田県",
        "CC BY 4.0",
        {
            "name": "営業所名",
            "address": "営業所住所",
            "business_type": "業種名",
            "license_no": "指令番号",
            "license_date": "許可年月日",
            "expire_date": "許可期間（満了）",
            "phone": "営業所電話番号",
        },
        links=r'href="([^"]+/r\d+\.xlsx)"[^>]*>食品営業許可施設一覧',
        single_file=True,
    ),
    "大津市食品営業許可施設一覧": Register(
        "https://www.city.otsu.lg.jp/soshiki/021/1441/od/02594.html",
        "滋賀県",
        "CC BY 4.0",
        {
            "name": "施設名",
            "address": "施設所在地",
            "business_type": "業種",
            "license_no": "許可番号",
            "license_date": "許可開始年月日",
            "expire_date": "許可満了年月日",
        },
        links=r'href="([^"]+/od_\d+\.csv)"[^>]*>食品営業許可施設一覧',
        skip=1,
        single_file=True,
    ),
    "長崎県 食品営業許可一覧": Register(
        "https://data.bodik.jp/api/3/action/package_show?id=420000_foodbusinesslicense",
        "長崎県",
        "CC BY 4.0",
        {
            "name": "営業施設名称、屋号又は商号",
            "address": "営業施設所在地 営業施設方書",
            "business_type": "営業の種類",
            "license_date": "許可年月日",
            "expire_date": "許可満了日",
            "closed_date": "廃業年月日",
            "phone": "営業施設電話番号",
            "name_kana": "営業施設名称、屋号又は商号（フリガナ）",
        },
        single_file=True,
    ),
    "東京都渋谷区食品等営業許可・届出一覧": Register(
        "https://city-shibuya-data.opendata.arcgis.com/api/download/v1/items/e68f41ebfa5f4ea490ca9af701d44e02/csv?layers=0",
        "東京都",
        "CC BY",
        {
            "name": "施設名称",
            "address": "施設所在地_連結表記",
            "city_raw": "施設所在地_市区町村",
            "business_type": "営業の種類もしくは営業の形態",
            "license_no": "許可番号",
            "license_date": "許可決定日",
            "expire_date": "許可満了日",
            "closed_date": "廃業日",
            "phone": "施設電話番号",
            "lat": "緯度",
            "lng": "経度",
        },
    ),
    "富山県食品営業許可施設一覧": Register(
        "https://toyama-pref.box.com/shared/static/1t6074lluawpua1u5jhx1yeaynb48rle.csv",
        "富山県",
        "CC0 1.0",
        {
            "name": "施設屋号",
            "address": "施設市町村 施設住所１ 施設住所２",
            "business_type": "業種名",
            "license_no": "許可番号",
            "license_date": "許可開始日",
            "expire_date": "許可終了日",
            "closed_date": "廃止日",
            "phone": "施設電話番号",
            "city_raw": "施設市町村",
        },
    ),
    "高松市食品等営業許可施設一覧": Register(
        "https://opendata.takamatsu-fact.com/licensed_food_business_facility_list/data.csv",
        "香川県",
        "CC BY 4.0",
        {
            "name": "施設名称１ 施設名称２",
            "address": "施設所在地１ 施設所在地２",
            "business_type": "業種",
            "license_no": "許可番号",
            "license_date": "許可開始日",
            "expire_date": "許可終了日",
            "phone": "施設電話番号",
            "name_kana": "施設名称かな",
        },
    ),
    "大分市食品営業許可・届出施設一覧": Register(
        "https://www.city.oita.oita.jp/o095/kenko/hoken/20220908.html",
        "大分県",
        "CC BY 2.1 JP",
        {
            "name": "営業所屋号",
            "address": "営業所住所１ 営業所住所２",
            "business_type": "業種名",
            "license_no": "営業許可№",
            "license_date": "許可開始日",
            "expire_date": "許可満了日",
            "phone": "営業所電話番号",
            "name_kana": "営業所カナ屋号",
        },
        links=r'href="([^"]+all(?:kyoka|todoke)\.csv)"',
    ),
    "福山市営業許認可等施設一覧": Register(
        "https://data.city.fukuyama.hiroshima.jp/dataset/61f415c5-88f7-46d0-8ada-4bb8855685a0",
        "広島県",
        "CC BY",
        {
            "name": "施設＿名称（屋号・商号）１ 施設＿名称（屋号・商号）２",
            "address": "所在地１ 所在地２",
            "business_type": "業種",
            "license_date": "許可年月日",
            "expire_date": "許可終了日",
        },
        links=r'href="([^"]+/download/[^"]*all\.csv)"',
    ),
    "富山市食品営業許可施設": Register(
        "https://opdt.city.toyama.lg.jp/dataset/seikatsu-eisei01",
        "富山県",
        "CC BY 4.0",
        {
            "name": "施設名",
            "address": "施設住所",
            "business_type": "営業の種類",
            "license_no": "許可番号",
            "license_date": "許可年月日",
            "expire_date": "許可満了日",
        },
        links=r'href="([^"]+/download/[^"]+\.xlsx)"',
        merged=("address", 4),
    ),
    "青森市食品営業許可施設一覧": Register(
        "https://www.city.aomori.aomori.jp/shisei/jouhokoukai/opendata/1006170/1006184.html",
        "青森県",
        "CC BY 4.0",
        {
            "name": "施設の名称、屋号",
            "address": "施設の所在地 所在地２",
            "business_type": "営業許可業種",
            "license_no": "許可番号",
            "license_date": "許可年月日",
            "expire_date": "許可満了日",
            "phone": "施設の電話番号",
        },
        links=r'href="([^"]+\.csv)"[^>]*>食品営業許可施設一覧（[^<]*全件',
    ),
    "岐阜市食品等営業許可一覧": Register(
        "https://gifu-opendata.pref.gifu.lg.jp/dataset/c212016-072",
        "岐阜県",
        "CC BY 2.0",
        {
            "name": "営業所名称",
            "address": "営業所在地",
            "business_type": "営業種別",
            "license_no": "許可番号",
            "license_date": "許可開始日",
            "expire_date": "許可満了日",
            "phone": "営業所電話番号",
        },
        links=r'href="([^"]+/download/[^"]*kyoka[^"]+\.csv)"',
    ),
    "吹田市食品営業許可施設一覧": Register(
        "https://www.city.suita.osaka.jp/shisei/1018811/1017120/1017164/1017170.html",
        "大阪府",
        "CC BY 4.0",
        {
            "name": "屋号",
            "address": "施設住所",
            "business_type": "業種",
            "license_date": "許可年月日",
            "expire_date": "許可満了日",
        },
        links=r'href="([^"]+\.xlsx)"[^>]*>食品営業許可施設一覧',
        skip=1,
        merged=("name", 2),
    ),
    "枚方市食品等営業許可施設一覧": Register(
        "https://www.city.hirakata.osaka.jp/0000023479.html",
        "大阪府",
        "CC BY 2.1 JP",
        {
            "name": "営業所名称",
            "address": "営業所所在地① 営業所所在地②",
            "business_type": "営業の種類",
            "license_no": "許可番号",
            "license_date": "許可年月日",
            "expire_date": "許可満了年月日",
            "phone": "施設電話番号",
        },
        links=r'href="([^"]+272108_food_business_(?:all|new)_\d{6}(?:_end)?\.csv)"',
    ),
    "奈良市食品営業許可施設": Register(
        "https://www.city.nara.lg.jp/soshiki/97/10411.html",
        "奈良県",
        "CC BY 2.1 JP",
        {
            "name": "営業所名称",
            "address": "営業所住所",
            "business_type": "業種",
            "license_no": "許可番号",
            "license_date": "許可年月日",
            "expire_date": "許可有効期限",
        },
        links=r'href="(/uploaded/attachment/\d+\.csv)"',
    ),
    "宇都宮市食品営業許可施設一覧": Register(
        "https://catalog.city.utsunomiya.tochigi.jp/dataset/4b5cae93-4640-4b4e-87bb-a5e18042366c",
        "栃木県",
        "CC BY",
        {
            "name": "営業所名称",
            "address": "営業所",
            "business_type": "業種名",
            "license_date": "許可年月日3",
            "expire_date": "満了年月日3",
            "phone": "営業所電話番号",
        },
        links=r'href="([^"]+/download/092011_seikatsueisei_shokuhin_shokuhin\.csv)"',
    ),
    "静岡市 食品衛生関係営業許可台帳": Register(
        "https://data.bodik.jp/api/3/action/package_show?id=86a8d652-beb2-41b7-8da6-f9245e04217d",
        "静岡県",
        "CC BY",
        {
            "name": "施設_名称",
            "address": "施設_所在地 施設_建物名",
            "business_type": "業種",
            "license_no": "許可番号",
            "license_date": "許可年月日",
            "expire_date": "終了年月日",
            "phone": "施設_電話番号",
        },
    ),
    "三重県 食品営業許可施設": Register(
        "https://data.bodik.jp/api/3/action/package_show?id=796b84b4-c197-44bd-b852-664a8a423676",
        "三重県",
        "CC BY 4.0",
        {
            "name": "営業所屋号",
            "address": "営業所住所",
            "business_type": "業種",
            "license_no": "許可番号",
            "license_date": "初許可日",
            "phone": "営業所電話番号",
        },
    ),
    "佐世保市 ［佐世保市］食品営業許可施設一覧": Register(
        "https://data.bodik.jp/api/3/action/package_show?id=571df2fc-f781-4a2c-b9d7-09e1637b15fe",
        "長崎県",
        "CC BY 4.0",
        {
            "name": "営業所名称",
            "address": "営業所所在地 営業所方書",
            "business_type": "営業の種類",
            "license_no": "許可番号",
            "license_date": "許可開始日",
            "expire_date": "許可満了日",
            "phone": "営業所電話番号",
        },
    ),
    "大分県食品営業許可施設一覧": Register(
        "https://data.bodik.jp/dataset/1b0a322a-6355-4b47-8fe7-478ec1b7d5e9/resource/b8d40e46-9b97-48cd-86a3-3183d78c629a/download/440001_food_business_all.csv",
        "大分県",
        "CC BY 4.0",
        {
            "name": "施設名称",
            "name_kana": "施設名称_カナ",
            "address": "所在地_連結表記",
            "city_raw": "施設所在地_市区町村",
            "business_type": "営業の種類",
            "license_no": "許可番号",
            "license_date": "許可開始日",
            "expire_date": "許可満了日",
            "closed_date": "廃業年月日",
            "phone": "施設電話番号",
            "lat": "緯度",
            "lng": "経度",
        },
    ),
    "埼玉県食品営業許可・届出施設一覧": Register(
        "https://pref-saitama.maps.arcgis.com/sharing/rest/content/items/35e39b495baf4832a4e271ae9c6df0b9/data",
        "埼玉県",
        "公共データ利用規約（第1.0版, PDL1.0）",
        {
            "name": "施設_名称",
            "address": "施設_所在地",
            "business_type": "業種",
            "license_no": "許可番号",
            "license_date": "開始年月日",
            "expire_date": "終了年月日",
            "phone": "施設_電話番号",
        },
        extra=("https://pref-saitama.maps.arcgis.com/sharing/rest/content/items/7da15c2811db4a55953345b16299d462/data",),
    ),
    "越谷市食品営業許可・届出施設一覧": Register(
        "https://www.city.koshigaya.saitama.jp/kurashi_shisei/fukushi/hokenjo/shokuhin/files/r8.3.31koukai.xls",
        "埼玉県",
        "公共データ利用規約（第1.0版, PDL1.0）",
        {
            "name": "屋号",
            "address": "営業所所在地",
            "business_type": "業種",
            "license_no": "許可番号",
            "license_date": "許可年月日",
            "expire_date": "終了年月日",
            "phone": "営業所電話番号",
        },
    ),
    "藤沢市食品営業許可施設一覧": Register(
        "https://www.city.fujisawa.kanagawa.jp/documents/28905/zende-ta202609houjine.csv",
        "神奈川県",
        "CC BY 4.0",
        {
            "name": "営業所名1",
            "address": "営業所所在地1 営業所所在地2",
            "business_type": "業種",
            "license_no": "許可番号",
            "license_date": "施行日",
            "phone": "営業所電話番号1",
        },
        extra=("https://www.city.fujisawa.kanagawa.jp/documents/28905/zende-ta202609kojin.csv",),
    ),
}


def fetch_toyama(url):
    # curl の通常の --retry は受信中の TLS 切断 (56) を拾わない。
    # 試行ごとに別ファイルを使い、途中まで届いた本文が次の応答に混ざるのを防ぐ。
    with TemporaryDirectory() as tmp:
        for attempt, delay in enumerate((5, 10, 20, 40, 0)):
            path = Path(tmp) / str(attempt)
            result = subprocess.run(
                [
                    "curl", "--proto", "=https", "-fsSL", "--max-time", "120",
                    "--output", str(path), "--write-out", "%{http_code}", "--", url,
                ],
                stdout=subprocess.PIPE,
                text=True,
            )
            if result.returncode == 0:
                if not url.endswith(".xlsx") or is_zipfile(path):
                    return path.read_bytes()
                error = ValueError("富山市の Excel ファイルが途中で切れているか、形式が異なります")
            else:
                status = int(result.stdout or "0")
                transient = result.returncode in {6, 7, 18, 28, 35, 52, 55, 56, 92}
                if result.returncode == 22:
                    transient = status in {408, 429} or 500 <= status < 600
                if not transient:
                    result.check_returncode()
                error = subprocess.CalledProcessError(result.returncode, result.args)
            if not delay:
                raise error
            logging.warning("富山市の台帳を %d 秒後に再取得します (curl=%d, HTTP=%s): %s",
                            delay, result.returncode, result.stdout, url)
            time.sleep(delay)


def fetch(url):
    time.sleep(2)
    if url.startswith("https://opdt.city.toyama.lg.jp/"):
        return fetch_toyama(url)

    return subprocess.check_output(
        [
            "curl",
            "--proto",
            "=https",
            "-fsSL",
            "--retry",
            "2",
            "--max-time",
            "480" if "city-shibuya-data.opendata.arcgis.com/" in url else "120",
            "--retry-delay",
            "2",
            "--",
            url,
        ]
    )


def sasebo_files(resources):
    # 年度ごとの改正前・改正後の全件と、その翌月以降の月次だけを取り込む。
    snapshots = {}
    monthly = {}
    for item in resources:
        title = unicodedata.normalize("NFKC", item["name"])
        match = re.search(r"令和(\d+)年(\d+)月", title)
        if not match:
            continue
        period = tuple(map(int, match.groups()))
        if "末時点" in title:
            for kind in ("改正前", "改正後"):
                if kind in title:
                    snapshots.setdefault(period, {})[kind] = item["url"]
        elif "月分)" in title:
            monthly[period] = item["url"]
    latest = max(snapshots)
    pair = snapshots[latest]
    return [pair["改正前"], pair["改正後"], *(monthly[m] for m in sorted(monthly) if m > latest)]


def files(source, spec):
    if spec.links:
        links = re.findall(spec.links, fetch(spec.url).decode())
        urls = list(dict.fromkeys(urljoin(spec.url, link) for link in links))
        if source.startswith("岐阜市"):
            # 各年の全件が併載されている。
            return [
                max(urls, key=lambda u: tuple(map(int, re.search(r"kyokar(\d+)\.(\d+)\.(\d+)", u).groups())))
            ]
        if source.startswith("枚方市"):
            full = max(u for u in urls if "_all_" in u)
            cutoff = re.search(r"all_(\d{6})", full)[1]
            return [full, *(u for u in urls if "_new_" in u and re.search(r"new_(\d{6})", u)[1] > cutoff)]
        if source.startswith("大分市") and len(urls) != 2:
            raise ValueError("大分市の許可・届出の全件ファイルを確認してください")
        return urls
    if "package_show" in spec.url:
        resources = json.loads(fetch(spec.url))["result"]["resources"]
        if source.startswith("佐世保市"):
            return sasebo_files(resources)
        return [item["url"] for item in resources]
    return [spec.url, *(urljoin(spec.url, link) for link in spec.extra)]


def as_date(value):
    if isinstance(value, datetime):
        return value.date().isoformat()
    text = "".join(str(value or "").removesuffix(" 0:00:00").removesuffix(" 0:00").split())
    text = re.sub(r"^令和(\d+)年(\d+)月(\d+)日$", r"R\1.\2.\3", text)
    if not text:
        return ""
    if text.isdigit() and len(text) == 8:
        return date.fromisoformat(text).isoformat()
    match = re.fullmatch(r"([RHS]?)(\d+)[./-](\d+)[./-](\d+)", text)
    if not match:
        raise ValueError(f"未知の日付形式: {text}")
    era, year, month, day = match.groups()
    year = int(year) + {"R": 2018, "H": 1988, "S": 1925, "": 0}[era]
    return date(year, int(month), int(day)).isoformat()


class MissingHeader(ValueError):
    pass


def read_sheet(rows, spec):
    for _ in range(spec.skip):
        next(rows)
    header = list(next(rows))
    columns = spec.columns
    if columns["name"] == "営業所屋号" and "届出管理№" in header:
        columns = {k: v for k, v in columns.items() if k not in ("license_no", "expire_date")}
        columns["license_date"] = "届出日"
    if columns["address"] == "営業所所在地 営業所方書" and "施設_名称" in header:
        columns = {
            "name": "施設_名称",
            "address": "施設_所在地 施設_マンション名等",
            "business_type": "業種",
            "phone": "施設_電話番号(固定)",
            "license_no": "許可番号",
            "license_date": "開始年月日",
            "expire_date": "終了年月日",
        }
    # 富山市の施設住所は4列、吹田市の屋号は2列にまたがる結合見出し。
    if spec.merged:
        dest, width = spec.merged
        field = columns[dest]
        start = header.index(field)
        if header[start + 1 : start + width] != [None] * (width - 1):
            raise ValueError(f"{field}の結合見出しが変わりました")
        header[start + 1 : start + width] = [field + str(i) for i in range(2, width + 1)]
        columns = {**columns, dest: " ".join(header[start : start + width])}
    missing = [field for fields in columns.values() for field in fields.split() if field not in header]
    if missing:
        raise MissingHeader(f"見出しがありません: {', '.join(missing)}")
    indexes = {k: [header.index(f) for f in fields.split()] for k, fields in columns.items()}
    for values in rows:
        if not values:
            continue
        if columns["name"] == "施設屋号" and len(values) != len(header):
            # 富山県のCSVは屋号・施設住所１に引用符のないカンマがある。
            if len(values) != len(header) + 1 or header[1:8] != [
                "施設屋号", "施設郵便番号", "施設都道府県", "施設市町村", "施設住所１", "施設住所２", "施設電話番号"
            ]:
                raise ValueError("富山県の列数が変わりました")
            if values[4] == "富山県" and re.fullmatch(r"\d{3}-\d{4}", values[3]):
                values[1:3] = [",".join(values[1:3])]
            elif values[3] == "富山県" and not values[7] and re.fullmatch(r"[0-9() -]*", values[8]):
                values[5:7] = [",".join(values[5:7])]
            else:
                raise ValueError("富山県の列ずれを確認してください")
        row = {}
        for field, positions in indexes.items():
            if field in ("license_date", "expire_date", "closed_date"):
                value = values[positions[0]]
                if columns.get("expire_date") == "許可期間（満了）" and isinstance(value, (int, float)):
                    value = openpyxl.utils.datetime.from_excel(value)
                row[field] = as_date(value)
            else:
                parts = [str(values[i] or "").strip() for i in positions]
                sep = " " if field == "address" and spec.merged != ("address", 4) else ""
                row[field] = sep.join(filter(None, parts))
        if spec.prefecture == "福井県":
            # 福井県の施設住所は「福井県＋市町と町名」の後に、市町と町名から始まる所在地が続く。
            row["address"] = re.sub(r"^福井県(.{3,}?)(?:福井県)?\1", r"福井県\1", row["address"])
        if any(row.values()):
            yield row


def records(body, url, spec):
    # ArcGIS の配布 URL には拡張子がないため、XLS のファイルヘッダーで判別する。
    if body.startswith(b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"):
        sheet = xlrd.open_workbook(file_contents=body).sheet_by_index(0)
        yield from read_sheet((sheet.row_values(i) for i in range(sheet.nrows)), spec)
    elif body.startswith(b"\xff\xfe"):
        yield from read_sheet(csv.reader(io.StringIO(body.decode("utf-16")), delimiter="\t"), spec)
    elif url.endswith(".xlsx"):
        book = openpyxl.load_workbook(io.BytesIO(body), read_only=True, data_only=True)
        try:
            yield from read_sheet(book.active.values, spec)
        finally:
            book.close()
    else:
        try:
            text = body.decode("utf-8-sig")
        except UnicodeDecodeError:
            text = body.decode("cp932")
        yield from read_sheet(csv.reader(io.StringIO(text)), spec)


def official_municipalities():
    """アドレス・ベース・レジストリの市区町村（都道府県、郡、市区町村）。政令指定都市は市だけを返す。"""
    with duckdb.connect() as db:
        db.execute("INSTALL ducklake; LOAD ducklake; INSTALL spatial; LOAD spatial")
        db.execute(f"ATTACH 'ducklake:{ADDRESS_CATALOG}' AS address_br (READ_ONLY)")
        return db.execute(
            "SELECT prefecture, coalesce(county, ''), city FROM address_br.addresses.cities WHERE nullif(ward, '') IS NULL"
        ).fetchall()


@cache
def municipalities():
    names = {}
    for prefecture, county, city in official_municipalities():
        names.setdefault(prefecture, {}).update({city: city, county + city: city})
    # 埼玉県の旧法台帳に残る合併前の住所。川里村は町制施行後に鴻巣市へ合併。
    names["埼玉県"]["北埼玉郡川里村"] = "鴻巣市"
    return {
        prefecture: sorted(prefixes.items(), key=lambda item: len(item[0]), reverse=True)
        for prefecture, prefixes in names.items()
    }


def municipality(source, prefecture, row):
    def match(text):
        text = "".join(text.split()).removeprefix(prefecture)
        return next((city for prefix, city in municipalities()[prefecture] if text.startswith(prefix)), None)

    if row.get("city_raw"):
        city = match(row["city_raw"])
        if city:
            return city
    address = row.get("address", "")
    city = match(address)
    if not city and prefecture == "沖縄県":
        # 保健所の管轄や施設名の後に、括弧内または空白の後から所在地が始まる。
        if "（" in address:
            city = match(address.partition("（")[2])
        elif "保健所管内" in address:
            city = match(address.partition("保健所管内")[2])
    # 市区の台帳では所在地の市区名が省略されることがある。
    return city or match(source) or "不明"


def facility_prefecture(default, row):
    # 県の管轄と営業所の所在地が異なる場合は、所在地に明記された県を使う。
    text = row.get("city_raw") or row["address"]
    if text.startswith(default):
        return default
    return next((name for name in municipalities() if text.startswith(name)), default)


def today():
    return datetime.now(ZoneInfo("Asia/Tokyo")).date().isoformat()


def register_records(source, url, spec):
    # 見出しの検査は最初の行を返す前に終わる。途中まで読んだファイルは再取得しない。
    for delay in (0, 10, 30, 60):
        if delay:
            time.sleep(delay)
        body = fetch(url)
        if source.startswith("東京都渋谷区") and body.removeprefix(b"\xef\xbb\xbf").lstrip().startswith(b"{"):
            if json.loads(body).get("status") != "InProgress":
                raise ValueError(f"{source} の CSV の生成に失敗しました: {url}")
            continue
        rows = records(body, url, spec)
        try:
            first = next(rows, None)
        except MissingHeader as exc:
            if delay:
                raise MissingHeader(f"{source} {url}: {exc}") from exc
            continue
        if first is not None:
            yield first
            yield from rows
        return
    raise TimeoutError(f"{source} の CSV を生成中です: {url}")


def municipal_rows():
    for source, spec in REGISTERS.items():
        urls = files(source, spec)
        if not urls:
            raise ValueError(f"{source}のファイルがありません")
        if spec.single_file and len(urls) != 1:
            raise ValueError(f"{source}の全件ファイルを確認してください")
        for url in urls:
            fetched_at = today()
            count = 0
            for row in register_records(source, url, spec):
                prefecture = facility_prefecture(spec.prefecture, row)
                city = municipality(source, prefecture, row)
                yield {
                    **row,
                    "sources": source,
                    "licenses": spec.license,
                    "source_url": url,
                    "fetched_at": fetched_at,
                    "prefecture": prefecture,
                    "city": city,
                    "city_raw": row.get("city_raw") or city,
                }
                count += 1
            if not count:
                raise ValueError(f"{url} が空です")
