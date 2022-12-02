import numpy as np
import Img2Vec
import argparse
from umap import UMAP
from PIL import Image
from tqdm import tqdm


def feature_extraction(files):
    descriptor = Img2Vec.DeepImageDescriptor()
    features = []

    for img_path in tqdm(files, unit='image patch'):
        img = Image.open(img_path)
        vec = descriptor.img2vec(img)
        features.append(vec)
    return np.vstack(features)