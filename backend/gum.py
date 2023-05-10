import pandas as pd
import numpy as np
import gaze_thumbnails
import Img2Vec
import cv2
import matplotlib.pyplot as plt
import pickle
import json
from gazeutils import load_gaze, utils, thumbnails, density_2d

from umap import UMAP
from pathlib import Path
from tqdm import tqdm 
from PIL import Image

from scipy.stats import multivariate_normal 
from sklearn.neighbors import KernelDensity
from scipy.interpolate import RectBivariateSpline

"""
if debug:
    cv2.imshow('thumbnail preview', img)
    if cv2.waitKey(0) & 0xff == ord('q'):
        break
"""

PUBLIC_DIR = Path(__file__).resolve().parent.parent / 'public' / 'Kunstausstellung'

def loadState(path):
    root_dir = PUBLIC_DIR / 'savefiles' / path
    with open(root_dir / 'umap', 'rb') as f:
        state_umap = pickle.load(f)
        with open(root_dir / 'labels.json', 'r') as f:
            return {
                'labels': json.load(f), 
                'state_umap': state_umap
            }


def fix_extract_features(gaze_groups, descriptor):
    descriptor = Img2Vec.DeepImageDescriptor()
    combined_features = []
    combined_encoding = []
    #for name, fix_group in tqdm(df_gaze.groupby('fixation id'), disable=False, unit='fixation'):
    for name, fix_group in gaze_groups:
        thumbnails = gaze_thumbnails.load_thumbnails(cap, fix_group, 150, -1)
        features = extract_features(thumbnails, descriptor)
        combined_features.extend(features)
        combined_encoding.extend([name] * len(features))

    combined_encoding = np.array(combined_encoding)
    combined_features = np.vstack(combined_features)
    return combined_features, combined_encoding


def normalize_embedding(embedding):
    return (embedding - np.min(embedding)) / (np.max(embedding) - np.min(embedding))


def fit_transform_2D(features, kwargs):
    umap = UMAP(n_components=2, n_neighbors=kwargs['n_neighbors'], min_dist=kwargs['min_dist'])
    umap.fit(features)
    return umap


def extract_features(thumbnails, descriptor):
    features = []
    for img in tqdm(thumbnails, total=len(thumbnails), unit='samples', desc='extract_features', disable=False):
        img = Image.fromarray(img)
        vec = descriptor.img2vec(img)
        features.append(vec)
    return features


def create_gaze_table(gaze_file, cap):
    gaze = pd.read_csv(gaze_file)
    gaze = gaze[gaze['fixation id'].notna()]

    df = pd.DataFrame()
    df['POS_FRAME'] = gaze_thumbnails.frame_from_timestamp(cap, gaze['timestamp [ns]'])
    df['FIX_ID'] = gaze['fixation id']
    df['POS_X'] = gaze['gaze x [px]']
    df['POS_Y'] = gaze['gaze y [px]']
    #df = gaze_thumbnails.aggregate_by_frame(df)
    return df.astype(int)


def create_fix_table(fix_file, cap):
    fix = pd.read_csv(fix_file)
    start_frames = gaze_thumbnails.frame_from_timestamp(cap, fix['start timestamp [ns]'])
    end_frames = gaze_thumbnails.frame_from_timestamp(cap, fix['end timestamp [ns]'])
    df = pd.DataFrame()
    df['FIX_ID'] = fix['fixation id']
    df['POS_X'] = fix['fixation x [px]']
    df['POS_Y'] = fix['fixation y [px]']
    df['POS_FRAME'] = .5*(end_frames-start_frames)+start_frames
    df = df.astype(int)
    return df


def inter(grid_points, width, height):
    xn, yn = grid_points.shape

    x = np.linspace(0, width, xn)
    y = np.linspace(0, height, yn)

    interp = RectBivariateSpline(x, y, grid_points, kx=3, ky=3)

    XX, YY = np.meshgrid(np.arange(width), np.arange(height))
    img = interp.ev(XX.ravel(), YY.ravel()).reshape(XX.shape)

    img = (img-img.min()) / (img.max()-img.min())
    img = (img * 255).astype(np.uint8)

    cv2.imshow('heatmap', np.flip(img, 0))
    cv2.waitKey(0)
    #plt.imshow(img)
    #plt.show()

def density_estimation_2d_(embedding, domain_size, bandwidth=.5, num_samples=1000):
    dom_x = np.linspace(0, domain_size[0], num_samples)
    dom_y = np.linspace(0, domain_size[1], num_samples)
    return density_2d.density_on_domain(embedding, dom_x, dom_y, bandwidth=bandwidth)
    
def gaussian_kernel(l=5, sig=1.):
    ax = np.linspace(-(l - 1) / 2., (l - 1) / 2., l)
    gauss = np.exp(-0.5 * np.square(ax) / np.square(sig))
    kernel = np.outer(gauss, gauss)
    return kernel / np.sum(kernel)


def kernel_2d_mask(cov, ksize):
    ax = np.linspace(-(ksize - 1) / 2., (ksize - 1) / 2., ksize)
    XX, YY = np.meshgrid(ax, ax)
    xy = np.stack((XX.ravel(), YY.ravel()), axis=1)
    gauss = multivariate_normal.pdf(xy, mean=[0, 0], cov=cov)
    gauss = gauss / np.sum(gauss)
    return gauss.reshape(XX.shape)


def heatmap_adaptive(fixations, fix_cov, ksize, width, height, label_colors=None, fix_labels=None):
    if (ksize % 2) != 1:
        raise ValueError('Kernel size must be uneven!')

    ksh = ksize // 2
    img = np.zeros((height+ksize, width+ksize, 3), dtype=np.float32)
    labels_mask = {label: np.zeros((height+ksize, width+ksize), dtype=np.float32) for label in label_colors.keys()}

    for fid in tqdm(fixations.keys(), desc='heatmap_adaptive'):
        xn, yn = fixations[fid].fix_pos()

        label = fix_labels[fid]
        ch_b, ch_g, ch_r = label_colors[label]

        xp = int(width*xn) + ksh
        yp = int(height*yn) + ksh

        mask = kernel_2d_mask(fix_cov[fid], ksize=ksize)
        #mask = kernel_2d_mask(8, ksize=ksize)
        #mask = 1 - np.exp(-5*mask)
        #print(mask)

        labels_mask[label][yp-ksh: yp+ksh+1, xp-ksh: xp+ksh+1] = mask + labels_mask[label][yp-ksh: yp+ksh+1, xp-ksh: xp+ksh+1]

        img[yp-ksh: yp+ksh+1, xp-ksh: xp+ksh+1][..., 0] = (ch_b * mask) + img[yp-ksh: yp+ksh+1, xp-ksh: xp+ksh+1][..., 0]
        img[yp-ksh: yp+ksh+1, xp-ksh: xp+ksh+1][..., 1] = (ch_g * mask) + img[yp-ksh: yp+ksh+1, xp-ksh: xp+ksh+1][..., 1]
        img[yp-ksh: yp+ksh+1, xp-ksh: xp+ksh+1][..., 2] = (ch_r * mask) + img[yp-ksh: yp+ksh+1, xp-ksh: xp+ksh+1][..., 2]

    img = img[ksh: -ksh-1, ksh: -ksh-1]
    img = (img-img.min()) / (img.max()-img.min())
    img = (255*img).astype(np.uint8)
    img = np.flip(img, 0)

    for label, mask in labels_mask.items():
        mask = mask[ksh: -ksh-1, ksh: -ksh-1]
        mask = (mask-mask.min()) / (mask.max()-mask.min())
        mask = (255*mask).astype(np.uint8)
        mask = np.flip(mask, 0)
        cv2.imshow(label, mask)
        cv2.waitKey(0)

    cv2.imshow('heatmap', img)
    cv2.waitKey(0)


def heatmap(norm_points_2d, width, height, colors=None, sig=3):
    ksh = max(1, int(sig*2))
    ks = 2*ksh+1

    img = np.zeros((height+ks, width+ks, 3), dtype=np.float32)
    mask = gaussian_kernel(ks, sig)
    #mask = 1 - np.exp(-5*mask)

    for n, (xn, yn) in enumerate(norm_points_2d):
        xp = int(width*xn) + ksh
        yp = int(height*yn) + ksh

        ch_b, ch_g, ch_r = [255]*3 if colors is None else colors[n] 

        img[yp-ksh: yp+ksh+1, xp-ksh: xp+ksh+1][..., 0] = (ch_b * mask) + img[yp-ksh: yp+ksh+1, xp-ksh: xp+ksh+1][..., 0]
        img[yp-ksh: yp+ksh+1, xp-ksh: xp+ksh+1][..., 1] = (ch_g * mask) + img[yp-ksh: yp+ksh+1, xp-ksh: xp+ksh+1][..., 1]
        img[yp-ksh: yp+ksh+1, xp-ksh: xp+ksh+1][..., 2] = (ch_r * mask) + img[yp-ksh: yp+ksh+1, xp-ksh: xp+ksh+1][..., 2]

    img = img[ksh: -ksh-1, ksh: -ksh-1]
    img = (img-img.min()) / (img.max()-img.min())
    img = (255*img).astype(np.uint8)
    #img = np.flip(img, 0)

    return img
    #cv2.imshow('heatmap', img)
    #cv2.waitKey(0)


def screen2image(cap, sample, fix, descriptor, kwargs):
    fix_thumbnails = thumbnails.load_thumbnails(cap, fix, kwargs['crop_size'], dstsize=-1, crop_symmetric=False)
    fix_features = extract_features(list(fix_thumbnails), descriptor)

    sample_thumbnails = thumbnails.load_thumbnails(cap, sample, kwargs['crop_size'], dstsize=-1, crop_symmetric=False)
    sample_features = extract_features(list(sample_thumbnails), descriptor)

    transform_2d = fit_transform_2D(fix_features, kwargs)

    fix_embedding = transform_2d.transform(fix_features)
    sample_embedding = transform_2d.transform(sample_features)

    return sample_embedding, fix_embedding

def img_squared_grid(imgs, dst_size=(800, 800)):
    count = len(imgs)
    h, w, c = imgs[0].shape

    length = np.ceil(np.sqrt(count)).astype(int)
    img_grid = np.zeros((h*length, w*length, c), np.uint8)

    for x in range(length):
        for y in range(length):
            if (x*length)+y < len(imgs):
                img_grid[y*h: (y+1)*h, x*w: (x+1)*w] = imgs[(x*length)+y]
    return cv2.resize(img_grid, dst_size, interpolation=cv2.INTER_AREA)


def plot_fixation(sample_thumbnails, sample_coord_is, sample_coord_ss, indices):
    max_is, max_ss, fix_is = indices

    fig = plt.figure()
    fig.set_figheight(10)
    fig.set_figwidth(15)

    gs = fig.add_gridspec(2,4)

    ax00 = fig.add_subplot(gs[0, 0])
    ax10 = fig.add_subplot(gs[1, 0])

    ax01 = fig.add_subplot(gs[0, 1])
    ax11 = fig.add_subplot(gs[1, 1])

    ax3 = fig.add_subplot(gs[:, 2:])

    sample_thumbnails[fix_is] = cv2.rectangle(sample_thumbnails[fix_is], (5, 5), (25, 25), (255, 0, 0), thickness=-1, lineType=cv2.LINE_AA)
    sample_thumbnails[fix_is] = cv2.rectangle(sample_thumbnails[fix_is], (25, 5), (45, 25), (0, 255, 0), thickness=1, lineType=cv2.LINE_AA)
    sample_thumbnails[fix_is] = cv2.rectangle(sample_thumbnails[fix_is], (45, 5), (65, 25), (0, 0, 255), thickness=1, lineType=cv2.LINE_AA)

    sample_thumbnails[max_is] = cv2.rectangle(sample_thumbnails[max_is], (5, 5), (25, 25), (255, 0, 0), thickness=1, lineType=cv2.LINE_AA)
    sample_thumbnails[max_is] = cv2.rectangle(sample_thumbnails[max_is], (25, 5), (45, 25), (0, 255, 0), thickness=-1, lineType=cv2.LINE_AA)
    sample_thumbnails[max_is] = cv2.rectangle(sample_thumbnails[max_is], (45, 5), (65, 25), (0, 0, 255), thickness=1, lineType=cv2.LINE_AA)

    sample_thumbnails[max_ss] = cv2.rectangle(sample_thumbnails[max_ss], (5, 5), (25, 25), (255, 0, 0), thickness=1, lineType=cv2.LINE_AA)
    sample_thumbnails[max_ss] = cv2.rectangle(sample_thumbnails[max_ss], (25, 5), (45, 25), (0, 0, 255), thickness=1, lineType=cv2.LINE_AA)
    sample_thumbnails[max_ss] = cv2.rectangle(sample_thumbnails[max_ss], (45, 5), (65, 25), (0, 0, 255), thickness=-1, lineType=cv2.LINE_AA)

    merged_thumbnails = img_squared_grid(sample_thumbnails)

    c = ['#eeeeee'] * len(sample_thumbnails)
    c[max_ss] = '#ff0000'

    ax01.set_facecolor((0, 0, 0))
    ax01.set_title('Density - Screen coordinates')
    density_estimation_2d(ax01, sample_coord_ss, max_xy=(1080, 1080), min_xy=(0, 0), bandwidth=10.0)
    ax01.scatter(fix_coord_ss[:, 0], fix_coord_ss[:, 1], c='blue', marker='x', s=35)

    ax11.set_facecolor((0, 0, 0))
    ax11.set_title('Density - Image coordinates')
    density_estimation_2d(ax11, sample_coord_is, max_xy=(20, 25), min_xy=(-20, -15), bandwidth=.5)
    ax11.scatter(sample_coord_is[fix_is, 0], sample_coord_is[fix_is, 1], c='blue', marker='x', s=35)

    ax00.set_facecolor((0, 0, 0))
    ax00.scatter(sample_coord_ss[:, 0], sample_coord_ss[:, 1], c=c, alpha=.3, s=20)
    ax00.scatter(fix_coord_ss[:, 0], fix_coord_ss[:, 1], c='blue', marker='x', s=35)
    ax00.set_title('Samples - Screen coordinates')
    ax00.set_xlim(0, 1080)
    ax00.set_ylim(0, 1080)

    c = ['#eeeeee'] * len(sample_thumbnails)
    c[max_is] = '#00ff00'

    ax10.set_facecolor((0, 0, 0))
    ax10.scatter(sample_coord_is[:, 0], sample_coord_is[:, 1], c=c, alpha=.3, s=20)
    ax10.scatter(sample_coord_is[fix_is, 0], sample_coord_is[fix_is, 1], c='blue', marker='x', s=35)

    ax10.set_title('Samples - Image coordinates')
    ax10.set_xlim(-20, 20)
    ax10.set_ylim(-15, 25)

    ax3.axis('off')
    ax3.set_title(f'#{fix_idx} --- B: fixation; G: outlier image; R: outlier spatial')
    ax3.imshow(cv2.cvtColor(merged_thumbnails, cv2.COLOR_BGR2RGB))

    plt.show()


def get_dist(points, p):
    xdiff = points[:, 0] - p[0]
    ydiff = points[:, 1] - p[1]
    dist = np.sqrt(xdiff**2 + ydiff**2)
    return dist


def uncertainty_resampling(samples, var=12.5, size=1):
    new_samples = []
    cov = np.eye(2) * var

    for _, row in samples.iterrows():
        mean = row[['POS_X', 'POS_Y']]
        for ps in multivariate_normal.rvs(mean, cov, size=size):
            row['POS_X'] = ps[0]
            row['POS_Y'] = ps[1]
            new_samples.append(row.copy(deep=True))
    return pd.DataFrame.from_records(new_samples)


"""
def uncertainty_resampling(fix_samples, bandwidth, samples_per_fix):
    new_samples = []
    fix_id = fix_samples.iloc[0]['FIXATION_ID']

    for frame, frame_samples in fix_samples.groupby('POS_FRAME'):
        samples_per_frame = np.round(samples_per_fix * len(frame_samples.index) / len(fix_samples.index)).astype(int)
        if samples_per_frame > 0:
            points_2d = frame_samples[['POS_X', 'POS_Y']].to_numpy()
            kde = KernelDensity(bandwidth=bandwidth, kernel='gaussian').fit(points_2d)
            resampled = kde.sample(samples_per_frame)
            df = pd.DataFrame({'POS_X': resampled[:, 0], 'POS_Y': resampled[:, 1], 'POS_FRAME': frame, 'FIXATION_ID': fix_id})
            new_samples.append(df)
    return pd.concat(new_samples)
"""


"""
def uncertainty_resampling(samples, bandwidth, num_samples=15):
    new_samples = []
    for fix_id, fix_samples in samples.groupby('FIXATION_ID'):
        for frame, frame_samples in fix_samples.groupby('POS_FRAME'):
            samples_per_frame = np.round(num_samples * len(frame_samples.index) / len(fix_samples.index)).astype(int)
            if samples_per_frame > 0:
                points_2d = frame_samples[['POS_X', 'POS_Y']].to_numpy()
                kde = KernelDensity(bandwidth=bandwidth, kernel='gaussian').fit(points_2d)
                resampled = kde.sample(samples_per_frame)
                df = pd.DataFrame({'POS_X': resampled[:, 0], 'POS_Y': resampled[:, 1], 'POS_FRAME': frame, 'FIXATION_ID': fix_id})
                new_samples.append(df)
    return pd.concat(new_samples)
"""


def distance_analysis(sample, fix, sample_embedding, fix_embedding):
    all_dist_is = []
    all_dist_ss = []

    def sample_density_1d(train_samples, bandwidth=.1, num_samples=1000):
        kde_is = KernelDensity(bandwidth=bandwidth).fit(train_samples.reshape(-1, 1))
        domain = np.linspace(0, train_samples.max(), num_samples)
        score = kde_is.score_samples(domain.reshape(-1, 1))
        return domain, np.exp(score)

    for fix_idx in range(1, len(fix)):
        fix_mask = fix['fixation id'] == fix_idx
        fix_coord_ss = fix[fix_mask][['xpos', 'ypos']].to_numpy()
        fix_coord_is = fix_embedding[fix_mask]

        sample_mask = sample['fixation id'] == fix_idx
        sample_coord_ss = sample[sample_mask][['xpos', 'ypos']].to_numpy()
        sample_coord_is = sample_embedding[sample_mask]

        dist_is = get_dist(sample_coord_is, fix_coord_is[0])
        dist_ss = get_dist(sample_coord_ss, fix_coord_ss[0])

        all_dist_is.append(dist_is)
        all_dist_ss.append(dist_ss)

    all_dist_is = np.concatenate(all_dist_is)
    all_dist_ss = np.concatenate(all_dist_ss)

    dom_is, score_is = sample_density_1d(all_dist_is, bandwidth=.2)
    dom_ss, score_ss = sample_density_1d(all_dist_ss, bandwidth=1.0)

    _, ax = plt.subplots(nrows=2, ncols=2)
    ax[0, 0].hist(all_dist_ss, density=True, bins=70)
    ax[1, 0].fill_between(dom_ss, score_ss)

    ax[0, 0].set_title('Histogram - Spatial distances')
    ax[1, 0].set_title('Density   - Spatial distances')

    ax[0, 1].hist(all_dist_is, density=True, bins=70)
    ax[1, 1].fill_between(dom_is, score_is)

    ax[0, 1].set_title('Histogram - Image distances')
    ax[1, 1].set_title('Density   - Image distances')

    plt.show()


def density_estimation_2d(ax, embedding, bandwidth=.5, min_xy=None, max_xy=None, cmap='hot'):
    kde = KernelDensity(kernel='gaussian', bandwidth=bandwidth).fit(embedding)

    if min_xy is None:
        xmin, ymin = np.min(embedding, axis=0)
    else:
        xmin, ymin = min_xy

    if max_xy is None:
        xmax, ymax = np.max(embedding, axis=0)
    else:
        xmax, ymax = max_xy

    X = np.linspace(xmin, xmax, 400)
    Y = np.linspace(ymin, ymax, 400)
    XX, YY = np.meshgrid(X, Y)
    xy = np.vstack([XX.ravel(), YY.ravel()]).T

    Z = np.exp(kde.score_samples(xy)).reshape(XX.shape)
    levels = np.linspace(0, Z.max(), 60)
    ax.contourf(X, Y, Z, levels=levels, cmap=cmap)

def check_files():
    for fix_id, fix_samples in sample.groupby('fixation id'):
        frames = fix_samples['frame'].unique()
        if len(frames) > 1:
            print(f'fixation {fix_id} has {len(fix_samples.index)} samples distributed over {len(frames)} frames.')

    for frame, frame_samples in sample.groupby('frame'):
        fixations = frame_samples['fixation id'].unique()
        if len(fixations) > 1:
            print(f'frame {frame} has {len(fixations)} unique fixations')



if __name__ == '__main__':
    #rec_dir = Path('C:\\Users\\kochme\\Datasets\\PupilArtGallery\\\michelle_walking_downstairs-f6f39eee')
    #rec_dir = Path('C:\\Users\\kochme\\Datasets\\PupilArtGallery\\\jack_standing_upstairs-b561aeee')
    rec_dir = Path('C:\\Users\\kochme\\Datasets\\Kunstausstellung\\L01')
    state = loadState('17_02_2023 - 17_16_49')
    print(len(state['labels']))
    exit()

    kwargs = {'n_neighbors': 7, 'min_dist': 0.1, 'crop_size': 150}
    cap = gaze_thumbnails.video_capture(list(rec_dir.glob('*.mp4'))[0])

    sample = create_gaze_table(rec_dir / 'gaze.csv', cap)
    fix = create_fix_table(rec_dir / 'fixations.csv', cap)

    #sample = uncertainty_resampling(sample, bandwidth=0.5, samples_per_fix=25)
    #sample_embedding, fix_embedding = screen2image(cap, sample, fix, descriptor=Img2Vec.DeepImageDescriptor(), kwargs=kwargs)
    #np.savez(f'embedding_{rec_dir.stem}_{kwargs["crop_size"]}.npz', fix_embedding=fix_embedding, sample_embedding=sample_embedding)
    #print(f'{len(fix)} number of fixations and {len(sample)} number of samples.')

    data = np.load(f'embedding_{rec_dir.stem}_{kwargs["crop_size"]}.npz')
    sample_embedding = data['sample_embedding']
    fix_embedding = data['fix_embedding']

    #density_estimation_2d(plt, sample_embedding, bandwidth=0.8)
    #plt.scatter(sample_embedding[:, 0], sample_embedding[:, 1], c=['k']*len(sample_embedding), s=30, alpha=.45)
    #plt.scatter(fix_embedding[:, 0], fix_embedding[:, 1], c=['b']*len(fix_embedding), s=75, marker='x')
    #plt.show()
    #exit()

    for fix_idx in range(1, len(fix)):
        fix_mask = fix['FIX_ID'] == fix_idx
        fix_coord_ss = fix[fix_mask][['POS_X', 'POS_Y']].to_numpy()
        fix_coord_is = fix_embedding[fix_mask]

        sample_mask = sample['FIX_ID'] == fix_idx
        sample_coord_ss = sample[sample_mask][['POS_X', 'POS_Y']].to_numpy()
        sample_coord_is = sample_embedding[sample_mask]

        is_mean = sample_coord_is.mean(axis=0)
        dist_is = get_dist(sample_coord_is, is_mean)
        fix_is = np.argmin(dist_is)
        dist_ss = get_dist(sample_coord_ss, fix_coord_ss[0])

        max_is = np.argmax(dist_is)
        max_ss = np.argmax(dist_ss)

        mean_is = np.mean(dist_is)
        mean_ss = np.mean(dist_ss)

        print(f'mean dist is: {mean_is}; max dist ss: {mean_ss}')

        if mean_is > 0.5:
            sample_thumbnails = list(thumbnails.load_thumbnails(cap, sample[sample_mask], kwargs['crop_size'], dstsize=-1, crop_symmetric=False)) # + list(gaze_thumbnails.load_thumbnails(cap, fix[fix_mask], kwargs['crop_size'], -1))
            plot_fixation(sample_thumbnails, sample_coord_is, sample_coord_ss, indices=(max_is, max_ss, fix_is))