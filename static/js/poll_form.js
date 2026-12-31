(function () {
  const form = document.getElementById("poll-form");
  const container = document.getElementById("options-container");
  const addButton = document.getElementById("add-option-btn");

  if (!form || !container || !addButton) {
    return;
  }

  const minOptions = parseInt(form.dataset.minOptions, 10) || 2;
  const maxOptions = parseInt(form.dataset.maxOptions, 10) || 5;

  function getRows() {
    return Array.from(container.querySelectorAll("[data-option-row]"));
  }

  function getVisibleRows() {
    return getRows().filter(function (row) {
      return !row.hidden;
    });
  }

  function updateUI() {
    const visibleRows = getVisibleRows();
    visibleRows.forEach(function (row, index) {
      const num = index + 1;
      row.dataset.position = String(num);
      const input = row.querySelector("input");
      const label = row.querySelector("label");
      const removeButton = row.querySelector("[data-remove-option]");

      if (input) {
        input.placeholder = num + ". seçenek";
        input.disabled = false;
      }
      if (label) {
        label.textContent = num + ". seçenek";
      }
      if (removeButton) {
        removeButton.hidden = visibleRows.length <= minOptions;
        removeButton.setAttribute("aria-label", num + ". seçeneği kaldır");
      }
    });

    getRows()
      .filter(function (row) {
        return row.hidden;
      })
      .forEach(function (row) {
        const input = row.querySelector("input");
        if (input) {
          input.disabled = true;
        }
      });

    addButton.hidden = visibleRows.length >= maxOptions;
  }

  // Collapse trailing empty rows beyond minOptions on initial load
  const initialRows = getRows();
  let lastFilledIndex = -1;
  initialRows.forEach(function (row, index) {
    const input = row.querySelector("input");
    if (input && input.value.trim() !== "") {
      lastFilledIndex = index;
    }
  });
  const keepCount = Math.max(minOptions, lastFilledIndex + 1);
  initialRows.forEach(function (row, index) {
    if (index >= keepCount) {
      row.hidden = true;
    }
  });

  addButton.addEventListener("click", function () {
    const nextHidden = getRows().find(function (row) {
      return row.hidden;
    });
    if (!nextHidden) {
      return;
    }
    nextHidden.hidden = false;
    updateUI();
    const input = nextHidden.querySelector("input");
    if (input) {
      input.focus();
    }
  });

  container.addEventListener("click", function (event) {
    const removeButton = event.target.closest("[data-remove-option]");
    if (!removeButton) {
      return;
    }
    if (getVisibleRows().length <= minOptions) {
      return;
    }
    const row = removeButton.closest("[data-option-row]");
    if (!row) {
      return;
    }
    const input = row.querySelector("input");
    if (input) {
      input.value = "";
    }
    row.hidden = true;
    // Move hidden row to the end so visible rows remain cleanly ordered
    container.appendChild(row);
    updateUI();
  });

  updateUI();
})();
