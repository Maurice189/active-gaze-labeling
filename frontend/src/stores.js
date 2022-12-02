import { writable } from 'svelte/store';

export const selectedCluster = writable(0);
export const clusterDefinition = writable({});
export const colorScale = writable({});
export const assignedLabels = writable([]);
export const SelectedItems = writable({});
export const subClusters = writable({});