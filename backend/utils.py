import numpy as np
import pandas as pd
import torch.nn.functional as F
import numpy as np
import json
import gum
import cv2
import Img2Vec
import os
import matplotlib.cm as cm

from matplotlib.colors import Normalize
from tqdm import tqdm
from pathlib import Path
from scipy.stats import entropy
from scipy.spatial.distance import pdist
from scipy.cluster.hierarchy import linkage, cut_tree
from sklearn.cluster import KMeans
from PIL import Image
from tqdm import tqdm
from gazeutils import load_gaze, utils
from gazeutils.thumbnails import load_thumbnails


def mse(img_1, img_2):
    img_1 = img_1.astype(float) / 255
    img_2 = img_2.astype(float) / 255

    err_sq = (img_1- img_2) ** 2
    return np.sqrt(err_sq).mean()

def gaussian_kernel(l=5, sig=1.):
    """\
    creates gaussian kernel with side length `l` and a sigma of `sig`
    """
    ax = np.linspace(-(l - 1) / 2., (l - 1) / 2., l)
    gauss = np.exp(-0.5 * np.square(ax) / np.square(sig))
    kernel = np.outer(gauss, gauss)
    return kernel / np.sum(kernel)


def kde_splatting(points, ks, img):
    cmap = cm.get_cmap('magma')

    if (ks % 2) != 1:
        raise ValueError('KDE kernel size must be odd!')

    height, width, _ = img.shape
    khs = ks // 2
    sig = (ks-1) / 4

    kernel = gaussian_kernel(l=ks, sig=sig)
    density = np.zeros((height+ks, width+ks))

    for xp, yp in points:
        xp = np.clip(xp, 0, width-1).astype(int)
        yp = np.clip(yp, 0, height-1).astype(int)

        density[yp: yp+2*khs+1, xp: xp+2*khs+1] = density[yp: yp+2*khs+1, xp: xp+2*khs+1] + kernel

    density = density[khs: -khs-1, khs: -khs-1]
    density = Normalize(vmin=0, vmax=density.max())(density)

    out = cmap(density) 
    out = (out*255).astype(np.uint8)

    out[..., 0] = out[..., 0]*density + img[..., 0]*(1-density)
    out[..., 1] = out[..., 1]*density + img[..., 1]*(1-density)
    out[..., 2] = out[..., 2]*density + img[..., 2]*(1-density)

    return out.astype(np.uint8)



def shannon_entropy(prob):
    return -1 * np.sum(prob * np.log2(prob))


def pairwise_distances(features):
    num_features = features.shape[0]
    dist_mat = np.zeros((num_features, num_features))

    for i in range(num_features):
        for j in range(i+1, num_features):
            dist_mat[i, j] = dist_mat[j, i] = np.linalg.norm(features[i]-features[j])
    return dist_mat



class Fixation:
    def __init__(self, samples, fix_dir, thumbnail_dir, overlay_file) -> None:
        self.fix_dir = fix_dir
        self.samples = samples
        self.thumbnail_dir = thumbnail_dir
        self.overlay_file = overlay_file
        self.labelDistr = {'u': 1.0}
        self.idx = samples.index[len(samples.index)//2]
        self.positions = []
        self.positions_1d = []

    def make_thumbnail_dir(self, cropsize):
        thumbnail_dir = self.thumbnail_dir / cropsize / self.fix_dir
        thumbnail_dir.mkdir(exist_ok=True, parents=True)
        return thumbnail_dir

    def fix_pos(self):
        idx = len(self.samples.index)//2
        return self.positions[idx]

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

    def nn_input(self, cropsize, num_samples):
        features = self.sample_features(crop_size=cropsize, normalize=True)
        sample_indices = self.nn_input_indices(cropsize, num_samples)

        x = np.stack([features[idx] for idx in sample_indices], axis=0)
        return np.expand_dims(x, axis=0)

    def get_clusters(self, cropsize, n_clusters):
        features = self.sample_features(crop_size=cropsize, normalize=True)

        k = min(features.shape[0], n_clusters)
        kmeans = KMeans(n_clusters=k).fit(features)

        assignment = kmeans.labels_.tolist()
        centroid_indices = [assignment.index(l) for l in range(k)]
        out = centroid_indices.copy()

        idx = 0
        while len(out) < n_clusters:
            out.append(centroid_indices[idx])
            idx = (idx + 1) % k

        return out


    def fixation_index(self, cropsize):
        features = self.sample_features(crop_size=cropsize, normalize=True)
        sim = features @ features.T
        sim = .5 * (sim + 1)
        sample_scores = np.sum(sim, axis=1)
        return np.argmax(sample_scores).item()


    def sample_paths2(self, cropsize):
        return self.samples.index.map(lambda idx: self.thumbnail_dir / cropsize / self.fix_dir / f'img_{idx:02}.png')

    def fix_path(self, cropsize, absolute_path=True):
        fix_idx = self.fixation_index(cropsize)
        return list(self.sample_paths(cropsize, absolute_path))[fix_idx]

    def sample_paths(self, cropsize, absolute_path=True):
        if absolute_path:
            return (self.thumbnail_dir / cropsize / self.fix_dir).glob('*.png')
        else:
            return [str(Path(*p.parts[-3: ])) for p in (self.thumbnail_dir / cropsize / self.fix_dir).glob('*.png')]


    def remove_duplicate_thumbnails(self, cropsize, threshold):
        img_paths = list(self.sample_paths(f'{cropsize}x{cropsize}'))
        imgs = [cv2.cvtColor(cv2.imread(str(p)), cv2.COLOR_BGR2GRAY) for p in img_paths]

        num_imgs = len(imgs)
        indices = list(range(num_imgs))

        for i in range(num_imgs):
            if i not in indices:
                continue

            for j in range(num_imgs):
                if i == j or j not in indices:
                    continue
                if mse(imgs[i], imgs[j]) < threshold:
                    indices.remove(j)

        for idx in range(num_imgs):
            if idx not in indices:
                os.remove(img_paths[idx])
        return len(indices) / num_imgs


    def sample_features(self, crop_size, normalize=False):
        features = []
        for img_path in tqdm(self.sample_paths(crop_size), unit='image patch', desc='feature_extraction', disable=True):
            feature_path = img_path.parent / f'vec_{img_path.stem[4:]}.npy'
            vec = np.squeeze(np.load(feature_path)).T
            if normalize:
                vec = vec / np.linalg.norm(vec, ord=2, axis=0)
            features.append(vec)
        return np.stack(features, axis=1).T


    def json_dict(self, cropsize):
        fix_idx = self.fixation_index(cropsize)
        distances = np.linalg.norm(np.array(self.positions) - np.array(self.positions[fix_idx]), axis=1)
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
                'fix_idx': fix_idx}


class Recording:
    def __init__(self, rec_dir, thumbnail_dir, overlay_dir, gaze_config_file, resampling_args=None) -> None:
        self.gaze, self.cap = self.load_recording(rec_dir, gaze_config_file)
        self.rec_dir = rec_dir
        self.thumbnail_dir = thumbnail_dir
        self.overlay_dir = overlay_dir

        if resampling_args is not None:
            self.gaze = gum.uncertainty_resampling(self.gaze, var=resampling_args['gaze_error_pix'], size=resampling_args['sampling_factor'])
        self.fixations = {}

        for fix_id, gaze_fix in self.gaze.groupby('FIXATION_ID'):
            fix_subdir = Path(rec_dir.stem) / f'{int(fix_id):02}'
            overlay_file = overlay_dir / f'{rec_dir.stem}_{int(fix_id):02}.png'
            self.fixations[f'{rec_dir.stem}_{int(fix_id):02}'] = Fixation(gaze_fix, fix_subdir, thumbnail_dir, overlay_file)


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


    def create_thumbnails(self, cropsize):
        samples = []
        paths = []

        for fix in self.fixations.values():
            fix.make_thumbnail_dir(cropsize=f'{cropsize}x{cropsize}')
            samples.append(fix.samples)
            paths.extend(fix.sample_paths2(f'{cropsize}x{cropsize}'))

        gaze = pd.concat(samples)
        gaze['path'] = paths

        mask = gaze['path'].map(lambda p: not p.is_file())
        gaze = gaze[mask]

        if gaze.empty:
            print(f'Thumbnails for recording {self.rec_dir} of size {cropsize}x{cropsize} exist already!')

        for idx, img in load_thumbnails(self.cap, gaze, cropsize=cropsize, dstsize=-1, crop_symmetric=False):
            cv2.imwrite(str(gaze.loc[idx]['path']), img)


    def create_overlays(self, size=200):
        paths = []
        indices = []
        fix_samples = {}

        for fix in self.fixations.values():
            indices.append(fix.idx)
            fix_samples[fix.idx] = fix.samples
            paths.append(fix.overlay_file)

        gaze = self.gaze.loc[indices]
        gaze['path'] = paths

        mask = gaze['path'].map(lambda p: not p.is_file())
        gaze = gaze[mask]

        if gaze.empty:
            print(f'Overlays for recording {self.rec_dir} exist already!')

        for idx, img in load_thumbnails(self.cap, gaze, cropsize=-1, dstsize=-1, crop_symmetric=False):
            points = zip(fix_samples[idx]['POS_X'], fix_samples[idx]['POS_Y'])
            out = kde_splatting(points, 255, img)
            out = cv2.resize(out, (size, size), interpolation=cv2.INTER_AREA)
            cv2.imwrite(str(gaze.loc[idx]['path']), out)

    def extract_features(self, cropsize, gaze_error_pix, batch_size=5):
        descriptor = Img2Vec.DeepImageDescriptor(crop_size=cropsize-gaze_error_pix, num_random_samples=batch_size)

        if gaze_error_pix >= cropsize:
            raise ValueError('Gaze error [pixels] must smaller than thumbnail crop size!')

        for img_path in tqdm(self.samples_paths(cropsize), unit='samples', desc='feature_extraction'):
            feature_path = img_path.parent / f'vec_{img_path.stem[4:]}.npy'
            img = Image.open(img_path)
            features = descriptor.img2vec_batched(img)
            np.save(feature_path, features)


def load_features(img_files):
    features = []
    lengths = []

    for img_path in tqdm(img_files, unit='image patch', desc='feature_extraction'):
        feature_path = img_path.parent / f'vec_{img_path.stem[4:]}.npy'
        vec = np.squeeze(np.load(feature_path))
        vec = np.expand_dims(vec, axis=0)
        lengths.append(vec.shape[0])
        features.append(vec)
    return np.concatenate(features, axis=0), lengths


def cluster(selected_fix_id, num_clusters, fixations):
    if len(selected_fix_id) == 0:
        return {}

    if len(selected_fix_id) == 1:
        fid = selected_fix_id[0]
        return {fid: {'assigned': [fid], 'size': 1, 'centroid_var': 0}}

    pos = [fixations[fid].fix_pos() for fid in selected_fix_id]
    dists = pdist(pos)

    Z = linkage(dists, method='ward', metric='euclidean')
    cut = cut_tree(Z, num_clusters)

    membership = {}
    for idx, label in enumerate(cut[:, 0]):
        membership[label] = membership.get(label, []) + [selected_fix_id[idx]]

    out = {}
    for label, assigned in list(membership.items()):
        intersection = list(set(assigned).intersection(selected_fix_id))
        if len(intersection) > 0:
            print(f'found subset of size: {len(intersection)}')
            pos_list = [fixations[fid].fix_pos() for fid in intersection]

            centroid_mean = np.mean(pos_list, axis=0)
            dists_to_mean = np.linalg.norm(pos_list-centroid_mean, axis=1)
            centroid_var = np.var(dists_to_mean)
            centroid_idx = intersection[np.argmin(dists_to_mean)]
            out[centroid_idx] = {'assigned': intersection, 'size': len(intersection), 'centroid_var': centroid_var.item()}
    return out


def normalize_embedding(embedding):
    #min_val = -10
    min_val = embedding.min()
    #max_val = 20
    max_val = embedding.max()
    normalized = (embedding-min_val) / (max_val-min_val)
    normalized = np.clip(normalized, 0, 1)
    return normalized
