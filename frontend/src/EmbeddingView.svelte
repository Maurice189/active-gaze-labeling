<script>
    import { createEventDispatcher, onMount } from "svelte";
    import { clusterDefinition, sampleDefinition, thumbnailSize} from './stores.js';
    import * as d3 from 'd3';

    export let width = 1100;
    export let height = 800;
    export let thumbnailEntries = [];

    let container;
    let brush_coords = [[0, 0], [0, 0]];
    const dispatch = createEventDispatcher();

    $: $clusterDefinition, drawEmbedding();
    $: thumbnailEntries, drawThumbnails();
    $: thumbnailSize, drawThumbnails();

    function drawThumbnails() {
        console.log("drawThumbnails: ", thumbnailEntries);
        let x = d3.scaleLinear()
            .domain([0, 1])
            .range([ 0, width ]);

        let y = d3.scaleLinear()
            .domain([0, 1])
            .range([ height, 0]);

        let root = d3.select(container);
        root.selectAll("image").remove();

        root
        .select("svg")
        .append("g")
        .attr("width", width)
        .attr("height", height)
        .selectAll("dot")
        .data(thumbnailEntries)
        .enter()
        .append("svg:image")
        .attr("x", function (d) { return x(d.posx) - 15; } )
        .attr("y", function (d) { return y(d.posy) - 15; } )
        .attr('width', 30)
        .attr('height', 30)
        .attr("xlink:href", function (d) {return "./thumbnails/" + $thumbnailSize + "/" + d.filename} )


        let svg = d3.select(container).selectAll("g");
        let zoom = d3.zoom().on('zoom', handleZoom);
            function handleZoom(e) {
            svg.attr('transform', e.transform);
        }
        d3.select(container).select("svg").call(zoom);
    }

    function drawEmbedding() {
        d3.select(container).select("svg").remove();
        let svg = d3.select(container)
        .append("svg")
            .attr("width", width)
            .attr("height", height)
            .attr("style", "outline: thin solid black;");

        let x = d3.scaleLinear()
            .domain([0, 1])
            .range([ 0, width ]);

        let y = d3.scaleLinear()
            .domain([0, 1])
            .range([ height, 0]);


        var sym = d3.symbol().type(d3.symbolStar).size(20);
        let circles = svg.append('g');

        circles = circles.selectAll("dot")
            .data($sampleDefinition)
            .enter()
            .filter(s => s.confidence > 0.9)
            .append("path")
            .attr("d", sym)
            .attr("transform", function (s) { return "translate(" + x(s.posx) + ", " + y(s.posy) + ")"})
            .style("opacity", 1.0)
            .style("fill", function(s){return s.color})
            .data($sampleDefinition)
            .enter()
            .filter(s => s.confidence < 0.9)
            .append("circle")
            .attr("transform", function (s) { return "translate(" + x(s.posx) + ", " + y(s.posy) + ")"})
            .attr("r", 1.5)
            .style("opacity", .4)
            .style("fill", function(s){return s.color})


        let brush = d3.brush().on("end", highlightBrushedCircles);
        svg.append("g").call(brush);

        function highlightBrushedCircles(event) {
            if (event.selection != null) {
                brush_coords = d3.brushSelection(this);
                let indices = [];
                circles.filter(function (d, i){
                    let translate = d3.select(this).attr("transform");
                    const xy = translate.slice(10, -1).split(",");
                    const cx = parseFloat(xy[0]);
                    const cy = parseFloat(xy[1]);
                    let brushed = isBrushed(brush_coords, cx, cy);
                    if (brushed) {
                        indices.push(i);
                    }
                    return brushed;
                })
                .attr("class", "selected");
                $clusterDefinition['s'].assigned = indices;
                dispatch('brushed');
            }
        }

        function isBrushed(brush_coords, cx, cy) {
            let x0 = brush_coords[0][0],
                x1 = brush_coords[1][0],
                y0 = brush_coords[0][1],
                y1 = brush_coords[1][1];
            return x0 <= cx && cx <= x1 && y0 <= cy && cy <= y1;
        }
    }

    onMount(function () {
        drawEmbedding();
    });
</script>

<div class="d-flex justify-content-center" style="width: {width}px; height: {height}px" bind:this={container}>
    <svg width={width} height={height} style="outline: thin solid black;"></svg>
</div>


<style>
  :global(.selected) {
    opacity: 1 !important;
    stroke: black;
    stroke-width: 1px;
  }
</style>
