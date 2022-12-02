
def get_range_1d(center, length, bounds):
    """ Get symmetric pixel range around the center.
    If necessary, this range gets truncated.

    Parameters
    ----------
    center: int
        Integer coordinate (1D) of the center 
    length: int
        Region around the center 
    bounds: tuple
        Lower (inclusive) and upper bound (exclusive) of valid range

    Returns
    -------
    tuple:
        Symmetric pixel range around center 
    """
    if center - length < bounds[0]:
        lx = bounds[0]
        rx = 2 * length - bounds[0]
    elif center + length > bounds[1]:
        lx = bounds[1] - 2 * length
        rx = bounds[1]
    else:
        lx = center - length
        rx = center + length
    return lx, rx

def extract_patch(frame, patch_center, patch_size):
    cy, cx = patch_center
    nh, nw = patch_size

    ly, ry = get_range_1d(cy, nh // 2, (0, frame.shape[0]))
    lx, rx = get_range_1d(cx, nw // 2, (0, frame.shape[1]))
    return frame[ly:ry, lx:rx]