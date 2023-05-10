<script>
import { onMount } from "svelte";
import {
  Col,
  Row,
  Button,
  Tooltip,
  Icon,
  DropdownToggle,
  DropdownMenu,
  DropdownItem,
  Popover,
  Input,
  FormGroup,
  ButtonGroup,
  Card, CardBody, CardTitle, CardHeader, CardSubtitle, ListGroup, ListGroupItem, ButtonDropdown, Badge, Label, Container
} from 'sveltestrap';


  import RangeSlider from "svelte-range-slider-pips";
  import ColorPicker from 'svelte-awesome-color-picker';
  import {clusterDefinition, SelectedItems, thumbnailSize, sampleDefinition} from './stores.js';
  import ThumbnailList from './ThumbnailList.svelte'
  import FlowerList from "./FlowerList.svelte";
  import Navbar from './Navbar.svelte'
  import EmbeddingCanvas from './EmbeddingCanvas.svelte'
  import Modals from './Modals.svelte'
  import * as d3 from 'd3';
  import FlowerIcon from "./FlowerIcon.svelte";
  import FlowerIconList from "./FlowerIconList.svelte";

  let DIVERGING_COLORSCALES = [
    {scale: d3.interpolateBrBG, name: 'BrBg'},
    {scale: d3.interpolatePRGn, name: 'PRGn'},
    {scale: d3.interpolatePiYG, name: 'PiYG'},
    {scale: d3.interpolatePuOr, name: 'PuOr'},
    {scale: d3.interpolateRdBu, name: 'RdBu'},
    {scale: d3.interpolateRdGy, name: 'RdGy'},
    {scale: d3.interpolateRdYlBu, name: 'RdYlBu'},
    {scale: d3.interpolateRdYlGn, name: 'RdYlGn'},
    {scale: d3.interpolateSpectral, name: 'Spectral'},
    {scale: d3.interpolateBuGn, name: 'BuGn'},
    {scale: d3.interpolateBuPu, name: 'BuPu'},
    {scale: d3.interpolateGnBu, name: 'GnBu'},
    {scale: d3.interpolateOrRd, name: 'OrRd'},
    {scale: d3.interpolatePuBuGn, name: 'PuBuGn'},
    {scale: d3.interpolatePuBu, name: 'PuBu'},
    {scale: d3.interpolatePuRd, name: 'PuRd'},
    {scale: d3.interpolateRdPu, name: 'RdPu'},
    {scale: d3.interpolateYlGnBu, name: 'YlGnBu'},
    {scale: d3.interpolateYlGn, name: 'YlGn'},
    {scale: d3.interpolateYlOrBr, name: 'YlOrBr'},
    {scale: d3.interpolateYlOrRd, name: 'YlOrRd'},
    {scale: d3.interpolateCividis, name: 'Cividis'},
    {scale: d3.interpolateViridis, name: 'Viridis'},
    {scale: d3.interpolateInferno, name: 'Inferno'},
    {scale: d3.interpolateMagma, name: 'Magma'},
    {scale: d3.interpolatePlasma, name: 'Plasma'},
    {scale: d3.interpolateWarm, name: 'Warm'},
    {scale: d3.interpolateCool, name: 'Cool'}
  ];


  let displayedCluster = "s";
  let thresholdRange = [0, 1];
  let classifierThreshold = [0.5];
  let sizeRange = [0, 1000];
  let numSubClusters = [25];
  let scatterCanvasOpacity = [1.0];
  let overlapOpacity = [1.0];
  let heatmapOpacity = [1.0];
  let awaitingPromise = false;
  let awaitingTransform = false;
  let awaitingTraining = false;
  let awaitingClassify = false;
  let awaitingFetchedSamples = false;
  let modalInput = {modal: "none", cluster: "s"};
  let numNeighbors = [15];
  let numEpochs = [10];
  let minDistance = [0.1];
  let sizeLimits = [0, 5000];
  let sampleAggregated = {};
  let colorPickerOpened = false;
  let maxClassifierThreshold = 1.0;
  let invertedSelected;
  let isOpenUMAP = false;
  let isOpenVisualParam = false;
  let isOpenUncertain = false;
  let isOpen9 = false;
  let isOpen13 = false;
  let isOpen91 = false;
  let isOpen97 = false;
  let densityEncoding = "standard";
  let colorScale;

  let fixationsOnlyEnabled = false;
  let globalBrushEnabled = false;

  let availableThumbnailSizes;
  let selectedFixations = {};

  //$: classifierLabelSelected = Object.fromEntries( Object.keys($clusterDefinition).map(l => [l, false]));
  let classifierLabelSelected = {};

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

      fetch('http://127.0.0.1:5000/thumbnails/sizes')
      .then((response) => response.json())
      .then((data) => {
        availableThumbnailSizes = data['sizes']
        $thumbnailSize = availableThumbnailSizes[0];
      })
      .catch((error) => {
        console.error('Error:', error);
      });
});

  function countMaxLabels(fids, targetLabel) {
    return fids.map(maxClassLabel).filter(l => l === targetLabel).length;
  }

  function selectedMasked(mask) {
    return Object.keys(mask).filter(l => mask[l]);
  }


  function maxClassLabel(fid) {
    let distr = $sampleDefinition[fid].labelDistr;
    return Object.entries(distr).reduce((a, r) => a[1] > r[1] ? a : r)[0] 
  }


  function filterRanges(entries, score_range, size_range) {
    return entries
      .filter(k => k.confidence >= score_range[0] && k.confidence <= score_range[1])
      .filter(k => k.size >= size_range[0] && k.size <= size_range[1]);
  }

  function filterSelected(entries, selected) {
    for (var idx = 0; idx < entries.length; idx++) {
      entries[idx].displayed = selected[entries[idx].idx];
    }
    return entries;
  }

  function getThumbnailEntries(subClusterDef) {
      var entries = [];
      for (const idx of Object.keys(subClusterDef)) {
        const indices = subClusterDef[idx].assigned;
        const sum = indices.map(j => $sampleDefinition[j].confidence).reduce((a, b) => a + b, 0);
        let e = JSON.parse(JSON.stringify($sampleDefinition[idx]))
        e.idx = idx;
        e.assigned = indices;
        e.size = indices.length;
        e.confidence = sum / indices.length;
        e.displayed = true;
        e.flowerData = {};
        for (const [label, group] of Object.entries($clusterDefinition)) {
            if (label !== 's' && label !== 'u' && label.substring(0, 2) !== "t_") {
                e.flowerData[label] = {color: group.color, relValue: 0};
            }
        }
        for (const fid of indices) {
            // const label = $sampleDefinition[fid].label;
            const labelDistr = $sampleDefinition[fid].labelDistr;
            for (const label of Object.keys(e.flowerData)) {
                if (label in labelDistr)
                  e.flowerData[label].relValue += labelDistr[label] / indices.length;

            }
        }
        entries.push(e);
      }
      return entries;
  }

  function fetchCentroids () {
      const count = numSubClusters[0];
      if (!(displayedCluster in $clusterDefinition)) {
        return;
      }
      fetch('http://127.0.0.1:5000/cluster', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          fids: $clusterDefinition[displayedCluster].assigned,
          num_clusters: count
        }),
      })
      .then((response) => response.json())
      .then((data) => {
        console.log('subClusters:', data);
        $SelectedItems = Object.fromEntries(Object.keys(data).map(l => [l, true]));
        sampleAggregated = data;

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

      $sampleDefinition = {};
      for (const fid of Object.keys(state.fixations)) {
          for (const label of Object.keys(state.labels)) {
            if (state.labels[label].assigned.includes(fid)) {
              $sampleDefinition[fid] = {color: state.labels[label].color, 
                                        label: label, 
                                        filename: state.fixations[fid].filename, 
                                        filenames: state.fixations[fid].filenames, 
                                        positions: state.fixations[fid].positions,
                                        distances: state.fixations[fid].distances,
                                        labelDistr: state.fixations[fid].labelDistr,
                                        fixation_index: state.fixations[fid].fix_idx,
                                        confidence: 0};
              selectedFixations[fid] = false;
            }
          }
      }

      $clusterDefinition = state.labels;

      for (const [label, group] of Object.entries(state.labels)) {
        if (label !== 'u' && label !== 's') {
          $clusterDefinition["t_" + label] = {name: group.name, assigned: [], color: group.color};
        }
      }


      $clusterDefinition['s'] = {name: 'selected', assigned: [],  color: '#000000'};
      classifierLabelSelected = Object.fromEntries(Object.keys(state.labels).map(l => [l, false]));

      displayedCluster = 's';

      console.log($sampleDefinition);
      console.log($clusterDefinition);

      fetchCentroids();
    });
	}

  function requestLoadClassifier(filename) {
		fetch('./loadClassifier/' + filename)
    .then((response) => response.json())
    .then((data) => {
        for (const l of data['labels']) {
          if (!(l in $clusterDefinition)) {
            $clusterDefinition[l] = {name: l, assigned: [],  color: data['colors'][l]};
            $clusterDefinition["t_" + l] = {name: l, assigned: [],  color: data['colors'][l]};
            classifierLabelSelected[l] = false;
          }
        }

        for (const fid of Object.keys($sampleDefinition)) {
          $sampleDefinition[fid].labelDistr = Object.fromEntries(Object.keys($clusterDefinition).map(l => [l, 0.0]));
        }

        console.log($clusterDefinition);
    });
	}
  function requestLoadTransform(filename) {
		fetch('./loadTransform/' + filename)
    .then((response) => response.json())
    .then((data) => {
        for (const fid of Object.keys(data.fixations)) {
          $sampleDefinition[fid].positions = data.fixations[fid].positions;
          $sampleDefinition[fid].distances = data.fixations[fid].distances;
        }
        console.log($sampleDefinition);
    });
	}


  function getTrainingLabels() {
    const discardedLabels = ['u', 'c', 's', 't'];

    return Object.keys($clusterDefinition)
          .filter(l => l.substring(0, 2) !== 't_')
          .filter(l => !discardedLabels.includes(l));
  }

  function requestClassifyUnlabeled () {
      awaitingClassify = true;

      fetch('http://127.0.0.1:5000/classifyFixations', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          'labels': $clusterDefinition,
          'test_fids': $clusterDefinition['u'].assigned
        }),
      })
      .then((response) => response.json())
      .then((data) => {
        awaitingClassify = false;
        let maxConfidence = 0;
        console.log(data);

        for (const [fid, d] of Object.entries(data)) {
          const prevLabel = $sampleDefinition[fid].label;

          $sampleDefinition[fid].labelDistr = d.labelDistr;
          $sampleDefinition[fid].samplePred = d.samplePred;
          $sampleDefinition[fid].confidence = d.entropy;
          $sampleDefinition[fid].label = "t_" + d.max_label;

          $clusterDefinition["t_" + d.max_label].assigned.push(fid);
          $clusterDefinition[prevLabel].assigned = $clusterDefinition[prevLabel].assigned.filter(x => x != fid)

          maxConfidence = Math.max(maxConfidence, $sampleDefinition[fid].confidence);
        }

        console.log($sampleDefinition);
        maxClassifierThreshold = maxConfidence;
        /*
        for (var num = 0; num < data.assigned.length; num++) {
          const idx = $clusterDefinition['u'].assigned[num];
          const label = data.assigned[num];

          var copy = JSON.parse(JSON.stringify($clusterDefinition));
          $clusterDefinition['u'].assigned = copy['u'].assigned.filter(i => i !== idx)
          $clusterDefinition[label].assigned.push(idx);

          $sampleDefinition[idx].label = label;
          $sampleDefinition[idx].confidence = data.confidence[num];
        }
        */
      })
      .catch((error) => {
        console.error('Error:', error);
        awaitingClassify = false;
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

        for (const [fid, pos] of Object.entries(data.pos)) {
          $sampleDefinition[fid].posx = data.pos[fid][0];
          $sampleDefinition[fid].posy = data.pos[fid][1];
        }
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

    const srcEntries = filterRanges(filterSelected(getThumbnailEntries(sampleAggregated), $SelectedItems), thresholdRange, sizeRange);
    srcEntries.forEach(e => {selectedInd.push(...sampleAggregated[e.idx].assigned)});

    for (const idx of selectedInd) {
      const prevLabel = $sampleDefinition[idx].label;
      $sampleDefinition[idx].label = dstLabel;
      $sampleDefinition[idx].color = $clusterDefinition[dstLabel].color;
      if (srcLabel !== 'c') {
          $sampleDefinition[idx].labelDistr = peakedDistr(dstLabel);
      }
      $clusterDefinition[prevLabel].assigned = $clusterDefinition[prevLabel].assigned.filter(x => x != idx)
    }

    $clusterDefinition[srcLabel].assigned = srcAssigned.filter(x => !selectedInd.includes(x));
    $clusterDefinition[dstLabel].assigned = Array.from(new Set([...dstAssigned, ...selectedInd]));
  }

  function invertSelection(selection) {
    return selection.map(e => !e);
  }

  function peakedDistr(label) {
    let labelDistr = Object.fromEntries(Object.keys($clusterDefinition).map(l => [l, 0.0]));
    delete labelDistr['s'];
    labelDistr[label] = 1.0;
    return labelDistr
  }

  function requestRecordings(size) {
      awaitingFetchedSamples = true;

      fetch('http://127.0.0.1:5000/recordings/'+size, {})
      .then((response) => response.json())
      .then((data) => {
        for (const fid of Object.keys(data.fixations)) {
          $sampleDefinition[fid] = {color: $clusterDefinition['u'].color, 
                                    label: 'u', 
                                    filename: data.fixations[fid].filename, 
                                    positions: data.fixations[fid].positions,
                                    distances: data.fixations[fid].distances,
                                    filenames: data.fixations[fid].filenames, 
                                    distRanks: data.fixations[fid].distRanks, 
                                    labelDistr: peakedDistr('u'),
                                    fixation_index: data.fixations[fid].fix_idx,
                                    confidence: 0};
          $clusterDefinition['u'].assigned.push(fid);
          selectedFixations[fid] = false;
        }
        console.log($sampleDefinition);
        awaitingFetchedSamples = false;
      })
      .catch((error) => {
        awaitingFetchedSamples = false;
        console.error('Error:', error);
      });
	}

  function requestTrainClassifier() {
      awaitingTraining = true;
      let train_fids = [];
      const trainingLabels = getTrainingLabels();
      console.log(trainingLabels);

      for (const [label, group] of Object.entries($clusterDefinition)) {
          if (label !== 's' && label !== 'u') {
            train_fids.push(...group.assigned);
          }
      }

      fetch('http://127.0.0.1:5000/trainClassifier', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          'labels': Object.fromEntries(trainingLabels.map(label => [label, $clusterDefinition[label]])),
          'train_fids': train_fids
        }),
      })
      .then((response) => response.json())
      .then((data) => {
        awaitingTraining = false;
      })
      .catch((error) => {
        awaitingTraining = false;
        console.error('Error:', error);
      });
	}

  function requestFitTransform() {
      awaitingTransform = true;
      fetch('http://127.0.0.1:5000/fitTransform', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          umap: {min_dist: minDistance[0], n_neighbors: numNeighbors[0], n_epochs: numEpochs[0]}
        }),
      })
      .then((response) => response.json())
      .then((data) => {
        for (const fid of Object.keys(data.fixations)) {
          $sampleDefinition[fid].positions = data.fixations[fid].positions;
          $sampleDefinition[fid].distances = data.fixations[fid].distances;
          $sampleDefinition[fid].distRanks = data.fixations[fid].distRanks;
        }
        awaitingTransform = false;
      })
      .catch((error) => {
        awaitingTransform = false;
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

  function deleteCluster() {
    if ($clusterDefinition[displayedCluster].assigned.length == 0) {
      return;
    }

    for (const idx of $clusterDefinition[displayedCluster].assigned) {
      $sampleDefinition[idx].label = 'u';
    }

    if (!('u' in $clusterDefinition)) {
      $clusterDefinition['u'] = {name: 'unassigned', assigned: [], color: '#aaaaaa'};
    }

    $clusterDefinition['u'].assigned = $clusterDefinition['u'].assigned.concat($clusterDefinition[displayedCluster].assigned)
    delete $clusterDefinition[displayedCluster];
    displayedCluster = 'u';

    delete classifierLabelSelected[displayedCluster];

    fetchCentroids();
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
  <Navbar displayedCluster={displayedCluster} awaitingClassify={awaitingClassify} awaitingTraining={awaitingTraining} awaitingFetchedSamples={awaitingFetchedSamples} awaitingPromise={awaitingPromise} awaitingTransform={awaitingTransform}
    on:requestEmbedding={requestEmbedding} 
    on:pullState={(e) => fetchState(e.detail.state)} 
    on:rename={() => modalInput = {modal: "rename", cluster: displayedCluster}} 
    on:delete={() => modalInput = {modal: "delete", cluster: displayedCluster}} 
    on:requestRecordings={(e) => requestRecordings(e.detail.size)}
    on:requestClassifyUnlabeled={requestClassifyUnlabeled}
    on:sendCurrentState={sendCurrentState}
    on:requestFitTransform={requestFitTransform}
    on:requestTrainClassifier={requestTrainClassifier}
    on:loadTransform={(e) => requestLoadTransform(e.detail.transform)}
    on:loadClassifier={(e) => requestLoadClassifier(e.detail.classifier)}
    />
</Row>

<Row class="g-0">
    <Col class="g-0" xs="3">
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
                    <DropdownItem header>Approved</DropdownItem>
                    {#each Object.entries($clusterDefinition) as [label, n]  (label)}
                      {#if label.substring(0, 2) !== "t_"}
                      <DropdownItem style="border-width: 0;" class="d-flex justify-content-between align-items-center" on:click={(e) => {displayedCluster = label; fetchCentroids();}}>
                          <Badge rounded pill color="primary" style="background-color: {$clusterDefinition[label].color}!important;">{n.assigned.length}</Badge>
                          {n.name}
                      </DropdownItem>
                      {/if}
                    {/each}
                    <DropdownItem header>Unapproved</DropdownItem>
                    {#each Object.entries($clusterDefinition) as [label, n]  (label)}
                      {#if label.substring(0, 2) === "t_"}
                      <DropdownItem style="border-width: 0;" class="d-flex justify-content-between align-items-center" on:click={(e) => {displayedCluster = label; fetchCentroids();}}>
                          <Badge rounded pill color="primary" style="background-color: {$clusterDefinition[label].color}!important;">{n.assigned.length}</Badge>
                          {n.name}
                      </DropdownItem>
                      {/if}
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
                        {Object.keys(sampleAggregated).length} 
                      </Badge>
                      subgroups
                    </DropdownToggle>
                    <DropdownMenu>
                      <DropdownItem header>Number of subgroups</DropdownItem>
                      <DropdownItem>
                      <RangeSlider  pips values={numSubClusters} on:stop={(e) => { numSubClusters = e.detail.values; fetchCentroids();}} min={1} max={Math.min(25, $clusterDefinition[displayedCluster].assigned.length)} range={false} first={"label"} last={"label"} float={true} rest={false}
                      />
                      </DropdownItem>
                    </DropdownMenu>
                  </ButtonDropdown>
                  </Col>

                  <Col xs="auto">
                  <ButtonDropdown size="sm">
                    <DropdownToggle color="secondary" caret outline>
                      <Badge rounded pill color="secondary">
                        {Object.keys(filterRanges(getThumbnailEntries(sampleAggregated), thresholdRange, sizeRange)).length} of {Object.keys(sampleAggregated).length} 
                      </Badge>
                      filtered
                      </DropdownToggle>
                    <DropdownMenu>
                      <DropdownItem header>Sample Count</DropdownItem>
                      <DropdownItem>
                          <RangeSlider 
                            pips bind:values={sizeRange} min={sizeLimits[0]} max={sizeLimits[1]} range={true} float={true} rest={false} first={"label"} last={"label"}
                          />
                      </DropdownItem>
                      <DropdownItem header>Uncertainty Threshold</DropdownItem>
                      <DropdownItem>
                        <RangeSlider on:stop={(e) => {thresholdRange = e.detail.values}} pips values={[0, 1.0]} step={0.01} min={0} max={maxClassifierThreshold} range={true} rest={false} float={true} first={"label"} last={"label"}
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
                        {filterRanges(filterSelected(getThumbnailEntries(sampleAggregated), $SelectedItems), thresholdRange, sizeRange).length}
                      </Badge>
                      selected to
                    </DropdownToggle>
                    <DropdownMenu>
                      {#each Object.entries($clusterDefinition) as [label, n]  (label)}
                          {#if label !== displayedCluster}
                            {#if label !== "s" && label.substring(0, 2) !== "t_"}
                              <DropdownItem on:click={() => {addClusterTo(displayedCluster, label); fetchCentroids();} }>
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
                      New subgroup
                      </DropdownItem>
                    </DropdownMenu>
                  </ButtonDropdown>
                  </Col>
                </Row>
              </CardSubtitle>
            </CardHeader>
            {/if}
            <CardBody>
              <!--
              <ThumbnailList on:selected={(e) => {$clusterDefinition['s'].assigned = sampleAggregated[e.detail.idx].assigned; displayedCluster = 's'; fetchCentroids(); }} on:selectedChanged={() => {$SelectedItems = invertSelection($SelectedItems);}} displayed={filterRanges(getThumbnailEntries(sampleAggregated), thresholdRange, sizeRange)}/>
              -->
              <FlowerList on:selected={(e) => {$clusterDefinition['s'].assigned = sampleAggregated[e.detail.idx].assigned; displayedCluster = 's'; fetchCentroids(); }} on:selectedChanged={() => {$SelectedItems = invertSelection($SelectedItems);}} displayed={filterRanges(getThumbnailEntries(sampleAggregated), thresholdRange, sizeRange)}/>
            </CardBody>
          </Card>
        </Row>
    </Col>

    <Col xs="9" class="justify-content-center">
      <Row class="g-0">
        <Card>
            <CardHeader>
              <CardTitle>Landscape of <u>{Object.keys($sampleDefinition).length}</u> fixations

              <Button color={"light"} id="controlledBtnvj" size="sm">
                <Icon name="images" />
              </Button>
                <Popover
                  bind:isOpen={isOpenVisualParam}
                  placement="right"
                  target="controlledBtnvj"
                  title="Visual Parameters"
                >
                <ListGroup style="width: 250px; padding: 0;">
                  <ListGroupItem>
                      <p class="fs-8 text-muted">Scatter canvas opacity</p>
                      <RangeSlider 
                        bind:values={scatterCanvasOpacity} 
                        min={0}
                        max={1}
                        range={false}
                        float={true}
                        step={.1}
                        pipstep={10}
                        all={"label"}
                        pips 
                      />
                  </ListGroupItem>
                  <ListGroupItem>
                      <p class="fs-8 text-muted">Heatmap opacity</p>
                      <RangeSlider 
                        bind:values={heatmapOpacity} 
                        min={0}
                        max={1}
                        range={false}
                        float={true}
                        step={.1}
                        pipstep={10}
                        all={"label"}
                        pips 
                      />
                  </ListGroupItem>
                  <ListGroupItem>
                      <p class="fs-8 text-muted">Overlap canvas opacity</p>
                      <RangeSlider 
                        bind:values={overlapOpacity} 
                        min={0}
                        max={1}
                        range={false}
                        float={true}
                        step={.1}
                        pipstep={10}
                        all={"label"}
                        pips 
                      />
                  </ListGroupItem>
                </ListGroup>
              </Popover>

              
              <!--
              <Button color={"light"} id="controlledBtn9j" size="sm">
                <Icon name="gear-fill" />
              </Button>
                <Popover
                  bind:isOpen9={isOpenUMAP}
                  placement="right"
                  target="controlledBtn9j"
                  title="Parametric UMAP Parameters"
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
                  <ListGroupItem>
                      <p class="fs-8 text-muted">Number of Epochs</p>
                      <RangeSlider 
                        bind:values={numEpochs} 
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
                </ListGroup>
              </Popover>
              -->

              <Button color={"light"} id="controlledBtn2j" size="sm">
                <Icon name="image-fill" />
              </Button>
                <Popover
                  bind:isOpen9={isOpen9}
                  placement="right"
                  target="controlledBtn2j"
                  title="Thumbnail Crop Size"
                >
                  <FormGroup>
                    {#each availableThumbnailSizes as size}
                      <Input
                        id="{size}"
                        type="radio"
                        bind:group={$thumbnailSize}
                        value="{size}"
                        label="{size}"
                      />
                    {/each}
                </FormGroup>
              </Popover>

              <Button color={"light"} id="controlledBtn12j" size="sm">
                <Icon name="diagram-3-fill" />
              </Button>

              <Popover
                  bind:isOpen12={isOpenUncertain}
                  placement="right"
                  target="controlledBtn12j"
                  title="Uncertainty Options">
                  <FormGroup>
                      <Label for="r1">General</Label>
                      <Input id="c1" type="checkbox" label="Global brush enable" bind:checked={globalBrushEnabled} />
                      <Input id="c2" type="checkbox" label="Show fixations only" bind:checked={fixationsOnlyEnabled} />
                  </FormGroup>
                  <FormGroup>
                      <Label for="r1">Density Encoding</Label>
                      <Input
                        id="r3"
                        type="radio"
                        bind:group={densityEncoding}
                        value="standard"
                        label="Standard"
                      />
                      <Input
                        id="r1"
                        type="radio"
                        bind:group={densityEncoding}
                        value="overlap"
                        label="Class Overlap"
                      />
                      <Input
                        id="r2"
                        type="radio"
                        bind:group={densityEncoding}
                        value="spread"
                        label="Sample Spread"
                      />
                  </FormGroup>
                  <FormGroup>
                      <Label for="r1">Color Scale</Label>
                      {#each DIVERGING_COLORSCALES as s}
                        <Input
                          id={s.name}
                          type="radio"
                          bind:group={colorScale}
                          value={s.scale}
                          label={s.name}
                        />
                      {/each}
                  </FormGroup>
              </Popover>
              </CardTitle>
              <CardSubtitle>
              </CardSubtitle>
            </CardHeader>
            <CardBody>
              <EmbeddingCanvas heatmapOpacity={heatmapOpacity} overlapOpacity={overlapOpacity} scatterOpacity={scatterCanvasOpacity} colorScale={colorScale} densityEncoding={densityEncoding} globalBrushEnabled={globalBrushEnabled} fixationsOnlyEnabled={fixationsOnlyEnabled} on:brushed={() => {displayedCluster = 's'; fetchCentroids();}} thumbnailEntries={filterRanges(filterSelected(getThumbnailEntries(sampleAggregated), $SelectedItems), thresholdRange, sizeRange)}/>
            </CardBody>
        </Card>
      </Row>
      <!--
      <Row class="g-0">
      <Card>
          <CardHeader>
            <CardTitle>
              Classifier predictions
              on 
              <Badge rounded pill color="primary">
                {$clusterDefinition['c'].assigned.length}
              </Badge>
              fixations
              <Button color={"light"} id="controlledBtn21j" size="sm">
                <Icon name="gear-fill" />
              </Button>
                <Popover
                  bind:isOpen={isOpen91}
                  placement="right"
                  target="controlledBtn21j"
                  title="Uncertainty Threshold"
                >
                <RangeSlider 
                  bind:values={classifierThreshold} 
                  min={0}
                  max={maxClassifierThreshold}
                  range={false}
                  float={true}
                  step={.1}
                  pipstep={25}
                  all={"label"}
                  pips 
                />
              </Popover>
              <Button color={"light"} id="controlledBtn7j" size="sm">
                <Icon name="image-fill" />
              </Button>
                <Popover
                  bind:isOpen={isOpen97}
                  placement="right"
                  target="controlledBtn7j"
                  title="Filter by Label"
                >
                  <FormGroup>
                    {#each Object.keys(classifierLabelSelected) as label}
                      <Input
                        id="{label}"
                        type="checkbox"
                        bind:checked={classifierLabelSelected[label]}
                        label="{label} ({countMaxLabels($clusterDefinition['c'].assigned, label)})"
                      />
                    {/each}
                </FormGroup>
              </Popover>
            </CardTitle>
          </CardHeader>
          <CardBody>
            <Row class="g-0" style="height: 120px;">
              <Col xs="2">
                <Card>
                  <CardHeader>
                    <CardSubtitle>
                    Fixations with threshold <b>&lt;=</b> 
                    <Badge rounded pill color="primary">
                      {classifierThreshold}
                    </Badge>
                    </CardSubtitle>
                  </CardHeader>
                  <CardBody>
                    <ButtonGroup size="sm">
                      <Button outline color="success">Accept selected</Button>
                      <Button outline color="danger">Reject selected</Button>
                    </ButtonGroup>
                  </CardBody>
                </Card>
              </Col>
              <Col xs="10">
                <FlowerIconList fids={
                  $clusterDefinition['c'].assigned
                  .filter(fid => $sampleDefinition[fid].confidence < classifierThreshold)
                  .filter(fid => selectedMasked(classifierLabelSelected).includes(maxClassLabel(fid)))
                } size={75}/>
              </Col>
            </Row>
            <Row class="g-0" style="height: 120px;">
              <Col xs="2">
                <Card>
                  <CardHeader>
                    <CardSubtitle>
                    Fixations with threshold <b>&gt;</b>
                    <Badge rounded pill color="primary">
                      {classifierThreshold}
                    </Badge>
                    </CardSubtitle>
                  </CardHeader>
                  <CardBody>
                    <ButtonGroup size="sm">
                      <Button outline color="success">Accept selected</Button>
                     <Button outline color="danger">Reject selected</Button>
                    </ButtonGroup>
                  </CardBody>
                </Card>
              </Col>
              <Col xs="10">
                <FlowerIconList fids={
                  $clusterDefinition['c'].assigned
                  .filter(fid => $sampleDefinition[fid].confidence >= classifierThreshold)
                  .filter(fid => selectedMasked(classifierLabelSelected).includes(maxClassLabel(fid)))
              } size={75}/>
              </Col>
            </Row>
          </CardBody>
          </Card>
      </Row>
      -->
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
      console.log(out.data.color);
      $clusterDefinition[out.data.name] = {name: out.data.name, assigned: [], color: out.data.color};
      $clusterDefinition["t_" + out.data.name] = {name: out.data.name, assigned: [], color: out.data.color};

      classifierLabelSelected[out.data.name] = false;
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
	:global(#small) { 
		font-size: 0.75em;
	}
	:global(#large) { 
		font-size: 1.5em;
	}
	:global(#large .rangeFloat) { 
		font-size: 2em;
	}
	:global(#large .pip) { 
		font-size: 1.5em;
	}
	
	:global(#other) { 
		height: 16px;
	}
	:global(#other .rangeBar) {
		height: 20px;
		top: -2px;
	}
	:global(#other .rangeHandle) {
		opacity: 0;
	}
</style>
