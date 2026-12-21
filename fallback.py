"""Export the nine G1 same-recording pairs after extract.py.

The IQ timestamps predate G1.mp4. These separately indexed images depict the
same recording's target and must be excluded from time-aligned evaluations.
The earliest nine unused frames were visually reviewed for drone visibility.
"""
import argparse
import csv
from datetime import timedelta
from hashlib import sha256
from pathlib import Path

import cv2
import yaml

from extract import HERE, dt, table

REVIEWED = (0, 1, 2, 3, 4, 5, 7, 8, 9)


def read_csv(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def supplement(source, out):
    matched = read_csv(out / "frames.csv")
    audit = out / "unmatched_iq.csv"
    digest = sha256(audit.read_bytes()).digest()
    rows = sorted(read_csv(audit), key=lambda r: r["rf_time"])
    if len(matched) != 2790 or [r["sample_id"] for r in rows] != [f"G1_{i:05d}" for i in range(1, 10)]:
        raise ValueError("Expected the DroneRFc-MM V1 export from extract.py")
    for r in rows:
        if (r.pop("reason") != "before_ptz_start" or r["recording"] != "G1"
                or r["ptz_video"] != "raw_data/PTZ_raw/G1.mp4" or r["target_id"] != "4"):
            raise ValueError(r)
    used = {int(r["frame_id"]) for r in matched if r["recording"] == "G1"}
    if tuple(i for i in range(max(REVIEWED) + 1) if i not in used) != REVIEWED:
        raise ValueError("G1 frame usage changed, check reviewed frames")
    movie = source / rows[0]["ptz_video"]
    meta = yaml.safe_load((movie.parent / "PTZ_meta.yaml").read_text("utf8"))
    origin = dt(meta["G1"]["start_time"])
    camera = cv2.VideoCapture(str(movie), cv2.CAP_FFMPEG, [cv2.CAP_PROP_N_THREADS, 4])
    if not camera.isOpened():
        raise OSError(movie)
    by_frame = dict(zip(REVIEWED, rows, strict=True))
    hashes = set()
    try:
        for index in range(max(REVIEWED) + 1):
            ok, image = camera.read()
            if not ok or image.shape != (1536, 2048, 3):
                raise OSError(f"Unexpected frame at {index}")
            if index not in by_frame:
                continue
            row = by_frame[index]
            t = origin + timedelta(milliseconds=camera.get(cv2.CAP_PROP_POS_MSEC))
            rf = dt(row["rf_time"])
            if not rf < origin <= t:
                raise ValueError((rf, origin, t))
            row.update(rgb_image=f"frames/{row['sample_id']}.jpg", frame_id=index,
                       rgb_time=t.isoformat(timespec="milliseconds"), match_type="same_recording",
                       nominal_delta_ms=round((t - rf).total_seconds() * 1000, 3))
            dest = out / row["rgb_image"]
            ok, buf = cv2.imencode(".jpg", image, [cv2.IMWRITE_JPEG_QUALITY, 97])
            if not ok or cv2.imdecode(buf, cv2.IMREAD_COLOR).shape != image.shape:
                raise OSError(dest)
            tmp = dest.with_suffix(".jpg.tmp")
            buf.tofile(str(tmp))
            if tmp.read_bytes() != buf.tobytes():
                raise OSError(tmp)
            tmp.replace(dest)
            hashes.add(sha256(buf).digest())
            print(row["sample_id"], index, row["rgb_time"], row["nominal_delta_ms"])
    finally:
        camera.release()
    if len(hashes) != len(rows) or sha256(audit.read_bytes()).digest() != digest:
        raise ValueError("Duplicate fallback data or changed audit file")
    all_rows = matched + rows
    for keys in [("sample_id",), ("rgb_image",), ("ptz_video", "frame_id"), ("iq_archive", "iq_member")]:
        if len({tuple(str(r[k]) for k in keys) for r in all_rows}) != 2799:
            raise ValueError(f"Duplicate keys in {keys}")
    table(out / "fallback.csv", rows)
    print("Verified 2799 unique images, video frame IDs, IQ records and sample IDs.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=HERE.parent / "反无人机RF_RGB数据集")
    parser.add_argument("--out", type=Path, default=HERE)
    args = parser.parse_args()
    supplement(args.source, args.out)
