
<script>
    import { onMount } from "svelte";
    import {
    Badge,
    Spinner,
    Navbar,
    NavbarBrand,
    Nav,
    Dropdown,
    DropdownToggle,
    DropdownMenu,
    DropdownItem,
    Icon
    } from 'sveltestrap';

    import { clusterDefinition} from './stores.js';
    import { createEventDispatcher } from 'svelte';

    export let displayedCluster;
    export let awaitingPromise;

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
<NavbarBrand href="/"><Icon name="eye"/>  active gaze labeling</NavbarBrand>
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
            <DropdownItem on:click={(e) => dispatch('pullState', {'state': state.name})}>{state.name} <Badge pill color="primary">{Math.round(100 * state.loaded_prop, 2) + "%"}</Badge> </DropdownItem>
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
    </Nav>
</Navbar>

<style>
  :global(.selected) {
    opacity: 1 !important;
    stroke: black;
    stroke-width: 1px;
  }
</style>
