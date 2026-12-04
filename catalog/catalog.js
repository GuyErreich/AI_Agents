(function () {
  document.documentElement.classList.add("js");

  var cards = Array.prototype.slice.call(document.querySelectorAll(".card"));
  var details = Array.prototype.slice.call(document.querySelectorAll(".detail"));
  var shelves = Array.prototype.slice.call(document.querySelectorAll(".shelf"));
  var form = document.getElementById("find-form");
  var input = document.getElementById("find-input");
  var radios = Array.prototype.slice.call(
    document.querySelectorAll('input[name="kind"]')
  );
  var emptyState = document.getElementById("empty-state");
  var emptyQuery = document.getElementById("empty-query");
  var clearButton = document.getElementById("clear-search");
  var dialog = document.getElementById("panel");
  var panelBody = document.getElementById("panel-body");
  var closeButton = document.getElementById("panel-close");
  if (!cards.length || !details.length || !dialog) {
    return;
  }

  var reduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  var lastCard = null;
  var closing = false;

  function detailFor(card) {
    var slug = card.getAttribute("data-plugin");
    return details.filter(function (section) {
      return section.id === slug;
    })[0];
  }

  function kindText(detail, kind) {
    var groups = detail.querySelectorAll("dl[data-kind]");
    var parts = [];
    Array.prototype.forEach.call(groups, function (dl) {
      if (kind === "all" || dl.getAttribute("data-kind") === kind) {
        parts.push(dl.textContent);
      }
    });
    return parts.join(" ").toLowerCase();
  }

  function countSupplyMatches(detail, kind, query) {
    if (!detail) {
      return 0;
    }
    var groups = Array.prototype.slice.call(
      detail.querySelectorAll("dl[data-kind]")
    );
    var count = 0;
    groups.forEach(function (dl) {
      if (kind !== "all" && dl.getAttribute("data-kind") !== kind) {
        return;
      }
      var dts = Array.prototype.slice.call(dl.querySelectorAll("dt"));
      var dds = Array.prototype.slice.call(dl.querySelectorAll("dd"));
      dts.forEach(function (dt, i) {
        var name = dt.textContent.toLowerCase();
        var desc = dds[i] ? dds[i].textContent.toLowerCase() : "";
        if (name.indexOf(query) !== -1 || desc.indexOf(query) !== -1) {
          count += 1;
        }
      });
    });
    return count;
  }

  function currentKind() {
    var checked = radios.filter(function (radio) {
      return radio.checked;
    })[0];
    return checked ? checked.value : "all";
  }

  function applyFilter() {
    var query = input.value.trim().toLowerCase();
    var kind = currentKind();
    var visible = 0;
    cards.forEach(function (card) {
      var detail = detailFor(card);
      var nameText = card.textContent.toLowerCase();
      var nameMatch = !query || nameText.indexOf(query) !== -1;
      var supplyCount = query ? countSupplyMatches(detail, kind, query) : 0;
      var show = !query && kind === "all" ? true : nameMatch || supplyCount > 0;
      card.closest("li").hidden = !show;
      var note = card.querySelector(".card-match");
      if (note) {
        if (show && supplyCount > 0) {
          note.hidden = false;
          note.textContent =
            supplyCount + (supplyCount === 1 ? " match" : " matches");
        } else {
          note.hidden = true;
          note.textContent = "";
        }
      }
      if (show) {
        visible += 1;
      }
    });
    shelves.forEach(function (shelf) {
      var anyVisible = Array.prototype.some.call(
        shelf.querySelectorAll(".card"),
        function (card) {
          return !card.closest("li").hidden;
        }
      );
      shelf.hidden = !anyVisible;
    });
    if (visible === 0) {
      emptyQuery.textContent =
        query || (kind !== "all" ? kind : "these filters");
      emptyState.hidden = false;
    } else {
      emptyState.hidden = true;
    }
  }

  if (form) {
    input.addEventListener("input", applyFilter);
    radios.forEach(function (radio) {
      radio.addEventListener("change", applyFilter);
    });
    form.addEventListener("submit", function (event) {
      event.preventDefault();
    });
  }
  clearButton.addEventListener("click", function () {
    input.value = "";
    radios.forEach(function (radio) {
      radio.checked = radio.value === "all";
    });
    applyFilter();
    input.focus();
  });

  function setHash(slug) {
    var base = location.pathname + location.search;
    var next = slug ? base + "#" + slug : base;
    if (location.pathname + location.search + location.hash !== next) {
      history.pushState(null, "", next);
    }
  }

  function openPanel(slug, card, pushHash) {
    var detail = details.filter(function (section) {
      return section.id === slug;
    })[0];
    if (!detail) {
      return;
    }
    lastCard = card || lastCard;
    panelBody.innerHTML = "";
    panelBody.appendChild(detail.cloneNode(true));
    if (pushHash !== false) {
      setHash(slug);
    }
    if (!dialog.open) {
      dialog.showModal();
    }
    closeButton.focus();
  }

  function requestClose() {
    if (!dialog.open || closing) {
      return;
    }
    closing = true;
    dialog.classList.add("closing");
    var delay = reduced ? 0 : 180;
    window.setTimeout(function () {
      dialog.close();
      dialog.classList.remove("closing");
      closing = false;
    }, delay);
  }

  closeButton.addEventListener("click", requestClose);
  dialog.addEventListener("click", function (event) {
    if (event.target === dialog) {
      requestClose();
    }
  });
  dialog.addEventListener("cancel", function (event) {
    event.preventDefault();
    requestClose();
  });
  dialog.addEventListener("close", function () {
    setHash(null);
    if (lastCard) {
      lastCard.focus();
    }
  });

  cards.forEach(function (card) {
    card.addEventListener("click", function (event) {
      event.preventDefault();
      openPanel(card.getAttribute("data-plugin"), card);
    });
  });

  function syncFromHash() {
    var slug = decodeURIComponent(location.hash.slice(1));
    var known = details.some(function (section) {
      return section.id === slug;
    });
    if (known) {
      openPanel(slug, null, false);
    } else if (dialog.open) {
      requestClose();
    }
  }

  window.addEventListener("hashchange", syncFromHash);
  if (location.hash) {
    syncFromHash();
  }
  applyFilter();
})();
