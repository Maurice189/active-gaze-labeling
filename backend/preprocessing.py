import numpy as np
import argparse
import utils
import pickle

from tqdm import tqdm
from pathlib import Path


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--dataset_dir', type=Path, required=True)
    parser.add_argument('--out_dir', type=Path, default=Path('C:\\Users\\kochme\\Projects\\active-gaze-labeling\\public'))
    parser.add_argument('--crop_sizes', type=int, nargs='+', required=True)
    parser.add_argument('--gaze_error_pix', type=int, default=0)

    args = parser.parse_args()
    fixations = {}

    RECORING_DIRS = [x for x in args.dataset_dir.iterdir() if x.is_dir()]

    THUMBNAIL_DIR = args.out_dir / args.dataset_dir.stem / 'thumbnails'
    FIXATIONS_DIR = args.out_dir / args.dataset_dir.stem / 'fixations'
    OVERLAY_DIR = args.out_dir / args.dataset_dir.stem / 'overlays'

    THUMBNAIL_DIR.mkdir(exist_ok=True, parents=True)
    FIXATIONS_DIR.mkdir(exist_ok=True, parents=True)
    OVERLAY_DIR.mkdir(exist_ok=True, parents=True)

    for rec_dir in RECORING_DIRS:
        rec = utils.Recording(rec_dir, THUMBNAIL_DIR, OVERLAY_DIR, gaze_config_file=args.dataset_dir / 'pupil.json', resampling_args=None)
        for fid, fix in rec.fixations.items():
            with open(FIXATIONS_DIR / fid, 'wb') as f:
                pickle.dump(fix, f)

        rec.create_overlays()

        for cropsize in args.crop_sizes:
            rec.create_thumbnails(cropsize=cropsize)

        for cropsize in args.crop_sizes:
            rec.remove_duplicate_thumbnails(cropsize=cropsize, threshold=0.05)

        for cropsize in args.crop_sizes:
            rec.extract_features(cropsize=cropsize, gaze_error_pix=args.gaze_error_pix, batch_size=0)