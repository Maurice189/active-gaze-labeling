import pickle
from pathlib import Path

from utils import Fixation

FIX_DIR = Path('D:\\Projects\\active-gaze-labeling\\public\\Kunstausstellung\\fixations')

for fix_file in FIX_DIR.glob('*'):
    with open(fix_file, 'rb+') as f:
        fix = pickle.load(f)
        print(fix.thumbnail_dir)

        fix.thumbnail_dir = 'D:/' / Path(*fix.thumbnail_dir.parts[3:])
        fix.overlay_file = 'D:/' / Path(*fix.overlay_file.parts[3:])

        #new_fix = Fixation(fix.samples, fix.fix_dir, fix.thumbnail_dir, fix.overlay_file)

        f.seek(0)
        #pickle.dump(fix, f)