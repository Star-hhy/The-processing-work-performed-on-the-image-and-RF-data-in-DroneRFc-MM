"""Generate aligned, watermark-free 512 x 512 RF previews from DroneRFc-MM V1.

Run with python prepare_spectra.py (or pass --source, --out).
Uses 3 CPU threads by default. Requires numpy, scipy, OpenCV and libarchive-c
with RAR5 enabled. Keep Windows tar.exe or bsdtar on PATH to recover from
incompatible RAR5 blocks. Reads one NPZ per worker without disk extraction.
Re-running reuses successful CSV rows with existing PNGs. Original IQ and its
Unix timestamp remain available using the iq_archive and iq_member columns.

Each IQ array contains 5,000,000 complex64 samples at 100 MS/s (50 ms).
Use all complete non-overlapping 1024-point symmetric Hamming windows. Drop
the 832 trailing samples. Compute the unscaled complex FFT, take squared
magnitude, and average linear power by area to 512 frequency x 512 time
pixels. Use fftshift, then plot high baseband frequencies at top and low
frequencies at bottom, with increasing time left to right. Encode 8-bit gray
using round(255 * clip((10 log10(power) + 50) / 80, 0, 1)) for ALL images.
This is a display of relative FFT power with fixed limits, not calibrated dBm.
No axis text, time, filename, model code, overlays or cross-sample statistics.
"""
from __future__ import annotations

import argparse
import csv
import io
import os
import re
import shutil
import subprocess
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
from pathlib import Path

for var in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[var] = "1"
os.environ["CUDA_VISIBLE_DEVICES"] = ""
dll = Path(sys.prefix) / "Library" / "bin" / "archive.dll"
if os.name == "nt" and dll.is_file():
    os.environ.setdefault("LIBARCHIVE", str(dll))

import cv2
import libarchive
from libarchive.exception import ArchiveError
import numpy as np
from scipy.fft import fft

cv2.setNumThreads(1)
cv2.ocl.setUseOpenCL(False)
BASE = Path(__file__).resolve().parent
FIELDS = ("sample_id", "rf_image", "iq_timestamp", "iq_time_delta_ms",
          "iq_samples", "iq_archive", "iq_member")
FFT_LEN = 1024
N = 5_000_000
WINDOW = np.hamming(FFT_LEN).astype(np.float32)


def load_rows(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def encode_iq(iq):
    if iq.shape != (N,) or iq.dtype != np.complex64:
        raise ValueError(f"Unexpected IQ array: {iq.shape}, {iq.dtype}")
    # The IQ array is private to this thread and can be windowed in place.
    mat = iq[:(N // FFT_LEN) * FFT_LEN].reshape(-1, FFT_LEN)
    mat *= WINDOW
    power = np.abs(fft(mat, axis=-1, workers=1, overwrite_x=True))
    np.square(power, out=power)
    reduced = cv2.resize(power, (512, 512), interpolation=cv2.INTER_AREA)
    db = np.log10(np.maximum(reduced, 1e-20)) * 10.0
    if not np.isfinite(db).all():
        raise ValueError("Non-finite power")
    gray = np.rint(np.clip((db + 50.0) * (255.0 / 80.0), 0, 255)).astype(np.uint8)
    pixels = np.ascontiguousarray(np.fft.fftshift(gray, axes=1).T[::-1])
    ok, png = cv2.imencode(".png", pixels, [cv2.IMWRITE_PNG_COMPRESSION, 1])
    if not ok:
        raise OSError("PNG encoding failed")
    return png


def generate_one(buf, row, out):
    buf.seek(0)
    with buf, np.load(buf, allow_pickle=False) as z:
        ts = float(z["timestamp"].item())
        iq = z["iq"]
    delta = 1000.0 * (ts - datetime.fromisoformat(row["rf_time"]).timestamp())
    if not np.isfinite(delta) or abs(delta) > 2.0:
        raise ValueError(f"{row['iq_member']}: filename/embedded IQ delta {delta} ms")
    img = encode_iq(iq)
    rel = f"spectra/{row['sample_id']}.png"
    tmp = (out / rel).with_suffix(".png.tmp")
    tmp.write_bytes(img.tobytes())
    tmp.replace(out / rel)
    return dict(sample_id=row["sample_id"], rf_image=rel,
                iq_timestamp=f"{ts:.7f}", iq_time_delta_ms=f"{delta:.6f}",
                iq_samples=len(iq), iq_archive=row["iq_archive"],
                iq_member=row["iq_member"])


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", type=Path, default=BASE.parent / "反无人机RF_RGB数据集")
    parser.add_argument("--out", type=Path, default=BASE)
    parser.add_argument("--workers", choices=[1, 2, 3], type=int, default=3)
    opts = parser.parse_args()
    out, source = opts.out.resolve(), opts.source.resolve()
    if out.is_relative_to(source):
        parser.error("Use a separate output directory")
    main_csv = out / "frames.csv"
    if not main_csv.exists():
        main_csv = out / "plan.csv"
    rows = load_rows(main_csv) + load_rows(out / "unmatched_iq.csv")
    groups = {}
    for row in rows:
        key, member = row["iq_archive"], row["iq_member"]
        if not re.fullmatch(r"RF_raw/[ACEFG]1(?:-2)?\.rar", key):
            raise ValueError(key)
        archive_id = Path(key).stem
        m = re.fullmatch(r"frame_(\d{5})_(\d{8})_(\d{6})_(\d{3})\.npz", Path(member).name)
        if not m or row["sample_id"] != archive_id + "_" + m[1]:
            raise ValueError(row)
        if datetime.fromisoformat(row["rf_time"]).strftime("%Y%m%d_%H%M%S_%f")[:-3] != "_".join(m.groups()[1:]):
            raise ValueError(row)
        groups.setdefault(key, {})[member] = row
    if not (len(rows) == len({r["sample_id"] for r in rows}) ==
            sum(map(len, groups.values())) == 2799):
        raise ValueError("Expected 2,799 unique IQ inputs")
    (out / "spectra").mkdir(parents=True, exist_ok=True)
    path = out / "spectra.csv"
    complete = {}
    if path.exists():
        for r in load_rows(path):
            if (r.get("iq_member") in groups.get(r.get("iq_archive"), {}) and
                    r["rf_image"] == f"spectra/{r['sample_id']}.png" and
                    (out / r["rf_image"]).is_file()):
                complete[r["sample_id"]] = r
    lock = threading.Lock()
    t0, prev_count = time.monotonic(), len(complete)

    def run_group(key, writer, f):
        want = {n: r for n, r in groups[key].items() if r["sample_id"] not in complete}
        if not want:
            return
        def record(name, buf):
            result = generate_one(buf, want[name], out)
            want.pop(name)
            with lock:
                complete[result["sample_id"]] = result
                writer.writerow(result)
                f.flush()
                if len(complete) % 100 == 0:
                    dt = max(1e-6, time.monotonic() - t0)
                    print(len(complete), "of 2799", round(dt, 1), "s",
                          round((len(complete) - prev_count) / dt, 2), "samples/s", flush=True)

        try:
            with libarchive.file_reader(str(source / key), block_size=1024 * 1024) as arc:
                for entry in arc:
                    name = entry.pathname.replace("\\", "/")
                    if name not in want:
                        continue
                    buf = io.BytesIO()
                    for chunk in entry.get_blocks(block_size=1024 * 1024):
                        buf.write(chunk)
                    if buf.tell() != entry.size:
                        raise IOError(f"Truncated archive member {entry.pathname}")
                    record(name, buf)
        except ArchiveError:
            # Some libarchive versions reject a RAR5 block in E1-2. Windows
            # bsdtar supports it. Keep prior results and verify each remaining
            # NPZ via tar's exit code and NumPy's ZIP reader (CRC checking).
            tar = shutil.which("tar.exe") or shutil.which("bsdtar")
            if not tar:
                raise
            print(key, "retrying", len(want), "members with", tar, flush=True)
            for name in list(want):
                data = subprocess.check_output([tar, "-xOf", str(source / key), name])
                record(name, io.BytesIO(data))
        if want:
            raise ValueError(f"Missing {len(want)} members in {key}")
        print(key, len(groups[key]), "done", flush=True)

    with path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(complete.values())
        f.flush()
        with ThreadPoolExecutor(max_workers=opts.workers) as pool:
            pending = [pool.submit(run_group, key, writer, f)
                       for key in sorted(groups, key=lambda k: -len(groups[k]))]
            for task in as_completed(pending):
                task.result()
    if len(complete) != len(rows):
        raise ValueError("Missing spectral images")
    tmp = path.with_suffix(".csv.tmp")
    with tmp.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(complete[r["sample_id"]] for r in rows)
    tmp.replace(path)
    print("Complete", len(complete), "max |IQ timestamp delta|, ms",
          max(abs(float(r["iq_time_delta_ms"])) for r in complete.values()))


if __name__ == "__main__":
    main()
