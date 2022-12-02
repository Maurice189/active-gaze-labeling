<script>
  import { onMount } from "svelte";
  import {
    Col,
    Row,
    Spinner,
    Button,
    Tooltip,
    Collapse,
    Navbar,
    NavbarToggler,
    NavbarBrand,
    Nav,
    NavItem,
    NavLink,
    ButtonGroup,
    Icon,
    Dropdown,
    DropdownToggle,
    DropdownMenu,
    DropdownItem,
    Popover,
    Input,
    Form,
    FormGroup,
    Card, CardBody, CardTitle, CardHeader, CardSubtitle, CardFooter, ListGroup, ListGroupItem, ButtonDropdown, Badge,
    ModalFooter, ModalBody, ModalHeader,
    Label,
    InputGroup,
    Container,
    InputGroupText
  } from 'sveltestrap';


  import RangeSlider from "svelte-range-slider-pips";
  import ColorPicker from 'svelte-awesome-color-picker';
  import { clusterDefinition, assignedLabels, subClusters, SelectedItems, selectedCluster} from './stores.js';
  import ThumbnailList from './ThumbnailList.svelte'
  import EmbeddingView from './EmbeddingView.svelte'
  import Modals from './Modals.svelte'
  import IndentedTree from './IndentedTree.svelte'
  import * as d3 from 'd3';

  let displayedCluster = "s";
  let thresholdRange = [0, 1];
  let sizeRange = [0, 1000];
  let numSubClusters = [25];
  let awaitingPromise = false;
  let awaitingFetchedSamples = false;
  let modalInput = {modal: "none", cluster: "s"};
  let numNeighbors = [15];
  let minDistance = [0.1];
  let sizeLimits = [0, 5000];

  let showApproved = true;
  let showUnapproved = true;

  let confidence = [];
  let invertedSelected;
  let filenames = [];
  let chunkSize = 1000;
  let isOpenUMAP = false;
  let isOpenApproved = false;
  let embedding = [];

  $: invertedSelected, function () {
      $SelectedItems = invertSelection($SelectedItems);
  }

  onMount(() => {
      fetch('http://127.0.0.1:5000/state/reset')
      .then((response) => response.json())
      .then((data) => {
        console.log(data['msg']);
      })
      .catch((error) => {
        console.error('Error:', error);
      });
  });


  function filterEntries(entries, score_range, size_range) {
    const filteredEntries =
               Object.keys(entries)
               .filter(k => entries[k].score >= score_range[0] && entries[k].score <= score_range[1])
               .filter(k => entries[k]['size'] >= size_range[0] && entries[k]['size'] <= size_range[1])
               .map(k => [k, entries[k]]);
      
    return Object.fromEntries(filteredEntries);
  }

  function filterSelected(subClusterDef, selected) {
      const filteredKeys = Object.keys(subClusterDef).filter(k => selected[k]);
      return Object.fromEntries(filteredKeys.map(k => [k, subClusterDef[k]]));
  }

  function getThumbnailEntries(subClusterDef) {
      var entries = {};

      for (const idx of Object.keys(subClusterDef)) {
        const indices = subClusterDef[idx].assigned;
        const sum = indices.map(j => confidence[j]).reduce((a, b) => a + b, 0);
        const avg = sum / indices.length;
        entries[idx] = {'color': $clusterDefinition[$assignedLabels[idx]].color, 'filename': filenames[idx], 'size': subClusterDef[idx]['size'], 'score': avg};
      }
      return entries;
  }

  function fetchSubClusters () {
      const count = numSubClusters[0];
      if (!(displayedCluster in $clusterDefinition)) {
        return;
      }
      const zip = (a, b) => a.map((k, i) => [k, b]);
      fetch('http://127.0.0.1:5000/cluster', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          indices: $clusterDefinition[displayedCluster].assigned,
          num_clusters: count
        }),
      })
      .then((response) => response.json())
      .then((data) => {
        console.log('$subClusters:', data);
        $SelectedItems = Object.fromEntries(zip(Object.keys(data), true));
        $subClusters = data;

        if (Object.keys(data).length > 0) {
          const minSize = Math.min(...[...Object.values(data)].map(v => v['size']));
          const maxSize = Math.max(...[...Object.values(data)].map(v => v['size']));
          sizeLimits = [minSize, maxSize];
          sizeRange = [minSize, maxSize];
        }
        thresholdRange = [0, 1];
      })
      .catch((error) => {
        console.error('Error:', error);
      });
  }


  function fetchState(filename) {
		fetch('./state/pull/' + filename)
    .then((response) => response.json())
    .then((state) => {
      console.log(state);
      var newLabels = state['labels']

      if ('s' in $clusterDefinition) {
        newLabels['s'] = $clusterDefinition['s'];
      }
      else {
        newLabels['s'] = {name: 'selected', assigned: [], color: [0, 0, 0]};
      }

      var colorScale = d3.scaleOrdinal(d3.schemeCategory10).range();
      var idx = 0;

      for (const l of Object.keys(newLabels)) {
        if (!('color' in newLabels[l])) {
          newLabels[l].color = colorScale[idx];
          idx++;
        }
      }

      var labels = Array($assignedLabels.length);
      for (const k of Object.keys(newLabels)) {
        for (const idx of newLabels[k].assigned) {
          labels[idx] = k;
        }
      }
      filenames = state['filenames']
      embedding = state['embedding']

      confidence = Array(filenames.length).fill(1);
      displayedCluster = 's';
      fetchSubClusters();

      $assignedLabels = labels;
      $clusterDefinition = newLabels;
    });
	}

  function requestPredictLabels () {
      awaitingPromise = true;
      fetch('http://127.0.0.1:5000/predictLabels', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          'labels': $clusterDefinition,
          'indices': $clusterDefinition['u'].assigned
        }),
      })
      .then((response) => response.json())
      .then((data) => {
        console.log("requestPredictLabels()", data);

        awaitingPromise = false;
        const copy = JSON.parse(JSON.stringify($clusterDefinition));
        const copy2 = [...$assignedLabels];
        const copy3 = [...confidence];

        for (var num = 0; num < data.assigned.length; num++) {
          const idx = $clusterDefinition['u'].assigned[num];
          const predicted = data.assigned[num];

          copy['u'].assigned = copy['u'].assigned.filter(i => i !== idx)
          copy[predicted].assigned.push(idx);
          copy2[idx] = predicted;
          copy3[idx] = data.confidence[num];
        }

        console.log(copy);

        $clusterDefinition = copy;
        $assignedLabels = copy2;
        confidence = copy3;
      })
      .catch((error) => {
        console.error('Error:', error);
        awaitingPromise = false;
      });
  }


  function requestEmbedding () {
      awaitingPromise = true;
      fetch('http://127.0.0.1:5000/createEmbedding', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          labels: $clusterDefinition,
          umap: {min_dist: minDistance[0], n_neighbors: numNeighbors[0]}
        }),
      })
      .then((response) => response.json())
      .then((data) => {
        $clusterDefinition['s'] = {name: 'selected', assigned: [], color: "#0000ff"}
        embedding = data.pos;
        awaitingPromise = false;
      })
      .catch((error) => {
        console.error('Error:', error);
        awaitingPromise = false;
      });
  }

  function addClusterTo(srcLabel, dstLabel) {
    const srcAssigned = $clusterDefinition[srcLabel].assigned;
    const dstAssigned = $clusterDefinition[dstLabel].assigned;
    var selectedInd = [];

    const srcEntries = filterEntries(getThumbnailEntries(filterSelected($subClusters, $SelectedItems)), thresholdRange, sizeRange);
    Object.keys(srcEntries)
      .forEach((k) => {selectedInd.push(...$subClusters[k]['assigned'])});


    /*
    Object.entries($SelectedItems)
      .filter(([k, selected]) => selected)
      .forEach(([k, v]) => {selectedInd.push(...$subClusters[k]['assigned'])});
    */

    for (const idx of selectedInd) {
      const prevLabel = $assignedLabels[idx];
      $assignedLabels[idx] = dstLabel;
      $clusterDefinition[prevLabel].assigned = $clusterDefinition[prevLabel].assigned.filter(x => x != idx)
    }

    $clusterDefinition[srcLabel].assigned = srcAssigned.filter(x => !selectedInd.includes(x));
    $clusterDefinition[dstLabel].assigned = Array.from(new Set([...dstAssigned, ...selectedInd]));
  }

  function invertSelection(selection) {
    var newSelected = {};
    for (const k of Object.keys(selection)) {
      newSelected[k] = !selection[k];
    }
    return newSelected;
  }

  async function fetchStateFiles() {
		const response = await self.fetch('./state/list');
		if (response.ok) {
  		return response.json();
		} else {
			throw new Error();
		}
	}

  function requestChunk(size) {
      awaitingFetchedSamples = true;

      fetch('http://127.0.0.1:5000/chunk/'+size, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          umap: {min_dist: minDistance[0], n_neighbors: numNeighbors[0]}
        }),
      })
      .then((response) => response.json())
      .then((data) => {
        filenames = data.filenames
        embedding = data.pos;

        $clusterDefinition['s'] = {name: 'selected', assigned: [], color: "#0000ff"}
        $clusterDefinition['u'] = {name: 'unassigned', assigned: data.added_indices, color: "#aaaaaa"}

        $assignedLabels = $assignedLabels.concat(Array(data.added_indices.length).fill('u'));
        confidence = confidence.concat(Array(data.added_indices.length).fill(1));
        awaitingFetchedSamples = false;
      })
      .catch((error) => {
        awaitingFetchedSamples = false;
        console.error('Error:', error);
      });
	}

  function sendCurrentState() {
      fetch('http://127.0.0.1:5000/state/push', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify($clusterDefinition),
      })
      .then((response) => response.json())
      .then((data) => {
        console.log('successfully stored to file: ', data['filename']);
      })
      .catch((error) => {
        console.error('Error:', error);
      });
  }

  let colorPickerOpened = false;

  function deleteCluster() {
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

  function renameCluster(name) {
    $clusterDefinition[modalInput.cluster].name = name;
  }

</script>

<svelte:head>
  <link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/bootstrap@5.1.3/dist/css/bootstrap.min.css">
  <link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/bootstrap-icons@1.7.0/font/bootstrap-icons.css">
</svelte:head>

<Row>
  <Navbar color="dark" dark expand="md">
    <NavbarBrand href="/">active gaze labeling</NavbarBrand>
    {#if awaitingPromise}
      <Spinner color="light" type="grow" size="sm" inNavbar/>
    {/if}
      <Nav class="me-auto" navbar>
        {#if displayedCluster in $clusterDefinition}
          <Dropdown nav inNavbar>
            <DropdownToggle nav caret>
              Actions on 
                  <Badge rounded pill color="primary" style="background-color: {$clusterDefinition[displayedCluster].color}!important;">{$clusterDefinition[displayedCluster].assigned.length}</Badge>
                    {$clusterDefinition[displayedCluster].name}
            </DropdownToggle>
            <DropdownMenu>
              <DropdownItem header>Actions</DropdownItem>
              <DropdownItem on:click={(e) => modalInput = {modal: "rename", cluster: displayedCluster}} disabled={displayedCluster === "s"}>Rename</DropdownItem>
              <DropdownItem on:click={(e) => modalInput = {modal: "delete", cluster: displayedCluster}} disabled={displayedCluster === "s"}>Delete</DropdownItem>
            </DropdownMenu>
          </Dropdown>
        {/if}
        <Dropdown nav inNavbar>
        <DropdownToggle nav caret>Synchronize</DropdownToggle>
        <DropdownMenu end>
          <DropdownItem on:click={sendCurrentState}>Push current state</DropdownItem>
          <DropdownItem divider />
          {#await fetchStateFiles()}
              <DropdownItem header>Pull state [await server response]</DropdownItem>
          {:then dataOut}
              <DropdownItem header>Pull state from server</DropdownItem>
            {#each dataOut['states'] as state}
              <DropdownItem on:click={(e) => fetchState(state)}>{state}</DropdownItem>
            {/each}
          {/await}
        </DropdownMenu>
        </Dropdown>
          <Dropdown nav inNavbar>
            <DropdownToggle nav caret>
              Pipeline
            </DropdownToggle>
            <DropdownMenu>
              <DropdownItem on:click={(e) => requestEmbedding()}>Create 2D Embedding</DropdownItem>
              <DropdownItem on:click={(e) => requestPredictLabels()}>Predict labels on unassigned</DropdownItem>
            </DropdownMenu>
          </Dropdown>
      </Nav>
      <Nav class="ms-auto" navbar>
        <InputGroup size="sm">
            <Button disabled={awaitingFetchedSamples} on:click={(e) => requestChunk(chunkSize)}>
                {#if awaitingFetchedSamples}
                <Spinner color="light" size="sm"/>
                {/if}
              Load new samples
            </Button>
          <Input
            type="number"
            name="number"
            id="exampleNumber"
            placeholder="sample size"
            bind:value={chunkSize}
          />
        </InputGroup>
    </Nav>
  </Navbar>
</Row>

<Row class="g-0">
    <Col xs="auto">
        <Row class="g-0">
          <Card>
            {#if displayedCluster in $clusterDefinition}
            <CardHeader>
              <CardTitle>
                    <Tooltip target="colorBtn" placement="right">
                      Pick color
                    </Tooltip>
                    <Button id="colorBtn" style="font-size: 20px; margin: 0; padding: 0;" color={"light"} on:click={() => colorPickerOpened = !colorPickerOpened}>
                      <Badge rounded pill color="primary" style="background-color: {$clusterDefinition[displayedCluster].color}!important;">{$clusterDefinition[displayedCluster].assigned.length}</Badge>
                    </Button>
                    <ButtonDropdown>
                      <DropdownToggle style="padding-left: 0; font-size: 20px;" color="light" caret class="">
                          <b>{$clusterDefinition[displayedCluster].name}</b>
                      </DropdownToggle>
                      <DropdownMenu end>
                        {#each Object.entries($clusterDefinition) as [label, n]  (label)}
                          <DropdownItem style="border-width: 0;" class="d-flex justify-content-between align-items-center" on:click={(e) => {displayedCluster = label; fetchSubClusters();}}>
                              <Badge rounded pill color="primary" style="background-color: {$clusterDefinition[label].color}!important;">{n.assigned.length}</Badge>
                              {n.name}
                          </DropdownItem>
                        {/each}
                      </DropdownMenu>
                    </ButtonDropdown>
                      {#if colorPickerOpened}
                        <div style="position: absolute; margin-left: 50%; z-index: 5;">
                          <ColorPicker isTextInput={false} isInput={false} bind:hex={$clusterDefinition[displayedCluster].color}/>
                        </div>
                      {/if}


              </CardTitle>
              <CardSubtitle class="text-muted">
                <Row class="justify-content-start">
                  <Col xs="auto">
                  <ButtonDropdown size="sm">
                    <DropdownToggle color="secondary" outline caret>
                      <Badge rounded pill color="secondary">
                        {Object.keys($subClusters).length} 
                      </Badge>
                      subgroups
                    </DropdownToggle>
                    <DropdownMenu>
                      <DropdownItem header>Number of subgroups</DropdownItem>
                      <DropdownItem>
                      <RangeSlider 
                        pips
                        values={numSubClusters}
                        on:stop={(e) => { numSubClusters = e.detail.values; fetchSubClusters();}}
                        min={1}
                        max={$clusterDefinition[displayedCluster].assigned.length}
                        range={false}
                        first={"label"}
                        last={"label"}
                        float={true}
                        rest={false}
                      />
                      </DropdownItem>
                    </DropdownMenu>
                  </ButtonDropdown>
                  </Col>

                  <Col xs="auto">
                  <ButtonDropdown size="sm">
                    <DropdownToggle color="secondary" caret outline>
                      <Badge rounded pill color="secondary">
                        {Object.keys(filterEntries(getThumbnailEntries($subClusters), thresholdRange, sizeRange)).length} of {Object.keys($subClusters).length} 
                      </Badge>
                      filtered
                      </DropdownToggle>
                    <DropdownMenu>
                      <DropdownItem header>Sample Count</DropdownItem>
                      <DropdownItem>
                          <RangeSlider 
                            pips
                            bind:values={sizeRange} 
                            min={sizeLimits[0]}
                            max={sizeLimits[1]}
                            range={true}
                            float={true}
                            rest={false}
                            first={"label"}
                            last={"label"}
                          />
                      </DropdownItem>
                      <DropdownItem header>Confidence</DropdownItem>
                      <DropdownItem>
                        <RangeSlider 
                          pips
                          bind:values={thresholdRange} 
                          step={0.01}
                          min={0}
                          max={1}
                          range={true}
                          rest={false}
                          float={true}
                          first={"label"}
                          last={"label"}
                        />
                      </DropdownItem>
                    </DropdownMenu>
                  </ButtonDropdown>
                  </Col>

                  <Col xs="auto">
                  <ButtonDropdown size="sm">
                    <DropdownToggle color="secondary" outline caret>
                      Move
                      <Badge rounded pill color="secondary">
                        <!--
                        {Object.values($SelectedItems).filter(x => x).length}
                        -->
                        {Object.keys(filterEntries(getThumbnailEntries(filterSelected($subClusters, $SelectedItems)), thresholdRange, sizeRange)).length}
                      </Badge>
                      selected to
                    </DropdownToggle>
                    <DropdownMenu>
                    {#each Object.entries($clusterDefinition) as [label, n]  (label)}
                        {#if label !== displayedCluster}
                          {#if label !== "s"}
                            <DropdownItem on:click={() => {addClusterTo(displayedCluster, label); fetchSubClusters();} }>
                                <Badge rounded pill color="primary" style="background-color: {$clusterDefinition[label].color}!important;">{n.assigned.length}</Badge>
                                {n.name}
                            </DropdownItem>
                          {/if}
                      {/if}
                    {/each}
                      <DropdownItem tag="button" on:click={() =>{
                        modalInput = {modal: "new"};
                      }}>
                      <Badge rounded pill color="primary">0</Badge>
                      New subgroup</DropdownItem>
                    </DropdownMenu>
                  </ButtonDropdown>
                  </Col>

                </Row>
              </CardSubtitle>
            </CardHeader>
            {/if}
            <CardBody style="padding: 0;">
            <ThumbnailList on:selected={(e) => {$clusterDefinition['s'].assigned = $subClusters[e.detail.idx].assigned; displayedCluster = 's'; fetchSubClusters(); }} on:selectedChanged={() => {$SelectedItems = invertSelection($SelectedItems);}} bind:sizeRange={sizeRange} bind:thresholdRange={thresholdRange} displayed={filterEntries(getThumbnailEntries($subClusters), thresholdRange, sizeRange)}/>
            </CardBody>
          </Card>
        </Row>
    </Col>
    <Col class="d-flex justify-content-center">
        <Card>
            <CardHeader>
              <CardTitle>Projection of <u>{$assignedLabels.length}</u> thumbnails
              <Button color={"light"} id="controlledBtn9j" size="sm">
                <Icon name="gear-fill" />
              </Button>
                <Popover
                  bind:isOpen9={isOpenUMAP}
                  placement="right"
                  target="controlledBtn9j"
                  title="UMAP Parameters"
                >
                <ListGroup style="width: 250px; padding: 0;">
                  <ListGroupItem>
                      <p class="fs-8 text-muted">Number of neighbors</p>
                      <RangeSlider 
                        bind:values={numNeighbors} 
                        min={2}
                        max={100}
                        range={false}
                        float={true}
                        step={1}
                        pipstep={25}
                        all={"label"}
                        pips 
                      />
                  </ListGroupItem>
                  <ListGroupItem>
                      <p class="fs-8 text-muted">Minimum distance</p>
                      <RangeSlider 
                        bind:values={minDistance} 
                        min={0}
                        max={1}
                        range={false}
                        float={true}
                        step={0.05}
                        pipstep={10}
                        all={"label"}
                        pips 
                      />
                  </ListGroupItem>
                </ListGroup>
              </Popover>
              <Button color={"light"} id="controlledBtn8j" size="sm">
                <Icon name="filter-square-fill" />
              </Button>
                <Popover
                  bind:isOpen3={isOpenApproved}
                  placement="right"
                  target="controlledBtn8j"
                  title="Filter"
                >
                  <Input id="c2" type="checkbox" label="Show approved" bind:checked={showApproved} />
                  <Input id="c3" type="checkbox" label="Show unapproved" bind:checked={showUnapproved} />
              </Popover>
              </CardTitle>
              <CardSubtitle>
              </CardSubtitle>
            </CardHeader>
            <CardBody>
              <EmbeddingView confidence={confidence} showApproved={showApproved} showUnapproved={showUnapproved} on:brushed={() => {displayedCluster = 's'; fetchSubClusters();}} thumbnailIndices={filterEntries(getThumbnailEntries(filterSelected($subClusters, $SelectedItems)), thresholdRange, sizeRange)} filenames={filenames} positions={embedding}/>
            </CardBody>
        </Card>
    </Col>
    <Col xs="3">
    </Col>
</Row>

<Modals on:closed={(e) => {
  const out = e.detail;
  if (!out.canceled) {
    if (out.modal === "rename") {
      renameCluster(out.data.name);
    }
    else if (out.modal === "delete") {
      deleteCluster();
    }
    else if (out.modal === "new") {
      $clusterDefinition[out.data.name] = {name: out.data.name, assigned: [], color: out.data.color};
      addClusterTo(displayedCluster, out.data.name); 
    }
  }
  modalInput.modal = "";
}} modalInput={modalInput}></Modals>

<style>
  :global(.selected) {
    opacity: 1 !important;
    stroke: black;
    stroke-width: 1px;
  }
</style>
