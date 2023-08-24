<script>
  import { Image, Col, Row, ListGroup, ListGroupItem, Badge} from 'sveltestrap';
  import { createEventDispatcher } from 'svelte';
  import { SelectedItems, thumbnailSize, sampleDefinition, clusterDefinition} from './stores.js';
  import FlowerIcon from "./FlowerIcon.svelte";
  import Bar1d from './Bar1d.svelte';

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

  function getFid(tc, fid, activeFid) {
    if (fid !== activeFid)
      return fid;

    const [rec_id, fid_id] = fid.split('_');
    const tf = parseInt(fid_id) + tc - 2;
    return rec_id + "_" + tf;
  }


  setInterval(function(){ 
    if (isActive) {
      t = (t + 1) % 5;;
    }
  }, 500);

</script>
<Row class="g-0">
  <div class="root">
    <div style="display: flex; height: 100%; flex-direction: row;">
      <!--
      <Bar1d width={10} height={1100} values={sorted(displayed).map(e => e.positions_1d[e.fixation_index])}></Bar1d>
      -->
      <div style="overflow: auto; display:block;">
      <ListGroup>
      {#each sorted(displayed, reversedSort) as entry, idx}
        <ListGroupItem style="background-color: {(idx % 2 === 0) ? "#eeeeee" : "#fafafa"};">
            <Row>
              <Col xs="1" class="justify-content-center">
                <!--
                  <ButtonDropdown size="sm">
                    <DropdownToggle color="secondary" outline caret>
                      Move to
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
                      <DropdownItem tag="button" on:click={() => dispatch('newSubgroup', {})}>
                      <Badge rounded pill color="primary">0</Badge>
                      New subgroup
                      </DropdownItem>
                    </DropdownMenu>
                  </ButtonDropdown>
                          src="./overlays/{entry.idx}.png"
                -->
              </Col>
              <Col xs="4" class="justify-content-center">
                <!-- svelte-ignore a11y-click-events-have-key-events -->
                  <Row class="justify-content-center">
                    <div style="width: 150px;" on:click={() => {$SelectedItems[entry.idx] = !$SelectedItems[entry.idx]}} on:mouseenter={() => {isActive = true; currFid = entry.idx; dispatch('itemHovered', {'fid': entry.idx})}} on:mouseleave={(e) => {isActive = false; t = 0; dispatch('itemHoveredExit', {'fid': entry.idx})}}>
                      {#if $sampleDefinition[entry.idx].label.substring(0, 2) === "t_"}
                        <FlowerIcon enabled={$SelectedItems[entry.idx]} entry={entry} size={145}/>
                      {:else}
                        <Image 
                          loading="lazy"
                          id = "thumbnail_{entry.filenames[entry.fixation_idx]}"
                          style="opacity: {$SelectedItems[entry.idx] ? 1.0 : 0.25}; border: none; border-radius: 50%; background-color: {$clusterDefinition[$sampleDefinition[entry.idx].label].color};"
                          thumbnail
                          alt="{entry.idx}"
                          src="./overlays/{getFid(t, entry.idx, currFid)}.png"
                        />
                      {/if}
                    </div>
                  </Row>
                  <Row style="margin-top: 10px;" class="justify-content-center">
                      <Badge rounded pill color="secondary" style="width: 120px;">
                      <b>Uncertainty:</b> {entry.confidence.toFixed(2)}
                      </Badge>
                  </Row>
              </Col>
              <Col xs="7" style="max-height: 150px; overflow-y: auto;">
                {#each entry.assigned as fid, fidx}
                  {#each $sampleDefinition[fid].filenames as filename, sidx}

                    {#if $sampleDefinition[fid].label.substring(0, 2) === "t_"}
                      <Image 
                        loading="lazy"
                        id = "thumbnail_{filename}"
                        style="width: 50px; border: none; border-radius: 50%; background-color: {$clusterDefinition[$sampleDefinition[fid].samplePred[filename].max_label].color};"
                        thumbnail
                        alt="{filename}"
                        src="./thumbnails/{$thumbnailSize}/{filename}"
                      />
                    {:else}
                      <Image 
                        loading="lazy"
                        id = "thumbnail_{filename}"
                        style="width: 50px; border-radius: 50%; background-color: transparent;"
                        thumbnail
                        alt="{filename}"
                        src="./thumbnails/{$thumbnailSize}/{filename}"
                      />
                    {/if}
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
      </div>
    </div>
  </div>
</Row>

<style>
  .root {
    display: block;
    position: relative;
    width: 100%;
    height: 1300px;
  }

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