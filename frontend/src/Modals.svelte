<script>
  import {
    Button,
    Modal,
    Input,
    InputGroup,
    ModalFooter, ModalBody, ModalHeader, Icon, InputGroupText
  } from 'sveltestrap';

  import {createEventDispatcher} from 'svelte';
  import {clusterDefinition} from './stores.js';

  const dispatch = createEventDispatcher();
  export let modalInput = {modal: "none", cluster: "s"};
  let clusterName = "";
  let colorRGB = '#000000';

  function closeModal(data, canceled) {
    dispatch('closed', {'modal': modalInput.modal, 'data': data, 'canceled': canceled});
    modalInput.modal = "none";
  }

</script>


<!--
<Alert color="primary" isOpen={alertVisible} toggle={() => (alertVisible = false)}>
  I can be controlled via <code>isOpen</code> and <code>toggle</code>.
</Alert>
-->

<Modal isOpen={modalInput.modal !== "none"} toggle={closeModal}>
  {#if modalInput.modal === "rename"}
    <ModalHeader toggle={closeModal}>Rename group</ModalHeader>
    <ModalBody>
    <form on:submit|preventDefault={(e) => console.log(e)}>
        <InputGroup>
            <Input bind:value={clusterName} placeholder={$clusterDefinition[modalInput.cluster].name} />
            <Button color="primary" on:click={(e) => closeModal({'name': clusterName}, false)}>Confirm</Button>
            <Button color="secondary" on:click={(e) => closeModal({'name': clusterName}, true)}>Cancel</Button>
        </InputGroup>
    </form>
    </ModalBody>
    <ModalFooter>
    </ModalFooter>
  {:else if modalInput.modal === "delete"}
    <ModalHeader toggle={closeModal}>Confirm delete</ModalHeader>
    <ModalBody>
      Are you sure you want to remove label: "{$clusterDefinition[modalInput.cluster].name}"?
    </ModalBody>
    <ModalFooter>
      <Button color="primary" on:click={(e) => closeModal({}, false)}>Confirm</Button>
      <Button color="secondary" on:click={(e) => closeModal({}, true)}>Cancel</Button>
    </ModalFooter>
  {:else if modalInput.modal === "new"}
    <ModalHeader toggle={closeModal}>
      <Icon name="sticky"/>
      Create new label: "<i>{clusterName}</i>"
    </ModalHeader>
    <ModalBody>
        <InputGroup>
          <InputGroupText>Name</InputGroupText>
          <Input bind:value={clusterName} placeholder={"name"} />
        </InputGroup>
        <br />
        <InputGroup style="width: 200px;">
          <InputGroupText>Color</InputGroupText>
          <Input
            bind:value={colorRGB}
            type="color"
            name="color"
            id="exampleColor"
            placeholder="color placeholder"
          />
        </InputGroup>
    </ModalBody>
    <ModalFooter>
      <Button color="primary" on:click={(e) => closeModal({'name': clusterName, 'color': colorRGB}, false)}>Confirm</Button>
      <Button color="secondary" on:click={(e) => closeModal({}, true)}>Cancel</Button>
    </ModalFooter>
  {/if}
</Modal>