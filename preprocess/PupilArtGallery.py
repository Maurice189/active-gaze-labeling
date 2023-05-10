import tqdm
import argparse
import pathlib
import gaze_thumbnails

DATASET_DIR = pathlib.Path('C:\\Users\\kochme\\Datasets\\PupilArtGallery')

parser = argparse.ArgumentParser()
parser.add_argument('--final_path', type=pathlib.Path, required=True)
parser.add_argument('--cropsize', type=int, default=-1)
parser.add_argument('--dstsize', type=int, default=-1)
args = parser.parse_args()

for video_file in tqdm.tqdm(list(DATASET_DIR.glob('*/*.mp4'))):
    fix_file = video_file.parent / 'fixations.csv'
    gaze_thumbnails.extract_frames(video_file, fix_file, args.final_path, args.cropsize, args.dstsize)