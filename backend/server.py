import json
import os
import pickle
import torch
import umap
import random

from datetime import datetime
from pathlib import Path
from flask import Flask, send_from_directory, request
from utils import *
from train import train, load_model, predict, save_model, model_to_cpu, model_to_gpu


# ****************************************************************************

REPO_DIR = Path(__file__).resolve().parent.parent

# Preprocessed dataset to label (output of preprocessing.py).
if 'AGL_DATASET_DIR' not in os.environ:
    raise SystemExit('AGL_DATASET_DIR is not set. Point it to a dataset created by '
                     'preprocessing.py, e.g. AGL_DATASET_DIR=../public/MyDataset')
PUBLIC_DIR = Path(os.environ['AGL_DATASET_DIR'])
if not (PUBLIC_DIR / 'fixations').is_dir():
    raise SystemExit(f'{PUBLIC_DIR} is not a preprocessed dataset (no fixations/ directory). '
                     'Run preprocessing.py first.')
# Thumbnail size used for features and display; must exist under <dataset>/thumbnails.
TARGET_CROP_SIZE = os.environ.get('AGL_CROP_SIZE', '175x175')
if not (PUBLIC_DIR / 'thumbnails' / TARGET_CROP_SIZE).is_dir():
    raise SystemExit(f'No {TARGET_CROP_SIZE} thumbnails in {PUBLIC_DIR}. Set AGL_CROP_SIZE to one of: '
                     + ', '.join(p.name for p in (PUBLIC_DIR / 'thumbnails').glob('*')))

FRONTEND_DIR = Path(os.environ.get('AGL_FRONTEND_DIR', REPO_DIR / 'frontend'))
ASSETS_DIR = Path(__file__).resolve().parent / 'assets'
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
        self.classifiers = []
        self.fixations = {}
        self.all_fixations = {}
        self.labels = {}
        self.transform_file = ""
        self.out_dir = SESSION_DIR / datetime.now().strftime("%a %b %d - %H_%M_%S")

        for rec_fix_file in FIXATIONS_DIR.glob('*'):
            with open(rec_fix_file, 'rb') as f:
                fix = pickle.load(f)
                self.all_fixations = self.all_fixations | fix

        self.fix_load_order = list(self.all_fixations.keys())
        random.shuffle(self.fix_load_order)


    def make_session_dir(self):
        self.out_dir.mkdir(exist_ok=True)
        return self.out_dir

    def save_state(self, labels):
        self.make_session_dir()
        out_file = self.out_dir / 'session.json'
        with open(out_file, 'w') as f:
            json.dump({'fixations': list(self.fixations.keys()), 
                       'labels': labels, 
                       'transform': self.transform_file, 
                       'classifiers': [c['file'] for c in self.classifiers]}, f, indent=4)
        return self.out_dir.stem

    def load_state(self, path):
        self.fixations.clear()

        with open(SESSION_DIR / path / 'session.json', 'r') as f:
            d = json.load(f)
            for fix_id in d['fixations']:
                self.fixations[fix_id] = self.all_fixations[fix_id]
                self.fixations[fix_id].precompute(cropsize=TARGET_CROP_SIZE)
                self.fixations[fix_id].positions_1d = [0] * len(self.fixations[fix_id].positions)
                self.fixations[fix_id].reset_label_distribution()

            if 'transform' in d:
                if not self.load_transform(d['transform']):
                    print(f'WARNING: While loading transformer object! File {d["transform"]} does not exist!')
            else:
                print('INFO: No transform found in session.')

            if 'classifiers' in d:
                for path in d['classifiers']:
                    if not self.load_classifier(path):
                        print(f'WARNING: While loading classifier object! File {path} does not exist!')
            else:
                print('INFO: No trained classifiers found in session.')

            self.labels = d['labels']


    def create_transform(self, params):
        self.umap_1d = umap.UMAP(
                n_neighbors=3,
                n_components=1,
                n_jobs=16,
                min_dist=.5,
                metric="cosine")

        self.umap = umap.UMAP(n_neighbors=params['n_neighbors'],
                n_components=2,
                target_weight=0.75,
                n_jobs=16,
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
            classifier_model, classifier_info = load_model(classifier_file)
            classifier_info['phase_stats']['train']['acc'] = [x for x in classifier_info['phase_stats']['train']['acc']]
            classifier_info['phase_stats']['val']['acc'] = [x for x in classifier_info['phase_stats']['val']['acc']]

            total_params = sum(p.numel() for p in classifier_model.parameters() if p.requires_grad)
            print(f'# of trainable parameters: {total_params}')

            classifier = {'model': classifier_model, 'meta': classifier_info, 'file': path}
            self.classifiers.append(classifier)
            return classifier
        return False


    def eval_classifier(self, labels, classifier):
        model = classifier['model']
        trained_classes = classifier['meta']['trained_classes']

        if model is None or trained_classes is None:
            print('Error: No model is loaded!')
            return {}

        model = model_to_gpu(model)

        label_perf = {}
        total_matches = 0
        total_samples = 0

        for label, group in labels.items():
            label_matches = 0

            if not group['name'] in trained_classes:
                continue

            for fid in group['assigned']:
                inp = self.fixations[fid].nn_input(TARGET_CROP_SIZE, 5)
                _, pred = predict(model, inp)
                if trained_classes[pred[0]] == label:
                    label_matches += 1
            
            if len(group['assigned']) > 0:
                label_perf[label] = label_matches / len(group['assigned'])
            else:
                label_perf[label] = 0

            total_matches += label_matches
            total_samples += len(group['assigned'])
 
        if total_samples > 0:
            total_perf = total_matches / total_samples
        else:
            total_perf = 0

        model = model_to_cpu(model)
        return {'total_acc': total_perf, 'label_acc': label_perf}


    def classify_fixations(self, test_fids, classifier):
        model = classifier['model']
        trained_classes = classifier['meta']['trained_classes']

        if model is None or trained_classes is None:
            print('Error: No model is loaded!')
            return {}

        model = model_to_gpu(model)
        
        fix_prob = {}
        for fid in test_fids:
            per_gaze_pred = {}
            all_pred = []

            paths = list(self.fixations[fid].sample_paths(TARGET_CROP_SIZE, absolute_path=False))
            inp = self.fixations[fid].sample_features(TARGET_CROP_SIZE, normalize=False)

            for idx in range(len(paths)):
                #x = np.stack((inp[idx], inp[idx], inp[idx], inp[idx]), axis=0)
                #x = np.stack((inp[idx], inp[idx], inp[idx], inp[idx], inp[idx]), axis=0)
                x = np.tile(inp[idx], (5, 1))
                x = np.expand_dims(x, axis=0)

                _, class_idx = predict(model, x)
                class_idx = class_idx[0].item()

                all_pred.append(class_idx)
                per_gaze_pred[paths[idx]] = {'label': trained_classes[class_idx]}

            inp = self.fixations[fid].nn_input(TARGET_CROP_SIZE, 5)

            prob, class_idx = predict(model, inp)
            prob = {trained_classes[idx]: p.item() for idx, p in enumerate(prob.ravel())}
            class_idx = class_idx[0].item()


            fix_prob[fid] = {'labelDistr':  prob, 
                             'label': trained_classes[class_idx],
                             'entropy': shannon_entropy(list(prob.values())), 
                             'samplePred': per_gaze_pred}

        model = model_to_cpu(model)
        return fix_prob

    def train_classifier(self, train_fids, labels, fix_weights, params, model):
        train_fix = {fid: fix for (fid, fix) in self.fixations.items() if fid in train_fids}
        out_file = datetime.now().strftime("%d_%m_%Y - %H_%M_%S")
        out_path = CLASSIFIER_DIR / (out_file + '.pth')

        classifier_model, classifier_info = train(train_fix, labels, fix_weights, {
            'target_crop_sizes': [TARGET_CROP_SIZE],
            'validation_split': params['validation_split'],
            'num_workers': params['num_workers'],
            'out_path': out_path,
            'num_epochs': params['num_epochs'],
            'lr': params['lr']
        }, model)

        classifier_info['colors'] = {l: g['color'] for l, g in labels.items()}
        save_model(classifier_model, classifier_info, out_path)

        classifier = {'model': classifier_model, 'meta': classifier_info, 'file': out_file}
        self.classifiers.append(classifier)
        return classifier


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

        labels_assignment = self.label_assignment(fix_labels)
        fix_features, _ = load_features(self.fixations, cropsize=TARGET_CROP_SIZE, all_samples=False, normalized=True)

        fix_features = torch.from_numpy(fix_features)
        self.umap.fit(fix_features, labels_assignment)
        self.umap_1d.fit(fix_features, labels_assignment)
        return self.fixations


    def read_next_fixation(self):
        if len(self.fixations.keys()) >= len(self.all_fixations.keys()):
            raise RuntimeError('No fixations to read!')

        fid = self.fix_load_order.pop()
        fix = self.all_fixations[fid]
        fix.reset_label_distribution()
        fix.precompute(cropsize=TARGET_CROP_SIZE)
        fix.positions_1d = [0] * len(fix.positions)
        self.fixations[fid] = fix
        return fid, fix


    def fixation_embedding(self, fixations):
        sample_features, sample_lengths = load_features(fixations, cropsize=TARGET_CROP_SIZE, normalized=True)
        sample_features = torch.from_numpy(sample_features)

        embedding_2d = self.umap.transform(sample_features)
        embedding_2d = normalize_embedding(embedding_2d).tolist()
        embedding_1d = self.umap_1d.transform(sample_features).flatten().tolist()

        sample_idx = 0

        for fid in fixations.keys():
            total_length = sample_lengths[fid]
            fixations[fid].positions = embedding_2d[sample_idx: sample_idx+total_length]
            fixations[fid].positions_1d = embedding_1d[sample_idx: sample_idx+total_length]
            sample_idx += total_length
        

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
        return send_from_directory(ASSETS_DIR, 'eof.png')
    return send_from_directory(OVERLAY_DIR, path)


@app.route("/thumbnails/sizes")
def thumbnailSizes():
    #dirs = THUMBNAIL_DIR.glob('*')
    #return {'sizes': [d.stem for d in dirs]}

    # For now we only allow one thumbnail size. In the future, this decision should be made by the client
    return {'sizes': [TARGET_CROP_SIZE]}


@app.route("/state/list")
def requestListOfStates():
    states = []
    for p in SESSION_DIR.glob('*'):
        state_name = str(p.stem)
        with open(SESSION_DIR / state_name / 'session.json', 'r') as f:
            d = json.load(f)
            loaded_prop = len(d['fixations']) / len(state.all_fixations.keys())
            states.append({'name': state_name, 'loaded_prop': loaded_prop})
    return {'states': states}


@app.route("/transforms/list")
def requestListofTransforms():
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
    return {'msg': 'Successfully connected to server! State reset initiated.', 'total_fixation_count': len(state.all_fixations.keys()), 'dataset': PUBLIC_DIR.stem}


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
        'eval': [state.eval_classifier(state.labels, c) for c in state.classifiers],
        # FIXME : Classifier instance is not guaranteed to exist
        #'train': state.classifiers[-1]['meta']['phase_stats']['train'], 
        # FIXME : Classifier instance is not guaranteed to exist
        #'val': state.classifiers[-1]['meta']['phase_stats']['val'],
        'labels': state.labels,
        'count_loaded': len(state.fixations.keys()),
        'fixations': {fid: fix.json_dict(cropsize=TARGET_CROP_SIZE) for fid, fix in state.fixations.items()},
        'transform_param': {'min_dist': state.umap.min_dist, 'n_neighbors': state.umap.n_neighbors}
    }


@app.route("/recordings/<int:count>", methods=['GET', 'POST'])
def requestLoadRecordings(count):
    loaded_fix = {}
    for _ in range(count):
        fid, fix = state.read_next_fixation()
        loaded_fix[fid] = fix
    state.fixation_embedding(loaded_fix)

    return {
        'fixations': {fid: fix.json_dict(cropsize=TARGET_CROP_SIZE) for fid, fix in loaded_fix.items()},
        'count_loaded': len(state.fixations.keys()),
        'count_total': len(state.all_fixations.keys())
    }


@app.route('/loadClassifier/<path:path>', methods=['GET', 'POST'])
def requestLoadClassifier(path):
    global state

    classifier = state.load_classifier(path)
    eval_stats = [state.eval_classifier(state.labels, c) for c in state.classifiers]

    print(f'Classifier from path "{path}" successfully loaded!')
    print(classifier['meta']['phase_stats']['train'])
    return {'labels': classifier['meta']['trained_classes'], 'colors': classifier['meta']['colors'], 'train': classifier['meta']['phase_stats']['train'], 'eval': eval_stats, 'val': classifier['meta']['phase_stats']['val']}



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
    return {fid: {'assigned': [fid], 'size': 1, 'centroid_var': 0.0} for fid in content['fids']}


@app.route('/trainClassifier', methods=['GET', 'POST'])
def requestTrainClassifier():
    content = request.json
    params = content['params']

    if content['mode'] == 'train':
        model = None
        state.classifiers.clear()
        params['lr'] = 0.01
    elif content['mode'] == 'fine_tune' and len(state.classifiers) > 0:
        model = state.classifiers[-1]['model']
        params['lr'] = 0.005
    else:
        print('Error: While training classifier!')
        return {}

    classifier = state.train_classifier(content['train_fids'], content['labels'], content['fix_weights'], params=params, model=model)
    eval_stats = [state.eval_classifier(content['labels'], c) for c in state.classifiers]

    return {'labels': classifier['meta']['trained_classes'], 'colors': classifier['meta']['colors'], 'train': classifier['meta']['phase_stats']['train'], 'eval': eval_stats, 'val': classifier['meta']['phase_stats']['val']}


@app.route('/classifyFixations', methods=['GET', 'POST'])
def requestClassifyFixations():
    global state
    content = request.json
    if len(state.classifiers) == 0:
        return "Record not found", 400
    return state.classify_fixations(content['test_fids'], state.classifiers[-1])


if __name__ == "__main__":
    app.run(debug=True)
