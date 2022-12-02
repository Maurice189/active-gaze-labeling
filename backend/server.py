import sys
import os
import pandas as pd
import numpy as np
import glob
import preprocessing
import glob
import os
import json
import pickle

from umap import UMAP
from datetime import datetime
from pathlib import Path

from scipy.stats import entropy
from sklearn.cluster import DBSCAN, KMeans, AgglomerativeClustering
from sklearn.neighbors import KNeighborsClassifier
from sklearn.metrics import silhouette_samples
from flask import Flask, send_from_directory, request
from scipy.cluster.hierarchy import linkage, is_valid_linkage, cut_tree, to_tree, leaves_list, fcluster
from scipy.spatial.distance import pdist
from utils import *

FRONTEND_DIR = Path(__file__).resolve().parent.parent / 'frontend'
app = Flask(__name__, root_path=(FRONTEND_DIR).absolute())

state_umap = None
state_embedding = None

state_files = []
state_features = None

def normalize_embedding(embedding):
    return (embedding-embedding.min())/(embedding.max()-embedding.min())

def getUnlabeledChunk(chunk_size=100, root_dir = 'C:\\Users\\kochme\\Projects\\active-gaze-labeling\\frontend\\svelte-flask-example-master\\client\\public\\static'):
    all_files = list(glob.glob(os.path.join(root_dir, 'thumbnails', '*.png')))
    remaining_files = set(all_files).difference(state_files)
    return list(remaining_files)[:chunk_size]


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
    print(len(training_points))
    print(len(training_labels))

    knn = KNeighborsClassifier(n_neighbors=50).fit(training_points, training_labels)
    kneighbors = knn.kneighbors(testing_points, return_distance=False)

    new_labels = []
    confidence = []

    for neighbor_indices in kneighbors.tolist():
        neighbor_labels = [training_labels[idx] for idx in neighbor_indices]
        unique_labels, counts = np.unique(neighbor_labels, return_counts=True)

        target_label = unique_labels[np.argmax(counts)]
        new_labels.append(target_label.item())
        #confidence.append(entropy(counts/counts.sum()).item())
        confidence.append(0)
        if confidence[-1] > 0:
            print(confidence[-1])

    return new_labels, confidence

def get_assignment(labels, size):
    assignment = np.ones(size) * -1
    for idx, cluster in enumerate(labels.values()):
        assignment[cluster['assigned']] = idx
    return assignment


# Path for our main Svelte page
@app.route("/")
def base():
    return send_from_directory('public', 'index.html')

# Path for all the static files (compiled JS/CSS, etc.)
@app.route("/<path:path>")
def home(path):
    return send_from_directory('public', path)


@app.route('/cluster', methods=['GET', 'POST'])
def request_cluster():
    content = request.json
    selected_indices = content['indices']
    num_clusters = content['num_clusters']
    
    if len(selected_indices) == 0:
        return {}

    if len(selected_indices) == 1:
        idx = selected_indices[0]
        return {idx: {'assigned': [idx], 'size': 1, 'centroid_var': 0}}

    dists = pdist(state_embedding[selected_indices])
    Z = linkage(dists, method='ward', metric='euclidean')
    cut = cut_tree(Z, num_clusters)

    membership = {}
    for idx, label in enumerate(cut[:, 0]):
        membership[label] = membership.get(label, []) + [selected_indices[idx]]

    out = {}
    for label, assigned in list(membership.items()):
        intersection = list(set(assigned).intersection(selected_indices))
        if len(intersection) > 0:
            print(f'found subset of size: {len(intersection)}')
            pos_list = state_embedding[intersection]

            centroid_mean = np.mean(pos_list, axis=0)
            dists_to_mean = np.linalg.norm(pos_list-centroid_mean, axis=1)
            centroid_var = np.var(dists_to_mean)

            centroid_idx = intersection[np.argmin(dists_to_mean)]
            out[centroid_idx] = {'assigned': intersection, 'size': len(intersection), 'centroid_var': centroid_var.item()}

    print(f'# of subsets: {len(out)}')
    return out


@app.route('/predictLabels', methods=['GET', 'POST'])
def requestPredictLabels():
    global state_embedding
    content = request.json

    if 's' in content['labels']:
        del content['labels']['s']

    testing_indices = content['indices']
    training_indices = [idx for idx in range(len(state_files)) if idx not in testing_indices]

    training_points = state_embedding[training_indices]
    testing_points = state_embedding[testing_indices]

    training_labels = get_label_assignment(content['labels'], training_indices)
    new_labels, confidence = predict_labels(training_points, testing_points, training_labels)

    return {'assigned': new_labels, 
            'confidence': confidence}

@app.route("/state/list")
def requestListOfStates():
    files = [str(p.stem) for p in Path('states').glob('*')]
    return {'states': files}

@app.route("/state/reset")
def requestReset():
    global state_umap, state_files, state_features, state_embedding
    state_embedding = None
    state_umap = None
    state_features = None
    state_files = []
    return {'msg': 'Successfully connected to server! State reset initiated.'}

@app.route('/state/push', methods=['GET', 'POST'])
def requestPushState():
    content = request.json

    now_str = datetime.now().strftime("%d_%m_%Y - %H_%M_%S")
    root_dir = Path('states') / now_str
    os.makedirs(root_dir, exist_ok=True)

    with open(root_dir / 'labels.json', 'w') as f:
        json.dump(content, f, indent=4)

    with open(root_dir / 'umap', 'wb') as f:
        pickle.dump(state_umap, f)
    
    np.save(root_dir / 'features.npy', state_features)
    np.save(root_dir / 'embedding.npy', state_embedding)
    np.save(root_dir / 'files.npy', state_files)

    return {'filename': now_str}


@app.route('/createEmbedding', methods=['GET', 'POST'])
def requestCreateEmbedding():
    global state_umap, state_embedding
    labels = request.json['labels']
    params = request.json['umap']

    features = state_features
    assignment = get_assignment(labels, features.shape[0])
    state_umap = UMAP(n_components=2, n_neighbors=params['n_neighbors'], min_dist=params['min_dist'])
    state_embedding = state_umap.fit_transform(features, assignment)

    return {'pos': normalize_embedding(state_embedding).tolist()}
    

@app.route("/state/pull/<path:path>")
def requestPullState(path):
    global state_umap, state_files, state_features, state_embedding
    root_dir = Path('states') / path

    with open(root_dir / 'umap', 'rb') as f:
        state_umap = pickle.load(f)

    with open(root_dir / 'labels.json', 'r') as f:
        state_features = np.load(root_dir / 'features.npy')
        state_files = np.load(root_dir / 'files.npy').tolist()
        state_embedding = np.load(root_dir / 'embedding.npy')

        return {
            'labels': json.load(f), 
            'embedding': normalize_embedding(state_umap.embedding_).tolist(), 
            'filenames': [f.split('\\')[-1] for f in state_files], 
            'pos': state_embedding.tolist()
        }


@app.route("/chunk/<int:size>", methods=['GET', 'POST'])
def requestLoadChunk(size):
    global state_features, state_files, state_embedding, state_umap
    params = request.json['umap']

    new_files = getUnlabeledChunk(size)
    new_features = preprocessing.feature_extraction(new_files)

    state_features = new_features if state_features is None else np.vstack((state_features, new_features))
    state_files.extend(new_files)

    if state_umap is None:
        state_umap = UMAP(n_components=2, n_neighbors=params['n_neighbors'], min_dist=params['min_dist'])
        state_embedding = state_umap.fit_transform(new_features)
    else:
        embedding_new = state_umap.transform(new_features)
        state_embedding = np.vstack((state_embedding, embedding_new))

    return {'added_indices': list(range(len(state_files)-len(new_files), len(state_files))), 'filenames': [f.split('\\')[-1] for f in state_files], 'pos': normalize_embedding(state_embedding).tolist()}


@app.route("/thumbnails/<path:path>")
def thumbnail(path):
    return send_from_directory('client/public/static/thumbnails', path)


if __name__ == "__main__":
    app.run(debug=True)
