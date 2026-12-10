<script lang="ts">
  let status = $state('Verbinde …');

  fetch('/api/health')
    .then((r) => r.json())
    .then((h: { ok: boolean; gpu: string }) => (status = `Server bereit (${h.gpu})`))
    .catch(() => (status = 'Server nicht erreichbar'));
</script>

<main>
  <h1>printsheet</h1>
  <p>{status}</p>
</main>
