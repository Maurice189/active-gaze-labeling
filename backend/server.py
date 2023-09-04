import json
import pickle
import torch
import umap
import random

from datetime import datetime
from pathlib import Path
from flask import Flask, send_from_directory, request
from utils import *
from train2 import train, load_model, predict, save_model


# ****************************************************************************

#PUBLIC_DIR = Path('C:\\Users\\kochme\\Projects\\active-gaze-labeling\\public\\\PupilArtGallery')
PUBLIC_DIR = Path('C:\\Users\\kochme\\Projects\\active-gaze-labeling\\public\\\Kunstausstellung')

FRONTEND_DIR = Path('C:\\Users\\kochme\Projects\\active-gaze-labeling\\frontend')

TARGET_CROP_SIZE = '175x175'

THUMBNAIL_DIR = PUBLIC_DIR / 'thumbnails'
OVERLAY_DIR = PUBLIC_DIR / 'overlays'
FIXATIONS_DIR = PUBLIC_DIR / 'fixations'

CROP_SIZES = [p.stem for p in THUMBNAIL_DIR.glob('*')]

TRANSFORM_DIR = PUBLIC_DIR / 'transforms'
CLASSIFIER_DIR = PUBLIC_DIR / 'classifiers'
SESSION_DIR = PUBLIC_DIR / 'sessions'

SESSION_DIR.mkdir(exist_ok=True, parents=True)
CLASSIFIER_DIR.mkdir(exist_ok=True, parents=True)
TRANSFORM_DIR.mkdir(exist_ok=True, parents=True)

FIXATION_FILES = list(FIXATIONS_DIR.glob('*'))

# ****************************************************************************

app = Flask(__name__, root_path=(FRONTEND_DIR).absolute())

# ****************************************************************************


class DefaultTransformer:
    def __init__(self, n_components=2) -> None:
        self.n_components = n_components
        self.min_dist = -1
        self.n_neighbors = -1

    def transform(self, X):
        return (np.random.random((X.shape[0], self.n_components)) * 30) - 10
    
    def save(file):
        raise RuntimeError('Default transformer cannot be saved to file!')


class AppState:
    def __init__(self) -> None:
        self.umap = DefaultTransformer(n_components=2)
        self.umap_1d = DefaultTransformer(n_components=1)
        self.classifier_info = {'trained_classes': [], 'path': "", 'phase_stats': None}
        self.classifier_model = None
        self.fixations = {}
        self.labels = {}
        self.transform_file = ""
        self.out_dir = SESSION_DIR / datetime.now().strftime("%a %b %d - %H_%M_%S")
        #self.out_dir = SESSION_DIR / 'test_classifier'


    def make_session_dir(self):
        self.out_dir.mkdir(exist_ok=True)
        return self.out_dir

    def save_state(self, labels):
        self.make_session_dir()
        out_file = self.out_dir / 'session.json'
        with open(out_file, 'w') as f:
            json.dump({'fixations': list(self.fixations.keys()), 'labels': labels, 'transform': self.transform_file}, f, indent=4)
        return self.out_dir.stem

    def load_state(self, path):
        with open(SESSION_DIR / path / 'session.json', 'r') as f:
            d = json.load(f)
            for fix_file in d['fixations']:
                with open(FIXATIONS_DIR / fix_file, 'rb') as f:
                    self.fixations[fix_file] = pickle.load(f)
                    self.fixations[fix_file].reset_label_distribution()

            if not self.load_transform(d['transform']):
                print(f'WARNING: While loading transformer object! File {d["transform"]} does not exist!')

            self.labels = d['labels']


    def create_transform(self, params):
        self.umap_1d = umap.UMAP(
                n_neighbors=5,
                #n_neighbors=params['n_neighbors'],
                n_components=1,
                #min_dist=params['min_dist'],
                min_dist=.5,
                metric="cosine")


        self.umap = umap.UMAP(n_neighbors=params['n_neighbors'],
                n_components=2,
                target_weight=0.75,
                min_dist=params['min_dist'],
                metric="cosine")

    def save_transform(self):
        self.transform_file = datetime.now().strftime("%d_%m_%Y - %H_%M_%S")
        out_file = TRANSFORM_DIR / self.transform_file

        with open(out_file, 'wb') as f:
            pickle.dump({'2D': self.umap, '1D': self.umap_1d}, f)

    def load_transform(self, path):
        transformer_file = TRANSFORM_DIR / path
        success = transformer_file.is_file()

        if success:
            with open(transformer_file, 'rb') as f:
                transforms = pickle.load(f)
                self.umap = transforms['2D']
                self.umap_1d = transforms['1D']
                self.transform_file = path
        return success


    def load_classifier(self, path):
        classifier_file = CLASSIFIER_DIR / (path + '.pth')
        success = classifier_file.is_file()
        if success:
            self.classifier_model, self.classifier_info = load_model(classifier_file)
            print(self.classifier_info)
            self.classifier_info['phase_stats']['train']['acc'] = [x for x in self.classifier_info['phase_stats']['train']['acc']]
            self.classifier_info['phase_stats']['val']['acc'] = [x for x in self.classifier_info['phase_stats']['val']['acc']]
        return success

    def foo(self, count, num_samples):
        x = range(count)

        if count > num_samples:
            step = count // num_samples
            x = x[::step]

        elif count < num_samples:
            step = np.ceil(num_samples / count).astype(int)
            x = np.tile(x, step)

        return x[:num_samples]


    def eval_classifier(self, labels):
        model = self.classifier_model
        trained_classes = self.classifier_info['trained_classes']

        if model is None or trained_classes is None:
            print('Error: No model is loaded!')
            return {}

        label_perf = {}
        for label, group in labels.items():
            label_matches = 0

            if not group['name'] in trained_classes:
                continue

            for fid in group['assigned']:
                inp = self.fixations[fid].nn_input(TARGET_CROP_SIZE, 6)
                _, pred = predict(model, inp)
                if trained_classes[pred[0]] == label:
                    label_matches += 1
            
            if len(group['assigned']) > 0:
                label_perf[label] = label_matches / len(group['assigned'])
            else:
                label_perf[label] = -1
 
        return label_perf



    def classify_fixations(self, test_fids):
        model = self.classifier_model
        trained_classes = self.classifier_info['trained_classes']

        if model is None or trained_classes is None:
            print('Error: No model is loaded!')
            return {}
        
        fix_prob = {}
        for fid in test_fids:
            per_gaze_pred = {}
            all_pred = []

            paths = list(self.fixations[fid].sample_paths(TARGET_CROP_SIZE, absolute_path=False))
            inp = self.fixations[fid].sample_features(TARGET_CROP_SIZE)

            for idx in range(len(paths)):
                x = np.stack((inp[idx], inp[idx], inp[idx], inp[idx], inp[idx], inp[idx]), axis=0)
                x = np.expand_dims(x, axis=0)

                _, pred = predict(model, x)
                all_pred.extend(pred)

                label_indices, label_counts = np.unique(pred, return_counts=True)
                max_label_idx = label_indices[np.argmax(label_counts)]

                prob = [count / np.sum(label_counts) for count in label_counts]
                per_gaze_pred[paths[idx]] = {'max_label': trained_classes[max_label_idx], 'entropy': shannon_entropy(prob)}


            sample_indices = self.fixations[fid].get_clusters(TARGET_CROP_SIZE, 6)
            x = np.stack([inp[idx] for idx in sample_indices], axis=0)
            x = np.expand_dims(x, axis=0)

            _, pred = predict(model, x)
            label_indices, label_counts = np.unique(pred, return_counts=True)
            max_label_idx = label_indices[np.argmax(label_counts)]

            label_indices, label_counts = np.unique(all_pred, return_counts=True)
            prob = {trained_classes[idx]: count / np.sum(label_counts) for idx, count in zip(label_indices, label_counts)}


            fix_prob[fid] = {'labelDistr':  prob, 
                             'max_label': trained_classes[max_label_idx],
                             'entropy': shannon_entropy(list(prob.values())), 
                             'samplePred': per_gaze_pred}
        return fix_prob


    def train_classifier(self, train_fids, labels, params):
        train_fix = {fid: fix for (fid, fix) in self.fixations.items() if fid in train_fids}
        out_file = datetime.now().strftime("%d_%m_%Y - %H_%M_%S")
        out_file = CLASSIFIER_DIR / (out_file + '.pth')

        self.classifier_model, self.classifier_info = train(train_fix, labels, {
            'target_crop_sizes': [TARGET_CROP_SIZE],
            'validation_split': params['validation_split'],
            'num_workers': params['num_workers'],
            'out_path': out_file,
            'num_epochs': params['num_epochs']
        })

        self.classifier_info['colors'] = {l: g['color'] for l, g in labels.items()}
        save_model(self.classifier_model, self.classifier_info, out_file)


    def label_assignment(self, fix_labels):
        labels_assignment = []
        labels = []

        for fid in self.fixations.keys():
            if fid in fix_labels:
                fix_label = fix_labels[fid]['label']
                if fix_label not in labels:
                    labels.append(fix_label)
                labels_assignment.append(labels.index(fix_label))
            else:
                labels_assignment.append(-1)
        return labels_assignment


    def fit_transform(self, fix_labels):
        self.labels = fix_labels

        fix_files = [fix.fix_path(cropsize=TARGET_CROP_SIZE) for fix in self.fixations.values()]
        labels_assignment = self.label_assignment(fix_labels)

        fix_features, _ = load_features(fix_files)
        fix_features = torch.from_numpy(fix_features)
        self.umap.fit(fix_features, labels_assignment)
        self.umap_1d.fit(fix_features, labels_assignment)
        return self.fixations


    def read_next_fixation(self):
        if len(self.fixations.keys()) >= len(FIXATION_FILES):
            raise RuntimeError('No fixations to read!')

        fix_file = random.choice(FIXATION_FILES)
        while fix_file.stem in self.fixations:
            fix_file = random.choice(FIXATION_FILES)

        with open(fix_file, 'rb') as f:
            fix = pickle.load(f)
            fid = fix_file.stem

            fix.reset_label_distribution()
            self.fixations[fid] = fix
            self.fixations[fid].positions_1d = [0] * len(fix.positions)
            return fid, fix


    def fixation_embedding(self, fixations):
        samples_files = []
        fix_num_samples = {}

        for fid, fix in fixations.items():
            files = list(fix.sample_paths(cropsize=TARGET_CROP_SIZE))
            fix_num_samples[fid] = len(files)
            samples_files.extend(files)

        sample_features, sample_lengths = load_features(samples_files)
        sample_features = torch.from_numpy(sample_features)

        embedding_2d = self.umap.transform(sample_features)
        embedding_2d = normalize_embedding(embedding_2d).tolist()
        embedding_1d = self.umap_1d.transform(sample_features).flatten().tolist()

        idx = 0
        for fid in fixations.keys():
            num_samples = fix_num_samples[fid]
            total_length = sum(sample_lengths[:num_samples])
            sample_lengths = sample_lengths[num_samples:]

            fixations[fid].positions = embedding_2d[idx: idx+total_length]
            fixations[fid].positions_1d = embedding_1d[idx: idx+total_length]

            idx += total_length
        

state = AppState()

# ****************************************************************************


@app.route("/")
def base():
    return send_from_directory('public', 'index.html')


@app.route("/<path:path>")
def home(path):
    if path == "FlowerGlyph.js":
        return send_from_directory('src', 'FlowerGlyph.js', mimetype='text/javascript')
    if path == "flower.html":
        return send_from_directory('src', 'flower.html')
    return send_from_directory('public', path)


@app.route("/thumbnails/<string:size>/<path:path>")
def thumbnail(size, path):
    root_dir = THUMBNAIL_DIR / size
    return send_from_directory(root_dir, path)


@app.route("/overlays/<path:path>")
def overlay(path):
    if not (OVERLAY_DIR / path).is_file():
        return send_from_directory(OVERLAY_DIR, 'eof.png')
    return send_from_directory(OVERLAY_DIR, path)


@app.route("/thumbnails/sizes")
def thumbnailSizes():
    dirs = THUMBNAIL_DIR.glob('*')
    return {'sizes': [d.stem for d in dirs]}


@app.route("/state/list")
def requestListOfStates():
    states = []

    for p in SESSION_DIR.glob('*'):
        state_name = str(p.stem)
        with open(SESSION_DIR / state_name / 'session.json', 'r') as f:
            d = json.load(f)
            loaded_prop = len(d['fixations']) / len(FIXATION_FILES)
            states.append({'name': state_name, 'loaded_prop': loaded_prop})
    return {'states': states}


@app.route("/transforms/list")
def requestListofTransforms():
    #files = [str(p.stem) for p in TRANSFORM_DIR.glob('*.pkl')]
    files = [str(p.stem) for p in TRANSFORM_DIR.glob('*')]
    return {'transforms': files}


@app.route("/classifiers/list")
def requestListofClassifiers():
    files = [str(p.stem) for p in CLASSIFIER_DIR.glob('*.pth')]
    return {'classifiers': files}


@app.route("/state/reset")
def requestReset():
    global state
    state = AppState()
    return {'msg': 'Successfully connected to server! State reset initiated.', 'total_fixation_count': len(FIXATION_FILES), 'dataset': PUBLIC_DIR.stem}


@app.route('/state/push', methods=['GET', 'POST'])
def requestPushState():
    content = request.json
    return {'filename': state.save_state(content)}


@app.route("/state/pull/<path:path>")
def requestPullState(path):
    global state

    state.load_state(path)
    state.fixation_embedding(state.fixations)

    return {
        'labels': state.labels,
        'count_loaded': len(state.fixations.keys()),
        'fixations': {fid: fix.json_dict(cropsize=TARGET_CROP_SIZE) for fid, fix in state.fixations.items()},
        'transform_param': {'min_dist': state.umap.min_dist, 'n_neighbors': state.umap.n_neighbors}
    }


@app.route("/recordings/<int:count>", methods=['GET', 'POST'])
def requestLoadRecordings(count):
    new_fix = {}
    for _ in range(count):
        fid, fix = state.read_next_fixation()
        new_fix[fid] = fix

    state.fixation_embedding(new_fix)

    return {
        'fixations': {fid: fix.json_dict(cropsize=TARGET_CROP_SIZE) for fid, fix in new_fix.items()},
        'count_loaded': len(state.fixations.keys()),
        'count_total': len(FIXATION_FILES)
    }


@app.route('/loadClassifier/<path:path>', methods=['GET', 'POST'])
def requestLoadClassifier(path):
    global state
    state.load_classifier(path)
    eval_stats = state.eval_classifier(state.labels)

    print(state.classifier_info['phase_stats']['train'])
    print(f'Classifier from path "{path}" successfully loaded!')

    return {'labels': state.classifier_info['trained_classes'], 'colors': state.classifier_info['colors'], 'train': state.classifier_info['phase_stats']['train'], 'eval': eval_stats, 'val': state.classifier_info['phase_stats']['val']}



@app.route('/loadTransform/<path:path>', methods=['GET', 'POST'])
def requestLoadTransform(path):
    global state

    state.load_transform(path)

    if len(state.fixations) == 0:
        return {'fixations': {}}

    state.fixation_embedding(state.fixations)

    return {
        'fixations': {fid: fix.json_dict(cropsize=TARGET_CROP_SIZE) for fid, fix in state.fixations.items()},
        'transform_param': {'min_dist': state.umap.min_dist, 'n_neighbors': state.umap.n_neighbors}
    }


@app.route('/fitTransform', methods=['GET', 'POST'])
def requestFitTransform():
    global state
    content = request.json

    state.create_transform(params=content['umap'])
    state.fit_transform(content['labels'])
    state.save_transform()
    state.fixation_embedding(state.fixations)

    return {
        'fixations': {fid: fix.json_dict(cropsize=TARGET_CROP_SIZE) for fid, fix in state.fixations.items()}
    }
    

@app.route('/cluster', methods=['GET', 'POST'])
def request_cluster():
    content = request.json

    out = {fid: {'assigned': [fid], 'size': 1, 'centroid_var': 0.0} for fid in content['fids']}
    #out = cluster(selected_fix_id=content['fids'], num_clusters=content['num_clusters'], fixations=state.fixations)
    #print(f'# of subsets: {len(out)}')
    return out


@app.route('/trainClassifier', methods=['GET', 'POST'])
def requestTrainClassifier():
    content = request.json
    state.train_classifier(content['train_fids'], content['labels'], params=content['params'])
    eval_stats = state.eval_classifier(content['labels'])
    print(state.classifier_info['phase_stats']['train'])
    return {'labels': state.classifier_info['trained_classes'], 'colors': state.classifier_info['colors'], 'train': state.classifier_info['phase_stats']['train'], 'eval': eval_stats, 'val': state.classifier_info['phase_stats']['val']}


@app.route('/classifyFixations', methods=['GET', 'POST'])
def requestClassifyFixations():
    global state
    content = request.json
    return state.classify_fixations(content['test_fids'])




if __name__ == "__main__":
    app.run(debug=True)
