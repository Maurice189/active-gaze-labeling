
# -*- coding: utf-8 -*-

import argparse
import torch
import numpy as np
import time
import matplotlib.pyplot as plt
import torch.backends.cudnn as cudnn
import tqdm
from sklearn import metrics

from PIL import Image
from pathlib import Path
from model import ThumbnailClassifier
from torchvision import transforms
from mpl_toolkits.axes_grid1 import ImageGrid
import sampling_strategies as ss

class ThumbnailDataset(torch.utils.data.Dataset):
    def __init__(self, img_files, transform):
        super(ThumbnailDataset, self).__init__()
        self.transform = transform
        self.img_files = img_files

    def __len__(self):
        return len(self.img_files)

    def __getitem__(self, idx):
        with Image.open(self.img_files[idx]) as im:
            return self.transform(im.convert("RGB"))


def predict(model, dataloader, device='cpu'):
    model.eval()
    out_prob = []
    out_pred = []

    with torch.no_grad():
        for inputs in dataloader:
            inputs = inputs.to(device)
            outputs = model(inputs)

            prob = torch.nn.functional.softmax(outputs)
            _, pred = torch.max(outputs, 1)

            out_prob.extend(prob.cpu().numpy())
            out_pred.extend(pred.cpu().numpy())
    return np.array(out_pred), np.array(out_prob)


def gaze_err_pixels(err_deg = 3, fov_deg = 82, scene_res = 1080, target_dist_m = 1.5):
    def angle_to_offset(angle_deg):
        return np.radians(angle_deg) * target_dist_m

    scene_res_m = 2*angle_to_offset(fov_deg*.5)
    pixel_per_meter = scene_res / scene_res_m
    gaze_err_m = 2*angle_to_offset(err_deg*.5)
    return np.round(gaze_err_m * pixel_per_meter, 0).astype(int)


def dataloader_from_files(img_files, transform):
    dataset = ThumbnailDataset(img_files, transform=transform)
    return torch.utils.data.DataLoader(dataset, batch_size=16, shuffle=False, num_workers=4)


def get_files(root_dir, img_filenames, crop_size):
    return [root_dir / f'{crop_size}x{crop_size}' / filename for filename in img_filenames]


def gaze_error_pred(model, dataloader, num_runs=100, device='cpu'):
    predictions = []
    for _ in tqdm.tqdm(range(num_runs)):
        out_pred, _ = predict(model, dataloader, device=device)
        predictions.append(out_pred)
    return np.array(predictions)


def scale_pred(model, transform, img_filenames, thumbnails_dir, crop_sizes=[50, 100, 150, 200], device='cpu'):
    predictions = []
    for size in tqdm.tqdm(crop_sizes):
        img_files = [thumbnails_dir / f'{size}x{size}' / filename for filename in img_filenames]
        dataloader = dataloader_from_files(img_files, transform)
        out_pred, _ = predict(model, dataloader, device)
        predictions.append(out_pred)
    return np.array(predictions)


def report(img_files, classes, probabilities):
    for idx, prob in enumerate(probabilities):
        ent = ss.entropy(prob)
        if ent > 0.01:
            print(str(img_files[idx]))
            print([f"{c}: {p:.2f}" for c, p in zip(classes, prob)])
            print(f'Shannon Entropy: {ent:.3f}')
            print()


def uncertain_samples(probabilities, entropy_threshold=.01):
    sample_indices = []
    for idx, prob in enumerate(probabilities):
        ent = ss.entropy(prob)
        if ent > entropy_threshold:
            sample_indices.append(idx)
    return sample_indices


def get_prob(run_predictions, num_classes):
    probabilities = []
    for idx in range(run_predictions.shape[1]):
        values, counts = np.unique(run_predictions[:, idx], return_counts=True)

        counts_padded = np.zeros(num_classes)
        counts_padded[values] = counts

        prob = counts_padded / counts.sum()
        probabilities.append(prob)
    
    probabilities = np.array(probabilities)
    return probabilities


def standard_transform(base_model):
    return transforms.Compose([
        ThumbnailClassifier.resize_transform(base_model),
        transforms.ToTensor(),
        ThumbnailClassifier.normalization_transform(base_model)
    ])


def random_crop_transform(base_model, thumbnail_size, crop_size):
    return transforms.Compose([
        transforms.Resize(thumbnail_size),
        transforms.RandomCrop(crop_size),
        ThumbnailClassifier.resize_transform(base_model),
        transforms.ToTensor(),
        ThumbnailClassifier.normalization_transform(base_model)
    ])


def bhatt_dist(p, q):
    return np.sqrt(p * q).sum()


def crop_test(thumbnail_size, crop_size):
    transform = transforms.Compose([
        transforms.Resize(thumbnail_size),
        transforms.RandomCrop(crop_size),
    ])

    i = 120
    _, ax = plt.subplots(3, 3)
    dataset = ThumbnailDataset(img_files, transform=transforms.Resize(224))

    ax[0, 0].imshow(dataset[i])
    ax[0, 1].imshow(transform(dataset[i]))
    ax[0, 2].imshow(transform(dataset[i]))

    ax[1, 0].imshow(transform(dataset[i]))
    ax[1, 1].imshow(transform(dataset[i]))
    ax[1, 2].imshow(transform(dataset[i]))

    ax[2, 0].imshow(transform(dataset[i]))
    ax[2, 1].imshow(transform(dataset[i]))
    ax[2, 2].imshow(transform(dataset[i]))

    ax[0, 0].set_title(f'Original: {thumbnail_size}x{thumbnail_size}')
    ax[0, 1].set_title(f'Original: {crop_size}x{crop_size}')
    ax[0, 2].set_title(f'Original: {crop_size}x{crop_size}')
    ax[1, 0].set_title(f'Original: {crop_size}x{crop_size}')
    ax[1, 1].set_title(f'Original: {crop_size}x{crop_size}')
    ax[1, 2].set_title(f'Original: {crop_size}x{crop_size}')
    ax[2, 0].set_title(f'Original: {crop_size}x{crop_size}')
    ax[2, 1].set_title(f'Original: {crop_size}x{crop_size}')
    ax[2, 2].set_title(f'Original: {crop_size}x{crop_size}')
    plt.show()

def jaccard_score(list1, list2):
    intersection = len(list(set(list1).intersection(list2)))
    union = (len(list1) + len(list2)) - intersection
    return float(intersection) / union

if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--model_path', type=Path, required=True)
    parser.add_argument('--thumbnails_dir', type=Path, required=True)
    parser.add_argument('--max_count', type=int, required=True)
    args = parser.parse_args()

    cudnn.benchmark = True
    device = torch.device("cuda:0" if torch.cuda.is_available() else "cpu")
    state = torch.load(args.model_path)

    thumbnail_size = 150
    err_pixels = 50 # = gaze_err_pixels(err_deg=4.0)
    crop_size = thumbnail_size - err_pixels

    print(f'Avg. gaze error: {err_pixels}px')
    print(f'Input size: {thumbnail_size}px x {thumbnail_size}px')
    print(f'Target crop size: {crop_size}px x {crop_size}px')

    img_files = list((args.thumbnails_dir / f'{thumbnail_size}x{thumbnail_size}').glob('*.png'))
    img_files = sorted(img_files)[:args.max_count]

    classes = state['trained_classes']
    base_model = state['base_model']
    state_dict = state['state_dict']

    #crop_test(thumbnail_size, crop_size)
    model = ThumbnailClassifier(len(classes), base_model=base_model).to(device)
    model.load_state_dict(state_dict)
    model.eval()

    pred_softmax, prob_softmax = predict(model, dataloader_from_files(img_files, standard_transform(base_model)), device=device)
    pred_error = gaze_error_pred(model, dataloader_from_files(img_files, random_crop_transform(base_model, thumbnail_size=thumbnail_size, crop_size=crop_size)), num_runs=20, device=device)
    pred_scale = scale_pred(model, standard_transform(base_model), [img_file.name for img_file in img_files], args.thumbnails_dir, crop_sizes=(50, 100, 150, 200), device=device)

    prob_error = get_prob(pred_error, num_classes=len(classes))
    prob_scale = get_prob(pred_scale, num_classes=len(classes))

    dists = np.array([bhatt_dist(x, y) for x, y in zip(prob_softmax, prob_scale)])
    plt.hist(dists, bins=20, density=True)
    plt.show()

    print(prob_error.shape)
    print(prob_softmax.shape)

    samples_softmax = uncertain_samples(prob_softmax, entropy_threshold=.5)
    samples_error = uncertain_samples(prob_error, entropy_threshold=.5)
    samples_scale = uncertain_samples(prob_scale, entropy_threshold=.5)

    samples_softmax = [img_files[idx] for idx in samples_softmax]
    samples_error = [img_files[idx] for idx in samples_error]
    samples_scale = [img_files[idx] for idx in samples_scale]

    print(f'Jacc(softmax, gaze_err) = {jaccard_score(samples_softmax, samples_error)}')
    print(f'Jacc(softmax, scale) = {jaccard_score(samples_softmax, samples_scale)}')
    print(f'Jacc(scale, gazer_err) = {jaccard_score(samples_scale, samples_error)}')

    samples_softmax = set(samples_softmax)
    samples_error = set(samples_error)
    samples_scale = set(samples_scale)

    print('scale AND soft: ' + str(samples_softmax.intersection(samples_scale)))
    print()
    print('scale - soft: ' + str(samples_scale.difference(samples_softmax)))
    print()
    print('soft - scale: ' + str(samples_softmax.difference(samples_scale)))

    #report(img_files, classes, prob)

    """
    classes = state['trained_classes']
    print(classes)

    model = ThumbnailClassifier(len(classes), base_model=state['base_model']).to(device)
    model.load_state_dict(state['state_dict'])
    model.eval()

    transform = transforms.Compose([
        ThumbnailClassifier.resize_transform(state['base_model']),
        transforms.ToTensor(),
        ThumbnailClassifier.normalization_transform(state['base_model'])
    ])

    dataset = ThumbnailDataset(img_files, transform=transform)
    dataloader = torch.utils.data.DataLoader(dataset, batch_size=16, shuffle=False, num_workers=4)

    start_ns = time.time_ns()
    out_prob, out_pred = predict(model, dataloader, device=device)
    print(f'Inference on {len(img_files)} thumbnails took {((time.time_ns()-start_ns)*1e-9):.3f} seconds.')

    num_images = len(img_files)
    num_cols = int(np.sqrt(num_images))
    num_rows = num_images // num_cols

    fig = plt.figure(figsize=(15., 15))
    grid = ImageGrid(fig, 111,  # similar to subplot(111)
                    nrows_ncols=(num_rows, num_cols),  # creates 2x2 grid of axes
                    axes_pad=0.3)  # pad between axes in inch.)

    x = zip(range(num_images), img_files[:num_images])
    x = sorted(x, key=lambda x: out_pred[x[0]])

    for ax, z in zip(grid, x):
        idx, img = z
        with Image.open(img) as im:
            ax.imshow(np.array(im.convert("RGB")))
            predicted = out_pred[idx]
            c = ss.margin(out_prob[idx])
            ax.set_title(f'{classes[predicted]}: {c:.2f}', fontdict={'fontsize': 8, 'fontweight': 'medium'})
            ax.set_xticklabels([])
            ax.set_yticklabels([])
    plt.show()
    """