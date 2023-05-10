import numpy as np
import scipy.stats


def entropy(prob):
    return scipy.stats.entropy(prob)


def least_confidence(prob):
    return np.max(prob)


def margin(prob):
    if len(prob) >= 2:
        arr = prob.flatten()
        arr.sort()
        return arr[-1] - arr[-2]
    else:
        return 0
