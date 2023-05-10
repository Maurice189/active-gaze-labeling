<script>
    import { createEventDispatcher, onMount } from "svelte";
    import { clusterDefinition, sampleDefinition, thumbnailSize} from './stores.js';
    import {createDensityMap, multiColoredDensity, encodedDensity, overlapMap, encodedDensity2, createDensityMap2} from './Heatmap'
    import * as d3 from 'd3';
    import { forceSimulation, line } from "d3";
    import {Flower} from './FlowerGlyph'

    export let width = 2000 ;
    export let height = 1300;
    export let thumbnailEntries = [];
    export let fixationsOnlyEnabled = false;
    export let densityEncoding = "standard";

    export let colorScale = d3.interpolateSpectral;
    export let globalBrushEnabled = false;
    export let scatterOpacity = 1.0;
    export let overlapOpacity = 1.0;
    export let heatmapOpacity = 1.0;

    let flowerCanvas;
    let densityCanvas;
    let scatterCanvas;
    let overlapCanvas;

    let flowerContext;
    let densityContext;
    let scatterContext;
    let overlapContext;

    const dispatch = createEventDispatcher();

    let xscale;
    let yscale;
    let container;
    let brush_coords = [[0,0], [0,0]];
    let simulation = null;

    function roundedImage(ctx, x, y, width, height, radius) {
        ctx.beginPath();
        ctx.moveTo(x + radius, y);
        ctx.lineTo(x + width - radius, y);
        ctx.quadraticCurveTo(x + width, y, x + width, y + radius);
        ctx.lineTo(x + width, y + height - radius);
        ctx.quadraticCurveTo(x + width, y + height, x + width - radius, y + height);
        ctx.lineTo(x + radius, y + height);
        ctx.quadraticCurveTo(x, y + height, x, y + height - radius);
        ctx.lineTo(x, y + radius);
        ctx.quadraticCurveTo(x, y, x + radius, y);
        ctx.closePath();
    }

    function drawStar(ctx, cx, cy, spikes, outerRadius, innerRadius) {
        var rot = Math.PI / 2 * 3;
        var x = cx;
        var y = cy;
        var step = Math.PI / spikes;

        ctx.beginPath();
        ctx.moveTo(cx, cy - outerRadius)
        for (let i = 0; i < spikes; i++) {
            x = cx + Math.cos(rot) * outerRadius;
            y = cy + Math.sin(rot) * outerRadius;
            ctx.lineTo(x, y)
            rot += step

            x = cx + Math.cos(rot) * innerRadius;
            y = cy + Math.sin(rot) * innerRadius;
            ctx.lineTo(x, y)
            rot += step
        }
        ctx.lineTo(cx, cy - outerRadius)
        ctx.closePath();
        ctx.fill();
    }

    function binarySearch(arr, el) {
        let m = 0;
        let n = arr.length - 1;
        while (m <= n) {
            let k = (n + m) >> 1;
            if (el > arr[k]) {
                m = k + 1;
            } else if(el < arr[k]) {
                n = k - 1;
            } else {
                return k;
            }
        }
        return ~m;
    }


    function quantileValue(sorted_values, quantile) {
        const count = sorted_values.length;
        let pos = Math.floor(quantile * count);;
        pos = Math.min(Math.max(pos, 0), count-1);
        return sorted_values[pos];
    }


    function drawConnections(ctx, nodes, fixationsOnly) {
        let all_dists = [];
        for (const node of nodes) {
            for (const fid of node.assigned) {
                all_dists = all_dists.concat($sampleDefinition[fid].distances);
            }
        }

        const sorted_dists = Array.from(all_dists).sort((a, b) => a - b);
        const qDist = quantileValue(sorted_dists, 0.95);

        for (const node of nodes) {
            if (!node.displayed)
                continue;

            for (const fid of node.assigned) {
                const entry = $sampleDefinition[fid];
                const distances = entry.distances;

                for (let idx = 0; idx < entry.positions.length; idx++) {
                    if (!fixationsOnly || entry.fixation_index === idx) {
                        const px = xscale(entry.positions[idx][0]);
                        const py = yscale(entry.positions[idx][1]);

                        const tnx = node.x;
                        const tny = node.y;

                        let rank = binarySearch(sorted_dists, distances[idx]) / sorted_dists.length;
                        rank = -Math.log(1 - rank) / Math.log(1000);

                        const color = d3.color(d3.interpolateYlOrRd(rank)).formatHex();
                        const alpha = "0" + parseInt(5 + (rank * 15)).toString(16);

                        //let alpha = "05";
                        let lineWidth = .25;

                        if (fixationsOnly || distances[idx] > qDist) {
                            //alpha = "10";
                            lineWidth = 1;
                        }

                        ctx.strokeStyle = color + alpha;
                        //ctx.strokeStyle = fixationsOnly ? "#88888833" : (color + alpha);

                        ctx.beginPath();
                        ctx.lineWidth = lineWidth;
                        ctx.moveTo(tnx, tny);
                        ctx.lineTo(px, py);
                        ctx.closePath()
                        ctx.stroke();
                    }
                }
            }
        }
    }

    function drawScatter(ctx, fixationsOnly, selected) {
        Object.keys($sampleDefinition).forEach(fid => {
            const entry = $sampleDefinition[fid];
            const color = $clusterDefinition[entry.label].color

            for (let idx = 0; idx < entry.positions.length; idx++) {
                const px = xscale(entry.positions[idx][0]);
                const py = yscale(entry.positions[idx][1]);

                if (!fixationsOnly && selected.includes(fid)) {
                    ctx.fillStyle = color + "33";
                    ctx.beginPath();
                    ctx.arc(px, py, 2, 0, 2*Math.PI);
                    ctx.fill();
                }
                else if (entry.fixation_index == idx) {
                    if (entry.label === 'u')
                        ctx.fillStyle = color + (selected.includes(fid) ? "ff" : "33");
                    else
                        ctx.fillStyle = color + (selected.includes(fid) ? "88" : "03");

                    drawStar(ctx, px, py, 5, 2, 4);
                }
            }
        });
    }

    function drawFlowsers(nodes, fixationsOnly) {
        flowerContext.clearRect(0, 0, width, height);

        let nodeIds = [];
        let alphaStep = 2*Math.PI/nodes.length;

        const rad = .5 * Math.sqrt(Math.pow(brush_coords[1][0]-brush_coords[0][0], 2) + Math.pow(brush_coords[1][1]-brush_coords[0][1], 2));
        const centerX = .5 * (brush_coords[1][0] - brush_coords[0][0]) + brush_coords[0][0];
        const centerY = .5 * (brush_coords[1][1] - brush_coords[0][1]) + brush_coords[0][1];

        for (let idx = 0; idx < nodes.length; idx++) {
            const x = Math.cos(idx*alphaStep) * rad;
            const y = Math.sin(idx*alphaStep) * rad;

            nodeIds.push(nodes[idx].idx);
            nodes[idx].fx = x + centerX;
            nodes[idx].fy = y + centerY;
        }

        if (simulation !==  null)
            simulation.stop();

        simulation = forceSimulation(nodes)
        .alphaDecay(0.5)
        .force("center", d3.forceCenter(centerX, centerY))
        .force("x", d3.forceX().x(function(d) {
            return d.fx;
        }))
        .force("y", d3.forceY().y(function(d) {
            return d.fy;
        }))
        .force("collide", d3.forceCollide().radius(150).iterations(5))
        .on("end", thumbnailLayoutFinished);

        function thumbnailLayoutFinished() {
            for (const entry of nodes) {
                const img = new Image();
                img.onload = () => {
                    const px = entry.x;
                    const py = entry.y;

                    flowerContext.globalAlpha = entry.displayed ? 1.0 : 0.2;
                    if (entry.label.substring(0, 2) === 't_') {
                        new Flower(flowerContext, img, px, py, 30, entry.flowerData, 
                                            {symmetryFactor: .5, widthToLengthRatio: 1.1})
                                            .draw();
                    }
                    else {
                        const rad = 40;
                        flowerContext.save()
                        roundedImage(flowerContext, px-rad/2, py-rad/2, rad, rad, 20);
                        flowerContext.clip();
                        flowerContext.drawImage(img, px-rad/2, py-rad/2, rad, rad);
                        flowerContext.restore();

                        flowerContext.save()
                        flowerContext.beginPath()
                        flowerContext.strokeStyle = $clusterDefinition[entry.label].color;
                        flowerContext.lineWidth = 2;
                        flowerContext.arc(parseInt(px), parseInt(py), rad/2, 0, 2 * Math.PI);
                        flowerContext.stroke()
                        flowerContext.restore();
                    }
                    flowerContext.globalAlpha = 1.0;
                };
                img.src = "./thumbnails/" + $thumbnailSize + "/" + entry.filename;
            }
            drawConnections(flowerContext, nodes, fixationsOnly);
        }
    }

    $: {
        if (flowerCanvas) {
            let nodes = [...thumbnailEntries];
            drawFlowsers(nodes, fixationsOnlyEnabled);
        }
    }
    
    $: width, xscale = d3.scaleLinear()
        .domain([0, 1])
        .range([0, width]);

    $: height, yscale = d3.scaleLinear()
        .domain([0, 1])
        .range([0, height]);


    $: selectedFixations = 's' in $clusterDefinition ? $clusterDefinition['s'].assigned : [];

    function calcRemainingFixations(assigned) {
        let fids = [];
        for (const fid of Object.keys($sampleDefinition)) {
            if (!assigned.includes(fid)) {
                fids.push(fid);
            }
        }
        return fids;
    }

    function putImage(srcImg, dstImg, srcX, srcY, dstX, dstY) {
        for (let x = 0; x < dstImg.width; x++) {
            for (let y = 0; y < dstImg.height; y++) {
                const src_pix = x + srcX + (y + srcY) * srcImg.width;
                const dst_pix = x + dstX + (y + dstY) * dstImg.width;

                dstImg.data[4*dst_pix+0] = srcImg.data[4*src_pix+0];
                dstImg.data[4*dst_pix+1] = srcImg.data[4*src_pix+1];
                dstImg.data[4*dst_pix+2] = srcImg.data[4*src_pix+2];
                dstImg.data[4*dst_pix+3] = srcImg.data[4*src_pix+3];
            }
        }
    }

    function showDensity(encodingType, samples, colorscale) {
        const ks1 = 51;
        const ks2 = 31;

        densityContext = densityCanvas.getContext('2d');
        densityContext.clearRect(0, 0, width, height);

        let dstImage = densityContext.createImageData(width+2*ks1, height+2*ks1);
        let coloredDensities = {};

        const dstPixels = dstImage.data;

        for (const [label, group] of Object.entries($clusterDefinition)) {
            //if (label !== 's' && label !== 'u' && label.substring(0, 2) !== "t_"){
            if (label !== 's' && label !== 'u'){
                coloredDensities[group.color] = createDensityMap(samples, group.assigned, (idx) => {return true}, ks1, width, height, ks1);
            }
        }
        if (Object.keys(coloredDensities).length > 0) {
            multiColoredDensity(dstPixels, coloredDensities, dstImage.width*dstImage.height);
        }

        let cropImg = densityContext.createImageData(width, height);
        // Cropping of input image does work as expected in ctx.putImageData()
        putImage(dstImage, cropImg, ks1, ks1, 0, 0);
        densityContext.putImageData(cropImg, 0, 0, 0, 0, width, height);

        /*
        const ks2 = parseInt(ks1 / 2);
        const f1 = (idx) => {return idx % 6 === 0};
        const f2 = (idx) => {return idx % 6 !== 0};
        if (encodingType === "spread") {
            //const density_1 = createDensityMap($sampleDefinition, Object.keys($sampleDefinition), f1, ks1, width, height, ks1);
            //const density_2 = createDensityMap($sampleDefinition, Object.keys($sampleDefinition), f2, ks2, width, height, ks1);
            //const density = createDensityMap2(samples, Object.keys(samples), ks1, width, height, ks1);
            const density = createDensityMap2(samples, $clusterDefinition['s'].assigned, ks1, width, height, ks1);
            encodedDensity2(dstPixels, density, colorscale);
        }
        else if (encodingType === "overlap") {
            let densities = [];
            for (const [label, group] of Object.entries($clusterDefinition)) {
                if (label !== 's' && label !== 's'){
                    densities.push(createDensityMap(samples, group.assigned, (idx) => {return true}, ks1, width, height, ks1));
                }
            }
            overlapMap(dstPixels, densities, dstImage.width*dstImage.height, colorscale);
        }
        */

    }

    $: if (scatterCanvas) {
        const start = Date.now();
        
        scatterContext = scatterCanvas.getContext('2d');
        scatterContext.clearRect(0, 0, width, height);

        if (selectedFixations.length > 0) {
            drawScatter(scatterContext, false, selectedFixations);
        }
        else {
            drawScatter(scatterContext, true, Object.keys($sampleDefinition));
        }

        const millis = Date.now() - start;
        console.log(`scatter: milliseconds elapsed = ${millis}`);
    }

    $: if (densityCanvas && overlapCanvas) {
        const start = Date.now();

        const ks1 = 51;
        let coloredDensities = {};

        densityContext = densityCanvas.getContext('2d');
        densityContext.clearRect(0, 0, width, height);

        overlapContext = overlapCanvas.getContext('2d');
        overlapContext.clearRect(0, 0, width, height);

        for (const [label, group] of Object.entries($clusterDefinition)) {
            //if (label !== 's' && label !== 'u' && label !== 't' && label.substring(0, 2) !== "t_"){
            if (label !== 's' && label !== 'u' && label !== 't'){
                coloredDensities[group.color] = createDensityMap($sampleDefinition, group.assigned, ks1, width, height, ks1);
            }
        }

        let dstImage = densityContext.createImageData(width+2*ks1, height+2*ks1);
        const dstPixels = dstImage.data;

        let dstImage_2 = overlapContext.createImageData(width+2*ks1, height+2*ks1);
        const dstPixels_2 = dstImage_2.data;

        if (Object.keys(coloredDensities).length > 0) {
            multiColoredDensity(dstPixels, coloredDensities, dstImage.width*dstImage.height);
            overlapMap(dstPixels_2, Object.values(coloredDensities), dstImage_2.width*dstImage_2.height, colorScale, 0.003);
        }

        let cropImg = densityContext.createImageData(width, height);
        // Cropping of input image does work as expected in ctx.putImageData()
        putImage(dstImage, cropImg, ks1, ks1, 0, 0);
        densityContext.putImageData(cropImg, 0, 0, 0, 0, width, height);

        let cropImg_2 = overlapContext.createImageData(width, height);
        // Cropping of input image does work as expected in ctx.putImageData()

        putImage(dstImage_2, cropImg_2, ks1, ks1, 0, 0);
        overlapContext.putImageData(cropImg_2, 0, 0, 0, 0, width, height);

        const millis = Date.now() - start;
        console.log(`densityMap: milliseconds elapsed = ${millis}`);
    }

    onMount(function () {
        flowerContext = flowerCanvas.getContext('2d');

        function isBrushed(bc, cx, cy) {
            let x0 = bc[0][0],
                x1 = bc[1][0],
                y0 = bc[0][1],
                y1 = bc[1][1];
            return x0 <= cx && cx <= x1 && y0 <= cy && cy <= y1;
        }

        let svg = d3.select(container).select("svg");

        let brush = d3.brush().on("end", function(e) {
            if (e.selection != null) {
                brush_coords = d3.brushSelection(this);
                let fixation_ids = [];

                Object.entries($sampleDefinition).forEach(([fid,entry]) => {
                    const spx = xscale(entry.positions[entry.fixation_index][0]);
                    const spy = yscale(entry.positions[entry.fixation_index][1]);
                    let brushed = isBrushed(brush_coords, spx, spy);
                    if (brushed && (globalBrushEnabled || $sampleDefinition[fid].label === 'u' || $sampleDefinition[fid].label.substring(0, 2) === 't_')) {
                        fixation_ids.push(fid);
                    }
                    return brushed;
                });
                $clusterDefinition['s'].assigned = fixation_ids;
                dispatch('brushed');
            }
        });
        svg.append("g").call(brush);
    });
</script>

<div class="d-flex justify-content-center" style="width: {width}px; height: {height}px; background-color: #24222a;" bind:this={container}>
    <svg width={width} height={height} style="position: absolute; background-color: transparent; z-index: 5; "></svg>
    <canvas width={width} height={height} style="position: absolute; background-color: transparent; z-index: 4;" bind:this={flowerCanvas}></canvas>
    <canvas width={width} height={height} style="position: absolute; background-color: transparent; z-index: 3; opacity: {scatterOpacity} " bind:this={scatterCanvas}></canvas>
    <canvas width={width} height={height} style="position: absolute; background-color: transparent; z-index: 2; opacity: {overlapOpacity}" bind:this={overlapCanvas}></canvas>
    <canvas width={width} height={height} style="position: absolute; background-color: transparent; z-index: 1; opacity: {heatmapOpacity}" bind:this={densityCanvas}></canvas>
    <!--
    {#if densityMapEnabled}
        <canvas width={width} height={height} style="position: absolute; background-color: transparent; z-index: 3;" bind:this={densityCanvas}></canvas>
    {:else}
        <canvas width={width} height={height} style="position: absolute; background-color: #1a1a1a; z-index: 3;" bind:this={scatterCanvas}></canvas>
    {/if}
    -->
</div>
<style>
  :global(rect.selection) {
    fill: transparent;
    stroke: gray;
    stroke-width: 1px;
  }
</style>
