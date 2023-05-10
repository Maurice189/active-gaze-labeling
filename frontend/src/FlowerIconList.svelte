<script>
  import {sampleDefinition} from './stores.js';
  import FlowerIcon from "./FlowerIcon.svelte";
  import {
    ListGroup, ListGroupItem 
  } from 'sveltestrap';

  export let fids;
  export let size;

  $: mask = Object.fromEntries(fids.map(f => [f, true]));

</script>

<ListGroup flush class="list-group-horizontal" style="height: 100%; overflow-x: auto; overflow-y: hidden;">
    <!--
    {#each Object.values($sampleDefinition) as entry}
    -->
    {#each fids as fid}
    <ListGroupItem on:click={() => mask[fid] = !mask[fid]} tag="button" action style="width:{size}px; padding: 0; margin: 1px; background-color: black; opacity: {mask[fid] ? 1.0 : 0.25}">
        <FlowerIcon entry={$sampleDefinition[fid]} size={size}/>
    </ListGroupItem>
    {/each}
</ListGroup>