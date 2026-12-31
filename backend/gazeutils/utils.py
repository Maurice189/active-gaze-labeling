import numpy as np

def add_frame_col(gaze, fps, remove_offset=True, exists_ok=False):
    if 'POS_FRAME' in gaze and not exists_ok:
        raise ValueError('POS_FRAME column already exists!')
    if remove_offset:
        offset = gaze['TIMESTAMP_NS'].values[0]
    else:
        offset = 0
    gaze['POS_FRAME'] = gaze['TIMESTAMP_NS'].apply(lambda t_ns: (t_ns-offset)*fps*1e-9).round()
    gaze['POS_FRAME'] = (gaze['POS_FRAME'] + 1).astype(int)
    return gaze


def gaze_at_frame(gaze, pos_frame, agg='first'):
    entries = gaze[gaze['POS_FRAME'] == pos_frame]
    num_entries, _ = entries.shape

    if num_entries < 1:
        return False, None
    if agg == 'first':
        return True, entries.iloc[0]
    if agg == 'center':
        return True, entries.iloc[num_entries//2]
    if agg == 'mean':
        return True, entries.mean()
    raise ValueError(f"Unknown aggregation method: '{agg}'")

