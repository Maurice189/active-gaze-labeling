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
  Input,
  FormGroup,
  Accordion,
  AccordionItem,
  Progress,
  Spinner,
  InputGroup,
  Container,
  Card, CardBody, CardTitle, CardHeader, CardSubtitle, ListGroup, ListGroupItem, ButtonDropdown, Badge, TabContent, TabPane
} from 'sveltestrap';

  import Chart from 'chart.js/auto';
  import RangeSlider from "svelte-range-slider-pips";
  import ColorPicker from 'svelte-awesome-color-picker';
  import {clusterDefinition, SelectedItems, thumbnailSize, sampleDefinition} from './stores.js';
  import ThumbnailList from "./ThumbnailList.svelte";
  import Navbar from './Navbar.svelte'
  import EmbeddingView from './EmbeddingView.svelte'
  import Modals from './Modals.svelte'
  import CdfSlider from './CdfSlider.svelte'
  import * as d3 from 'd3';

  const DIVERGING_COLORSCALES = {
    'BrBg': d3.interpolateBrBG,
    'PRGn': d3.interpolatePRGn,
    'PiYG': d3.interpolatePiYG,
    'PuOr': d3.interpolatePuOr,
    'RdBu': d3.interpolateRdBu,
    'RdGy': d3.interpolateRdGy,
    'RdYlBu': d3.interpolateRdYlBu,
    'RdYlGn': d3.interpolateRdYlGn,
    'Spectral': d3.interpolateSpectral,
    'BuGn': d3.interpolateBuGn,
    'BuPu': d3.interpolateBuPu,
    'GnBu': d3.interpolateGnBu,
    'OrRd': d3.interpolateOrRd,
    'PuBuGn': d3.interpolatePuBuGn,
    'PuBu': d3.interpolatePuBu,
    'PuRd': d3.interpolatePuRd,
    'RdPu': d3.interpolateRdPu,
    'YlGnBu': d3.interpolateYlGnBu,
    'YlGn': d3.interpolateYlGn,
    'YlOrBr': d3.interpolateYlOrBr,
    'YlOrRd': d3.interpolateYlOrRd,
    'Cividis': d3.interpolateCividis,
    'Viridis': d3.interpolateViridis,
    'Inferno': d3.interpolateInferno,
    'Magma': d3.interpolateMagma,
    'Plasma': d3.interpolatePlasma,
    'Warm': d3.interpolateWarm,
    'Cool': d3.interpolateCool
  };

  const sum_fn = (a, b) => a + b;
  const mean_fn = (arr) => arr.reduce(sum_fn, 0) / arr.length;

  let numEpochs = [4];
  let lenseMode = "outgoing";

  let trainPerfData;
  let trainPerfChart;
  let trainPerfContext;

  let evalData = [{label_acc: {}, total_acc: 0}];
  let evalChart;
  let evalContext;

  let confidenceChart;
  let confidenceContext;

  let labelChart;
  let labelContext;

  let fullBrushEnable;
  let slideshowEnabled = false;
  let chunkSize = 100;
  let selectedFid;
  let displayedCluster = "s";
  let thresholdRange = [0, 1];
  let scatterCanvasOpacity = [1.0];
  let overlapOpacity = [1.0];
  let heatmapOpacity = [1.0];
  let lineMapOpacity = [1.0];
  let awaitingPromise = false;
  let awaitingTransform = false;
  let awaitingTraining = false;
  let awaitingClassify = false;
  let awaitingServerCompute = false;
  let awaitingFetchedSamples = false;
  let modalInput = {modal: "none", cluster: "s"};
  let numNeighbors = [15];
  let minDistance = [0.1];
  let sampleAggregated = {};
  let colorPickerOpened = false;
  let invertedSelected = false;
  let colorScale_name = "Spectral";
  let count_loaded = 0;
  let count_total = 0;
  let availableThumbnailSizes;
  let selectedFixations = {};
  let classifierLabelSelected = {};
  let overlapIntensity = 10;
  let lineWidth = 1;
  let lineOpacity = 0.1;
  let transformParams;

  let densityMapIntensity = 10;
  let densityMapKernelSize = 41;

  let maxUncertaintyVal = 0;

  $: invertedSelected, function () {
      $SelectedItems = invertSelection($SelectedItems);
  }

  $: {
    for (const sample of Object.values($sampleDefinition)) {
      const within_range = sample.confidence >= thresholdRange[0] && sample.confidence <= thresholdRange[1];
      sample.brushable = within_range && !sample.committed;
    }
  }

  onMount(() => {
    /*
      fetch('http://127.0.0.1:5000/state/reset')
      .then((response) => response.json())
      .then((data) => {
        console.log(data['msg']);
        count_total = data['total_fixation_count'];
      })
      .catch((error) => {
        console.error('Error:', error);
      });*/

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

  function filterSelected(entries, selected) {
    for (let idx = 0; idx < entries.length; idx++) {
      entries[idx].displayed = selected[entries[idx].idx];
    }
    return entries.filter(e => e.displayed);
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
            if (group.trainable) {
                e.flowerData[label] = {color: group.color, relValue: 0};
            }
        }
        for (const fid of indices) {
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
          labels: $clusterDefinition,
          num_clusters: 1
        }),
      })
      .then((response) => response.json())
      .then((data) => {
        $SelectedItems = Object.fromEntries(Object.keys(data).map(l => [l, true]));
        sampleAggregated = data;
      })
      .catch((error) => {
        console.error('Error:', error);
      });
  }


  function fetchState(filename) {
    awaitingServerCompute = true;

		fetch('./state/pull/' + filename)
    .then((response) => response.json())
    .then((state) => {
      $sampleDefinition = {};

      for (const fid of Object.keys(state.fixations)) {
          for (const label of Object.keys(state.labels)) {
            if (state.labels[label].assigned.includes(fid)) {
              $sampleDefinition[fid] = {color: state.labels[label].color, 
                                        label: label, 
                                        brushable: true,
                                        committed: false,
                                        train_weight: 1,
                                        filenames: state.fixations[fid].filenames, 
                                        positions: state.fixations[fid].positions,
                                        positions_1d: state.fixations[fid].positions_1d,
                                        distances: state.fixations[fid].distances,
                                        labelDistr: state.fixations[fid].labelDistr,
                                        fixation_index: state.fixations[fid].fix_idx,
                                        confidence: 0};
              selectedFixations[fid] = false;
              transformParams = {min_dist: state.transform_param.min_dist, n_neighbors: state.transform_param.n_neighbors};
              count_loaded = state.count_loaded;
            }
          }
      }

      $clusterDefinition = state.labels;

      for (const [label, group] of Object.entries(state.labels)) {
        if (group.trainable) {
          $clusterDefinition["t_" + label] = {name: group.name, assigned: [], color: group.color, trainable: false};
        }
      }

      $clusterDefinition['s'] = {name: 'selected', assigned: [],  color: '#000000', trainable: false};
      classifierLabelSelected = Object.fromEntries(Object.keys(state.labels).map(l => [l, false]));

      evalData = [{label_acc: {}, total_acc: 0},...state.eval];
      //trainPerfData = {'train': state['train'], 'val': state['val']};
      displayedCluster = 's';

      fetchCentroids();
      awaitingServerCompute = false;
    });
	}

  function requestLoadClassifier(filename) {
    console.log('LOAD CLASSIFIER');
		fetch('./loadClassifier/' + filename)
    .then((response) => response.json())
    .then((data) => {
        for (const l of data['labels']) {
          if (!(l in $clusterDefinition)) {
            $clusterDefinition[l] = {name: l, assigned: [],  color: data['colors'][l], trainable: true};
            $clusterDefinition["t_" + l] = {name: l, assigned: [],  color: data['colors'][l], trainable: false};
            classifierLabelSelected[l] = false;
          }
        }

        for (const fid of Object.keys($sampleDefinition)) {
          $sampleDefinition[fid].labelDistr = Object.fromEntries(Object.keys($clusterDefinition).map(l => [l, 0.0]));
        }

        evalData = [{label_acc: {}, total_acc: 0},...data['eval']];
        trainPerfData = {'train': data['train'], 'val': data['val']};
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
        transformParams = {min_dist: data.transform_param.min_dist, n_neighbors: data.transform_param.n_neighbors};
        /*
        console.log($sampleDefinition);
        console.log(data);
        */
    });
	}

  function getTrainingLabels() {
    return Object.keys($clusterDefinition).filter(l => $clusterDefinition[l].trainable);
  }

  function requestClassifyUnlabeled () {
      awaitingClassify = true;

      for(const l of Object.keys($clusterDefinition)) {
        if (l.substring(0, 2) === "t_") {
          addClusterTo(l, 'u');
        }
      }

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
        let maxConfidence = maxUncertaintyVal;
        //console.log(data);

        for (const [fid, d] of Object.entries(data)) {
          const prevLabel = $sampleDefinition[fid].label;

          $sampleDefinition[fid].labelDistr = d.labelDistr;
          $sampleDefinition[fid].samplePred = d.samplePred;
          $sampleDefinition[fid].confidence = d.entropy;
          $sampleDefinition[fid].label = "t_" + d.label;

          $clusterDefinition["t_" + d.label].assigned.push(fid);
          $clusterDefinition[prevLabel].assigned = $clusterDefinition[prevLabel].assigned.filter(x => x != fid)

          maxConfidence = Math.max(maxConfidence, $sampleDefinition[fid].confidence);
        }

        maxUncertaintyVal = maxConfidence;

        //console.log($sampleDefinition);
      })
      .catch((error) => {
        console.error('Error:', error);
        awaitingClassify = false;
      });
  }

  function getTrainingWeight(srcLabel, dstLabel) {
    return srcLabel.substring(0, 2) === "t_" && dstLabel !== srcLabel.substring(2) ? 2 : 1;
  }

  function addFixationTo(fid, newLabel) {
    const oldLabel = $sampleDefinition[fid].label;

    $sampleDefinition[fid].train_weight = getTrainingWeight(oldLabel, newLabel);
    $sampleDefinition[fid].label = newLabel;

    if (oldLabel !== 'c') {
        $sampleDefinition[fid].labelDistr = peakedDistr(newLabel);
    }
    $sampleDefinition[fid].confidence = 0;
    $clusterDefinition[oldLabel].assigned = $clusterDefinition[oldLabel].assigned.filter(x => x != fid);
    $clusterDefinition[newLabel].assigned.push(fid)
  }

  function addClusterTo(srcLabel, dstLabel) {
    const srcAssigned = $clusterDefinition[srcLabel].assigned;
    const dstAssigned = $clusterDefinition[dstLabel].assigned;

    var selectedInd = [];
    const srcEntries = filterSelected(getThumbnailEntries(sampleAggregated), $SelectedItems);
    srcEntries.forEach(e => {selectedInd.push(...sampleAggregated[e.idx].assigned)});

    for (const idx of selectedInd) {
      const prevLabel = $sampleDefinition[idx].label;
      $sampleDefinition[idx].label = dstLabel;
      $sampleDefinition[idx].color = $clusterDefinition[dstLabel].color;
      //$sampleDefinition[idx].confidence = 0;
      $sampleDefinition[idx].train_weight = getTrainingWeight(prevLabel, dstLabel);

      if (srcLabel !== 'c') {
          $sampleDefinition[idx].labelDistr = peakedDistr(dstLabel);
      }
      $clusterDefinition[prevLabel].assigned = $clusterDefinition[prevLabel].assigned.filter(x => x != idx)
    }

    $clusterDefinition[srcLabel].assigned = srcAssigned.filter(x => !selectedInd.includes(x));
    $clusterDefinition[dstLabel].assigned = Array.from(new Set([...dstAssigned, ...selectedInd]));
  }

  function invertSelection(selection) {
    return Object.fromEntries(Object.keys(selection).map(fid => [fid, !selection[fid]]));
  }

  function peakedDistr(label) {
    let labelDistr = Object.fromEntries(Object.keys($clusterDefinition).map(l => [l, 0.0]));
    delete labelDistr['s'];
    labelDistr[label] = 1.0;
    return labelDistr
  }
  
  $: {
    if (labelContext != undefined) {
      updateLabelStats($clusterDefinition);
    }
  }

  $: {
    if (trainPerfData != undefined) {
      if (trainPerfContext != undefined) {
          updateTrainStats(trainPerfData);
      }
      if (confidenceContext != undefined) {
          updateConfidenceChart($sampleDefinition);
      }
    }
  }

  $: if (evalData != undefined && evalContext != undefined) {
      updateEvalStats(evalData);
  }

  function updateConfidenceChart(fix) {
    const labels = getTrainingLabels();

      let barData = {
        labels: labels,
        datasets: [
          {
            label: 'Average uncertainty',
            data: labels.map(l => mean_fn($clusterDefinition["t_" + l].assigned.map(fid => fix[fid].confidence))),
          }
        ]
      };

      if (confidenceChart)
        confidenceChart.destroy();

      confidenceChart = new Chart(confidenceContext,
      {
        type: 'bar',
        data: barData,
        options: {
            responsive: true,
        }
      }
    );
  }

  function updateEvalStats(stats) {
      const numEpochs = stats.length;
      console.log(stats);

      let lineData = {
        labels: [...Array(numEpochs).keys()].map(n => (n+1)+". Iteration"),
        datasets: getTrainingLabels().map(l => (
          {
            label: $clusterDefinition[l].name,
            data: stats.map(di => di.label_acc[l] !== undefined ? di.label_acc[l] : 0),
            backgroundColor: $clusterDefinition[l].color,
          })
        )
      };

      if (evalChart)
        evalChart.destroy();

      evalChart = new Chart(evalContext,
      {
        type: 'line',
        data: lineData,
        options: {
            responsive: true,
        }
      }
    );
  }

  function updateTrainStats(stats) {
      const numEpochs = stats['train']['loss'].length;

      let lineData = {
        labels: [...Array(numEpochs).keys()].map(n => (n+1)+". Epoch"),
        datasets: [
          {
            label: 'Training accuracy',
            data: stats['train']['acc'],
            backgroundColor: '#f1a340',
          },
          {
            label: 'Validation accuracy',
            data: stats['val']['acc'],
            backgroundColor: '#998ec3',
          },
        ]
      };

      if (trainPerfChart)
        trainPerfChart.destroy();

      trainPerfChart = new Chart(trainPerfContext,
      {
        type: 'line',
        data: lineData,
        options: {
            responsive: true,
        }
      }
    );
  }

  function updateLabelStats(clusterDef) {
      let labels = getTrainingLabels();
      let pending = [...labels.map(l => clusterDef["t_" + l].assigned.length)];
      let labeled = [...labels.map(l => clusterDef[l].assigned.length)];

      pending.push(0);
      labeled.push(clusterDef['u'].assigned.length);
      labels.push('unassigned');

      let barData = {
        labels: labels,
        datasets: [
          {
            label: 'Pending approval',
            data: pending,
            backgroundColor: '#e0ecf4',
          },
          {
            label: 'Labeled',
            data: labeled,
            backgroundColor: '#8856a7',
          },
        ]
      };

      if (labelChart)
        labelChart.destroy();

      labelChart = new Chart(labelContext,
      {
        type: 'bar',
        data: barData,
        options: {
            responsive: true,
            scales: {
              x: {
                stacked: true,
              },
              y: {
                stacked: true
              }
            }
          }
        }
    );
  }

  function resetTrainingWeights() {
      for (const fix of Object.values($sampleDefinition)) {
        fix.train_weight = fix.committed ? 0.5 : 1.0;
      }
  }

  function requestRecordings(size) {
      awaitingFetchedSamples = true;

      fetch('http://127.0.0.1:5000/recordings/'+size, {})
      .then((response) => response.json())
      .then((data) => {

        const trainingLabels = getTrainingLabels();

        for (const fix of Object.values($sampleDefinition)) {
          fix.committed = trainingLabels.includes(fix.label) || fix.label === 'd';
          fix.confidence = 0;
        }

        resetTrainingWeights();

        for (const fid of Object.keys(data.fixations)) {
          $sampleDefinition[fid] = {color: $clusterDefinition['u'].color, 
                                    label: 'u', 
                                    brushable: true,
                                    committed: false,
                                    train_weight: 1,
                                    positions: data.fixations[fid].positions,
                                    positions_1d: data.fixations[fid].positions_1d,
                                    distances: data.fixations[fid].distances,
                                    filenames: data.fixations[fid].filenames, 
                                    labelDistr: peakedDistr('u'),
                                    fixation_index: data.fixations[fid].fix_idx,
                                    confidence: 0.0};
          $clusterDefinition['u'].assigned.push(fid);
          selectedFixations[fid] = false;
        }

        count_loaded = data.count_loaded;
        count_total = data.count_total;

        //console.log($sampleDefinition);
        awaitingFetchedSamples = false;
      })
      .catch((error) => {
        awaitingFetchedSamples = false;
        console.error('Error:', error);
      });
	}

  function requestTrainClassifier(mode) {
      awaitingTraining = true;

      const trainingLabels = getTrainingLabels();
      let train_fids = [];

      for (const [label, group] of Object.entries($clusterDefinition)) {
          if (trainingLabels.includes(label)) {
            train_fids.push(...group.assigned);
          }
      }

      const fid_weights = Object.fromEntries(train_fids.map(fid => [fid, $sampleDefinition[fid].train_weight]));
      console.log(fid_weights);

      fetch('http://127.0.0.1:5000/trainClassifier', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          'labels': Object.fromEntries(trainingLabels.map(label => [label, $clusterDefinition[label]])),
          'mode': mode,
          'train_fids': train_fids,
          'fix_weights': fid_weights,
          'params': {'validation_split': 0.2, 'num_workers': 1, 'num_epochs': numEpochs[0]}
        }),
      })
      .then((response) => response.json())
      .then((data) => {
        awaitingTraining = false;
        trainPerfData = {'train': data['train'], 'val': data['val']};
        evalData = [{label_acc: {}, total_acc: 0},...data['eval']];
        resetTrainingWeights();
      })
      .catch((error) => {
        awaitingTraining = false;
        console.error('Error:', error);
      });
	}

  function requestFitTransform() {
      awaitingTransform = true;

      const trainingLabels = getTrainingLabels();
      const filteredFix = Object.entries($sampleDefinition).filter(([fid, fix]) => trainingLabels.includes(fix.label))

      fetch('http://127.0.0.1:5000/fitTransform', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          umap: {min_dist: minDistance[0], n_neighbors: numNeighbors[0]},
          labels: Object.fromEntries(filteredFix)
        }),
      })
      .then((response) => response.json())
      .then((data) => {
        for (const fid of Object.keys(data.fixations)) {
          $sampleDefinition[fid].positions = data.fixations[fid].positions;
          $sampleDefinition[fid].positions_1d = data.fixations[fid].positions_1d;
          $sampleDefinition[fid].distances = data.fixations[fid].distances;
        }

        transformParams = {min_dist: minDistance[0], n_neighbors: numNeighbors[0]};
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
      $clusterDefinition['u'] = {name: 'unassigned', assigned: [], color: '#888888', trainable: false};
    }

    $clusterDefinition['u'].assigned = $clusterDefinition['u'].assigned.concat($clusterDefinition[displayedCluster].assigned)
    delete $clusterDefinition[displayedCluster];
    displayedCluster = 'u';

    delete classifierLabelSelected[displayedCluster];

    fetchCentroids();
  }


  function approveAll() {
    if (displayedCluster.substring(0, 2) !== "t_") {
      console.error("Can only approve fixations that are assigned to temporarily labels!")
      return;
    }

    const targetLabel = displayedCluster.substring(2);

    addClusterTo(displayedCluster, targetLabel);
    fetchCentroids();
  }

  $: labeledFixationCount = getTrainingLabels().map(label => $clusterDefinition[label].assigned.length).reduce(sum_fn, 0);

  function renameCluster(name) {
    $clusterDefinition[modalInput.cluster].name = name;
  }
</script>

<svelte:head>
  <link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/bootstrap@5.1.3/dist/css/bootstrap.min.css">
  <link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/bootstrap-icons@1.7.0/font/bootstrap-icons.css">
</svelte:head>

{#if awaitingServerCompute}
<div style="position: absolute; width: 100%; height: 100%; background-color: black; opacity: 0.75; z-index: 100;">
<div style="position: relative; top: 40%; margin: 0 auto; width: 20rem;">
  <Spinner style="position: relative; width: 5rem; height: 5rem; left: calc(10rem - 2.5rem);" color="light" type="grow" class="m-1" />
  <p style="color: #666; text-align: center; width: 100%; padding: 1em;">WAITING FOR SERVER RESPONSE ...</p>
</div>
</div>
{/if}

<Container fluid class="g-0">
<Row>
  <Navbar displayedCluster={displayedCluster} awaitingPromise={awaitingPromise}
    on:pullState={(e) => fetchState(e.detail.state)} 
    on:rename={() => modalInput = {modal: "rename", cluster: displayedCluster}} 
    on:delete={() => modalInput = {modal: "delete", cluster: displayedCluster}} 
    on:sendCurrentState={sendCurrentState}
    on:loadTransform={(e) => requestLoadTransform(e.detail.transform)}
    on:loadClassifier={(e) => requestLoadClassifier(e.detail.classifier)}
    />
</Row>

<Row class="g-0">
    <Col class="g-0" xs="2" style="height: 90vh; overflow: scroll;">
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
                      {#if displayedCluster.substring(0, 2) === "t_"}
                        <Icon name="clock" />
                      {:else}
                        {#if displayedCluster !== "s"}
                        <Icon name="check-circle" />
                        {/if}
                      {/if}
                  </DropdownToggle>
                  <DropdownMenu end>
                    <DropdownItem header>
                      <Icon name="check-circle" /> Approved
                    </DropdownItem>
                    {#each Object.entries($clusterDefinition) as [label, n]  (label)}
                      {#if label.substring(0, 2) !== "t_"}
                      <DropdownItem style="border-width: 0;" class="d-flex justify-content-between align-items-center" on:click={(e) => {displayedCluster = label; fetchCentroids();}}>
                          <Badge rounded pill color="primary" style="background-color: {$clusterDefinition[label].color}!important;">{n.assigned.length}</Badge>
                          {n.name}
                      </DropdownItem>
                      {/if}
                    {/each}
                    <DropdownItem header>
                      <Icon name="clock" />
                      Unapproved
                    </DropdownItem>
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
                      Move
                      <Badge rounded pill color="secondary">
                        {filterSelected(getThumbnailEntries(sampleAggregated), $SelectedItems).length}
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
                      New label
                      </DropdownItem>
                    </DropdownMenu>
                  </ButtonDropdown>
                  <Button size="sm" outline on:click={() => {$SelectedItems = invertSelection($SelectedItems);}}>
                    Invert selection
                  </Button>
                  <Button size="sm" outline disabled={displayedCluster.substring(0, 2) !== "t_"} on:click={(e) => approveAll()}>
                    Approve all
                  </Button>
                  </Col>
                </Row>
              </CardSubtitle>
            </CardHeader>
            {/if}
            <CardBody style="padding: 0;">
              <ThumbnailList on:moveTo={(e) => {addFixationTo(e.detail.fid, e.detail.dstLabel); fetchCentroids();}} on:itemHovered={(e) => selectedFid = {'fid': e.detail.fid, 'show': true}} on:itemHoveredExit={(e) => selectedFid = {'fid': e.detail.fid, 'display': false} } on:selected={(e) => {$clusterDefinition['s'].assigned = sampleAggregated[e.detail.idx].assigned; displayedCluster = 's'; fetchCentroids(); }} on:selectedChanged={() => {$SelectedItems = invertSelection($SelectedItems);}} displayed={getThumbnailEntries(sampleAggregated)} slideshowEnabled={slideshowEnabled}/>
            </CardBody>
          </Card>
        </Row>
    </Col>

    <Col xs="8" class="justify-content-center; height: 90vh;">
      <Row class="g-0" style="width: 100%; height: 100%;">
        <Card>
            <CardHeader>
              <CardTitle>Landscape of <u>{Object.keys($sampleDefinition).length}</u> fixations
              </CardTitle>
              <CardSubtitle>
                  <div style="display: flex; justify-content: space-between;">
                    {#if lenseMode === "incoming"}
                      <Badge rounded pill color="danger">
                        Lense modus - Incoming
                        <Icon name="arrow-right" />
                        <Icon name="arrow-left" />
                      </Badge>
                    {:else}
                      <Badge rounded pill color="primary">
                        Lense modus - Outgoing
                        <Icon name="arrow-left" />
                        <Icon name="arrow-right" />
                      </Badge>
                    {/if}

                    {#if $clusterDefinition['s'].assigned.length > 0}
                    <span>
                        Press 
                        <Badge rounded pill color="primary">
                          key c
                        </Badge>
                        to clear selection
                    </span>
                    {/if}
                </div>

              </CardSubtitle>
            </CardHeader>
            <CardBody>
              <EmbeddingView densityIntensity={densityMapIntensity} kernelSize={densityMapKernelSize} fullBrushEnable={fullBrushEnable} on:clearSelection={(e) => {sampleAggregated = [];}} on:lenseModeChanged={(e) => {lenseMode = e.detail.lenseMode}} lineOpacity={lineOpacity} lineWidth={lineWidth} overlapIntensity={overlapIntensity} selectedFid={selectedFid} heatmapOpacity={heatmapOpacity} connectionOpacity={lineMapOpacity} overlapOpacity={overlapOpacity} scatterOpacity={scatterCanvasOpacity} colorScale={DIVERGING_COLORSCALES[colorScale_name]} on:brushed={() => {displayedCluster = 's'; fetchCentroids();}} thumbnailEntries={filterSelected(getThumbnailEntries(sampleAggregated), $SelectedItems)}/>
            </CardBody>
        </Card>
      </Row>
    </Col>

    <Col xs="2" class="justify-content-center" style="height: 90vh; overflow: scroll">
      <Accordion>
        <AccordionItem>
          <div slot="header" style="line-height: 2;">
            <h5 class="m-0">
              {#if awaitingFetchedSamples}
              <Spinner color="primary" size="sm"/>
              {:else}
                <Icon name="upload"/>
              {/if}
            Load Data
            </h5>
            <Progress multi style="margin: .5em 0px .5em 0px;">
              <Progress bar color="primary" value={(count_total !== 0 ? (100*(count_loaded-labeledFixationCount)/count_total) : 0)}/>
              <Progress bar color="warning" value={(count_total !== 0 ? (100*labeledFixationCount/count_total) : 0)}/>
            </Progress>
            <span style="color: #888888">
            {count_loaded} of {count_total} fixations loaded ({(count_total !== 0 ? Math.round(100*count_loaded/count_total, 3) : 0) + "%"})
            </span>
          </div>
          <div style="width: 100%;"><canvas id="barc" bind:this={labelContext}></canvas></div>
          <p><b>Actions:</b></p>
          <InputGroup>
          <Button disabled={awaitingFetchedSamples} on:click={(e) => requestRecordings(chunkSize)} outline>
              Load new fixations
          </Button>
          <Input
          type="number"
          name="number"
          id="exampleNumber"
          placeholder="sample size"
          bind:value={chunkSize}
          />
          </InputGroup>

        </AccordionItem>


        <AccordionItem>
          <div slot="header" style="line-height: 2;">
            <h5 class="m-0">
            <Icon name="bar-chart"/>
            Visualization
            </h5>
            <span style="color: #888888">
              Color and opacity settings
            </span>
          </div>
          <div>
            <p style="margin-top: 1rem;"><b>Layer opacities:</b></p>
            <ListGroup>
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
                  <p class="fs-8 text-muted">Line canvas opacity</p>
                  <RangeSlider 
                    bind:values={lineMapOpacity} 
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

            <p style="margin-top: 1rem;"><b>Sample connector options:</b></p>
            <ListGroup>
              <ListGroupItem>
                <p class="fs-8 text-muted">Line thickness</p>
                <RangeSlider 
                  min={0}
                  max={5}
                  range={false}
                  float={true}
                  step={.1}
                  pipstep={5}
                  all={"label"}
                  pips 
                  on:stop={(e) => {lineWidth = e.detail.value;}}
                />
              </ListGroupItem>
              <ListGroupItem>
                <p class="fs-8 text-muted">Line opacity</p>
                <RangeSlider 
                  min={0}
                  max={1}
                  range={false}
                  float={true}
                  step={.01}
                  pipstep={10}
                  all={"label"}
                  pips 
                  on:stop={(e) => {lineOpacity = e.detail.value;}}
                />
              </ListGroupItem>
            </ListGroup>

            <p style="margin-top: 1rem;"><b>Density map options:</b></p>
            <ListGroup>
              <ListGroupItem>
                <p class="fs-8 text-muted">Kernel size</p>
                <RangeSlider 
                  min={5}
                  max={81}
                  range={false}
                  float={true}
                  step={2}
                  pipstep={10}
                  all={"label"}
                  pips 
                  on:stop={(e) => {densityMapKernelSize = e.detail.value;}}
                />
              </ListGroupItem>

              <ListGroupItem>
                <p class="fs-8 text-muted">Intensity</p>
                <RangeSlider 
                  min={0}
                  max={100}
                  range={false}
                  float={true}
                  step={5}
                  pipstep={5}
                  all={"label"}
                  pips 
                  on:stop={(e) => {densityMapIntensity = e.detail.value;}}
                />
              </ListGroupItem>
            </ListGroup>

            <p style="margin-top: 1rem;"><b>Overlap map options:</b></p>
            <ListGroup>
              <ListGroupItem>
                <p><b>Colorscheme:</b></p>
                <FormGroup>
                      <Input
                        id="colorscaleSelect"
                        type="select"
                        bind:value={colorScale_name}
                      >
                      {#each Object.keys(DIVERGING_COLORSCALES) as s}
                        <option>{s}</option>
                      {/each}
                      </Input>
                </FormGroup>
              </ListGroupItem>

              <ListGroupItem>
                <p class="fs-8 text-muted">Intensity</p>
                <RangeSlider 
                  min={0}
                  max={100}
                  range={false}
                  float={true}
                  step={5}
                  pipstep={5}
                  all={"label"}
                  pips 
                  on:stop={(e) => {overlapIntensity = e.detail.value;}}
                />
              </ListGroupItem>
            </ListGroup>

            <p style="margin-top: 1rem;"><b>Other options:</b></p>
            <FormGroup>
                <Input id="c3" type="switch" label="Full brush" bind:checked={fullBrushEnable} />
                <Input id="c3" type="switch" label="Thumbnail Slideshow" bind:checked={slideshowEnabled} />
            </FormGroup>
          </div>
        </AccordionItem>
        <AccordionItem>
          <div slot="header" style="line-height: 2;">
            <h5 class="m-0">
            {#if awaitingTransform}
            <Spinner color="primary" size="sm"/>
            {:else}
              <Icon name="map"/>
            {/if}
            2D Embedding
            </h5>
            <span style="color: #888888">
              {#if transformParams !== undefined}
                Current: <i>n_neighbors</i>={transformParams.n_neighbors}, <i>min_dist</i>={transformParams.min_dist}
              {:else}
                n/a
              {/if}
            </span>
          </div>
          <p><b>UMAP Parameters:</b></p>
          <ListGroup>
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
          <p><b>Actions:</b></p>
          <Button disabled={awaitingTransform} on:click={(e) => requestFitTransform()} outline>
              Fit Transform
          </Button>
        </AccordionItem>
        <AccordionItem>
            <div slot="header" style="line-height: 2;">
              <h5 class="m-0">
              {#if (awaitingTraining || awaitingClassify)}
              <Spinner color="primary" size="sm"/>
              {:else}
              <Icon name="layers"/>
              {/if}
              Label Classifier
              </h5>
              <span style="color: #888888">
                {#if trainPerfData !== undefined}
                  <Badge rounded pill color="success">Current Acc.: {(100*evalData[evalData.length-1].total_acc).toFixed(2)}% </Badge>
                {/if}
              </span>
                  <Badge rounded pill color="primary">{evalData.length}. Iteration</Badge>
            </div>
              <TabContent>
                {#if evalData.length > 0}
                <TabPane tabId="eval" tab="Training Accuracy" active>
                  <div style="width: 100%;"><canvas bind:this={evalContext}></canvas></div>
                </TabPane>
                {/if}
                {#if trainPerfData !== undefined}
                <TabPane tabId="train_perf" tab="Training Performance">
                  <div style="width: 100%;"><canvas bind:this={trainPerfContext}></canvas></div>
                </TabPane>
                {/if}

              </TabContent>

          <p><b>Training parameters:</b></p>
          <p class="fs-8 text-muted">Number of epochs</p>
          <RangeSlider 
            bind:values={numEpochs} 
            min={1}
            max={20}
            range={false}
            float={true}
            step={1}
            pipstep={5}
            all={"label"}
            pips 
          />
          <p><b>Actions:</b></p>
          <Button disabled={awaitingFetchedSamples} on:click={(e) => requestTrainClassifier('train')} outline>
              (Re)train classifier
          </Button>
          <Button disabled={awaitingFetchedSamples} on:click={(e) => requestTrainClassifier('fine_tune')} outline>
              Fine-tune classifier
          </Button>
          <Button disabled={awaitingClassify} on:click={(e) => requestClassifyUnlabeled()} outline>
                Predict on <u>{$clusterDefinition['u'].assigned.length}</u> unlabeled instances
          </Button>
        </AccordionItem>

        <AccordionItem>
          <div slot="header" style="line-height: 2;">
            <h5 class="m-0">
              <Icon name="dice-5"/>
              Classifier Uncertainty
            </h5>
            <span style="color: #888888">
              Prediction uncertainty of Label classifier
            </span>
          </div>
            <ListGroup>
              <ListGroupItem>
                  <p class="fs-8 text-muted">
                  <!--
                  Uncertainty Range 
                  <Badge rounded pill color="primary" style="background-color: orange; !important;">{thresholdRange[0].toFixed(1)} - {thresholdRange[1].toFixed(1)}</Badge>
                  -->
                  <b>Uncertainty Filter:</b> 
                  <Badge rounded pill color="secondary">
                    {Object.values($sampleDefinition).filter(s => s.confidence >= thresholdRange[0] && s.confidence <= thresholdRange[1]).length} of {Object.keys($sampleDefinition).length} 
                  </Badge>
                  fixations visible
                  </p>
                  <!--
                  <CSlider values={[...Array(100).keys()].map(x => Math.random())} on:valueChanged={(e) => {thresholdRange = e.detail.values;}} />
                  -->
                  <CdfSlider values={Object.values($sampleDefinition).filter(s => !s.committed).map(s => s.confidence)} on:valueChanged={(e) => {thresholdRange = e.detail.values;}} maxValue={maxUncertaintyVal} />
              </ListGroupItem>
              <ListGroupItem>
                {#if trainPerfData !== undefined}
                  <p class="fs-8 text-muted">Class Uncertainty</p>
                  <div style="width: 100%;"><canvas id="barc2" bind:this={confidenceContext}></canvas></div>
                {/if}
              </ListGroupItem>
            </ListGroup>
        </AccordionItem>
      </Accordion>
    </Col>
</Row>
</Container>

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
      $clusterDefinition[out.data.name] = {name: out.data.name, assigned: [], color: out.data.color, trainable: true};
      $clusterDefinition["t_" + out.data.name] = {name: out.data.name, assigned: [], color: out.data.color, trainable: false};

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
