<script>
  import * as d3 from 'd3';
  import { onMount } from "svelte";

  export let values;
  export let height = 30;
  export let width = 10;

  $: x_scale = d3.scaleLinear()
    .domain([d3.min(values), d3.max(values)])
    .range([0, width]);

  $: y_scale = d3.scaleLinear()
    .domain([0, values.length])
    .range([0, height]);

  $: color_scale = d3.scaleLinear()
    //.domain([d3.min(values), d3.max(values)])
    .domain([-30, 30])
    .range([0, 1]);

  onMount(() => {
    console.log(values);
  })

</script>



<div>
<svg width={width} height={height}>
    <rect style="fill: #88000022; stroke-width:1; stroke: #888888" x=0 y=0 width={width} height={height} ></rect>
    <g>
    {#each values as val, idx}
    <!--
      <rect style="fill: #444444; stroke-width: 1;" x={width - x_scale(val)} y={y_scale(idx)} width={x_scale(val)} height={y_scale(idx+1) - y_scale(idx)}></rect>
    -->
      <rect style="fill: {d3.interpolateTurbo(color_scale(val))}; stroke-width: 0.5; stroke: #ffffff" x={0} y={y_scale(idx)} width={width} height={y_scale(idx+1) - y_scale(idx)}></rect>
    {/each}
    </g>
</svg>
</div>

<style>
</style>