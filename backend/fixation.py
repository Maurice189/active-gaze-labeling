import numpy as np
import numpy as np
import cv2
import os

from pathlib import Path
from PIL import Image
from utils import mse

class Fixation:
    def __init__(self, fix_id, fix_dir, thumbnail_dir, overlay_file) -> None:
        self.fix_dir = fix_dir
        self.fix_id = fix_id
        self.thumbnail_dir = thumbnail_dir
        self.overlay_file = overlay_file
        self.labelDistr = {'u': 1.0}
        self.positions = []
        self.positions_1d = []

    def make_thumbnail_dir(self, cropsize):
        thumbnail_dir = self.thumbnail_dir / cropsize / self.fix_dir
        thumbnail_dir.mkdir(exist_ok=True, parents=True)
        return thumbnail_dir

    def reset_label_distribution(self):
        self.labelDistr = {'u': 1.0}

    def nn_input_indices(self, cropsize, num_samples):
        num_features = len(list(self.sample_paths(cropsize=cropsize)))
        sample_indices = range(num_features)

        if num_features > num_samples:
            step_size = int(np.floor(num_features / num_samples))
            sample_indices = sample_indices[::step_size]
        else:
            repeat_count = int(np.ceil(num_samples / num_features))
            sample_indices = np.tile(sample_indices, repeat_count)
        return sample_indices[:num_samples]


    def nn_input(self, cropsize, num_samples, random_shuffle=False):
        features = self.sample_features(crop_size=cropsize, normalize=False)
        sample_indices = self.nn_input_indices(cropsize, num_samples)

        if random_shuffle:
            sample_indices = np.random.permutation(sample_indices)

        x = np.stack([features[idx] for idx in sample_indices], axis=0)
        return np.expand_dims(x, axis=0)


    def fixation_index(self, cropsize):
        features = self.sample_features(crop_size=cropsize, normalize=True)
        sim = features @ features.T
        sim = .5 * (sim + 1)
        sample_scores = np.sum(sim, axis=1)
        idx = np.argmax(sample_scores).item()
        return idx


    def sample_paths2(self, indices, cropsize):
        return indices.map(lambda idx: self.thumbnail_dir / cropsize / self.fix_dir / f'img_{idx:02}.png')

    """
    def fix_path(self, cropsize, absolute_path=True):
        fix_idx = self.fixation_index(cropsize)
        return list(self.sample_paths(cropsize, absolute_path))[fix_idx]
    """
    def fix_path(self, cropsize, absolute_path=True):
        if absolute_path:
            return self.thumbnail_dir / cropsize / self.fix_dir
        else:
            return self.fix_dir

    def sample_paths(self, cropsize, absolute_path=True):
        if absolute_path:
            return (self.thumbnail_dir / cropsize / self.fix_dir).glob('*.png')
        else:
            return [str(Path(*p.parts[-3: ])) for p in (self.thumbnail_dir / cropsize / self.fix_dir).glob('*.png')]

    def sample_images(self, cropsize):
        sample_imgs = []
        for img_path in self.sample_paths(f'{cropsize}x{cropsize}'):
            sample_imgs.append(Image.open(img_path))
        return sample_imgs

    def remove_duplicate_thumbnails(self, cropsize, threshold):
        img_paths = list(self.sample_paths(f'{cropsize}x{cropsize}'))
        imgs = [cv2.cvtColor(cv2.imread(str(p)), cv2.COLOR_BGR2GRAY) for p in img_paths]

        num_imgs = len(imgs)
        img_indices = list(range(num_imgs))

        for i in range(num_imgs):
            if i not in img_indices:
                continue

            for j in range(num_imgs):
                if i == j or j not in img_indices:
                    continue
                if mse(imgs[i], imgs[j]) < threshold:
                    img_indices.remove(j)

        for idx in range(num_imgs):
            if idx not in img_indices:
                os.remove(img_paths[idx])

        return len(img_indices)


    def sample_features(self, crop_size, normalize=False):
        fix_path = self.fix_path(crop_size)
        if normalize:
            vec = np.load(fix_path / 'features_unit.npy')
        else:
            vec = np.load(fix_path / 'features.npy')

        if len(vec.shape) == 1:
            vec = np.expand_dims(vec, 0)
        return vec

    def precompute(self, cropsize):
        self.fix_idx = self.fixation_index(cropsize)

    def json_dict(self, cropsize):
        distances = np.linalg.norm(np.array(self.positions) - np.array(self.positions[self.fix_idx]), axis=1)
        # Normalize distances to [0, 1]. 
        # The maximum distance is the diagonal from the top left (0, 0) corner to the bottom righter (1, 1) corner, which is sqrt(2)
        distances = distances / np.sqrt(2)
        distances = distances.tolist()

        return {
                'filenames': self.sample_paths(absolute_path=False, cropsize=cropsize),
                'positions': self.positions,
                'positions_1d': self.positions_1d,
                'labelDistr': self.labelDistr,
                'distances': distances,
                'fix_idx': self.fix_idx}
