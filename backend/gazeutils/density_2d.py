import numpy as np
from sklearn.neighbors import KernelDensity


def density_on_domain(point2d, domain_x, domain_y, bandwidth=.5):
    kde = KernelDensity(kernel='gaussian', bandwidth=bandwidth).fit(point2d)
    XX, YY = np.meshgrid(domain_x, domain_y)
    xy = np.vstack([XX.ravel(), YY.ravel()]).T
    return np.exp(kde.score_samples(xy)).reshape(XX.shape)


def domain_of_points(points, num_samples):
    xmin, ymin = np.min(points, axis=0)
    xmax, ymax = np.max(points, axis=0)
    X = np.linspace(xmin, xmax, num_samples)
    Y = np.linspace(ymin, ymax, num_samples)
    return X, Y


if __name__ == '__main__':
    import json
    import matplotlib.pyplot as plt
    from load_gaze import load_from_file 

    with open('presets/pupil.json', 'r') as f:
        config = json.load(f)
        gaze, _ = load_from_file('../../tests/data/pupil.csv', config)
        points = gaze[['POS_X', 'POS_Y']].values

        dom_x, dom_y = domain_of_points(points, num_samples=100)
        density = density_on_domain(points, dom_x, dom_y, bandwidth=.05)
        levels = np.linspace(0, density.max(), 60)

        plt.contourf(dom_x, dom_y, density, levels=levels)
        plt.scatter(points[:, 0], points[:, 1], alpha=.5, s=10)
        plt.show()