<script>
    import { createEventDispatcher, onMount } from "svelte";
    import { clusterDefinition, sampleDefinition, thumbnailSize, chunkId} from './stores.js';
    import {createDensityMap, multiColoredDensity, overlapMap} from './Heatmap'
    import * as d3 from 'd3';
    import {Flower} from './FlowerGlyph'
    import Flatbush from 'flatbush';

    export let width = 2000 ;
    export let height = 1400;
    export let lineWidth = 2.5;
    export let selectedFid = {'fid': null, 'show': false};
    export let colorScale;
    export let globalBrushEnabled = false;
    export let scatterOpacity = 1.0;
    export let connectionOpacity = 1.0;
    export let overlapOpacity = 1.0;
    export let heatmapOpacity = 1.0;
    export let thumbnailEntries;
    export let overlapIntensity = 10;
    export let lineOpacity = 0.1;

    let enableSelection = false;
    let spatialIndex;
    let spatialIndex2;
    let index_ranges;
    let lenseActivated = true;
    let lenseInverted = false;
    let thumbnailCanvas;
    let densityCanvas;
    let scatterCanvas;
    let overlapCanvas;
    let connectionCanvas;
    let thumbnailContext;
    let lineContext;
    let densityContext;
    let scatterContext;
    let overlapContext;
    let connections;
    let lastMouseMoveEvent;
    let lastMouseMoveEventTimeMs = 0;
    let circleRadius = 50;
    let xscale;
    let yscale;
    let container;
    let selectedFids = [];
    let brush_coords = [];

    const dispatch = createEventDispatcher();

    $: width, xscale = d3.scaleLinear()
        .domain([0, 1])
        .range([0, width]);

    $: height, yscale = d3.scaleLinear()
        .domain([0, 1])
        .range([0, height]);


    $: {
        selectedFids = thumbnailEntries.map(e => e.assigned[0]);
        lenseActivated = (selectedFids.length === 0);
    }


    $: if (connectionCanvas) {
        lineContext = connectionCanvas.getContext('2d');
        lineContext.clearRect(0, 0, width, height);
    }


    function clearThumbnailCanvas() {
        thumbnailContext.clearRect(0, 0, width, height);
    }


    $: if(thumbnailCanvas && $sampleDefinition[selectedFid.fid] !== undefined) {
        lineContext.clearRect(0, 0, width, height);

        if (selectedFid.show) {
            const target_index = Object.keys($sampleDefinition).indexOf(selectedFid.fid);
            drawLines(lineContext, [target_index], lineWidth, lineOpacity);
            drawThumbnailCircular2(selectedFid.fid, 100);
        }
        else {
            const fids = Object.keys($sampleDefinition);
            const fix_indices = $clusterDefinition['s'].assigned.map(fid => fids.indexOf(fid));

            clearThumbnailCanvas();
            drawLines(lineContext, fix_indices.filter(idx => $sampleDefinition[fids[idx]].chunk_id === $chunkId), lineWidth, lineOpacity);
        }
    } 

    $: if (scatterCanvas) {
        scatterContext.clearRect(0, 0, width, height);
        drawScatter(scatterContext, selectedFids, true);
    }


    $: if (scatterCanvas) {
        const start = Date.now();
        const fixationCount = Object.keys($sampleDefinition).length;
        let sampleCount = 0;

        for (const entry of Object.values($sampleDefinition)) {
            sampleCount += Math.ceil(entry.positions.length / 1);
        }

        sampleCount -= fixationCount;

        if (fixationCount > 0) {
            spatialIndex = new Flatbush(fixationCount);
            spatialIndex2 = new Flatbush(sampleCount);

            [connections, index_ranges] = precomputeLineData()
            spatialIndex.finish()
            spatialIndex2.finish()
        }
        
        scatterContext = scatterCanvas.getContext('2d');
        //scatterContext.clearRect(0, 0, width, height);
        //drawScatter(scatterContext, Object.keys($sampleDefinition));
        initMousePos();

        const millis = Date.now() - start;
        console.log(`scatter: milliseconds elapsed = ${millis}`);
    }


    $: if (densityCanvas && overlapCanvas) {
        const start = Date.now();
        const ks1 = 51;

        densityContext = densityCanvas.getContext('2d');
        densityContext.clearRect(0, 0, width, height);

        overlapContext = overlapCanvas.getContext('2d');
        overlapContext.clearRect(0, 0, width, height);

        const coloredDensities = computeDensities($sampleDefinition, ks1);

        let dstImage = densityContext.createImageData(width+2*ks1, height+2*ks1);
        const dstPixels = dstImage.data;

        let dstImage_2 = overlapContext.createImageData(width+2*ks1, height+2*ks1);
        const dstPixels_2 = dstImage_2.data;

        if (Object.keys(coloredDensities).length > 0) {
            multiColoredDensity(dstPixels, coloredDensities, dstImage.width*dstImage.height);
            overlapMap(dstPixels_2, Object.values(coloredDensities), dstImage_2.width*dstImage_2.height, colorScale, overlapIntensity);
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


    $: if (brush_coords.length === 2) {
        let fixation_ids = [];
        const fids = Object.keys($sampleDefinition);

        lineContext.clearRect(0, 0, width, height);
        scatterContext.clearRect(0, 0, width, height);

        if (!lenseInverted && spatialIndex) {
            const withinFixIndices = spatialIndex.search(brush_coords[0][0], brush_coords[0][1], brush_coords[1][0], brush_coords[1][1]);
            fixation_ids = withinFixIndices.map(idx => fids[idx]);
            drawLines(lineContext, withinFixIndices.filter(idx => $sampleDefinition[fids[idx]].chunk_id === $chunkId), lineWidth, lineOpacity);
        }

        if (lenseInverted && spatialIndex2) {
            const withinFixIndices = spatialIndex.search(brush_coords[0][0], brush_coords[0][1], brush_coords[1][0], brush_coords[1][1]);
            const withinSamplesIndices = spatialIndex2.search(brush_coords[0][0], brush_coords[0][1], brush_coords[1][0], brush_coords[1][1]);

            let originFixIndices = withinSamplesIndices.map(idx => find_index(index_ranges, idx));
            originFixIndices = [...new Set(originFixIndices)];
            originFixIndices = originFixIndices.filter(x => !withinFixIndices.includes(x));
            fixation_ids = originFixIndices.map(idx => fids[idx]);
            drawLines(lineContext, originFixIndices.filter(idx => $sampleDefinition[fids[idx]].chunk_id === $chunkId), lineWidth, lineOpacity);
        }

        $clusterDefinition['s'].assigned = fixation_ids;
        dispatch('brushed');

        //enableSelection = true;
        lenseActivated = false;
        //drawScatter(scatterContext, fixation_ids, false);
    }


    onMount(function () {
        thumbnailContext = thumbnailCanvas.getContext('2d');
        setInterval(updateThumbnails, 300);

        let svg = d3.select(container).select("svg");
        let brush = d3.brush().on("start", function(e) {
            scatterContext.clearRect(0, 0, width, height);
            lineContext.clearRect(0, 0, width, height);
            thumbnailContext.clearRect(0, 0, width, height);
            drawScatter(scatterContext, []);
            lenseActivated = false;
        }).on("end", function(e) {
            if (e.selection != null) {
                brush_coords = d3.brushSelection(this);
            }
        });
        svg.append("g").call(brush);
    });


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

    function drawStarGlyph(ctx, cx, cy, spikes, outerRadius, innerRadius) {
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
        ctx.stroke()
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
        return m;
    }


    function drawLines(ctx, indices, lineWidth=2.5, alpha=0.1) {
        ctx.lineWidth = lineWidth;
        ctx.globalAlpha = alpha;
        for (const idx of indices) {
            for (const l of connections[idx]) {
                ctx.strokeStyle = l.strokeStyle;
                ctx.beginPath();
                ctx.moveTo(l.src_x, l.src_y);
                ctx.lineTo(l.dst_x, l.dst_y);
                ctx.closePath()
                ctx.stroke();
            }
        }
        ctx.globalAlpha = 1.0;
    }


    function transferFnLog(x, b=1000) {
        return -Math.log(1 - x) / Math.log(b);
    }

    function transferFnPower(x, b=.25) {
        return Math.pow(x, b);
    }

    function precomputeLineData() {
        let all_dists = [];
        for (const sample of Object.values($sampleDefinition)) {
            all_dists = all_dists.concat(sample.distances);
        }

        const sorted_dists = Array.from(all_dists).sort((a, b) => a - b);

        let index_ranges = [0];
        let connections = [];

        for (const [fid, entry] of Object.entries($sampleDefinition)) {
            const distances = entry.distances;
            const fixPosX = xscale(entry.positions[entry.fixation_index][0]);
            const fixPosY = yscale(entry.positions[entry.fixation_index][1]);

            let fix_lines = [];
            let count = 0;

            for (let idx = 0; idx < entry.positions.length; idx += 1) {
                if (idx === entry.fixation_index)
                    continue;

                const px = xscale(entry.positions[idx][0]);
                const py = yscale(entry.positions[idx][1]);

                const relative_rank = binarySearch(sorted_dists, distances[idx]) / sorted_dists.length;
                const alpha = 1 - transferFnPower(relative_rank, 0.15);
                const color = d3.color(d3.interpolateYlOrRd(alpha)).formatHex();

                fix_lines.push({'src_x': fixPosX, 'src_y': fixPosY, 'dst_x': px, 'dst_y': py, 'strokeStyle': color})
                spatialIndex2.add(px, py, px+1, py+1);
                count++;
            }

            const last_index = index_ranges[index_ranges.length-1];
            index_ranges.push(last_index + count);

            connections.push(fix_lines);
            spatialIndex.add(fixPosX, fixPosY, fixPosX+1, fixPosY+1);
        }
        return [connections, index_ranges]
    }


    function drawScatter(ctx, selection, selection_included=false) {
        Object.keys($sampleDefinition).forEach(fid => {
            const entry = $sampleDefinition[fid];
            const color = $clusterDefinition[entry.label].color

            for (let idx = 0; idx < entry.positions.length; idx++) {
                const px = xscale(entry.positions[idx][0]);
                const py = yscale(entry.positions[idx][1]);

                if (entry.fixation_index == idx) {
                    ctx.strokeStyle = '#ffffff'
                    ctx.lineWidth = 0.5;

                    if (selection.includes(fid) === selection_included) {
                        if (entry.chunk_id === $chunkId || entry.label === 'u') {
                            ctx.fillStyle = color + "ff";
                            drawStarGlyph(ctx, px, py, 5, 2, 4);
                        }
                        else {
                            ctx.fillStyle = color + "88";
                            ctx.beginPath();
                            ctx.arc(px, py, 1, 0, 2 * Math.PI);
                            ctx.stroke()
                            ctx.fill();
                        }
                    }
                    else {
                        ctx.fillStyle = color + "44";
                        ctx.beginPath();
                        ctx.arc(px, py, 1, 0, 2 * Math.PI);
                        ctx.stroke()
                        ctx.fill();
                    }
                }
            }
        });
    }


    function computeDensities(samples, ks1) {
        let coloredDensities = {};
        for (const [label, group] of Object.entries($clusterDefinition)) {
            if (label !== 's' && label !== 'u' && label !== 't' && label.substring(0, 2) !== "t_"){
                coloredDensities[group.color] = createDensityMap(samples, group.assigned, ks1, width, height, ks1);
            }
        }
        return coloredDensities;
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

    function initMousePos() {
        if (lastMouseMoveEvent) {
            handleMouseEvent(lastMouseMoveEvent);
        }
    }


    function drawFilledArc(ctx, xpos, ypos, radius, fillStyle) {
        ctx.beginPath();
        ctx.fillStyle = fillStyle;
        ctx.lineWidth = 0;
        ctx.strokeStyle = fillStyle;
        ctx.arc(xpos, ypos, radius, 0, 2 * Math.PI);
        ctx.fill();
        ctx.stroke();
    }


    function drawThumbnailCircular2(target_fid, radius) {
        let ctx = thumbnailContext;
        ctx.clearRect(0, 0, width, height);
        const positions = $sampleDefinition[target_fid].positions;
        const fix_idx = $sampleDefinition[target_fid].fixation_index;

        let alpha = 0.0;
        let sample_idx = 0;

        const img_size = 30;
        const rad = img_size;
        const max_elements = 2 * Math.PI * radius / (2*img_size);
        const num_elements = Math.floor(Math.min(max_elements, positions.length))
        const alpha_step = 2*Math.PI / num_elements;
        const sample_step = Math.floor(positions.length / num_elements);

        const centerX = xscale(positions[fix_idx][0]);
        const centerY = yscale(positions[fix_idx][1]);

        for (let idx = 0; idx < num_elements; idx++) {

            const img = new Image();

            const px = Math.cos(alpha) * radius + centerX;
            const py = Math.sin(alpha) * radius + centerY;

            ctx.lineWidth = 2.0;
            ctx.strokeStyle = $clusterDefinition[$sampleDefinition[target_fid].label].color;

            ctx.beginPath();
            ctx.moveTo(px, py);
            ctx.lineTo(centerX, centerY);
            ctx.closePath()
            ctx.stroke();

            alpha += alpha_step;

            img.onload = () => {
                thumbnailContext.save()
                roundedImage(thumbnailContext, px-rad/2, py-rad/2, rad, rad, 15);
                thumbnailContext.clip();
                thumbnailContext.drawImage(img, px-rad/2, py-rad/2, rad, rad);
                thumbnailContext.restore();

                thumbnailContext.save()
                thumbnailContext.beginPath()
                thumbnailContext.strokeStyle = $clusterDefinition[$sampleDefinition[target_fid].label].color;
                thumbnailContext.lineWidth = 2;
                thumbnailContext.arc(parseInt(px), parseInt(py), rad/2, 0, 2 * Math.PI);
                thumbnailContext.stroke()
                thumbnailContext.restore();
            };
            img.src = "./thumbnails/" + $thumbnailSize + "/" + $sampleDefinition[target_fid].filenames[sample_idx];
            sample_idx += sample_step;
        }

    }

    function getFlowerData(fid) {
        let flowerData = {}
        const labelDistr = $sampleDefinition[fid].labelDistr;

        for (const [label, group] of Object.entries($clusterDefinition)) {
            const val = labelDistr[label] !== undefined ? labelDistr[label] : 0; 
            if (label !== 's' && label !== 'u' && label.substring(0, 2) !== "t_") {
                flowerData[label] = {color: group.color, relValue: val};
            }
        }
        return flowerData;
    }

    function drawThumbnailsCircular(ctx, target_fids, center_x, center_y, radius) {
        ctx.clearRect(0, 0, width, height);

        let alpha = 0.0;
        let fid_idx = 0;

        const img_size = 45;
        const rad = img_size;
        const max_elements = 2 * Math.PI * radius / (2*img_size);
        const num_elements = Math.floor(Math.min(max_elements, target_fids.length))
        const alpha_step = 2*Math.PI / num_elements;
        const fid_step = Math.floor(target_fids.length / num_elements);

        const get_pos1d = a => $sampleDefinition[a].positions_1d[$sampleDefinition[a].fixation_index];
        const sorted_fids = target_fids.toSorted((a, b) => get_pos1d(a) > get_pos1d(b) ? 1 : -1);

        for (let idx = 0; idx < num_elements; idx++) {
            const fid = sorted_fids[fid_idx];
            const img = new Image();
            const px = Math.cos(alpha) * radius + center_x;
            const py = Math.sin(alpha) * radius + center_y;

            alpha += alpha_step;
            fid_idx += fid_step;

            img.onload = () => {
                if ($sampleDefinition[fid].label.substring(0, 2) === 't_') {
                    new Flower(thumbnailContext, img, px, py, 45, getFlowerData(fid), 
                                        {symmetryFactor: .5, widthToLengthRatio: 1.1})
                                        .draw();
                }
                else {
                    thumbnailContext.save()
                    roundedImage(thumbnailContext, px-rad/2, py-rad/2, rad, rad, 22);
                    thumbnailContext.clip();
                    thumbnailContext.drawImage(img, px-rad/2, py-rad/2, rad, rad);
                    thumbnailContext.restore();

                    thumbnailContext.save()
                    thumbnailContext.beginPath()
                    thumbnailContext.strokeStyle = $clusterDefinition[$sampleDefinition[fid].label].color;
                    thumbnailContext.lineWidth = 2;
                    thumbnailContext.arc(parseInt(px), parseInt(py), rad/2, 0, 2 * Math.PI);
                    thumbnailContext.stroke()
                    thumbnailContext.restore();
                }
            };
            img.src = "./thumbnails/" + $thumbnailSize + "/" + $sampleDefinition[fid].filenames[$sampleDefinition[fid].fixation_index];
        }
    }

    function updateThumbnails() {
        const currentMs = Date.now();
        if (spatialIndex && lenseActivated && (currentMs - lastMouseMoveEventTimeMs > 300) && (currentMs - lastMouseMoveEventTimeMs < 600)) {
            const mx = lastMouseMoveEvent.layerX;
            const my = lastMouseMoveEvent.layerY;

            const fids = Object.keys($sampleDefinition);
            const neighborIds = spatialIndex.search(mx - circleRadius, my - circleRadius, mx + circleRadius, my + circleRadius)
            const targetFids = neighborIds.map(idx => fids[idx]).filter(fid => ($sampleDefinition[fid].chunk_id === $chunkId));

            drawThumbnailsCircular(thumbnailContext, targetFids, mx, my, circleRadius);
        }
    }


    function find_index(arr, val) {
        for (let idx = 0; idx < arr.length-1; idx++) {
            if (val >= arr[idx] && val < arr[idx+1])
                return idx;
        }
        return arr.length-1;
    }


    function handleMouseEvent(e) {
        if (!lenseActivated) {
            return;
        }

        const mx = e.layerX;
        const my = e.layerY;
        const fids = Object.keys($sampleDefinition);

        thumbnailContext.clearRect(0, 0, width, height);
        scatterContext.clearRect(0, 0, width, height);
        lineContext.clearRect(0, 0, width, height);

        drawFilledArc(lineContext, mx, my, circleRadius, lenseInverted ? '#1d1616' : '#16161d');
        const interior_radius = circleRadius;

        if (!lenseInverted && spatialIndex) {
            const withinFixIndices = spatialIndex.search(mx - interior_radius, my - interior_radius, mx + interior_radius, my + interior_radius).filter(idx => selectedFids.includes(fids[idx]) || !enableSelection);
            const targetFids = withinFixIndices.map(idx => fids[idx]);

            drawScatter(scatterContext, targetFids, false);
            drawLines(lineContext, withinFixIndices.filter(idx => $sampleDefinition[fids[idx]].chunk_id === $chunkId), lineWidth, lineOpacity);
        }

        if (lenseInverted && spatialIndex2) {
            const withinFixIndices = spatialIndex.search(mx - interior_radius, my - interior_radius, mx + interior_radius, my + interior_radius)
            const withinSamplesIndices = spatialIndex2.search(mx - interior_radius, my - interior_radius, mx + interior_radius, my + interior_radius)

            let originFixIndices = withinSamplesIndices.map(idx => find_index(index_ranges, idx));
            originFixIndices = [...new Set(originFixIndices)];
            originFixIndices = originFixIndices.filter(x => !withinFixIndices.includes(x));

            const originFixIds = originFixIndices.map(idx => fids[idx]);

            drawScatter(scatterContext, originFixIds, false);
            drawLines(lineContext, originFixIndices.filter(idx => $sampleDefinition[fids[idx]].chunk_id === $chunkId), lineWidth, lineOpacity);
        }

        lastMouseMoveEventTimeMs = Date.now();
        lastMouseMoveEvent = e;
    }       

    function handleMouseWheelEvent(e) {
        if (e.deltaY < 0) {
            circleRadius = Math.min(circleRadius + 10, 500);
        }
        else {
            circleRadius = Math.max(circleRadius - 10, 0);
        }

        handleMouseEvent(lastMouseMoveEvent);

        e.preventDefault();
        e.stopPropagation();
    }

    function handleKeyPress(e) {
        // Key: lowercase 'q'
        if (e.keyCode === 113) {
            lenseInverted = !lenseInverted;
            if (lastMouseMoveEvent)
                handleMouseEvent(lastMouseMoveEvent);
            e.stopPropagation()
            dispatch('lenseModeChanged', {'lenseMode': lenseInverted ? 'outgoing' : 'incoming'});
        }

        // Key: lowercase 'c'
        else if (e.keyCode === 99) {
            enableSelection = false;
            lenseActivated = true;
            brush_coords = [];

            d3.select(container).select("svg").select("rect.selection").attr('width', 0);
            $clusterDefinition['s'].assigned = [];

            scatterContext.clearRect(0, 0, width, height);
            drawScatter(scatterContext, []);

            dispatch('clearSelection');
        }
    }
</script>


<svelte:window on:keypress={handleKeyPress} />
<!-- svelte-ignore a11y-click-events-have-key-events -->

<div class="d-flex justify-content-center" style="width: {width}px; height: {height}px; background-color: #24222a;" bind:this={container} on:mousemove={handleMouseEvent} on:mousewheel={handleMouseWheelEvent} >
    <svg width={width} height={height} style="position: absolute; background-color: transparent; z-index: 6;"/>
    <canvas width={width} height={height} style="position: absolute; background-color: transparent; z-index: 5;" bind:this={thumbnailCanvas}/>
    <canvas width={width} height={height} style="position: absolute; background-color: transparent; z-index: 4; opacity: {scatterOpacity}" bind:this={scatterCanvas}/>
    <canvas width={width} height={height} style="position: absolute; background-color: transparent; z-index: 3; opacity: {connectionOpacity}" bind:this={connectionCanvas}/>
    <canvas width={width} height={height} style="position: absolute; background-color: transparent; z-index: 2; opacity: {overlapOpacity}" bind:this={overlapCanvas}/>
    <canvas width={width} height={height} style="position: absolute; background-color: transparent; z-index: 1; opacity: {heatmapOpacity}" bind:this={densityCanvas}/>
</div>
<style>
  :global(rect.selection) {
    fill: #7e7e7e5d;
    stroke: #7e7e7e29;
    stroke-width: 1px;
  }
</style>
