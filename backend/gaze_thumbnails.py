import cv2
import pandas as pd
import logging
import argparse
import pathlib
import numpy as np
from tqdm import tqdm

#logging.basicConfig(level=logging.DEBUG)


def crop_square(img):
    height, width, _ = img.shape
    s = min(height, width)

    crop_h = height - s
    crop_w = width - s

    crop_w_half = crop_w // 2
    crop_h_half = crop_h // 2

    return img[crop_h_half: height-(crop_h-crop_h_half), crop_w_half: width-(crop_w-crop_w_half)]


def crop_at(img, xpos, ypos, crop_size):
    height, width, _ = img.shape

    top = ypos - crop_size
    bottom = ypos + crop_size
    left = xpos - crop_size
    right = xpos + crop_size

    left = np.clip(left, 0, width-1)
    right = np.clip(right, 0, width-1)
    top = np.clip(top, 0, height-1)
    bottom = np.clip(bottom, 0, height-1)

    return img[top: bottom, left: right]

def video_capture(video_filename):
    return cv2.VideoCapture(str(video_filename))


def frame_from_timestamp(video_cap, timestamp_ns):
    fps = video_cap.get(cv2.CAP_PROP_FPS)
    offset = timestamp_ns.iloc[0]
    frames = (timestamp_ns-offset)*fps*1e-9
    return frames.astype(int) + 1


def aggregate_by_frame(df, agg='mean'):
    df = df.groupby('frame').agg(agg).reset_index()
    df['xpos'] = df['xpos'].astype(int)
    df['ypos'] = df['ypos'].astype(int)
    return df


def load_thumbnails(video_cap, df, cropsize, dstsize=-1):
    """ Function to extract the frames with required crop-size with the available
    gaze points from the gaze file(.csv)"""

    start_frame, end_frame = df['frame'].min(), df['frame'].max()
    video_cap.set(cv2.CAP_PROP_POS_FRAMES, start_frame - 1)

    with tqdm(total=len(df.index), unit='images', desc='load_thumbnails') as t:
        while True:
            success, frame = video_cap.read()
            if not success:
                break
            frame_no = int(video_cap.get(cv2.CAP_PROP_POS_FRAMES))
            df_frame = df[df['frame'] == frame_no]

            if frame_no > end_frame:
                break
            if df_frame.empty:
                continue

            for _, row in df_frame.iterrows():
                height, width, _ = frame.shape
                xpos = np.clip(int(row['xpos']), 0, width-1)
                ypos = np.clip(int(row['ypos']), 0, height-1)
                out = frame

                if cropsize > 0:
                    out = crop_at(frame, xpos, ypos, cropsize)
                #out = crop_square(out)

                if dstsize > 0:
                    out = cv2.resize(out, (dstsize, dstsize), interpolation=cv2.INTER_AREA)
                elif cropsize > 0:
                    out = cv2.resize(out, (cropsize, cropsize), interpolation=cv2.INTER_CUBIC)
                t.update()
                yield out


    """
    for _, row in tqdm(df.iterrows(), total=len(df.index), unit='images', desc='load_thumbnails', disable=False):
        video_cap.set(cv2.CAP_PROP_POS_FRAMES, row['frame'])
        success, frame = video_cap.read()
        if not success:
            break

        height, width, _ = frame.shape
        xpos = np.clip(int(row['xpos']), 0, width-1)
        ypos = np.clip(int(row['ypos']), 0, height-1)
        out = frame

        if cropsize > 0:
            out = crop_at(frame, xpos, ypos, cropsize)
        #out = crop_square(out)

        if dstsize > 0:
            out = cv2.resize(out, (dstsize, dstsize), interpolation=cv2.INTER_AREA)
        elif cropsize > 0:
            out = cv2.resize(out, (cropsize, cropsize), interpolation=cv2.INTER_CUBIC)
        yield out
    """

def extract_frames(video_filename, fixation_filename, path_to_save_images, cropsize, dstsize):
    """ Function to extract the frames with required crop-size with the available
    gaze points from the gaze file(.csv)"""

    gaze_df = pd.read_csv(fixation_filename)
    video = cv2.VideoCapture(str(video_filename))
    fps = video.get(cv2.CAP_PROP_FPS)

    path_to_save_images.mkdir(parents=True, exist_ok=True)
    logging.debug(f'Extracted frames will be available in the following folder {path_to_save_images}')

    if ('startframe' not in gaze_df.columns) or ('end frame' not in gaze_df.columns):
        print(f'"start frame" or "end frame" are not defined in {fixation_filename} and will be computed.')
        offset = gaze_df['start timestamp [ns]'].iloc[0]

        gaze_df['start frame'] = (gaze_df['start timestamp [ns]']-offset)*fps*1e-9
        gaze_df['end frame'] = (gaze_df['end timestamp [ns]']-offset)*fps*1e-9

    center_frames = .5*(gaze_df['end frame']-gaze_df['start frame'])+gaze_df['start frame']
    center_frames = center_frames.astype(int).tolist()

    for row, frame_no in enumerate(center_frames):
        video.set(cv2.CAP_PROP_POS_FRAMES, frame_no);
        success, frame = video.read()
        if not success:
            break

        height = frame.shape[0]  # Height of the frame - 1080
        width = frame.shape[1]  # Width of the frame - 1088

        xpos = int(gaze_df.iloc[row]['fixation x [px]'])
        ypos = int(gaze_df.iloc[row]['fixation y [px]'])

        xpos = np.clip(xpos, 0, width-1)
        ypos = np.clip(ypos, 0, height-1)

        out = frame
        if cropsize > 0:
            out = crop_at(frame, xpos, ypos, cropsize)
        out = crop_square(out)

        if dstsize > 0:
            out = cv2.resize(out, (dstsize, dstsize), interpolation=cv2.INTER_AREA)
        elif cropsize > 0:
            out = cv2.resize(out, (cropsize, cropsize), interpolation=cv2.INTER_CUBIC)

        out_file = str(video_filename.stem) + '_' + str(frame_no)  + '.png'
        cv2.imwrite(str(path_to_save_images / out_file), out)

    logging.debug('Finished extracting frames. No of extracted frames: {}'.format(len(list(path_to_save_images.glob('*.png')))))
    video.release()
    cv2.destroyAllWindows()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument('--video_filename', type=pathlib.Path, required=True)
    parser.add_argument('--fixations', type=pathlib.Path, required=True)
    parser.add_argument('--final_path', type=pathlib.Path, required=True)
    parser.add_argument('--cropsize', type=int, default=-1)
    parser.add_argument('--dstsize', type=int, default=-1)
    args = parser.parse_args()

    video_filename = args.video_filename  # Video filename
    path_to_save_images = args.final_path
    extract_frames(video_filename, args.fixations , path_to_save_images, args.cropsize // 2, args.dstize)