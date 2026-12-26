"""全件 CSV のうち自治体から直接取得する分を除き、同じ列で台帳を追加する。"""

import csv
import logging
import shutil
import time
from http.client import HTTPException
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from pipelines.facilities import REGISTERS, municipal_rows, today

logger = logging.getLogger("pipelines")

USER_AGENT = "dataset-japan-facilities (+https://github.com/queria-io/dataset-japan-facilities)"

CSV_URL = "https://food.japan-facilities.com/api/facilities-all.csv"

OUTPUT_DIR = Path("data/food")

MAX_RETRIES = 2


def download_csv(url: str, output: Path) -> int:
    partial = output.with_suffix(".part")
    for attempt in range(MAX_RETRIES + 1):
        try:
            request = Request(url, headers={"User-Agent": USER_AGENT})
            with urlopen(request, timeout=120) as response, partial.open("wb") as fh:
                shutil.copyfileobj(response, fh, length=1 << 20)
            partial.replace(output)
            return output.stat().st_size
        # 本文を読んでいる途中の切断（ConnectionResetError / IncompleteRead）も取り直す。
        # HTTPError / URLError / TimeoutError は OSError の下にある
        except (OSError, HTTPException) as error:
            if isinstance(error, HTTPError) and error.code < 500:
                raise
            if attempt == MAX_RETRIES:
                raise
            logger.warning("retry %d: %s", attempt + 1, error)
            time.sleep(10 * (attempt + 1))
    raise AssertionError("unreachable")


def combine(original: Path, result: Path, fetched_at: str) -> None:
    with (
        original.open(encoding="utf-8-sig", newline="") as src,
        result.open("w", encoding="utf-8", newline="") as dst,
    ):
        reader = csv.reader(src)
        header = next(reader)
        source = header.index("sources")
        fields = [*header, "closed_date", "source_url", "fetched_at"]
        writer = csv.writer(dst)
        writer.writerow(fields)
        for row in reader:
            if row and row[source] not in REGISTERS:
                writer.writerow([*row, "", CSV_URL, fetched_at])
        csv.DictWriter(dst, fieldnames=fields).writerows(municipal_rows())


def download_food() -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    output = OUTPUT_DIR / "facilities-all.csv"
    with TemporaryDirectory(dir=OUTPUT_DIR) as tmp:
        original = Path(tmp) / "original.csv"
        download_csv(CSV_URL, original)
        result = Path(tmp) / output.name
        combine(original, result, today())
        result.replace(output)
    logger.info("facilities-all.csv: %.1f MB", output.stat().st_size / 1e6)
