
<script>
    import { onMount } from "svelte";
    import {
    Badge,
    Spinner,
    Button,
    Navbar,
    NavbarBrand,
    Nav,
    Dropdown,
    DropdownToggle,
    DropdownMenu,
    DropdownItem,
    Input,
    InputGroup,
    } from 'sveltestrap';
    import { clusterDefinition} from './stores.js';
    import { createEventDispatcher } from 'svelte';

    export let displayedCluster;
    export let awaitingPromise;
    export let awaitingFetchedSamples = false;
    export let awaitingTransform = false;
    export let awaitingTraining = false;
    export let awaitingClassify = false;

    let chunkSize = 100;
    const dispatch = createEventDispatcher();

  async function fetchStateFiles() {
    const response = await self.fetch('./state/list');
    if (response.ok) {
    return response.json();
    } else {
        throw new Error();
    }
  }

  async function fetchTransforms() {
    const response = await self.fetch('./transforms/list');
    if (response.ok) {
    return response.json();
    } else {
        throw new Error();
    }
  }

  async function fetchClassifiers() {
    const response = await self.fetch('./classifiers/list');
    if (response.ok) {
    return response.json();
    } else {
        throw new Error();
    }
  }

</script>

<Navbar color="dark" dark expand="md">
<NavbarBrand href="/">active gaze labeling</NavbarBrand>
{#if awaitingPromise}
    <Spinner color="light" type="grow" size="sm" inNavbar/>
{/if}
    <Nav class="me-auto" navbar>
    {#if displayedCluster in $clusterDefinition}
        <Dropdown nav inNavbar>
        <DropdownToggle nav caret>
            Actions on 
                <Badge rounded pill color="primary" style="background-color: {$clusterDefinition[displayedCluster].color}!important;">{$clusterDefinition[displayedCluster].assigned.length}</Badge>
                {$clusterDefinition[displayedCluster].name}
        </DropdownToggle>
        <DropdownMenu>
            <DropdownItem header>Actions</DropdownItem>
            <DropdownItem on:click={(e) => dispatch('rename')} disabled={displayedCluster === "s"}>Rename</DropdownItem>
            <DropdownItem on:click={(e) => dispatch('delete')} disabled={displayedCluster === "s"}>Delete</DropdownItem>
        </DropdownMenu>
        </Dropdown>
    {/if}
    <Dropdown nav inNavbar>
    <DropdownToggle nav caret>Synchronize</DropdownToggle>
    <DropdownMenu end>
        <DropdownItem on:click={() => dispatch('sendCurrentState')}>Push current state</DropdownItem>
        <DropdownItem divider />
        {#await fetchStateFiles()}
            <DropdownItem header>Pull state [await server response]</DropdownItem>
        {:then dataOut}
            <DropdownItem header>Pull state from server</DropdownItem>
        {#each dataOut['states'] as state}
            <DropdownItem on:click={(e) => dispatch('pullState', {'state': state})}>{state}</DropdownItem>
        {/each}
        {/await}
        <DropdownItem divider />
        {#await fetchTransforms()}
            <DropdownItem header>Load transforms [await server response]</DropdownItem>
        {:then dataOut}
            <DropdownItem header>Load transform</DropdownItem>
        {#each dataOut['transforms'] as transform}
            <DropdownItem on:click={(e) => dispatch('loadTransform', {'transform': transform})}>{transform}</DropdownItem>
        {/each}
        {/await}
        <DropdownItem divider />
        {#await fetchClassifiers()}
            <DropdownItem header>Load classifier [await server response]</DropdownItem>
        {:then dataOut}
            <DropdownItem header>Load classifier</DropdownItem>
        {#each dataOut['classifiers'] as classifier}
            <DropdownItem on:click={(e) => dispatch('loadClassifier', {'classifier': classifier})}>{classifier}</DropdownItem>
        {/each}
        {/await}
    </DropdownMenu>
    </Dropdown>
        <Dropdown nav inNavbar>
        <DropdownToggle nav caret>
            Pipeline
        </DropdownToggle>
        <DropdownMenu>
            <DropdownItem on:click={(e) => dispatch('requestEmbedding')}>Create 2D Embedding</DropdownItem>
            <DropdownItem on:click={(e) => dispatch('requestPredictLabels')}>Predict labels on unassigned</DropdownItem>
            <DropdownItem on:click={(e) => dispatch('requestCreateHeatmap')}>Build Heatmap</DropdownItem>
        </DropdownMenu>
        </Dropdown>
    </Nav>
    <Nav class="ms-auto" navbar>
    <InputGroup size="sm">
    <Button disabled={awaitingFetchedSamples} on:click={(e) => dispatch('requestTrainClassifier', {})}>
        {#if awaitingTraining}
        <Spinner color="light" size="sm"/>
        {/if}
        Train Classifier
    </Button>

    <Button disabled={awaitingFetchedSamples} on:click={(e) => dispatch('requestClassifyUnlabeled', {})}>
        {#if awaitingClassify}
        <Spinner color="light" size="sm"/>
        {/if}
        {#if 'u' in $clusterDefinition}
            Classifiy <u>{$clusterDefinition['u'].assigned.length}</u> unlabeled instances
        {:else}
            No unlabeled instances to classify
        {/if}
    </Button>

    <Button disabled={awaitingFetchedSamples} on:click={(e) => dispatch('requestFitTransform', {})}>
        {#if awaitingTransform}
        <Spinner color="light" size="sm"/>
        {/if}
        Fit Transform
    </Button>
    <Button disabled={awaitingFetchedSamples} on:click={(e) => dispatch('requestRecordings', {size: chunkSize})}>
        {#if awaitingFetchedSamples}
        <Spinner color="light" size="sm"/>
        {/if}
        Load recordings
    </Button>
    <Input
    type="number"
    name="number"
    id="exampleNumber"
    placeholder="sample size"
    bind:value={chunkSize}
    />
    </InputGroup>
</Nav>
</Navbar>

<style>
  :global(.selected) {
    opacity: 1 !important;
    stroke: black;
    stroke-width: 1px;
  }
</style>
