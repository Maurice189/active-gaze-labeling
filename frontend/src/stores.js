import { writable } from 'svelte/store';

export const selectedCluster = writable(0);
export const clusterDefinition = writable({
    's' : {name: 'selected', assigned: [], color: "#0000ff", trainable: false},
    'u' : {name: 'unassigned', assigned: [], color: "#bbbbbb", trainable: false},
    'd' : {name: 'discarded', assigned: [], color: "#000000", trainable: false},
});

export const sampleDefinition = writable([]);
export const colorScale = writable({});
export const assignedLabels = writable([]);
export const SelectedItems = writable({});
export const thumbnailSize = writable("");