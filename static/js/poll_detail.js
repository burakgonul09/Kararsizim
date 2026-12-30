(function () {
  const copyButton = document.getElementById("copy-link-btn");
  const statusEl = document.getElementById("copy-link-status");

  if (!copyButton) {
    return;
  }

  function showStatus(text) {
    if (statusEl) {
      statusEl.textContent = text;
    }
  }

  copyButton.addEventListener("click", function () {
    const url = copyButton.dataset.copyUrl;
    if (!url) {
      return;
    }

    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(url).then(
        function () {
          showStatus("Bağlantı kopyalandı.");
        },
        function () {
          showStatus("Bağlantı kopyalanamadı. Adres çubuğundan kopyalayabilirsin.");
        }
      );
    } else {
      showStatus("Tarayıcın otomatik kopyalamayı desteklemiyor.");
    }
  });
})();
