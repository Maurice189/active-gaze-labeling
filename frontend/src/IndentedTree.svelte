
<script>
    import * as d3 from 'd3';
    import { createEventDispatcher, onMount } from "svelte";

    export let data;
    export let filenames;
    let container;

    onMount(function () {
        buildTree();
    });


    function buildTree() {
        let i = 0; 
        const root = d3.hierarchy(data).eachBefore(d => d.index = i++);

        const nodes = root.descendants();
        const format = d3.format(",")
        const nodeSize = 17;
        const width = 400;

        const columns = [
        {
            label: "Size", 
            value: d => d.value, 
            format, 
            x: 280
        },
        {
            label: "Count", 
            value: d => d.children ? 0 : 1, 
            format: (value, d) => d.children ? format(value) : "-", 
            x: 340
        }
        ]

        const svg = d3.select(container)
            .append("svg")
            .attr("viewBox", [-nodeSize / 2, -nodeSize * 3 / 2, width, (nodes.length + 1) * nodeSize])
            .attr("font-family", "sans-serif")
            .attr("font-size", 10)
            .style("overflow", "visible");

        const link = svg.append("g")
            .attr("fill", "none")
            .attr("stroke", "#999")
            .selectAll("path")
            .data(root.links())
            .join("path")
            .attr("d", d => `
                M${d.source.depth * nodeSize},${d.source.index * nodeSize}
                V${d.target.index * nodeSize}
                h${nodeSize}
            `);

        const node = svg.append("g")
            .selectAll("g")
            .data(nodes)
            .join("g")
            .attr("transform", d => `translate(0,${d.index * nodeSize})`);

        node.append("circle")
            .attr("cx", d => d.depth * nodeSize)
            .attr("r", 2.5)
            .attr("fill", d => d.children ? null : "#999");

        node.append("svg:image")
        .data(nodes)
        .enter()
        .attr("x", function (d) { return x(positions[d][0]) - 15; } )
        .attr("y", function (d) { return y(positions[d][1]) - 15; } )
        .attr('width', 30)
        .attr('height', 30)
        .attr("xlink:href", function (d) { return "./thumbnails/" + filenames[d]; } )

        node.append("text")
            .attr("dy", "0.32em")
            .attr("x", d => d.depth * nodeSize + 6)
            .text(d => d.data.name);

        node.append("title")
            .text(d => d.ancestors().reverse().map(d => d.data.name).join("/"));

        for (const {label, value, format, x} of columns) {
            svg.append("text")
                .attr("dy", "0.32em")
                .attr("y", -nodeSize)
                .attr("x", x)
                .attr("text-anchor", "end")
                .attr("font-weight", "bold")
                .text(label);

            node.append("text")
                .attr("dy", "0.32em")
                .attr("x", x)
                .attr("text-anchor", "end")
                .attr("fill", d => d.children ? null : "#555")
            .data(root.copy().sum(value).descendants())
                .text(d => format(d.value, d));
        }
    
        return svg.node();

    }


</script>

<svelte:head>
  <link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/bootstrap@5.1.3/dist/css/bootstrap.min.css">
</svelte:head>


<div bind:this={container}></div>