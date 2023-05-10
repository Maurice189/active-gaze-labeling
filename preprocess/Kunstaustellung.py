import argparse
from pathlib import Path
import gaze_thumbnails
import pathlib

DATASET_DIR = pathlib.Path('C:\\Users\\kochme\\Datasets\\Kunstausstellung')

parser = argparse.ArgumentParser()
parser.add_argument('--final_path', type=pathlib.Path, required=True)
parser.add_argument('--cropsize', type=int, default=-1)
parser.add_argument('--dstsize', type=int, default=-1)
args = parser.parse_args()

for video_file in DATASET_DIR.glob('*.mp4'):
    fix_file = video_file.parent / (video_file.stem + '_fixations.csv')
    gaze_thumbnails.extract_frames(video_file, fix_file, args.final_path, args.cropsize, args.dstsize)