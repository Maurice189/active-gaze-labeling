import numpy as np
from scipy.cluster.hierarchy import linkage, is_valid_linkage, cut_tree, to_tree, leaves_list, fcluster

def buildTree(n_samples, children, embedding, max_depth=100):
    def leafNode(idx, depth):
        return {'name': f'd#{idx}', 'value': 1, 'depth': depth}, {'pos_list': [embedding[idx]], 'sample_count': 1}

    def convertToLeafNode(node, value):
        node.pop('children', None)
        node['value'] = value
        return node

    def combineNodes(idx, left, right, left_info, right_info, depth):
        sample_count = left_info['sample_count']+right_info['sample_count']
        pos_list = left_info['pos_list']+right_info['pos_list']
        
        centroid_mean = np.mean(pos_list, axis=0)
        dists_to_mean = np.linalg.norm(pos_list-centroid_mean, axis=1)
        centroid_var = np.var(dists_to_mean)
        centroid_idx = np.argmin(dists_to_mean)

        return {'name': str(idx), 
                'depth': depth,
                'children': [left, right], 
                'centroid_idx': centroid_idx.item(),
                'centroid_var': centroid_var.item()}, {'pos_list': pos_list, 'sample_count': sample_count}


    def createNode(idx, depth=0):
        left_child, right_child = children[idx]

        if left_child >= n_samples:
            left, left_info = createNode(left_child-n_samples, depth+1)
            if left['depth'] >= max_depth:
                convertToLeafNode(left, value=left_info['sample_count'])
        else:
            left, left_info = leafNode(left_child, depth)

        if right_child >= n_samples:
            right, right_info = createNode(right_child-n_samples, depth+1)
            if right['depth'] >= max_depth:
                convertToLeafNode(right, value=right_info['sample_count'])
        else:
            right, right_info = leafNode(right_child, depth)

        return combineNodes(idx, left, right, left_info, right_info, depth)

    return createNode(n_samples-2)

def bfs(tree):
    levels = {} 
    queue = [tree]

    while len(queue) > 0:
        node = queue.pop(0)
        if 'children' in node: 
            queue.extend(node['children'])
        levels[node['depth']] = levels.get(node['depth'], []) + [node]
    
    depths = range(max(levels.keys()))
    for d in depths:
        if d not in levels:
            levels[d] = []
    return levels

def get_json_tree(linkage_mat):
    tree = to_tree(linkage_mat)
    leaves = leaves_list(linkage_mat).tolist()

    def create_leaf():
        return {'name': leaves.pop(0), 'value': 0}

    def traverse(node):
        assert not node.is_leaf()
        children = []
        if not node.left.is_leaf():
            left = traverse(node.get_left())
            children.append(left)
        else:
            children.append(create_leaf())

        if not node.right.is_leaf():
            right = traverse(node.get_right())
            children.append(right)
        else:
            children.append(create_leaf())

        return {'name': node.get_id(), 'count': node.get_count(), 'children': children}
    return traverse(tree)
