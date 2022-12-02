<script>
    import { createEventDispatcher, onMount } from "svelte";
    import { clusterDefinition, assignedLabels, subClusters} from './stores.js';
    import * as d3 from 'd3';

    export let width = 1100;
    export let height = 800;
    export let positions;
    export let confidence;
    export let filenames;
    export let approvedPoints;
    export let thumbnailIndices = [];

    export let showApproved = true;
    export let showUnapproved = true;

    let container;
    let brush_coords = [[0, 0], [0, 0]];
    const dispatch = createEventDispatcher();

    $: $clusterDefinition, drawEmbedding();
    $: thumbnailIndices, drawThumbnails();
    $: showApproved, drawEmbedding();
    $: showUnapproved, drawEmbedding();


    function drawThumbnails() {
        let x = d3.scaleLinear()
            .domain([0, 1])
            .range([ 0, width ]);

        let y = d3.scaleLinear()
            .domain([0, 1])
            .range([ height, 0]);

        let root = d3.select(container);
        root.selectAll("image").remove();

        if (Object.keys(thumbnailIndices).length > 0) {
            root
            .select("svg")
            .attr("width", width)
            .attr("height", height)
            .append("g")
            .selectAll("dot")
            .data(Object.keys(thumbnailIndices))
            .enter()
            .append("svg:image")
            .attr("x", function (d) { return x(positions[d][0]) - 15; } )
            .attr("y", function (d) { return y(positions[d][1]) - 15; } )
            .attr('width', 30)
            .attr('height', 30)
            .attr("xlink:href", function (d) {return "./thumbnails/" + filenames[d]; } )
        }
    }

    function drawEmbedding() {
        d3.select(container).select("svg").remove();
        let svg = d3.select(container)
        .append("svg")
            .attr("width", width)
            .attr("height", height)
            .attr("style", "outline: thin solid black;")   //This will do the job
            .append("g");
        /*
        let zoom = d3.zoom().on('zoom', handleZoom);
        function handleZoom(e) {
        svg.attr('transform', e.transform);
        }
        */

        let x = d3.scaleLinear()
            .domain([0, 1])
            .range([ 0, width ]);

        let y = d3.scaleLinear()
            .domain([0, 1])
            .range([ height, 0]);


        let approvedPositions = [];
        let approvedLabels = [];
        let notApprovedPositions = [];
        let notApprovedLabels = [];


        for (var idx = 0; idx < positions.length; idx++) {
            if (confidence[idx] > 0.9) {
                approvedPositions.push(positions[idx]);
                approvedLabels.push($assignedLabels[idx]);
            }
            else {
                notApprovedPositions.push(positions[idx]);
                notApprovedLabels.push($assignedLabels[idx]);
            }
        }

        var sym = d3.symbol().type(d3.symbolStar).size(20);
        let circles = svg.append('g');
        let circles2 = svg.append('g');

        if (showApproved) {
            circles = circles.selectAll("dot")
                .data(approvedPositions)
                .enter()
                .append("circle")
                .attr("cx", function (d) { return x(d[0]); } )
                .attr("cy", function (d) { return y(d[1]); } )
                .attr("r", 1.5)
                .style("opacity", .4)
                .data(approvedLabels)
                .style("fill", function(d){return $clusterDefinition[d].color})
        }


        if (showUnapproved) {
            circles2 =  circles2.selectAll("dot")
                .data(notApprovedPositions)
                .enter()
                .append("path")
                .attr("d", sym)
                .attr("transform", function (d) { return "translate(" + x(d[0]) + ", " + y(d[1]) + ")"})
                .style("opacity", 1.0)
                .data(notApprovedLabels)
                .style("fill", function(d){return $clusterDefinition[d].color})
        }

        let brush = d3.brush().on("end", highlightBrushedCircles);
        svg.append("g").call(brush);

        function highlightBrushedCircles(event) {
            if (event.selection != null) {
                brush_coords = d3.brushSelection(this);
                let indices = [];

                if (showApproved) {
                    circles.filter(function (d, i){
                        let cx = d3.select(this).attr("cx"),
                            cy = d3.select(this).attr("cy");
                        let brushed = isBrushed(brush_coords, cx, cy);
                        if (brushed) {
                            indices.push(i);
                        }
                        return brushed;
                    })
                    .attr("class", "selected");
                }

                if (showUnapproved) {
                    circles2.filter(function (d, i){
                        let translate = d3.select(this).attr("transform");
                        const xy = translate.slice(10, -1).split(",");
                        const cx = parseFloat(xy[0]);
                        const cy = parseFloat(xy[1]);
                        let brushed = isBrushed(brush_coords, cx, cy);
                        if (brushed) {
                            console.log(i);
                            indices.push(i + approvedPositions.length);
                        }
                        return brushed;
                    })
                    .attr("class", "selected");
                }

                $clusterDefinition['s'].assigned = indices;
                console.log(indices);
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
