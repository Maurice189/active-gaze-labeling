<script>
  import { Image, Table, Tooltip, Input, Col, Row, FormGroup, Label, Popover, Button, Icon, ListGroup, ListGroupItem, Badge } from 'sveltestrap';
  import { createEventDispatcher } from 'svelte';
  import { SelectedItems, assignedLabels} from './stores.js';
  import RangeSlider from "svelte-range-slider-pips";

  export let displayed = {};
  let reversedSort = false;

  function sorted(indices, reversed) {
    return [...indices].sort(function(a, b){
        return reversed ? displayed[b]['score'] - displayed[a]['score'] : displayed[a]['score'] - displayed[b]['score']
    })
  }

  let isOpen3 = false;
  let isOpen4 = false;
  let isOpen5 = false;
  let isOpen6 = false;

  export let thresholdRange = [-1, 1];
  export let sizeRange = [0, 100];

  const dispatch = createEventDispatcher();

</script>

<!--
<Row class="g-0">
  <div class="root">
    <Table hover class="table table-bordered table-striped mb-0">
      <thead>
        <tr>
          <th>#</th>
          <th>Selected
              <Button color={"light"} id="controlledBtn3j" size="sm">
                <Icon name="gear-fill" />
              </Button>
                <Popover
                  bind:isOpen3
                  placement="right"
                  target="controlledBtn3j"
                  title="Filter"
                >
                  <Input label="Invert" id="c1" type="checkbox" on:change={e => dispatch('selectedChanged', {})} />
              </Popover>
          </th>
          <th>Size
              <Button color={"light"} id="controlledBtn6j" size="sm">
                <Icon name="filter-square-fill" />
              </Button>
                <Popover
                  bind:isOpen6
                  placement="right"
                  target="controlledBtn6j"
                  title="Filter"
                >
                <div style="width: 150px;">
                <RangeSlider 
                  bind:values={sizeRange} 
                  min={0}
                  max={100}
                  range={true}
                  float={true}
                  step={5}
                  pipstep={10}
                  all={"label"}
                  pips 
                />
                </div>
              </Popover>
          </th>
          <th>Confidence
              <Button color={"light"} id="controlledBtn5j" size="sm">
                <Icon name="filter-square-fill" />
              </Button>
                <Popover
                  bind:isOpen5
                  placement="right"
                  target="controlledBtn5j"
                  title="Filter"
                >
                <div style="width: 150px;">
                <RangeSlider 
                  bind:values={thresholdRange} 
                  min={-1}
                  max={1}
                  range={true}
                  float={true}
                  step={0.05}
                  pipstep={10}
                  all={"label"}
                  pips 
                />
                </div>
              </Popover>
          </th>
          <th>Thumbnail</th>
        </tr>
      </thead>
      <tbody>
        {#each sorted(Object.keys(displayed), reversedSort) as idx, i}
          <tr>
          <th scope="row">{i+1}</th>
          <td>{i+1}</td>
          <td>{displayed[idx]['size']}</td>
          <td>{displayed[idx]['score'].toFixed(2)}</td>
          <td>
              <div on:click={() => {$SelectedItems[idx] = !$SelectedItems[idx]}}>
              <Image 
                class={$SelectedItems[idx] ? "" : "inactive"}
                width=100
                loading="lazy"
                id = "thumbnail_{idx}"
                style="border-width: 4px; border-color: {displayed[idx]['color']};"
                thumbnail
                alt="{displayed[idx]['filename']}"
                src="./thumbnails/{displayed[idx]['filename']}"
              />
            </div>
          </td>
          <tr>
        {/each}
      </tbody>
    </Table>
  </div>
</Row>
-->

<Row class="g-0">
  <div class="root">
    <ListGroup>
    {#each sorted(Object.keys(displayed), reversedSort) as idx, i}
      <ListGroupItem>
        <Row xs="auto">
        <Col xs="auto">
          <Row style="margin: 0;">
            <!-- svelte-ignore a11y-click-events-have-key-events -->
            <div on:click={() => {$SelectedItems[idx] = !$SelectedItems[idx]}}>
              <Image 
                class={$SelectedItems[idx] ? "" : "inactive"}
                loading="lazy"
                id = "thumbnail_{idx}"
                style="width: 100px; border-width: 4px; border-color: {displayed[idx]['color']};"
                thumbnail
                alt="{displayed[idx]['filename']}"
                src="./thumbnails/{displayed[idx]['filename']}"
              />
            </div>
          </Row>
          <Row class="justify-content-center">
              <Badge rounded pill color="primary" style="width: 70px; margin-top: 5px; opacity: {$SelectedItems[idx] ? 1 : 0.1} background-color: {displayed[idx].color}!important;">
              {i+1} / {Object.keys(displayed).length}
              </Badge>
          </Row>
        </Col>
        <Col xs="auto" style="padding: 0;">
          <Row>
            <p style="margin: 0;">
              <b>Sample count:</b> 
              <Badge color="dark" pill>
              {displayed[idx]['size']}
              </Badge>
            </p>
            <p style="margin: 0;">
              <b>Confidence (mean):</b> 
              <Badge color="dark" pill>
              {displayed[idx]['score'].toFixed(2)}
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
    height: 700px;
    overflow: auto;
  }

  :global(.inactive) {
    filter: opacity(0.3);
  }
  </style>