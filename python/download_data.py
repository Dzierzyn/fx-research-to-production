"""
Downloading free FX minute data from the public Dukascopy feed.

Format of the BID_candles_min_1.bi5 file:
  - an LZMA container ("alone" format),
  - after decompression, 24-byte records, big-endian:
      uint32  seconds since the start of the day (UTC)
      uint32  open   (price * 10^5 for EURUSD)
      uint32  close
      uint32  low
      uint32  high
      float32 volume
  - months in the URL are zero-indexed (00 = January).

Result: data/eurusd_m1.csv.gz with columns time,open,high,low,close,volume (UTC).
"""

import lzma
import struct
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import date, timedelta
from pathlib import Path

import pandas as pd
import requests

SYMBOL = "EURUSD"
PRICE_SCALE = 1e5
START = date(2022, 1, 1)
END = date(2024, 12, 31)
OUT = Path(__file__).resolve().parent.parent / "data" / "eurusd_m1.csv.gz"

URL = "https://datafeed.dukascopy.com/datafeed/{sym}/{y}/{m:02d}/{d:02d}/BID_candles_min_1.bi5"

RECORD = struct.Struct(">IIIIIf")  # time, open, close, low, high, volume


def fetch_day(day: date) -> pd.DataFrame | None:
    url = URL.format(sym=SYMBOL, y=day.year, m=day.month - 1, d=day.day)
    for attempt in range(4):
        try:
            r = requests.get(url, timeout=30)
            if r.status_code == 404 or len(r.content) == 0:
                return None  # weekend / no data
            r.raise_for_status()
            raw = lzma.decompress(r.content)
            break
        except Exception:
            if attempt == 3:
                print(f"FAILED {day}", file=sys.stderr)
                return None
    rows = [RECORD.unpack_from(raw, off) for off in range(0, len(raw), RECORD.size)]
    df = pd.DataFrame(rows, columns=["sec", "open", "close", "low", "high", "volume"])
    df["time"] = pd.Timestamp(day) + pd.to_timedelta(df["sec"], unit="s")
    for c in ("open", "high", "low", "close"):
        df[c] = df[c] / PRICE_SCALE
    return df[["time", "open", "high", "low", "close", "volume"]]


def main() -> None:
    days = []
    d = START
    while d <= END:
        if d.weekday() != 5:  # Saturday: the FX market is closed all day
            days.append(d)
        d += timedelta(days=1)

    frames = []
    with ThreadPoolExecutor(max_workers=12) as ex:
        futures = {ex.submit(fetch_day, day): day for day in days}
        done = 0
        for fut in as_completed(futures):
            df = fut.result()
            if df is not None and not df.empty:
                frames.append(df)
            done += 1
            if done % 100 == 0:
                print(f"{done}/{len(days)} dni pobrane")

    data = pd.concat(frames).sort_values("time").reset_index(drop=True)
    # sanity check on OHLC consistency
    bad = ((data["high"] < data[["open", "close"]].max(axis=1)) |
           (data["low"] > data[["open", "close"]].min(axis=1))).sum()
    print(f"Bars: {len(data)}, range {data['time'].min()} .. {data['time'].max()}, "
          f"inconsistent OHLC: {bad}")
    OUT.parent.mkdir(exist_ok=True)
    data.to_csv(OUT, index=False)
    print(f"Wrote {OUT}")


if __name__ == "__main__":
    main()
