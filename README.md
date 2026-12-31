# Active Gaze Labeling

This is the implementation accompanying the paper
[*Active Gaze Labeling: Visualization for Trust Building*](https://doi.org/10.1109/TVCG.2024.3392476)
(IEEE TVCG, 2025). See [Citation](#citation).

An interactive visual analytics tool for labeling fixations in mobile eye-tracking
recordings. Gaze-centered image patches from each fixation are embedded with a
pretrained ResNet-18 and projected with (supervised) UMAP. Fixations are labeled
in the embedding view, a classifier is trained on those labels, and labels for
the remaining fixations are proposed by the classifier (active learning).

- **backend/** is a Python/Flask server: preprocessing, feature extraction, UMAP, and classifier training.
- **frontend/** is a Svelte web UI: embedding view, thumbnails, labeling, and classifier management.

## Requirements

- Python 3.9
- Node.js (for building the frontend)
- A CUDA GPU is optional but recommended for feature extraction and training.

## Installation

```bash
# Backend
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate   Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt

# Frontend
cd ../frontend
npm install
npm run build        # outputs frontend/public/bundle.{js,css}
```

## Usage

### 1. Preprocess a dataset

A dataset is a directory with one sub-directory per recording. Each recording
contains a `gaze.csv` and exactly one scene video (`*.mp4`):

```
MyDataset/
  P01/  gaze.csv  scene.mp4
  P02/  gaze.csv  scene.mp4
```

`--gaze_config` is a JSON file that maps the columns of `gaze.csv` to the fields the
loader expects. Presets for Pupil Labs, EyeLink, and SMI are in
[backend/gazeutils/presets/](backend/gazeutils/presets/) and can be adapted to
other export formats.

```bash
cd backend
python preprocessing.py --dataset_dir /path/to/MyDataset \
                        --gaze_config /path/to/gaze_config.json \
                        --crop_sizes 175
```

This writes `public/MyDataset/{fixations,thumbnails,overlays}` in the repository
root (change the location with `--out_dir`).

### 2. Start the server

```bash
cd backend
AGL_DATASET_DIR=../public/MyDataset AGL_CROP_SIZE=175x175 python server.py
# PowerShell: $env:AGL_DATASET_DIR="../public/MyDataset"; $env:AGL_CROP_SIZE="175x175"; python server.py
```

Open <http://127.0.0.1:5000>. The frontend expects the server at this address.

| Variable           | Default                       | Meaning                                    |
|--------------------|-------------------------------|--------------------------------------------|
| `AGL_DATASET_DIR`  | `public/Kunstausstellung`     | Preprocessed dataset to label              |
| `AGL_CROP_SIZE`    | `175x175`                     | Thumbnail size (must exist in the dataset) |
| `AGL_FRONTEND_DIR` | `frontend`                    | Location of the built frontend             |

Sessions, trained classifiers, and fitted transforms are stored in the dataset
directory (`sessions/`, `classifiers/`, `transforms/`).

For frontend development, run `npm run autobuild` in `frontend/` to rebuild on change.

The server runs in Flask debug mode and is meant for local use only. Do not
expose it on a public network.

## Repository layout

```
backend/
  server.py          Flask API + static file serving
  preprocessing.py   Dataset -> fixations, thumbnails, overlays, features
  recording.py       Per-recording loading and thumbnail/feature extraction
  fixation.py        Fixation data structure
  model.py, train.py Fixation classifier and training loop
  Img2Vec/           ResNet-18 image descriptor
  gazeutils/         Vendor-agnostic gaze file loading and thumbnail utilities
  notebooks/         Exploratory analysis notebooks
frontend/src/        Svelte components (App, EmbeddingView, ThumbnailList, ...)
```

## Third-party code

- [backend/train.py](backend/train.py) is adapted from the PyTorch
  [Transfer Learning tutorial](https://pytorch.org/tutorials/beginner/transfer_learning_tutorial.html)
  by Sasank Chilamkurthy (BSD-3-Clause).
- [backend/Img2Vec/image_descriptor.py](backend/Img2Vec/image_descriptor.py) is partly based on
  `josharnoldjosh/Resnet-Extract-Image-Feature-Pytorch-Python`.

## Citation

Research using this software should cite:

> M. Koch, N. Cao, D. Weiskopf, and K. Kurzhals, "Active Gaze Labeling: Visualization for
> Trust Building," *IEEE Transactions on Visualization and Computer Graphics*, vol. 31,
> no. 7, pp. 3942–3956, July 2025, doi: [10.1109/TVCG.2024.3392476](https://doi.org/10.1109/TVCG.2024.3392476).

```bibtex
@article{koch2025activegaze,
  author   = {Koch, Maurice and Cao, Nan and Weiskopf, Daniel and Kurzhals, Kuno},
  title    = {Active Gaze Labeling: Visualization for Trust Building},
  journal  = {IEEE Transactions on Visualization and Computer Graphics},
  year     = {2025},
  volume   = {31},
  number   = {7},
  pages    = {3942--3956},
  doi      = {10.1109/TVCG.2024.3392476},
  keywords = {Data visualization; Uncertainty; Labeling; Data models; Annotations;
              Task analysis; Gaze tracking; Visual analytics; eye tracking;
              uncertainty; active learning; trust building}
}
```

## License

[MIT](LICENSE)
