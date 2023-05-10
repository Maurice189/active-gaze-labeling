<script>
    import { createEventDispatcher, onMount } from "svelte";
    import { clusterDefinition, sampleDefinition, thumbnailSize} from './stores.js';
    import {buildHeatmap} from './Heatmap'
    import * as d3 from 'd3';

    export let width = 800;
    export let height = 800;
    export let thumbnailEntries = [];

    const sym = d3.symbol().type(d3.symbolStar).size(20);
    const dispatch = createEventDispatcher();

    let xscale;
    let yscale;
    let container;

    $: width, xscale = d3.scaleLinear()
        .domain([0, 1])
        .range([ 0, width ]);

    $: height, yscale = d3.scaleLinear()
        .domain([0, 1])
        .range([ height, 0]);

    onMount(function () {
        function isBrushed(brush_coords, cx, cy) {
            let x0 = brush_coords[0][0],
                x1 = brush_coords[1][0],
                y0 = brush_coords[0][1],
                y1 = brush_coords[1][1];
            return x0 <= cx && cx <= x1 && y0 <= cy && cy <= y1;
        }

        let svg = d3.select(container).select("svg");

        let zoom = d3.zoom().on('zoom', (e) => {
            d3.select(container).selectAll("g").attr('transform', e.transform);
        });

        let brush = d3.brush().on("end", function(e) {
            if (e.selection != null) {
                let brush_coords = d3.brushSelection(this);
                let fixation_ids = [];

                Object.entries($sampleDefinition).forEach(([fid,entry]) => {
                    const spx = xscale(entry.posx);
                    const spy = yscale(entry.posy);
                    let brushed = isBrushed(brush_coords, spx, spy);
                    if (brushed) {
                        fixation_ids.push(fid);
                    }
                    return brushed;
                });
                $clusterDefinition['s'].assigned = fixation_ids;
                dispatch('brushed');
            }
        });

        //svg.call(zoom);
        svg.append("g").call(brush);

        const noZoom = d3.zoom();
        const doc = d3.select(document);

        container.addEventListener('keyup', (e) => {
            console.log('OKAY');
        });

        container.addEventListener('keydown', (e) => {
            console.log('OKAY');
        });

        /*
        doc.on('keydown', () => {
            if (d3.event.key === "Shift") {
                console.log('OKAY');
                svg.call(noZoom);
            }
        })

        doc.on('keyup', () => {
            if (d3.event.key === "Shift") {
                console.log('OKAY');
                svg.append("g").call(brush);
            }
        })
        */
    });

    function onKeyDown(e) {
        let svg = d3.select(container).select("svg");
        console.log('down');
        if (e.keyCode === 13) {
            /*
            let zoom = d3.zoom().on('zoom', (e) => {
                console.log(e.transform);
                d3.select(container).selectAll("g").attr('transform', e.transform);
            });
            svg.call(zoom);
            */
        }
    }

    function onKeyUp(e) {
        let svg = d3.select(container).select("svg");
        console.log('up');
        if (e.keyCode === 13) {
            //const noZoom = d3.zoom();
            //svg.call(noZoom);
        }
    }


    function getTranslation(posx, posy) {
        return "translate(" + xscale(posx) + ", " + yscale(posy) + ")";
    }
</script>

<div class="d-flex justify-content-center" style="width: {width}px; height: {height}px" bind:this={container}>
    <svg width={width} height={height} style="outline: thin solid black;">
        <g>
        {#each Object.entries($sampleDefinition) as [fid, entry]}
            {#if entry.confidence > 0.9}
                <path 
                d={sym}
                transform={getTranslation(entry.posx, entry.posy)}
                opacity={1.0}
                fill="{entry.color}"
                />
            {:else}
                <circle 
                r={$clusterDefinition['s'].assigned.includes(fid) ? 2 : 1.5}
                transform={getTranslation(entry.posx, entry.posy)}
                opacity={$clusterDefinition['s'].assigned.includes(fid) ? 1.0: 0.8}
                fill="{$clusterDefinition[entry.label].color}"
                />
            {/if}
        {/each}
        </g>
        <g>
        {#each thumbnailEntries as entry, idx}
            <image x={xscale(entry.posx)-15} y={yscale(entry.posy)-15} width={30} height={30} xlink:href={"./thumbnails/" + $thumbnailSize + "/" + entry.filename}/>
        {/each}
        </g>
    </svg>
</div>



<style>
  :global(rect.selection) {
    fill: transparent;
    stroke: gray;
    stroke-width: 1px;
  }
</style>
