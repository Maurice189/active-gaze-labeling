import cv2
import numpy as np
from tqdm import tqdm

def center_crop_1D(pos, size, bounds, symmetric=True):
    """ Get symmetric pixel range around the center.
    If necessary, this range gets truncated.

    Parameters
    ----------
    center: int
        Integer coordinate (1D) of the ceneter 
    length: int
        Region around the center 
    bounds: tuple
        Lower (inclusive) and upper bound (exclusive) of valid range

    Returns
    -------
    tuple:
        Symmetric pixel range around center 
    """
    if symmetric:
        lx = np.clip(pos-size, bounds[0], bounds[1])
        rx = np.clip(pos+size, bounds[0], bounds[1])
    else:
        if pos - size < bounds[0]:
            lx = bounds[0]
            rx = 2 * size - bounds[0]
        elif pos + size > bounds[1]:
            lx = bounds[1] - 2 * size
            rx = bounds[1]
        else:
            lx = pos - size
            rx = pos + size
    return lx, rx


def crop_square(img):
    height, width, _ = img.shape
    s = min(height, width)
    crop_h = height - s
    crop_w = width - s
    crop_w_half = crop_w // 2
    crop_h_half = crop_h // 2
    return img[crop_h_half: height-(crop_h-crop_h_half), crop_w_half: width-(crop_w-crop_w_half)]


def center_crop(img, xpos, ypos, crop_size, symmetric=True):
    lx, rx = center_crop_1D(xpos, crop_size // 2, (0, img.shape[1]), symmetric)
    ly, ry = center_crop_1D(ypos, crop_size // 2, (0, img.shape[0]), symmetric)
    return img[ly:ry, lx:rx]


"""
def crop_at(img, xpos, ypos, crop_size, prevent_clip=True):
    height, width, _ = img.shape

    top = ypos - crop_size
    bottom = ypos + crop_size
    left = xpos - crop_size
    right = xpos + crop_size

    left = np.clip(left, 0, width-1)
    right = np.clip(right, 0, width-1)
    top = np.clip(top, 0, height-1)
    bottom = np.clip(bottom, 0, height-1)

    clipped = (crop_size == (right-left) == (bottom-top))
    return img[top: bottom, left: right], clipped
"""


def video_capture(video_filename):
    return cv2.VideoCapture(str(video_filename))


def load_thumbnails(video_cap, df, cropsize, dstsize=-1, crop_symmetric=True):
    """ Function to extract the frames with required crop-size with the available
    gaze points from the gaze file(.csv)"""

    start_frame, end_frame = df['POS_FRAME'].min(), df['POS_FRAME'].max()
    video_cap.set(cv2.CAP_PROP_POS_FRAMES, start_frame - 1)

    with tqdm(total=len(df.index), unit='images', desc='load_thumbnails') as t:
        while True:
            success, frame = video_cap.read()
            if not success:
                break
            frame_no = int(video_cap.get(cv2.CAP_PROP_POS_FRAMES))
            df_frame = df[df['POS_FRAME'] == frame_no]

            if frame_no > end_frame:
                break
            if df_frame.empty:
                continue

            for index, row in df_frame.iterrows():
                height, width, _ = frame.shape
                xpos = np.clip(int(row['POS_X']), 0, width-1)
                ypos = np.clip(int(row['POS_Y']), 0, height-1)
                out = frame

                if cropsize > 0:
                    out = center_crop(frame, xpos, ypos, cropsize, symmetric=crop_symmetric)
                
                if dstsize > 0:
                    out = cv2.resize(out, (dstsize, dstsize), interpolation=cv2.INTER_AREA)
                elif cropsize > 0:
                    out = cv2.resize(out, (cropsize, cropsize), interpolation=cv2.INTER_CUBIC)
                t.update()
                yield index, out


def img_grid(imgs, dst_size=(800, 800)):
    count = len(imgs)
    h, w, c = imgs[0].shape

    length = np.ceil(np.sqrt(count)).astype(int)
    img_grid = np.zeros((h*length, w*length, c), np.uint8)

    for x in range(length):
        for y in range(length):
            if (x*length)+y < len(imgs):
                img_grid[y*h: (y+1)*h, x*w: (x+1)*w] = imgs[(x*length)+y]
    return cv2.resize(img_grid, dst_size, interpolation=cv2.INTER_AREA)


if __name__ == '__main__':
    import argparse
    import json
    from load_gaze import load_from_file
    from utils import add_frame_col

    parser = argparse.ArgumentParser()
    parser.add_argument('--gaze', type=str, required=True)
    parser.add_argument('--video', type=str, required=True)
    parser.add_argument('--config', type=str, required=True)
    parser.add_argument('--cropsize', type=int, default=150)
    args = parser.parse_args()

    cap = cv2.VideoCapture(args.video)

    with open(args.config, 'r') as f:
        config = json.load(f)
        gaze, _ = load_from_file(args.gaze, config)
        gaze = add_frame_col(gaze, int(cap.get(cv2.CAP_PROP_FPS)), remove_offset=True, exists_ok=True)

        for fix_id, gaze_fix in gaze.groupby('FIXATION_ID'):
            print(gaze_fix)
            thumbnails = list(load_thumbnails(cap, gaze_fix, cropsize=args.cropsize, dstsize=150, crop_symmetric=False))
            cv2.imshow(f'FIX ID: {fix_id}. # of samples: {len(gaze_fix.index)}', img_grid(thumbnails, dst_size=(500, 500)))
            if cv2.waitKey(0) & 0xFF == ord('q'):
                break
            cv2.destroyAllWindows()
