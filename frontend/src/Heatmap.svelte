<script>
    import { onMount } from "svelte";
    import { clusterDefinition, sampleDefinition } from './stores.js';

    export let heatmapParam = {width: 800, height: 800};
    export let selectedFixations;

    let chartCanvas;
    let chartContext;

    function makeGaussKernel(dim){
        const GAUSSKERN = 6.0;
        var sigma = dim / GAUSSKERN;

        var sqrtSigmaPi2 = Math.sqrt(Math.PI*2.0)*sigma;
        var s2 = 2.0 * sigma * sigma;
        var sum = 0.0;
        
        var kernel = new Float32Array(dim - !(dim & 1)); // Make it odd number
        const half = parseInt(kernel.length / 2);
        for (var j = 0, i = -half; j < kernel.length; i++, j++) 
        {
            kernel[j] = Math.exp(-(i*i)/(s2)) / sqrtSigmaPi2;
            sum += kernel[j];
        }
        // Normalize the gaussian kernel to prevent image darkening/brightening
        for (var i = 0; i < dim; i++) {
            kernel[i] /= sum;
            //kernel[i] = 1 - Math.exp(-5*kernel[i]);
        }
        return kernel;
    }

    function get_label_assignement() {
        var assignment = {}
        for (const [label, group] of Object.entries($clusterDefinition)) {
            for (const fid of group.assigned) {
                assignment[fid] = label;
            }
        }
        return assignment;
    }

    function buildHeatmap(kernel_size, xscale, yscale) {

        const kernel_mask = makeGaussKernel(kernel_size);
        const ksh = parseInt(kernel_size / 2);

        const width = heatmapParam.width-kernel_size;
        const height = heatmapParam.height-kernel_size;

        const pixel_count = (width+kernel_size) * (height+kernel_size) * 4;
        const assignment = get_label_assignement();
        const shownFixations = Object.keys(selectedFixations).filter(fid => selectedFixations[fid]);

        let bufferData = new Float32Array(pixel_count);

        for (const fid of shownFixations) {
            const label = assignment[fid];
            const color = Array(parseInt($clusterDefinition[label].color.substr(1, 2), 16), 
                                parseInt($clusterDefinition[label].color.substr(3, 2), 16),
                                parseInt($clusterDefinition[label].color.substr(5, 2), 16), 
                                255);

            for (const xy of $sampleDefinition[fid].positions) {
                const xp = xscale(1-xy[0]) + ksh;
                const yp = yscale(xy[1]) + ksh;

                for (let kx = -ksh; kx < ksh+1; kx++) {
                    for (let ky = -ksh; ky < ksh+1; ky++) {
                        const pidx = ((xp+kx)+(yp+ky)*(width+kernel_size))*4;
                        const weight = kernel_mask[kx+ksh] * kernel_mask[ky+ksh];

                        bufferData[pidx+0] += color[0]*weight;
                        bufferData[pidx+1] += color[1]*weight;
                        bufferData[pidx+2] += color[2]*weight;
                        bufferData[pidx+3] += color[3]*weight;
                    }
                }
            }
        }

        let bufferImg = chartContext.createImageData(width+kernel_size, height+kernel_size);
        for (let pidx = 0; pidx < bufferImg.data.length; pidx++) {
            bufferImg.data[pidx] = bufferData[pidx];
        } 
        chartContext.clearRect(0, 0, width+kernel_size, height+kernel_size);
        chartContext.putImageData(bufferImg, 0, 0);
    }

    function removeElement(arr, element) {
        const index = arr.indexOf(element);
        if (index > -1) { // only splice array when item is found
            arr.splice(index, 1); // 2nd parameter means remove one item only
        }
        return arr;
    }

    $: if (chartContext) {
        fetch('http://127.0.0.1:5000/createHeatmap', {
            method: 'POST',
            headers: {
            'Content-Type': 'application/json',
            },
            body: JSON.stringify({
            'width': heatmapParam.width,
            'height': heatmapParam.height,
            'fixations': Object.keys(selectedFixations).filter(fid => selectedFixations[fid]),
            'ksize': 13,
            'labels': $clusterDefinition,
            }),
        })
        .then((response) => response.json())
        .then((data) => {
            const start = Date.now();
            buildHeatmap(9);
            const millis = Date.now() - start;
            console.log(`milliseconds elapsed = ${millis}`);
        })
    }

    onMount(function () {
        chartContext = chartCanvas.getContext('2d');
    });

</script>

<div class="d-flex justify-content-center" style="width: {heatmapParam.width}px; height: {heatmapParam.height}px">
    <canvas width={heatmapParam.width} height={heatmapParam.height} style="background-color: black; outline: thin solid black;" bind:this={chartCanvas}>
    </canvas>
</div>


<style>
  :global(rect.selection) {
    fill: transparent;
    stroke: gray;
    stroke-width: 1px;
  }
</style>
