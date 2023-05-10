<script>
  import { Image, Table, Tooltip, Input, Col, Row, FormGroup, Label, Popover, Button, Icon, ListGroup, ListGroupItem, Badge } from 'sveltestrap';
  import { createEventDispatcher } from 'svelte';
  import { SelectedItems, thumbnailSize, sampleDefinition} from './stores.js';

  export let displayed = [];
  let reversedSort = false;

  function sorted(entries, reversed) {
    return [...entries].sort(function(a, b){
        return reversed ? b.confidence - a.confidence : a.confidence - b.confidence;
    });
  }

  const dispatch = createEventDispatcher();

</script>

<Row>
  <div class="root">
    <ListGroup>
    {#each sorted(displayed, reversedSort) as entry, idx}
      <ListGroupItem style="background-color: {(idx % 2 === 0) ? "#eeeeee" : "#fafafa"};">
        <Row xs="auto">
        <Col xs="auto">
          <Row style="margin: 0;">
            <Col xs="auto">
              <!-- svelte-ignore a11y-click-events-have-key-events -->
              <div on:click={() => {$SelectedItems[idx] = !$SelectedItems[idx]}}>
                <Image 
                  class={$SelectedItems[idx] ? "" : "inactive"}
                  loading="lazy"
                  id = "thumbnail_{idx}"
                  style="width: 150px; border-width: 3px; border-radius: 50%; border-color: {entry.color};"
                  thumbnail
                  alt="{entry.filename}"
                  src="./thumbnails/{$thumbnailSize}/{entry.filename}"
                />
              </div>
            </Col>
            <Col xs="auto" style="max-height: 150px; overflow-y: auto; max-width: 300px;">
              {#each entry.assigned as fid, fidx}
                {#each $sampleDefinition[fid].filenames as filename}
                  <img 
                    loading="lazy"
                    id = "thumbnail_{filename}"
                    style="width: 50px; border-style: solid; border-radius: 50%; border-width: 2px; border-color: red;"
                    thumbnail
                    alt="{filename}"
                    src="./thumbnails/{$thumbnailSize}/{filename}"
                  />
                  <!--
                  <div class="" style="width: 50px; height: 50px; background-color: {(fidx % 2 === 0) ? "blue" : "red"};">
                  </div>
                  -->
                {/each}
              {/each}
            </Col>
          </Row>

          <Row class="justify-content-center">
              <Badge rounded pill color="primary" style="width: 70px; margin-top: 5px; opacity: {$SelectedItems[idx] ? 1 : 0.1} background-color: {entry.color}!important;">
              {idx+1} / {displayed.length}
              </Badge>
          </Row>
        </Col>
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
        </Row>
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