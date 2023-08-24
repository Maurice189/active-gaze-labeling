# -*- coding: utf-8 -*-
"""
Transfer Learning for Computer Vision Tutorial
==============================================
**Author**: `Sasank Chilamkurthy <https://chsasank.github.io>`_

In this tutorial, you will learn how to train a convolutional neural network for
image classification using transfer learning. You can read more about the transfer
learning at `cs231n notes <https://cs231n.github.io/transfer-learning/>`__
"""
# License: BSD
# Author: Based on Sasank Chilamkurthy

import argparse
import torch
import torch.nn as nn
import torch.optim as optim
import torch.backends.cudnn as cudnn
import numpy as np
import time
import copy
import json
import pickle
import matplotlib.pyplot as plt

from torch.optim import lr_scheduler
from pathlib import Path
from model import FixationClassifier2

class FixationDataset(torch.utils.data.Dataset):
    def __init__(self, labels, fixations, target_cropsizes, num_samples2):
        super(FixationDataset, self).__init__()
        self.records = []

        def remove_label(labels, class_name):
            if class_name in labels:
                del labels[class_name]

        remove_label(labels, 's')
        remove_label(labels, 'u')

        fids = fixations.keys()
        self.classes = list(labels.keys())

        for fid in fids:
            for c in self.classes:
                class_idx = self.classes.index(c)
                if fid in labels[c]['assigned']:
                    for cropsize in target_cropsizes:
                        feature_paths = [p.parent / f'vec_{p.stem[4:]}.npy' for p in fixations[fid].sample_paths(cropsize)]

                        if len(feature_paths) > num_samples2:
                            step = len(feature_paths) // num_samples2
                            feature_paths = feature_paths[::step]

                        elif len(feature_paths) < num_samples2:
                            step = np.ceil(num_samples2 / len(feature_paths)).astype(int)
                            feature_paths = np.tile(feature_paths, step)

                        feature_paths = feature_paths[:num_samples2]
                        self.records.append((feature_paths, class_idx))
                    break

    def __len__(self):
        return len(self.records)

    def __getitem__(self, idx):
        vec_paths, label = self.records[idx]
        label = torch.tensor(label, dtype=torch.int64)

        vecs = [np.squeeze(np.load(p)) for p in vec_paths]
        vecs = np.stack(vecs, axis=0)
        #print(vecs.shape)
        return torch.from_numpy(vecs), label

    
def train_model(model, dataloaders, dataset_sizes, criterion, optimizer, scheduler, num_epochs=25, device="cpu"):
    since = time.time()

    best_model_wts = copy.deepcopy(model.state_dict())
    best_acc = 0.0
    phase_stats = {'train': {'loss': [], 'acc': []}, 'val': {'loss': [], 'acc': []}}

    for epoch in range(num_epochs):
        print(f'Epoch {epoch}/{num_epochs - 1}')
        print('-' * 10)

        for phase in ['train', 'val']:
            if phase == 'train':
                model.train()
            else:
                model.eval()

            running_loss = 0.0
            running_corrects = 0

            # Iterate over data.
            for inputs, labels in dataloaders[phase]:
                inputs = inputs.to(device)
                labels = labels.to(device)

                # zero the parameter gradients
                optimizer.zero_grad()

                # track history if only in train
                with torch.set_grad_enabled(phase == 'train'):
                    outputs = model(inputs)
                    _, preds = torch.max(outputs, 1)
                    loss = criterion(outputs, labels)

                    # backward + optimize only if in training phase
                    if phase == 'train':
                        loss.backward()
                        optimizer.step()

                # statistics
                running_loss += loss.item() * inputs.size(0)
                running_corrects += torch.sum(preds == labels.data)
            if phase == 'train':
                scheduler.step()

            epoch_loss = running_loss / dataset_sizes[phase]
            epoch_acc = running_corrects.double().item() / dataset_sizes[phase]

            phase_stats[phase]['loss'].append(epoch_loss)
            phase_stats[phase]['acc'].append(epoch_acc)

            print(f'{phase} Loss: {epoch_loss:.4f} Acc: {epoch_acc:.4f}')

            # deep copy the model
            if phase == 'val' and epoch_acc > best_acc:
                best_acc = epoch_acc
                best_model_wts = copy.deepcopy(model.state_dict())
        print()

    time_elapsed = time.time() - since
    print(f'Training complete in {time_elapsed // 60:.0f}m {time_elapsed % 60:.0f}s')
    print(f'Best val Acc: {best_acc:4f}')
    # load best model weights
    model.load_state_dict(best_model_wts)
    return model, phase_stats



def plot_training_report(phase_stats):
    _, ax = plt.subplots(nrows=2, ncols=2)
    ax[0, 0].set_title('Training loss')
    ax[0, 0].plot(phase_stats['train']['loss'], '-bo')
    ax[0, 1].set_title('Training Accuracy')
    ax[0, 1].plot(phase_stats['train']['acc'], '-ro')
    ax[1, 0].set_title('Validation loss')
    ax[1, 0].plot(phase_stats['val']['loss'], '-bo')
    ax[1, 1].set_title('Validation Accuracy')
    ax[1, 1].plot(phase_stats['val']['acc'], '-ro')
    plt.show()


def predict(model, inputs):
    device = torch.device("cuda:0" if torch.cuda.is_available() else "cpu")
    model.eval()

    with torch.no_grad():
        inputs =  torch.from_numpy(inputs).to(device)
        outputs = model(inputs)

        prob = torch.nn.functional.softmax(outputs, dim=1)
        _, pred = torch.max(outputs, 1)
        return prob.cpu().numpy(), pred.cpu().numpy()


def train(fixations, labels, args, model=None):
    device = torch.device("cuda:0" if torch.cuda.is_available() else "cpu")

    fixationDataset = FixationDataset(labels=labels, fixations=fixations, target_cropsizes=args['target_crop_sizes'], num_samples2=6)
    class_names = fixationDataset.classes

    val_size = max(int(len(fixationDataset) * args['validation_split']), 1)

    dataset_train, dataset_val = torch.utils.data.random_split(fixationDataset, [len(fixationDataset)-val_size, val_size], generator=torch.Generator().manual_seed(42))
    dataset_sizes = {'train': len(dataset_train), 'val': len(dataset_val)}

    dataloaders = {'train': torch.utils.data.DataLoader(dataset_train, batch_size=4, shuffle=True, num_workers=args['num_workers']), 
                   'val': torch.utils.data.DataLoader(dataset_val, batch_size=4, shuffle=False, num_workers=args['num_workers'])}

    if model is None:
        model = FixationClassifier2(len(class_names), dim_inp=512, num_channels=6).to(device)
        print('Train new model...')
    else:
        print('Refine passed model ...')

    criterion = nn.CrossEntropyLoss()

    params = list(model.pass1.parameters()) + list(model.pass2.parameters()) + list(model.pass3.parameters())

    optimizer_conv = optim.SGD(params, lr=0.001, momentum=0.9)
    exp_lr_scheduler = lr_scheduler.StepLR(optimizer_conv, step_size=7, gamma=0.1)

    model, phase_stats = train_model(model, dataloaders, dataset_sizes, criterion, optimizer_conv, exp_lr_scheduler, num_epochs=args['num_epochs'], device=device)
    return model, {'trained_classes': class_names, 'phase_stats': phase_stats}


def save_model(model, model_info, path):
    tmp = model_info.copy() 
    tmp['state_dict'] = model.state_dict()
    torch.save(tmp, path)


def load_model(model_file):
    device = torch.device("cuda:0" if torch.cuda.is_available() else "cpu")
    checkpoint = torch.load(model_file)

    trained_classes = checkpoint['trained_classes']
    model = FixationClassifier2(len(trained_classes), dim_inp=512, num_channels=6).to(device)
    model.load_state_dict(checkpoint['state_dict'])

    return model, checkpoint


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--session_dir', type=Path, required=True)
    parser.add_argument('--fixations_dir', type=Path, required=True)
    parser.add_argument('--target_crop_sizes', type=str, required=True, nargs='+')
    parser.add_argument('--validation_split', type=float, default=.1)
    parser.add_argument('--num_workers', type=int, default=4)
    parser.add_argument('--out_path', type=Path, required=True)
    parser.add_argument('--num_epochs', type=int, default=25)
    args = parser.parse_args()

    #cudnn.benchmark = True

    with open(args.session_dir / 'session.json', 'r') as f:
        d = json.load(f)
        fixations = {}

        for fix_file in d['fixations']:
            with open(args.fixations_dir / fix_file, 'rb') as f:
                fixations[fix_file] = pickle.load(f)
        labels = d['labels']

        _, phase_stats, = train(fixations, labels, args)
        plot_training_report(phase_stats)