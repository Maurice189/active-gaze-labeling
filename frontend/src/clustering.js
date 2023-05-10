
import { clusterDefinition, assignedLabels, subClusters, SelectedItems} from './stores.js';

export function addClusterTo(srcLabel, dstLabel) {
    const srcAssigned = $clusterDefinition[srcLabel].assigned;
    const dstAssigned = $clusterDefinition[dstLabel].assigned;
    var selectedInd = [];

    const srcEntries = filterEntries(getThumbnailEntries(filterSelected($subClusters, $SelectedItems)), thresholdRange, sizeRange);
    Object.keys(srcEntries)
    .forEach((k) => {selectedInd.push(...$subClusters[k]['assigned'])});

    for (const idx of selectedInd) {
    const prevLabel = $assignedLabels[idx];
    $assignedLabels[idx] = dstLabel;
    $clusterDefinition[prevLabel].assigned = $clusterDefinition[prevLabel].assigned.filter(x => x != idx)
    }

    $clusterDefinition[srcLabel].assigned = srcAssigned.filter(x => !selectedInd.includes(x));
    $clusterDefinition[dstLabel].assigned = Array.from(new Set([...dstAssigned, ...selectedInd]));
}


export function deleteCluster() {
    const keys = Object.keys($clusterDefinition);
    const newKeyIdx = (keys.indexOf(displayedCluster) + 1) % keys.length;

    const copy = Object.assign({}, $clusterDefinition);
    const copy2 = [...$assignedLabels];

    if (copy[displayedCluster].assigned.length > 0) {
        if (!('u' in copy)) {
        copy['u'] = {name: 'unassigned', assigned: [], color: [0, 0, 0]};
        }

        for (const idx of copy[displayedCluster].assigned) {
        copy2[idx] = 'u';
        }

        copy['u'].assigned = copy['u'].assigned.concat(copy[displayedCluster].assigned)
    }

    delete copy[displayedCluster];
    displayedCluster = keys[newKeyIdx];
    fetchSubClusters();

    $clusterDefinition = copy;
    $assignedLabels = copy2;
}

export function renameCluster(name) {
    $clusterDefinition[modalInput.cluster].name = name;
}