import numpy as np
import cv2

def crop_square(img):
    height, width, _ = img.shape
    s = min(height, width)

    crop_h = height - s
    crop_w = width - s

    crop_w_half = crop_w // 2
    crop_h_half = crop_h // 2

    return img[crop_h_half: height-(crop_h-crop_h_half), crop_w_half: width-(crop_w-crop_w_half)]


def crop_at(img, xpos, ypos, cropsize):
    height, width, _ = img.shape

    top = ypos - cropsize
    bottom = ypos + cropsize
    left = xpos - cropsize
    right = xpos + cropsize

    left = np.clip(left, 0, width-1)
    right = np.clip(right, 0, width-1)
    top = np.clip(top, 0, height-1)
    bottom = np.clip(bottom, 0, height-1)

    return img[top: bottom, left: right]


crop_size = 500

while True:
    img = cv2.imread("C:\\Users\\kochme\\Projects\\active-gaze-labeling\\public\\Kunstausstellung\\thumbnails\\300x300\\124_R01.png")
    print('img: ' + str(img.shape))

    ypos = np.random.randint(low=0, high=img.shape[0])
    xpos = np.random.randint(low=0, high=img.shape[1])

    cropped_1 = crop_at(img, xpos, ypos, crop_size // 2)
    print('cropped_1: ' + str(cropped_1.shape))

    cropped_2 = crop_square(cropped_1)
    print('cropped_2: ' + str(cropped_2.shape))
    assert cropped_2.shape[0] == cropped_2.shape[1]

    scaled = cv2.resize(cropped_2, (crop_size, crop_size), interpolation=cv2.INTER_CUBIC)
    print('scaled: ' + str(scaled.shape))

    img = cv2.rectangle(img, (xpos-crop_size//2, ypos-crop_size//2), (xpos+crop_size//2, ypos+crop_size//2), color=(0, 0, 255), thickness=1)

    cv2.imshow('original', img)
    cv2.imshow('cropped_1', cropped_1)
    cv2.imshow('cropped_2', cropped_2)
    cv2.imshow('scaled', scaled)
    print('-'*10)

    key = cv2.waitKey(0)
    if key & 0xff == ord('q'):
        break