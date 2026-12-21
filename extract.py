"""DroneRFc-MM V1. Pair individual IQ records with unaltered full PTZ frames.

Run with Python 3.10+, OpenCV 4.13, PyYAML and RAR5-capable bsdtar (Windows tar.exe).
RF timestamps come from the acquisition filenames and are interpreted as UTC+08.
Keep camera overlays in this lossily encoded full-frame JPEG export. Annotations
and any training-time masks are separate from the images. Camera PTS is relative
to the recording start in PTZ_meta.yaml. This is nominal, not hardware sync.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
import csv
from datetime import datetime, timedelta, timezone
from pathlib import Path
import re
import shutil
import subprocess

import cv2
import yaml

HERE = Path(__file__).resolve().parent
UTC8 = timezone(timedelta(hours=8))
CLASSES = {"A1": "DJI Mavic 3", "C1": "DJI Mini 2 SE", "E1": "DJI Mini 3",
           "F1": "DJI Air 3", "G1": "DJI Air 2S"}
FIELDS = ["sample_id", "code", "target", "target_id", "recording", "rgb_image",
          "frame_id", "rgb_time", "rf_time", "nominal_delta_ms", "ptz_video",
          "iq_archive", "iq_member", "window_idx", "match_type"]


def dt(value):
    return value if isinstance(value, datetime) else datetime.fromisoformat(value)


def table(path, rows, cols=FIELDS):
    tmp = path.with_suffix(".csv.tmp")
    with tmp.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, cols)
        writer.writeheader()
        writer.writerows(rows)
    tmp.replace(path)


def plan(source, tar):
    meta = yaml.safe_load((source / "raw_data/PTZ_raw/PTZ_meta.yaml").read_text("utf8"))
    matched, unmatched = [], []
    for archive in sorted((source / "RF_raw").glob("*.rar")):
        rec = archive.stem
        code = rec.split("-")[0]
        start, end = (dt(meta[rec][key]) for key in ("start_time", "end_time"))
        with (source / "samples/labels" / f"{code}.csv").open(encoding="utf-8-sig", newline="") as f:
            windows = [(dt(x["start_time"]), dt(x["end_time"]), x["idx"]) for x in csv.DictReader(f)]
        members = subprocess.check_output([tar, "-tf", str(archive)]).decode("utf8").splitlines()
        for member in members:
            if not member.endswith(".npz"):
                continue
            rx = re.fullmatch(r"([^/]+)/frame_(\d{5})_(\d{8}_\d{6}_\d{3})\.npz", member)
            if not rx or rx[1] != rec:
                raise ValueError(f"Unexpected RAR member {member}")
            ts = datetime.strptime(rx[3], "%Y%m%d_%H%M%S_%f").replace(tzinfo=UTC8)
            key = f"{rec}_{rx[2]}"
            row = dict(sample_id=key, code=code, target=CLASSES[code],
                       target_id=list(CLASSES).index(code), recording=rec,
                       rf_time=ts.isoformat(timespec="milliseconds"),
                       ptz_video=f"raw_data/PTZ_raw/{rec}.mp4",
                       iq_archive=archive.relative_to(source).as_posix(), iq_member=member,
                       window_idx=next((i for a,b,i in windows if a <= ts <= b), ""))
            if start <= ts <= end:
                row.update(rgb_image=f"frames/{key}.jpg", match_type="timestamp")
                matched.append(row)
            else:
                row.update(match_type="unmatched", reason="before_ptz_start" if ts<start else "after_ptz_end")
                unmatched.append(row)
    ids = {r["sample_id"] for r in matched + unmatched}
    if len(ids) != len(matched) + len(unmatched) or len(ids) != 2799 or len(matched) != 2790:
        raise ValueError("Source does not match DroneRFc-MM V1 inventory or PTZ coverage")
    matched.sort(key=lambda r: (r["recording"], r["rf_time"]))
    return meta, matched, unmatched


def extract_video(args):
    source, out, rec, origin, rows = args
    movie = source / rows[0]["ptz_video"]
    camera = cv2.VideoCapture(str(movie), cv2.CAP_FFMPEG, [cv2.CAP_PROP_N_THREADS, 4])
    if not camera.isOpened():
        raise OSError(movie)
    index = previous = last_saved = -1
    maximum = 0
    try:
        for row in rows:
            ts = dt(row["rf_time"])
            desired = round((ts - origin).total_seconds() * 1000, 3)
            if desired <= previous:
                raise ValueError(f"Overlapping acquisition times in {rec}")
            # Decode sequentially. PTS need not equal frame index divided by 25.
            # Choose the closest of the two frames surrounding the RF timestamp,
            # preferring the preceding frame on exact ties. Only retrieve pixels
            # near the target. Reject any pair further than 100 ms from it.
            best = None
            while True:
                if not camera.grab():
                    raise OSError(f"Unexpected end of {movie} near {desired} ms")
                index += 1
                pts = round(camera.get(cv2.CAP_PROP_POS_MSEC), 3)
                if pts < previous:
                    raise ValueError((movie, index, previous, pts))
                previous = pts
                distance = abs(pts - desired)
                if distance <= 100 and (not best or distance < best[0]):
                    ok, pixels = camera.retrieve()
                    if not ok or pixels.shape != (1536, 2048, 3):
                        raise OSError(f"Decode error or unexpected resolution {movie} at {index}")
                    best = (distance, pts, index, pixels)
                if pts >= desired:
                    break
            if best is None:
                raise ValueError(f"No close frame for {row['sample_id']}")
            distance, pts, i, image = best
            if i <= last_saved:
                raise ValueError(f"Repeated camera frame {movie} {i}")
            last_saved = i
            maximum = max(maximum, distance)
            row.update(frame_id=i, rgb_time=(origin+timedelta(milliseconds=pts)).isoformat(timespec="milliseconds"),
                       nominal_delta_ms=round(pts-desired,3))
            dst = out / row["rgb_image"]
            ok, data = cv2.imencode(".jpg", image, [cv2.IMWRITE_JPEG_QUALITY, 97])
            if not ok:
                raise OSError(dst)
            tmp = dst.with_suffix(".jpg.tmp")
            data.tofile(str(tmp))
            tmp.replace(dst)
        print(f"{rec}: {len(rows)} full frames, max nominal delta {maximum:g} ms", flush=True)
    finally:
        camera.release()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=HERE.parent / "反无人机RF_RGB数据集")
    parser.add_argument("--out", type=Path, default=HERE)
    parser.add_argument("--workers", type=int, choices=(1, 2, 3), default=3)
    parser.add_argument("--tar", default=shutil.which("bsdtar") or shutil.which("tar"))
    cfg = parser.parse_args()
    out, source = cfg.out.resolve(), cfg.source.resolve()
    if not cfg.tar or out.is_relative_to(source):
        parser.error("Use a RAR-capable bsdtar and a separate output folder")
    (out / "frames").mkdir(exist_ok=True, parents=True)
    cv2.setNumThreads(1)
    meta, rows, unmatched = plan(source, cfg.tar)
    table(out / "unmatched_iq.csv", unmatched, FIELDS+["reason"])
    groups = defaultdict(list)
    for row in rows:
        groups[row["recording"]].append(row)
    jobs = [(source, out, rec, dt(meta[rec]["start_time"]), part)
            for rec, part in groups.items()]
    with ThreadPoolExecutor(cfg.workers) as pool:
        list(pool.map(extract_video, jobs))
    if len({(r["recording"], r["frame_id"]) for r in rows}) != len(rows):
        raise ValueError("Duplicate frame identifiers")
    table(out / "frames.csv", rows)
    print(len(rows), "matched,", len(unmatched), "unmatched", dict(Counter(r["code"] for r in rows)))


if __name__ == "__main__":
    main()

