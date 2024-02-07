import numpy as np
import matplotlib.cm as cm

from matplotlib.colors import Normalize
from scipy.spatial.distance import pdist
from scipy.cluster.hierarchy import linkage, cut_tree
from tqdm import tqdm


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


def load_features(fixations, cropsize, all_samples=True, normalized=False):
    features = []
    lengths = {}

    for fid, fix in tqdm(fixations.items(), unit='fixations', desc='feature_extraction'):

        if normalized:
            feature_path = fix.fix_path(cropsize) / 'features_unit.npy'
        else:
            feature_path = fix.fix_path(cropsize) / 'features.npy'

        vec = np.load(feature_path)

        if len(vec.shape) == 1:
            vec = np.expand_dims(vec, 0)

        if not all_samples:
            vec = np.expand_dims(vec[fix.fix_idx], 0)
        
        lengths[fid] = vec.shape[0]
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
    min_val = embedding.min()
    max_val = embedding.max()
    normalized = (embedding-min_val) / (max_val-min_val)

    normalized = np.clip(normalized, 0, 1)
    normalized = normalized * 0.9 + 0.05
    return normalized
