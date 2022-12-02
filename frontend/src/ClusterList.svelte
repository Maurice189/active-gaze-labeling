<script>
  import {createEventDispatcher} from 'svelte';
  import {
    ListGroup,
    Badge,
    ListGroupItem, ButtonDropdown, DropdownMenu, DropdownItem, DropdownToggle
  } from 'sveltestrap';
  import { clusterDefinition, SelectedItems, assignedLabels, subClusters } from './stores.js';
  
  const dispatch = createEventDispatcher();

  function handleClick(src) {
    selectedCluster = src;
    dispatch('selected', src);
	}

  let selectedCluster = "s";

  function getColor(label, selected) {
    if (label == selected) {
      return "secondary";
    }
    return label == "s" || label == "u" ? "success" : "white";
  }

</script>

<svelte:head>
  <link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/bootstrap@5.1.3/dist/css/bootstrap.min.css">
</svelte:head>



<!--
<ListGroup style="overflow-x:scroll;" class="list-group-horizontal">
  {#each Object.entries($clusterDefinition) as [label, n]  (label)}
    <ListGroupItem tag="button" color={getColor(label, selectedCluster)} class="d-flex justify-content-between align-items-center" on:click={() => handleClick(label)}>
        <Badge rounded pill color="primary" style="background-color: {$colorScale[label]}!important;">{n.assigned.length}</Badge>
        {n.name}
    </ListGroupItem>
  {/each}
</ListGroup>
-->


<style>
  /* width */
::-webkit-scrollbar {
  width: 10px;
}

/* Track */
::-webkit-scrollbar-track {
  background: #f1f1f1;
}

/* Handle */
::-webkit-scrollbar-thumb {
  background: #888;
}

/* Handle on hover */
::-webkit-scrollbar-thumb:hover {
  background: #555;
}

</style>