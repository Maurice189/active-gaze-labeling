import matplotlib.pyplot as plt
import seaborn as sns
# Apply the default theme
sns.set_theme(font_scale=1.25)
from pathlib import Path
from train import load_model

PUBLIC_DIR = Path('C:\\Users\\kochme\\Projects\\active-gaze-labeling\\public\\\Kunstausstellung')
CLASSIFIER_DIR = PUBLIC_DIR / 'classifiers'

def load_classifier(path):
    classifier_file = CLASSIFIER_DIR / (path + '.pth')
    success = classifier_file.is_file()
    if success:
        _, classifier_info = load_model(classifier_file)
        return classifier_info['phase_stats']


s1 = load_classifier('26_09_2023 - 11_57_13')
s2 = load_classifier('26_09_2023 - 17_29_13')
s3 = load_classifier('26_09_2023 - 17_42_19')
s4 = load_classifier('26_09_2023 - 17_53_14')

train_acc = []
val_acc = []

print(s1)


fig, ax = plt.subplots(nrows=2, ncols=2)

ax[0, 0].plot(s1['train']['acc'], '*-', label='Training acc.', linewidth=2)
ax[0, 0].plot(s1['val']['acc'], '*-', label='Validation acc.', linewidth=2)
ax[0, 0].set_xlabel('Epoch')
ax[0, 0].set_ylabel('Loss')

ax[1, 0].set_ylim(0.75, 1)
ax[1, 0].plot(s2['train']['acc'], '*-', label='Training acc.', linewidth=2)
ax[1, 0].plot(s2['val']['acc'], '*-', label='Validation acc.', linewidth=2)
ax[1, 0].set_xlabel('Epoch')
ax[1, 0].set_ylabel('Loss')

ax[0, 1].set_ylim(0.75, 1)
ax[0, 1].plot(s3['train']['acc'], '*-', label='Training acc.', linewidth=2)
ax[0, 1].plot(s3['val']['acc'], '*-', label='Validation acc.', linewidth=2)
ax[0, 1].set_xlabel('Epoch')
ax[0, 1].set_ylabel('Loss')

ax[1, 1].set_ylim(0.75, 1)
ax[1, 1].plot(s4['train']['acc'], '*-', label='Training acc.', linewidth=2)
ax[1, 1].plot(s4['val']['acc'], '*-', label='Validation acc.', linewidth=2)
ax[1, 1].set_xlabel('Epoch')
ax[1, 1].set_ylabel('Loss')

#plt.legend()
plt.show()