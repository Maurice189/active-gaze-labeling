<script>
  import { Image, Table, Tooltip, Input, Col, Row, FormGroup, Label, Popover, Button, Icon, ListGroup, ListGroupItem, Badge } from 'sveltestrap';
  import { createEventDispatcher } from 'svelte';
  import { SelectedItems, thumbnailSize, sampleDefinition, clusterDefinition} from './stores.js';
  import FlowerIcon from "./FlowerIcon.svelte";
  import * as d3 from 'd3';

  export let displayed = [];
  let reversedSort = false;

  function sorted(entries, reversed) {
    return [...entries].sort(function(a, b){
        return reversed ? b.confidence - a.confidence : a.confidence - b.confidence;
    });
  }

  const dispatch = createEventDispatcher();

  function getColor(fid, idx) {
      const distRanks = $sampleDefinition[fid].distRanks;
      const nRank = distRanks[idx] / distRanks.length;
      const color = d3.color(d3.interpolateYlOrRd(nRank)).formatHex();
      //const alpha = "0" + parseInt(5 + (nRank * 64)).toString(16);
      return color + '88';
  }


</script>

<Row>
  <div class="root">
    <ListGroup>
    {#each sorted(displayed, reversedSort) as entry, idx}
      <ListGroupItem style="background-color: {(idx % 2 === 0) ? "#eeeeee" : "#fafafa"};">
          <Row>
            <Col xs="5" class="justify-content-center">
              <!-- svelte-ignore a11y-click-events-have-key-events -->
                <Row class="justify-content-center">
                  <div style="width: 150px;" on:click={() => {$SelectedItems[entry.idx] = !$SelectedItems[entry.idx]}}>
                    {#if $sampleDefinition[entry.idx].label.substring(0, 2) === "t_"}
                      <FlowerIcon enabled={$SelectedItems[entry.idx]} entry={entry} size={145}/>
                    {:else}
                      <Image 
                        loading="lazy"
                        id = "thumbnail_{entry.filename}"
                        style="opacity: {$SelectedItems[entry.idx] ? 1.0 : 0.25}; border: none; border-radius: 50%; background-color: {$clusterDefinition[$sampleDefinition[entry.idx].label].color};"
                        thumbnail
                        alt="{entry.filename}"
                        src="./thumbnails/{$thumbnailSize}/{entry.filename}"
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
                  <!--
                  <div class="" style="width: 50px; height: 50px; background-color: {(fidx % 2 === 0) ? "blue" : "red"};">
                  </div>
                  -->
                {/each}
              {/each}
            </Col>
          </Row>

          <!--
          -->
          <Row class="justify-content-center">
              <Badge rounded pill color="primary" style="width: 120px; margin-top: 5px; opacity: {$SelectedItems[idx] ? 1 : 0.1} background-color: {entry.color}!important;">
              <!--
              {idx+1} / {displayed.length}
              -->
              </Badge>
          </Row>
        <!--
        <Col xs="auto" style="padding: 0;">
          <Row>
            <p style="margin: 0;">
              <b>Sample count:</b> 
              <Badge color="dark" pill>
              {entry.size}
              </Badge>
            </p>
            <p style="margin: 0;">
              <b>Confidence (mean):</b> 
              <Badge color="dark" pill>
              {entry.confidence.toFixed(2)}
              </Badge>
            </p>
          </Row>
          <Row>
            <Col xs="auto">
              <Button outline color={"dark"} style="padding: 0 5px 0 5px" size="sm" on:click={(e) => dispatch('selected', {'idx': idx})}>
                <Icon name="arrow-right-square-fill" />
                Refine </Button>
            </Col>
          </Row>
        </Col>
          -->
      </ListGroupItem>
    {/each}
    </ListGroup>
  </div>
</Row>

<style>
  .root {
    display: block;
    position: relative;
    width: 100%;
    height: 1500px;
    overflow: auto;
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