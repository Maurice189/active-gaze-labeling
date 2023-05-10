import numpy as np
import pandas as pd
import torch.nn.functional as F
import numpy as np
import json
import gum
import cv2
import Img2Vec

from tqdm import tqdm
from pathlib import Path
from scipy.stats import entropy
from sklearn.neighbors import KNeighborsClassifier
from scipy.spatial.distance import pdist
from scipy.cluster.hierarchy import linkage, cut_tree
from PIL import Image
from tqdm import tqdm
from gazeutils import load_gaze, utils
from gazeutils.thumbnails import load_thumbnails
from umap_pytorch import PUMAP, load_pumap


def shannon_entropy(prob):
    return -1 * np.sum(prob * np.log2(prob))


class Fixation:
    def __init__(self, samples, fix_dir, thumbnail_dir) -> None:
        self.fix_dir = fix_dir
        self.samples = samples
        self.thumbnail_dir = thumbnail_dir
        self.labelDistr = {'u': 1.0}
        self.idx = samples.index[len(samples.index)//2]
        self.positions = []

    def make_thumbnail_dir(self, cropsize):
        thumbnail_dir = self.thumbnail_dir / cropsize / self.fix_dir
        thumbnail_dir.mkdir(exist_ok=True, parents=True)
        return thumbnail_dir

    def fix_pos(self):
        idx = len(self.samples.index)//2
        return self.positions[idx]

    def reset_label_distribution(self):
        self.labelDistr = {'u': 1.0}

    def fix_idx(self, cropsize):
        features = self.sample_features(crop_size=cropsize, normalize=True, include_resampled=True)
        sim = features @ features.T
        sim = .5 * (sim + 1)
        sample_scores = np.sum(sim, axis=1)
        return np.argmax(sample_scores).item()


    def fix_path(self, cropsize, absolute_path=True):
        if absolute_path:
            return self.thumbnail_dir / cropsize / self.fix_dir / f'img_{self.idx:02}.png'
        else:
            return Path(*self.fix_dir.parts[-2:]) / f'img_{self.idx:02}.png'


    def sample_paths(self, cropsize, absolute_path=True):
        if absolute_path:
            return self.samples.index.map(lambda idx: self.thumbnail_dir / cropsize / self.fix_dir / f'img_{idx:02}.png')
        else:
            return self.samples.index.map(lambda idx: str(Path(*self.fix_dir.parts[-2:]) / f'img_{idx:02}.png'))


    def sample_feature(self, img_path, normalize=False, include_resampled=True):
        feature_path = img_path.parent / f'vec_{img_path.stem[4:]}.npy'
        vec = np.squeeze(np.load(feature_path)).T
        if normalize:
            vec = vec / np.linalg.norm(vec, ord=2, axis=0)
        if not include_resampled:
            vec = vec[:1]
        return vec.T

    def sample_features(self, crop_size, normalize=False, include_resampled=True):
        features = []
        for img_path in tqdm(self.sample_paths(crop_size), unit='image patch', desc='feature_extraction', disable=True):
            feature_path = img_path.parent / f'vec_{img_path.stem[4:]}.npy'
            vec = np.squeeze(np.load(feature_path)).T
            if normalize:
                vec = vec / np.linalg.norm(vec, ord=2, axis=0)

            if not include_resampled:
                vec = vec[:1]

            features.append(vec)
        return np.concatenate(features, axis=1).T

    def json_dict(self, cropsize):
        idx = self.fix_idx(cropsize)
        #self.idx = self.samples.index[idx]

        distances = np.linalg.norm(np.array(self.positions) - np.array(self.positions[idx]), axis=1)
        # Normalize distances to [0, 1]. 
        # The maximum distance is the diagonal from the top left (0, 0) corner to the bottom righter (1, 1) corner, which is sqrt(2)
        distances = distances / np.sqrt(2)
        distances = distances.tolist()

        ranks = list(range(len(distances)))
        ranks.sort(key=lambda idx: distances[idx])

        return {'filename': str(self.fix_path(absolute_path=False, cropsize=cropsize)),
                'filenames': self.sample_paths(absolute_path=False, cropsize=cropsize).tolist(),
                'positions': self.positions,
                'labelDistr': self.labelDistr,
                'distances': distances,
                'distRanks': ranks,
                'fix_idx': idx}


class Recording:
    def __init__(self, rec_dir, thumbnail_dir, gaze_config_file, resampling_args=None) -> None:
        self.gaze, self.cap = self.load_recording(rec_dir, gaze_config_file)
        self.rec_dir = rec_dir
        self.thumbnail_dir = thumbnail_dir

        if resampling_args is not None:
            self.gaze = gum.uncertainty_resampling(self.gaze, var=resampling_args['gaze_error_pix'], size=resampling_args['sampling_factor'])
        self.fixations = {}

        for fix_id, gaze_fix in self.gaze.groupby('FIXATION_ID'):
            fix_subdir = Path(rec_dir.stem) / f'{int(fix_id):02}'
            self.fixations[f'{rec_dir.stem}_{int(fix_id):02}'] = Fixation(gaze_fix, fix_subdir, thumbnail_dir)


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
            paths.extend(fix.sample_paths(f'{cropsize}x{cropsize}'))

        gaze = pd.concat(samples)
        gaze['path'] = paths

        mask = gaze['path'].map(lambda p: not p.is_file())
        gaze = gaze[mask]

        if gaze.empty:
            print(f'Thumbnails for recording {self.rec_dir} of size {cropsize}x{cropsize} exist already!')

        for idx, img in enumerate(load_thumbnails(self.cap, gaze, cropsize=cropsize, dstsize=-1, crop_symmetric=False)):
            cv2.imwrite(str(gaze.iloc[idx]['path']), img)


    def extract_features(self, cropsize, gaze_error_pix, batch_size=5):
        descriptor = Img2Vec.DeepImageDescriptor(crop_size=cropsize-gaze_error_pix, num_random_samples=batch_size)

        if gaze_error_pix >= cropsize:
            raise ValueError('Gaze error [pixels] must smaller than thumbnail crop size!')

        for img_path in tqdm(self.samples_paths(cropsize), unit='samples', desc='feature_extraction'):
            feature_path = img_path.parent / f'vec_{img_path.stem[4:]}.npy'
            img = Image.open(img_path)
            features = descriptor.img2vec_batched(img)
            np.save(feature_path, features)


def load_features(img_files, include_resampled=False):
    features = []
    lengths = []

    for img_path in tqdm(img_files, unit='image patch', desc='feature_extraction'):
        feature_path = img_path.parent / f'vec_{img_path.stem[4:]}.npy'
        vec = np.squeeze(np.load(feature_path))
        if not include_resampled:
            vec = np.expand_dims(vec[0], axis=0)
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
    #import matplotlib.pyplot as plt
    #plt.hist(embedding.flatten(), bins=100, density=True)
    #plt.show()

    min_val = -10
    #min_val = embedding.min()

    max_val = 20
    #max_val = embedding.max()

    normalized = (embedding-min_val) / (max_val-min_val)
    normalized = np.clip(normalized, 0, 1)
    return normalized


def get_label_assignment(clusters, indices):
    assignment = []
    for idx in indices:
        for label, cluster in clusters.items():
            if idx in cluster['assigned']:
                assignment.append(label)
    
    if len(indices) != len(assignment):
        raise ValueError('ERROR: Some sample points are assigned to more than one label!')
    return assignment


def predict_labels(training_points, testing_points, training_labels):
    knn = KNeighborsClassifier(n_neighbors=50).fit(training_points, training_labels)
    kneighbors = knn.kneighbors(testing_points, return_distance=False)

    new_labels = []
    confidence = []

    for neighbor_indices in kneighbors.tolist():
        neighbor_labels = [training_labels[idx] for idx in neighbor_indices]
        unique_labels, counts = np.unique(neighbor_labels, return_counts=True)

        target_label = unique_labels[np.argmax(counts)]
        new_labels.append(target_label.item())
        confidence.append(entropy(counts/counts.sum()).item())
        if confidence[-1] > 0:
            print(confidence[-1])

    return new_labels, confidence


def get_assignment(labels, size):
    assignment = np.ones(size) * -1
    for idx, cluster in enumerate(labels.values()):
        assignment[cluster['assigned']] = idx
    return assignment



def fix_label_assignment(fixations, labels):
    fix_labels = {}
    for fid in fixations.keys():
        for label, v in labels.items():
            if fid in v['assigned']:
                fix_labels[fid] = label
                break
        else:
            raise ValueError(f'Fixation with id {fid} has no assigned label!')
    return fix_labels


def labels_hex2bgr(labels):
    colors = {}
    def hex2bgr(hex_str):
        r = hex_str[1:3]
        g = hex_str[3:5]
        b = hex_str[5:7]
        return (int(b, 16), int(g, 16), int(r, 16))
    for label, group in labels.items():
        colors[label] = hex2bgr(group['color'])
    return colors
