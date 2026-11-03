<template>
  <main class="content-area">
    <BreadcrumbBar />
    <ContentMain>
      <router-view />
    </ContentMain>
  </main>
</template>

<script setup>
import BreadcrumbBar from './BreadcrumbBar.vue'
import ContentMain from './ContentMain.vue'
</script>

<style scoped>
.content-area {
  flex: 1;
  display: flex;
  flex-direction: column;
  justify-content: flex-start;
  align-items: flex-start;
  min-height: 0;
  min-width: 0;
  padding: 0 20px 20px 20px;
  box-sizing: border-box;
}
</style>
