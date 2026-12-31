import cv2



def gaze_plot(img, points, inner_radius=5, outer_radius=25):
    for _, row in points.iterrows():
        center_x, center_y = row[['POS_X', 'POS_Y']].values.astype(int)
        cv2.circle(img, (center_x, center_y), radius=inner_radius, color=(0, 0, 200), thickness=-1)
        cv2.rectangle(img, (max(center_x - outer_radius, 0), max(0, center_y - outer_radius)), (min(img.shape[1], center_x + outer_radius), min(img.shape[0], center_y + outer_radius)), color=(0, 0, 0), thickness=1, lineType=cv2.LINE_AA)