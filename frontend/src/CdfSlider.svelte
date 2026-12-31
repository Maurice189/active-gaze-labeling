<script>
    import Chart from 'chart.js/auto';
    import DoubleRangeSlider from './DoubleRangeSlider.svelte';
    import * as d3 from 'd3';
    import { createEventDispatcher} from "svelte";

    export let values = [];
    export let binCount = 5;
    export let maxValue;

    $: thresholdRange = [scale(start), scale(end)];
    //$: scale = d3.scaleLinear().domain([0, 1]).range([0, maxValue]);
    $: scale = d3.scaleLinear().domain([0, 1]).range([0, d3.max(values)]);

    const dispatch = createEventDispatcher();
    const binning = d3.bin(binCount);

    let barChart;
    let chartCanvas;
    let start = 0;
    let end = 1.0;

    function cdf(bins) {
        let accumulated = [[0, 0]];
        for (const b of bins) {
            const last = accumulated.slice(-1);
            accumulated.push([b.x0, last[0][1] + b.length]);
        }
        return accumulated;
    }

    $: if (chartCanvas != undefined && values.length > 0) {
        const bins = binning(values);
        const accumulated = cdf(bins);


        let ctx = chartCanvas.getContext("2d"); 
        let gradient = ctx.createLinearGradient(0, 0, 0, 100);
        gradient.addColorStop(0, '#34a1ffff');   
        gradient.addColorStop(1, '#34a1ff00');

        let r1 = accumulated.filter(([x, y]) => x < thresholdRange[0]);
        if (r1.length === 0)
            r1 = [[0, 0]];
        const r2 = accumulated.filter(([x, y]) => (x >= r1[r1.length-1][0] && x <= thresholdRange[1]));
        const r3 = accumulated.filter(([x, y]) => x >= r2[r2.length-1][0]);

        let barData = {
            labels: accumulated.map(([x, y]) => x),
            datasets: [
                {
                    label: '0',
                    fill: true,
                    pointRadius: 0,
                    backgroundColor: '#eeeeee',
                    data: r1
                },
                {
                    label: '1',
                    fill: true,
                    pointRadius: 0,
                    backgroundColor: gradient,
                    data: r2
                },
                {
                    label: '2',
                    fill: true,
                    pointRadius: 0,
                    backgroundColor: '#eeeeee',
                    data: r3
                }
            ]
        };

        if (barChart)
            barChart.destroy();

        barChart = new Chart(chartCanvas,
        {
            type: 'line',
            data: barData,
            options: {
                animation: {
                    duration: 0
                },
                responsive: false,
                plugins: {
                    legend: {
                        display: false
                    },
                },
                tooltips: {
                    enabled: false
                },
                scales: {
                    x: {
                        display: false
                    },
                    y: {
                        display: false
                    }
                }
            }
        });
        dispatch('valueChanged', {values: thresholdRange});
    }

</script>

<div style="width: 100%; padding: 0em 2em 0em 2em;">
    <canvas style="width: 100%; height: 80px;" bind:this={chartCanvas}></canvas>
    <DoubleRangeSlider bind:start={start} bind:end={end} step={binning(values).length}/>
    <div style="display: flex; justify-content: space-between; margin-top: 10px; font-size: 15px; color: #888;">
        {#if values.length > 0}
        <span>{0}</span>
        <span>{d3.max(values).toFixed(2)}</span>
        {/if}
    </div>
    <span></span>
</div>