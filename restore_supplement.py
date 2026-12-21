"""Restore the exact additional PTZ frames selected during visual review.
First run extract.py and fallback.py. This script uses the frozen frame numbers
in annotations.csv. Does not depend on a detector. No cropping or burn-in.
"""
from __future__ import annotations
import argparse,csv
from collections import defaultdict
from datetime import timedelta
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import cv2,yaml
from extract import HERE,dt

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--source',type=Path,default=HERE.parent/'反无人机RF_RGB数据集')
    args=p.parse_args()
    meta=yaml.safe_load((args.source/'raw_data/PTZ_raw/PTZ_meta.yaml').read_text('utf8'))
    with (HERE/'annotations.csv').open(encoding='utf-8-sig', newline='') as f:
        needed=defaultdict(dict)
        for r in csv.DictReader(f):
            if r['rgb_image'].startswith('supplement/'):
                needed[r['recording']][int(r['frame_id'])]=r
    (HERE/'supplement').mkdir(exist_ok=True)
    def run(rec):
        rows=needed[rec]
        t0=dt(meta[rec]['start_time'])
        cap=cv2.VideoCapture(str(args.source/'raw_data/PTZ_raw'/(rec+'.mp4')),cv2.CAP_FFMPEG,[cv2.CAP_PROP_N_THREADS,4])
        try:
            for i in range(max(rows)+1):
                if not cap.grab():raise OSError((rec,i))
                if i not in rows:continue
                r=rows[i]
                stamp=t0+timedelta(milliseconds=cap.get(cv2.CAP_PROP_POS_MSEC))
                path=HERE/'supplement'/(r['sample_id']+'_alt.jpg')
                if path.relative_to(HERE).as_posix()!=r['rgb_image'] or abs((stamp-dt(r['rgb_time'])).total_seconds())>.001:
                    raise ValueError('PTZ frame time mismatch for '+r['sample_id'])
                ok,frame=cap.retrieve()
                if not ok or frame.shape!=(1536,2048,3):raise OSError((rec,i))
                ok,data=cv2.imencode('.jpg',frame,[cv2.IMWRITE_JPEG_QUALITY,97])
                if not ok:raise OSError(path)
                if path.exists():
                    if path.read_bytes()!=data.tobytes():raise ValueError('Existing image differs: '+str(path))
                else:data.tofile(str(path))
        finally:cap.release()
        print(rec,len(rows))
    with ThreadPoolExecutor(3) as pool:list(pool.map(run,needed))
if __name__=='__main__':main()
