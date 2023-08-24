
<script>
    import {Flower} from './FlowerGlyph'

    export let entry;
    export let size;
    export let enabled;

    let canvas;

    $: if (canvas) {
        let ctx = canvas.getContext("2d");
        const img = new Image();

        img.onload = () => {
            new Flower(ctx, img, parseInt(size/2), 
                                 parseInt(size/2), 
                                 parseInt(size/2), 
                                 entry.flowerData, 
                                 {symmetryFactor: .5, widthToLengthRatio: 1.1, color: "light"})
                                 .draw();
        };
        img.src="./overlays/" + entry.idx + ".png"
    }
</script>


<div style="opacity: {enabled ? 1.0 : 0.25}; width: {size}px; height: {size}px;">
  <canvas style="" bind:this={canvas} width={size} height={size}></canvas> 
</div>