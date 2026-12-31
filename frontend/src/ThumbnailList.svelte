<script>
  import { Image, Col, Row, ListGroup, ListGroupItem, Badge, Container, ButtonDropdown, DropdownToggle, DropdownMenu, DropdownItem, Tooltip} from 'sveltestrap';
  import { createEventDispatcher } from 'svelte';
  import { SelectedItems, thumbnailSize, sampleDefinition, clusterDefinition} from './stores.js';
  import FlowerIcon from "./FlowerIcon.svelte";

  export let slideshowEnabled;
  export let displayed = [];
  let reversedSort = true;

  function sorted(entries, reversed) {
    return [...entries].sort(function(a, b){
        return reversed ? b.confidence - a.confidence : a.confidence - b.confidence;
    });
    /*
    return [...entries].sort(function(a, b){
        return reversed ? b.positions_1d[b.fixation_index] - a.positions_1d[a.fixation_index] : a.positions_1d[a.fixation_index] - b.positions_1d[b.fixation_index];
    });
    */
  }

  const dispatch = createEventDispatcher();
  let isActive = false;
  let currFid = null;
  let t = 0;
  let s = 1;

  $: td = getTimeDelta(t); 

  function getTimeDelta(tc) {
      let td = 0;

      if (tc == 3 || tc == 5) 
          td = 1;
      else if (tc == 4) 
          td = 2;
      else if (tc == 7 || tc == 9) 
          td = -1;
      else if (tc == 8) 
          td = -2;
        
      return td;
  }

  function getFid(td, fid, activeFid) {
    if (fid !== activeFid || !slideshowEnabled)
      return fid;

    const parts = fid.split('_');
    const rec_id = parts.slice(0, -1).join('_');
    const fid_id = parts.slice(-1);

    let tf = parseInt(fid_id) + td;
    return rec_id + "_" + tf;
  }

  setInterval(function(){ 
    if (isActive) {
      t = (t + 1) % 10;
    }
  }, 500);
</script>

<Row class="g-0">
      <ListGroup>
      {#each sorted(displayed, reversedSort) as entry, idx}
        <!--
        <ListGroupItem style="background-color: {(idx % 2 === 0) ? "#eeeeee" : "#fafafa"};">
        -->
        <ListGroupItem style="background-color: #fff;">
            <Row style="padding: 0 1em 1em 1em;">
                  <ButtonDropdown size="sm" style="max-width: 80px;">
                    <DropdownToggle color="secondary" outline caret>
                      &#8644;
                    </DropdownToggle>
                    <DropdownMenu>
                      {#each Object.entries($clusterDefinition) as [label, n]  (label)}
                          {#if label !== entry.label}
                            {#if label !== "s" && label.substring(0, 2) !== "t_"}
                              <DropdownItem on:click={() => dispatch('moveTo', {'fid': entry.idx, 'dstLabel': label})}>
                                  <Badge rounded pill color="primary" style="background-color: {$clusterDefinition[label].color}!important;">{n.assigned.length}</Badge>
                                  {n.name}
                              </DropdownItem>
                            {/if}
                        {/if}
                      {/each}
                    </DropdownMenu>
                  </ButtonDropdown>
            </Row>
            <Row>
              <Col xs="5">
                <!-- svelte-ignore a11y-click-events-have-key-events -->
                  <Row>
                    <div style="display: flex; justify-content: center;" on:click={() => {$SelectedItems[entry.idx] = !$SelectedItems[entry.idx]}} on:mouseenter={() => {isActive = true; s = 1; currFid = entry.idx; dispatch('itemHovered', {'fid': entry.idx})}} on:mouseleave={(e) => {isActive = false; t = 0; dispatch('itemHoveredExit', {'fid': entry.idx})}}>
                      {#if $sampleDefinition[entry.idx].label.substring(0, 2) === "t_"}
                        <FlowerIcon enabled={$SelectedItems[entry.idx]} entry={entry} size={145}/>
                      {:else}
                        <div style="position: relative; text-align: center; max-width: 150px;">
                        <Image 
                          loading="lazy"
                          style="opacity: {$SelectedItems[entry.idx] ? 1.0 : 0.25}; border: none; border-radius: 50%; background-color: {$clusterDefinition[$sampleDefinition[entry.idx].label].color}; filter: sepia({getFid(td, entry.idx, currFid) === entry.idx ? 0 : 100}%);"
                          thumbnail
                          alt="{entry.idx}"
                          src="./overlays/{getFid(td, entry.idx, currFid)}.png"
                        />
                        </div>
                      {/if}
                    </div>
                  </Row>
                  <Row style="margin-top: 10px; padding: 0 30px 0 30px" class="justify-content-center">
                      <Badge rounded pill color="secondary">
                      <b>&#402;<sub>u</sub> = </b> {entry.confidence.toFixed(2)}
                      </Badge>
                  </Row>
              </Col>
              <!--
                    style="width: 50px; border: none; border-radius: 50%; background-color: {$clusterDefinition[$sampleDefinition[fid].samplePred[filename].label].color};"
              -->
              <Col xs="7" style="max-height: 150px; overflow-y: auto;">
                {#each entry.assigned as fid, fidx}
                  {#each $sampleDefinition[fid].filenames as filename, sidx}
                      <span style="width: 50px; position: relative;">
                      {#if $sampleDefinition[fid].label.substring(0, 2) === "t_"}
                        <Image 
                          loading="lazy"
                          id = "thumbnail_{filename}"
                          style="width: 50px; border: none; border-radius: 50%;"
                          thumbnail
                          alt="{filename}"
                          src="./thumbnails/{$thumbnailSize}/{filename}"
                        />
                      {:else}
                        <Image 
                          loading="lazy"
                          id = "thumbnail_{filename}"
                          style="width: 50px; border-radius: 50%; background-color: transparent"
                          thumbnail
                          alt="{filename}"
                          src="./thumbnails/{$thumbnailSize}/{filename}"
                        />
                      {/if}
                      {#if $sampleDefinition[fid].fixation_index === sidx}
                        <span style="font-size: 15px; color: black; position: absolute; top: 20px; right: 5px;">&#11088;</span>
                      {/if}
                      </span>
                  {/each}
                {/each}
              </Col>
            </Row>
            <Row class="justify-content-center">
                <Badge rounded pill color="primary" style="width: 120px; margin-top: 5px; opacity: {$SelectedItems[idx] ? 1 : 0.1} background-color: {entry.color}!important;"></Badge>
            </Row>
        </ListGroupItem>
      {/each}
      </ListGroup>
</Row>

<style>
  :global(.inactive) {
    filter: opacity(0.3);
  }

    /* width */
  :global(::-webkit-scrollbar) {
    width: 5px;
  }

  /* Track */
  :global(::-webkit-scrollbar-track) {
    background: #f1f1f1;
  }

  /* Handle */
  :global(::-webkit-scrollbar-thumb) {
    background: #cdcdcd;
  }

  /* Handle on hover */
  :global(::-webkit-scrollbar-thumb:hover) {
    background: #bebebe;
  }
  </style>