<script>
  import * as d3 from 'd3';
  import { onMount } from "svelte";

  export let values;
  export let thresholds;

  let width = 100;
  let height = 30;

  const count_less_than = (val, t) => val.map(x => (x <= t) ? 1 : 0).reduce((a, b) => a + b, 0);

  $: quantiles = thresholds.map(t => count_less_than(values, t));

  $: xscale = d3.scaleLinear()
    .domain([d3.min(thresholds), d3.max(thresholds)])
    .range([0, width]);

  $: yscale = d3.scaleLinear()
    .domain([d3.min(quantiles), d3.max(quantiles)])
    .range([0, height]);

  $: {
    console.log(thresholds);
    console.log(quantiles);
  }

  onMount(() => {
    /*
    d3.select("svg")
    .append("g").call(d3.axisLeft(yscale).ticks(3))
    .append("g").call(d3.axisBottom(xscale).ticks(3));
    */
  })

</script>

<svg width={width} height={height}>
    <rect style="fill: #88000022; stroke-width:1; stroke: #888888" x=0 y=0 width={width} height={height} ></rect>
    <g>
    {#each d3.range(values.length-1) as idx}
      <rect style="fill: #444444; stroke-width: 1;" x={xscale(thresholds[idx])} y={height-yscale(quantiles[idx])} width={xscale(thresholds[idx+1]) - xscale(thresholds[idx])} height={yscale(quantiles[idx])}></rect>
    {/each}
    </g>
</svg>

<style>
</style>