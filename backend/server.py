import json
import pickle
import torch

from datetime import datetime
from pathlib import Path
from flask import Flask, send_from_directory, request, send_file
from umap_pytorch import PUMAP, load_pumap
from utils import *

from train import train, load_model, predict, save_model


# ****************************************************************************

PUBLIC_DIR = Path('C:\\Users\\kochme\\Projects\\active-gaze-labeling\\public\\\Kunstausstellung')
FRONTEND_DIR = Path('C:\\Users\\kochme\Projects\\active-gaze-labeling\\frontend')

TARGET_CROP_SIZE = '175x175'

THUMBNAIL_DIR = PUBLIC_DIR / 'thumbnails'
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
    def __init__(self) -> None:
        pass

    def transform(self, X):
        return (np.random.random((X.shape[0], 2)) * 30) - 10
    
    def save(file):
        raise RuntimeError('Default transformer cannot be saved to file!')


class AppState:
    def __init__(self) -> None:
        self.umap = DefaultTransformer()
        self.classifier_info = {'trained_classes': [], 'path': "", 'phase_stats': None}
        self.classifier_model = None
        self.fixations = {}
        self.labels = {}
        self.transform_file = ""
        #self.out_dir = SESSION_DIR / datetime.now().strftime("%a %b %d - %H_%M_%S")
        self.out_dir = SESSION_DIR / 'test_classifier'
        self.loaded_index = 0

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
            #self.out_dir = path


    def create_transform(self, params):
        self.umap = PUMAP(
                encoder=None,           # nn.Module, None for default
                decoder=None,           # nn.Module, True for default, None for encoder only
                n_neighbors=params['n_neighbors'],
                min_dist=params['min_dist'],
                metric="euclidean",
                n_components=2,
                beta=1.0,               # How much to weigh reconstruction loss for decoder
                reconstruction_loss=F.binary_cross_entropy_with_logits, # pass in custom reconstruction loss functions
                random_state=None,
                lr=1e-3,
                epochs=params['n_epochs'],
                batch_size=64,
                num_workers=4,
                num_gpus=1,
                match_nonparametric_umap=True # Train network to match embeddings from non parametric umap
        )


    def save_transform(self):
        self.transform_file = datetime.now().strftime("%d_%m_%Y - %H_%M_%S")
        out_file = TRANSFORM_DIR / (self.transform_file + '.pkl')
        self.umap.save(out_file)


    def load_transform(self, path):
        transformer_file = TRANSFORM_DIR / (path + '.pkl')
        success = transformer_file.is_file()
        if success:
            self.umap = load_pumap(transformer_file)
            self.transform_file = path
        return success


    def load_classifier(self, path):
        classifier_file = CLASSIFIER_DIR / (path + '.pth')
        success = classifier_file.is_file()
        if success:
            self.classifier_model, self.classifier_info = load_model(classifier_file)
        return success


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

            full_paths = self.fixations[fid].sample_paths(TARGET_CROP_SIZE, absolute_path=True)
            paths = self.fixations[fid].sample_paths(TARGET_CROP_SIZE, absolute_path=False).tolist()

            for idx in range(len(paths)):
                inp = self.fixations[fid].sample_feature(full_paths[idx], include_resampled=True)
                _, pred = predict(model, inp)
                all_pred.extend(pred)

                label_indices, label_counts = np.unique(pred, return_counts=True)
                max_label_idx = label_indices[np.argmax(label_counts)]

                prob = [count / np.sum(label_counts) for count in label_counts]
                per_gaze_pred[paths[idx]] = {'max_label': trained_classes[max_label_idx], 'entropy': shannon_entropy(prob)}

            label_indices, label_counts = np.unique(all_pred, return_counts=True)
            prob = {trained_classes[idx]: count / np.sum(label_counts) for idx, count in zip(label_indices, label_counts)}
            max_label_idx = label_indices[np.argmax(label_counts)]

            fix_prob[fid] = {'labelDistr':  prob, 
                             'max_label': trained_classes[max_label_idx],
                             'entropy': shannon_entropy(list(prob.values())), 
                             'samplePred': per_gaze_pred}

        return fix_prob


    def train_classifier(self, train_fids, labels):
        train_fix = {fid: fix for (fid, fix) in self.fixations.items() if fid in train_fids}
        out_file = datetime.now().strftime("%d_%m_%Y - %H_%M_%S")
        out_file = CLASSIFIER_DIR / (out_file + '.pth')

        self.classifier_model, self.classifier_info = train(train_fix, labels, {
            'target_crop_sizes': [TARGET_CROP_SIZE],
            'validation_split': .1,
            'num_workers': 4,
            'out_path': out_file,
            'num_epochs': 4
        })

        self.classifier_info['colors'] = {l: g['color'] for l, g in labels.items()}
        save_model(self.classifier_model, self.classifier_info, out_file)


    def fit_transform(self):
        fix_files = []
        for fix in self.fixations.values():
            for cropsize in CROP_SIZES:
                fix_files.append(fix.fix_path(cropsize=cropsize))

        fix_features = load_features(fix_files, include_resampled=True)
        fix_features = torch.from_numpy(fix_features)
        self.umap.fit(fix_features)
        return self.fixations


    def read_next_fixation(self):
        if self.loaded_index >= len(FIXATION_FILES):
            raise RuntimeError('No fixations to read!')

        fix_file = FIXATION_FILES[self.loaded_index]
        fid = fix_file.stem

        self.loaded_index += 1

        with open(fix_file, 'rb') as f:
            fix = pickle.load(f)
            fix.reset_label_distribution()
            self.fixations[fid] = fix
            return fid, fix


    def fixation_embedding(self, fixations):
        samples_files = []
        for fix in fixations.values():
            samples_files.extend(fix.sample_paths(cropsize=TARGET_CROP_SIZE))

        sample_features, sample_lengths = load_features(samples_files, include_resampled=True)
        sample_features = torch.from_numpy(sample_features)

        embedding = self.umap.transform(sample_features)
        embedding = normalize_embedding(embedding).tolist()

        idx = 0
        for fid in fixations.keys():
            num_samples = len(fixations[fid].samples.index)
            total_length = sum(sample_lengths[:num_samples])
            sample_lengths = sample_lengths[num_samples:]

            fixations[fid].positions = embedding[idx: idx+total_length]
            idx += total_length
        

state = AppState()

# ****************************************************************************


@app.route("/")
def base():
    return send_from_directory('public', 'index.html')


@app.route("/<path:path>")
def home(path):
    return send_from_directory('public', path)


@app.route("/thumbnails/<string:size>/<path:path>")
def thumbnail(size, path):
    root_dir = THUMBNAIL_DIR / size
    return send_from_directory(root_dir, path)


@app.route("/thumbnails/sizes")
def thumbnailSizes():
    dirs = THUMBNAIL_DIR.glob('*')
    return {'sizes': [d.stem for d in dirs]}


@app.route("/state/list")
def requestListOfStates():
    files = [str(p.stem) for p in SESSION_DIR.glob('*')]
    return {'states': files}


@app.route("/transforms/list")
def requestListofTransforms():
    files = [str(p.stem) for p in TRANSFORM_DIR.glob('*.pkl')]
    return {'transforms': files}


@app.route("/classifiers/list")
def requestListofClassifiers():
    files = [str(p.stem) for p in CLASSIFIER_DIR.glob('*.pth')]
    return {'classifiers': files}


@app.route("/state/reset")
def requestReset():
    global state
    state = AppState()
    return {'msg': 'Successfully connected to server! State reset initiated.'}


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
        'fixations': {fid: fix.json_dict(cropsize=TARGET_CROP_SIZE) for fid, fix in state.fixations.items()}
    }


@app.route("/recordings/<int:count>", methods=['GET', 'POST'])
def requestLoadRecordings(count):
    new_fix = {}
    for _ in range(count):
        fid, fix = state.read_next_fixation()
        new_fix[fid] = fix

    state.fixation_embedding(new_fix)

    return {
        'fixations': {fid: fix.json_dict(cropsize=TARGET_CROP_SIZE) for fid, fix in new_fix.items()}
    }


@app.route('/loadClassifier/<path:path>', methods=['GET', 'POST'])
def requestLoadClassifier(path):
    global state
    state.load_classifier(path)
    print(f'Classifier from path "{path}" successfully loaded!')
    return {'labels': state.classifier_info['trained_classes'], 'colors': state.classifier_info['colors']}


@app.route('/loadTransform/<path:path>', methods=['GET', 'POST'])
def requestLoadTransform(path):
    global state

    state.load_transform(path)

    if len(state.fixations) == 0:
        return {'fixations': {}}

    state.fixation_embedding(state.fixations)

    return {
        'fixations': {fid: fix.json_dict(cropsize=TARGET_CROP_SIZE) for fid, fix in state.fixations.items()}
    }


@app.route('/fitTransform', methods=['GET', 'POST'])
def requestFitTransform():
    global state
    content = request.json

    state.create_transform(params=content['umap'])
    state.fit_transform()
    state.save_transform()
    state.fixation_embedding(state.fixations)

    return {
        'fixations': {fid: fix.json_dict(cropsize=TARGET_CROP_SIZE) for fid, fix in state.fixations.items()}
    }
    

@app.route('/cluster', methods=['GET', 'POST'])
def request_cluster():
    content = request.json
    out = cluster(selected_fix_id=content['fids'], num_clusters=content['num_clusters'], fixations=state.fixations)
    print(f'# of subsets: {len(out)}')
    return out


@app.route('/trainClassifier', methods=['GET', 'POST'])
def requestTrainClassifier():
    content = request.json
    state.train_classifier(content['train_fids'], content['labels'])
    return {}


@app.route('/classifyFixations', methods=['GET', 'POST'])
def requestClassifyFixations():
    global state
    content = request.json
    return state.classify_fixations(content['test_fids'])




if __name__ == "__main__":
    app.run(debug=True)
