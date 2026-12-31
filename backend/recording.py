
import numpy as np
import pandas as pd
import numpy as np
import json
import cv2
import Img2Vec

from pathlib import Path
from tqdm import tqdm
from gazeutils import load_gaze, utils
from gazeutils.thumbnails import load_thumbnails

from fixation import Fixation
from utils import kde_splatting


class Recording:
    def __init__(self, rec_dir, thumbnail_dir, overlay_dir, gaze_config_file):
        self.gaze, self.cap = self.load_recording(rec_dir, gaze_config_file)
        self.rec_dir = rec_dir
        self.thumbnail_dir = thumbnail_dir
        self.overlay_dir = overlay_dir
        self.fixations = {}

        for fix_id, _ in self.gaze.groupby('FIXATION_ID', dropna=True):
            fix_subdir = Path(rec_dir.stem) / f'{int(fix_id):02}'
            overlay_file = overlay_dir / f'{rec_dir.stem}_{int(fix_id):02}.png'
            self.fixations[f'{rec_dir.stem}_{int(fix_id):02}'] = Fixation(fix_id, fix_subdir, thumbnail_dir, overlay_file)


    def load_recording(self, rec_dir, gaze_config_file):
        gaze_file = rec_dir / 'gaze.csv'
        video_files = list(rec_dir.glob('*.mp4'))

        if len(video_files) == 0:
            raise RuntimeError(f'No video file found in recording directory: {rec_dir}!')
        elif len(video_files) > 1:
            raise RuntimeError(f'Multiple video files found in recoding directory: {rec_dir}!')

        cap = cv2.VideoCapture(str(video_files[0]))
        fps = int(cap.get(cv2.CAP_PROP_FPS))

        with open(gaze_config_file, 'r') as f:
            config = json.load(f)
            gaze, _ = load_gaze.load_from_file(gaze_file, config)
            if 'POS_FRAME' not in gaze:
                gaze = utils.add_frame_col(gaze, fps, remove_offset=True, exists_ok=True)
        return gaze, cap


    def remove_duplicate_thumbnails(self, cropsize, threshold):
        for fix in tqdm(self.fixations.values(), unit='fixation', desc='remove_duplicate_thumbnails', disable=False):
            removed_prop = fix.remove_duplicate_thumbnails(cropsize=cropsize, threshold=threshold)

    def fix_paths(self, absolute_path=True):
        return [f.fix_path(absolute_path) for f in self.fixations.values()]


    def samples_paths(self, cropsize):
        sample_paths = []
        for fix in self.fixations.values():
            sample_paths.extend(fix.sample_paths(f'{cropsize}x{cropsize}'))
        return sample_paths

    def create_thumbnails(self, cropsize, skip_exist=False):
        samples = []
        paths = []

        for fix in self.fixations.values():
            fix.make_thumbnail_dir(cropsize=f'{cropsize}x{cropsize}')
            fix_samples = self.gaze[self.gaze['FIXATION_ID'] == fix.fix_id]
            fix_paths = fix_samples.index.map(lambda idx: fix.thumbnail_dir / f'{cropsize}x{cropsize}' / fix.fix_dir / f'img_{idx:02}.png')

            samples.append(fix_samples)
            paths.extend(fix_paths)

        gaze = pd.concat(samples)
        gaze['path'] = paths

        if skip_exist:
            print(f'Skip creating existing thumbnails in: {self.rec_dir}!')
            mask = gaze['path'].map(lambda p: not p.is_file())
            gaze = gaze[mask]

        if gaze.empty:
            print(f'Nothing to be done. Thumbnails of recording {self.rec_dir} and size {cropsize}x{cropsize} exist already!')

        for idx, img in load_thumbnails(self.cap, gaze, cropsize=cropsize, dstsize=-1, crop_symmetric=False):
            cv2.imwrite(str(gaze.loc[idx]['path']), img)


    def create_overlays(self, size=200, skip_exist=False):
        paths = []
        indices = []
        fix_samples = {}

        for fix in self.fixations.values():
            samples = self.gaze[self.gaze['FIXATION_ID'] == fix.fix_id]
            index = int(samples.index[0])
            fix_samples[index] = samples
            paths.append(fix.overlay_file)
            indices.append(index)

        gaze = self.gaze.loc[indices]
        gaze['path'] = paths

        if skip_exist:
            print(f'Skip creating existing overlays in: {self.rec_dir}!')
            mask = gaze['path'].map(lambda p: not p.is_file())
            gaze = gaze[mask]

        if gaze.empty:
            print(f'Nothing to be done. All overlays of {self.rec_dir} exist already!')
            return

        for idx, img in load_thumbnails(self.cap, gaze, cropsize=-1, dstsize=-1, crop_symmetric=False):
            points = zip(fix_samples[idx]['POS_X'], fix_samples[idx]['POS_Y'])
            out = kde_splatting(points, 255, img)
            out = cv2.resize(out, (size, size), interpolation=cv2.INTER_AREA)
            cv2.imwrite(str(gaze.loc[idx]['path']), out)


    def extract_features(self, cropsize, gaze_error_pix, normalize=True):
        descriptor = Img2Vec.DeepImageDescriptor(crop_size=cropsize-gaze_error_pix)

        if gaze_error_pix >= cropsize:
            raise ValueError('Gaze error [pixels] must smaller than thumbnail crop size!')

        for fix in tqdm(self.fixations.values(), unit='fixations', desc='feature_extraction'):
            imgs = fix.sample_images(cropsize)
            features = descriptor.img2vec_batched(imgs, normalize=normalize)

            if normalize:
                feature_path = fix.fix_path(f'{cropsize}x{cropsize}') / 'features_unit.npy'
            else:
                feature_path = fix.fix_path(f'{cropsize}x{cropsize}') / 'features.npy'

            np.save(feature_path, features)

        """
        for img_path in tqdm(self.samples_paths(cropsize), unit='samples', desc='feature_extraction'):
            feature_path = img_path.parent / f'vec_{img_path.stem[4:]}.npy'
            img = Image.open(img_path)
            features = descriptor.img2vec_batched(img)
            np.save(feature_path, features)
        """