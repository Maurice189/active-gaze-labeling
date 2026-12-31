<script>
    import { createEventDispatcher, onMount } from "svelte";
    import { clusterDefinition, sampleDefinition, thumbnailSize} from './stores.js';
    import {createDensityMap, multiColoredDensity, overlapMap} from './Heatmap.js'
    import * as d3 from 'd3';
    import {Flower} from './FlowerGlyph.js'
    import Flatbush from 'flatbush';

    export let lineWidth = 2.5;
    export let selectedFid = {'fid': null, 'show': false};
    export let colorScale;
    export let scatterOpacity = 1.0;
    export let connectionOpacity = 1.0;
    export let overlapOpacity = 1.0;
    export let heatmapOpacity = 1.0;
    export let thumbnailEntries;
    export let overlapIntensity = 10;
    export let lineOpacity = 0.1;
    export let fullBrushEnable = false;
    export let kernelSize = 41;
    export let densityIntensity = 10;

    let width;
    let height;
    let spatial_fids;
    let enableSelection = false;
    let spatialIndexFix;
    let spatialIndexSamples;
    let index_ranges;
    let lenseActivated = true;
    let lensMode = false;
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
    let all_connections;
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

    $: if(thumbnailCanvas && $sampleDefinition[selectedFid.fid] !== undefined) {
        lineContext.clearRect(0, 0, width, height);

        if (selectedFid.show) {
            drawLines(lineContext, [selectedFid.fid], lineWidth, lineOpacity);
            drawThumbnailSamples(selectedFid.fid, 100);
        }
        else {
            clearThumbnailCanvas();
        }
    } 

    $: if (scatterCanvas) {
        scatterContext.clearRect(0, 0, width, height);
        drawScatter(scatterContext, selectedFids, true);
    }


    $: if (scatterCanvas) {
        const start = Date.now();

        spatial_fids = Object.keys($sampleDefinition);
        //spatial_fids = Object.keys($sampleDefinition).filter(fid => !$sampleDefinition[fid].committed || fullBrushEnable);
        const sampleCount = spatial_fids.map(fid => $sampleDefinition[fid].positions.length).reduce((a,b) => a + b, 0);

        if (spatial_fids.length > 0) {
            spatialIndexFix = new Flatbush(spatial_fids.length);
            spatialIndexSamples = new Flatbush(sampleCount - spatial_fids.length);

            [connections, all_connections] = precomputeLineData(xscale, yscale);
            index_ranges = precomputeSpatialIndices(connections, spatial_fids);

            spatialIndexFix.finish()
            spatialIndexSamples.finish()
        }
        
        scatterContext = scatterCanvas.getContext('2d');
        initMousePos();

        const millis = Date.now() - start;
        console.log(`scatter: ${millis}ms elapsed`);
    }

    $: if (densityCanvas && width > 0 && height > 0) {
        const start = Date.now();
        const ks1 = kernelSize;

        densityContext = densityCanvas.getContext('2d');
        densityContext.clearRect(0, 0, width, height);

        const coloredDensities = computeDensities($sampleDefinition, ks1, false);

        let dstImage = densityContext.createImageData(width+2*ks1, height+2*ks1);
        const dstPixels = dstImage.data;

        if (Object.keys(coloredDensities).length > 0) {
            multiColoredDensity(dstPixels, coloredDensities, dstImage.width*dstImage.height, densityIntensity);
        }

        let cropImg = densityContext.createImageData(width, height);
        putImage(dstImage, cropImg, ks1, ks1, 0, 0);
        densityContext.putImageData(cropImg, 0, 0, 0, 0, width, height);

        const millis = Date.now() - start;
        console.log(`densityMap: ${millis}ms elapsed`);
    }

    $: if (overlapCanvas && width > 0 && height > 0) {
        const start = Date.now();
        const ks1 = kernelSize;

        overlapContext = overlapCanvas.getContext('2d');
        overlapContext.clearRect(0, 0, width, height);

        const coloredDensities = computeDensities($sampleDefinition, ks1, true);

        let dstImage = overlapContext.createImageData(width+2*ks1, height+2*ks1);
        const dstPixels = dstImage.data;

        if (Object.keys(coloredDensities).length > 0) {
            overlapMap(dstPixels, Object.values(coloredDensities), dstImage.width*dstImage.height, colorScale, overlapIntensity);
        }

        let cropImg = overlapContext.createImageData(width, height);
        putImage(dstImage, cropImg, ks1, ks1, 0, 0);
        overlapContext.putImageData(cropImg, 0, 0, 0, 0, width, height);

        const millis = Date.now() - start;
        console.log(`overlapMap: ${millis}ms elapsed`);
    }


    $: if (brush_coords.length === 2) {
        const fids = spatial_fids;
        let fixation_indices = [];

        lineContext.clearRect(0, 0, width, height);
        scatterContext.clearRect(0, 0, width, height);

        if (!lensMode && spatialIndexFix) {
            fixation_indices = spatialIndexFix.search(brush_coords[0][0], brush_coords[0][1], brush_coords[1][0], brush_coords[1][1]);
        }

        if (lensMode && spatialIndexSamples) {
            const withinFixIndices = spatialIndexFix.search(brush_coords[0][0], brush_coords[0][1], brush_coords[1][0], brush_coords[1][1]);
            const withinSamplesIndices = spatialIndexSamples.search(brush_coords[0][0], brush_coords[0][1], brush_coords[1][0], brush_coords[1][1]);

            let originFixIndices = withinSamplesIndices.map(idx => find_index(index_ranges, idx));
            originFixIndices = [...new Set(originFixIndices)];
            fixation_indices = originFixIndices.filter(x => !withinFixIndices.includes(x));
        }

        $clusterDefinition['s'].assigned = fixation_indices.map(idx => fids[idx]).filter(fid => ($sampleDefinition[fid].brushable && !$sampleDefinition[fid].committed) || fullBrushEnable);
        lenseActivated = false;
        dispatch('brushed');
    }

    $: {
        let svg = d3.select(container).select("svg");
        svg.selectAll("g").remove();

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
    }

    onMount(function () {
        thumbnailContext = thumbnailCanvas.getContext('2d');
        setInterval(updateThumbnails, 300);
    });

    function clearThumbnailCanvas() {
        thumbnailContext.clearRect(0, 0, width, height);
    }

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
        ctx.moveTo(cx, cy - outerRadius);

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


    function drawPolygonGlyph(ctx, cx, cy, sides, radius) {
        let angle  = 2 * Math.PI / sides;
        
        ctx.beginPath();
        for (let i = 0; i < sides; i++) {
            const x = radius - radius * Math.cos(i * angle);
            const y = radius + radius * Math.sin(i * angle);
            ctx.lineTo(cx+x, cy+y)
        }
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

    function drawLines_2(ctx, indices, lineWidth=2.5, alpha=0.1) {
        ctx.lineWidth = lineWidth;
        ctx.globalAlpha = alpha;

        for (const idx of indices) {
            const l = all_connections[idx];
            ctx.strokeStyle = l.strokeStyle;
            ctx.beginPath();
            ctx.moveTo(l.src_x, l.src_y);
            ctx.lineTo(l.dst_x, l.dst_y);
            ctx.stroke();
        }
        ctx.globalAlpha = 1.0;
    }

    function drawLines(ctx, fids, lineWidth=2.5, alpha=0.1) {
        ctx.lineWidth = lineWidth;
        ctx.globalAlpha = alpha;

        for (const fid of fids) {
            const conn = connections[fid];
            if (!$sampleDefinition[fid].brushable || $sampleDefinition[fid].committed)
                continue;
             for (const l of conn.lines) {
                ctx.strokeStyle = l.strokeStyle;
                ctx.beginPath();
                ctx.moveTo(conn.src_x, conn.src_y);
                ctx.lineTo(l.dst_x, l.dst_y);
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

    function precomputeSpatialIndices(connections, target_fids) {
        let index_ranges = [0];

        for (const [fid, conn] of Object.entries(connections)) {
            if (!target_fids.includes(fid)) {
                continue;
            }

            spatialIndexFix.add(conn.src_x, conn.src_y, conn.src_x+1, conn.src_y+1);
            for (const line of conn.lines) {
                spatialIndexSamples.add(line.dst_x, line.dst_y, line.dst_x+1, line.dst_y+1);
            }
            const last_index = index_ranges[index_ranges.length-1];
            index_ranges.push(last_index + conn.lines.length);
        }
        return index_ranges;
    }

    function precomputeLineData(xscale, yscale) {
        const fids = Object.keys($sampleDefinition);
        let all_distances = [];
        let fid_connections = {};
        let all_connections = [];

        for (const fid of fids) {
            all_distances = all_distances.concat($sampleDefinition[fid].distances);
        }

        const sorted_dists = Array.from(all_distances).sort((a, b) => a - b);

        for (const fid of fids) {
            const entry = $sampleDefinition[fid]
            const distances = entry.distances;
            const fixPosX = xscale(entry.positions[entry.fixation_index][0]);
            const fixPosY = yscale(entry.positions[entry.fixation_index][1]);

            let fix_lines = [];
            for (let idx = 0; idx < entry.positions.length; idx += 1) {
                if (idx === entry.fixation_index)
                    continue;

                const px = xscale(entry.positions[idx][0]);
                const py = yscale(entry.positions[idx][1]);

                const relative_rank = binarySearch(sorted_dists, distances[idx]) / sorted_dists.length;
                const alpha = 1 - transferFnPower(relative_rank, 0.15);
                const color = d3.color(d3.interpolateYlOrRd(alpha)).formatHex();

                fix_lines.push({'dst_x': px, 'dst_y': py, 'strokeStyle': color});
                all_connections.push({'src_x': fixPosX, 'src_y': fixPosY, 'dst_x': px, 'dst_y': py, 'strokeStyle': color});
            }
            fid_connections[fid] = {'src_x': fixPosX, 'src_y': fixPosY, 'lines': fix_lines};
        }
        return [fid_connections, all_connections]
    }


    function drawScatter(ctx, selection, selection_included=false) {
        ctx.strokeStyle = '#ffffff'
        ctx.lineWidth = 0.5;

        Object.keys($sampleDefinition).forEach(fid => {
            const entry = $sampleDefinition[fid];
            const color = $clusterDefinition[entry.label].color

            for (let idx = 0; idx < entry.positions.length; idx++) {
                const px = xscale(entry.positions[idx][0]);
                const py = yscale(entry.positions[idx][1]);

                if (entry.fixation_index == idx) {
                    if (selection.includes(fid) === selection_included) {
                        if ((entry.brushable && !entry.committed) || fullBrushEnable) {
                            ctx.fillStyle = color + "ff";
                            drawStarGlyph(ctx, px, py, 5, 2, 4);
                        }
                        else {
                            ctx.fillStyle = color + "88";
                            ctx.fillRect(px-1, py-1, 2, 2);
                        }
                    }
                    else {
                        ctx.fillStyle = color + "88";
                        ctx.fillRect(px-1, py-1, 2, 2);
                    }
                }
            }
        });
    }


    function computeDensities(samples, ks1, onlyBrushable) {
        let coloredDensities = {};
        for (const cluster of Object.values($clusterDefinition)) {
            if (cluster.trainable){
                coloredDensities[cluster.color] = createDensityMap(samples, cluster.assigned.filter(fid => !samples[fid].committed || !onlyBrushable), ks1, width, height, ks1);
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
        ctx.fillStyle = '#16161d'
        ctx.lineWidth = 1.5;
        ctx.strokeStyle = fillStyle;
        ctx.arc(xpos, ypos, radius, 0, 2 * Math.PI);
        ctx.fill();
        ctx.stroke();
    }


    function drawThumbnailSamples(target_fid, radius) {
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
            if (group.trainable) {
                flowerData[label] = {color: group.color, relValue: val};
            }
        }
        return flowerData;
    }

    function drawThumbnailFixations(ctx, target_fids, center_x, center_y, radius) {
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
                                        {symmetryFactor: .5, widthToLengthRatio: 1.1, color: "dark"})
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
        if (spatialIndexFix && lenseActivated && (currentMs - lastMouseMoveEventTimeMs > 300) && (currentMs - lastMouseMoveEventTimeMs < 600)) {
            const mx = lastMouseMoveEvent.layerX;
            const my = lastMouseMoveEvent.layerY;

            const fids = spatial_fids;
            const neighborIds = spatialIndexFix.search(mx - circleRadius, my - circleRadius, mx + circleRadius, my + circleRadius)
            const targetFids = neighborIds.map(idx => fids[idx]).filter(fid => ($sampleDefinition[fid].brushable && !$sampleDefinition[fid].committed) || fullBrushEnable);

            drawThumbnailFixations(thumbnailContext, targetFids, mx, my, circleRadius);
        }
    }


    function find_index(arr, val) {
        for (let idx = 0; idx < arr.length-1; idx++) {
            if (val >= arr[idx] && val < arr[idx+1])
                return idx;
        }
        return arr.length-1;
    }

    function circular_predicate_fix(cx, cy, radius, fid) {
        const px = connections[fid].src_x;
        const py = connections[fid].src_y;
        const distance = Math.sqrt(Math.pow(px - cx, 2) + Math.pow(py - cy, 2));
        return distance <= radius;
    }

    // TODO: The above methods expects fixation id, while this function expects sample index. 
    // We should resolve this is inconsistency!!
    function circular_predicate_samples(cx, cy, radius, idx) {
        const px = all_connections[idx].dst_x;
        const py = all_connections[idx].dst_y;
        const distance = Math.sqrt(Math.pow(px - cx, 2) + Math.pow(py - cy, 2));
        return distance <= radius;
    }

    function handleMouseEvent(e) {
        if (!lenseActivated) {
            return;
        }

        const mx = e.layerX;
        const my = e.layerY;
        const fids = spatial_fids;

        thumbnailContext.clearRect(0, 0, width, height);
        scatterContext.clearRect(0, 0, width, height);
        lineContext.clearRect(0, 0, width, height);

        drawFilledArc(lineContext, mx, my, circleRadius, lensMode ? '#8d0801' : '#01408d');

        if (!lensMode && spatialIndexFix) {
            const withinFixIndices = spatialIndexFix.search(mx - circleRadius, my - circleRadius, mx + circleRadius, my + circleRadius).filter(idx => selectedFids.includes(fids[idx]) || !enableSelection);
            const targetFids = withinFixIndices.map(idx => spatial_fids[idx]).filter(fid => circular_predicate_fix(mx, my, circleRadius, fid));

            drawScatter(scatterContext, targetFids, false);
            drawLines(lineContext, targetFids, lineWidth, lineOpacity);
        }

        if (lensMode && spatialIndexSamples) {
            const withinFixIndices = spatialIndexFix.search(mx - circleRadius, my - circleRadius, mx + circleRadius, my + circleRadius).filter(idx => circular_predicate_fix(mx, my, circleRadius, spatial_fids[idx]))
            const withinSamplesIndices = spatialIndexSamples.search(mx - circleRadius, my - circleRadius, mx + circleRadius, my + circleRadius).filter(idx => circular_predicate_samples(mx, my, circleRadius, idx))

            const originFixIndices = withinSamplesIndices.map(idx => find_index(index_ranges, idx));
            const originFixIndicesUn = [...new Set(originFixIndices)].filter(x => !withinFixIndices.includes(x));
            const originFixIds = originFixIndicesUn.map(idx => fids[idx]);

            const filteredIndices = withinSamplesIndices.filter((_, i) => !$sampleDefinition[fids[originFixIndices[i]]].committed && !withinFixIndices.includes(originFixIndices[i]));
            drawScatter(scatterContext, originFixIds, true);
            //drawLines(lineContext, originFixIds, lineWidth, lineOpacity);
            drawLines_2(lineContext, filteredIndices, lineWidth, lineOpacity);
        }

        lastMouseMoveEventTimeMs = Date.now();
        lastMouseMoveEvent = e;
    }       

    function handleMouseWheelEvent(e) {
        if (e.deltaY < 0) {
            circleRadius = Math.min(circleRadius + 10, 1000);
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
            lensMode = !lensMode;
            if (lastMouseMoveEvent)
                handleMouseEvent(lastMouseMoveEvent);
            e.stopPropagation()
            dispatch('lenseModeChanged', {'lenseMode': lensMode ? 'incoming' : 'outgoing'});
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

<div bind:clientWidth={width} bind:clientHeight={height} class="d-flex justify-content-center" style="width: 100%; height: 80vh; background-color: #24222a;" bind:this={container} on:mousemove={handleMouseEvent} on:mousewheel={handleMouseWheelEvent} >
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
