
<script>
    import { onMount } from "svelte";
    import { Col, Container, Row } from 'sveltestrap';
    import {
      Badge, Label
    } from 'sveltestrap';

    import {thumbnailSize} from './stores.js';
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
                                 {symmetryFactor: .5, widthToLengthRatio: 1.1})
                                 .draw();
        };
        img.src = "./thumbnails/" + $thumbnailSize + "/" + entry.filename;
    }

</script>


<div style="opacity: {enabled ? 1.0 : 0.25}; width: {size}px; height: {size}px;">
  <canvas style="" bind:this={canvas} width={size} height={size}>
  </canvas> 
  <!--
  <Row class="g-0">
    <canvas style="" bind:this={canvas} width={size} height={size}>
    </canvas> 
  </Row>
  <Row class="g-0">
    <span style="background-color: #333333; color: white; font-size: 11px;">Pred: <b>{maxLabel}</b></span>
  </Row>
  -->
</div>


<!--
<Card class="mb-3">
  <CardHeader>
    <CardTitle>{entry.filename}</CardTitle>
  </CardHeader>
  <CardBody>
  </CardBody>
  <CardFooter>Footer</CardFooter>
</Card>
-->

    <!--
    <CardSubtitle>Card subtitle</CardSubtitle>
    <CardText>
      Some quick example text to build on the card title and make up the bulk of
      the card's content.
    </CardText>
    -->


<style>
</style>
