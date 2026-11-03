<template>
  <div class="content-main">
    <slot />
  </div>
</template>

<style scoped>
.content-main {
  flex: 1;
  width: 100%;
  min-width: 0;
  overflow-y: auto;
  box-sizing: border-box;
  border: 1px solid var(--border);
  border-radius: 10px;
}
</style>
