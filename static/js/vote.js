(function () {
  const form = document.getElementById("vote-form");
  const resultsEl = document.getElementById("poll-results");
  const errorEl = document.getElementById("vote-error");
  const statusEl = document.getElementById("vote-status");
  const submitBtn = document.getElementById("vote-submit-btn");

  if (!form || !resultsEl) {
    return;
  }

  function clearElement(el) {
    while (el.firstChild) {
      el.removeChild(el.firstChild);
    }
  }

  function showError(message) {
    if (!errorEl) {
      return;
    }
    errorEl.textContent = message;
    errorEl.hidden = false;
  }

  function hideError() {
    if (!errorEl) {
      return;
    }
    errorEl.textContent = "";
    errorEl.hidden = true;
  }

  function setStatus(message) {
    if (statusEl) {
      statusEl.textContent = message;
    }
  }

  function renderResults(results, totalVotes) {
    clearElement(resultsEl);

    const heading = document.createElement("p");
    heading.className = "muted results-note";
    heading.textContent = "Sonuçlar";
    resultsEl.appendChild(heading);

    const list = document.createElement("ul");
    list.className = "result-list";

    const fills = [];

    results.forEach(function (item) {
      const li = document.createElement("li");
      li.className = "result-item" + (item.is_selected ? " is-selected" : "");
      const pos = Number(item.position);
      if (pos >= 1 && pos <= 5) {
        li.dataset.position = String(pos);
      }

      const fill = document.createElement("div");
      fill.className = "result-fill";
      const safePercent = Math.max(0, Math.min(100, Number(item.percent) || 0));
      // Start at 0% so CSS transition animates cleanly after voting
      fill.style.width = "0%";
      fills.push({ el: fill, percent: safePercent });
      li.appendChild(fill);

      const content = document.createElement("div");
      content.className = "result-content";

      const textSpan = document.createElement("span");
      textSpan.className = "result-text";
      if (item.is_selected) {
        const check = document.createElement("span");
        check.className = "result-check";
        check.setAttribute("aria-hidden", "true");
        check.textContent = "✓";
        textSpan.appendChild(check);

        const srOnly = document.createElement("span");
        srOnly.className = "visually-hidden";
        srOnly.textContent = "Senin seçimin: ";
        textSpan.appendChild(srOnly);
      }
      const labelSpan = document.createElement("span");
      labelSpan.textContent = String(item.text);
      textSpan.appendChild(labelSpan);
      content.appendChild(textSpan);

      const statsSpan = document.createElement("span");
      statsSpan.className = "result-stats";
      statsSpan.textContent = "%" + safePercent + " (" + Number(item.votes) + " oy)";
      content.appendChild(statsSpan);

      li.appendChild(content);
      list.appendChild(li);
    });

    resultsEl.appendChild(list);

    const total = document.createElement("p");
    total.className = "total-votes muted";
    total.textContent = "Toplam " + Number(totalVotes) + " oy";
    resultsEl.appendChild(total);

    resultsEl.hidden = false;

    const prefersReduced =
      window.matchMedia &&
      window.matchMedia("(prefers-reduced-motion: reduce)").matches;

    if (prefersReduced) {
      fills.forEach(function (entry) {
        entry.el.style.width = entry.percent + "%";
      });
    } else {
      window.requestAnimationFrame(function () {
        window.requestAnimationFrame(function () {
          fills.forEach(function (entry) {
            entry.el.style.width = entry.percent + "%";
          });
        });
      });
    }
  }

  form.addEventListener("submit", function (event) {
    event.preventDefault();
    hideError();

    const checked = form.querySelector("input[name='option']:checked");
    if (!checked) {
      showError("Lütfen bir seçenek seç.");
      if (errorEl) {
        errorEl.focus();
      }
      return;
    }

    const csrfInput = form.querySelector("input[name='csrfmiddlewaretoken']");
    const csrfToken = csrfInput ? csrfInput.value : "";

    if (submitBtn) {
      submitBtn.disabled = true;
    }

    const formData = new FormData(form);

    fetch(form.action, {
      method: "POST",
      headers: {
        Accept: "application/json",
        "X-CSRFToken": csrfToken,
      },
      body: formData,
      credentials: "same-origin",
    })
      .then(function (response) {
        return response.json().then(function (data) {
          return { status: response.status, data: data };
        });
      })
      .then(function (result) {
        const data = result.data;
        if (result.status === 200 && data.ok) {
          form.hidden = true;
          renderResults(data.results, data.total_votes);
          setStatus("Oyun kaydedildi. Toplam " + Number(data.total_votes) + " oy.");
          // The form disappears, so move keyboard/screen-reader focus to the results.
          resultsEl.focus();
          return;
        }
        if (result.status === 409 && Array.isArray(data.results)) {
          form.hidden = true;
          renderResults(data.results, data.total_votes);
          showError(data.error || "Bu ankete zaten oy verdin.");
          if (errorEl) {
            errorEl.focus();
          }
          return;
        }
        showError(data.error || "Oy gönderilemedi. Lütfen tekrar dene.");
        if (errorEl) {
          errorEl.focus();
        }
      })
      .catch(function () {
        showError("Bağlantı hatası oluştu. Lütfen tekrar dene.");
        if (errorEl) {
          errorEl.focus();
        }
      })
      .finally(function () {
        if (submitBtn) {
          submitBtn.disabled = false;
        }
      });
  });
})();
