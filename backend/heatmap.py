import numpy as np
import cv2
from pathlib import Path
import pickle
import gum

root_dir =  Path("C:\\Users\\kochme\\Projects\\active-gaze-labeling\\public\\Kunstausstellung\\savefiles\\08_03_2023 - 14_04_45")
fixations = {}

for fix_file in (root_dir / 'fixations').glob('*'):
    with open(fix_file, 'rb') as f:
        rec_id = fix_file.stem.split('_')[0]
        fixations[rec_id] = [pickle.load(f)] + fixations.get(rec_id, [])

for rec_id, fixations in fixations.items():
    positions = []
    for fix in fixations:
        positions.extend(fix.positions)
    img = gum.heatmap(positions, 1200, 1200, sig=4)
    cv2.imwrite(f'heatmap_{rec_id}.png', img)