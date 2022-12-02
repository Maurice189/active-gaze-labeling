
from .image_descriptor import DeepImageDescriptor
from .utils import extract_patch

import tqdm
import numpy as np
import cv2 as cv
import PIL.Image as Image
import os.path
import os

def full_video2vecs(video_cap, out_dir, target_frames, scaled_size=None):
    feature_extractor = DeepImageDescriptor()
    with tqdm.tqdm(total=len(target_frames), desc='Processed frames', unit='frames') as pbar:
        while len(target_frames) > 0:
            ret, img = video_cap.read()
            pos_frame = int(video_cap.get(cv.CAP_PROP_POS_FRAMES))

            if pos_frame < target_frames[0]:
                continue

            target_frames.pop(0)
            pbar.update(1)

            if ret:
                frame_dir = os.path.join(out_dir, '{:03}'.format(pos_frame))
                os.makedirs(frame_dir, exist_ok=True)

                if scaled_size is None:
                    scaled = img
                else:
                    scaled = cv.resize(img, scaled_size, interpolation=cv.INTER_CUBIC)

                cv.imwrite(os.path.join(frame_dir, 'full.png'), scaled)

                # PIL.Image expects RGB
                img = cv.cvtColor(img, cv.COLOR_BGR2RGB)
                # Convert from NumPy to PIL.Image
                img = Image.fromarray(img)
                # Extract feature vector
                vec = feature_extractor.img2vec(img)
                np.save(os.path.join(frame_dir, 'full_desc.npy'), vec)


def patch_video2vecs(video_cap, out_dir, target_frames, target_loc, patch_size=(150, 150)):
    feature_extractor = DeepImageDescriptor()
    with tqdm.tqdm(total=len(target_frames), desc='Processed frames', unit='frames') as pbar:
        while len(target_frames) > 0:
            ret, img = video_cap.read()
            pos_frame = int(video_cap.get(cv.CAP_PROP_POS_FRAMES))

            if pos_frame < target_frames[0]:
                continue

            center = target_loc.pop(0)
            target_frames.pop(0)
            pbar.update(1)

            if ret:
                frame_dir = os.path.join(out_dir, '{:03}'.format(pos_frame))
                os.makedirs(frame_dir, exist_ok=True)

                # Extract gaze patch
                patch = extract_patch(img, center, patch_size)
                cv.imwrite(os.path.join(frame_dir, 'patch.png'), patch)

                # PIL.Image expects RGB
                patch = cv.cvtColor(patch, cv.COLOR_BGR2RGB)
                # Convert from NumPy to PIL.Image
                patch = Image.fromarray(patch)
                # Extract feature vector
                vec = feature_extractor.img2vec(patch)
                np.save(os.path.join(frame_dir, 'patch_desc.npy'), vec)


if __name__=='__main__':
    import argparse
    import os.path

    def process_file(video, ftype='full'):
        cap = cv.VideoCapture(video)
        fileNameFixations = os.path.splitext(video)[0] + ".fixation.npy"
        fixations = np.load(fileNameFixations)

        target_frames = []
        target_loc = []

        for start, end, fx, fy, _ in fixations:
            start, end = int(start), int(end)
            fx, fy = int(fx), int(fy)
            center = start + (end - start) // 2

            target_frames.append(center)
            target_loc.append((fy, fx))

        if ftype == 'full':
            out = full_video2vecs(cap, target_frames)
            filename = os.path.splitext(video)[0] + ".frame-desc.npy"
        else:
            out = patch_video2vecs(cap, target_frames, target_loc)
            filename = os.path.splitext(video)[0] + ".patch-desc.npy"

        np.save(filename, out)
        print('Successfully saved feature vectors to \'{}\''.format(filename))

    parser = argparse.ArgumentParser()
    parser.add_argument('--input', type=str, required=True)
    parser.add_argument('--type', choices=('full', 'patch'), required=True)
    args = parser.parse_args()
    
    if os.path.isdir(args.input):
        filenames = os.listdir(args.input)
        filenames = [f for f in filenames if f.endswith('mp4')]
        filenames = [os.path.join(args.input, f) for f in filenames]
        #filenames = [f for f in filenames if not os.path.isfile(f[:-3]+"fixation.npy")]
    else:
        filenames = [args.input]

    for filename in filenames:
        print('Process file: {}'.format(filename))
        try:
            process_file(filename, ftype=args.type)
        except Exception as e:
            print(e)
